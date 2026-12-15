# SPDX-License-Identifier: GPL-3.0-or-later
"""Quadro de cargas e diagrama unifilar como folhas A3 (primitivas em mm, sem Qt). A tela e o PDF desenham o mesmo."""
from __future__ import annotations

import datetime
import math
import textwrap

from ..calculo import demanda_light
from ..calculo import quadro_cargas as qc
from ..calculo.entrada import NOMES_DAS_FASES
from .folha import AVISO_PREVIA
from .primitivas import Area, Folha, Linha, Texto

LARGURA, ALTURA, MARGEM = 420.0, 297.0, 10.0
UTIL = LARGURA - 2 * MARGEM
TOPO, FUNDO = 30.0, ALTURA - MARGEM - 8.0          # faixa livre para o conteúdo
VERMELHO, CINZA, CLARO = "#b91c1c", "#4b5563", "#e5e7eb"
_LETRA = 2.5
_LETRA_MINIMA = 1.6
_COLUNAS = (17, 75, 20, 17, 13, 12, 17, 17, 17, 17, 14, 21, 14, 15, 13, 16, 13, 46, 26)      # soma: largura útil
_LINHA = 6.0


class _Folhas:
    def __init__(self, doc, titulo, medir):
        self.doc, self.titulo, self.medir = doc, titulo, medir
        self.folhas = []
        self.y = 0.0

    @property
    def itens(self):
        return self.folhas[-1].itens

    def nova(self):
        self.folhas.append(Folha(LARGURA, ALTURA))
        self.ret(MARGEM, MARGEM, UTIL, ALTURA - 2 * MARGEM, 0.5)
        self.texto(MARGEM + 3, MARGEM + 2, 250, 8, self.titulo, 5.0, negrito=True)
        self.texto(MARGEM + 3, MARGEM + 10, 250, 5, f"Projeto: {self.doc.projeto}", 3.0)
        self.texto(LARGURA - MARGEM - 133, MARGEM + 10, 130, 5, f"Sistema {self.doc.sistema} V · aterramento "
                   f"{self.doc.esquema} · {datetime.date.today():%d/%m/%Y}", 3.0, alinhamento="d")
        self.linha([(MARGEM, TOPO - 4), (LARGURA - MARGEM, TOPO - 4)], 0.35)
        self.texto(MARGEM + 3, FUNDO + 1.5, 300, 5, AVISO_PREVIA, 3.0, cor=VERMELHO, negrito=True)
        self.y = TOPO

    def reservar(self, altura):
        if not self.folhas or self.y + altura > FUNDO:
            self.nova()

    def ret(self, x, y, w, h, largura=0.18, preencher=None):
        self.itens.append(Area([[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]], preencher, largura=largura))

    def linha(self, pontos, largura=0.35, **kw):
        self.itens.append(Linha(pontos, largura, **kw))

    def texto(self, x, y, w, h, texto, altura=_LETRA, **kw):
        """Texto comprido diminui até o mínimo; se ainda sobrar, é cortado com «…»."""
        if not texto:
            return
        negrito = kw.get("negrito", False)
        mede = self.medir(texto, altura, negrito)
        if mede > w:
            altura = max(altura * w / mede, _LETRA_MINIMA)
            if self.medir(texto, altura, negrito) > w + 1e-6:
                while len(texto) > 1 and self.medir(texto + "…", altura, negrito) > w:
                    texto = texto[:-1]
                texto += "…"
        self.itens.append(Texto(x, y, w, h, texto, altura, **kw))

    def paragrafos(self, titulo, linhas, altura=2.6):
        """Bloco de texto corrido, com quebra de linha e de folha."""
        colunas = int((UTIL - 10) / (altura * 0.56))
        partes = [x for t in linhas for x in (textwrap.wrap(t, colunas) or [""])]
        self.reservar(6 + 4.2 * min(len(partes), 3))
        self.texto(MARGEM + 3, self.y, UTIL - 6, 5, titulo, 3.0, negrito=True)
        self.y += 5.5
        for t in partes:
            self.reservar(4.2)
            cor = VERMELHO if t.startswith(("QUADRO INVÁLIDO", "Atenção")) else "#111827"
            self.texto(MARGEM + 5, self.y, UTIL - 10, 4, t, altura, cor=cor)
            self.y += 4.2
        self.y += 3


def _celula(v) -> str:
    if v is None:
        return "—"
    return v if isinstance(v, str) else f"{v:g}".replace(".", ",") if abs(v) < 1e5 else f"{v:.0f}"


def _linha_tabela(f, textos, **kw):
    x = MARGEM
    for k, (texto, w) in enumerate(zip(textos, _COLUNAS)):
        f.ret(x, f.y, w, _LINHA, preencher=kw.get("preencher"))
        f.texto(x + 0.8, f.y, w - 1.6, _LINHA, texto, _LETRA, alinhamento="e" if k < 3 else "c",
                negrito=kw.get("negrito", False), cor=kw.get("cor", "#111827"))
        x += w
    f.y += _LINHA


def quadro_de_cargas(doc, medir) -> list:
    f = _Folhas(doc, "QUADRO DE CARGAS", medir)
    for q in doc.quadros:
        def cabecalho(continua=False, q=q):
            origem = f"alimentado por {q.pai}" if q.pai else "do ponto de entrega"
            f.texto(MARGEM + 3, f.y, 300, 7, f"{q.nome} ({len(q.fases)} fase{'s' * (len(q.fases) > 1)}, {origem})"
                    + (" — continuação" if continua else ""), 3.8, negrito=True)
            f.y += 8
            _linha_tabela(f, qc.CABECALHO, negrito=True, preencher=CLARO)
        f.reservar(8 + _LINHA * 4)
        cabecalho()
        for linha in q.linhas:
            if f.y + _LINHA > FUNDO:
                f.nova()
                cabecalho(True)
            textos = [_celula(v) for v in qc.valores(linha)]
            if linha.estimado:
                textos[15] = "~" + textos[15]
            _linha_tabela(f, textos, cor="#111827" if linha.valido else VERMELHO)
        if f.y + _LINHA > FUNDO:
            f.nova()
            cabecalho(True)
        _linha_tabela(f, ["" if v is None else _celula(v) for v in qc.total(q)], negrito=True)
        f.y += 2
        f.paragrafos("Proteção e alimentação", qc.resumo(q))
    if doc.demanda is not None:
        f.paragrafos("Demanda da entrada", [t for t in demanda_light.texto(doc.demanda) if t])
    f.paragrafos("Notas", doc.notas)
    return f.folhas


# -- unifilar --
_X_ENTRADA, _X_BARRA, _X_DR, _X_DJ, _X_CABO, _X_TEXTO = 18.0, 125.0, 142.0, 172.0, 198.0, 262.0
_PASSO = 10.0


def _disjuntor(f, x, y, rotulo, cor):
    """Disjuntor a seco da NBR 5444: dois contatos ligados por um arco, sobre a linha em y. Ocupa de x a x + 12."""
    for cx in (x + 3, x + 9):
        f.linha([(cx + 0.7 * math.cos(k * math.pi / 6), y + 0.7 * math.sin(k * math.pi / 6)) for k in range(13)],
                0.25, cor=cor)
    f.linha([(x, y), (x + 2.3, y)], cor=cor)
    f.linha([(x + 9.7, y), (x + 12, y)], cor=cor)
    f.linha([(x + 6 - 3 * math.cos(k * math.pi / 12), y - 0.7 - 2.2 * math.sin(k * math.pi / 12))
             for k in range(13)], cor=cor)
    f.texto(x - 4, y + 0.6, 22, 3.4, rotulo, 2.3, alinhamento="c", cor=cor)


def _dr(f, x, y, d):
    cor = "#111827" if d.corrente else VERMELHO
    f.linha([(x, y), (x + 4, y)], cor=cor)
    f.ret(x + 4, y - 2.4, 8, 4.8, 0.35)
    f.texto(x + 4, y - 2.4, 8, 4.8, "DR", 2.6, alinhamento="c", negrito=True, cor=cor)
    f.linha([(x + 12, y), (x + 16, y)], cor=cor)
    f.texto(x - 1, y + 2.4, 22, 3, f"{d.polos}P {d.corrente or '?'} A {d.sensibilidade} mA", 2.0, cor=cor)


def _cabo(fases, secao, neutro, pe) -> str:
    n = f" + N {qc.secao(neutro)}" if neutro else ""
    return f"{fases}F {qc.secao(secao)}{n} + PE {qc.secao(pe)} mm²"


def _ramais(doc, q) -> list:
    """Blocos que não se separam entre folhas: (DR ou None, [ramal]); DR compartilhado junta os circuitos dele."""
    por_nome = {x.nome: x for x in doc.quadros}
    blocos, grupos = [], {}
    for l in q.linhas:
        ramal = (qc.disjuntor(l.disjuntor, l.polos), _cabo(len(l.fases), l.secao, l.neutro, l.pe),
                 f"{l.circuito} · {l.tipo} · {l.va:.0f} VA · {l.tensao} V · fase {l.fases}", l.descricao, l.valido)
        if l.dr is not None and l.dr.grupo:
            if l.dr.grupo not in grupos:
                grupos[l.dr.grupo] = (l.dr, [])
                blocos.append(grupos[l.dr.grupo])
            grupos[l.dr.grupo][1].append(ramal)
        else:
            blocos.append((l.dr, [ramal]))
    for nome in q.filhos:
        filho, a = por_nome[nome], por_nome[nome].resultado.alimentador
        blocos.append((None, [(qc.disjuntor(a.disjuntor, len(filho.fases)), _cabo(len(filho.fases), a.secao, a.secao, a.pe),
                               f"→ {nome} · {filho.va:.0f} VA · fases {filho.fases}", "Alimentador do quadro",
                               filho.resultado.valido)]))
    return blocos


def _entrada(f, q, y):
    """Da origem até o barramento, na altura y."""
    r, x = q.resultado, _X_ENTRADA
    cor = "#111827" if r.geral else VERMELHO
    a = r.alimentador
    d = r.entrada
    if d is None:
        f.ret(x, y - 5, 24, 10, 0.35)
        f.texto(x + 0.5, y - 5, 23, 10, q.pai or "Entrada", 3.0, alinhamento="c", negrito=True)
        x += 24
    else:                                                    # rede, medição e disjuntor do padrão, com o terra
        f.linha([(x - 5, y), (x, y)], 0.5)
        f.ret(x, y - 4, 12, 8, 0.35)
        f.texto(x, y - 4, 12, 8, "kWh", 2.8, alinhamento="c", negrito=True)
        f.texto(x - 4, y - 9, 70, 4, f"{d.nome} · {NOMES_DAS_FASES[d.fases]} {d.tensao} V", 2.4, negrito=True)
        _disjuntor(f, x + 14, y, f"{d.fases}P {qc.secao(d.disjuntor)} A", "#111827")
        f.linha([(x + 12, y), (x + 14, y)], 0.5)
        if d.condutor:
            f.texto(x - 4, y + 13, 60, 3.4, f"Ramal {qc.secao(d.condutor)} mm²"
                    + (f" · terra {qc.secao(d.terra)} mm²" if d.terra else ""), 2.2)
        f.linha([(x + 6, y + 4), (x + 6, y + 8)])
        for k, meia in enumerate((3.0, 2.0, 1.0)):
            f.linha([(x + 6 - meia, y + 8 + k * 1.2), (x + 6 + meia, y + 8 + k * 1.2)])
        x += 26
    fim = _X_BARRA - (34 if r.idr else 16)
    f.linha([(x, y), (fim, y)], 0.5)
    f.texto(x + 1, y - 5, fim - x - 2, 4, _cabo(len(q.fases), a.secao, a.secao, a.pe) if a else
            "alimentador não dimensionado", 2.2, cor="#111827" if a else CINZA)
    _disjuntor(f, fim, y, qc.disjuntor(r.geral, len(q.fases)), cor)
    if r.idr:
        _dr(f, fim + 12, y, r.idr)
        fim += 16
    f.linha([(fim + 12, y), (_X_BARRA, y)], 0.5)


def unifilar(doc, medir) -> list:
    """Uma folha por quadro, ou mais se os circuitos não couberem."""
    f = _Folhas(doc, "DIAGRAMA UNIFILAR", medir)
    for q in doc.quadros:
        blocos, primeira = _ramais(doc, q), True
        # shortcut: um grupo de DR com mais de 20 circuitos passa do fim da folha; dividir o grupo se aparecer
        while blocos or primeira:
            f.nova()
            f.texto(MARGEM + 3, f.y, 300, 7, f"Quadro {q.nome}" + ("" if primeira else " — continuação"), 4.0, negrito=True)
            y0 = y = f.y + 16
            _entrada(f, q, y0)
            ultimo = y0
            while blocos and (y == y0 or y + _PASSO * len(blocos[0][1]) <= FUNDO - 16):
                d, ramais = blocos.pop(0)
                alturas = [y + _PASSO * k for k in range(len(ramais))]
                if d is not None:
                    _dr_e_barra(f, d, alturas)
                for yr, (dj, cabo, nome, descricao, valido) in zip(alturas, ramais):
                    cor = "#111827" if valido else VERMELHO
                    if d is None:
                        f.linha([(_X_BARRA, yr), (_X_DJ, yr)], cor=cor)
                    _disjuntor(f, _X_DJ, yr, dj, cor)
                    f.linha([(_X_DJ + 12, yr), (_X_TEXTO - 3, yr)], cor=cor)
                    f.texto(_X_CABO, yr - 4, _X_TEXTO - _X_CABO - 4, 3.6, cabo, 2.3, cor=cor)
                    f.texto(_X_TEXTO, yr - 4, LARGURA - MARGEM - _X_TEXTO - 2, 4.4,
                            nome + ("" if valido else " · INVÁLIDO"), 2.8, negrito=True, cor=cor)
                    f.texto(_X_TEXTO, yr + 0.4, LARGURA - MARGEM - _X_TEXTO - 2, 3.6, descricao, 2.2, cor=CINZA)
                ultimo, y = y, y + _PASSO * len(ramais)
            f.linha([(_X_BARRA, y0 - 4), (_X_BARRA, ultimo + 4)], 1.0)
            f.texto(_X_BARRA - 12, y0 - 9, 24, 4, f"{q.nome} ({q.fases})", 2.6, alinhamento="c", negrito=True)
            if not q.linhas and not q.filhos:
                f.texto(_X_DR, y0 - 2, 100, 4, "Quadro sem circuitos.", 2.8, cor=CINZA)
            f.y = FUNDO - 11
            for t in textwrap.wrap(doc.notas[0], 220):                # capacidade de interrupção: sempre na folha
                f.texto(MARGEM + 3, f.y, UTIL - 6, 4, t, 2.6, cor=VERMELHO)
                f.y += 4
            primeira = False
    return f.folhas


def _dr_e_barra(f, d, alturas):
    """Barramento, DR e, se o DR for compartilhado, a barra dos circuitos dele."""
    f.linha([(_X_BARRA, alturas[0]), (_X_DR, alturas[0])])
    _dr(f, _X_DR, alturas[0], d)
    if len(alturas) > 1:
        x = _X_DR + 24
        f.linha([(x, alturas[0] - 2), (x, alturas[-1] + 2)], 0.7)
        for y in alturas[1:]:
            f.linha([(x, y), (_X_DJ, y)])
    f.linha([(_X_DR + 16, alturas[0]), (_X_DJ, alturas[0])])


def folhas(doc, medir) -> list:
    return quadro_de_cargas(doc, medir) + unifilar(doc, medir)
