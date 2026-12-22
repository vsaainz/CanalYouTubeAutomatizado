from canalreddit.capitulos import crear_capitulos, componer_descripcion
from canalreddit.historia import Seccion, cargar_historia
from canalreddit.subtitulos import Tramo

def test_capitulos():
    lstSec = [Seccion("Historia", ""), Seccion("Actualización 1", ""), Seccion("Actualización 2", "")]
    lstTramos = [Tramo(0, 5, "a", 0), Tramo(5, 900, "b", 0), Tramo(985.2, 990, "c", 1), Tramo(1226, 1300, "d", 2)]
    assert crear_capitulos(lstSec, lstTramos) == "0:00 Historia\n16:25 Actualización 1\n20:26 Actualización 2"

def test_capitulos_con_horas():
    lstSec = [Seccion("Historia", ""), Seccion("Actualización 1", "")]
    assert crear_capitulos(lstSec, [Tramo(0, 1, "a", 0), Tramo(3725, 3730, "b", 1)]) == "0:00 Historia\n1:02:05 Actualización 1"

def test_descripcion_termina_con_aviso():
    h = cargar_historia("tests/ejemplos/historia_ok.json")
    strDesc = componer_descripcion(h, "0:00 Historia")
    assert strDesc == h.strResumen + "\n\n0:00 Historia\n\nHistoria narrada inspirada en el formato de Reddit."
