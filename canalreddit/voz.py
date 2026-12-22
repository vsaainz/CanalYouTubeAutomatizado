"""Voz: Chatterbox multilingüe (MIT) en CPU, con Kokoro (Apache 2.0) de reserva.

XTTS v2 no se usa: su licencia (CPML) no permite uso comercial.
"""
import os
import random
import time
from datetime import date

import numpy as np
import soundfile as sf

from canalreddit.historia import Seccion
from canalreddit.subtitulos import Tramo
from canalreddit.texto import dividir_frases

FRECUENCIA = 24000
PAUSA_FRASE = 0.25
PAUSA_SECCION = 1.0
INTENTOS_FRASE = 3
SEGUNDOS_POR_CARACTER = 0.065  # medido: ~164 palabras/min
MAX_FRASES_MALAS = 10

_modelos: dict = {}

PAUSA_PARRAFO = 0.7
VARIACION_PAUSA = 0.08


def ajustes_chatterbox(dicVoz: dict) -> dict:
    """exaggeration (expresividad), cfg_weight (más bajo = ritmo más pausado y natural) y temperature."""
    return {"exaggeration": dicVoz.get("exaggeration", 0.5), "cfg_weight": dicVoz.get("cfg_weight", 0.5),
            "temperature": dicVoz.get("temperature", 0.8)}


def pausa_tras(strFrase: str, bFinParrafo: bool, rnd: random.Random) -> float:
    """Silencio tras una frase: según su puntuación final y con una pequeña variación, como al leer en voz alta."""
    strFinal = strFrase.rstrip()[-1:] if strFrase.strip() else "."
    if bFinParrafo:
        dBase = PAUSA_PARRAFO
    elif strFinal in "?!":
        dBase = 0.4
    elif strFinal == "…":
        dBase = 0.45
    elif strFinal in ",;:":
        dBase = 0.2
    else:
        dBase = 0.3
    return round(max(0.12, dBase + rnd.uniform(-VARIACION_PAUSA, VARIACION_PAUSA)), 3)


def finales_de_parrafo(strTexto: str) -> list[bool]:
    """Para cada frase de dividir_frases(strTexto), si es la última de su párrafo."""
    lstFlags = []
    for strParrafo in [p for p in strTexto.split("\n\n") if p.strip()]:
        iFrases = len(dividir_frases(strParrafo))
        lstFlags.extend([False] * (iFrases - 1) + [True])
    return lstFlags


def voz_del_dia(dicConfig: dict, fFecha: date) -> dict:
    """Voz que toca ese día: la rotación cambia de voz cada `dias_por_voz` días."""
    lstVoces = dicConfig["rotacion_voces"]
    iDias = (fFecha - date.fromisoformat(dicConfig["inicio_rotacion"])).days
    return lstVoces[(iDias // dicConfig.get("dias_por_voz", 3)) % len(lstVoces)]


def voz_para(dicConfig: dict, strNarrador: str, fFecha: date) -> dict:
    """Configuración de voz para sintetizar: la del día si cuadra con el narrador, si no la primera de su género."""
    if not dicConfig.get("rotacion_voces"):
        return dicConfig["voz"]
    dicElegida = voz_del_dia(dicConfig, fFecha)
    if dicElegida["narrador"] != strNarrador:
        dicElegida = next((v for v in dicConfig["rotacion_voces"] if v["narrador"] == strNarrador), dicElegida)
    return {**dicConfig["voz"], "referencia": dicElegida["referencia"], "voz_kokoro": dicElegida["voz_kokoro"],
            "nombre": dicElegida["nombre"]}


def duracion_razonable(iCaracteres: int, dSegundos: float) -> bool:
    """Un fragmento sano dura entre 0,045 y 0,2 s por carácter (+1,5 s de margen)."""
    return 0.045 * iCaracteres <= dSegundos <= 0.2 * iCaracteres + 1.5


def ruta_referencia(strReferencia: str) -> str:
    """Las rutas relativas de config.json se resuelven contra la carpeta del proyecto."""
    from canalreddit.config import RUTA_PROYECTO
    return strReferencia if os.path.isabs(strReferencia) else str(RUTA_PROYECTO / strReferencia)


def _recortar_silencio(arrAudio: np.ndarray, dUmbral: float = 0.01) -> np.ndarray:
    arrIndices = np.where(np.abs(arrAudio) > dUmbral)[0]
    if len(arrIndices) == 0:
        return arrAudio
    iMargen = int(0.05 * FRECUENCIA)
    return arrAudio[max(0, arrIndices[0] - iMargen): arrIndices[-1] + iMargen]


def comprimir_silencios_internos(arrAudio: np.ndarray, dMaximo: float = 0.8, dQueda: float = 0.35,
                                 dUmbral: float = 0.01) -> np.ndarray:
    """Acorta los silencios DENTRO de una frase de más de dMaximo s a dQueda s.

    Chatterbox a veces deja una pausa de 3-4 s en mitad de una frase. Los subtítulos reparten el tiempo de
    la frase entre sus palabras, así que durante esa pausa se adelantaban a la voz (Victor, 13/12/2026)."""
    iVentana = int(0.02 * FRECUENCIA)
    if len(arrAudio) < iVentana * 3:
        return arrAudio
    iVentanas = len(arrAudio) // iVentana
    arrPicos = np.abs(arrAudio[: iVentanas * iVentana]).reshape(iVentanas, iVentana).max(axis=1)
    arrCallado = arrPicos <= dUmbral
    iMax, iQueda = int(dMaximo / 0.02), int(dQueda / 0.02)
    lstTrozos, iInicioTrozo, i = [], 0, 0
    while i < iVentanas:
        if not arrCallado[i]:
            i += 1
            continue
        j = i
        while j < iVentanas and arrCallado[j]:
            j += 1
        if j - i > iMax:  # silencio largo: se deja solo iQueda ventanas (mitad al principio, mitad al final)
            iMitad = iQueda // 2
            lstTrozos.append(arrAudio[iInicioTrozo * iVentana:(i + iMitad) * iVentana])
            iInicioTrozo = j - (iQueda - iMitad)
        i = j
    lstTrozos.append(arrAudio[iInicioTrozo * iVentana:])
    return np.concatenate(lstTrozos) if len(lstTrozos) > 1 else arrAudio


def _generador_kokoro(dicVoz: dict):
    if "kokoro" not in _modelos:
        from kokoro import KPipeline
        _modelos["kokoro"] = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")
    pipeline = _modelos["kokoro"]
    strVoz = dicVoz.get("voz_kokoro", "ef_dora")

    def generar(strFrase: str) -> np.ndarray:
        return np.concatenate([r[2].numpy() for r in pipeline(strFrase, voice=strVoz)])
    return generar


def hilos_torch() -> int:
    """Núcleos para la voz: los que reparte cola.py (CANAL_HILOS) si hace varios vídeos a la vez; si no, todos."""
    try:
        return max(1, int(os.environ["CANAL_HILOS"]))
    except (KeyError, ValueError):
        return os.cpu_count() or 8


def _generador_chatterbox(dicVoz: dict):
    strReferencia = ruta_referencia(dicVoz["referencia"])
    if not os.path.exists(strReferencia):
        raise FileNotFoundError(f"No existe la voz de referencia {strReferencia}")
    if "chatterbox" not in _modelos:
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        torch.set_num_threads(hilos_torch())
        _modelos["chatterbox"] = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    modelo = _modelos["chatterbox"]
    if modelo.sr != FRECUENCIA:
        raise RuntimeError(f"Chatterbox devuelve {modelo.sr} Hz, se esperaba {FRECUENCIA}")

    dicAjustes = ajustes_chatterbox(dicVoz)
    modelo.prepare_conditionals(strReferencia, exaggeration=dicAjustes["exaggeration"])

    def generar(strFrase: str) -> np.ndarray:
        return modelo.generate(strFrase, language_id="es", **dicAjustes).squeeze(0).cpu().numpy()
    return generar


def variantes_frase(strFrase: str) -> list[str]:
    """Formas de decir lo mismo para cuando Chatterbox revienta con una frase.
    Con frases de una palabra corta («No.», «Le.») lanza «max(): Expected reduction dim 1 to have non-zero
    size» siempre; con un guion delante («—No.») las dice bien (18/12/2026)."""
    strLimpia = strFrase.strip()
    strSinPunto = strLimpia.rstrip(".…")
    return [strLimpia, f"—{strLimpia}", f"¡{strSinPunto}!", f"{strSinPunto}, {strSinPunto.lower()}."]


def generar_seguro(generar, strFrase: str) -> np.ndarray:
    """Llama al generador; si revienta con la frase, prueba sus variantes antes de rendirse."""
    exUltima = None
    for strVariante in variantes_frase(strFrase):
        try:
            return np.asarray(generar(strVariante), dtype=np.float32)
        except Exception as ex:  # noqa: BLE001 - se prueba la siguiente forma
            exUltima = ex
            print(f"voz: la frase «{strVariante[:40]}» hizo fallar la voz ({ex}); pruebo otra forma", flush=True)
    raise exUltima


def _sintetizar_con(generar, lstSecciones: list[Seccion], strSalidaWav: str,
                    iMaxMalas: int = MAX_FRASES_MALAS, progreso=None, revisar=None) -> list[Tramo]:
    """revisar(audio, frecuencia, texto) -> (buena, audio_recortado, oído): revisión con Whisper (opcional)."""
    lstAudio, lstTramos = [], []
    iMalas = 0
    iRepetidasWhisper = [0]
    dCursor = 0.0
    lstFrasesPorSeccion = [dividir_frases(s.strTexto) for s in lstSecciones]
    lstFinesPorSeccion = []
    for s, lstFrases in zip(lstSecciones, lstFrasesPorSeccion):
        lstFines = finales_de_parrafo(s.strTexto)
        lstFinesPorSeccion.append(lstFines if len(lstFines) == len(lstFrases) else [False] * len(lstFrases))
    rnd = random.Random(sum(len(s.strTexto) for s in lstSecciones))
    iTotal = sum(len(l) for l in lstFrasesPorSeccion)
    iHechas, dInicioReloj = 0, time.time()
    for iSeccion, lstFrases in enumerate(lstFrasesPorSeccion):
        for iFrase, strFrase in enumerate(lstFrases):
            if lstTramos:
                dPausa = (PAUSA_SECCION if iFrase == 0 else
                          pausa_tras(lstFrases[iFrase - 1], lstFinesPorSeccion[iSeccion][iFrase - 1], rnd))
                lstAudio.append(np.zeros(int(dPausa * FRECUENCIA), dtype=np.float32))
                dCursor += int(dPausa * FRECUENCIA) / FRECUENCIA
            arrMejor, dEsperado = None, SEGUNDOS_POR_CARACTER * len(strFrase)
            bDuracionOk = False
            for _ in range(INTENTOS_FRASE):
                arrAudio = comprimir_silencios_internos(_recortar_silencio(generar_seguro(generar, strFrase)))
                bOida = True
                if revisar is not None:
                    try:
                        bOida, arrAudio, _ = revisar(arrAudio, FRECUENCIA, strFrase)
                    except Exception as ex:  # noqa: BLE001 - si Whisper falla, la frase sigue como antes
                        print(f"voz: revisión con Whisper falló ({ex})", flush=True)
                bDuracion = duracion_razonable(len(strFrase), len(arrAudio) / FRECUENCIA)
                if not bDuracion and revisar is not None and bOida:
                    # Whisper la oye completa: la regla de 0,045 s/carácter era para audio con ruido al final.
                    # Con la voz B recortada, frases cortas bien dichas quedaban un poco por debajo y
                    # 11 «anómalas» mandaban todo el vídeo a Kokoro (17/12/2026).
                    bDuracion = 0.025 * len(strFrase) <= len(arrAudio) / FRECUENCIA <= 0.2 * len(strFrase) + 1.5
                if arrMejor is None or (bDuracion and not bDuracionOk) or (
                        bDuracion == bDuracionOk and abs(len(arrAudio) / FRECUENCIA - dEsperado) < abs(len(arrMejor) / FRECUENCIA - dEsperado)):
                    arrMejor, bDuracionOk = arrAudio, bDuracion
                if bDuracion and bOida:
                    arrMejor = arrAudio
                    break
                if bDuracion and not bOida:
                    iRepetidasWhisper[0] += 1
            if not bDuracionOk:
                # Solo cuentan como malas las de duración anómala (como antes): si Whisper no la da por buena
                # tras los intentos, se queda la mejor y no se cambia a Kokoro por eso.
                iMalas += 1
                print(f"voz: frase con duración anómala tras {INTENTOS_FRASE} intentos: {strFrase[:60]}", flush=True)
                if iMalas > iMaxMalas:
                    raise RuntimeError(f"{iMalas} frases con duración anómala (máximo {iMaxMalas})")
            lstAudio.append(arrMejor)
            dFin = dCursor + len(arrMejor) / FRECUENCIA
            lstTramos.append(Tramo(dCursor, dFin, strFrase, iSeccion))
            dCursor = dFin
            iHechas += 1
            if progreso:
                progreso(iHechas, iTotal)
            if iHechas % 20 == 0:
                print(f"voz: {iHechas}/{iTotal} frases, {time.time() - dInicioReloj:.0f} s", flush=True)
    sf.write(strSalidaWav, np.concatenate(lstAudio), FRECUENCIA, subtype="PCM_16")
    if revisar is not None:
        print(f"voz: Whisper hizo repetir {iRepetidasWhisper[0]} frases", flush=True)
    return lstTramos


def _revisor(dicVoz: dict):
    """Revisión con Whisper si config.voz.revisar_whisper (opción B elegida por Victor el 14/12/2026)."""
    if not dicVoz.get("revisar_whisper"):
        return None
    try:
        from canalreddit import revision_voz
        return revision_voz.revisar
    except ImportError as ex:
        print(f"voz: sin revisión con Whisper ({ex})", flush=True)
        return None


def sintetizar(lstSecciones: list[Seccion], dicVoz: dict, strSalidaWav: str, progreso=None) -> tuple[list[Tramo], str]:
    """Devuelve (tramos, motor usado). Si Chatterbox falla, repite todo con Kokoro."""
    if dicVoz.get("motor", "chatterbox") == "chatterbox":
        try:
            return _sintetizar_con(_generador_chatterbox(dicVoz), lstSecciones, strSalidaWav, progreso=progreso,
                                   revisar=_revisor(dicVoz)), "chatterbox-cpu"
        except Exception as ex:  # noqa: BLE001 - cualquier fallo pasa a la reserva
            print(f"voz: Chatterbox falló ({ex}); se usa Kokoro", flush=True)
    return _sintetizar_con(_generador_kokoro(dicVoz), lstSecciones, strSalidaWav, progreso=progreso,
                           revisar=_revisor(dicVoz)), "kokoro"
