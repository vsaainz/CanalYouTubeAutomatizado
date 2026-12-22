"""historial.json: clips de gameplay usados, vetados y títulos publicados."""
import json
import random
from datetime import date


class Historial:
    def __init__(self, strRuta: str, iDiasSinRepetir: int = 7):
        self.strRuta = strRuta
        self.iDiasSinRepetir = iDiasSinRepetir
        with open(strRuta, encoding="utf-8") as f:
            self.dicDatos = json.load(f)
        self.dicDatos.setdefault("clips", {})
        self.dicDatos.setdefault("titulos", [])
        self.dicDatos.setdefault("vetados", [])

    def _guardar(self) -> None:
        with open(self.strRuta, "w", encoding="utf-8") as f:
            json.dump(self.dicDatos, f, ensure_ascii=False, indent=1)

    def elegir_clip(self, lstClips: list[str], fHoy: date, setOtros: set[str] | None = None,
                    dCuotaMinecraft: float = 0.7) -> str:
        """setOtros: clips que no son de Minecraft. Con los dos tipos, ~70 % de los vídeos llevan Minecraft."""
        lstValidos = [c for c in lstClips if c not in self.dicDatos["vetados"]]
        if not lstValidos:
            raise ValueError("No hay clips de gameplay disponibles")
        if setOtros:
            lstOtros = [c for c in lstValidos if c in setOtros]
            lstMinecraft = [c for c in lstValidos if c not in setOtros]
            if lstOtros and lstMinecraft:
                lstValidos = lstMinecraft if random.random() < dCuotaMinecraft else lstOtros
        dicUsos = self.dicDatos["clips"]

        def dias_desde_uso(strClip: str) -> int:
            if strClip not in dicUsos:
                return 10**6
            return (fHoy - date.fromisoformat(dicUsos[strClip])).days

        lstLibres = [c for c in lstValidos if dias_desde_uso(c) >= self.iDiasSinRepetir]
        if lstLibres:
            return random.choice(lstLibres)
        return max(lstValidos, key=dias_desde_uso)

    def _releer(self) -> None:
        """Antes de guardar, lee lo que haya escrito otro vídeo hecho en paralelo para no pisarlo."""
        with open(self.strRuta, encoding="utf-8") as f:
            dicDisco = json.load(f)
        self.dicDatos["clips"] = {**self.dicDatos["clips"], **dicDisco.get("clips", {})}
        self.dicDatos["titulos"] = dicDisco.get("titulos", [])
        self.dicDatos["vetados"] = list(dict.fromkeys(dicDisco.get("vetados", []) + self.dicDatos["vetados"]))

    def registrar_uso(self, strClip: str, strTitulo: str, fHoy: date) -> None:
        self._releer()
        self.dicDatos["clips"][strClip] = fHoy.isoformat()
        self.dicDatos["titulos"].append(strTitulo)
        self._guardar()

    def vetar_clip(self, strClip: str) -> None:
        self._releer()
        if strClip not in self.dicDatos["vetados"]:
            self.dicDatos["vetados"].append(strClip)
            self._guardar()

    def titulos_recientes(self, iCuantos: int = 60) -> list[str]:
        return self.dicDatos["titulos"][-iCuantos:]
