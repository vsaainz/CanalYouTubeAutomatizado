import json
from datetime import datetime
import cola

CONFIG = {"hora_publicacion": "18:00", "horas_publicacion": ["18:00", "21:00"]}
AHORA = datetime(2026, 12, 8, 20, 0)


def _dia(tmp_path, strId, bHistoria=True, bUrl=False):
    d = tmp_path / strId
    d.mkdir()
    if bHistoria:
        (d / "historia.json").write_text("{}", encoding="utf-8")
    if bUrl:
        (d / "url.txt").write_text("https://youtu.be/x", encoding="utf-8")


def test_elige_el_que_se_publica_antes(tmp_path):
    _dia(tmp_path, "2026-12-10")
    _dia(tmp_path, "2026-12-09_2")
    _dia(tmp_path, "2026-12-09", bUrl=True)
    assert cola.siguiente_pendiente(str(tmp_path), CONFIG, AHORA, set()).endswith("2026-12-09_2")


def test_salta_sin_historia_pasados_y_descartados(tmp_path):
    _dia(tmp_path, "2026-12-08")              # ya pasó su hora (18:00 de hoy)
    _dia(tmp_path, "2026-12-09", bHistoria=False)
    _dia(tmp_path, "2026-12-09_2")
    _dia(tmp_path, "2026-12-10")
    assert cola.siguiente_pendiente(str(tmp_path), CONFIG, AHORA, {"2026-12-09_2"}).endswith("2026-12-10")


def test_nada_pendiente(tmp_path):
    _dia(tmp_path, "2026-12-09", bUrl=True)
    assert cola.siguiente_pendiente(str(tmp_path), CONFIG, AHORA, set()) is None


def test_publicacion_de_la_carpeta():
    assert cola.momento_publicacion("salida/2026-12-09_2", CONFIG) == datetime(2026, 12, 9, 21, 0)


def test_videos_en_paralelo_por_defecto_y_limites():
    assert cola.videos_en_paralelo({}) == 1
    assert cola.videos_en_paralelo({"videos_en_paralelo": 2}) == 2
    assert cola.videos_en_paralelo({"videos_en_paralelo": 5}) == 2
    assert cola.videos_en_paralelo({"videos_en_paralelo": 0}) == 1


def test_hilos_se_reparten_entre_los_videos():
    assert cola.hilos_por_video(1, 8) == 8
    assert cola.hilos_por_video(2, 8) == 4
    assert cola.hilos_por_video(2, 1) == 1


def test_en_marcha_solo_los_de_proceso_vivo(tmp_path, monkeypatch):
    for strId, strFase, iPid in [("2026-12-10", "voz", 111), ("2026-12-10_2", "voz", 222),
                                 ("2026-12-11", "programado", 111), ("2026-12-11_2", "error", 111)]:
        _dia(tmp_path, strId)
        (tmp_path / strId / "estado.json").write_text(json.dumps({"fase": strFase, "pid": iPid}), encoding="utf-8")
    monkeypatch.setattr(cola, "_pid_vivo", lambda iPid: iPid == 111)
    assert cola.en_marcha(str(tmp_path)) == {"2026-12-10"}


def test_otra_cola_viva_mira_el_pid_con_psutil(tmp_path, monkeypatch):
    monkeypatch.setattr(cola, "RUTA_PID", tmp_path / "cola.pid")
    assert not cola._otra_cola_viva()  # sin archivo
    (tmp_path / "cola.pid").write_text("13980")
    monkeypatch.setattr(cola.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no usar tasklist")))
    monkeypatch.setattr(cola, "_pid_vivo", lambda iPid: False)
    assert not cola._otra_cola_viva()
    monkeypatch.setattr(cola, "_pid_vivo", lambda iPid: iPid == 13980)
    assert cola._otra_cola_viva()
