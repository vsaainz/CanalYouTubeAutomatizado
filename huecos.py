"""Qué historias faltan por escribir (de mañana a `producir_hasta`, `videos_por_dia` por día).

Uso: python huecos.py [N]   → imprime los N primeros huecos con la voz y el narrador que tocan,
                              y cuántas historias hay ya escritas esperando a la cola,
                              más los encargos de la zona de competidores del panel.
"""
import glob
import json
import os
import sys
from datetime import date, timedelta

from canalreddit.config import RUTA_PROYECTO, cargar_config
from canalreddit.historia import MAX_PALABRAS
from canalreddit.voz import voz_del_dia

PALABRAS_POR_MINUTO = 164  # ritmo de la voz
PALABRAS_SIN_DURACION = 5800


def duraciones_catalogo(strCarpetaCanales: str) -> dict[str, int]:
    """Id de vídeo → segundos, de los catálogos de competidores.py (por si el encargo no trae la duración)."""
    dicDur = {}
    for strRuta in glob.glob(os.path.join(strCarpetaCanales, "*.json")):
        try:
            for dicVideo in json.load(open(strRuta, encoding="utf-8")).get("videos") or []:
                dicDur[dicVideo["id"]] = int(dicVideo.get("duracion") or 0)
        except (OSError, ValueError, AttributeError, KeyError):
            continue
    return dicDur


def palabras_objetivo(iDuracionS: int) -> int:
    """Palabras para que el vídeo dure como el del competidor (dentro de los límites del validador)."""
    if not iDuracionS:
        return PALABRAS_SIN_DURACION
    return max(3500, min(MAX_PALABRAS - 500, round(iDuracionS / 60 * PALABRAS_POR_MINUTO / 100) * 100))


def huecos(strSalida: str, dicConfig: dict, fHoy: date) -> list[str]:
    fFin = date.fromisoformat(dicConfig["producir_hasta"])
    lstHuecos = []
    fDia = fHoy + timedelta(days=1)
    while fDia <= fFin:
        for iOrden in range(1, dicConfig.get("videos_por_dia", 1) + 1):
            strId = fDia.isoformat() + ("" if iOrden == 1 else f"_{iOrden}")
            if not os.path.exists(os.path.join(strSalida, strId, "historia.json")):
                lstHuecos.append(strId)
        fDia += timedelta(days=1)
    return lstHuecos


def en_espera(strSalida: str, fHoy: date) -> int:
    iTotal = 0
    for strId in os.listdir(strSalida):
        strCarpeta = os.path.join(strSalida, strId)
        if (strId[:10] > fHoy.isoformat() and os.path.exists(os.path.join(strCarpeta, "historia.json"))
                and not os.path.exists(os.path.join(strCarpeta, "url.txt"))):
            iTotal += 1
    return iTotal


def encargos_pendientes(strRutaEncargos: str, strSalida: str) -> list[dict]:
    """Vídeos de la competencia que Victor marcó con «+» y para los que aún no hay historia inspirada en ellos."""
    try:
        lstEncargos = json.load(open(strRutaEncargos, encoding="utf-8"))
    except (OSError, ValueError):
        return []
    setHechos = set()
    for strHistoria in glob.glob(os.path.join(strSalida, "*", "historia.json")):
        try:
            strVideo = json.load(open(strHistoria, encoding="utf-8")).get("inspirado_en")
        except (OSError, ValueError):
            continue
        if strVideo:
            setHechos.add(strVideo)
    return [e for e in lstEncargos if e.get("video") not in setHechos]


if __name__ == "__main__":
    dicConfig = cargar_config()
    strSalida = str(RUTA_PROYECTO / "salida")
    iN = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    fHoy = date.today()
    print(f"En espera (escritas sin subir): {en_espera(strSalida, fHoy)}")
    lstEncargos = encargos_pendientes(str(RUTA_PROYECTO / "competencia" / "encargos.json"), strSalida)
    print(f"Encargos pendientes (escribir primero, inspirados en estas premisas): {len(lstEncargos)}")
    dicDur = duraciones_catalogo(str(RUTA_PROYECTO / "competencia" / "canales")) if lstEncargos else {}
    for dicEncargo in lstEncargos:
        iDur = dicEncargo.get("duracion") or dicDur.get(dicEncargo["video"], 0)
        iPalabras = palabras_objetivo(iDur)
        print(f"  encargo video={dicEncargo['video']}  palabras≈{iPalabras} (±300, dura {round(iDur / 60)} min)"
              f"  canal={dicEncargo.get('canal', '')}  titulo={dicEncargo.get('titulo', '')}")
    for strId in huecos(strSalida, dicConfig, fHoy)[:iN]:
        dicVoz = voz_del_dia(dicConfig, date.fromisoformat(strId[:10]))
        print(f"{strId}  voz={dicVoz['nombre']}  narrador={dicVoz['narrador']}")
