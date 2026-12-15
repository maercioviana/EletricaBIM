# SPDX-License-Identifier: GPL-3.0-or-later
"""Circuito terminal: critérios C1 a C3 e C5 a C10 (documento de projeto, seção 6)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .tabelas import TABELAS

SISTEMAS = {"127/220": (127, 220), "220/380": (220, 380)}          # (fase-neutro, entre fases)
TIPOS = ("Iluminação", "TUG", "TUE")
ESQUEMAS_PADRAO = ["TN-S", "TN-C-S", "TT"]
SECAO_MINIMA = {"Iluminação": 1.5, "TUG": 2.5, "TUE": 2.5}
USOS_COM_DR = ("cozinha/serviço", "banheiro", "externo", "piscina")
SENSIBILIDADE_MA = 30
FASES = "ABC"


class ErroCalculo(ValueError):
    """Dados impossíveis; a mensagem é mostrada ao usuário."""


@dataclass(frozen=True)
class Aviso:
    codigo: str
    gravidade: str            # "erro" (invalida) | "aviso" | "nota"
    local: str                # circuito, quadro ou "projeto"
    texto: str
    itens: tuple = ()         # ids a selecionar na planta, quando o aviso aponta itens


@dataclass(frozen=True)
class Config:
    sistema: str = "127/220"
    temperatura: float = 30.0
    isolacao: str = "PVC"
    metodo: str = "B1"
    agrupados: int = 2
    fp: float = 0.95
    dv_terminal: float = 4.0
    dv_total: float = 5.0
    esquema: str = "TN-S"
    limite_desequilibrio: float = 10.0       # critério de projeto, não é valor de norma
    penalidade_cruzamento: float = 3.0       # m equivalentes por cruzamento; critério de projeto
    max_eletrodutos_caixa: int = 6           # acima disto há aviso; critério de projeto

    def __post_init__(self):
        if self.sistema not in SISTEMAS:
            raise ErroCalculo(f"Sistema de tensão desconhecido: {self.sistema}.")
        if not 0 < self.dv_terminal <= 4.0 or self.dv_total <= 0 or not 0 < self.fp <= 1:
            raise ErroCalculo("Queda terminal deve ficar entre 0 e 4 %, a total positiva e o fp entre 0 e 1.")
        if not 0 <= self.penalidade_cruzamento <= 1000 or not 0 <= self.limite_desequilibrio <= 1000:
            raise ErroCalculo("A penalidade por cruzamento e o limite de desequilíbrio vão de 0 a 1000.")
        if self.max_eletrodutos_caixa not in range(4, 17):
            raise ErroCalculo("O máximo de eletrodutos por caixa de teto vai de 4 a 16.")

    @property
    def v_fn(self):
        return SISTEMAS[self.sistema][0]

    @property
    def v_ff(self):
        return SISTEMAS[self.sistema][1]


@dataclass(frozen=True)
class Circuito:
    nome: str
    quadro: str
    tipo: str
    ligacao: str                       # "F-N" | "F-F" | "3F"
    fases: str                         # "A", "AB", "ABC"
    va: float                          # carga instalada
    comprimento: float                 # m
    usos: tuple = ("seco",)            # usos dos ambientes onde há pontos do circuito
    uso_declarado: str = ""            # o que o usuário marcou no circuito, se marcou
    dr_pedido: bool | None = None      # None: pela regra; False: desligado pelo usuário
    grupo_dr: str = ""                 # DR compartilhado
    disjuntor_manual: int | None = None
    secao_manual: float | None = None
    comprimento_estimado: bool = False

    def __post_init__(self):
        esperadas = {"F-N": 1, "F-F": 2, "3F": 3}
        if self.tipo not in TIPOS or self.ligacao not in esperadas:
            raise ErroCalculo(f"{self.nome}: tipo ou ligação desconhecidos.")
        if len(set(self.fases)) != esperadas[self.ligacao] or len(self.fases) != esperadas[self.ligacao] \
                or any(f not in FASES for f in self.fases):
            raise ErroCalculo(f"{self.nome}: a ligação {self.ligacao} não combina com as fases «{self.fases}».")
        if not (math.isfinite(self.va) and self.va >= 0 and math.isfinite(self.comprimento) and self.comprimento >= 0):
            raise ErroCalculo(f"{self.nome}: carga e comprimento devem ser números não negativos.")


@dataclass(frozen=True)
class DR:
    corrente: int | None               # None: não há valor na série
    sensibilidade: int
    polos: int
    grupo: str | None = None


@dataclass
class ResultadoCircuito:
    nome: str
    tensao: int
    carregados: int
    ib: float
    disjuntor: int | None
    secao: float
    neutro: float | None
    pe: float
    iz: float
    dv: float
    dr_exigencia: str
    dr: DR | None = None
    valido: bool = True
    avisos: list = field(default_factory=list)

    def avisar(self, codigo, gravidade, texto):
        self.avisos.append(Aviso(codigo, gravidade, self.nome, texto))
        if gravidade == "erro":
            self.valido = False


def tensao_de(c: Circuito, cfg: Config) -> int:
    return cfg.v_fn if c.ligacao == "F-N" else cfg.v_ff


def corrente_instalada(c: Circuito, cfg: Config) -> float:
    return c.va / (tensao_de(c, cfg) * (math.sqrt(3) if c.ligacao == "3F" else 1.0))


def exigencia_dr(c: Circuito) -> str:
    if any(u in USOS_COM_DR for u in (*c.usos, c.uso_declarado)):
        return "obrigatório"
    return "recomendado" if c.tipo in ("TUG", "TUE") else "opcional"


def dimensionar_circuito(c: Circuito, cfg: Config, tabelas=TABELAS) -> ResultadoCircuito:
    carregados = 3 if c.ligacao == "3F" else 2
    try:
        fator = tabelas.fator_temperatura(cfg.temperatura, cfg.isolacao) * tabelas.fator_agrupamento(cfg.agrupados)
    except (KeyError, ValueError) as e:
        raise ErroCalculo(f"Parâmetros de cabo fora da tabela: {e}.") from e
    tensao = tensao_de(c, cfg)
    ib = corrente_instalada(c, cfg)

    def iz_de(s):
        return tabelas.ampacidade(cfg.metodo, cfg.isolacao, carregados, s) * fator

    def dv_de(s):
        return tabelas.queda_percentual(ib, c.comprimento, s, c.ligacao == "3F", tensao, cfg.fp, cfg.isolacao)

    secoes = [s for s in tabelas.secoes if s >= SECAO_MINIMA[c.tipo]]
    disjuntor = c.disjuntor_manual or tabelas.disjuntor(ib)
    sem_solucao = None
    if c.secao_manual:
        if c.secao_manual not in tabelas.secoes:
            raise ErroCalculo(f"{c.nome}: seção {c.secao_manual} mm² não está na tabela.")
        secao = c.secao_manual
    else:
        coordenadas = [s for s in secoes if disjuntor and disjuntor <= iz_de(s) + 1e-9]
        if coordenadas:
            secao = next((s for s in coordenadas if dv_de(s) <= cfg.dv_terminal + 1e-9), coordenadas[-1])
        else:
            secao = secoes[-1]
            sem_solucao = (f"a corrente de projeto ({ib:.1f} A) passa do maior disjuntor da série"
                           if disjuntor is None else
                           f"nenhuma seção até {secao} mm² suporta o disjuntor de {disjuntor} A")
            disjuntor = None
    r = ResultadoCircuito(c.nome, tensao, carregados, ib, disjuntor, secao,
                          None if c.ligacao == "F-F" else secao, tabelas.secao_pe(secao), iz_de(secao),
                          dv_de(secao), exigencia_dr(c))
    if c.disjuntor_manual and c.disjuntor_manual not in tabelas.disjuntores:
        r.avisar("fora-de-serie", "erro", f"INVÁLIDO: disjuntor de {c.disjuntor_manual} A não está na série.")
    if sem_solucao or disjuntor is None:
        r.avisar("circuito-sem-solucao", "erro",
                 f"INVÁLIDO: {sem_solucao or 'sem disjuntor possível'}: dividir o circuito.")
    else:
        if ib > disjuntor + 1e-9 or disjuntor > r.iz + 1e-9:
            r.avisar("sobrecarga", "erro", f"INVÁLIDO: não atende Ib ≤ In ≤ Iz (Ib {ib:.1f} A, In {disjuntor} A, "
                                           f"Iz {r.iz:.1f} A).")
        if secao < SECAO_MINIMA[c.tipo]:
            r.avisar("secao-minima", "erro", f"INVÁLIDO: seção abaixo do mínimo de {SECAO_MINIMA[c.tipo]} mm².")
        if r.dv > cfg.dv_terminal + 1e-9:
            r.avisar("queda-terminal", "erro",
                     f"INVÁLIDO: queda de tensão {r.dv:.2f} % acima de {cfg.dv_terminal:g} %.")
    if c.comprimento_estimado:
        r.avisar("comprimento-estimado", "aviso", "Comprimento estimado: lance os eletrodutos.")

    # DR (C8 e C9). O compartilhado é dimensionado depois, no quadro.
    if c.uso_declarado == "seco" and any(u in USOS_COM_DR for u in c.usos):
        r.avisar("uso-divergente", "aviso", "O circuito está marcado como seco, mas tem ponto em ambiente que "
                                            "exige DR: vale a exigência do ambiente.")
    if "piscina" in (*c.usos, c.uso_declarado):
        r.avisar("piscina", "aviso", "Piscina tem exigências próprias que o programa não verifica.")
    obrigatorio = r.dr_exigencia == "obrigatório"
    if obrigatorio and c.dr_pedido is False:
        r.avisar("dr-desligado", "erro", "INVÁLIDO: DR obrigatório desligado.")
    elif (obrigatorio or c.dr_pedido or c.grupo_dr) and c.dr_pedido is not False and disjuntor is not None:
        polos = 4 if c.ligacao == "3F" else 2
        r.dr = DR(None if c.grupo_dr else tabelas.dr(disjuntor), SENSIBILIDADE_MA, polos, c.grupo_dr or None)
        if not c.grupo_dr and r.dr.corrente is None:
            r.avisar("dr-sem-serie", "erro", f"INVÁLIDO: não há DR na série para o disjuntor de {disjuntor} A.")
    return r
