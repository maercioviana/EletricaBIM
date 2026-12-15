# SPDX-License-Identifier: GPL-3.0-or-later
"""O que há numa folha, em milímetros de papel (origem no canto superior esquerdo, y para baixo). Sem Qt: a
tela, o PDF e, mais tarde, o DXF desenham a mesma lista."""
from __future__ import annotations

from dataclasses import dataclass, field

TINTA = "#111827"


@dataclass
class Linha:
    pontos: list
    largura: float = 0.25
    cor: str = TINTA
    tracejada: bool = False
    fechada: bool = False


@dataclass
class Area:
    aneis: list                          # o primeiro é o de fora; os outros são furos
    preencher: str | None = None
    contorno: str | None = TINTA
    largura: float = 0.25


@dataclass
class Texto:
    x: float                             # caixa em mm
    y: float
    w: float
    h: float
    texto: str
    altura: float                        # da fonte, em mm
    alinhamento: str = "e"               # "e" esquerda, "c" centro, "d" direita
    negrito: bool = False
    cor: str = TINTA


@dataclass
class Figura:
    recurso: str                         # chave em Projeto.recursos
    matriz: tuple                        # (a, b, c, d, e, f): x = a·px + c·py + e; y = b·px + d·py + f
    largura_px: int
    altura_px: int
    opacidade: float = 1.0


@dataclass
class Grupo:
    recorte: tuple                       # (x, y, w, h): nada aparece fora
    itens: list = field(default_factory=list)


@dataclass(frozen=True)
class Aviso:
    codigo: str
    texto: str
    janela: str = ""


@dataclass
class Folha:
    largura: float
    altura: float
    itens: list = field(default_factory=list)
    so_tela: list = field(default_factory=list)    # contornos das janelas: nunca vão para o PDF
    avisos: list = field(default_factory=list)
    escalas: dict = field(default_factory=dict)    # {id da janela: N de 1:N} com que cada uma foi montada
    alvo: tuple | None = None                      # numa vista em 3D: onde caiu o centro do modelo
