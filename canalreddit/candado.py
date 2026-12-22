"""Candado entre procesos con un archivo (Windows): solo un proceso a la vez dentro del bloque.

Se usa para que dos vídeos hechos en paralelo no abran a la vez el navegador de subida (comparten perfil).
Si el proceso muere o se cierra, Windows suelta el candado solo.
"""
import msvcrt
import os
import time
from contextlib import contextmanager


def _bloquear(f) -> None:
    f.seek(0)
    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)  # lanza OSError si otro lo tiene


def _desbloquear(f) -> None:
    f.seek(0)
    msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


@contextmanager
def candado(strRuta: str, dEspera: float = 10.0, alEsperar=None):
    """Espera hasta tener el candado. `alEsperar()` se llama una sola vez si hay que esperar."""
    os.makedirs(os.path.dirname(strRuta) or ".", exist_ok=True)
    f = open(strRuta, "a+")
    try:
        while True:
            try:
                _bloquear(f)
                break
            except OSError:
                if alEsperar is not None:
                    alEsperar()
                    alEsperar = None
                time.sleep(dEspera)
        try:
            yield
        finally:
            _desbloquear(f)
    finally:
        f.close()


def esta_libre(strRuta: str) -> bool:
    if not os.path.exists(strRuta):
        return True
    with open(strRuta, "a+") as f:
        try:
            _bloquear(f)
        except OSError:
            return False
        _desbloquear(f)
        return True
