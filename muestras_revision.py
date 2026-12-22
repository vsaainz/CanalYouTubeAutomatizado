"""Muestras A/B para Victor (13/12/2026): mismas frases con la voz actual y con la nueva (ajustes «b» elegidos
el 9/12 + temperatura 0,6 + revisión con Whisper). Manda los dos audios por Telegram.
Uso: python muestras_revision.py [carpeta_dia] [primera_frase] [n_frases]
"""
import os
import subprocess
import sys
import time

import numpy as np
import soundfile as sf

from canalreddit import aviso, revision_voz
from canalreddit.historia import cargar_historia
from canalreddit.texto import dividir_frases
from canalreddit.voz import FRECUENCIA, _generador_chatterbox, _recortar_silencio, comprimir_silencios_internos

RUTA = os.path.dirname(os.path.abspath(__file__))


def main() -> None:
    strCarpeta = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RUTA, "salida", "2026-12-28")
    iDesde = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    iN = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    h = cargar_historia(os.path.join(strCarpeta, "historia.json"))
    lstFrases = [f for s in h.lstSecciones for f in dividir_frases(s.strTexto)][iDesde:iDesde + iN]
    strRef = "voz/referencia_ef_dora.wav" if h.strNarrador == "mujer" else "voz/referencia_em_alex.wav"
    strSalida = os.path.join(RUTA, "voz", "muestras_revision")
    os.makedirs(strSalida, exist_ok=True)
    pausa = np.zeros(int(0.3 * FRECUENCIA), np.float32)
    lstInforme = []

    for strNombre, dicAjustes, bRevisar in (
            ("A_actual", {"exaggeration": 0.5, "cfg_weight": 0.5, "temperature": 0.8}, False),
            ("B_nueva", {"exaggeration": 0.6, "cfg_weight": 0.35, "temperature": 0.6}, True)):
        generar = _generador_chatterbox({"referencia": strRef, **dicAjustes})
        lstAudio, iRepetidas, dInicio = [], 0, time.time()
        for strFrase in lstFrases:
            arrMejor = None
            for iIntento in range(3 if bRevisar else 1):
                arr = comprimir_silencios_internos(_recortar_silencio(np.asarray(generar(strFrase), np.float32)))
                if not bRevisar:
                    arrMejor = arr
                    break
                bBuena, arr, strOido = revision_voz.revisar(arr, FRECUENCIA, strFrase)
                arrMejor = arr if arrMejor is None or bBuena else arrMejor
                if bBuena:
                    break
                iRepetidas += 1
                print(f"repetida: «{strFrase[:50]}» -> oído «{strOido[:50]}»", flush=True)
            lstAudio += [arrMejor, pausa]
        strWav = os.path.join(strSalida, f"{strNombre}.wav")
        sf.write(strWav, np.concatenate(lstAudio), FRECUENCIA)
        strMp3 = strWav[:-4] + ".mp3"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", strWav, "-b:a", "128k", strMp3], check=True)
        lstInforme.append((strNombre, strMp3, iRepetidas, time.time() - dInicio))
        print(f"{strNombre}: {time.time() - dInicio:.0f} s, frases repetidas {iRepetidas}", flush=True)

    for strNombre, strMp3, iRep, dSeg in lstInforme:
        strTexto = ("🅰️ VOZ ACTUAL (como ahora)" if strNombre.startswith("A") else
                    f"🅱️ VOZ NUEVA (tus ajustes + revisión Whisper; {iRep} frases repetidas por mal)")
        aviso.enviar_audio_telegram(strMp3, f"{strTexto}\nMismas {len(lstFrases)} frases del vídeo del 28/12.")


if __name__ == "__main__":
    main()
