# SPDX-License-Identifier: GPL-3.0-or-later
"""Quadros: demanda, hierarquia, alimentadores, queda acumulada, DR de grupo, desequilíbrio e avisos.

Critérios C4, C8, C9, C11 e C12 e seções 7 e 7A do documento de projeto.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from .circuitos import (DR, FASES, SENSIBILIDADE_MA, TIPOS, Aviso, Circuito, Config, ErroCalculo,
                        corrente_instalada, dimensionar_circuito)
from .tabelas import TABELAS

SECAO_MINIMA_ALIMENTADOR = 2.5
AVISO_INTERRUPCAO = ("Capacidade de interrupção NÃO VERIFICADA. O curto-circuito não foi calculado. O responsável "
                     "técnico deve obter a corrente de curto-circuito presumida e especificar dispositivos com "
                     "poder de interrupção compatível.")


@dataclass(frozen=True)
class TabelaDemanda:
    """Fatores por tipo de carga, editáveis, com a identificação da norma. Sem fonte conferida carregada,
    nenhum valor é validado contra norma: o único limite é o da definição (0 < fator ≤ 1)."""
    norma: str = "NBR 5410"
    edicao: str = ""
    orgao: str = ""
    preenchido_por: str = ""
    fatores: dict = field(default_factory=dict)

    def __post_init__(self):
        for tipo, v in self.fatores.items():
            if tipo not in TIPOS or not (isinstance(v, (int, float)) and math.isfinite(v) and 0 < v <= 1):
                raise ErroCalculo(f"Fator de demanda inválido para «{tipo}»: deve ser maior que 0 e no máximo 1.")

    def fator(self, tipo) -> float:
        return float(self.fatores.get(tipo, 1.0))

    def situacao(self, tipo) -> str:
        return "não verificável" if tipo in self.fatores else "não definido"


@dataclass(frozen=True)
class Quadro:
    nome: str
    fases: int = 3
    pai: str | None = None
    comprimento: float = 0.0          # alimentador (sem pai: do ponto de entrega; 0 = não considerado)
    idr_geral: bool = False
    secao_manual: float | None = None
    origem: str = "informado"         # do comprimento: "informado" | "traçado" | "estimado"
    protecao: float | None = None     # disjuntor que já existe na origem (o do padrão de entrada), A


@dataclass
class Alimentador:
    ib: float
    disjuntor: int | None
    secao: float
    pe: float
    carregados: int
    iz: float
    dv: float = 0.0
    dv_acumulada: float = 0.0         # até o quadro mais o pior circuito abaixo dele
    valido: bool = True
    comprimento: float = 0.0
    origem: str = "informado"


@dataclass
class ResultadoQuadro:
    nome: str
    corrente_fase: dict               # de demanda
    instalada_fase: dict
    desequilibrio: float
    geral: int | None
    idr: DR | None = None
    alimentador: Alimentador | None = None
    valido: bool = True
    entrada: object = None            # entrada.Entrada, no quadro ligado ao padrão
    posicoes: int = 0                 # ocupadas; cabe = 0: quadro fora da planta
    cabe: int = 0
    reserva: int = 0


@dataclass
class ResultadoProjeto:
    circuitos: dict
    quadros: dict
    avisos: list
    demanda_situacao: dict


def desequilibrio_percentual(correntes: dict) -> float:
    """(maior - média) / média das correntes de fase, em %."""
    v = list(correntes.values())
    media = sum(v) / len(v) if v else 0.0
    return (max(v) - media) / media * 100.0 if len(v) > 1 and media > 0 else 0.0


def _arvore(quadros):
    por_nome = {}
    for q in quadros:
        if q.nome in por_nome:
            raise ErroCalculo(f"Há dois quadros chamados «{q.nome}».")
        if q.fases not in (1, 2, 3):
            raise ErroCalculo(f"{q.nome}: o quadro deve ter 1, 2 ou 3 fases.")
        por_nome[q.nome] = q
    filhos = {n: [] for n in por_nome}
    for q in quadros:
        if q.pai is None:
            continue
        if q.pai not in por_nome:
            raise ErroCalculo(f"{q.nome}: o quadro alimentador «{q.pai}» não existe.")
        if q.comprimento <= 0:
            raise ErroCalculo(f"{q.nome}: informe o comprimento do alimentador.")
        if q.fases > por_nome[q.pai].fases:
            raise ErroCalculo(f"{q.nome}: tem mais fases que o quadro que o alimenta.")
        filhos[q.pai].append(q.nome)
    caminhos = {}
    for q in quadros:
        caminho, atual = [], q
        while atual is not None:
            if atual.nome in caminho:
                raise ErroCalculo("A hierarquia de quadros tem um ciclo: " + " → ".join(caminho + [atual.nome]))
            caminho.append(atual.nome)
            atual = por_nome.get(atual.pai) if atual.pai else None
        caminhos[q.nome] = list(reversed(caminho))              # da origem até o quadro
    return por_nome, filhos, caminhos


def calcular(quadros, circuitos, cfg: Config, demanda: TabelaDemanda, tabelas=TABELAS) -> ResultadoProjeto:
    por_nome, filhos, caminhos = _arvore(quadros)
    nomes = [c.nome for c in circuitos]
    if len(set(nomes)) != len(nomes):
        raise ErroCalculo("Há circuitos com o mesmo nome.")
    for c in circuitos:
        if c.quadro not in por_nome:
            raise ErroCalculo(f"{c.nome}: o quadro «{c.quadro}» não existe.")
        tem = FASES[:por_nome[c.quadro].fases]
        if any(f not in tem for f in c.fases):
            raise ErroCalculo(f"{c.nome}: o quadro {c.quadro} só tem a(s) fase(s) {tem}.")
    res_c = {c.nome: dimensionar_circuito(c, cfg, tabelas) for c in circuitos}
    avisos = []

    def abaixo(nome):
        yield nome
        for f in filhos[nome]:
            yield from abaixo(f)

    # -- correntes: sempre a partir dos circuitos terminais (um fator, uma vez) --
    res_q = {}
    for q in quadros:
        sub = set(abaixo(q.nome))
        dem = {f: 0.0 for f in FASES[:q.fases]}
        inst = dict(dem)
        for c in circuitos:
            if c.quadro in sub:
                i = corrente_instalada(c, cfg)
                for f in c.fases:                          # soma aritmética em cada fase ocupada
                    if f not in dem:
                        raise ErroCalculo(f"{c.nome}: o quadro {q.nome} não tem a fase {f}.")
                    inst[f] += i
                    dem[f] += i * demanda.fator(c.tipo)
        maior = max(dem.values())
        res_q[q.nome] = ResultadoQuadro(q.nome, dem, inst, desequilibrio_percentual(dem), tabelas.disjuntor(maior))

    _alimentadores(por_nome, filhos, caminhos, circuitos, res_c, res_q, cfg, tabelas)

    # -- DR compartilhado (C9): In >= min(proteção a montante, soma por fase a jusante) --
    grupos = {}
    for c in circuitos:
        if res_c[c.nome].dr is not None and c.grupo_dr:
            grupos.setdefault((c.quadro, c.grupo_dr), []).append(c)
    for (quadro, grupo), membros in grupos.items():
        soma = {}
        for c in membros:
            for f in c.fases:
                soma[f] = soma.get(f, 0) + res_c[c.nome].disjuntor
        geral = res_q[quadro].geral
        alvo = min(geral, max(soma.values())) if geral else max(soma.values())
        mesmas = len({(c.ligacao, c.fases) for c in membros}) == 1
        polos = 4 if not mesmas or membros[0].ligacao == "3F" else 2
        dr = DR(tabelas.dr(alvo), SENSIBILIDADE_MA, polos, grupo)
        for c in membros:
            r = res_c[c.nome]
            r.dr = dr
            if dr.corrente is None:
                r.avisar("dr-sem-serie", "erro", f"INVÁLIDO: não há DR na série para o grupo {grupo} ({alvo} A).")
        if len(membros) > 1:
            avisos.append(Aviso("dr-grupo-neutros", "aviso", quadro,
                                f"DR {grupo}: os neutros do grupo devem ficar separados dos demais."))

    # -- quadros: geral, IDR, ramos e validade --
    for nome, q in por_nome.items():
        r = res_q[nome]

        def erro(codigo, texto, r=r, nome=nome):
            avisos.append(Aviso(codigo, "erro", nome, texto))
            r.valido = False
        if r.geral is None:
            erro("geral-sem-serie", f"INVÁLIDO: a corrente de demanda ({max(r.corrente_fase.values()):.1f} A por "
                                    "fase) passa do maior disjuntor da série: dividir as cargas.")
        if q.idr_geral:
            corrente = tabelas.dr(r.geral) if r.geral else None
            r.idr = DR(corrente, SENSIBILIDADE_MA, 4 if q.fases > 1 else 2, "geral")
            if r.geral and corrente is None:
                erro("idr-sem-serie", f"INVÁLIDO: não há DR na série para o disjuntor geral de {r.geral} A.")
        ramos = [res_c[c.nome].disjuntor for c in circuitos if c.quadro == nome]
        ramos += [res_q[f].alimentador.disjuntor for f in filhos[nome]]
        maior_ramo = max((d for d in ramos if d), default=0)
        if r.geral and maior_ramo > r.geral:
            avisos.append(Aviso("geral-menor-que-ramo", "aviso", nome,
                                f"O disjuntor geral ({r.geral} A) é menor que o de um ramo ({maior_ramo} A). "
                                "Isto não é verificação de seletividade."))
        if r.alimentador is not None and not r.alimentador.valido:
            a = r.alimentador
            if a.disjuntor is None or a.disjuntor > a.iz + 1e-9:
                erro("alimentador-sem-solucao", "INVÁLIDO: o alimentador não tem seção e disjuntor compatíveis.")
            if a.dv_acumulada > cfg.dv_total + 1e-9:
                erro("queda-acumulada", f"INVÁLIDO: queda acumulada de {a.dv_acumulada:.2f} % acima de "
                                        f"{cfg.dv_total:g} %.")
        if r.desequilibrio > cfg.limite_desequilibrio:
            avisos.append(Aviso("desequilibrio", "aviso", nome,
                                f"Desequilíbrio de corrente entre fases de {r.desequilibrio:.1f} % (limite do "
                                f"projeto: {cfg.limite_desequilibrio:g} %)."))
    for nome in por_nome:
        sub = set(abaixo(nome))
        if any(not res_c[c.nome].valido for c in circuitos if c.quadro in sub) or \
                any(not res_q[s].valido for s in sub if s != nome):
            res_q[nome].valido = False

    # -- TT: todo circuito precisa de alguma proteção diferencial --
    if cfg.esquema == "TT":
        for c in circuitos:
            coberto = res_c[c.nome].dr is not None or any(por_nome[n].idr_geral for n in caminhos[c.quadro])
            if not coberto:
                avisos.append(Aviso("tt-sem-dr", "aviso", c.nome,
                                    "Esquema TT: circuito sem proteção diferencial."))

    situacao = {t: demanda.situacao(t) for t in TIPOS}
    usados = {c.tipo for c in circuitos}
    for tipo in TIPOS:
        if tipo in usados and situacao[tipo] == "não definido":
            avisos.append(Aviso("demanda-nao-definida", "aviso", "projeto",
                                f"Fator de demanda de {tipo} não definido: usado 1,00."))
        elif tipo in usados:
            avisos.append(Aviso("demanda-nao-verificavel", "aviso", "projeto",
                                f"Fator de demanda de {tipo} ({demanda.fator(tipo):g}) não verificável: não há fonte "
                                f"conferida de «{demanda.norma}» carregada."))
    if tabelas.situacao != "conferida":
        avisos.append(Aviso("tabela-referencia", "aviso", "projeto",
                            f"Tabelas de cabos marcadas «{tabelas.situacao}» (origem: {tabelas.origem}). "
                            "Conferir com a norma e o fabricante."))
    avisos.append(Aviso("interrupcao-nao-verificada", "nota", "projeto", AVISO_INTERRUPCAO))
    for r in res_c.values():
        avisos += r.avisos
    return ResultadoProjeto(res_c, res_q, avisos, situacao)


def _alimentadores(por_nome, filhos, caminhos, circuitos, res_c, res_q, cfg, tabelas) -> None:
    """Começa na menor seção que coordena e aumenta, no pior caminho, o trecho que mais pesa na queda."""
    ft = tabelas.fator_temperatura(cfg.temperatura, cfg.isolacao) * tabelas.fator_agrupamento(cfg.agrupados)
    candidatos, indice = {}, {}
    for nome, q in por_nome.items():
        if q.comprimento <= 0:
            continue
        r = res_q[nome]
        ib = max(r.corrente_fase.values())
        carregados = 3 if q.fases >= 2 else 2
        dj = q.protecao or tabelas.disjuntor(ib)

        def iz(s, carregados=carregados):
            return tabelas.ampacidade(cfg.metodo, cfg.isolacao, carregados, s) * ft
        todas = [s for s in tabelas.secoes if s >= SECAO_MINIMA_ALIMENTADOR]
        if q.secao_manual:
            if q.secao_manual not in tabelas.secoes:
                raise ErroCalculo(f"{nome}: seção {q.secao_manual} mm² não está na tabela.")
            opcoes = [q.secao_manual]
        else:
            opcoes = [s for s in todas if dj and dj <= iz(s) + 1e-9] or [todas[-1]]
        candidatos[nome], indice[nome] = [(s, iz(s)) for s in opcoes], 0
        r.alimentador = Alimentador(ib, dj, opcoes[0], tabelas.secao_pe(opcoes[0]), carregados, iz(opcoes[0]),
                                    comprimento=q.comprimento, origem=q.origem)

    def dv(nome):                                    # a favor da segurança: fase mais carregada, ida e volta, F-N
        a = res_q[nome].alimentador
        return tabelas.queda_percentual(a.ib, por_nome[nome].comprimento, a.secao, False, cfg.v_fn, cfg.fp,
                                        cfg.isolacao)

    def pior_terminal(nome):
        return max((res_c[c.nome].dv for c in circuitos if c.quadro == nome), default=0.0)

    def percursos():
        """(queda total, trechos com alimentador) até cada quadro, somando o pior terminal dele."""
        for nome, caminho in caminhos.items():
            trechos = [n for n in caminho if res_q[n].alimentador is not None]
            yield sum(dv(n) for n in trechos) + pior_terminal(nome), trechos, caminho

    while True:
        melhorou = False
        for total, trechos, _ in sorted(percursos(), key=lambda p: -p[0]):
            if total <= cfg.dv_total + 1e-9:
                break
            subiveis = [n for n in trechos if indice[n] + 1 < len(candidatos[n])]
            if subiveis:
                n = max(subiveis, key=dv)
                indice[n] += 1
                a = res_q[n].alimentador
                a.secao, a.iz = candidatos[n][indice[n]]
                a.pe = tabelas.secao_pe(a.secao)
                melhorou = True
                break
        if not melhorou:
            break
    totais = list(percursos())
    for nome in por_nome:
        a = res_q[nome].alimentador
        if a is None:
            continue
        a.dv = dv(nome)
        a.dv_acumulada = max(t for t, _, caminho in totais if nome in caminho)
        a.valido = (a.disjuntor is not None and a.disjuntor <= a.iz + 1e-9 and a.ib <= a.disjuntor + 1e-9
                    and a.dv_acumulada <= cfg.dv_total + 1e-9)
