import dataclasses, json
from canalreddit.historia import cargar_historia, validar_historia, Seccion
from canalreddit.config import cargar_config

RUTA = "tests/ejemplos/historia_ok.json"

def _con(**cambios):
    return dataclasses.replace(cargar_historia(RUTA), **cambios)

def test_historia_valida_sin_errores():
    assert validar_historia(cargar_historia(RUTA)) == []

def test_titulo_largo():
    lstErrores = validar_historia(_con(strTitulo="x" * 101))
    assert any("título" in e for e in lstErrores)

def test_pocas_palabras():
    lstPocas = validar_historia(_con(lstSecciones=[Seccion("Historia", "hola " * 300)]))
    lstMuchas = validar_historia(_con(lstSecciones=[Seccion("Historia", "hola " * 11800)]))
    lstLargo = validar_historia(_con(lstSecciones=[Seccion("Historia", "hola " * 7400)]))
    assert any("palabras" in e for e in lstPocas)
    assert any("palabras" in e for e in lstMuchas)
    assert not any("palabras" in e for e in lstLargo)  # encargos de ~45 min
    assert not any("palabras" in e for e in validar_historia(_con(lstSecciones=[Seccion("Historia", "hola " * 2000)])))  # cortas también valen (22/12/2026)

def test_tags_largos():
    assert any("tags" in e for e in validar_historia(_con(lstTags=["a" * 100] * 6)))

def test_sin_secciones():
    assert any("secciones" in e for e in validar_historia(_con(lstSecciones=[])))

def test_tildes(tmp_path):
    dicDatos = json.load(open(RUTA, encoding="utf-8"))
    dicDatos["titulo"] = "Mi CUÑADA «nunca» pidió perdón"
    ruta = tmp_path / "h.json"
    ruta.write_text(json.dumps(dicDatos, ensure_ascii=False), encoding="utf-8")
    assert cargar_historia(str(ruta)).strTitulo == "Mi CUÑADA «nunca» pidió perdón"

def test_config_tiene_claves():
    dicConfig = cargar_config()
    assert dicConfig["min_minutos"] == 1 and dicConfig["max_minutos"] == 80
    assert len(dicConfig["rotacion_voces"]) == 3 and dicConfig["dias_por_voz"] == 3


from canalreddit.historia import caracteres_tags, MIN_TAGS


def test_caracteres_tags_cuenta_como_youtube():
    # YouTube suma las comas y 2 comillas por cada tag con espacios
    assert caracteres_tags(["abc", "de fg"]) == 3 + 1 + (5 + 2)


def test_pocos_caracteres_de_tags():
    lstErrores = validar_historia(_con(lstTags=["historias de reddit", "karma"]))
    assert any("tags" in e and str(MIN_TAGS) in e for e in lstErrores)


def test_tags_que_llenan_casi_500_valen():
    lstTags = [f"tag{i:03d}x" for i in range(50)]  # 50*7 + 49 comas = 399
    lstTags += ["relleno" * 7 + "ab"]  # +1 coma +51 = 451
    assert MIN_TAGS <= caracteres_tags(lstTags) <= 500
    assert not any("tags" in e for e in validar_historia(_con(lstTags=lstTags)))


def test_narrador_por_defecto_mujer():
    assert cargar_historia(RUTA).strNarrador == "mujer"


def test_narrador_no_valido():
    assert any("narrador" in e for e in validar_historia(_con(strNarrador="robot")))
