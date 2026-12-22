"""Genera por adelantado la miniatura de cada historia escrita que aún no tiene vídeo.

Uso: python miniaturas_pendientes.py          (las que no tienen miniatura o tienen la historia más nueva)
     python miniaturas_pendientes.py --todas  (las rehace todas)

Usa un fotograma de un gameplay al azar (no demasiado claro) como fondo. Cuando la cola monte el vídeo,
generar.py respeta esta miniatura si es más nueva que historia.json.
"""
import glob
import os
import random
import sys

from canalreddit import gameplay
from canalreddit.config import RUTA_PROYECTO
from canalreddit.historia import cargar_historia
from canalreddit.miniatura import generar_miniatura
from generar import extraer_fotograma


def pendientes(strSalida: str, bTodas: bool) -> list[str]:
    lstCarpetas = []
    for strCarpeta in sorted(glob.glob(os.path.join(strSalida, "????-??-??*"))):
        strHistoria = os.path.join(strCarpeta, "historia.json")
        strMiniatura = os.path.join(strCarpeta, "miniatura.jpg")
        if not os.path.exists(strHistoria) or os.path.exists(os.path.join(strCarpeta, "video.mp4")):
            continue
        if bTodas or not os.path.exists(strMiniatura) or os.path.getmtime(strMiniatura) < os.path.getmtime(strHistoria):
            lstCarpetas.append(strCarpeta)
    return lstCarpetas


def fondo_al_azar(strCarpetaGameplay: str, strSalida: str, rnd: random.Random) -> None:
    lstClips = glob.glob(os.path.join(strCarpetaGameplay, "*.mp4"))
    for _ in range(20):
        strClip = rnd.choice(lstClips)
        dDuracion = gameplay.duracion_media(strClip)
        dSegundo = rnd.uniform(60, max(61, dDuracion - 60))
        if gameplay.brillo_medio(strClip, dSegundo, 10, iMuestras=3) <= gameplay.BRILLO_MAXIMO:
            extraer_fotograma(strClip, dSegundo, strSalida)
            return
    raise RuntimeError("no encuentro un fotograma de gameplay que no sea demasiado claro")


def main() -> int:
    bTodas = "--todas" in sys.argv
    strSalida = str(RUTA_PROYECTO / "salida")
    rnd = random.Random()
    iHechas = 0
    for strCarpeta in pendientes(strSalida, bTodas):
        try:
            h = cargar_historia(os.path.join(strCarpeta, "historia.json"))
            strFondo = os.path.join(strCarpeta, "fondo.png")
            fondo_al_azar(str(RUTA_PROYECTO / "gameplay"), strFondo, rnd)
            generar_miniatura(h.strTextoMiniatura, h.lstPalabrasRojas, h.strEtiqueta, strFondo,
                              os.path.join(strCarpeta, "miniatura.jpg"))
            iHechas += 1
            print(f"{os.path.basename(strCarpeta)}: miniatura hecha", flush=True)
        except Exception as ex:  # noqa: BLE001 - que una historia rota no pare las demás
            print(f"{os.path.basename(strCarpeta)}: ERROR {ex}", flush=True)
    print(f"Hechas: {iHechas}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
