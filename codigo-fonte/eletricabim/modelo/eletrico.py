# SPDX-License-Identifier: GPL-3.0-or-later
"""Circuitos, quadros e parâmetros elétricos do projeto. Chamar dentro de ``Documento.executar``."""
from __future__ import annotations

import math
from dataclasses import asdict, fields

from ..calculo import demanda_light
from ..calculo.circuitos import FASES, SISTEMAS, Circuito, Config, ErroCalculo
from ..calculo.quadros import TabelaDemanda, calcular
from .operacoes import ErroOperacao
from .projeto import DadosCircuito, DadosQuadro

QUADRO_PADRAO = "QD-1"
FASES_DO_QUADRO = {"Monofásico": 1, "Bifásico": 2, "Trifásico": 3}
FASES_DA_LIGACAO = {"F-N": "A", "F-F": "AB", "3F": "ABC"}
CORRENTE_CIRCUITO_PROPRIO = 10.0      # A; acima disto a carga não divide circuito (NBR 5410, 9.5.3.1: conferir)
LIMITES_AUTO = {"Iluminação": (1500, 12), "TUG": (2000, 10), "TUE": (float("inf"), 1)}


def circuito(p, nome):
    return next((c for c in p.circuitos if c.nome == nome), None)


def quadro(p, nome):
    return next((q for q in p.quadros if q.nome == nome), None)


def ordem(nome: str):
    """C2 antes de C10."""
    digitos = "".join(ch for ch in nome if ch.isdigit())
    return (nome.rstrip("0123456789"), int(digitos) if digitos else 0, nome)


def marca(cat, e, nome: str) -> bool:
    """Capacidade marcada na ficha do tipo: "comando", "neutro_no_comando", "sem_comando", "fiacao_nao_calculada"."""
    return e.tipo in cat and bool(cat[e.tipo].get(nome))


def comanda(cat, e) -> bool:
    """O ponto pode comandar luzes (interruptor, conjunto, sensor, fotocélula, minuteria)."""
    return marca(cat, e, "comando")


def tem_carga(cat, e) -> bool:
    return (e.tipo in cat and cat[e.tipo]["categoria"] not in ("Solar", "Aterramento")
            and "potencia" in e.params and "circuito" in e.params)


def pontos_de(p, cat, nome):
    return [e for e in p.elementos if tem_carga(cat, e) and e.params["circuito"].strip() == nome]


def tipo_do_ponto(cat, e) -> str:
    if cat[e.tipo]["categoria"] == "Iluminação":
        return "Iluminação"
    return "TUE" if e.params.get("tipo_circuito") == "TUE" else "TUG"


def ligacao_do_ponto(p, e) -> str:
    """"F-F" quando o ponto pede a tensão entre fases do sistema; senão "F-N"."""
    return "F-F" if str(e.params.get("tensao")) == str(config(p).v_ff) else "F-N"


def pede_circuito_proprio(p, e, ligacao: str) -> bool:
    cfg = config(p)
    tensao = cfg.v_fn if ligacao == "F-N" else cfg.v_ff * (math.sqrt(3) if ligacao == "3F" else 1.0)
    return float(e.params.get("potencia", 0)) / tensao > CORRENTE_CIRCUITO_PROPRIO + 1e-9


def quadro_dos_novos(p) -> DadosQuadro:
    """Quadro que recebe os circuitos criados sem indicação de quadro."""
    return (quadros_do_projeto(p) or [DadosQuadro(QUADRO_PADRAO)])[0]


def config(p) -> Config:
    nomes = {f.name for f in fields(Config)}
    return Config(**{k: v for k, v in p.eletrica.items() if k in nomes})


def demanda(p) -> TabelaDemanda:
    nomes = {f.name for f in fields(TabelaDemanda)}
    return TabelaDemanda(**{k: v for k, v in p.demanda.items() if k in nomes})


def quadros_do_projeto(p) -> list:
    """Quadros cadastrados mais os lançados na planta e os citados por circuitos."""
    achados = {q.nome: q for q in p.quadros}
    for e in p.elementos:
        nome = e.params.get("nome_qd", "").strip() if e.tipo == "quadro" else ""
        if nome and nome not in achados:
            achados[nome] = DadosQuadro(nome, FASES_DO_QUADRO.get(e.params.get("fases"), 3))
    for c in p.circuitos:
        if c.quadro not in achados:
            achados[c.quadro] = DadosQuadro(c.quadro)
    return sorted(achados.values(), key=lambda q: ordem(q.nome))


def _garantir_quadro(p, nome) -> DadosQuadro:
    q = quadro(p, nome)
    if q is None:
        base = next((x for x in quadros_do_projeto(p) if x.nome == nome), None) or DadosQuadro(nome)
        q = DadosQuadro(**asdict(base))
        p.quadros.append(q)
    return q


def _conferir(p) -> None:
    """Recusa estados que o cálculo não aceita (ciclo, fase que o quadro não tem, valores impossíveis)."""
    from ..calculo.entrada import quadros_para_calculo          # ela importa este módulo
    try:
        cfg, dem = config(p), demanda(p)
        quadros = quadros_para_calculo(p)
        circuitos = [Circuito(c.nome, c.quadro, c.tipo, c.ligacao, c.fases, 0.0, max(c.comprimento, 0.0),
                              secao_manual=c.secao_manual or None) for c in p.circuitos]
        calcular(quadros, circuitos, cfg, dem)
    except (ErroCalculo, TypeError, ValueError) as e:
        raise ErroOperacao(str(e)) from e


def _novo_circuito(p, nome, **campos) -> DadosCircuito:
    nome = nome.strip()
    if not nome or "," in nome:
        raise ErroOperacao("Dê um nome ao circuito (sem vírgula).")
    qd = campos.get("quadro") or quadro_dos_novos(p).nome
    c = DadosCircuito(nome, qd)
    p.circuitos.append(c)
    _garantir_quadro(p, qd)
    return c


def alterar_circuito(p, nome, **campos) -> DadosCircuito:
    """Cria o circuito se não existir. ``fases=None`` escolhe as fases adequadas à ligação."""
    c = circuito(p, nome) or _novo_circuito(p, nome, quadro=campos.get("quadro"))
    if "ligacao" in campos and campos.get("fases") is None:
        lig = campos["ligacao"]
        campos["fases"] = c.fases if lig == c.ligacao else FASES_DA_LIGACAO.get(lig, c.fases)
    for k, v in campos.items():
        if v is None:
            continue
        if not hasattr(c, k) or k == "nome":
            raise ErroOperacao(f"Campo desconhecido: {k}.")
        if k == "classe_carga" and v not in demanda_light.OPCOES:
            raise ErroOperacao(f"Classe de carga desconhecida: {v}.")
        setattr(c, k, v)
    _garantir_quadro(p, c.quadro)
    c.fases = "".join(sorted(c.fases.upper()))
    _conferir(p)
    return c


def alterar_quadro(p, nome, **campos) -> DadosQuadro:
    nome = nome.strip()
    if not nome:
        raise ErroOperacao("Dê um nome ao quadro.")
    q = _garantir_quadro(p, nome)
    for k, v in campos.items():
        if not hasattr(q, k) or k == "nome":
            raise ErroOperacao(f"Campo desconhecido: {k}.")
        setattr(q, k, v)
    if q.pai:
        _garantir_quadro(p, q.pai)
    if "fases" in campos:                                   # a planta mostra as mesmas fases do cálculo
        texto = next((t for t, n in FASES_DO_QUADRO.items() if n == q.fases), None)
        for e in p.elementos:
            if texto and e.tipo == "quadro" and str(e.params.get("nome_qd", "")).strip() == nome:
                e.params = dict(e.params, fases=texto)
    _conferir(p)
    return q


def quadro_mudou_na_planta(p, e, antes: dict) -> None:
    """Nome ou fases trocados nas Propriedades chegam ao cálculo. Se o nome novo já existe, ou se outro símbolo fica
    com o antigo, o símbolo só passa a apontar para o outro quadro e os circuitos não mudam."""
    velho, novo = str(antes.get("nome_qd", "")).strip(), str(e.params.get("nome_qd", "")).strip()
    mudou = False
    if velho and novo and velho != novo and quadro(p, velho) is not None and quadro(p, novo) is None and not any(
            x.id != e.id and x.tipo == "quadro" and str(x.params.get("nome_qd", "")).strip() in (velho, novo)
            for x in p.elementos):
        for q in p.quadros:
            q.nome = novo if q.nome == velho else q.nome
            q.pai = novo if q.pai == velho else q.pai
        for c in p.circuitos:
            c.quadro = novo if c.quadro == velho else c.quadro
        for x in p.elementos:
            if x.tipo == "dps" and str(x.params.get("quadro", "")).strip() == velho:
                x.params = dict(x.params, quadro=novo)
        for j in p.janelas:                                 # a tabela na prancha acompanha o nome
            j.tabela = f"cargas:{novo}" if j.tabela == f"cargas:{velho}" else j.tabela
        mudou = True
    q = quadro(p, novo)
    if q is not None and antes.get("fases") != e.params.get("fases"):
        q.fases = FASES_DO_QUADRO.get(e.params.get("fases"), q.fases)
        mudou = True
    if mudou:
        _conferir(p)


def definir_config(p, **campos) -> None:
    if "sistema" in campos and campos["sistema"] not in SISTEMAS:
        raise ErroOperacao(f"Sistema de tensão desconhecido: {campos['sistema']}.")
    p.eletrica = dict(p.eletrica, **campos)
    _conferir(p)


def definir_demanda(p, **campos) -> None:
    p.demanda = dict(p.demanda, **campos)
    _conferir(p)


def atribuir(p, cat, ids, nome) -> None:
    pontos = [p.elemento(i) for i in ids]
    pontos = [e for e in pontos if e is not None and tem_carga(cat, e)]
    if not pontos:
        raise ErroOperacao("Selecione pontos com carga (tomadas ou iluminação).")
    for e in pontos:
        camada = p.camada(e.camada)
        if camada is not None and camada.travada:
            raise ErroOperacao(f"A camada «{e.camada}» está travada.")
    nome = nome.strip()
    c = circuito(p, nome)
    if c is None:
        c = _novo_circuito(p, nome)
        c.tipo = tipo_do_ponto(cat, pontos[0])
        c.ligacao = ligacao_do_ponto(p, pontos[0])
        c.fases = FASES_DA_LIGACAO[c.ligacao]
    for e in pontos:
        e.params = dict(e.params, circuito=c.nome)
    _conferir(p)


def remover_circuito(p, nome) -> None:
    p.circuitos = [c for c in p.circuitos if c.nome != nome]
    for d in p.eletrodutos:                       # o trecho fica no desenho, marcado até ser corrigido
        if d.circuito == nome:
            d.circuito = ""
    for e in p.elementos:
        if e.params.get("circuito", "").strip() == nome:
            e.params = dict(e.params, circuito="")


def balancear(p, cat, nomes=None) -> None:
    """Distribui as fases, dos circuitos de maior carga para os de menor (por quadro)."""
    for q in quadros_do_projeto(p):
        disp = FASES[:q.fases]
        carga = {f: 0.0 for f in disp}
        do_quadro = [c for c in p.circuitos if c.quadro == q.nome]
        va = {c.nome: sum(float(e.params.get("potencia", 0)) for e in pontos_de(p, cat, c.nome)) for c in do_quadro}
        mexer = [c for c in do_quadro if nomes is None or c.nome in nomes]
        for c in do_quadro:                                   # os que ficam como estão contam primeiro
            if c not in mexer:
                for f in c.fases:
                    carga[f] = carga.get(f, 0) + va[c.nome] / len(c.fases)
        for c in sorted(mexer, key=lambda c: (-va[c.nome], ordem(c.nome))):
            n = len(c.fases)
            if n > q.fases:
                continue
            opcoes = [disp] if n == q.fases else (
                list(disp) if n == 1 else [a + b for i, a in enumerate(disp) for b in disp[i + 1:]])

            def custo(op_, c=c, n=n):
                novo = {f: carga[f] + (va[c.nome] / n if f in op_ else 0) for f in disp}
                return max(novo.values()) - min(novo.values()), sum(v * v for v in novo.values())
            c.fases = min(opcoes, key=custo)
            for f in c.fases:
                carga[f] += va[c.nome] / n


def auto_circuitar(p, cat) -> list:
    """Cria circuitos para os pontos com carga que não têm; devolve os nomes criados.

    Ponto que pede duas fases num quadro de uma fica sem circuito: o cálculo avisa («ponto-sem-fase»)."""
    uma_fase = quadro_dos_novos(p).fases < 2
    livres = [e for e in p.elementos if tem_carga(cat, e) and not e.params["circuito"].strip()
              and not (uma_fase and ligacao_do_ponto(p, e) == "F-F")]
    usados = {c.nome for c in p.circuitos} | {e.params.get("circuito", "") for e in p.elementos}
    numero = max([ordem(n)[1] for n in usados if n.startswith("C")] + [0])
    criados = []
    from ..calculo.do_projeto import _usos_dos_pontos       # importação tardia: o cálculo importa este módulo
    usos = _usos_dos_pontos(p, livres)

    def cozinha(e, tipo):                                    # tomadas de cozinha e serviço têm circuito próprio
        return tipo == "TUG" and usos[e.id] == "cozinha/serviço"
    for tipo in ("Iluminação", "TUG", "TUE"):
        itens = sorted((e for e in livres if tipo_do_ponto(cat, e) == tipo),
                       key=lambda e: (cozinha(e, tipo), e.pav, round(e.y / 3.0), e.x))
        limite_va, limite_pontos = LIMITES_AUTO[tipo]
        grupo, carga = [], 0.0
        grupos = []
        proprios = [e for e in itens if pede_circuito_proprio(p, e, ligacao_do_ponto(p, e))]
        for e in (e for e in itens if e not in proprios):
            va = float(e.params.get("potencia", 0))
            if grupo and (carga + va > limite_va or len(grupo) >= limite_pontos
                          or cozinha(e, tipo) != cozinha(grupo[0], tipo)
                          or e.params.get("tensao") != grupo[0].params.get("tensao")):
                grupos.append(grupo)
                grupo, carga = [], 0.0
            grupo.append(e)
            carga += va
        if grupo:
            grupos.append(grupo)
        for g in grupos + [[e] for e in proprios]:
            numero += 1
            nome = f"C{numero}"
            atribuir(p, cat, [e.id for e in g], nome)
            criados.append(nome)
    if criados:
        balancear(p, cat, set(criados))
        _conferir(p)
    return criados
