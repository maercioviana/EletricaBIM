# SPDX-License-Identifier: GPL-3.0-or-later
"""Lista de materiais: pontos, traçado, cálculo, regras de acessórios e o que o programa não calcula.

Nada é inventado: o que o cálculo não resolve sai como «não definido», e o que o programa não calcula sai como
«não calculado», os dois sem quantidade somada a nenhuma peça."""
from __future__ import annotations

import copy
import math
from collections import Counter
from dataclasses import dataclass, field, replace

from ..calculo import cabos
from ..calculo.circuitos import ErroCalculo
from ..calculo.do_projeto import calcular_projeto
from ..calculo.fiacao import calcular_fiacao, diametro_para, secao_do
from ..calculo.quadros import AVISO_INTERRUPCAO
from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from . import pontos
from .cadastro import GRUPOS, UNIDADES, ErroCadastro, Peca
from .pontos import Item, item_de_peca, ordenar

BASES = ("ponta_no_quadro", "ponta_em_caixa", "trecho", "metro", "circuito")
PADRAO = {
    "sobra_eletroduto": 0.10,
    "tipo_eletroduto": "flexível corrugado, PVC",
    "regras": [
        {"peca": "acess:bucha_arruela", "base": "ponta_no_quadro", "fator": 1},
        {"peca": "acess:conector_emenda", "base": "ponta_em_caixa", "fator": 0},
        {"peca": "acess:luva", "base": "trecho", "fator": 0},
        {"peca": "acess:curva", "base": "trecho", "fator": 0},
        {"peca": "acess:abracadeira", "base": "metro", "fator": 0},
    ],
}
ORIGEM_REGRA = "regra (critério de projeto)"
ORIGENS_COM_PRECO = ("pontos", "traçado", "cálculo", ORIGEM_REGRA)
ESTIMADO = "estimado, fora do total"
POLOS_DA_LIGACAO = {"F-N": 1, "F-F": 2, "3F": 3}


@dataclass
class Lista:
    itens: list
    avisos: list
    total_com_preco: float
    sem_preco: int
    premissas: list = field(default_factory=list)


# -- configuração do projeto --
def _numero(v) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def _conferir(campo, v):
    if campo == "sobra_eletroduto":
        if not _numero(v) or not 0 <= v <= 1:
            raise ErroCadastro("A sobra de eletroduto vai de 0 a 100 %.")
        return float(v)
    if campo == "tipo_eletroduto":
        if not isinstance(v, str) or not v.strip():
            raise ErroCadastro("Informe o tipo do eletroduto.")
        return v.strip()
    if campo == "regras":
        if not isinstance(v, list):
            raise ErroCadastro("As regras deveriam ser uma lista.")
        for x in v:
            if not isinstance(x, dict) or not isinstance(x.get("peca"), str) or not x["peca"].strip():
                raise ErroCadastro("Cada regra precisa de uma peça.")
            if x.get("base") not in BASES:
                raise ErroCadastro(f"Base de regra desconhecida: «{x.get('base')}».")
            if not _numero(x.get("fator")) or x["fator"] < 0:
                raise ErroCadastro("O fator de uma regra não pode ser negativo.")
        return [{k: x[k] for k in ("peca", "base", "fator")} for x in v]
    raise ErroCadastro(f"Campo desconhecido: {campo}.")


def config(p) -> dict:
    """Sobra, tipo de eletroduto e regras do projeto; o que faltar ou estiver errado vale o padrão."""
    gravado = p.eletrica.get("materiais")
    saida = copy.deepcopy(PADRAO)
    for campo, v in (gravado if isinstance(gravado, dict) else {}).items():
        try:
            saida[campo] = _conferir(campo, v)
        except ErroCadastro:
            continue
    return saida


def definir_config(p, **campos) -> None:
    """Chamar dentro de ``Documento.executar``."""
    conferidos = {k: _conferir(k, v) for k, v in campos.items()}
    p.eletrica = dict(p.eletrica, materiais=dict(config(p), **conferidos))


# -- montagem --
def _acima(v) -> int:
    return math.ceil(v - 1e-9)


def _mm2(v) -> str:
    return f"{v:g}".replace(".", ",")


class _Somador:
    """Quantidades iguais da mesma peça (ou descrição) com a mesma origem viram uma linha."""

    def __init__(self, cad):
        self.cad = cad
        self.linhas: dict = {}            # chave -> [Item, soma, observações]

    def somar(self, ident, quantidade, origem, grupo, descricao, unidade="un", observacao=""):
        chave = (ident, origem, "" if ident else descricao)
        if chave not in self.linhas:
            if ident:
                base = item_de_peca(self.cad, ident, 0, origem, grupo, descricao, unidade)
            else:
                base = Item(grupo, "", descricao, "", unidade, 0, origem)
            self.linhas[chave] = [base, 0.0, {}]
        linha = self.linhas[chave]
        linha[1] += quantidade
        if observacao:
            linha[2][observacao] = None

    def itens(self, sobra=0.0) -> list:
        saida = []
        for base, soma, observacoes in self.linhas.values():
            quantidade = _acima(soma * (1 + sobra))
            if quantidade > 0:
                saida.append(replace(base, quantidade=quantidade, observacao="; ".join(observacoes)))
        return saida


def _sem_quantidade(grupo, descricao, origem="não calculado", observacao="", unidade="un") -> Item:
    return Item(grupo, "", descricao, "", unidade, None, origem, observacao=observacao)


def _cabos(relacao, cad) -> list:
    medidos, estimados = _Somador(cad), _Somador(cad)

    def somar(onde, x, origem, observacao=""):
        ident = f"cabo:{x.secao:g}:{x.funcao}:{x.cor}"
        descricao = f"Cabo {_mm2(x.secao)} mm², {x.funcao}, {x.cor} ({x.tipo})"
        onde.somar(ident, x.metros, origem, "Cabos", descricao, "m", x.tipo)   # o tipo aparece mesmo com cadastro
        if observacao:
            onde.somar(ident, 0.0, origem, "Cabos", descricao, "m", observacao)

    for x in relacao.trechos:
        somar(medidos, x, "traçado")
    for x in relacao.alimentadores:
        somar(medidos, x, "traçado", "inclui alimentador com comprimento informado no quadro" if x.origem == "informado"
              else "inclui alimentador medido no eletroduto")
    for x in relacao.estimados:
        somar(estimados, x, ESTIMADO, "circuito sem caminho completo de eletrodutos")
    # a linha estimada não leva preço: ela não entra no total
    return medidos.itens(relacao.sobra) + [replace(i, preco=None) for i in estimados.itens(relacao.sobra)]


def _eletrodutos(p, res, fiacao, cfg, cad) -> list:
    circuitos, outros = _Somador(cad), _Somador(cad)
    for d in p.eletrodutos:
        metros = ed.comprimento(p, d)
        if d.tipo != "circuito" and not (fiacao and fiacao.alimentadores.get(d.id)):
            que = "de alimentador ou entrada" if d.tipo == "alimentador" else "de dados, solar ou aterramento"
            outros.somar("", metros, "traçado", "Eletrodutos", f"Eletroduto {que}, diâmetro não calculado", "m")
            continue
        dn = d.diametro
        if not dn and res is not None:
            secoes = [secao_do(x, res.circuitos) for x in fiacao.por_duto.get(d.id, [])]
            secoes += [s for _, _, g in fiacao.alimentadores.get(d.id, []) for s in g]
            dn = diametro_para(secoes)                       # 0: os cabos não cabem em nenhum
        if not dn:
            outros.somar("", metros, "traçado", "Eletrodutos", "Eletroduto de circuito, diâmetro não definido", "m")
            continue
        circuitos.somar(f"eletroduto:{dn}", metros, "traçado", "Eletrodutos",
                        f"Eletroduto {cfg['tipo_eletroduto']}, {dn} mm", "m", cfg["tipo_eletroduto"])
    return circuitos.itens(cfg["sobra_eletroduto"]) + outros.itens()


def _regras(p, cat, cfg, cad) -> list:
    dutos = [d for d in p.eletrodutos if d.tipo == "circuito"]
    pontas = Counter()
    for d in dutos:
        for ident in (d.origem, d.destino):
            e = p.elemento(ident)
            if e is not None:
                pontas["ponta_no_quadro" if e.tipo == "quadro" else "ponta_em_caixa"] += 1
    base = {"ponta_no_quadro": pontas["ponta_no_quadro"], "ponta_em_caixa": pontas["ponta_em_caixa"],
            "trecho": len(dutos), "metro": sum(ed.comprimento(p, d) for d in dutos),
            "circuito": sum(1 for c in p.circuitos if el.pontos_de(p, cat, c.nome))}
    soma = _Somador(cad)
    for r in cfg["regras"]:
        if r["fator"] > 0 and base[r["base"]] > 0:
            soma.somar(r["peca"], base[r["base"]] * r["fator"], ORIGEM_REGRA, "Acessórios", r["peca"])
    return soma.itens()


def _protecoes(p, cat, res, cad):
    """(itens, avisos): disjuntores, DR e a conta de posições de cada quadro."""
    soma = _Somador(cad)
    faltam, avisos = [], []
    quadros = {q.nome: q for q in el.quadros_do_projeto(p)}
    usados = [c for c in sorted(p.circuitos, key=lambda c: el.ordem(c.nome))
              if c.nome in res.circuitos and el.pontos_de(p, cat, c.nome)]
    vazios = [c.nome for c in p.circuitos if not el.pontos_de(p, cat, c.nome)]
    if vazios:
        avisos.append(f"Circuito(s) sem nenhum ponto, sem proteção na lista: {', '.join(vazios)}.")
    com_carga = set()                                       # quadros com circuitos neles ou abaixo deles
    for c in usados:
        nome, vistos = c.quadro, set()
        while nome and nome not in vistos:
            vistos.add(nome)
            com_carga.add(nome)
            nome = quadros[nome].pai if nome in quadros else None

    def disjuntor(polos, corrente, quem):
        if corrente is None:
            faltam.append(_sem_quantidade("Quadro e proteção", f"Disjuntor {quem}: sem solução no cálculo",
                                          "não definido"))
            return
        soma.somar(f"disjuntor:{polos}P:{corrente}A", 1, "cálculo", "Quadro e proteção",
                   f"Disjuntor {polos}P {corrente} A", "un", quem)

    def dr(aparelho, quem):
        if aparelho.corrente is None:
            faltam.append(_sem_quantidade("Quadro e proteção", f"DR {quem}: sem solução no cálculo", "não definido"))
            return
        soma.somar(f"dr:{aparelho.corrente}A:{aparelho.sensibilidade}mA:{aparelho.polos}P", 1, "cálculo",
                   "Quadro e proteção",
                   f"Dispositivo DR {aparelho.polos}P {aparelho.corrente} A, {aparelho.sensibilidade} mA", "un", quem)

    grupos: dict = {}
    for c in usados:
        r = res.circuitos[c.nome]
        disjuntor(POLOS_DA_LIGACAO[c.ligacao], r.disjuntor, f"do circuito {c.nome}")
        if r.dr is not None:
            chave = (c.quadro, "grupo", r.dr.grupo) if r.dr.grupo else (c.quadro, "circuito", c.nome)
            grupos.setdefault(chave, (r.dr, []))[1].append(c.nome)
    for (_, especie, nome), (aparelho, membros) in grupos.items():
        quem = (f"compartilhado {nome} ({', '.join(membros)})" if especie == "grupo" else f"do circuito {nome}")
        dr(aparelho, quem)
    for nome, rq in res.quadros.items():
        if nome not in com_carga:
            continue
        dados = quadros[nome]
        disjuntor(dados.fases, rq.geral, f"geral do {nome}")
        if rq.idr is not None:
            dr(rq.idr, f"geral (IDR) do {nome}")
        if dados.pai:                                       # a proteção na origem da entrada não é listada
            corrente = rq.alimentador.disjuntor if rq.alimentador else None
            disjuntor(dados.fases, corrente, f"do alimentador do {nome}")
    avisos += _dps_sem_quadro(p)
    avisos += [a.texto for a in res.avisos if a.codigo in ("quadro-pequeno", "quadro-sem-reserva")]
    return soma.itens() + faltam, avisos


def _dps_sem_quadro(p) -> list:
    avisos = []
    nomes = [q.nome for q in el.quadros_do_projeto(p)]
    for e in p.elementos:
        if e.tipo != "dps":
            continue
        nome = str(e.params.get("quadro", "")).strip() or (nomes[0] if len(nomes) == 1 else "")
        if nome not in nomes:
            avisos.append(f"DPS ({e.id}): informe no ponto o quadro em que ele fica. Ele está na lista, mas não "
                          "foi contado nas posições de nenhum quadro.")
    return avisos


def _nao_calculado(p, res) -> list:
    saida = []
    entrada = [e for e in p.elementos if e.tipo == "padrao_entrada"] or \
              [e for e in p.elementos if e.tipo == "medidor"]
    if entrada:
        for chave, texto, formato, unidade in (
                ("condutor", "condutores do ramal", "{} mm²", "m"),
                ("eletroduto", "eletroduto do ramal", "{} mm", "m"),
                ("disjuntor_geral", "disjuntor do ramal", "{} A", "un")):
            valores = [formato.format(_mm2(e.params[chave])) for e in entrada
                       if _numero(e.params.get(chave)) and e.params[chave] > 0]
            informado = ("valor informado no ponto, não calculado: " + ", ".join(dict.fromkeys(valores))
                         if valores else "sem valor informado no ponto")
            saida.append(_sem_quantidade("Entrada", f"Entrada: {texto}", observacao=informado, unidade=unidade))
    dimensionados = {n for n, q in res.quadros.items() if q.alimentador} if res else set()
    pais = {q.nome: q.pai for q in el.quadros_do_projeto(p)}
    sem = {}
    for d in p.eletrodutos:
        if d.tipo != "alimentador":
            continue
        pontas = [e for e in (p.elemento(d.origem), p.elemento(d.destino)) if e is not None and e.tipo == "quadro"]
        nomes = [str(e.params.get("nome_qd", "")).strip() for e in pontas]
        if len(nomes) == 2:                                  # entre dois quadros, o alimentado é o filho
            nomes = [n for n in nomes if pais.get(n) in nomes] or nomes
        for nome in nomes:
            if nome not in dimensionados:
                sem[nome] = None
    for nome in sem:
        saida.append(_sem_quantidade("Cabos", f"Cabos do alimentador do {nome} (não dimensionados)",
                                     unidade="m"))
    if any(e.tipo in ("haste_terra", "bep", "captor_franklin") for e in p.elementos):
        saida.append(_sem_quantidade("Aterramento", "Aterramento: cabos de aterramento e equipotencialização",
                                     unidade="m"))
    return saida


NOMES_DAS_BASES = {"ponta_no_quadro": "ponta de eletroduto no quadro", "ponta_em_caixa": "ponta de eletroduto em caixa",
                   "trecho": "trecho de eletroduto", "metro": "metro de eletroduto", "circuito": "circuito"}


def _premissas(p, cfg, cad) -> list:
    sobra_cabos = float(p.eletrica.get("sobra_cabos", cabos.SOBRA))
    saida = [f"Sobra de cabos: {sobra_cabos * 100:g} %", f"Sobra de eletroduto: {cfg['sobra_eletroduto'] * 100:g} %",
             f"Tipo de eletroduto: {cfg['tipo_eletroduto']}"]
    for r in cfg["regras"]:
        peca = cad.peca(r["peca"])
        nome = peca.descricao if peca else r["peca"]
        uso = (f"{r['fator']:g} por {NOMES_DAS_BASES[r['base']]}".replace(".", ",") if r["fator"] > 0
               else "desligada")
        saida.append(f"Regra (critério de projeto) — {nome}: {uso}")
    return saida


def _descricao_geral(item) -> str:
    """Sem o que é deste projeto (tipo do cabo e do eletroduto): o cadastro vale para as outras obras."""
    especie, _, resto = item.peca.partition(":")
    if especie == "cabo" and resto.count(":") == 2:
        secao, funcao, cor = resto.split(":")
        return f"Cabo {secao.replace('.', ',')} mm², {funcao}, {cor}"
    if especie == "eletroduto":
        return f"Eletroduto {resto} mm"
    return item.descricao


def sem_cadastro(levantada, cad) -> list:
    """Peças que a lista usa e o cadastro ainda não tem, prontas para receber código e preço."""
    faltam: dict = {}
    for i in levantada.itens:
        if i.peca and i.peca not in faltam and cad.peca(i.peca) is None:
            faltam[i.peca] = Peca(i.peca, i.grupo if i.grupo in GRUPOS else "Acessórios", _descricao_geral(i),
                                  i.unidade if i.unidade in UNIDADES else "un")
    return list(faltam.values())


def levantar(p, cat, cad) -> Lista:
    cfg = config(p)
    itens = pontos.levantar(p, cat, cad)
    avisos: list = []
    res = fiacao = None
    try:
        res = calcular_projeto(p, cat)
        fiacao = calcular_fiacao(p, cat, res.circuitos, res.quadros)
        relacao = cabos.relacao(p, cat, res, fiacao)
    except (ErroCalculo, ValueError, TypeError, KeyError) as e:
        res = fiacao = None
        avisos.append(f"Cálculo indisponível: {e} Cabos, disjuntores e DR não foram levantados, e os eletrodutos "
                      "sem diâmetro informado ficaram sem diâmetro.")
    else:
        itens += _cabos(relacao, cad)
        protecoes, mais = _protecoes(p, cat, res, cad)
        itens += protecoes
        avisos += mais
        if protecoes:
            avisos.append(AVISO_INTERRUPCAO)
        if any(not r.valido for r in res.circuitos.values()) or any(not q.valido for q in res.quadros.values()):
            avisos.append("O cálculo tem circuito ou quadro INVÁLIDO: as quantidades que dependem dele não servem "
                          "para compra antes de corrigir.")
    itens += _eletrodutos(p, res, fiacao, cfg, cad)
    itens += _regras(p, cat, cfg, cad)
    itens += _nao_calculado(p, res)
    if any(i.origem in ("não calculado", "não definido", "sem composição", ESTIMADO) for i in itens):
        avisos.append("A lista está incompleta: há itens não calculados, não definidos, sem composição ou apenas "
                      "estimados.")
    if any(e.tipo in cat and (cat[e.tipo]["categoria"] in ("Dados", "Solar") or e.tipo == "captor_franklin")
           for e in p.elementos):
        avisos.append("Dados, solar e SPDA: só os equipamentos estão na lista; cabos, fixações e acessórios deles "
                      "não são levantados.")
    contados = [i for i in itens if i.origem in ORIGENS_COM_PRECO and i.quantidade is not None]
    return Lista(ordenar(itens), avisos, sum(i.total for i in contados if i.total is not None),
                 sum(1 for i in contados if i.preco is None), _premissas(p, cfg, cad))
