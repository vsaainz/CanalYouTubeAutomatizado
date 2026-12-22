"""Revisión de cada frase de voz con Whisper (13/12/2026, Victor oía frases cortadas y ruidos al final).

Se transcribe la frase generada y se compara con el texto que tenía que decir:
- si falta texto (frase cortada) o sobran palabras (balbuceos), se considera mala y se repite;
- se corta el audio justo después de la última palabra dicha (quita los ruidos del final).
"""
import difflib
import re
import unicodedata

import numpy as np

_modelo = {}
MARGEN_FINAL = 0.18   # segundos que se dejan tras la última palabra
PARECIDO_MINIMO = 0.85


def _numeros_a_letras(strTexto: str) -> str:
    """Whisper escribe «14» donde el texto dice «catorce»: se pasan los números a letras antes de comparar."""
    try:
        from num2words import num2words
    except ImportError:
        return strTexto
    return re.sub(r"\d+", lambda m: num2words(int(m.group()), lang="es"), strTexto.replace(".", " ").replace(",", " "))


def _normalizar(strTexto: str) -> list[str]:
    strTexto = unicodedata.normalize("NFD", _numeros_a_letras(strTexto).lower())
    strTexto = "".join(c for c in strTexto if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z0-9ñ]+", strTexto)


def parecido(strEsperado: str, strOido: str) -> float:
    return difflib.SequenceMatcher(None, _normalizar(strEsperado), _normalizar(strOido)).ratio()


def final_completo(strEsperado: str, strOido: str) -> bool:
    """Alguna de las 2 últimas palabras que tenía que decir aparece entre las 3 últimas oídas (detecta frases
    cortadas; con 2 se toleran nombres que Whisper escribe distinto, como «Lleida» → «Lérida»)."""
    lstEsp, lstOido = _normalizar(strEsperado), _normalizar(strOido)
    if not lstEsp:
        return True
    return bool(lstOido) and any(difflib.SequenceMatcher(None, e, p).ratio() >= 0.75
                                 for e in lstEsp[-2:] for p in lstOido[-3:])


def _whisper():
    if "m" not in _modelo:
        from faster_whisper import WhisperModel
        _modelo["m"] = WhisperModel("small", device="cpu", compute_type="int8")
    return _modelo["m"]


def revisar(arrAudio: np.ndarray, iFrecuencia: int, strTexto: str) -> tuple[bool, np.ndarray, str]:
    """Devuelve (buena, audio recortado tras la última palabra, texto oído)."""
    import librosa
    arr16 = librosa.resample(arrAudio.astype(np.float32), orig_sr=iFrecuencia, target_sr=16000)
    lstSeg, _ = _whisper().transcribe(arr16, language="es", word_timestamps=True, beam_size=1,
                                      condition_on_previous_text=False, vad_filter=False)
    # Sin initial_prompt con el texto: Whisper «oiría» lo esperado aunque la frase esté cortada
    lstPalabras = [p for s in lstSeg for p in (s.words or [])]
    strOido = " ".join(p.word.strip() for p in lstPalabras)
    bBuena = parecido(strTexto, strOido) >= PARECIDO_MINIMO and final_completo(strTexto, strOido)
    if lstPalabras:
        iFin = min(len(arrAudio), int((lstPalabras[-1].end + MARGEN_FINAL) * iFrecuencia))
        arrAudio = arrAudio[:iFin]
    return bBuena, arrAudio, strOido
