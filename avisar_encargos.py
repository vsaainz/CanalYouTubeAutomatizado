"""Manda a Telegram el progreso de los encargos: un mensaje por cada historia nueva escrita.

Uso: python avisar_encargos.py [total]   (total: encargos del lote, si ya hay alguno escrito; corre hasta que no quedan encargos; revisa cada 5 min)
"""
import json
import os
import sys
import time

import huecos
from canalreddit.aviso import enviar_telegram
from canalreddit.config import RUTA_PROYECTO

RUTA_ENCARGOS = str(RUTA_PROYECTO / "competencia" / "encargos.json")
SALIDA = str(RUTA_PROYECTO / "salida")
ESPERA = 300


def pendientes() -> list[dict]:
    return huecos.encargos_pendientes(RUTA_ENCARGOS, SALIDA)


def titulo_hecho(strVideo: str) -> tuple[str, str]:
    """Carpeta y título de la historia escrita para ese encargo."""
    for strDia in sorted(os.listdir(SALIDA)):
        strRuta = os.path.join(SALIDA, strDia, "historia.json")
        try:
            dic = json.load(open(strRuta, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if dic.get("inspirado_en") == strVideo:
            return strDia, dic.get("titulo", "")
    return "", ""


def avisar(strTexto: str) -> None:
    enviar_telegram(strTexto)
    print(time.strftime("%H:%M"), strTexto, flush=True)


def main() -> None:
    setPendientes = {e["video"] for e in pendientes()}
    iTotal = max(len(setPendientes), int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    avisar(f"📝 LoMejorDeReddit: llevo {iTotal - len(setPendientes)}/{iTotal} encargos escritos. Te aviso con cada uno.")
    while setPendientes:
        time.sleep(ESPERA)
        lstAhora = pendientes()
        setAhora = {e["video"] for e in lstAhora}
        iHechos = iTotal - len(setPendientes)
        for strVideo in sorted(setPendientes - setAhora):
            strDia, strTitulo = titulo_hecho(strVideo)
            iHechos += 1
            avisar(f"✅ Encargo {iHechos}/{iTotal} escrito ({strDia}): {strTitulo}")
        setNuevos = setAhora - setPendientes
        if setNuevos:
            iTotal += len(setNuevos)
            avisar(f"➕ {len(setNuevos)} encargos nuevos; ahora son {iTotal} en total.")
        setPendientes = setAhora
    avisar(f"🎉 Todos los encargos escritos ({iTotal}/{iTotal}). La cola los irá convirtiendo en vídeos.")


if __name__ == "__main__":
    main()
