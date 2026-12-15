# SPDX-License-Identifier: GPL-3.0-or-later
"""Quantos eletrodutos chegam a cada caixa."""
from __future__ import annotations

from collections import Counter


def entradas(p) -> Counter:
    """Eletrodutos de qualquer tipo em cada elemento. O quadro não conta."""
    conta: Counter = Counter()
    for d in p.eletrodutos:
        conta.update((d.origem, d.destino))
    for e in p.elementos:
        if e.tipo == "quadro":
            conta.pop(e.id, None)
    return conta
