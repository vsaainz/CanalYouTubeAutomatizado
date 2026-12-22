import json
from datetime import date

import recopilacion
from canalreddit.historia import caracteres_tags


def _video(tmp_path, strId, strFecha, bSubido=True, bVideo=True, lstTags=None):
    strCarpeta = tmp_path / strId
    strCarpeta.mkdir()
    (strCarpeta / "metadatos.json").write_text(json.dumps({
        "titulo": f"Título {strId}", "fecha_publicacion": strFecha, "duracion_s": 1000.0,
        "tags": lstTags or ["historias de reddit", f"tag {strId}"]}), encoding="utf-8")
    if bSubido:
        (strCarpeta / "url.txt").write_text("https://youtu.be/x", encoding="utf-8")
    if bVideo:
        (strCarpeta / "video.mp4").write_bytes(b"0")
    return strCarpeta


def test_siguiente_grupo_toma_los_15_primeros_subidos_por_fecha(tmp_path):
    for i in range(1, 18):
        _video(tmp_path, f"2026-12-{i:02d}", f"2026-12-{i:02d} 18:00")
    _video(tmp_path, "2026-12-20", "2026-12-20 18:00", bSubido=False)
    lst = recopilacion.siguiente_grupo(str(tmp_path), 15)
    assert [v["id"] for v in lst] == [f"2026-12-{i:02d}" for i in range(1, 16)]


def test_siguiente_grupo_no_repite_los_ya_recopilados_ni_cuenta_recopilaciones(tmp_path):
    for i in range(1, 18):
        _video(tmp_path, f"2026-12-{i:02d}", f"2026-12-{i:02d} 18:00")
    strRecop = _video(tmp_path, "2026-12-16_3", "2026-12-16 14:00")
    (strRecop / "recopilacion.json").write_text(json.dumps({"videos": [f"2026-12-{i:02d}" for i in range(1, 16)]}),
                                                encoding="utf-8")
    assert recopilacion.siguiente_grupo(str(tmp_path), 15) is None
    assert [v["id"] for v in recopilacion.siguiente_grupo(str(tmp_path), 2)] == ["2026-12-16", "2026-12-17"]


def test_sin_video_no_cuenta(tmp_path):
    for i in range(1, 16):
        _video(tmp_path, f"2026-12-{i:02d}", f"2026-12-{i:02d} 18:00", bVideo=(i != 3))
    assert recopilacion.siguiente_grupo(str(tmp_path), 15) is None


def test_capitulos_acumulan_duraciones():
    lst = [{"titulo": "Uno"}, {"titulo": "Dos"}, {"titulo": "Tres"}]
    assert recopilacion.capitulos(lst, [1000.4, 3600.0, 10.0]) == "0:00 Uno\n16:40 Dos\n1:16:40 Tres"


def test_titulo_dice_las_horas_y_cabe():
    strTitulo = recopilacion.titulo_recopilacion(4.2 * 3600, 3)
    assert strTitulo.startswith("4 HORAS de Historias de Reddit en Español") and "3" in strTitulo
    assert len(strTitulo) <= 100


def test_tags_entre_450_y_500():
    lstListas = [[f"tag numero {i}", "historias de reddit", f"otro tag {i}"] for i in range(15)]
    lst = recopilacion.tags_recopilacion(lstListas)
    assert 450 <= caracteres_tags(lst) <= 500
    assert "historias de reddit 2 horas" in lst and len(lst) == len(set(lst))


def test_carpeta_destino_es_el_lunes_siguiente_al_ultimo_video(tmp_path):
    lst = [{"fecha_publicacion": "2026-12-15 21:00"}, {"fecha_publicacion": "2026-12-16 18:00"}]
    assert recopilacion.carpeta_destino(str(tmp_path), lst, date(2026, 12, 9)).endswith("2026-12-21_3")
    # si ese lunes ya pasó, el lunes siguiente a hoy
    assert recopilacion.carpeta_destino(str(tmp_path), lst, date(2026, 12, 22)).endswith("2026-12-28_3")


def test_carpeta_destino_una_por_semana(tmp_path):
    (tmp_path / "2026-12-21_3").mkdir()
    lst = [{"fecha_publicacion": "2026-12-16 18:00"}]
    assert recopilacion.carpeta_destino(str(tmp_path), lst, date(2026, 12, 9)).endswith("2026-12-28_3")


def test_grupo_de_6_historias():
    assert recopilacion.TAMANO_GRUPO == 6


def test_no_se_crea_otra_si_hay_una_por_publicar(tmp_path):
    strRecop = tmp_path / "2026-12-21_3"
    strRecop.mkdir()
    (strRecop / "recopilacion.json").write_text("{}", encoding="utf-8")
    assert recopilacion.hay_recopilacion_por_publicar(str(tmp_path), date(2026, 12, 20))
    assert recopilacion.hay_recopilacion_por_publicar(str(tmp_path), date(2026, 12, 21))
    assert not recopilacion.hay_recopilacion_por_publicar(str(tmp_path), date(2026, 12, 22))


def test_titulo_sin_almohadilla_para_no_abrir_sugerencias_de_hashtags():
    strTitulo = recopilacion.titulo_recopilacion(5 * 3600, 1)
    assert "#" not in strTitulo
    assert strTitulo.endswith("Parte 1")


def test_borra_el_video_solo_si_esta_subida(tmp_path):
    (tmp_path / "video.mp4").write_bytes(b"0")
    assert not recopilacion.borrar_video_subido(str(tmp_path))
    assert (tmp_path / "video.mp4").exists()
    (tmp_path / "url.txt").write_text("https://youtu.be/x", encoding="utf-8")
    assert recopilacion.borrar_video_subido(str(tmp_path))
    assert not (tmp_path / "video.mp4").exists()
