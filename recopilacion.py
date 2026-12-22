"""Recopilación semanal: une 6 vídeos ya subidos (unas 2 horas) y la programa para un lunes.

Uso: python recopilacion.py      (no hace nada si aún no hay 6 vídeos nuevos o ya hay una por publicar)
La lanza cola.py después de cada vídeo. Solo hay una por semana: va en la carpeta AAAA-MM-DD_3 de salida
(el lunes siguiente al último vídeo que incluye, a la tercera hora de `horas_publicacion`) y no se crea
la siguiente hasta que la anterior se haya publicado. Lleva recopilacion.json en vez de
historia.json, así que la cola y huecos.py no la tocan. No genera voz: solo une los vídeos ya montados.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timedelta

from canalreddit import aviso
from canalreddit.config import RUTA_PROYECTO, cargar_config
from canalreddit.historia import MIN_TAGS, caracteres_tags
from canalreddit.miniatura import generar_miniatura

TAMANO_GRUPO = 6  # unas 2 horas (cada vídeo dura ~20 min)
MAX_TAGS = 500
TAGS_FIJOS = ["historias de reddit", "historias de reddit 2 horas", "recopilacion historias de reddit",
              "historias de reddit para dormir", "historias de reddit completas", "reddit en español",
              "historias de reddit minecraft de fondo", "lomejordereddit", "historias reddit", "askreddit",
              "redit", "reddit español"]


def _leer(strRuta: str) -> dict | None:
    try:
        with open(strRuta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def usados(strSalida: str) -> set[str]:
    setUsados = set()
    for strRuta in glob.glob(os.path.join(strSalida, "*", "recopilacion.json")):
        setUsados.update((_leer(strRuta) or {}).get("videos", []))
    return setUsados


def siguiente_grupo(strSalida: str, iTamano: int = TAMANO_GRUPO) -> list[dict] | None:
    """Los `iTamano` primeros vídeos subidos (por fecha de publicación) que aún no están en ninguna recopilación."""
    setUsados = usados(strSalida)
    lstVideos = []
    for strCarpeta in glob.glob(os.path.join(strSalida, "????-??-??*")):
        strId = os.path.basename(strCarpeta)
        if (strId in setUsados or os.path.exists(os.path.join(strCarpeta, "recopilacion.json"))
                or not os.path.exists(os.path.join(strCarpeta, "url.txt"))
                or not os.path.exists(os.path.join(strCarpeta, "video.mp4"))):
            continue
        dicMeta = _leer(os.path.join(strCarpeta, "metadatos.json"))
        if not dicMeta:
            continue
        lstVideos.append({"id": strId, "carpeta": strCarpeta, "titulo": dicMeta["titulo"],
                          "fecha_publicacion": dicMeta["fecha_publicacion"], "tags": dicMeta.get("tags", [])})
    lstVideos.sort(key=lambda v: v["fecha_publicacion"])
    return lstVideos[:iTamano] if len(lstVideos) >= iTamano else None


def _marca(dSegundos: float) -> str:
    iTotal = int(dSegundos)
    iH, iResto = divmod(iTotal, 3600)
    iM, iS = divmod(iResto, 60)
    return f"{iH}:{iM:02d}:{iS:02d}" if iH else f"{iM}:{iS:02d}"


def capitulos(lstVideos: list[dict], lstDuraciones: list[float]) -> str:
    lstLineas, dInicio = [], 0.0
    for dicVideo, dDuracion in zip(lstVideos, lstDuraciones):
        lstLineas.append(f"{_marca(dInicio)} {dicVideo['titulo']}")
        dInicio += dDuracion
    return "\n".join(lstLineas)


def titulo_recopilacion(dSegundos: float, iNumero: int) -> str:
    iHoras = max(1, round(dSegundos / 3600))
    return (f"{iHoras} HORAS de Historias de Reddit en Español: Herencias, Familias Tóxicas y Venganzas "
            f"Parte {iNumero}")[:100]


def tags_recopilacion(lstListas: list[list[str]]) -> list[str]:
    """Tags fijos de recopilación + los más repetidos en los vídeos, hasta llenar 450-500 caracteres."""
    lstTags = list(TAGS_FIJOS)
    contador = Counter(t.lower() for lst in lstListas for t in lst)
    for strTag, _ in contador.most_common():
        if strTag in lstTags:
            continue
        if caracteres_tags(lstTags + [strTag]) <= MAX_TAGS:
            lstTags.append(strTag)
    i = 1
    while caracteres_tags(lstTags) < MIN_TAGS and caracteres_tags(lstTags + [f"historias reddit {i}"]) <= MAX_TAGS:
        lstTags.append(f"historias reddit {i}")
        i += 1
    return lstTags


def carpeta_destino(strSalida: str, lstVideos: list[dict], fHoy: date) -> str:
    fUltimo = max(datetime.strptime(v["fecha_publicacion"], "%Y-%m-%d %H:%M").date() for v in lstVideos)
    fDia = max(fUltimo + timedelta(days=1), fHoy + timedelta(days=1))
    fDia += timedelta(days=(7 - fDia.weekday()) % 7)  # el lunes siguiente (o ese mismo si ya es lunes)
    while os.path.exists(os.path.join(strSalida, f"{fDia.isoformat()}_3")):
        fDia += timedelta(days=7)  # una por semana
    return os.path.join(strSalida, f"{fDia.isoformat()}_3")


def hay_recopilacion_por_publicar(strSalida: str, fHoy: date) -> bool:
    """True si ya hay una recopilación programada para hoy o más adelante (así sale una por semana)."""
    for strRuta in glob.glob(os.path.join(strSalida, "????-??-??_3", "recopilacion.json")):
        if os.path.basename(os.path.dirname(strRuta))[:10] >= fHoy.isoformat():
            return True
    return False


def borrar_video_subido(strCarpeta: str) -> bool:
    """Borra el video.mp4 de la recopilación (ocupa muchos GB) si ya está subida y validada (hay url.txt)."""
    strUrl = os.path.join(strCarpeta, "url.txt")
    strVideo = os.path.join(strCarpeta, "video.mp4")
    if not (os.path.exists(strUrl) and open(strUrl, encoding="utf-8").read().strip()) or not os.path.exists(strVideo):
        return False
    os.remove(strVideo)
    return True


def duracion(strVideo: str) -> float:
    salida = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                             "default=nw=1:nk=1", strVideo], capture_output=True, text=True)
    return float(salida.stdout.strip())


def unir(lstRutas: list[str], strSalida: str) -> None:
    """Une sin recodificar (todos salen del mismo montaje: H.264 1080p30 + AAC); si falla, recodifica."""
    strLista = strSalida + ".txt"
    with open(strLista, "w", encoding="utf-8") as f:
        for strRuta in lstRutas:
            f.write("file '" + os.path.abspath(strRuta).replace("\\", "/").replace("'", "'\\''") + "'\n")
    lstBase = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", strLista]
    if subprocess.run(lstBase + ["-c", "copy", "-movflags", "+faststart", strSalida]).returncode != 0:
        subprocess.run(lstBase + ["-c:v", "libx264", "-preset", "faster", "-crf", "21", "-c:a", "aac", "-b:a", "192k",
                                  "-movflags", "+faststart", strSalida], check=True)
    os.remove(strLista)


def crear(strSalida: str, lstVideos: list[dict], dicConfig: dict, fHoy: date) -> str:
    strCarpeta = carpeta_destino(strSalida, lstVideos, fHoy)
    os.makedirs(strCarpeta, exist_ok=True)
    lstRutas = [os.path.join(v["carpeta"], "video.mp4") for v in lstVideos]
    lstDuraciones = [duracion(r) for r in lstRutas]
    iNumero = len(glob.glob(os.path.join(strSalida, "*", "recopilacion.json"))) + 1
    with open(os.path.join(strCarpeta, "recopilacion.json"), "w", encoding="utf-8") as f:
        json.dump({"numero": iNumero, "videos": [v["id"] for v in lstVideos]}, f, ensure_ascii=False, indent=1)

    strVideo = os.path.join(strCarpeta, "video.mp4")
    unir(lstRutas, strVideo)
    dTotal = duracion(strVideo)
    if abs(dTotal - sum(lstDuraciones)) > 5 * len(lstRutas):
        raise RuntimeError(f"la recopilación dura {dTotal:.0f} s y debería durar {sum(lstDuraciones):.0f} s")

    iHoras = max(1, round(dTotal / 3600))
    strFondo = os.path.join(lstVideos[0]["carpeta"], "fondo.png")
    if os.path.exists(strFondo):
        shutil.copy(strFondo, os.path.join(strCarpeta, "fondo.png"))
        generar_miniatura(f"{iHoras} HORAS de historias de Reddit: herencias, traiciones y venganzas",
                          ["HORAS", "herencias", "venganzas"], "RECOPILACIÓN",
                          strFondo, os.path.join(strCarpeta, "miniatura.jpg"))
    else:
        shutil.copy(os.path.join(lstVideos[0]["carpeta"], "miniatura.jpg"), os.path.join(strCarpeta, "miniatura.jpg"))

    strHora = (dicConfig.get("horas_publicacion") or ["18:00", "21:00", "14:00"])[2]
    strDescripcion = (f"{len(lstVideos)} historias de Reddit narradas en español, una detrás de otra, "
                      f"con Minecraft de fondo. Más de {iHoras} horas para escuchar mientras trabajas o para dormir.\n\n"
                      f"{capitulos(lstVideos, lstDuraciones)}\n\nHistorias narradas inspiradas en el formato de Reddit.")
    dicMeta = {"titulo": titulo_recopilacion(dTotal, iNumero), "descripcion": strDescripcion,
               "tags": tags_recopilacion([v["tags"] for v in lstVideos]),
               "fecha_publicacion": f"{os.path.basename(strCarpeta)[:10]} {strHora}",
               "motor_voz": "recopilacion", "duracion_s": dTotal,
               "generado": datetime.now().isoformat(timespec="seconds")}
    with open(os.path.join(strCarpeta, "metadatos.json"), "w", encoding="utf-8") as f:
        json.dump(dicMeta, f, ensure_ascii=False, indent=1)
    return strCarpeta


def pendiente_de_subir(strSalida: str) -> str | None:
    """Recopilación ya montada que falló al subir."""
    for strRuta in sorted(glob.glob(os.path.join(strSalida, "*", "recopilacion.json"))):
        strCarpeta = os.path.dirname(strRuta)
        if (not os.path.exists(os.path.join(strCarpeta, "url.txt"))
                and os.path.exists(os.path.join(strCarpeta, "metadatos.json"))
                and os.path.exists(os.path.join(strCarpeta, "video.mp4"))):
            return strCarpeta
    return None


def main() -> int:
    from subir import subir  # aquí para que los tests no carguen Playwright
    dicConfig = cargar_config()
    strSalida = str(RUTA_PROYECTO / "salida")
    strCarpeta = pendiente_de_subir(strSalida)
    if strCarpeta is None:
        if hay_recopilacion_por_publicar(strSalida, date.today()):
            print("Ya hay una recopilación programada; la siguiente se hará cuando se publique.")
            return 0
        lstGrupo = siguiente_grupo(strSalida)
        if lstGrupo is None:
            print(f"Aún no hay {TAMANO_GRUPO} vídeos nuevos para recopilar.")
            return 0
        try:
            strCarpeta = crear(strSalida, lstGrupo, dicConfig, date.today())
        except Exception as ex:  # noqa: BLE001
            aviso.enviar_telegram(f"⚠️ Recopilación LoMejorDeReddit: no se pudo montar ({ex}).")
            return 1
    if subir(strCarpeta) != 0:
        return 1
    dicMeta = _leer(os.path.join(strCarpeta, "metadatos.json")) or {}
    strUrl = open(os.path.join(strCarpeta, "url.txt"), encoding="utf-8").read().strip()
    borrar_video_subido(strCarpeta)  # Victor no quiere guardar las recopilaciones en el disco
    aviso.enviar_telegram(f"🎬 Recopilación programada para el {dicMeta.get('fecha_publicacion')}: "
                          f"{dicMeta.get('titulo')}\n{strUrl}", os.path.join(strCarpeta, "miniatura.jpg"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
