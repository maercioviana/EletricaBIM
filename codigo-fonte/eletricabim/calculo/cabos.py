# SPDX-License-Identifier: GPL-3.0-or-later
"""Relação de todos os cabos: seção, tipo e comprimento por trecho, circuito e função, com totais."""
from __future__ import annotations

from dataclasses import dataclass

from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from .do_projeto import calcular_projeto
from .fiacao import calcular_fiacao, secao_do

SOBRA = 0.15                       # percentual de compra, editável em eletrica["sobra_cabos"]
CORES = {"fase A": "vermelho", "fase B": "preto", "fase C": "branco", "neutro": "azul-claro",
         "PE": "verde-amarelo", "retorno": "amarelo", "paralelo": "amarelo"}
CABECALHO = ["Grupo", "Circuito", "Quadro", "Trecho", "Eletroduto", "Função", "Fase", "Seção (mm²)", "Tipo",
             "Cor (sugestão)", "Comprimento (m)", "Origem do comprimento"]


def tipo_do_cabo(p) -> str:
    cfg = el.config(p)
    padrao = "cobre, flexível, 450/750 V" if cfg.isolacao == "PVC" else "cobre, flexível, 0,6/1 kV"
    return f"{p.eletrica.get('tipo_cabo') or padrao}, {cfg.isolacao}"


@dataclass
class Linha:
    circuito: str
    quadro: str
    trecho: str
    eletroduto: str
    funcao: str
    fase: str
    secao: float
    tipo: str
    metros: float
    origem: str                    # "traçado" | "informado" | "estimado"

    @property
    def estimado(self):
        return self.origem == "estimado"

    @property
    def cor(self):
        return CORES.get(f"fase {self.fase}" if self.funcao == "fase" else self.funcao, "")


@dataclass
class Total:
    funcao: str
    secao: float
    tipo: str
    liquido: float
    compra: float


@dataclass
class Relacao:
    trechos: list                  # medidos no traçado
    alimentadores: list            # comprimento informado no quadro ou medido no eletroduto
    estimados: list                # circuitos sem caminho de eletrodutos
    totais: list                   # traçado + informado
    sobra: float


def _nome(p, i):
    e = p.elemento(i)
    if e is None:
        return i
    base = e.params.get("nome_qd") if e.tipo == "quadro" else e.tipo
    return f"{base} {e.id}"


def relacao(p, cat, res=None, f=None) -> Relacao:
    """``res`` e ``f``: cálculo e fiação já feitos por quem chama; calculados aqui se não vierem."""
    res = res or calcular_projeto(p, cat)
    f = f or calcular_fiacao(p, cat, res.circuitos, res.quadros)
    tipo = tipo_do_cabo(p)
    trechos = []
    for d in p.eletrodutos:
        m = ed.comprimento(p, d)
        for c in f.por_duto.get(d.id, []):
            circ = el.circuito(p, c.circuito)
            trechos.append(Linha(c.circuito, circ.quadro if circ else "", f"{_nome(p, d.origem)} → "
                                 f"{_nome(p, d.destino)}", d.id, c.funcao, c.fase,
                                 secao_do(c, res.circuitos), tipo, m, "traçado"))
    alimentadores, estimados = [], []
    for nome, q in res.quadros.items():
        a = q.alimentador
        dados = next((x for x in el.quadros_do_projeto(p) if x.nome == nome), None)
        if a is None or dados is None:
            continue
        nf = dados.fases
        conds = [("fase", x, a.secao) for x in "ABC"[:nf]] + [("neutro", "", a.secao), ("PE", "", a.pe)]
        for funcao, fase, secao in conds:
            (estimados if a.origem == "estimado" else alimentadores).append(Linha(
                f"Alimentador {nome}", dados.pai or "entrada", f"{dados.pai or 'ponto de entrega'} → {nome}", "—",
                funcao, fase, secao, tipo, a.comprimento, a.origem))
    from .do_projeto import entradas
    _, circuitos, *_ = entradas(p, cat)
    for c in circuitos:
        cont = f.continuidade.get(c.nome)
        r = res.circuitos.get(c.nome)
        if r is None or (cont is not None and cont.ligado):
            continue
        origem = "estimado" if c.comprimento_estimado else "informado"
        conds = [("fase", x, r.secao) for x in c.fases] + ([] if r.neutro is None else [("neutro", "", r.neutro)])
        for funcao, fase, secao in conds + [("PE", "", r.pe)]:
            estimados.append(Linha(c.nome, c.quadro, "quadro → ponto mais distante", "—", funcao, fase, secao,
                                   tipo, c.comprimento, origem))
    sobra = float(p.eletrica.get("sobra_cabos", SOBRA))
    soma = {}
    for l in trechos + alimentadores:
        soma[(l.funcao, l.secao, l.tipo)] = soma.get((l.funcao, l.secao, l.tipo), 0.0) + l.metros
    totais = [Total(k[0], k[1], k[2], v, v * (1 + sobra)) for k, v in sorted(soma.items())]
    return Relacao(trechos, alimentadores, estimados, totais, sobra)


def _n(v):
    return f"{v:.2f}".replace(".", ",")


def csv(r: Relacao) -> str:
    out = [";".join(CABECALHO)]
    for grupo, linhas in (("trecho", r.trechos), ("alimentador", r.alimentadores),
                          ("estimado (fora do total medido)", r.estimados)):
        for l in linhas:
            out.append(";".join(str(x).replace(";", ",") for x in (
                grupo, l.circuito, l.quadro, l.trecho, l.eletroduto, l.funcao, l.fase, f"{l.secao:g}".replace(".", ","),
                l.tipo, l.cor, _n(l.metros), l.origem)))
    out += ["", "TOTAIS (traçado + alimentadores)",
            f"Função;Seção (mm²);Tipo;Líquido (m);Compra com {r.sobra * 100:.0f}% de sobra (m)"]
    out += [";".join((t.funcao, f"{t.secao:g}".replace(".", ","), t.tipo, _n(t.liquido), _n(t.compra)))
            for t in r.totais]
    return "\n".join(out) + "\n"
