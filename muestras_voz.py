"""Genera muestras de voz en voz\ para que Victor elija.

Kokoro: voces de serie en español (Apache 2.0).
Chatterbox: clona la voz a partir de una referencia generada con Kokoro
(o voz\victor.wav si existe). Nunca se usa la voz de un tercero.
"""
import os
import sys

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from canalreddit.historia import Seccion  # noqa: E402
from canalreddit.voz import sintetizar, _generador_kokoro, FRECUENCIA  # noqa: E402

PARRAFO = ("Nunca pensé que contaría esto en internet, pero necesito saber si fui yo la que se pasó. "
           "Mi cuñada lleva años diciendo que soy la oveja negra de la familia. El domingo pasado, "
           "delante de todos, anunció que su boda sería en mi casa. No me lo preguntó. Lo anunció. "
           "Y cuando dije que no, mi propio hermano me miró como si le hubiera dado una bofetada. "
           "¿Qué habríais hecho vosotros?")
REFERENCIA = ("Hola a todos, bienvenidos a una nueva historia de Reddit. Hoy os traigo un caso que "
              "me ha dejado sin palabras, así que poneos cómodos.")

os.makedirs("voz", exist_ok=True)
lstSec = [Seccion("Historia", PARRAFO)]
for strVoz in ["ef_dora", "em_alex", "em_santa"]:
    sintetizar(lstSec, {"motor": "kokoro", "voz_kokoro": strVoz}, f"voz/muestra_kokoro_{strVoz}.wav")
    arrRef = _generador_kokoro({"voz_kokoro": strVoz})(REFERENCIA)
    sf.write(f"voz/referencia_{strVoz}.wav", arrRef, FRECUENCIA)
    print("hecha", strVoz, flush=True)
lstRefs = [("ef_dora", "voz/referencia_ef_dora.wav"), ("em_alex", "voz/referencia_em_alex.wav")]
if os.path.exists("voz/victor.wav"):
    lstRefs.append(("victor", "voz/victor.wav"))
for strNombre, strRef in lstRefs:
    _, strMotor = sintetizar(lstSec, {"motor": "chatterbox", "referencia": strRef, "voz_kokoro": "ef_dora"},
                             f"voz/muestra_chatterbox_{strNombre}.wav")
    print("hecha chatterbox", strNombre, strMotor, flush=True)
