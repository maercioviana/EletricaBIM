# SPDX-License-Identifier: GPL-3.0-or-later
"""Peças que vêm dos pontos lançados, pela composição de cada tipo."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .cadastro import GRUPOS


@dataclass(frozen=True)
class Item:
    grupo: str
    peca: str                          # identificador; vazio quando não há peça (não calculado, sem composição)
    descricao: str
    codigo: str
    unidade: str
    quantidade: float | None           # None: o programa não calcula
    origem: str
    preco: float | None = None
    elementos: tuple = ()
    observacao: str = ""

    @property
    def total(self):
        if self.preco is None or self.quantidade is None:
            return None
        return self.preco * self.quantidade


def item_de_peca(cad, ident, quantidade, origem, grupo="Acessórios", descricao="", unidade="un", **extra) -> Item:
    """Item com os dados do cadastro; sem cadastro, com o que o chamador sabe (sem código nem preço)."""
    peca = cad.peca(ident)
    if peca is None:
        return Item(grupo, ident, descricao or ident, "", unidade, quantidade, origem, None, **extra)
    return Item(peca.grupo, ident, peca.descricao, peca.codigo, peca.unidade, quantidade, origem, peca.preco, **extra)


def ordenar(itens) -> list:
    ordem = {g: k for k, g in enumerate(GRUPOS)}
    return sorted(itens, key=lambda i: (ordem.get(i.grupo, len(ordem)), i.descricao, i.peca, i.origem))


def _quantidade(regra, params) -> float:
    if not isinstance(regra, dict):
        return regra
    opcoes = regra["opcao"]
    total = float(regra.get("fator", 1))
    for chave in [opcoes] if isinstance(opcoes, str) else opcoes:
        total *= float(params[chave])               # KeyError ou ValueError: a linha não se aplica
    return int(total) if total == int(total) else total


def _opcoes_sem_peca(ficha, linhas, params) -> list:
    """Opções cujo valor nenhuma linha prevê. Um valor sem peça de propósito (por exemplo, «caixa = Não» na haste)
    é aceito quando a composição só condiciona um valor e ele está entre as escolhas do catálogo."""
    previstos: dict = {}
    for x in linhas:
        for chave, valor in x.get("quando", {}).items():
            previstos.setdefault(chave, set()).add(str(valor))
    escolhas = {q["key"]: q for q in ficha["params"]}
    faltam = []
    for chave, valores in sorted(previstos.items()):
        atual = str(params.get(chave, ""))
        ficha_da_escolha = escolhas.get(chave, {})
        # só vale como «sem peça de propósito» um valor de fábrica; um que a pessoa acrescentou, não
        declaradas = [str(o) for o in ficha_da_escolha.get("de_fabrica", ficha_da_escolha.get("opcoes", []))]
        if atual not in valores and (len(valores) > 1 or atual not in declaradas):
            rotulo = escolhas.get(chave, {}).get("rotulo", chave)
            faltam.append(f"opção «{rotulo}» = «{atual}» sem peça")
    return faltam


def _nao_previstas(ficha, padroes, fabrica, linhas, params) -> list:
    """Opções que a composição de fábrica distingue e a do usuário nem cita, num ponto fora do padrão: a dele foi
    escrita antes de a opção existir, e daria as peças do ponto comum sem dizer nada."""
    texto = " ".join(f"{x.get('peca', '')} {x.get('descricao', '')} {x.get('qtd', '')}" for x in linhas)
    citadas = {chave for x in linhas for chave in x.get("quando", {})}
    escolhas = {q["key"]: q for q in ficha["params"]}
    faltam = []
    for chave in sorted({chave for x in fabrica for chave in x.get("quando", {})} - citadas):
        atual = str(params.get(chave, ""))
        if chave in padroes and atual != str(padroes[chave]) and f"{{{chave}}}" not in texto \
                and f"'{chave}'" not in texto:
            rotulo = escolhas.get(chave, {}).get("rotulo", chave)
            faltam.append(f"a sua composição não prevê «{rotulo}» = «{atual}»; ajuste-a ou use «Restaurar a de "
                          "fábrica»")
    return faltam


def levantar(p, cat, cad) -> list:
    somas: dict = {}                    # (peça, descrição) -> (Item base, quantidade, elementos)
    faltas: dict = {}                   # texto -> elementos

    def faltou(texto, ident):
        faltas.setdefault(texto, []).append(ident)

    for e in p.elementos:
        ficha = cat[e.tipo] if e.tipo in cat else None
        nome = ficha["nome"] if ficha else e.tipo
        linhas = cad.composicao(e.tipo) if ficha else None
        if not linhas:
            faltou(f"{nome}: sem composição cadastrada", e.id)
            continue
        # opção que o ponto não gravou (projeto de versão anterior) vale o padrão do catálogo
        params = {**cat.padroes(e.tipo), **e.params}
        aplicadas = 0
        for x in linhas:
            if any(str(params.get(k, "")) != str(v) for k, v in x.get("quando", {}).items()):
                continue
            try:
                ident = x["peca"].format_map(params)
                descricao = x.get("descricao", "").format_map(params)
                quantidade = _quantidade(x["qtd"], params)
            except (KeyError, ValueError, TypeError, IndexError):
                faltou(f"{nome}: a composição usa uma opção que o ponto não tem", e.id)
                continue
            if quantidade <= 0:
                continue
            aplicadas += 1
            base = item_de_peca(cad, ident, 0, "pontos", x.get("grupo", "Acessórios"), descricao,
                                x.get("unidade", "un"))
            if cad.peca(ident) is None and not descricao:
                base = replace(base, observacao="peça sem cadastro")
            chave = (ident, base.descricao)
            _, total, quem = somas.get(chave, (base, 0, {}))
            quem[e.id] = None
            somas[chave] = (base, total + quantidade, quem)
        if cad.composicao_mudada(e.tipo):
            for texto in _nao_previstas(ficha, cat.padroes(e.tipo), cad.composicao_fabrica(e.tipo), linhas, params):
                faltou(f"{nome}: {texto}", e.id)
        sem = _opcoes_sem_peca(ficha, linhas, params)
        if sem and aplicadas:
            for texto in sem:
                faltou(f"{nome}: {texto}", e.id)
        elif not aplicadas:
            faltou(f"{nome}: sem composição para as opções escolhidas", e.id)
    itens = [replace(base, quantidade=total if base.unidade == "m" else math.ceil(total - 1e-9),
                     elementos=tuple(quem)) for base, total, quem in somas.values()]
    for texto, quem in faltas.items():
        unicos = tuple(dict.fromkeys(quem))
        itens.append(Item("Acessórios", "", texto, "", "un", len(unicos), "sem composição", None, unicos))
    return ordenar(itens)
