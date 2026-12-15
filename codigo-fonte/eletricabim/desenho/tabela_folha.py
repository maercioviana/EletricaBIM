# SPDX-License-Identifier: GPL-3.0-or-later
"""Uma tabela no papel: larguras, quebra de linhas, partes que continuam em outra janela e onde cabe na prancha."""
from __future__ import annotations

from dataclasses import dataclass

from ..modelo import pranchas as pr
from . import carimbo as desenho_carimbo
from .primitivas import TINTA, Area, Linha, Texto
from .tabelas import Desenho, Fonte

LETRA, LETRA_MINIMA = 2.5, 1.8                    # mm no papel
SIMBOLO_MM, LINHA_SIMBOLO = 5.0, 8.0
ALTURA_TITULO = 7.0
RESPIRO = 1.0                                     # de cada lado da célula
FOLGA = 3.0                                       # entre janelas, ao procurar lugar
PARTE_MINIMA = 40.0                               # uma parte menor que isto não vale a pena
_FINA, _CABECA, _GRUPO, _VERMELHO = 0.18, "#e5e7eb", "#f3f4f6", "#b91c1c"


def _quebrar(texto, largura, medir, letra, negrito) -> list:
    """Linhas que cabem na largura; uma palavra maior que ela é partida, e nada se perde."""
    linhas, atual = [], ""
    for palavra in texto.split():
        tentativa = f"{atual} {palavra}" if atual else palavra
        if medir(tentativa, letra, negrito) <= largura:
            atual = tentativa
            continue
        if atual:
            linhas.append(atual)
        while len(palavra) > 1 and medir(palavra, letra, negrito) > largura:
            k = len(palavra) - 1
            while k > 1 and medir(palavra[:k], letra, negrito) > largura:
                k -= 1
            linhas.append(palavra[:k])
            palavra = palavra[k:]
        atual = palavra
    return linhas + [atual]


def _inteira(linha) -> bool:
    return linha.estilo in ("nota", "grupo")


def _colunas(tabela, medir) -> list:
    """[(menor largura sem partir palavra, largura numa linha só)] na letra normal."""
    out = []
    for k, nome in enumerate(tabela.colunas):
        minima = max((medir(x, LETRA, True) for x in nome.split()), default=0.0)
        cheia = minima
        for linha in tabela.linhas:
            if _inteira(linha):
                continue
            v, negrito = linha.celulas[k], linha.estilo == "total"
            if isinstance(v, Desenho):
                minima, cheia = max(minima, 12.0), max(cheia, 12.0)
                continue
            minima = max([minima, *(medir(x, LETRA, negrito) for x in v.split())])
            cheia = max(cheia, medir(v, LETRA, negrito))
        out.append((minima + 2 * RESPIRO + 0.2, max(cheia, minima) + 2 * RESPIRO + 0.2))
    return out


@dataclass
class Plano:
    """A tabela já quebrada para uma largura."""
    tabela: object
    letra: float
    larguras: list
    cabeca: list                                  # textos quebrados do cabeçalho
    linhas: list                                  # [(altura, [células quebradas])]

    @property
    def altura_cabeca(self):
        return _altura(self.cabeca, self.letra)


def _altura(celulas, letra) -> float:
    n = max((len(c) for c in celulas if not isinstance(c, Desenho)), default=1)
    return max(n * letra * 1.4 + 1.4, LINHA_SIMBOLO if any(isinstance(c, Desenho) for c in celulas) else 0.0)


def largura_natural(tabela, medir) -> float:
    """Para a tabela sair sem quebrar linha, com textos muito longos limitados."""
    titulo = medir(tabela.titulo, 3.5, True) + 4 * RESPIRO
    return max(sum(max(a, min(b, 90.0)) for a, b in _colunas(tabela, medir)), titulo, pr.MINIMO_JANELA)


def planejar(tabela, w, medir) -> Plano:
    colunas = _colunas(tabela, medir)
    minimas, cheias = sum(a for a, _ in colunas), sum(b for _, b in colunas)
    letra = LETRA
    if cheias <= w:
        larguras = [b * w / cheias for _, b in colunas] if cheias else []
    elif minimas <= w:
        larguras = [a + (b - a) * (w - minimas) / (cheias - minimas) for a, b in colunas]
    else:
        letra = max(LETRA * w / minimas, LETRA_MINIMA)
        larguras = [a * w / minimas for a, _ in colunas]

    def celulas(valores, negrito):
        return [v if isinstance(v, Desenho) else _quebrar(v, lw - 2 * RESPIRO, medir, letra, negrito)
                for v, lw in zip(valores, larguras)]
    cabeca = celulas(tabela.colunas, True)
    linhas = []
    for linha in tabela.linhas:
        prontas = ([_quebrar(linha.celulas[0], w - 2 * RESPIRO, medir, letra, linha.estilo == "grupo")]
                   if _inteira(linha) else celulas(linha.celulas, linha.estilo == "total"))
        linhas.append((_altura(prontas, letra), prontas))
    return Plano(tabela, letra, larguras, cabeca, linhas)


def ate_onde(plano, inicio, h, com_titulo=True) -> tuple:
    """(primeira linha que não coube, altura usada)."""
    y = (ALTURA_TITULO if com_titulo else 0.0) + plano.altura_cabeca
    k = inicio
    while k < len(plano.linhas) and y + plano.linhas[k][0] <= h + 1e-6:
        y += plano.linhas[k][0]
        k += 1
    # o nome de um grupo não fica sozinho no pé da folha
    if inicio < k - 1 and k < len(plano.linhas) and plano.tabela.linhas[k - 1].estilo == "grupo":
        k -= 1
        y -= plano.linhas[k][0]
    return k, y


def _desenho(d, x, y, w, h) -> list:
    pontos = [q for _, pts, _ in d.tracos for q in pts]
    cx = (min(a for a, _ in pontos) + max(a for a, _ in pontos)) / 2
    cy = (min(b for _, b in pontos) + max(b for _, b in pontos)) / 2

    def papel(q):
        return x + w / 2 + (q[0] - cx) * SIMBOLO_MM, y + h / 2 - (q[1] - cy) * SIMBOLO_MM
    out = []
    for tipo, pts, cheio in d.tracos:
        qs = [papel(q) for q in pts]
        out.append(Area([qs], d.cor, d.cor, 0.25) if cheio else Linha(qs, 0.25, d.cor, fechada=tipo == "poligono"))
    return out


def desenhar(plano, x, y, inicio, h, com_titulo=True) -> tuple:
    """(itens, primeira linha que não coube, altura usada) da parte que começa em ``inicio``."""
    fim, usada = ate_onde(plano, inicio, h, com_titulo)
    letra, total, itens = plano.letra, sum(plano.larguras), []
    passo = letra * 1.4

    def ret(x0, y0, w0, h0, fundo=None):
        itens.append(Area([[(x0, y0), (x0 + w0, y0), (x0 + w0, y0 + h0), (x0, y0 + h0)]], fundo, largura=_FINA))

    def escrever(linhas, x0, y0, w0, h0, alinhamento, negrito, cor):
        topo = y0 + (h0 - passo * len(linhas)) / 2
        for k, texto in enumerate(linhas):
            if texto:
                itens.append(Texto(x0 + RESPIRO, topo + k * passo, w0 - 2 * RESPIRO, passo, texto, letra, alinhamento,
                                   negrito, cor))
    if com_titulo:
        ret(x, y, total, ALTURA_TITULO)
        titulo = plano.tabela.titulo + (" (continuação)" if inicio else "")
        itens.append(Texto(x + RESPIRO, y, total - 2 * RESPIRO, ALTURA_TITULO, titulo, 3.5, "c", True))
        y += ALTURA_TITULO
    # coluna só de números (com no máximo a unidade de uma letra) vai à direita
    normais = [l for l in plano.tabela.linhas if not _inteira(l)]
    alinhar = ["d" if normais and all(isinstance(l.celulas[k], str) and (l.celulas[k][:1] in "0123456789~—")
                                      and sum(map(str.isalpha, l.celulas[k])) <= 1 for l in normais) else "e" for k in range(len(plano.larguras))]
    partes = [("cabeca", plano.altura_cabeca, plano.cabeca)] + [
        (plano.tabela.linhas[k].estilo, *plano.linhas[k]) for k in range(inicio, fim)]
    for estilo, altura, celulas in partes:
        cor = _VERMELHO if estilo == "erro" or (estilo == "nota" and celulas[0][0].startswith(("QUADRO INVÁLIDO", "Atenção"))) \
            else TINTA
        negrito = estilo in ("cabeca", "total", "grupo")
        fundo = {"cabeca": _CABECA, "grupo": _GRUPO, "total": _GRUPO}.get(estilo)
        x0 = x
        for k, celula in enumerate(celulas):
            lw = total if estilo in ("nota", "grupo") else plano.larguras[k]
            ret(x0, y, lw, altura, fundo)
            if isinstance(celula, Desenho):
                itens += _desenho(celula, x0, y, lw, altura)
            else:
                escrever(celula, x0, y, lw, altura, "c" if estilo == "cabeca" else "e" if lw == total else alinhar[k],
                         negrito, cor)
            x0 += lw
        y += altura
    return itens, fim, usada


class Planos:
    """Os planos de uma folha (ou de uma inserção), feitos uma vez por tabela e largura."""

    def __init__(self, p, cat, cad, medir):
        self.p, self.medir, self.fonte = p, medir, Fonte(p, cat, cad)
        self._planos, self._fins = {}, {}

    def plano(self, chave, w) -> Plano:
        w = round(w, 3)
        if (chave, w) not in self._planos:
            self._planos[chave, w] = planejar(self.fonte.tabela(chave), w, self.medir)
        return self._planos[chave, w]

    def inicio(self, j, vistos=()) -> int:
        """Uma janela de continuação começa onde a anterior parou."""
        antes = next((x for x in self.p.janelas if x.id == j.continua), None) if j.continua else None
        if antes is None or antes.tabela != j.tabela or antes.id in vistos:
            return 0
        chave = (antes.id, antes.w, antes.h, antes.mostrar_titulo)
        if chave not in self._fins:
            self._fins[chave] = ate_onde(self.plano(antes.tabela, antes.w), self.inicio(antes, (*vistos, j.id)),
                                         antes.h, antes.mostrar_titulo)[0]
        return self._fins[chave]


# -- onde colocar ----------------------------------------------------------------

def _ocupados(p, folha, medir, fora="") -> list:
    """(x0, y0, x1, y1) do carimbo e das janelas, títulos inclusive."""
    _, ret, _ = desenho_carimbo.desenhar(p, folha, [], medir)
    out = [(ret[0], ret[1], ret[0] + ret[2], ret[1] + ret[3])] if ret else []
    for j in pr.janelas_de(p, folha.id):
        if j.id != fora:
            out.append((j.x, j.y, j.x + j.w, j.y + j.h + pr.espaco_do_titulo(j)))
    return out


def _livre_abaixo(folha, ocupados, x, y, w) -> float:
    """Altura livre a partir de (x, y) numa faixa de largura ``w``; negativa se o ponto está tomado."""
    _, ay, _, ah = pr.area_util(folha)
    fundo = ay + ah
    for x0, y0, x1, y1 in ocupados:
        if min(x1, x + w) - max(x0, x) <= 0.01 or y1 <= y + 0.01:
            continue
        if y0 <= y + 0.01:
            return -1.0
        fundo = min(fundo, y0 - FOLGA)
    return fundo - y


def lugar(p, folha, w, h, medir) -> tuple | None:
    """(x, y, altura livre): o primeiro canto em que cabe inteira; se em nenhum, o de maior altura."""
    ax, ay, aw, _ = pr.area_util(folha)
    ocupados = _ocupados(p, folha, medir)
    cantos = []
    for y in sorted({ay, *(o[3] + FOLGA for o in ocupados)}):
        for x in sorted({ax, *(o[2] + FOLGA for o in ocupados)}):
            if ax - 0.01 <= x and x + w <= ax + aw + 0.01:
                livre = _livre_abaixo(folha, ocupados, x, y, w)
                if livre >= h - 1e-6:
                    return x, y, livre
                cantos.append((x, y, livre))
    return max(cantos, key=lambda c: c[2], default=None)


def colocar(p, cat, cad, medir, prancha_id, chaves, nova_folha, continua="") -> list:
    """Insere as tabelas a partir da prancha dada (None: numa nova). O que não cabe vai para pranchas novas, criadas por
    ``nova_folha(p) -> id``; uma tabela grande é dividida em partes. ``continua``: janela cujo resto se quer colocar.
    Devolve os ids das janelas criadas."""
    planos, criadas, folha = Planos(p, cat, cad, medir), [], prancha_id
    proprias = set()                                  # pranchas em que se pode dividir uma tabela
    if folha is not None and not pr.janelas_de(p, folha):
        proprias.add(folha)
    for chave in chaves:
        tabela = planos.fonte.tabela(chave)
        if not tabela.linhas:
            raise pr.ErroPrancha(f"{tabela.titulo}: {tabela.vazia}")
        anterior = pr.janela(p, continua) if continua else None
        inicio = ate_onde(planos.plano(chave, anterior.w), planos.inicio(anterior), anterior.h,
                          anterior.mostrar_titulo)[0] if anterior else 0
        while inicio < len(tabela.linhas):
            if folha is None:
                folha = nova_folha(p)
                proprias.add(folha)
            destino = pr.prancha(p, folha)
            _, _, largura_util, altura_util = pr.area_util(destino)
            w = min(largura_natural(tabela, medir), largura_util)
            plano = planos.plano(chave, w)
            inteira = ate_onde(plano, inicio, float("inf"))[1]
            onde = lugar(p, destino, w, inteira, medir)
            cabe = onde is not None and onde[2] >= inteira - 1e-6
            # só se divide o que não caberia inteiro numa folha vazia
            dividir = folha in proprias and (inicio or inteira > altura_util or not pr.janelas_de(p, folha))
            if cabe or (onde is not None and dividir and onde[2] >= PARTE_MINIMA):
                fim, usada = ate_onde(plano, inicio, onde[2])
                if fim > inicio:
                    j = pr.nova_tabela(p, folha, chave, (onde[0], onde[1], w, max(usada + 0.01, pr.MINIMO_JANELA)),
                                       anterior.id if anterior else "")
                    criadas.append(j.id)
                    anterior, inicio = j, fim
                    continue
            if folha in proprias and not pr.janelas_de(p, folha):
                raise pr.ErroPrancha(f"{tabela.titulo}: não cabe nem numa prancha vazia deste formato. Use uma folha maior.")
            folha = None
    return criadas


def altura_para(p, planos, j) -> float:
    """A altura que mostra o resto da tabela, sem passar do que está livre abaixo da janela."""
    folha = pr.prancha(p, j.prancha)
    plano = planos.plano(j.tabela, j.w)
    livre = _livre_abaixo(folha, _ocupados(p, folha, planos.medir, j.id), j.x, j.y, j.w)
    h = max(livre, 0.0) if livre > 0 else j.h
    return max(ate_onde(plano, planos.inicio(j), h, j.mostrar_titulo)[1] + 0.01, pr.MINIMO_JANELA)
