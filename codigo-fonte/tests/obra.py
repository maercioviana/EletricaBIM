# SPDX-License-Identifier: GPL-3.0-or-later
"""Montagem de pequenas obras para os testes de eletrodutos."""
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import vistas


class Obra:
    def __init__(self, p, cat):
        self.p, self.cat, self.pav = p, cat, p.pavimentos[0].id

    def paredes(self, *trechos):
        return [op.nova_parede(self.p, self.pav, a, b) for a, b in trechos]

    def sala(self, x0=0.0, y0=0.0, x1=8.0, y1=4.0):
        return self.paredes(((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))

    def lancar(self, tipo, x, y, circuito=None, **params):
        e = op.novo_elemento(self.p, self.cat, tipo, self.pav, x, y, params)
        if circuito:
            el.atribuir(self.p, self.cat, [e.id], circuito)
        return e

    def quadro(self, x=0.2, y=2.0, nome="QD-1", fases="Bifásico"):
        return self.lancar("quadro", x, y, nome_qd=nome, fases=fases)

    def comando(self, *itens):
        return ed.vincular_comando(self.p, self.cat, [e.id for e in itens])

    def liga(self, a, b, circuito=None, **kw):
        return ed.novo_eletroduto(self.p, self.cat, a.id, b.id, circuito, **kw)


def vista_de(p, janela):
    """A vista que a janela de uma prancha mostra."""
    return vistas.vista(p, janela.vista)
