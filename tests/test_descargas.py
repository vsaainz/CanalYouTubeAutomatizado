import json
import descargar_gameplay as dg

def test_porcentaje_de_linea():
    assert dg.porcentaje_de_linea("[download]  42.3% of ~ 1.20GiB at  5.00MiB/s ETA 02:10") == 42.3
    assert dg.porcentaje_de_linea("[download] Destination: x.mp4") is None

def test_tomar_cola_mueve_urls(tmp_path, monkeypatch):
    monkeypatch.setattr(dg, "CARPETA", str(tmp_path))
    (tmp_path / "cola.txt").write_text("https://youtu.be/a\n\nhttps://youtu.be/b\n", encoding="utf-8")
    lst = dg.tomar_cola()
    assert [d["url"] for d in lst] == ["https://youtu.be/a", "https://youtu.be/b"]
    assert all(d["estado"] == "pendiente" for d in lst)
    assert not (tmp_path / "cola.txt").exists()
    assert len(json.load(open(tmp_path / "descargas.json", encoding="utf-8"))) == 2
