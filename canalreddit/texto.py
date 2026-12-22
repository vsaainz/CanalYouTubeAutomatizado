"""División del guion en frases aptas para XTTS (máx. 250 caracteres)."""
import re

_FIN_FRASE = re.compile(r"(?<=[.!?…])\s+")


def _partir_larga(strFrase: str, iMax: int) -> list[str]:
    lstTrozos = []
    while len(strFrase) > iMax:
        strVentana = strFrase[: iMax + 1]
        iCorte = max(strVentana.rfind(c) for c in ",;:")
        if iCorte > 0:
            iCorte += 1  # el signo se queda en el trozo
        else:
            iCorte = strVentana.rfind(" ")
            if iCorte <= 0:
                iCorte = iMax
        lstTrozos.append(strFrase[:iCorte].strip())
        strFrase = strFrase[iCorte:].strip()
    if strFrase:
        lstTrozos.append(strFrase)
    return lstTrozos


def dividir_frases(strTexto: str, iMax: int = 250) -> list[str]:
    lstFrases = []
    for strFrase in _FIN_FRASE.split(strTexto.strip()):
        strFrase = " ".join(strFrase.split())
        if strFrase:
            lstFrases.extend(_partir_larga(strFrase, iMax))
    return lstFrases
