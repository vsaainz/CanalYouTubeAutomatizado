from datetime import date
import huecos

CONFIG = {"videos_por_dia": 2, "producir_hasta": "2026-12-11"}


def test_huecos_en_orden_y_sin_los_que_ya_tienen_historia(tmp_path):
    for strId in ("2026-12-09", "2026-12-10"):
        (tmp_path / strId).mkdir()
        (tmp_path / strId / "historia.json").write_text("{}", encoding="utf-8")
    assert huecos.huecos(str(tmp_path), CONFIG, date(2026, 12, 8)) == [
        "2026-12-09_2", "2026-12-10_2", "2026-12-11", "2026-12-11_2"]


def test_en_espera_cuenta_historias_sin_subir(tmp_path):
    for strId, bUrl in (("2026-12-09", True), ("2026-12-09_2", False), ("2026-12-10", False)):
        (tmp_path / strId).mkdir()
        (tmp_path / strId / "historia.json").write_text("{}", encoding="utf-8")
        if bUrl:
            (tmp_path / strId / "url.txt").write_text("x", encoding="utf-8")
    assert huecos.en_espera(str(tmp_path), date(2026, 12, 8)) == 2
