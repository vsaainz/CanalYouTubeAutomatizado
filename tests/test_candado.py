from canalreddit.candado import candado, esta_libre


def test_candado_ocupa_y_libera(tmp_path):
    strRuta = str(tmp_path / "subida.lock")
    assert esta_libre(strRuta)
    with candado(strRuta):
        assert not esta_libre(strRuta)
    assert esta_libre(strRuta)


def test_avisa_una_vez_si_tiene_que_esperar(tmp_path, monkeypatch):
    import canalreddit.candado as m
    strRuta = str(tmp_path / "subida.lock")
    lstAvisos = []
    iIntentos = {"n": 0}

    def ocupado_dos_veces(f):
        iIntentos["n"] += 1
        if iIntentos["n"] <= 2:
            raise OSError("ocupado")
    monkeypatch.setattr(m, "_bloquear", ocupado_dos_veces)
    monkeypatch.setattr(m, "_desbloquear", lambda f: None)
    with candado(strRuta, dEspera=0, alEsperar=lambda: lstAvisos.append(1)):
        pass
    assert lstAvisos == [1]
