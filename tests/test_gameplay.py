import random, subprocess, pytest
from canalreddit.gameplay import elegir_inicio, duracion_media, brillo_medio

def test_inicio_dentro_de_margenes():
    for iSemilla in range(100):
        d = elegir_inicio(3600, 1200, random.Random(iSemilla))
        assert 5 <= d <= 2395

def test_clip_corto_empieza_en_la_primera_vuelta():
    # Más corto que la voz: el montaje lo repite en bucle, así que sirve cualquier inicio dentro del clip
    for iSemilla in range(100):
        assert 0 <= elegir_inicio(600, 1200, random.Random(iSemilla)) <= 590

@pytest.mark.lento
def test_duracion_media(tmp_path):
    strRuta = str(tmp_path / "c.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=3:s=320x240:r=10", strRuta], check=True)
    assert abs(duracion_media(strRuta) - 3.0) < 0.2


@pytest.mark.lento
def test_brillo_medio(tmp_path):
    for strColor, bClaro in (("white", True), ("black", False)):
        strRuta = str(tmp_path / f"{strColor}.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color={strColor}:d=20:s=320x240:r=10", strRuta], check=True)
        dBrillo = brillo_medio(strRuta, 2, 15)
        assert (dBrillo > 200) if bClaro else (dBrillo < 30)
