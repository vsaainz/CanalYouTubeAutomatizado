import pytest
from canalreddit.subtitulos import Tramo, tramos_a_srt

def test_srt_formato():
    strSrt = tramos_a_srt([Tramo(0, 1.5, "Hola, cuñada.", 0), Tramo(1.5, 3.25, "¿Qué tal?", 0)])
    assert strSrt == ("1\n00:00:00,000 --> 00:00:01,500\nHola, cuñada.\n\n"
                      "2\n00:00:01,500 --> 00:00:03,250\n¿Qué tal?\n")

def test_srt_horas():
    assert "01:00:01,000 --> 01:00:02,000" in tramos_a_srt([Tramo(3601, 3602, "x", 0)])


from canalreddit.historia import Seccion
from canalreddit.subtitulos import trocear_tramos, tramos_desde_srt


def test_trocear_parte_frases_largas_en_trozos_cortos():
    strFrase = "Tengo treinta y cuatro años y trabajo desde hace siete en el departamento de logística de una empresa."
    lstTrozos = trocear_tramos([Tramo(10.0, 17.0, strFrase, 2)], iMaxPalabras=7)
    assert all(len(t.strTexto.split()) <= 7 for t in lstTrozos)
    assert " ".join(t.strTexto for t in lstTrozos) == strFrase
    assert lstTrozos[0].dInicio == 10.0 and lstTrozos[-1].dFin == 17.0
    assert all(a.dFin == b.dInicio for a, b in zip(lstTrozos, lstTrozos[1:]))
    assert all(t.iSeccion == 2 for t in lstTrozos)


def test_trocear_deja_igual_la_frase_corta():
    tramo = Tramo(0, 2, "¿Qué tal?", 0)
    assert trocear_tramos([tramo], iMaxPalabras=7) == [tramo]


def test_tramos_desde_srt_recupera_secciones():
    lstSecciones = [Seccion("Inicio", "Hola, cuñada. ¿Qué tal?"), Seccion("Final", "Adiós.")]
    lstOriginal = [Tramo(0, 1.5, "Hola, cuñada.", 0), Tramo(1.75, 3.25, "¿Qué tal?", 0), Tramo(4.25, 5, "Adiós.", 1)]
    lstLeidos = tramos_desde_srt(tramos_a_srt(lstOriginal), lstSecciones)
    assert lstLeidos == lstOriginal


def test_tramos_desde_srt_rechaza_si_no_cuadra():
    lstSecciones = [Seccion("Inicio", "Hola. Otra frase distinta.")]
    with pytest.raises(ValueError):
        tramos_desde_srt(tramos_a_srt([Tramo(0, 1, "Hola.", 0)]), lstSecciones)


def test_ass_palabras_una_palabra_por_linea_abajo_con_rebote():
    from canalreddit.subtitulos import Tramo, tramos_a_ass_palabras, palabras_de_tramo
    t = Tramo(1.0, 3.0, "Hola, desconocido amigo.", 0)
    lstPal = palabras_de_tramo(t)
    assert [p for _, _, p in lstPal] == ["Hola,", "desconocido", "amigo."]
    assert lstPal[0][0] == 1.0 and lstPal[-1][1] == 3.0
    strAss = tramos_a_ass_palabras([t])
    lstDialogos = [l for l in strAss.splitlines() if l.startswith("Dialogue:")]
    assert len(lstDialogos) == 3
    assert "Montserrat ExtraBold" in strAss and ",2,80,80,90,1" in strAss  # alineación 2 = abajo centrado
    assert r"\t(0,80" in lstDialogos[0] and lstDialogos[0].endswith("HOLA,")
    assert "&H0000E5FF" in lstDialogos[1]  # palabra larga en amarillo
