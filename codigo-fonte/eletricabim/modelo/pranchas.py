# SPDX-License-Identifier: GPL-3.0-or-later
"""Pranchas e as janelas delas (sem Qt). Medidas em milímetros de papel, origem no canto superior esquerdo,
y para baixo; o centro de uma janela de planta (``cx``, ``cy``) é em metros do modelo."""
from __future__ import annotations

import copy
import math

from .operacoes import ErroOperacao
from .projeto import JanelaPrancha, Prancha

PERSONALIZADO = "Personalizado"
FORMATOS = {                                   # (lado menor, lado maior); a mesma lista do plugin de tubulação
    "A0": (841.0, 1189.0), "A1": (594.0, 841.0), "A2": (420.0, 594.0), "A3": (297.0, 420.0), "A4": (210.0, 297.0),
    "A5": (148.0, 210.0), "ANSI A": (215.9, 279.4), "ANSI B": (279.4, 431.8), "ANSI C": (431.8, 558.8),
    "ANSI D": (558.8, 863.6), "ANSI E": (863.6, 1117.6), "ARCH D": (609.6, 914.4), "ARCH E": (914.4, 1219.2),
    "A0 alongada": (841.0, 1500.0), "A1 alongada": (594.0, 1050.0),
}
PERSONALIZADO_INICIAL = (500.0, 700.0)
ESCALAS = [20, 25, 50, 75, 100, 125, 150, 200, 250, 500, 1000]
ESCALA_MAXIMA = 5000
DETALHES = ("baixo", "médio", "alto")
MINIMO_JANELA = 20.0
LADO_PERSONALIZADO = (100.0, 3000.0)
MARGEM_MAXIMA = 100.0
UTIL_MINIMA = 50.0
ESPACO_TITULO = 10.0

_ARQUITETURA = frozenset({"Paredes", "Eixos", "Esquadrias", "Ambientes", "Pilares"})
DISCIPLINAS = {                                # chave: (rótulo, título, camadas; None: todas)
    "eletrica": ("Elétrica", "PLANTA DE PONTOS E ELETRODUTOS", _ARQUITETURA | {"Elétrica", "Eletrodutos"}),
    "dados": ("Dados", "PLANTA DE DADOS", _ARQUITETURA | {"Dados"}),
    "solar": ("Solar", "PLANTA SOLAR FOTOVOLTAICA", _ARQUITETURA | {"Solar"}),
    "aterramento": ("Aterramento", "PLANTA DE ATERRAMENTO E SPDA", _ARQUITETURA | {"Aterramento"}),
    "arquitetura": ("Arquitetura", "PLANTA BAIXA", _ARQUITETURA),
    "estrutura": ("Estrutura", "PLANTA DE ESTRUTURA", {"Paredes", "Eixos", "Pilares", "Vigas", "Lajes"}),
    "fundacoes": ("Fundações", "PLANTA DE FUNDAÇÕES", {"Eixos", "Pilares", "Fundações"}),
    "tudo": ("Tudo", "PLANTA GERAL", None),
}

# chave: (nome na lista, título no papel). «cargas» é uma por quadro: «cargas:QD-1»
TABELAS = {
    "cargas": ("Quadro de cargas", "QUADRO DE CARGAS"),
    "circuitos": ("Dimensionamento dos circuitos", "DIMENSIONAMENTO DOS CIRCUITOS"),
    "quadros": ("Proteção e alimentadores", "PROTEÇÃO E ALIMENTADORES DOS QUADROS"),
    "demanda": ("Demanda da entrada", "DEMANDA DA ENTRADA"),
    "eletrodutos": ("Eletrodutos e ocupação", "ELETRODUTOS E OCUPAÇÃO"),
    "cabos": ("Resumo de cabos", "RESUMO DE CABOS"),
    "cabos_circuito": ("Cabos por circuito", "CABOS POR CIRCUITO"),
    "parametros": ("Parâmetros de cálculo", "PARÂMETROS DE CÁLCULO"),
    "avisos": ("Avisos do cálculo", "AVISOS DO CÁLCULO"),
    "materiais": ("Lista de materiais", "LISTA DE MATERIAIS"),
    "orcamento": ("Orçamento de materiais", "ORÇAMENTO DE MATERIAIS"),
    "simbologia": ("Simbologia", "SIMBOLOGIA"),
}


def titulo_da_tabela(chave) -> str:
    base, _, resto = chave.partition(":")
    return TABELAS[base][1] + (f" – {resto}" if resto else "")


class ErroPrancha(ErroOperacao):
    """Pedido recusado numa prancha; a mensagem é mostrada ao usuário."""


def _numero(valor, nome, minimo, maximo) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        raise ErroPrancha(f"{nome}: número inválido.")
    if not minimo <= valor <= maximo:
        raise ErroPrancha(f"{nome}: use um valor de {minimo:g} a {maximo:g}.")
    return float(valor)


def _logico(valor, nome) -> bool:
    if not isinstance(valor, bool):
        raise ErroPrancha(f"{nome}: valor inválido.")
    return valor


def _texto(valor, nome) -> str:
    if not isinstance(valor, str):
        raise ErroPrancha(f"{nome}: texto inválido.")
    return valor


def prancha(p, ident) -> Prancha:
    achada = next((x for x in p.pranchas if x.id == ident), None)
    if achada is None:
        raise ErroPrancha("Essa prancha não existe mais.")
    return achada


def janela(p, ident) -> JanelaPrancha:
    achada = next((x for x in p.janelas if x.id == ident), None)
    if achada is None:
        raise ErroPrancha("Essa janela não existe mais.")
    return achada


def janelas_de(p, ident) -> list:
    return [j for j in p.janelas if j.prancha == ident]


def espaco_do_titulo(j) -> float:
    """O que a janela ocupa embaixo dela; a tabela leva o título dentro."""
    return ESPACO_TITULO if j.mostrar_titulo and not j.tabela else 0.0


def numero(p, j) -> int:
    """O da janela na prancha. Tabelas e vistas são contadas à parte: o número da vista sai impresso."""
    iguais = [x.id for x in janelas_de(p, j.prancha) if bool(x.tabela) == bool(j.tabela)]
    return iguais.index(j.id) + 1


def tamanho(pr) -> tuple:
    """(largura, altura) da folha em mm, já na orientação."""
    if pr.formato == PERSONALIZADO:
        menor, maior = sorted((pr.largura, pr.altura))
    else:
        menor, maior = FORMATOS[pr.formato]
    return (maior, menor) if pr.paisagem else (menor, maior)


def area_util(pr) -> tuple:
    w, h = tamanho(pr)
    return pr.margem_esq, pr.margem_sup, w - pr.margem_esq - pr.margem_dir, h - pr.margem_sup - pr.margem_inf


def _nome_livre(p, base=None) -> str:
    usados = {x.nome for x in p.pranchas}
    if base is None:
        k = 1
        while f"Prancha {k:02d}" in usados:
            k += 1
        return f"Prancha {k:02d}"
    nome, k = base, 2
    while nome in usados:
        nome, k = f"{base} ({k})", k + 1
    return nome


def _conferir_prancha(pr) -> None:
    if pr.formato != PERSONALIZADO and pr.formato not in FORMATOS:
        raise ErroPrancha(f"Formato desconhecido: {pr.formato}.")
    pr.nome = _texto(pr.nome, "Nome").strip()
    if not pr.nome:
        raise ErroPrancha("Dê um nome à prancha.")
    pr.conteudo = _texto(pr.conteudo, "Conteúdo")
    for chave in ("paisagem", "moldura", "com_carimbo"):
        _logico(getattr(pr, chave), chave)
    if pr.formato == PERSONALIZADO:
        pr.largura = _numero(pr.largura, "Largura da folha", *LADO_PERSONALIZADO)
        pr.altura = _numero(pr.altura, "Altura da folha", *LADO_PERSONALIZADO)
    for chave, nome in (("margem_esq", "esquerda"), ("margem_dir", "direita"), ("margem_sup", "superior"),
                        ("margem_inf", "inferior")):
        setattr(pr, chave, _numero(getattr(pr, chave), f"Margem {nome}", 0.0, MARGEM_MAXIMA))
    _, _, w, h = area_util(pr)
    if w < UTIL_MINIMA or h < UTIL_MINIMA:
        raise ErroPrancha(f"Com essas margens a área útil fica menor que {UTIL_MINIMA:g} × {UTIL_MINIMA:g} mm.")


_DA_PRANCHA = ("nome", "formato", "paisagem", "largura", "altura", "margem_esq", "margem_dir", "margem_sup",
               "margem_inf", "moldura", "com_carimbo", "conteudo")


def alterar(p, ident, **campos) -> None:
    atual = prancha(p, ident)
    nova = copy.deepcopy(atual)
    for chave, valor in campos.items():
        if chave not in _DA_PRANCHA:
            raise ErroPrancha(f"A prancha não tem a opção «{chave}».")
        setattr(nova, chave, valor)
    if nova.formato == PERSONALIZADO and atual.formato != PERSONALIZADO:
        if not atual.largura and "largura" not in campos:
            nova.largura = PERSONALIZADO_INICIAL[0]
        if not atual.altura and "altura" not in campos:
            nova.altura = PERSONALIZADO_INICIAL[1]
    _conferir_prancha(nova)
    p.pranchas[p.pranchas.index(atual)] = nova
    atual.__dict__.update(nova.__dict__)                  # quem guarda o objeto continua vendo o atual
    p.pranchas[p.pranchas.index(nova)] = atual


def nova_prancha(p, formato="A3", paisagem=True, nome="") -> Prancha:
    nova = Prancha("", nome.strip() or _nome_livre(p), formato, paisagem)
    if formato == PERSONALIZADO:
        nova.largura, nova.altura = 420.0, 297.0            # ponto de partida, editável
    _conferir_prancha(nova)
    nova.id = p.novo_id("f")
    p.pranchas.append(nova)
    return nova


def duplicar(p, ident) -> Prancha:
    de = prancha(p, ident)
    nova = copy.deepcopy(de)
    nova.nome = _nome_livre(p, f"{de.nome} (cópia)")
    nova.id = p.novo_id("f")
    p.pranchas.insert(p.pranchas.index(de) + 1, nova)
    for j in janelas_de(p, ident):
        c = copy.deepcopy(j)
        c.id, c.prancha = p.novo_id("j"), nova.id
        p.janelas.append(c)
    return nova


def mover_ordem(p, ident, delta: int) -> None:
    atual = prancha(p, ident)
    i = p.pranchas.index(atual)
    p.pranchas.pop(i)
    p.pranchas.insert(min(max(i + int(delta), 0), len(p.pranchas)), atual)


def excluir(p, ident) -> None:
    alvo = prancha(p, ident)
    for j in janelas_de(p, ident):
        excluir_janela(p, j.id)
    p.pranchas.remove(alvo)


# -- janelas --------------------------------------------------------------------
def _conferir_janela(j) -> None:
    j.x = _numero(j.x, "Posição X", -5000.0, 5000.0)
    j.y = _numero(j.y, "Posição Y", -5000.0, 5000.0)
    j.w = _numero(j.w, "Largura da janela", MINIMO_JANELA, 3000.0)
    j.h = _numero(j.h, "Altura da janela", MINIMO_JANELA, 3000.0)
    j.escala = int(round(_numero(j.escala, "Escala 1:N", 1, ESCALA_MAXIMA)))
    _texto(j.vista, "Vista")
    if j.tabela and _texto(j.tabela, "Tabela").partition(":")[0] not in TABELAS:
        raise ErroPrancha("Essa tabela não existe.")
    if (j.cx is None) != (j.cy is None):
        raise ErroPrancha("O centro do desenho precisa de X e Y.")
    if j.cx is not None:
        j.cx = _numero(j.cx, "Centro X", -1e7, 1e7)
        j.cy = _numero(j.cy, "Centro Y", -1e7, 1e7)
    for chave in ("automatica", "mostrar_titulo", "contorno", "norte", "escala_grafica"):
        _logico(getattr(j, chave), chave)


_DA_JANELA = ("x", "y", "w", "h", "vista", "escala", "automatica", "cx", "cy", "mostrar_titulo", "contorno",
              "norte", "escala_grafica", "tabela")


def _conferir_vista(p, ident) -> None:
    if not any(v.id == ident for v in p.vistas):
        raise ErroPrancha("Essa vista não existe.")


def alterar_janela(p, ident, **campos) -> None:
    atual = janela(p, ident)
    nova = copy.deepcopy(atual)
    for chave, valor in campos.items():
        if chave not in _DA_JANELA:
            raise ErroPrancha(f"A janela não tem a opção «{chave}».")
        setattr(nova, chave, copy.deepcopy(valor))
    if "vista" in campos:
        _conferir_vista(p, nova.vista)
    _conferir_janela(nova)
    atual.__dict__.update(nova.__dict__)


def nova_janela(p, prancha_id, vista_id, retangulo=None, reserva_inferior: float = 0.0):
    destino = prancha(p, prancha_id)
    _conferir_vista(p, vista_id)
    if retangulo is None:
        x, y, w, h = area_util(destino)
        retangulo = (x, y, w, max(h - ESPACO_TITULO - max(reserva_inferior, 0.0), MINIMO_JANELA))
    nova = JanelaPrancha("", prancha_id, *retangulo, vista=vista_id)
    _conferir_janela(nova)
    nova.id = p.novo_id("j")
    p.janelas.append(nova)
    return nova


def nova_tabela(p, prancha_id, tabela, retangulo, continua=""):
    prancha(p, prancha_id)
    nova = JanelaPrancha("", prancha_id, *retangulo, tabela=tabela, continua=continua)
    if not tabela:
        raise ErroPrancha("Escolha a tabela.")
    _conferir_janela(nova)
    nova.id = p.novo_id("j")
    p.janelas.append(nova)
    return nova


def janela_de_planta(p, prancha_id, pav, disciplina="eletrica", retangulo=None, reserva_inferior: float = 0.0):
    """Cria uma vista de planta e já a coloca na prancha."""
    from . import vistas
    antes, proximo = list(p.vistas), p.proximo_id
    try:
        v = vistas.nova(p, "planta", pav, disciplina=disciplina)
        return nova_janela(p, prancha_id, v.id, retangulo, reserva_inferior)
    except ErroPrancha:
        p.vistas, p.proximo_id = antes, proximo               # janela recusada não deixa vista sobrando
        raise


def duplicar_janela(p, ident):
    nova = copy.deepcopy(janela(p, ident))
    nova.id = p.novo_id("j")
    nova.x, nova.y = nova.x + 5.0, nova.y + 5.0
    _conferir_janela(nova)
    p.janelas.append(nova)
    return nova


def excluir_janela(p, ident) -> None:
    alvo = janela(p, ident)
    p.janelas.remove(alvo)
    for j in p.janelas:                                   # a parte seguinte da tabela passa a seguir a anterior
        if j.continua == ident:
            j.continua = alvo.continua


def encaixar(pr, outras, retangulo, tol: float = 2.0, bordas: str = "mover") -> tuple:
    """Cola as bordas que se mexem nas margens e nas bordas das outras janelas."""
    x, y, w, h = retangulo
    ax, ay, aw, ah = area_util(pr)
    alvos_x = [ax, ax + aw, *(v for o in outras for v in (o.x, o.x + o.w))]
    alvos_y = [ay, ay + ah, *(v for o in outras for v in (o.y, o.y + o.h))]

    def ajuste(posicoes, alvos) -> float:
        difs = [alvo - pos for pos in posicoes for alvo in alvos if abs(alvo - pos) <= tol]
        return min(difs, key=abs) if difs else 0.0

    if bordas == "mover":
        x += ajuste((x, x + w), alvos_x)
        y += ajuste((y, y + h), alvos_y)
    else:
        if "e" in bordas:
            d = ajuste((x,), alvos_x)
            x, w = x + d, w - d
        if "d" in bordas:
            w += ajuste((x + w,), alvos_x)
        if "s" in bordas:
            d = ajuste((y,), alvos_y)
            y, h = y + d, h - d
        if "i" in bordas:
            h += ajuste((y + h,), alvos_y)
    return tuple(round(v, 4) for v in (x, y, w, h))
