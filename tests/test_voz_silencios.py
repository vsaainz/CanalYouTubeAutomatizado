import numpy as np

from canalreddit.voz import FRECUENCIA, comprimir_silencios_internos


def _tono(dSeg):
    t = np.arange(int(dSeg * FRECUENCIA)) / FRECUENCIA
    return (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def test_acorta_silencio_largo_en_mitad_de_frase():
    arr = np.concatenate([_tono(1.0), np.zeros(int(3.8 * FRECUENCIA), np.float32), _tono(1.0)])
    dDur = len(comprimir_silencios_internos(arr)) / FRECUENCIA
    assert 2.2 < dDur < 2.5


def test_respeta_pausas_cortas():
    arr = np.concatenate([_tono(1.0), np.zeros(int(0.5 * FRECUENCIA), np.float32), _tono(1.0)])
    assert len(comprimir_silencios_internos(arr)) == len(arr)
