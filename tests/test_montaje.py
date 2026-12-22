import subprocess, pytest
from canalreddit.montaje import comando_montaje, montar
from canalreddit.gameplay import duracion_media

def test_comando_contiene():
    lst = comando_montaje("clip.mp4", 12.5, "voz.wav", "video.mp4")
    strCmd = " ".join(lst)
    assert "-ss 12.500" in strCmd and "-shortest" in strCmd
    assert "-map 0:v" in strCmd and "-map 1:a" in strCmd
    assert "crop=1920:1080" in strCmd and "fps=30" in strCmd
    assert "-an" not in lst
    assert lst[-1] == "video.mp4"

def test_comando_cpu_usa_libx264():
    assert "libx264" in comando_montaje("c.mp4", 0, "v.wav", "o.mp4", bGpu=False)

@pytest.mark.lento
def test_montar_real(tmp_path):
    strClip, strVoz, strSalida = (str(tmp_path / n) for n in ("c.mp4", "v.wav", "o.mp4"))
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=20:s=1280x720:r=30", strClip], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=4", strVoz], check=True)
    montar(strClip, 5, strVoz, strSalida)
    assert abs(duracion_media(strSalida) - 4) < 0.3

@pytest.mark.lento
def test_montar_informa_progreso(tmp_path):
    strClip, strVoz, strSalida = (str(tmp_path / n) for n in ("c.mp4", "v.wav", "o.mp4"))
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=30:s=1280x720:r=30", strClip], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=12", strVoz], check=True)
    lstSegundos = []
    montar(strClip, 2, strVoz, strSalida, progreso=lstSegundos.append)
    assert lstSegundos and max(lstSegundos) > 6


from canalreddit.montaje import filtro_video


def test_filtro_sin_subtitulos_es_el_basico():
    assert filtro_video() == "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30"


def test_filtro_con_subtitulos_escapa_la_ruta():
    strFiltro = filtro_video(r"D:\REPOSITORIO CLAUDE\salida\2026-12-10\subtitulos_video.srt")
    assert "subtitles=filename='D\\:/REPOSITORIO CLAUDE/salida/2026-12-10/subtitulos_video.srt'" in strFiltro
    assert strFiltro.index("crop=") < strFiltro.index("subtitles=")


def test_comando_lleva_el_filtro_recibido():
    lst = comando_montaje("c.mp4", 0, "v.wav", "o.mp4", strFiltro="scale=10:10")
    assert lst[lst.index("-vf") + 1] == "scale=10:10"


@pytest.mark.lento
def test_montar_con_subtitulos_real(tmp_path):
    strClip, strVoz, strSalida = (str(tmp_path / n) for n in ("c.mp4", "v.wav", "o.mp4"))
    strSrt = tmp_path / "carpeta con espacios" / "s.srt"
    strSrt.parent.mkdir()
    strSrt.write_text("1\n00:00:00,000 --> 00:00:03,000\nHola, cuñada.\n", encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=10:s=1280x720:r=30", strClip], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=3", strVoz], check=True)
    montar(strClip, 1, strVoz, strSalida, strFiltro=filtro_video(str(strSrt)))
    assert abs(duracion_media(strSalida) - 3) < 0.3


def test_comando_cpu_usa_preset_rapido():
    # El montaje con «medium» tardaba ~11 min por vídeo; con «faster» baja a menos de la mitad.
    lst = comando_montaje("c.mp4", 0, "v.wav", "o.mp4", bGpu=False)
    assert lst[lst.index("-preset") + 1] == "faster"
