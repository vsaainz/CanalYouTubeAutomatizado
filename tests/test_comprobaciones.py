import subprocess, pytest
from canalreddit.comprobaciones import comprobar_todo
from canalreddit.historia import cargar_historia
from PIL import Image

CONFIG = {"min_minutos": 17, "max_minutos": 26}

def _ff(*lstArgs):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *lstArgs], check=True)

def _preparar(tmp_path, dSegundos, strFiltroVoz="sine=f=300:d={d}", strFiltroVideo="color=c=green:s=320x180:r=1:d={d}"):
    strVoz, strVideo, strMini = (str(tmp_path / n) for n in ("v.wav", "o.mp4", "m.jpg"))
    _ff("-f", "lavfi", "-i", strFiltroVoz.format(d=dSegundos), "-ar", "24000", strVoz)
    _ff("-f", "lavfi", "-i", strFiltroVideo.format(d=dSegundos), "-i", strVoz, "-c:v", "libx264",
        "-preset", "ultrafast", "-c:a", "aac", "-shortest", strVideo)
    Image.new("RGB", (1280, 720), "white").save(strMini)
    return strVideo, strVoz, strMini

H = cargar_historia("tests/ejemplos/historia_ok.json")

@pytest.mark.lento
def test_detecta_duracion_corta(tmp_path):
    lst = comprobar_todo(*_preparar(tmp_path, 60), H, CONFIG)
    assert any("duración" in e for e in lst)

@pytest.mark.lento
def test_detecta_silencio(tmp_path):
    lst = comprobar_todo(*_preparar(tmp_path, 1050, "sine=f=300:d={d},volume=enable='between(t,100,105)':volume=0"), H, CONFIG)
    assert any("silencio" in e for e in lst)

@pytest.mark.lento
def test_detecta_negro(tmp_path):
    lst = comprobar_todo(*_preparar(tmp_path, 1050, strFiltroVideo="color=c=green:s=320x180:r=1:d={d},drawbox=c=black:t=fill:enable='between(t,200,204)'"), H, CONFIG)
    assert any("negro" in e for e in lst)

@pytest.mark.lento
def test_todo_ok(tmp_path):
    assert comprobar_todo(*_preparar(tmp_path, 1050), H, CONFIG) == []

def test_archivo_ilegible_es_error(tmp_path):
    strMalo = str(tmp_path / "malo.mp4"); open(strMalo, "wb").write(b"no es un video")
    Image.new("RGB", (1280, 720), "white").save(tmp_path / "m.jpg")
    lst = comprobar_todo(strMalo, strMalo, str(tmp_path / "m.jpg"), H, CONFIG)
    assert lst and any("leer" in e or "duración" in e for e in lst)
