# SPDX-License-Identifier: GPL-3.0-or-later
"""O desenho de uma vista como traços num plano, em metros. A folha, o PDF e a tela da vista partem daqui."""
from __future__ import annotations

from ..modelo import vistas
from . import elevacao, frontal, isometrica, planta


def cena_da_vista(p, cat, v, escala: int, detalhe: str | None = None, cache: dict | None = None) -> list:
    """``detalhe``: None usa o da vista. ``cache``: guarda o que não depende da escala entre chamadas."""
    if v.tipo in ("fachada", "corte"):
        return frontal.cena(p, cat, v, escala, detalhe or v.detalhe, cache)
    if v.tipo == "elevacao":
        return elevacao.cena(p, cat, v, escala, detalhe or v.detalhe, cache)
    if v.tipo in vistas.EM_3D:
        return isometrica.cena(p, cat, v, escala, detalhe or v.detalhe, cache)
    return planta.cena(p, cat, v.pav, escala, detalhe or v.detalhe, vistas.camadas(p, v))
