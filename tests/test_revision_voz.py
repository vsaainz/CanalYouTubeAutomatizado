from canalreddit.revision_voz import final_completo, parecido


def test_numeros_en_cifra_cuentan_como_iguales():
    assert parecido("Yo tenía catorce años y Fernando ocho.", "Yo tenía 14 años y Fernando 8.") >= 0.85


def test_detecta_frase_cortada():
    assert not final_completo("Mi padre nos llevó a una feria agrícola en Lleida.", "Mi padre nos llevó a una")


def test_tolera_nombre_escrito_distinto():
    assert final_completo("Mi padre nos llevó a una feria agrícola en Lleida.", "Mi padre nos llevó a una feria agrícola en Lérida")


def test_sintetizar_repite_si_whisper_dice_mal_y_no_cuenta_como_mala(tmp_path):
    import numpy as np
    from canalreddit import voz
    from canalreddit.historia import Seccion
    lstLlamadas = []

    def generar(strFrase):
        lstLlamadas.append(strFrase)
        return (0.3 * np.sin(np.arange(int(2.0 * voz.FRECUENCIA)) / 10)).astype(np.float32)

    lstRevisiones = iter([False, True])

    def revisar(arr, iFrec, strTexto):
        return next(lstRevisiones), arr, strTexto

    seccion = Seccion("Historia", "Hola a todos los presentes.")
    voz._sintetizar_con(generar, [seccion], str(tmp_path / "v.wav"), revisar=revisar, iMaxMalas=0)
    assert len(lstLlamadas) == 2


def test_frase_corta_bien_oida_no_cuenta_como_anomala(tmp_path):
    import numpy as np
    from canalreddit import voz
    from canalreddit.historia import Seccion
    # 26 caracteres: mínimo antiguo 1,17 s; el audio dura 1,1 s pero Whisper la oye bien
    def generar(strFrase):
        return (0.3 * np.sin(np.arange(int(1.1 * voz.FRECUENCIA)) / 10)).astype(np.float32)
    lstTramos = voz._sintetizar_con(generar, [Seccion("H", "Le pregunté por el dinero.")], str(tmp_path / "v.wav"),
                                    revisar=lambda a, f, t: (True, a, t), iMaxMalas=0)
    assert len(lstTramos) == 1


def test_frase_que_revienta_se_dice_con_guion():
    import numpy as np
    from canalreddit import voz
    lstPedidas = []

    def generar(strFrase):
        lstPedidas.append(strFrase)
        if strFrase == "No.":
            raise IndexError("max(): Expected reduction dim 1 to have non-zero size.")
        return np.ones(100, np.float32)
    assert len(voz.generar_seguro(generar, "No.")) == 100
    assert lstPedidas == ["No.", "—No."]
