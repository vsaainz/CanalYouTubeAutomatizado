"""Tramos de voz y su conversión a SRT."""
import re
from dataclasses import dataclass


@dataclass
class Tramo:
    dInicio: float
    dFin: float
    strTexto: str
    iSeccion: int


def _tiempo_srt(dSegundos: float) -> str:
    iMs = round(dSegundos * 1000)
    iH, iMs = divmod(iMs, 3_600_000)
    iM, iMs = divmod(iMs, 60_000)
    iS, iMs = divmod(iMs, 1000)
    return f"{iH:02d}:{iM:02d}:{iS:02d},{iMs:03d}"


def tramos_a_srt(lstTramos: list[Tramo]) -> str:
    lstBloques = [
        f"{i}\n{_tiempo_srt(t.dInicio)} --> {_tiempo_srt(t.dFin)}\n{t.strTexto}\n"
        for i, t in enumerate(lstTramos, 1)
    ]
    return "\n".join(lstBloques)


def trocear_tramos(lstTramos: list[Tramo], iMaxPalabras: int = 7) -> list[Tramo]:
    """Parte cada frase en trozos de pocas palabras para quemarlos en el vídeo.

    El tiempo de la frase se reparte entre los trozos según sus caracteres.
    """
    lstSalida = []
    for t in lstTramos:
        lstPalabras = t.strTexto.split()
        if len(lstPalabras) <= iMaxPalabras:
            lstSalida.append(t)
            continue
        iTrozos = -(-len(lstPalabras) // iMaxPalabras)
        iTam = -(-len(lstPalabras) // iTrozos)
        lstTextos = [" ".join(lstPalabras[i:i + iTam]) for i in range(0, len(lstPalabras), iTam)]
        iCaracteres = sum(len(x) for x in lstTextos)
        dCursor, iAcumulado = t.dInicio, 0
        for i, strTexto in enumerate(lstTextos):
            iAcumulado += len(strTexto)
            dFin = t.dFin if i == len(lstTextos) - 1 else t.dInicio + (t.dFin - t.dInicio) * iAcumulado / iCaracteres
            lstSalida.append(Tramo(dCursor, dFin, strTexto, t.iSeccion))
            dCursor = dFin
    return lstSalida


# ---------- Subtítulos animados para quemar en el vídeo (estilo elegido por Victor el 8/12/2026) ----------
# Una palabra cada vez, en MAYÚSCULAS, abajo del todo, con un pequeño rebote al aparecer.
# Las palabras largas (7 letras o más) salen en amarillo para dar ritmo.
# Fuente: Montserrat ExtraBold (archivo estático sacado de la Montserrat variable de plantilla_miniatura).
_CABECERA_ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Palabra,Montserrat ExtraBold,110,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,7,3,2,80,80,90,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
_AMARILLO_ASS = "&H0000E5FF"
_REBOTE_ASS = "\\fscx60\\fscy60\\t(0,80,\\fscx112\\fscy112)\\t(80,140,\\fscx100\\fscy100)"


def _tiempo_ass(dSegundos: float) -> str:
    iCs = round(max(0.0, dSegundos) * 100)
    iH, iCs = divmod(iCs, 360_000)
    iM, iCs = divmod(iCs, 6_000)
    iS, iCs = divmod(iCs, 100)
    return f"{iH}:{iM:02d}:{iS:02d}.{iCs:02d}"


def palabras_de_tramo(t: Tramo) -> list[tuple[float, float, str]]:
    """Reparte el tiempo de un tramo entre sus palabras según su longitud.

    La voz no da tiempos por palabra, así que se estiman: una palabra larga dura más que una corta.
    """
    lstPalabras = t.strTexto.split()
    if not lstPalabras:
        return []
    iTotal = sum(len(p) + 1 for p in lstPalabras)
    lstSalida, dCursor = [], t.dInicio
    for i, strPalabra in enumerate(lstPalabras):
        dFin = t.dFin if i == len(lstPalabras) - 1 else dCursor + (t.dFin - t.dInicio) * (len(strPalabra) + 1) / iTotal
        lstSalida.append((dCursor, dFin, strPalabra))
        dCursor = dFin
    return lstSalida


def tramos_a_ass_palabras(lstTramos: list[Tramo]) -> str:
    """Genera el .ass con una palabra cada vez, abajo y con rebote (para quemarlo con el filtro ass de ffmpeg)."""
    lstLineas = []
    for t in lstTramos:
        for dInicio, dFin, strPalabra in palabras_de_tramo(t):
            strLimpia = strPalabra.strip(".,;:¡!¿?\"'«»()…-—")
            strColor = f"\\c{_AMARILLO_ASS}" if len(strLimpia) >= 7 else ""
            strTexto = strPalabra.upper().replace("{", "(").replace("}", ")")
            lstLineas.append(f"Dialogue: 0,{_tiempo_ass(dInicio)},{_tiempo_ass(dFin)},Palabra,,0,0,0,,"
                             f"{{{_REBOTE_ASS}{strColor}}}{strTexto}")
    return _CABECERA_ASS + "\n".join(lstLineas) + "\n"


_BLOQUE_SRT = re.compile(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)\n(.*?)(?:\n\n|\n?$)", re.S)


def _segundos(lstPartes: tuple) -> float:
    iH, iM, iS, iMs = (int(x) for x in lstPartes)
    return iH * 3600 + iM * 60 + iS + iMs / 1000


def tramos_desde_srt(strSrt: str, lstSecciones) -> list[Tramo]:
    """Reconstruye los tramos de la voz (con su sección) a partir del SRT ya generado."""
    from canalreddit.texto import dividir_frases
    lstSeccionDeFrase = [(i, f) for i, s in enumerate(lstSecciones) for f in dividir_frases(s.strTexto)]
    lstBloques = _BLOQUE_SRT.findall(strSrt.replace("\r\n", "\n"))
    if len(lstBloques) != len(lstSeccionDeFrase):
        raise ValueError(f"El SRT tiene {len(lstBloques)} frases y la historia {len(lstSeccionDeFrase)}")
    lstTramos = []
    for b, (iSeccion, strFrase) in zip(lstBloques, lstSeccionDeFrase):
        if b[8].strip() != strFrase.strip():
            raise ValueError(f"El SRT no coincide con la historia en: {strFrase[:50]}")
        lstTramos.append(Tramo(_segundos(b[0:4]), _segundos(b[4:8]), b[8].strip(), iSeccion))
    return lstTramos
