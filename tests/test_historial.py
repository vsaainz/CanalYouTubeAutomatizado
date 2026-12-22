from datetime import date, timedelta
import json, pytest
from canalreddit.historial import Historial

HOY = date(2026, 12, 7)

def _historial(tmp_path, dicClips=None, lstVetados=None):
    ruta = tmp_path / "historial.json"
    ruta.write_text(json.dumps({"clips": dicClips or {}, "titulos": [], "vetados": lstVetados or []}), encoding="utf-8")
    return Historial(str(ruta))

def _hace(iDias):
    return (HOY - timedelta(days=iDias)).isoformat()

def test_no_repite_en_7_dias(tmp_path):
    h = _historial(tmp_path, {"A.mp4": _hace(3)})
    assert h.elegir_clip(["A.mp4", "B.mp4"], HOY) == "B.mp4"

def test_ignora_vetados(tmp_path):
    h = _historial(tmp_path, {"B.mp4": _hace(2)}, ["A.mp4"])
    assert h.elegir_clip(["A.mp4", "B.mp4"], HOY) == "B.mp4"

def test_todos_recientes_elige_el_mas_antiguo(tmp_path):
    h = _historial(tmp_path, {"A.mp4": _hace(2), "B.mp4": _hace(5)})
    assert h.elegir_clip(["A.mp4", "B.mp4"], HOY) == "B.mp4"

def test_sin_clips_lanza_error(tmp_path):
    h = _historial(tmp_path, lstVetados=["A.mp4"])
    with pytest.raises(ValueError, match="No hay clips de gameplay disponibles"):
        h.elegir_clip([], HOY)
    with pytest.raises(ValueError, match="No hay clips de gameplay disponibles"):
        h.elegir_clip(["A.mp4"], HOY)

def test_persistencia(tmp_path):
    h = _historial(tmp_path)
    h.registrar_uso("A.mp4", "Mi título", HOY)
    h2 = Historial(str(tmp_path / "historial.json"))
    assert h2.elegir_clip(["A.mp4", "B.mp4"], HOY) == "B.mp4"
    assert h2.titulos_recientes() == ["Mi título"]

def test_vetar_persiste(tmp_path):
    h = _historial(tmp_path)
    h.vetar_clip("A.mp4")
    assert Historial(str(tmp_path / "historial.json")).elegir_clip(["A.mp4", "B.mp4"], HOY) == "B.mp4"

def test_dos_procesos_no_se_pisan_el_historial(tmp_path):
    h1 = _historial(tmp_path)
    h2 = Historial(str(tmp_path / "historial.json"))
    h1.registrar_uso("A.mp4", "Uno", HOY)
    h2.registrar_uso("B.mp4", "Dos", HOY)
    datos = json.loads((tmp_path / "historial.json").read_text(encoding="utf-8"))
    assert set(datos["clips"]) == {"A.mp4", "B.mp4"}
    assert datos["titulos"] == ["Uno", "Dos"]
