from datetime import datetime
import subir

def test_fecha_studio():
    assert subir.fecha_studio(datetime(2026, 12, 8, 18, 0)) == ("8 dic 2026", "18:00")
    assert subir.fecha_studio(datetime(2027, 3, 15, 9, 30)) == ("15 mar 2027", "9:30")

def test_tags_en_linea():
    assert subir.unir_tags(["reddit español", "cuñada", " boda "]) == "reddit español, cuñada, boda"

def test_porcentaje_subida():
    assert subir.porcentaje_subida("Subiendo 45 % ... Quedan 3 minutos") == 45.0
    assert subir.porcentaje_subida("Uploading 7% ... 10 minutes left") == 7.0
    assert subir.porcentaje_subida("Subida completada ... Procesando") is None

def test_subida_terminada():
    assert subir.subida_terminada("Subida completada ... Procesando en SD")
    assert subir.subida_terminada("Comprobaciones completadas. No se ha encontrado ningún problema.")
    assert not subir.subida_terminada("Subiendo 99 %")
    assert not subir.subida_terminada("")


def test_subida_terminada_con_procesamiento_retrasado():
    assert subir.subida_terminada("El procesamiento se ha retrasado unas horas.")


def test_reconoce_el_aviso_de_comprobacion_pendiente():
    from subir import _AVISO_COMPROBANDO
    assert _AVISO_COMPROBANDO.search("Aún estamos comprobando tu contenido")
    assert _AVISO_COMPROBANDO.search("We're still checking your content")
    assert not _AVISO_COMPROBANDO.search("Vídeo programado")


def test_minutos_maximos_subida_crecen_con_el_tamano():
    from subir import minutos_maximos_subida
    assert minutos_maximos_subida(1_200_000_000) == 90
    assert minutos_maximos_subida(18_000_000_000) >= 240


def test_solo_una_subida_a_la_vez(tmp_path, monkeypatch):
    import subir as m
    from canalreddit.candado import esta_libre
    strCandado = str(tmp_path / "subida.lock")
    monkeypatch.setattr(m, "RUTA_CANDADO", strCandado)
    lstVisto = []
    monkeypatch.setattr(m, "_subir", lambda *a: lstVisto.append(esta_libre(strCandado)) or 0)
    assert m.subir(str(tmp_path)) == 0
    assert lstVisto == [False]  # mientras sube, el candado está cogido
    assert esta_libre(strCandado)
