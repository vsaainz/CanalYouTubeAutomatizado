from datetime import datetime

import horario

H = {"activo": True, "dias": [0, 1, 2, 3, 4], "desde": "09:00", "hasta": "18:00"}


def test_dentro_del_horario_entre_semana():
    assert horario.debe_pausar(H, datetime(2026, 12, 9, 10, 0))      # miércoles 10:00
    assert horario.debe_pausar(H, datetime(2026, 12, 9, 9, 0))
    assert not horario.debe_pausar(H, datetime(2026, 12, 9, 18, 0))  # «hasta» no incluido
    assert not horario.debe_pausar(H, datetime(2026, 12, 9, 8, 59))
    assert not horario.debe_pausar(H, datetime(2026, 12, 12, 10, 0))  # sábado


def test_inactivo_o_sin_horario_nunca_pausa():
    assert not horario.debe_pausar({**H, "activo": False}, datetime(2026, 12, 9, 10, 0))
    assert not horario.debe_pausar(None, datetime(2026, 12, 9, 10, 0))


def test_horario_que_cruza_medianoche():
    hNoche = {"activo": True, "dias": [0, 1, 2, 3, 4, 5, 6], "desde": "22:00", "hasta": "02:00"}
    assert horario.debe_pausar(hNoche, datetime(2026, 12, 9, 23, 0))
    assert horario.debe_pausar(hNoche, datetime(2026, 12, 9, 1, 0))
    assert not horario.debe_pausar(hNoche, datetime(2026, 12, 9, 12, 0))


def test_acciones():
    assert horario.accion(True, "marcha", None, False) == "pausar"
    assert horario.accion(True, "marcha", None, True) is None             # Victor la reanudó a mano hoy
    assert horario.accion(False, "pausada", "horario", False) == "reanudar"
    assert horario.accion(False, "pausada", "manual", False) is None      # la pausa a mano no se quita sola
    assert horario.accion(True, "pausada", "horario", False) is None
    assert horario.accion(False, "parada", None, False) is None
