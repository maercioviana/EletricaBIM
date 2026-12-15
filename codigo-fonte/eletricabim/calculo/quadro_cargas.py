# SPDX-License-Identifier: GPL-3.0-or-later
"""Quadro de cargas: as linhas de cada quadro, prontas para a folha, o Excel e o CSV (sem Qt)."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..modelo import eletrico as el
from . import demanda_light
from .circuitos import FASES
from .do_projeto import calcular_projeto, entradas, salas_dos_pontos
from .entrada import NOMES_DAS_FASES
from .quadros import AVISO_INTERRUPCAO

POLOS = {"F-N": 1, "F-F": 2, "3F": 3}


@dataclass
class Linha:
    circuito: str
    descricao: str
    tipo: str
    ligacao: str
    tensao: int
    fases: str
    pontos: int
    va: float
    va_fase: dict                 # {fase: VA}; F-F e 3F divididos por igual
    ib: float
    disjuntor: int | None
    polos: int
    secao: float
    neutro: float | None
    pe: float
    comprimento: float
    estimado: bool
    dv: float
    dr: object                    # circuitos.DR ou None
    valido: bool


@dataclass
class QuadroDeCargas:
    nome: str
    fases: str
    pai: str
    linhas: list
    filhos: list                  # nomes dos quadros que ele alimenta
    resultado: object             # quadros.ResultadoQuadro
    va: float                     # com os quadros alimentados por ele
    va_fase: dict
    pontos: int = 0               # idem


@dataclass
class Documento:
    projeto: str
    sistema: str
    esquema: str
    quadros: list
    avisos: list                  # circuitos.Aviso, todos
    demanda: object = None        # demanda_light.Resultado, quando preenchida no projeto
    notas: list = field(default_factory=list)


def _descricao(pontos, salas) -> str:
    nomes = dict.fromkeys(salas[e.id].nome for e in pontos if salas[e.id] is not None and salas[e.id].nome)
    return ", ".join(nomes)


def montar(p, cat, res=None) -> Documento:
    """Lança ``ErroCalculo`` se o projeto não puder ser calculado."""
    res = res or calcular_projeto(p, cat)
    _, circuitos, cfg, *_ = entradas(p, cat)
    dados = el.quadros_do_projeto(p)
    salas = salas_dos_pontos(p, [e for e in p.elementos if el.tem_carga(cat, e)])
    quadros = {}
    for q in dados:
        linhas = []
        for c in circuitos:
            if c.quadro != q.nome:
                continue
            pontos, r = el.pontos_de(p, cat, c.nome), res.circuitos[c.nome]
            linhas.append(Linha(
                c.nome, _descricao(pontos, salas), c.tipo, c.ligacao, r.tensao, c.fases, len(pontos), c.va,
                {f: c.va / len(c.fases) for f in c.fases}, r.ib, r.disjuntor, POLOS[c.ligacao], r.secao, r.neutro,
                r.pe, c.comprimento, c.comprimento_estimado, r.dv, r.dr, r.valido))
        quadros[q.nome] = QuadroDeCargas(q.nome, FASES[:q.fases], q.pai, linhas,
                                         [x.nome for x in dados if x.pai == q.nome], res.quadros[q.nome], 0.0, {})

    def somar(nome):
        q = quadros[nome]
        q.va_fase = {f: sum(l.va_fase.get(f, 0.0) for l in q.linhas) for f in q.fases}
        for filho in q.filhos:
            for f, va in somar(filho).items():
                q.va_fase[f] += va
        q.va = sum(q.va_fase.values())
        q.pontos = sum(l.pontos for l in q.linhas) + sum(quadros[f].pontos for f in q.filhos)
        return q.va_fase
    for q in dados:
        if not q.pai:
            somar(q.nome)
    notas = [AVISO_INTERRUPCAO]
    notas += [a.texto for a in res.avisos if a.codigo in ("tabela-referencia", "demanda-nao-definida",
                                                          "demanda-nao-verificavel", "sem-eletrodutos",
                                                          "ponto-sem-circuito", "ponto-sem-fase")]
    if any(l.estimado for q in quadros.values() for l in q.linhas):
        notas.append("Comprimento com «~» é estimado: lance os eletrodutos.")
    demanda = demanda_light.do_projeto(p, cat) if p.demanda.get("light") else None
    return Documento(p.nome, cfg.sistema, cfg.esquema, list(quadros.values()), res.avisos, demanda, notas)


# -- tabela em textos, a mesma em todos os formatos --
CABECALHO = ["Circuito", "Ambientes", "Tipo", "Ligação", "Tensão (V)", "Pontos", "Carga (VA)", "Fase A (VA)",
             "Fase B (VA)", "Fase C (VA)", "Ib (A)", "Disjuntor", "Fase (mm²)", "Neutro (mm²)", "PE (mm²)",
             "Compr. (m)", "ΔV (%)", "DR", "Situação"]


def num(v, casas=1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def secao(v) -> str:
    return "—" if v is None else f"{v:g}".replace(".", ",")


def disjuntor(corrente, polos) -> str:
    return f"{polos}P {corrente} A" if corrente else "INVÁLIDO"


def dr(d) -> str:
    if d is None:
        return "—"
    return f"{d.polos}P {d.corrente or '?'} A {d.sensibilidade} mA" + (f" ({d.grupo})" if d.grupo else "")


def valores(l: Linha) -> list:
    """Uma linha com os números como números (Excel); a folha e o CSV os formatam."""
    return [l.circuito, l.descricao, l.tipo, f"{l.ligacao} {l.fases}", l.tensao, l.pontos, round(l.va),
            *(round(l.va_fase[f]) if f in l.va_fase else None for f in FASES), round(l.ib, 2),
            disjuntor(l.disjuntor, l.polos), l.secao, l.neutro, l.pe, round(l.comprimento, 1), round(l.dv, 2),
            dr(l.dr), "ok" if l.valido else "INVÁLIDO"]


def total(q: QuadroDeCargas) -> list:
    """A linha de soma do quadro, já com os quadros que ele alimenta."""
    return ["TOTAL", f"com {', '.join(q.filhos)}" if q.filhos else "", "", "", None, q.pontos, round(q.va),
            *(round(q.va_fase[f]) if f in q.va_fase else None for f in FASES)] + [None] * 9


def resumo(q: QuadroDeCargas) -> list:
    """O que vale para o quadro inteiro, em linhas de texto."""
    r, a = q.resultado, q.resultado.alimentador
    linhas = [f"Disjuntor geral: {disjuntor(r.geral, len(q.fases))}" + (f" · IDR geral {dr(r.idr)}" if r.idr else ""),
              "Corrente de demanda por fase: " + " · ".join(f"{f} {num(i)} A" for f, i in r.corrente_fase.items())
              + f" · desequilíbrio {num(r.desequilibrio)} %"]
    d = r.entrada
    if d is not None:
        linhas.append(f"Entrada: {d.nome}, {NOMES_DAS_FASES[d.fases]} {d.tensao} V, disjuntor de {secao(d.disjuntor)} A"
                      + (f", ramal de {secao(d.condutor)} mm²" if d.condutor else "")
                      + (f", terra de {secao(d.terra)} mm²" if d.terra else "")
                      + ("" if d.ligada else " · sem eletroduto até o quadro"))
    if a is not None:
        linhas.append(f"Alimentador ({'de ' + q.pai if q.pai else 'do ponto de entrega'}): "
                      f"{disjuntor(a.disjuntor, len(q.fases))}, fase e neutro {secao(a.secao)} mm², PE {secao(a.pe)} mm², {num(a.comprimento)} m ({a.origem}), "
                      f"queda acumulada {num(a.dv_acumulada, 2)} %")
    elif not q.pai:
        linhas.append("Alimentador até o ponto de entrega: sem eletroduto nem comprimento informado, não dimensionado.")
    if r.cabe:
        linhas.append(f"Posições do quadro: {r.posicoes} ocupadas de {r.cabe}, reserva recomendada de {r.reserva}")
    if not r.valido:
        linhas.append("QUADRO INVÁLIDO: há circuito, proteção ou alimentador que não atende os critérios.")
    return linhas
