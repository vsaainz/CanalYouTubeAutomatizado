import json

import competidores
import huecos


def test_url_videos_normaliza_handle_canal_y_pestanas():
    assert competidores.url_videos("https://www.youtube.com/@LoRedditor") == "https://www.youtube.com/@LoRedditor/videos"
    assert competidores.url_videos("youtube.com/@LoRedditor/featured") == "https://www.youtube.com/@LoRedditor/videos"
    assert competidores.url_videos("@LoRedditor") == "https://www.youtube.com/@LoRedditor/videos"
    assert (competidores.url_videos("https://www.youtube.com/channel/UClYMdT7sG8peXh5Neou9Tbg/videos?view=0")
            == "https://www.youtube.com/channel/UClYMdT7sG8peXh5Neou9Tbg/videos")


def test_url_videos_rechaza_lo_que_no_es_un_canal():
    for strMala in ("https://www.youtube.com/watch?v=abc", "https://evil.com/@x", ""):
        try:
            competidores.url_videos(strMala)
            assert False, strMala
        except ValueError:
            pass


def test_canal_desde_ytdlp_quita_cortos_y_ordena_por_visitas():
    dic = {"channel_id": "UC1", "channel": "Canal Uno", "channel_follower_count": 1000, "entries": [
        {"id": "a", "title": "Corto", "view_count": 999999, "duration": 40},
        {"id": "b", "title": "Largo poco visto", "view_count": 10, "duration": 1200},
        {"id": "c", "title": "Largo muy visto", "view_count": 5000, "duration": 1800},
        {"id": "d", "title": "Sin datos", "view_count": None, "duration": None}]}
    dicCanal = competidores.canal_desde_ytdlp(dic, "https://www.youtube.com/@uno/videos")
    assert dicCanal["id"] == "UC1" and dicCanal["nombre"] == "Canal Uno" and dicCanal["suscriptores"] == 1000
    assert [v["id"] for v in dicCanal["videos"]] == ["c", "b"]
    assert dicCanal["videos"][0] == {"id": "c", "titulo": "Largo muy visto", "visitas": 5000, "duracion": 1800}


def test_registrar_canal_no_duplica():
    lst = competidores.registrar_canal([], {"id": "UC1", "nombre": "A", "url": "u", "suscriptores": 1, "videos": [1, 2]})
    lst = competidores.registrar_canal(lst, {"id": "UC1", "nombre": "A2", "url": "u", "suscriptores": 2, "videos": [1]})
    assert len(lst) == 1 and lst[0]["nombre"] == "A2" and lst[0]["num_videos"] == 1 and "videos" not in lst[0]


def test_encargos_pendientes_excluye_los_ya_escritos(tmp_path):
    strEncargos = tmp_path / "encargos.json"
    strEncargos.write_text(json.dumps([{"video": "v1", "titulo": "T1"}, {"video": "v2", "titulo": "T2"}]), encoding="utf-8")
    (tmp_path / "salida" / "2026-12-20").mkdir(parents=True)
    (tmp_path / "salida" / "2026-12-20" / "historia.json").write_text(json.dumps({"inspirado_en": "v1"}), encoding="utf-8")
    lst = huecos.encargos_pendientes(str(strEncargos), str(tmp_path / "salida"))
    assert [e["video"] for e in lst] == ["v2"]
    assert huecos.encargos_pendientes(str(tmp_path / "no_existe.json"), str(tmp_path / "salida")) == []


def test_comando_pide_titulos_en_espanol():
    lst = competidores.comando_ytdlp("yt-dlp", "https://www.youtube.com/@x/videos")
    assert "youtube:lang=es" in lst and lst[-1] == "https://www.youtube.com/@x/videos"
