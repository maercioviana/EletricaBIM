# SPDX-License-Identifier: GPL-3.0-or-later
"""Cotas temporárias da parede selecionada: o vão livre até a paralela de cada lado e o comprimento.

Servem para editar e não saem impressas."""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..modelo import esquadrias
from ..modelo import geometria as geo
from ..modelo import operacoes as op
from ..modelo import paredes

AFASTAMENTO = 0.30           # m da face até a cota de comprimento


@dataclass(frozen=True)
class Cota:
    tipo: str                # "vao" | "comprimento"
    lado: int                # +1 esquerda, -1 direita; 0 no comprimento
    a: tuple
    b: tuple
    valor: float


def cotas(p, parede_id) -> list:
    w = p.parede(parede_id)
    ux, uy, c = geo.eixo(w)
    nx, ny = -uy, ux

    def ponto(s, fora):
        return w.x1 + ux * s + nx * fora, w.y1 + uy * s + ny * fora
    saida = []
    for lado, achado in sorted(paredes.vaos_livres(p, parede_id).items(), reverse=True):
        if achado is None:
            continue
        v = p.parede(achado[1])
        s = sorted((q[0] - w.x1) * ux + (q[1] - w.y1) * uy for q in ((v.x1, v.y1), (v.x2, v.y2)))
        meio = (max(0.0, s[0]) + min(c, s[1])) / 2                 # no trecho em que as duas se olham
        face = lado * w.espessura / 2
        saida.append(Cota("vao", lado, ponto(meio, face), ponto(meio, face + lado * achado[0]), achado[0]))
    fora = w.espessura / 2 + AFASTAMENTO
    saida.append(Cota("comprimento", 0, ponto(0.0, fora), ponto(c, fora), c))
    return saida


DA_ESQUADRIA = ("antes", "depois", "largura")


def cotas_abertura(p, abertura_id) -> list:
    """Distâncias livres de cada lado do vão e a largura, do lado oposto ao da folha."""
    ab = p.abertura(abertura_id)
    w = p.parede(ab.parede)
    ux, uy, _ = geo.eixo(w)
    nx, ny = -uy, ux
    ini, fim = ab.centro - ab.largura / 2, ab.centro + ab.largura / 2

    def ponto(s, fora):
        return w.x1 + ux * s + nx * fora, w.y1 + uy * s + ny * fora
    perto = -ab.lado * (w.espessura / 2 + AFASTAMENTO)
    longe = -ab.lado * (w.espessura / 2 + AFASTAMENTO * 2.1)        # a largura fica noutra linha, sem sobrepor
    antes, depois = esquadrias.distancias(p, w.id, ab.centro, ab.largura, ab.id)
    saida = []
    if antes >= -1e-6:
        saida.append(Cota("antes", 0, ponto(ini - antes, perto), ponto(ini, perto), max(antes, 0.0)))
    if depois >= -1e-6:
        saida.append(Cota("depois", 0, ponto(fim, perto), ponto(fim + depois, perto), max(depois, 0.0)))
    saida.append(Cota("largura", 0, ponto(ini, longe), ponto(fim, longe), ab.largura))
    return saida


def aplicar(p, cat, item_id, cota: Cota, valor: float, ponta: int = 1) -> None:
    """Chamar dentro de ``Documento.executar``."""
    if not math.isfinite(valor) or not 0 < valor <= paredes.MAXIMO:
        raise op.ErroOperacao("O valor vai de pouco mais que zero a 200 m.")
    if cota.tipo in ("antes", "depois"):
        esquadrias.mudar_distancia(p, item_id, cota.tipo, valor)
        return
    if cota.tipo == "largura":
        op.alterar_abertura(p, item_id, largura=valor)
        ab = p.abertura(item_id)
        if not esquadrias.cabe(p, ab.parede, ab.centro, ab.largura, ab.id):
            raise op.ErroOperacao("Com essa largura o vão invadiria uma parede, outra esquadria ou a ponta.")
        return
    parede_id = item_id
    if cota.tipo == "comprimento":
        paredes.mudar_comprimento(p, cat, parede_id, valor, ponta)
        return
    distancia = cota.lado * (cota.valor - valor)                  # aproximar-se do lado reduz o vão dele
    if abs(distancia) > 1e-6:
        paredes.deslocar(p, cat, parede_id, distancia)
