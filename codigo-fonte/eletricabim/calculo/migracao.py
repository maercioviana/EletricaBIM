# SPDX-License-Identifier: GPL-3.0-or-later
"""Projetos salvos antes do formato 4: descobre o circuito de cada trecho sem alterar o desenho."""
from __future__ import annotations

from ..modelo import regras
from .fiacao import calcular_fiacao_antiga


def migrar(p, cat) -> int:
    """Classifica os trechos antigos e dá circuito aos que levam um só. Devolve quantos ficaram marcados."""
    if p.formato_origem >= 4:
        return 0
    marcados, de_circuito = 0, []
    for d in p.eletrodutos:
        a, b = p.elemento(d.origem), p.elemento(d.destino)
        if a is None or b is None:
            continue
        d.tipo = regras.tipo_de_trecho(cat, a, b)
        if d.tipo == "circuito":
            de_circuito.append(d)
    por_duto = calcular_fiacao_antiga(p, cat).por_duto if de_circuito else {}
    for d in de_circuito:
        circuitos = {c.circuito for c in por_duto.get(d.id, [])}
        if len(circuitos) == 1:
            d.circuito = next(iter(circuitos))
        else:
            marcados += 1
    p.formato_origem = 4
    return marcados
