"""Muestras de Chatterbox con distintos ajustes para comparar naturalidad (voz\muestra_ajustes_*.wav)."""
import os, sys
import numpy as np
import soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from canalreddit.voz import _generador_chatterbox, _recortar_silencio, FRECUENCIA  # noqa: E402
from canalreddit.texto import dividir_frases  # noqa: E402

TEXTO = ("Nunca pensé que contaría esto en internet, pero necesito saber si fui yo la que se pasó. "
         "Mi cuñada lleva años diciendo que soy la oveja negra de la familia. "
         "El domingo pasado, delante de todos, anunció que su boda sería en mi casa. "
         "No me lo preguntó. Lo anunció. "
         "Y cuando dije que no, mi propio hermano me miró como si le hubiera dado una bofetada. "
         "¿Qué habríais hecho vosotros?")
VARIANTES = {"actual": (0.5, 0.5, [0.25] * 7), "b": (0.6, 0.35, None), "c": (0.7, 0.3, None)}
PAUSAS = [0.35, 0.3, 0.4, 0.2, 0.3, 0.5, 0.0]
for strNombre, (dExag, dCfg, lstPausas) in VARIANTES.items():
    generar = _generador_chatterbox({"referencia": "voz/referencia_ef_dora.wav", "exaggeration": dExag, "cfg_weight": dCfg})
    lstAudio = []
    for i, strFrase in enumerate(dividir_frases(TEXTO)):
        lstAudio.append(_recortar_silencio(np.asarray(generar(strFrase), dtype=np.float32)))
        lstAudio.append(np.zeros(int((lstPausas or PAUSAS)[i] * FRECUENCIA), dtype=np.float32))
    sf.write(f"voz/muestra_ajustes_{strNombre}.wav", np.concatenate(lstAudio), FRECUENCIA)
    print("hecha", strNombre, flush=True)
