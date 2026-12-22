from canalreddit.texto import dividir_frases

def test_divide_por_puntos():
    assert dividir_frases("Hola. Adiós.") == ["Hola.", "Adiós."]

def test_divide_exclamaciones_y_preguntas():
    assert dividir_frases("¿Qué? ¡No! Vale…  Sí.") == ["¿Qué?", "¡No!", "Vale…", "Sí."]

def test_frase_larga_se_parte_por_comas():
    strFrase = ", ".join(["mi cuñada dijo que no pensaba venir"] * 11) + "."
    assert len(strFrase) > 400
    lst = dividir_frases(strFrase)
    assert all(len(t) <= 250 for t in lst)
    assert " ".join(lst) == strFrase

def test_sin_comas_parte_por_espacio():
    strFrase = " ".join(["palabra"] * 60) + "."
    lst = dividir_frases(strFrase)
    assert all(len(t) <= 250 for t in lst)
    assert all(p == "palabra" or p == "palabra." for t in lst for p in t.split())
    assert " ".join(lst) == strFrase
