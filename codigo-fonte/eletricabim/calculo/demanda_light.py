# SPDX-License-Identifier: GPL-3.0-or-later
"""Demanda da entrada individual pela Light: RECON-BT edição 2026, Fascículo 06, Seção A (p. 86 a 93).

D = D1 + D2 + D3 + D4 + D5 + D6, a partir da carga instalada. Serve à instalação de entrada; não altera os quadros
internos, que continuam com os fatores do projeto. Valores transcritos do PDF oficial: o responsável técnico confere.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .circuitos import ErroCalculo

FONTE = "Light RECON-BT 2026, Fascículo 06, Seção A"
FP_CARGA = 0.92                                  # item 2 (p. 81): kW = kVA × 0,92
INF = math.inf
_OITENTA = ((INF, 0.80),)
# Tabela 6.3 (p. 88): atividade -> (carga mínima em kVA/m², faixas progressivas (até kVA, fator))
ATIVIDADES = {
    "Residência (casa ou apartamento)": (0.030, (
        (1, 0.80), (2, 0.75), (3, 0.65), (4, 0.60), (5, 0.50), (6, 0.45), (7, 0.40), (8, 0.35), (9, 0.30),
        (10, 0.27), (INF, 0.24))),
    "Garagem, área de serviço (residencial)": (0.005, ((10, 0.80), (INF, 0.25))),
    "Garagem, área de serviço (não residencial)": (0.005, ((30, 0.80), (100, 0.60), (INF, 0.40))),
    "Auditório, salão de exposição, sala de vídeo": (0.015, _OITENTA),
    "Banco, posto de serviço público": (0.050, _OITENTA),
    "Barbearia, salão de beleza": (0.020, _OITENTA),
    "Clube": (0.020, _OITENTA),
    "Escola": (0.030, ((12, 0.80), (INF, 0.50))),
    "Escritório": (0.050, ((20, 0.80), (INF, 0.60))),
    "Hospital, centro de saúde": (0.020, ((50, 0.40), (INF, 0.20))),
    "Hotel, motel": (0.020, ((20, 0.50), (100, 0.40), (INF, 0.30))),
    "Igreja, salão religioso": (0.015, _OITENTA),
    "Loja": (0.020, _OITENTA),
    "Restaurante, bar, lanchonete": (0.020, _OITENTA),
}
PADRAO = next(iter(ATIVIDADES))
RESIDENCIAIS = (PADRAO, "Garagem, área de serviço (residencial)")
# (até N aparelhos, fator)
_T64 = tuple(enumerate((1.00, 0.75, 0.70, 0.66, 0.62, 0.59, 0.56, 0.53, 0.51, 0.49, 0.47, 0.45, 0.43, 0.41, 0.40, 0.39,
                        0.38, 0.37, 0.36, 0.35, 0.34, 0.33, 0.32, 0.31), 1)) + ((INF, 0.30),)            # p. 89
_T65 = ((4, 1.00), (10, 0.70), (20, 0.60), (30, 0.55), (40, 0.53), (50, 0.52), (INF, 0.50))               # p. 90
_T66 = ((10, 1.00), (20, 0.75), (30, 0.70), (40, 0.65), (50, 0.60), (80, 0.55), (INF, 0.50))              # p. 90 (= 6.7)
_T68 = tuple(enumerate((1.00, 0.75, 0.6333, 0.575, 0.54, 0.50, 0.4714, 0.45, 0.4333, 0.42), 1)) + ((INF, 0.42),)  # p. 91
_T69_SOLDA = ((1, 1.00), (3, 0.70), (7, 0.60), (INF, 0.50))                                               # p. 92
_T69_MEDICO = ((1, 1.00), (5, 0.60), (10, 0.50), (INF, 0.40))
MOTORES_NA_TABELA = 10

GERAL, RESERVA = "Uso geral", "Reserva (não conta)"
# classe da carga -> (parcela, tabela de fatores; None: depende da atividade). Cada classe tem a sua contagem.
CLASSES = {
    "Chuveiro": (2, _T64), "Torneira elétrica": (2, _T64), "Aquecedor de água": (2, _T64), "Sauna": (2, _T64),
    "Outro aquecimento": (2, _T64),
    "Ar-condicionado (janela, split)": (3, None), "Ar-condicionado central": (4, _T66),
    "Motor ou bomba": (5, _T68), "Solda a transformador": (6, _T69_SOLDA), "Equipamento médico": (6, _T69_MEDICO),
}
OPCOES = ("", GERAL, *CLASSES, RESERVA)           # vazio: pelo tipo do circuito; em TUE, «sem classe»
NOMES = {1: "Iluminação e tomadas de uso geral", 2: "Aquecimento", 3: "Ar-condicionado de janela, split e similares",
         4: "Ar-condicionado central", 5: "Motores e solda motor-gerador", 6: "Solda a transformador e equip. médicos"}


@dataclass
class Grupo:
    parcela: int
    classe: str
    quantidade: int
    instalada: float              # kVA
    fator: float | None           # None: faixas progressivas (D1) ou maior aparelho
    demanda: float                # kVA


@dataclass
class Resultado:
    atividade: str
    area: float
    grupos: list
    parcelas: dict                # {1..6: kVA de demanda}
    instalada: float
    demanda: float
    sem_classe: float             # kVA de cargas específicas sem classe, somadas a 100 %
    avisos: list = field(default_factory=list)

    @property
    def instalada_kw(self):
        return self.instalada * FP_CARGA


def _fator(tabela, n) -> float:
    return next(f for limite, f in tabela if n <= limite)


def progressiva(kva: float, faixas) -> float:
    """Cada faixa aplica o seu fator só à parte da carga que está dentro dela (exemplos das p. 101 e 102)."""
    total, anterior = 0.0, 0.0
    for limite, fator in faixas:
        total += max(min(kva, limite) - anterior, 0.0) * fator
        anterior = limite
    return total


def _n(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


def calcular(atividade: str, area: float, geral_kva: float, aparelhos: dict, sem_classe=()) -> Resultado:
    """``geral_kva``: iluminação e tomadas de uso geral declaradas. ``aparelhos``: {classe: [kVA de cada um]}.
    ``sem_classe``: kVA das cargas específicas ainda não classificadas, que entram inteiras."""
    if atividade not in ATIVIDADES:
        raise ErroCalculo(f"Atividade desconhecida na demanda da Light: {atividade}.")
    valores = [area, geral_kva, *sem_classe, *(v for lista in aparelhos.values() for v in lista)]
    if not all(math.isfinite(v) and v >= 0 for v in valores):
        raise ErroCalculo("Demanda da Light: área e cargas devem ser números não negativos.")
    avisos = []
    minimo, faixas = ATIVIDADES[atividade]
    c1 = max(geral_kva, minimo * area)
    if area <= 0:
        avisos.append("Área útil não informada: a carga mínima por m² da Tabela 6.3 não foi verificada.")
    elif c1 > geral_kva + 1e-9:
        avisos.append(f"Iluminação e tomadas: usada a carga mínima de {_n(c1)} kVA ({_n(minimo, 3)} kVA/m² × "
                      f"{_n(area)} m²), maior que a lançada ({_n(geral_kva)} kVA).")
    grupos = [Grupo(1, GERAL, 0, c1, None, progressiva(c1, faixas))]
    for classe, kvas in aparelhos.items():
        if classe not in CLASSES:
            raise ErroCalculo(f"Classe de carga desconhecida: {classe}.")
        kvas = [v for v in kvas if v > 0]
        if not kvas:
            continue
        parcela, tabela = CLASSES[classe]
        if tabela is None:
            tabela = _T65 if atividade in RESIDENCIAIS else _T66
        fator, soma = _fator(tabela, len(kvas)), sum(kvas)
        demanda = soma * fator
        if parcela in (5, 6) and demanda < max(kvas):        # notas das Tabelas 6.8 e 6.9
            demanda, fator = max(kvas), None
        if parcela == 5 and len(kvas) > MOTORES_NA_TABELA:
            avisos.append(f"{len(kvas)} motores: a Tabela 6.8 vai até {MOTORES_NA_TABELA}; foi mantido o fator do "
                          "último valor (42 %). Confirme com a Light.")
        grupos.append(Grupo(parcela, classe, len(kvas), soma, fator, demanda))
    solto = sum(sem_classe)
    if solto > 0:
        avisos.append(f"{len(sem_classe)} carga(s) específica(s) sem classe, {_n(solto)} kVA, somada(s) a 100 %: "
                      "escolha a classe de cada circuito.")
    parcelas = {k: sum(g.demanda for g in grupos if g.parcela == k) for k in range(1, 7)}
    return Resultado(atividade, area, sorted(grupos, key=lambda g: g.parcela), parcelas,
                     sum(g.instalada for g in grupos) + solto, sum(parcelas.values()) + solto, solto, avisos)


def area_util(p) -> float:
    """Soma dos ambientes fechados por paredes, em todos os pavimentos."""
    from ..modelo import geometria as geo
    return sum(s.area for v in p.pavimentos for s in geo.ambientes(p.paredes_do(v.id), []))


def do_projeto(p, cat) -> Resultado:
    """Cada ponto de um circuito classificado conta como um aparelho."""
    from ..modelo import eletrico as el
    cfg = p.demanda.get("light") or {}
    if not isinstance(cfg, dict):
        raise ErroCalculo("Dados da demanda da Light ilegíveis no arquivo.")
    try:
        area = float(cfg.get("area") or 0.0) or area_util(p)
    except (TypeError, ValueError) as e:
        raise ErroCalculo("Demanda da Light: a área útil não é um número.") from e
    geral, aparelhos, sem_classe, soltos = 0.0, {}, [], 0
    for e in p.elementos:
        if not el.tem_carga(cat, e):
            continue
        kva = float(e.params.get("potencia", 0)) / 1000.0
        c = el.circuito(p, e.params["circuito"].strip())
        soltos += c is None
        tipo = c.tipo if c else el.tipo_do_ponto(cat, e)
        classe = (c.classe_carga if c else "") or ("" if tipo == "TUE" else GERAL)
        if classe == GERAL:
            geral += kva
        elif classe == "":
            sem_classe.append(kva)
        elif classe != RESERVA:
            aparelhos.setdefault(classe, []).append(kva)
    r = calcular(cfg.get("atividade") or PADRAO, area, geral, aparelhos, sem_classe)
    if soltos:
        r.avisos.append(f"{soltos} ponto(s) com carga ainda sem circuito também entraram na conta.")
    return r


def texto(r: Resultado) -> list:
    """Memória de cálculo em linhas, para a tela e para os documentos."""
    linhas = [f"Fonte: {FONTE}", f"Atividade: {r.atividade} · área útil {_n(r.area)} m²", ""]
    for g in r.grupos:
        if g.parcela == 1:
            conta = f"{_n(g.instalada)} kVA, pela Tabela 6.3"
        elif g.fator is None:
            conta = f"{g.quantidade} un., {_n(g.instalada)} kVA: vale o maior aparelho"
        else:
            conta = f"{g.quantidade} un., {_n(g.instalada)} kVA × {_n(g.fator * 100)} %"
        linhas.append(f"D{g.parcela} · {NOMES[1] if g.parcela == 1 else g.classe}: {conta} = {_n(g.demanda)} kVA")
    if r.sem_classe:
        linhas.append(f"Sem classe: {_n(r.sem_classe)} kVA × 100 % = {_n(r.sem_classe)} kVA")
    linhas += ["", f"Carga instalada: {_n(r.instalada)} kVA ({_n(r.instalada_kw)} kW)",
               f"DEMANDA DA ENTRADA: {_n(r.demanda)} kVA"]
    return linhas + [""] * bool(r.avisos) + [f"Atenção: {a}" for a in r.avisos]
