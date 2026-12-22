"""Genera el vídeo del día a partir de <carpeta_dia>\\historia.json.

Uso: python generar.py <carpeta_dia>
Devuelve 0 si el vídeo está listo para subir, 1 si algo falló (y avisa por Telegram).
"""
import glob
import json
import logging
import os
import random
import subprocess
import sys
from datetime import date, datetime, timedelta

from canalreddit import aviso, comprobaciones, gameplay, montaje, voz
from canalreddit.capitulos import componer_descripcion, crear_capitulos
from canalreddit.config import RUTA_PROYECTO, cargar_config
from canalreddit.estado import escribir_estado
from canalreddit.historia import cargar_historia, validar_historia
from canalreddit.historial import Historial
from canalreddit.miniatura import generar_miniatura
from canalreddit.subtitulos import tramos_a_ass_palabras, tramos_a_srt, tramos_desde_srt, trocear_tramos

EXTENSIONES_PESADAS = (".mp4", ".wav")


def extraer_fotograma(strClip: str, dSegundo: float, strSalida: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{dSegundo:.1f}", "-i", strClip,
                    "-frames:v", "1", strSalida], check=True)


def miniatura_adelantada(strCarpeta: str) -> bool:
    """True si miniaturas_pendientes.py ya hizo la miniatura (y su fondo) después de la última versión de la historia."""
    strMiniatura = os.path.join(strCarpeta, "miniatura.jpg")
    strHistoria = os.path.join(strCarpeta, "historia.json")
    return (os.path.exists(strMiniatura) and os.path.exists(os.path.join(strCarpeta, "fondo.png"))
            and os.path.exists(strHistoria) and os.path.getmtime(strMiniatura) >= os.path.getmtime(strHistoria))


def _partes_carpeta(strCarpeta: str) -> tuple[date, int]:
    """«2026-12-16» es el vídeo 1 de ese día; «2026-12-16_2» el 2. Lanza ValueError si no es una carpeta de día."""
    strNombre = os.path.basename(os.path.normpath(strCarpeta))
    strFecha, _, strOrden = strNombre.partition("_")
    return date.fromisoformat(strFecha), int(strOrden) if strOrden else 1


def limpiar_salida(strCarpetaSalida: str, fHoy: date, iDias: int) -> None:
    for strDia in glob.glob(os.path.join(strCarpetaSalida, "????-??-??*")):
        try:
            fDia, _ = _partes_carpeta(strDia)
        except ValueError:
            continue
        if (fHoy - fDia).days > iDias:
            for strArchivo in os.listdir(strDia):
                if strArchivo.endswith(EXTENSIONES_PESADAS):
                    os.remove(os.path.join(strDia, strArchivo))


def fecha_publicacion(strCarpeta: str, fHoy: date) -> date:
    """La carpeta del día se llama como la fecha de publicación (con «_N» si hay varios vídeos); si no, mañana."""
    try:
        return _partes_carpeta(strCarpeta)[0]
    except ValueError:
        return fHoy + timedelta(days=1)


def hora_publicacion(strCarpeta: str, dicConfig: dict) -> str:
    """El vídeo N del día se publica a la hora N de `horas_publicacion`; si no hay, a `hora_publicacion`."""
    try:
        iOrden = _partes_carpeta(strCarpeta)[1]
    except ValueError:
        iOrden = 1
    lstHoras = dicConfig.get("horas_publicacion") or []
    return lstHoras[iOrden - 1] if iOrden <= len(lstHoras) else dicConfig["hora_publicacion"]


def _configurar_registro(strCarpeta: str) -> logging.Logger:
    registro = logging.getLogger(f"generar.{strCarpeta}")
    registro.setLevel(logging.INFO)
    registro.handlers.clear()
    for manejador in (logging.FileHandler(os.path.join(strCarpeta, "registro.log"), encoding="utf-8"),
                      logging.StreamHandler(sys.stdout)):
        manejador.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))
        registro.addHandler(manejador)
    return registro


def _fallo(registro, strCarpeta: str, strMotivo: str) -> int:
    registro.error("FALLO: %s", strMotivo)
    try:
        escribir_estado(strCarpeta, "error", strError=strMotivo)
    except OSError:
        pass
    aviso.enviar_telegram(f"❌ LoMejorDeReddit ({os.path.basename(strCarpeta)}): no se ha generado el vídeo.\n{strMotivo}")
    return 1


def _voz_hecha(strCarpeta: str, h, registro):
    """Si la voz de esta historia ya se generó (voz.wav + subtitulos.srt + voz.json), la reutiliza."""
    lstRutas = [os.path.join(strCarpeta, n) for n in ("voz.wav", "subtitulos.srt", "voz.json")]
    if not all(os.path.exists(r) for r in lstRutas):
        return None, None
    try:
        with open(lstRutas[1], encoding="utf-8") as f:
            lstTramos = tramos_desde_srt(f.read(), h.lstSecciones)
        with open(lstRutas[2], encoding="utf-8") as f:
            strMotor = json.load(f)["motor"]
    except (ValueError, KeyError, OSError) as ex:
        registro.info("La voz guardada no sirve (%s); se genera de nuevo", ex)
        return None, None
    registro.info("Se reutiliza la voz ya generada")
    return lstTramos, strMotor


def clips_no_minecraft(strCarpetaGameplay: str) -> set[str]:
    """Clips cuyo título en gameplay\\fuentes.json no es de Minecraft (GTA, Subway Surfers...)."""
    try:
        with open(os.path.join(strCarpetaGameplay, "fuentes.json"), encoding="utf-8") as f:
            dicFuentes = json.load(f)
    except (OSError, ValueError):
        return set()
    return {k for k, v in dicFuentes.items() if "minecraft" not in (v.get("titulo") or "").lower()}


def credito_gameplay(strCarpetaGameplay: str, strClip: str) -> str:
    """Línea de crédito del gameplay (Orbital pide que se le cite); vacía si no se sabe de dónde viene."""
    try:
        with open(os.path.join(strCarpetaGameplay, "fuentes.json"), encoding="utf-8") as f:
            dicFuente = json.load(f).get(strClip) or {}
    except (OSError, ValueError):
        return ""
    if "orbital" not in (dicFuente.get("canal") or "").lower():
        return ""
    return "\nGameplay: Orbital - No Copyright Gameplay (https://www.youtube.com/@OrbitalNCG)"


def _elegir_tramo_gameplay(historial: Historial, strCarpetaGameplay: str, dDuracionVoz: float, fHoy: date,
                           registro) -> tuple[str, float, float]:
    lstClips = sorted(os.path.basename(p) for p in glob.glob(os.path.join(strCarpetaGameplay, "*.mp4")))
    setOtros = clips_no_minecraft(strCarpetaGameplay)
    while lstClips:
        strClip = historial.elegir_clip(lstClips, fHoy, setOtros)
        try:
            dDuracion = gameplay.duracion_media(os.path.join(strCarpetaGameplay, strClip))
            dInicio = gameplay.elegir_inicio(dDuracion, dDuracionVoz, random.Random())
            if dDuracion < dDuracionVoz + 2 * gameplay.MARGEN:
                registro.info("Clip %s más corto que la voz (%.0f s de %.0f s): se repetirá en bucle",
                              strClip, dDuracion, dDuracionVoz)
            dBrillo = gameplay.brillo_medio(os.path.join(strCarpetaGameplay, strClip), dInicio, dDuracionVoz,
                                            dDuracionClip=dDuracion)
            if dBrillo > gameplay.BRILLO_MAXIMO:
                raise ValueError(f"demasiado claro (brillo {dBrillo:.0f}, máximo {gameplay.BRILLO_MAXIMO:.0f})")
            return strClip, dInicio, dDuracion
        except (ValueError, subprocess.CalledProcessError) as ex:
            registro.info("Clip descartado: %s", ex)
            lstClips.remove(strClip)
    raise ValueError("No hay clips de gameplay disponibles")


def generar(strCarpeta: str, fHoy: date | None = None, dicConfig: dict | None = None,
            strRutaHistorial: str | None = None, strCarpetaGameplay: str | None = None) -> int:
    fHoy = fHoy or date.today()
    dicConfig = dicConfig or cargar_config()
    strRutaHistorial = strRutaHistorial or str(RUTA_PROYECTO / "historial.json")
    strCarpetaGameplay = strCarpetaGameplay or str(RUTA_PROYECTO / "gameplay")
    try:
        registro = _configurar_registro(strCarpeta)
    except OSError as ex:
        aviso.enviar_telegram(f"❌ LoMejorDeReddit: no se puede usar la carpeta {strCarpeta}: {ex}")
        return 1
    try:
        limpiar_salida(os.path.dirname(os.path.abspath(strCarpeta)), fHoy, dicConfig.get("dias_conservar_video", 14))
        escribir_estado(strCarpeta, "historia", 0, "Comprobando la historia")
        h = cargar_historia(os.path.join(strCarpeta, "historia.json"))
        lstErrores = validar_historia(h)
        if lstErrores:
            return _fallo(registro, strCarpeta, "Historia no válida: " + " ".join(lstErrores))
        registro.info("Historia: %s", h.strTitulo)

        strVoz = os.path.join(strCarpeta, "voz.wav")
        lstTramos, strMotor = _voz_hecha(strCarpeta, h, registro)
        if lstTramos is None:
            escribir_estado(strCarpeta, "voz", 0, "Cargando el modelo de voz")

            def progreso_voz(iHechas: int, iTotal: int) -> None:
                escribir_estado(strCarpeta, "voz", 100 * iHechas / iTotal, f"Frase {iHechas} de {iTotal}")
            dicVoz = voz.voz_para(dicConfig, h.strNarrador, fecha_publicacion(strCarpeta, fHoy))
            registro.info("Voz: %s (narrador %s)", dicVoz.get("nombre", dicVoz.get("voz_kokoro")), h.strNarrador)
            lstTramos, strMotor = voz.sintetizar(h.lstSecciones, dicVoz, strVoz, progreso=progreso_voz)
            with open(os.path.join(strCarpeta, "subtitulos.srt"), "w", encoding="utf-8") as f:
                f.write(tramos_a_srt(lstTramos))
            with open(os.path.join(strCarpeta, "voz.json"), "w", encoding="utf-8") as f:
                json.dump({"motor": strMotor}, f)
        dDuracionVoz = lstTramos[-1].dFin
        registro.info("Voz lista con %s: %.1f min", strMotor, dDuracionVoz / 60)
        # Subtítulos quemados: una palabra cada vez, abajo y con rebote (estilo elegido por Victor el 8/12/2026)
        strSubtitulosVideo = os.path.join(strCarpeta, "subtitulos_video.ass")
        with open(strSubtitulosVideo, "w", encoding="utf-8") as f:
            f.write(tramos_a_ass_palabras(lstTramos))

        escribir_estado(strCarpeta, "gameplay", 0, "Eligiendo clip")
        historial = Historial(strRutaHistorial, dicConfig.get("dias_sin_repetir_clip", 7))
        strClip, dInicio, dDuracionClip = _elegir_tramo_gameplay(historial, strCarpetaGameplay, dDuracionVoz, fHoy, registro)
        strRutaClip = os.path.join(strCarpetaGameplay, strClip)
        registro.info("Gameplay: %s desde %.0f s", strClip, dInicio)

        escribir_estado(strCarpeta, "miniatura", 0, f"Clip {strClip}")
        strFondo = os.path.join(strCarpeta, "fondo.png")
        strMiniatura = os.path.join(strCarpeta, "miniatura.jpg")
        if miniatura_adelantada(strCarpeta):
            registro.info("Se usa la miniatura hecha por adelantado")
        else:
            extraer_fotograma(strRutaClip, (dInicio + dDuracionVoz / 2) % dDuracionClip, strFondo)
            generar_miniatura(h.strTextoMiniatura, h.lstPalabrasRojas, h.strEtiqueta, strFondo, strMiniatura)

        strVideo = os.path.join(strCarpeta, "video.mp4")
        escribir_estado(strCarpeta, "montaje", 0, "Arrancando ffmpeg")
        lstUltimo = [0.0]

        def progreso_montaje(dSegundos: float) -> None:
            if dSegundos - lstUltimo[0] >= 10:
                lstUltimo[0] = dSegundos
                escribir_estado(strCarpeta, "montaje", min(100.0, 100 * dSegundos / dDuracionVoz),
                                f"{int(dSegundos // 60)}:{int(dSegundos % 60):02d} de "
                                f"{int(dDuracionVoz // 60)}:{int(dDuracionVoz % 60):02d}")
        strCodec = montaje.montar(strRutaClip, dInicio, strVoz, strVideo, progreso=progreso_montaje,
                                  strFiltro=montaje.filtro_video(strSubtitulosVideo))
        registro.info("Montado con %s", strCodec)

        escribir_estado(strCarpeta, "comprobaciones", 0, "Duración, silencios, negros")
        lstErrores = comprobaciones.comprobar_todo(strVideo, strVoz, strMiniatura, h, dicConfig)
        strRevisar = ""
        if comprobaciones.solo_revisables(lstErrores):
            # Negro o silencio en la voz: se sube en privado y se pide permiso a Victor (11/12 y 13/12/2026)
            strRevisar = " ".join(lstErrores)
            registro.info("Para revisar: %s", strRevisar)
        elif lstErrores:
            return _fallo(registro, strCarpeta, "Comprobaciones: " + " ".join(lstErrores))

        fPublicacion = fecha_publicacion(strCarpeta, fHoy)
        dicMeta = {
            "titulo": h.strTitulo,
            "descripcion": componer_descripcion(h, crear_capitulos(h.lstSecciones, lstTramos))
                           + credito_gameplay(strCarpetaGameplay, strClip),
            "tags": h.lstTags,
            "fecha_publicacion": f"{fPublicacion.isoformat()} {hora_publicacion(strCarpeta, dicConfig)}",
            "clip": strClip,
            "motor_voz": strMotor,
            "duracion_s": round(dDuracionVoz, 1),
            "generado": datetime.now().isoformat(timespec="seconds"),
        }
        if strRevisar:
            dicMeta["revisar"] = strRevisar
        with open(os.path.join(strCarpeta, "metadatos.json"), "w", encoding="utf-8") as f:
            json.dump(dicMeta, f, ensure_ascii=False, indent=1)
        historial.registrar_uso(strClip, h.strTitulo, fHoy)
        escribir_estado(strCarpeta, "subida", 0, "Esperando a subir")
        registro.info("Vídeo listo para subir")
        return 0
    except Exception as ex:  # noqa: BLE001 - cualquier fallo se avisa y la noche termina
        registro.exception("Error inesperado")
        return _fallo(registro, strCarpeta, f"{type(ex).__name__}: {ex}")
    finally:
        for manejador in registro.handlers:
            manejador.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(generar(sys.argv[1]))
