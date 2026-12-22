import noche

def test_encadena_y_avisa(monkeypatch, tmp_path):
    lstLlamadas, lstAvisos = [], []
    monkeypatch.setattr(noche, "generar", lambda c: lstLlamadas.append("generar") or 0)
    def falso_subir(c, **k):
        lstLlamadas.append("subir")
        (tmp_path / "url.txt").write_text("https://youtu.be/abc", encoding="utf-8")
        return 0
    monkeypatch.setattr(noche, "subir", falso_subir)
    monkeypatch.setattr(noche.aviso, "enviar_telegram", lambda t, f=None: lstAvisos.append(t))
    monkeypatch.setattr(noche, "lanzar_recopilacion", lambda: lstLlamadas.append("recopilacion"))
    (tmp_path / "metadatos.json").write_text('{"titulo": "T", "fecha_publicacion": "2026-12-08 18:00", "motor_voz": "kokoro"}', encoding="utf-8")
    assert noche.noche(str(tmp_path)) == 0
    assert lstLlamadas == ["generar", "subir", "recopilacion"]
    assert "https://youtu.be/abc" in lstAvisos[-1] and "2026-12-08 18:00" in lstAvisos[-1]
    assert "kokoro" in lstAvisos[-1]  # avisa si se usó la voz de reserva

def test_si_generar_falla_no_sube(monkeypatch, tmp_path):
    lstLlamadas = []
    monkeypatch.setattr(noche, "generar", lambda c: 1)
    monkeypatch.setattr(noche, "subir", lambda c: lstLlamadas.append("subir") or 0)
    assert noche.noche(str(tmp_path)) == 1 and lstLlamadas == []

def test_ya_subido_no_hace_nada(monkeypatch, tmp_path):
    (tmp_path / "url.txt").write_text("https://youtu.be/abc", encoding="utf-8")
    monkeypatch.setattr(noche, "generar", lambda c: (_ for _ in ()).throw(AssertionError("no debe generar")))
    assert noche.noche(str(tmp_path)) == 0


def test_reintenta_la_subida_si_falla(monkeypatch, tmp_path):
    lstLlamadas = []

    def subir_falla_una_vez(c, **k):
        lstLlamadas.append(k.get("bAvisar"))
        return 1 if len(lstLlamadas) == 1 else 0
    monkeypatch.setattr(noche, "subir", subir_falla_una_vez)
    monkeypatch.setattr(noche, "ESPERA_ENTRE_INTENTOS", 0)
    assert noche.subir_con_reintentos(str(tmp_path)) == 0
    assert lstLlamadas == [False, False]
