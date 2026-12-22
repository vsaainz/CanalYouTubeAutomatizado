import json
from canalreddit.estado import escribir_estado, leer_estado, FASES

def test_escribe_y_lee(tmp_path):
    escribir_estado(str(tmp_path), "voz", 42.5, "Frase 92 de 220")
    dic = leer_estado(str(tmp_path))
    assert dic["fase"] == "voz" and dic["porcentaje"] == 42.5 and dic["detalle"] == "Frase 92 de 220"
    assert dic["fases_hechas"] == ["historia"]

def test_conserva_inicio(tmp_path):
    escribir_estado(str(tmp_path), "historia")
    strInicio = leer_estado(str(tmp_path))["inicio"]
    escribir_estado(str(tmp_path), "montaje", 10)
    assert leer_estado(str(tmp_path))["inicio"] == strInicio

def test_error_guarda_fase_fallida(tmp_path):
    escribir_estado(str(tmp_path), "montaje", 50)
    escribir_estado(str(tmp_path), "error", strError="ffmpeg falló")
    dic = leer_estado(str(tmp_path))
    assert dic["fase"] == "error" and dic["error"] == "ffmpeg falló" and dic["fase_fallida"] == "montaje"

def test_sin_estado_devuelve_none(tmp_path):
    assert leer_estado(str(tmp_path)) is None

def test_fases_en_orden():
    assert FASES == ["historia", "voz", "gameplay", "miniatura", "montaje", "comprobaciones", "subida", "programado"]

def test_inicio_fase_se_conserva_en_la_misma_fase(tmp_path):
    escribir_estado(str(tmp_path), "voz", 1)
    strInicioFase = leer_estado(str(tmp_path))["inicio_fase"]
    escribir_estado(str(tmp_path), "voz", 50)
    assert leer_estado(str(tmp_path))["inicio_fase"] == strInicioFase
    escribir_estado(str(tmp_path), "montaje", 0)
    assert "inicio_fase" in leer_estado(str(tmp_path))

def test_guarda_pid(tmp_path):
    import os
    escribir_estado(str(tmp_path), "voz", 5)
    assert leer_estado(str(tmp_path))["pid"] == os.getpid()
