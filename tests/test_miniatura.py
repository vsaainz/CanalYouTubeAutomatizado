import os
from PIL import Image, ImageFont
from canalreddit.miniatura import generar_miniatura, FUENTE_TITULAR

def _fondo(tmp_path):
    ruta = tmp_path / "fondo.png"
    Image.new("RGB", (1920, 1080), (60, 140, 60)).save(ruta)
    return str(ruta)

def test_tamano_y_peso(tmp_path):
    strSalida = str(tmp_path / "m.jpg")
    generar_miniatura("MI CUÑADA QUERÍA USAR MI CASA PARA SU BODA", ["CUÑADA", "CASA"], "+2 ACTUALIZACIONES", _fondo(tmp_path), strSalida)
    with Image.open(strSalida) as im:
        assert im.size == (1280, 720)
    assert os.path.getsize(strSalida) < 2_000_000

def test_texto_largo_cabe(tmp_path):
    strTexto = ("MI HERMANA SE ACOSTABA CON MI NOVIO MIENTRAS YO ESTABA EN LA UNIVERSIDAD PERO DESCUBRÍ "
                "QUE TAMBIÉN LE ROBABA DINERO A MIS PADRES")[:140]
    iCuerpo = generar_miniatura(strTexto, ["HERMANA"], "", _fondo(tmp_path), str(tmp_path / "m.jpg"))
    assert iCuerpo >= 48

def test_tildes_y_enie():
    fuente = ImageFont.truetype(FUENTE_TITULAR, 80)
    for strLetra in "ÑÉÍÓÚÁ":
        assert fuente.getmask(strLetra).getbbox() is not None
    assert fuente.getbbox("Ñ") != fuente.getbbox("N")
