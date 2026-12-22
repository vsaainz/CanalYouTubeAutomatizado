import json, os, shutil
from datetime import date
import pytest
import generar
from canalreddit.subtitulos import Tramo

HOY = date(2026, 12, 7)

@pytest.fixture
def entorno(tmp_path, monkeypatch):
    strDia = tmp_path / "salida" / "2026-12-08"
    strDia.mkdir(parents=True)
    shutil.copy("tests/ejemplos/historia_ok.json", strDia / "historia.json")
    (tmp_path / "gameplay").mkdir()
    (tmp_path / "gameplay" / "A.mp4").write_bytes(b"x")
    (tmp_path / "historial.json").write_text('{"clips": {}, "titulos": [], "vetados": []}', encoding="utf-8")
    lstAvisos = []
    monkeypatch.setattr(generar.aviso, "enviar_telegram", lambda t, f=None: lstAvisos.append(t))
    def falso_sintetizar(lstSec, dicVoz, strWav, **kw):
        open(strWav, "wb").write(b"wav")
        return [Tramo(0, 600, "a", 0), Tramo(601, 1100, "b", 1), Tramo(1101, 1200, "c", 2)], "kokoro"
    monkeypatch.setattr(generar.voz, "sintetizar", falso_sintetizar)
    monkeypatch.setattr(generar.gameplay, "duracion_media", lambda r: 3600.0)
    monkeypatch.setattr(generar.gameplay, "brillo_medio", lambda r, i, d, **kw: 100.0)
    monkeypatch.setattr(generar, "extraer_fotograma", lambda clip, d, salida: shutil.copy("plantilla_miniatura/logo.png", salida))
    monkeypatch.setattr(generar.montaje, "montar", lambda c, i, v, s, **kw: open(s, "wb").write(b"mp4") and "libx264")
    monkeypatch.setattr(generar.comprobaciones, "comprobar_todo", lambda *a: [])
    dicConfig = {"voz": {}, "hora_publicacion": "18:00", "min_minutos": 17, "max_minutos": 26,
                 "dias_sin_repetir_clip": 7, "dias_conservar_video": 14}
    def ejecutar():
        return generar.generar(str(strDia), fHoy=HOY, dicConfig=dicConfig,
                               strRutaHistorial=str(tmp_path / "historial.json"),
                               strCarpetaGameplay=str(tmp_path / "gameplay"))
    return strDia, lstAvisos, ejecutar, monkeypatch, tmp_path

def test_historia_invalida_no_genera(entorno):
    strDia, lstAvisos, ejecutar, _, _ = entorno
    dic = json.load(open(strDia / "historia.json", encoding="utf-8")); dic["titulo"] = "x" * 120
    json.dump(dic, open(strDia / "historia.json", "w", encoding="utf-8"))
    assert ejecutar() == 1
    assert not (strDia / "video.mp4").exists()
    assert any("título" in a for a in lstAvisos)

def test_flujo_ok_escribe_metadatos(entorno):
    strDia, lstAvisos, ejecutar, _, tmp_path = entorno
    assert ejecutar() == 0
    dicMeta = json.load(open(strDia / "metadatos.json", encoding="utf-8"))
    assert dicMeta["fecha_publicacion"] == "2026-12-08 18:00"
    assert dicMeta["descripcion"].endswith("Historia narrada inspirada en el formato de Reddit.")
    assert "10:01 Actualización 1" in dicMeta["descripcion"]
    assert dicMeta["clip"] == "A.mp4" and dicMeta["motor_voz"] == "kokoro"
    assert (strDia / "subtitulos.srt").exists() and (strDia / "miniatura.jpg").exists()
    assert json.load(open(tmp_path / "historial.json", encoding="utf-8"))["clips"]["A.mp4"] == "2026-12-07"

def test_comprobacion_falla_avisa(entorno):
    _, lstAvisos, ejecutar, monkeypatch, _ = entorno
    monkeypatch.setattr(generar.comprobaciones, "comprobar_todo", lambda *a: ["duración 15,2 min fuera de 17–26"])
    assert ejecutar() == 1
    assert any("duración 15,2 min fuera de 17–26" in a for a in lstAvisos)

def test_clip_corto_se_usa_en_bucle(entorno):
    strDia, _, ejecutar, monkeypatch, _ = entorno
    monkeypatch.setattr(generar.gameplay, "duracion_media", lambda r: 60.0)  # mucho más corto que la voz
    assert ejecutar() == 0
    assert json.load(open(strDia / "metadatos.json", encoding="utf-8"))["clip"] == "A.mp4"

def test_limpia_salida_antigua(entorno):
    _, _, ejecutar, _, tmp_path = entorno
    strViejo = tmp_path / "salida" / "2026-11-01"
    strViejo.mkdir()
    (strViejo / "video.mp4").write_bytes(b"x"); (strViejo / "voz.wav").write_bytes(b"x")
    (strViejo / "historia.json").write_text("{}")
    ejecutar()
    assert not (strViejo / "video.mp4").exists() and not (strViejo / "voz.wav").exists()
    assert (strViejo / "historia.json").exists()

def test_fecha_publicacion_sale_de_la_carpeta(entorno):
    strDia, _, _, _, tmp_path = entorno
    # la tarea arranca pasada la medianoche: hoy ya es 8, pero la carpeta es la del 8
    assert generar.generar(str(strDia), fHoy=date(2026, 12, 8), dicConfig={"voz": {}, "hora_publicacion": "18:00", "min_minutos": 17,
            "max_minutos": 26, "dias_sin_repetir_clip": 7, "dias_conservar_video": 14},
            strRutaHistorial=str(tmp_path / "historial.json"), strCarpetaGameplay=str(tmp_path / "gameplay")) == 0
    assert json.load(open(strDia / "metadatos.json", encoding="utf-8"))["fecha_publicacion"] == "2026-12-08 18:00"

def test_carpeta_inexistente_avisa(tmp_path, monkeypatch):
    lstAvisos = []
    monkeypatch.setattr(generar.aviso, "enviar_telegram", lambda t, f=None: lstAvisos.append(t))
    assert generar.generar(str(tmp_path / "no_existe" / "2026-12-08")) == 1
    assert lstAvisos

def test_clip_corrupto_prueba_otro(entorno):
    import subprocess
    strDia, _, ejecutar, monkeypatch, tmp_path = entorno
    (tmp_path / "gameplay" / "B.mp4").write_bytes(b"x")
    def duracion(r):
        if r.endswith("A.mp4"):
            raise subprocess.CalledProcessError(1, "ffprobe")
        return 3600.0
    monkeypatch.setattr(generar.gameplay, "duracion_media", duracion)
    assert ejecutar() == 0
    assert json.load(open(strDia / "metadatos.json", encoding="utf-8"))["clip"] == "B.mp4"

def test_estado_tras_generar_ok(entorno):
    from canalreddit.estado import leer_estado
    strDia, _, ejecutar, _, _ = entorno
    assert ejecutar() == 0
    dic = leer_estado(str(strDia))
    assert dic["fase"] == "subida" and dic["porcentaje"] == 0

def test_estado_tras_fallo(entorno):
    from canalreddit.estado import leer_estado
    strDia, _, ejecutar, monkeypatch, _ = entorno
    monkeypatch.setattr(generar.comprobaciones, "comprobar_todo", lambda *a: ["negro"])
    assert ejecutar() == 1
    dic = leer_estado(str(strDia))
    assert dic["fase"] == "error" and dic["fase_fallida"] == "comprobaciones" and "negro" in dic["error"]


def test_clip_muy_claro_prueba_otro(entorno):
    strDia, _, ejecutar, monkeypatch, tmp_path = entorno
    (tmp_path / "gameplay" / "B.mp4").write_bytes(b"x")
    monkeypatch.setattr(generar.gameplay, "brillo_medio", lambda r, i, d, **kw: 186.0 if r.endswith("A.mp4") else 100.0)
    assert ejecutar() == 0
    assert json.load(open(strDia / "metadatos.json", encoding="utf-8"))["clip"] == "B.mp4"


def test_monta_con_subtitulos_cortos(entorno):
    strDia, _, ejecutar, monkeypatch, _ = entorno
    lstFiltros = []
    def falso_montar(c, i, v, s, **kw):
        lstFiltros.append(kw.get("strFiltro", ""))
        open(s, "wb").write(b"mp4")
        return "libx264"
    monkeypatch.setattr(generar.montaje, "montar", falso_montar)
    assert ejecutar() == 0
    assert (strDia / "subtitulos_video.ass").exists()
    assert "ass=" in lstFiltros[0] and "subtitulos_video.ass" in lstFiltros[0]


def test_reutiliza_la_voz_ya_hecha(entorno):
    strDia, _, ejecutar, monkeypatch, _ = entorno
    assert ejecutar() == 0
    assert json.load(open(strDia / "voz.json", encoding="utf-8"))["motor"] == "kokoro"
    def no_sintetizar(*a, **kw):
        raise AssertionError("no debía volver a generar la voz")
    monkeypatch.setattr(generar.voz, "sintetizar", no_sintetizar)
    monkeypatch.setattr(generar, "tramos_desde_srt", lambda strSrt, lstSec: [Tramo(0, 1200, "a", 0)])
    os.remove(strDia / "metadatos.json")
    assert ejecutar() == 0
    assert json.load(open(strDia / "metadatos.json", encoding="utf-8"))["motor_voz"] == "kokoro"


def test_usa_la_voz_de_la_rotacion(entorno):
    strDia, _, ejecutar, monkeypatch, _ = entorno
    lstVoces = []
    def falso(lstSec, dicVoz, strWav, **kw):
        lstVoces.append(dicVoz)
        open(strWav, "wb").write(b"wav")
        return [Tramo(0, 1200, "a", 0)], "chatterbox-cpu"
    monkeypatch.setattr(generar.voz, "sintetizar", falso)
    monkeypatch.setattr(generar.voz, "voz_para", lambda dicConfig, strNarrador, fFecha: {"voz_kokoro": f"{strNarrador}-{fFecha}"})
    assert ejecutar() == 0
    assert lstVoces[0]["voz_kokoro"] == "mujer-2026-12-08"


def test_segundo_video_del_dia_va_a_otra_hora():
    dicConfig = {"hora_publicacion": "18:00", "horas_publicacion": ["18:00", "21:00", "14:00"]}
    assert generar.fecha_publicacion("salida/2026-12-16_2", HOY) == date(2026, 12, 16)
    assert generar.hora_publicacion("salida/2026-12-16", dicConfig) == "18:00"
    assert generar.hora_publicacion("salida/2026-12-16_2", dicConfig) == "21:00"
    assert generar.hora_publicacion("salida/2026-12-16_3", dicConfig) == "14:00"


def test_hora_sin_lista_usa_la_de_siempre():
    assert generar.hora_publicacion("salida/2026-12-16_2", {"hora_publicacion": "18:00"}) == "18:00"


def test_limpia_tambien_las_carpetas_extra(tmp_path):
    strExtra = tmp_path / "2026-11-01_2"
    strExtra.mkdir()
    (strExtra / "video.mp4").write_bytes(b"x")
    generar.limpiar_salida(str(tmp_path), HOY, 14)
    assert not (strExtra / "video.mp4").exists()


def test_miniatura_adelantada_solo_si_es_posterior_a_la_historia(tmp_path):
    import time
    from generar import miniatura_adelantada
    (tmp_path / "historia.json").write_text("{}")
    assert not miniatura_adelantada(str(tmp_path))
    time.sleep(0.05)
    (tmp_path / "fondo.png").write_bytes(b"x")
    (tmp_path / "miniatura.jpg").write_bytes(b"x")
    assert miniatura_adelantada(str(tmp_path))
    time.sleep(0.05)
    (tmp_path / "historia.json").write_text('{"cambiada": 1}')
    assert not miniatura_adelantada(str(tmp_path))


def test_solo_negro_no_falla_y_marca_revisar(entorno):
    strDia, _, ejecutar, monkeypatch, _ = entorno
    monkeypatch.setattr(generar.comprobaciones, "comprobar_todo",
                        lambda *a: ["El vídeo tiene 1 tramo(s) en negro de más de 2 s (30:04)."])
    assert ejecutar() == 0
    assert "negro" in json.load(open(strDia / "metadatos.json", encoding="utf-8"))["revisar"]


def test_negro_con_otro_error_si_falla(entorno):
    _, _, ejecutar, monkeypatch, _ = entorno
    monkeypatch.setattr(generar.comprobaciones, "comprobar_todo",
                        lambda *a: ["El vídeo tiene 1 tramo(s) en negro de más de 2 s (30:04).", "El vídeo no tiene pista de audio."])
    assert ejecutar() == 1


def test_solo_silencio_no_falla_y_marca_revisar(entorno):
    strDia, _, ejecutar, monkeypatch, _ = entorno
    monkeypatch.setattr(generar.comprobaciones, "comprobar_todo",
                        lambda *a: ["La voz tiene 1 silencio(s) de más de 3 s (3:37)."])
    assert ejecutar() == 0
    assert "silencio" in json.load(open(strDia / "metadatos.json", encoding="utf-8"))["revisar"]


def test_duracion_fuera_de_rango_se_sube_igual(entorno):
    strDia, _, ejecutar, monkeypatch, _ = entorno
    monkeypatch.setattr(generar.comprobaciones, "comprobar_todo",
                        lambda *a: ["La duración 69.0 min está fuera de 15–55 min."])
    assert ejecutar() == 0
