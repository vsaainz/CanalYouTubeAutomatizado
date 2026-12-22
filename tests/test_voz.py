import wave, pytest
import numpy as np
from canalreddit.historia import Seccion
from canalreddit.voz import sintetizar, duracion_razonable

LST_SEC = [Seccion("Historia", "Mi cuñada vino a casa sin avisar. Yo no sabía qué decirle."),
           Seccion("Actualización 1", "Al final se fue. Nunca volvió a llamar.")]

def _comprobar(strWav, lstTramos):
    with wave.open(strWav) as w:
        dDur = w.getnframes() / w.getframerate()
    assert abs(dDur - lstTramos[-1].dFin) <= 0.1
    assert all(a.dFin <= b.dInicio for a, b in zip(lstTramos, lstTramos[1:]))
    assert [t.iSeccion for t in lstTramos] == [0, 0, 1, 1]
    assert lstTramos[2].dInicio - lstTramos[1].dFin >= 0.99

def test_duracion_razonable():
    assert duracion_razonable(100, 6.0)
    assert not duracion_razonable(100, 40.0)   # se ha ido de madre
    assert not duracion_razonable(100, 0.5)    # se ha comido el texto

@pytest.mark.lento
def test_sintetiza_kokoro(tmp_path):
    strWav = str(tmp_path / "voz.wav")
    lstTramos, strMotor = sintetizar(LST_SEC, {"motor": "kokoro", "voz_kokoro": "ef_dora"}, strWav)
    assert strMotor == "kokoro"
    _comprobar(strWav, lstTramos)

@pytest.mark.lento
def test_sintetiza_chatterbox(tmp_path):
    strWav = str(tmp_path / "voz.wav")
    lstTramos, strMotor = sintetizar(LST_SEC, {"motor": "chatterbox", "referencia": "salida/_pruebas/kokoro_ef_dora.wav", "voz_kokoro": "ef_dora"}, strWav)
    assert strMotor == "chatterbox-cpu"
    _comprobar(strWav, lstTramos)

@pytest.mark.lento
def test_reserva_si_falla_chatterbox(tmp_path):
    strWav = str(tmp_path / "voz.wav")
    lstTramos, strMotor = sintetizar(LST_SEC, {"motor": "chatterbox", "referencia": "no_existe.wav", "voz_kokoro": "ef_dora"}, strWav)
    assert strMotor == "kokoro"
    _comprobar(strWav, lstTramos)

def test_duracion_razonable_detecta_audio_cortado():
    assert not duracion_razonable(250, 7.0)   # 36 car/s: se ha comido texto
    assert duracion_razonable(250, 15.0)

def test_elige_el_intento_mas_cercano(tmp_path):
    from canalreddit import voz
    import numpy as np
    lstDuraciones = iter([0.5, 40.0, 1.0])  # ninguno sano: el más cercano a lo esperado es 1,0 s
    def generar(strFrase):
        return np.ones(int(next(lstDuraciones) * voz.FRECUENCIA), dtype=np.float32) * 0.5
    lstTramos = voz._sintetizar_con(generar, [Seccion("H", "a" * 99 + ".")], str(tmp_path / "v.wav"), iMaxMalas=5)
    assert abs((lstTramos[0].dFin - lstTramos[0].dInicio) - 1.0) < 0.15

def test_demasiadas_frases_malas_falla(tmp_path):
    from canalreddit import voz
    import numpy as np
    generar = lambda s: np.ones(int(0.1 * voz.FRECUENCIA), dtype=np.float32) * 0.5
    with pytest.raises(RuntimeError, match="frases"):
        voz._sintetizar_con(generar, [Seccion("H", "Una frase bastante larga para que no cuadre. " * 3)], str(tmp_path / "v.wav"), iMaxMalas=2)

def test_referencia_relativa_al_proyecto():
    from canalreddit import voz
    assert voz.ruta_referencia("voz/referencia_ef_dora.wav").endswith("CanalReddit\voz\referencia_ef_dora.wav") or \
           voz.ruta_referencia("voz/referencia_ef_dora.wav").replace("\\", "/").endswith("CanalReddit/voz/referencia_ef_dora.wav")

def test_informa_progreso(tmp_path):
    from canalreddit import voz
    import numpy as np
    lstAvances = []
    generar = lambda s: np.ones(int(0.065 * len(s) * voz.FRECUENCIA), dtype=np.float32) * 0.5
    voz._sintetizar_con(generar, LST_SEC, str(tmp_path / "v.wav"), progreso=lambda i, n: lstAvances.append((i, n)))
    assert lstAvances == [(1, 4), (2, 4), (3, 4), (4, 4)]


from datetime import date
from canalreddit.voz import voz_del_dia, voz_para

ROTACION = {"voz": {"motor": "chatterbox", "referencia": "voz/referencia_ef_dora.wav", "voz_kokoro": "ef_dora"},
            "inicio_rotacion": "2026-12-13", "dias_por_voz": 3,
            "rotacion_voces": [
                {"nombre": "alex", "narrador": "hombre", "referencia": "voz/referencia_em_alex.wav", "voz_kokoro": "em_alex"},
                {"nombre": "dora", "narrador": "mujer", "referencia": "voz/referencia_ef_dora.wav", "voz_kokoro": "ef_dora"},
                {"nombre": "santa", "narrador": "hombre", "referencia": "voz/referencia_em_santa.wav", "voz_kokoro": "em_santa"}]}


def test_voz_del_dia_cambia_cada_3_dias():
    lstNombres = [voz_del_dia(ROTACION, date(2026, 12, d))["nombre"] for d in range(13, 26)]
    assert lstNombres == ["alex"] * 3 + ["dora"] * 3 + ["santa"] * 3 + ["alex"] * 3 + ["dora"]


def test_voz_para_usa_la_del_dia_si_cuadra_el_narrador():
    dicVoz = voz_para(ROTACION, "hombre", date(2026, 12, 19))
    assert dicVoz["voz_kokoro"] == "em_santa" and dicVoz["motor"] == "chatterbox"


def test_voz_para_respeta_el_genero_del_narrador():
    assert voz_para(ROTACION, "mujer", date(2026, 12, 13))["voz_kokoro"] == "ef_dora"
    assert voz_para(ROTACION, "hombre", date(2026, 12, 16))["voz_kokoro"] in ("em_alex", "em_santa")


def test_sin_rotacion_usa_la_voz_fija():
    dicConfig = {"voz": ROTACION["voz"]}
    assert voz_para(dicConfig, "hombre", date(2026, 12, 20)) == ROTACION["voz"]


import random
from canalreddit.voz import ajustes_chatterbox, pausa_tras, finales_de_parrafo


def test_ajustes_chatterbox_por_defecto_y_desde_config():
    assert ajustes_chatterbox({}) == {"exaggeration": 0.5, "cfg_weight": 0.5, "temperature": 0.8}
    assert ajustes_chatterbox({"exaggeration": 0.6, "cfg_weight": 0.35})["cfg_weight"] == 0.35


def test_pausa_depende_de_la_puntuacion():
    rnd = random.Random(1)
    assert pausa_tras("¿Qué habríais hecho?", False, rnd) > pausa_tras("Lo anunció.", False, rnd) - 0.1
    lstNormales = [pausa_tras("Lo anunció.", False, random.Random(i)) for i in range(50)]
    assert 0.2 <= min(lstNormales) < max(lstNormales) <= 0.45  # varía, no es siempre igual
    assert pausa_tras("Fin del párrafo.", True, random.Random(2)) >= 0.6


def test_finales_de_parrafo():
    strTexto = "Uno. Dos.\n\nTres. Cuatro. Cinco.\n\nSeis."
    assert finales_de_parrafo(strTexto) == [False, True, False, False, True, True]


def test_pausas_entre_frases_varian(tmp_path):
    from canalreddit import voz
    generar = lambda strFrase: np.ones(int(voz.SEGUNDOS_POR_CARACTER * len(strFrase) * voz.FRECUENCIA), dtype=np.float32)
    strTexto = "Primera frase de prueba. Segunda frase de prueba. ¿Tercera frase?\n\nCuarta frase de prueba. Quinta frase."
    lstTramos = voz._sintetizar_con(generar, [Seccion("H", strTexto)], str(tmp_path / "v.wav"))
    lstPausas = [round(b.dInicio - a.dFin, 3) for a, b in zip(lstTramos, lstTramos[1:])]
    assert len(set(lstPausas)) > 1
    assert lstPausas[2] >= 0.6  # tras el fin de párrafo


def test_hilos_de_voz_salen_de_la_cola(monkeypatch):
    from canalreddit.voz import hilos_torch
    monkeypatch.setenv("CANAL_HILOS", "4")
    assert hilos_torch() == 4
    monkeypatch.delenv("CANAL_HILOS")
    assert hilos_torch() >= 1
