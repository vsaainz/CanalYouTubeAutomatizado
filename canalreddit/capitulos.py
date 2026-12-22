"""Capítulos y descripción de YouTube."""
from canalreddit.historia import Historia, Seccion
from canalreddit.subtitulos import Tramo

AVISO_FINAL = "Historia narrada inspirada en el formato de Reddit."


def _marca(dSegundos: float) -> str:
    iTotal = int(dSegundos)
    iH, iResto = divmod(iTotal, 3600)
    iM, iS = divmod(iResto, 60)
    return f"{iH}:{iM:02d}:{iS:02d}" if iH else f"{iM}:{iS:02d}"


def crear_capitulos(lstSecciones: list[Seccion], lstTramos: list[Tramo]) -> str:
    lstLineas = []
    for i, sec in enumerate(lstSecciones):
        lstInicios = [t.dInicio for t in lstTramos if t.iSeccion == i]
        dInicio = 0.0 if i == 0 else (min(lstInicios) if lstInicios else None)
        if dInicio is not None:
            lstLineas.append(f"{_marca(dInicio)} {sec.strNombre}")
    return "\n".join(lstLineas)


def componer_descripcion(h: Historia, strCapitulos: str) -> str:
    strCredito = f"\n\n{h.strCredito}" if h.strCredito else ""
    return f"{h.strResumen}\n\n{strCapitulos}{strCredito}\n\n{AVISO_FINAL}"
