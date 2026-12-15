# SPDX-License-Identifier: GPL-3.0-or-later
"""Verificar caminho: cada ponto funcionaria com os eletrodutos que existem? E o que ligar quando não.

Tomada e aparelho: do quadro até o ponto. Luz: do quadro ao interruptor, entre os interruptores e do último até a
lâmpada, mais o neutro do quadro à lâmpada. Só confere se há passagem; a seção dos fios é com o cálculo.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

from ..modelo import automatico
from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from ..modelo import regras
from ..modelo.operacoes import ErroOperacao
from . import entrada, fiacao


@dataclass(frozen=True)
class Resultado:
    ponto: str                  # id
    circuito: str
    ok: bool
    texto: str
    faltam: tuple = ()          # ids que um eletroduto novo resolveria


@dataclass(frozen=True)
class Sugestao:
    texto: str
    itens: tuple                # o que mostrar na planta
    comando: tuple | None = None        # (luzes, interruptores) a vincular
    ligar: tuple = ()                   # ids a alcançar com eletrodutos novos
    alimentar: tuple = ()               # pares (id, id) a ligar com eletroduto de alimentador


def nome(cat, e) -> str:
    return f"{cat[e.tipo]['nome'] if e.tipo in cat else e.tipo} ({e.id})"


def _circuito(e) -> str:
    return str(e.params.get("circuito", "")).strip()


class _Redes:
    """Os trechos de cada circuito, calculados uma vez."""

    def __init__(self, p, cat):
        self.p, self.cat, self.quadros, self._redes = p, cat, fiacao._quadros_lancados(p), {}

    def quadro(self, nome_circuito):
        c = el.circuito(self.p, nome_circuito)
        return self.quadros.get(c.quadro) if c else None

    def ligados(self, circuito, a, b) -> bool:
        if circuito not in self._redes:
            self._redes[circuito] = (fiacao.grafo_do_circuito(self.p, self.cat, circuito)[0], {})
        return fiacao._caminho(self._redes[circuito][0], a, b, self._redes[circuito][1]) is not None


def _conferir(redes, e, comando) -> Resultado:
    p, cat = redes.p, redes.cat
    circuito = _circuito(e)

    def nao(texto, *faltam):
        return Resultado(e.id, circuito, False, texto, tuple(faltam))
    if not circuito:
        return nao("Sem circuito: atribua um na aba Circuitos.")
    c = el.circuito(p, circuito)
    if c is None:
        return nao(f"O circuito {circuito} não está cadastrado.")
    q = redes.quadro(circuito)
    if q is None:
        return nao(f"O quadro {c.quadro} não está lançado na planta.")
    chega = redes.ligados(circuito, q.id, e.id)
    luz = cat[e.tipo]["categoria"] == "Iluminação"
    if not luz or el.marca(cat, e, "sem_comando"):
        return (Resultado(e.id, circuito, True, f"Ligado ao quadro {c.quadro}.") if chega
                else nao(f"Não há eletroduto até o quadro {c.quadro}.", e.id))
    chaves = [p.elemento(i) for i in comando.interruptores if p.elemento(i) is not None] if comando else []
    if not chaves:
        controles = fiacao._controles_no_comodo(p, e)
        if controles and chega:
            return Resultado(e.id, circuito, True, "Ligado ao quadro; o comando é por um controle do cômodo, cuja "
                                                   "fiação não é calculada.")
        return nao("Sem interruptor: a luz não tem comando." + ("" if chega else " E não há eletroduto até o quadro."),
                   *(() if chega else (e.id,)))
    sem_energia = [s.id for s in chaves if not redes.ligados(circuito, q.id, s.id)]
    cadeia = fiacao._cadeia(chaves)
    if cadeia is None:
        return nao("Comando incompleto: use um interruptor simples, ou dois paralelos, com os intermediários entre "
                   "eles.", *sem_energia, *(() if chega else (e.id,)))
    if sem_energia:
        quais = ", ".join(nome(cat, p.elemento(i)) for i in sem_energia)
        return nao(f"Interruptor sem energia, não há eletroduto até o quadro {c.quadro}: {quais}."
                   + ("" if chega else " A luz também não está ligada."),
                   *sem_energia, *(() if chega else (e.id,)))
    if not chega:
        return nao("O interruptor tem energia, mas não há eletroduto dele até a luz.", e.id)
    return Resultado(e.id, circuito, True, "Circuito completo: quadro, "
                     + ", ".join(nome(cat, s) for s in cadeia) + " e luz.")


def _quadros(p, cat) -> list:
    """Cada quadro lançado chega ao que o alimenta? Sem entrada na planta não há o que conferir aqui: o cálculo avisa."""
    dados = {q.nome: q for q in el.quadros_do_projeto(p)}
    ligacoes = entrada.ligacoes(p, dados.values())
    ha_entrada, out = bool(entrada.entradas_da_planta(p)), []
    for e in p.elementos:
        q = dados.get(entrada.nome_do_quadro(e))
        if q is None or not (q.pai or ha_entrada):
            continue
        de = f"quadro {q.pai}" if q.pai else "padrão de entrada ou medição"
        ok = bool(ligacoes[q.nome].dutos)
        out.append(Resultado(e.id, "", ok, f"Ligado: {de}." if ok else f"Não há eletroduto de alimentador: {de}."))
    return out


def _alimentacao_possivel(p, cat, falhas) -> tuple:
    """([Sugestao], [motivos]) para os quadros sem alimentador. Padrão e medição separados: a energia passa pela
    medição. Ensaia numa cópia, na ordem, para um quadro aproveitar o trecho que o anterior sugeriu."""
    ensaio, out, motivos = copy.deepcopy(p), [], []
    dados = {q.nome: q for q in el.quadros_do_projeto(p)}
    for r in falhas:
        e = p.elemento(r.ponto)
        if e.tipo != "quadro":
            continue
        q = dados[entrada.nome_do_quadro(e)]
        if entrada.ligacoes(ensaio, [q])[q.nome].dutos:
            continue

        def perto(tipos, alvo, nome_qd=None):
            achados = [x for x in p.elementos if x.tipo in tipos and x.id != alvo.id
                       and (nome_qd is None or entrada.nome_do_quadro(x) == nome_qd)]
            return min(achados, key=lambda x: (x.pav != alvo.pav, math.dist((x.x, x.y), (alvo.x, alvo.y))), default=None)
        if q.pai:
            pares = [(perto(("quadro",), e, q.pai), e)]
        else:
            medidor = perto(("medidor",), e)
            padrao = perto(("padrao_entrada",), medidor or e)
            pares = [(padrao, medidor), (medidor, e)] if medidor and padrao else [(medidor or padrao, e)]
        feitos = []
        for a, b in pares:
            if a is None:
                motivos.append(f"O quadro {q.pai}, que alimenta o {q.nome}, não está na planta.")
                continue
            if any({d.origem, d.destino} == {a.id, b.id} for d in ensaio.eletrodutos):
                continue
            try:
                ed.novo_eletroduto(ensaio, cat, a.id, b.id)
                feitos.append((a, b))
            except ErroOperacao as erro:
                motivos.append(f"{nome(cat, a)} até {nome(cat, b)}: {erro}")
        if feitos:
            texto = "; ".join(f"{nome(cat, a)} até {nome(cat, b)}" for a, b in feitos)
            out.append(Sugestao(f"Alimentador do {q.nome}: {texto}.", tuple(dict.fromkeys(x.id for x in sum(feitos, ()))),
                                alimentar=tuple((a.id, b.id) for a, b in feitos)))
    return out, motivos


def verificar(p, cat, ids=None) -> list:
    """Um resultado por ponto com carga, por quadro e por interruptor que não comanda nada; ``ids`` limita aos itens
    dados (um interruptor leva às luzes dele). As falhas vêm primeiro."""
    redes = _Redes(p, cat)
    comando = {i: c for c in p.comandos for i in c.luzes}
    out = [_conferir(redes, e, comando.get(e.id)) for e in p.elementos if el.tem_carga(cat, e)]
    out += _quadros(p, cat)
    usados = {i for c in p.comandos for i in c.interruptores}
    out += [Resultado(e.id, "", False, "Não comanda nenhuma luz.") for e in p.elementos
            if el.comanda(cat, e) and e.id not in usados]
    if ids is not None:
        alvo = set(ids) | {i for c in p.comandos if set(ids) & set(c.interruptores) for i in c.luzes}
        out = [r for r in out if r.ponto in alvo]
    return sorted(out, key=lambda r: (r.ok, el.ordem(r.circuito)))


def energizado(p, cat, chave, circuito) -> bool:
    redes = _Redes(p, cat)
    q = redes.quadro(circuito)
    return q is not None and redes.ligados(circuito, q.id, chave)


def _comandos_possiveis(p, cat, falhas) -> list:
    """Luz sem interruptor e interruptor sem luz no mesmo cômodo: um comando para todas as luzes."""
    sem_par = {r.ponto for r in falhas}
    comandadas = {i for c in p.comandos for i in c.luzes}
    out = []
    for v in p.pavimentos:
        salas, luzes, chaves = regras._comodos(p, v.id), {}, {}
        for e in p.elementos:
            if e.pav != v.id or e.id not in sem_par or e.id in comandadas:
                continue
            comodo = regras.comodo_de(salas, e)
            if comodo is None:
                continue
            if el.comanda(cat, e):
                chaves.setdefault(comodo, []).append(e)
            elif cat[e.tipo]["categoria"] == "Iluminação" and not el.marca(cat, e, "sem_comando"):
                luzes.setdefault((comodo, _circuito(e)), []).append(e)
        for (comodo, _), grupo in luzes.items():
            livres = chaves.get(comodo, [])
            cadeia = fiacao._cadeia(livres) or next(([s] for s in livres if fiacao._cadeia([s])), None)
            if cadeia:
                chaves[comodo] = [s for s in livres if s not in cadeia]
                a, b = tuple(e.id for e in grupo), tuple(s.id for s in cadeia)
                out.append(Sugestao(f"Comandar {', '.join(nome(cat, e) for e in grupo)} por "
                                    f"{', '.join(nome(cat, s) for s in cadeia)}, com os eletrodutos que faltarem.", a + b, (a, b), a + b))
    return out


def sugerir(p, cat, resultados) -> tuple:
    """([Sugestao], [por que o resto não tem sugestão]). Nada é mudado: as ligações são ensaiadas numa cópia."""
    falhas = [r for r in resultados if not r.ok]
    out = _comandos_possiveis(p, cat, falhas)
    cobertos = {i for s in out for i in s.itens}              # o comando sugerido já leva os eletrodutos deles
    ensaio = copy.deepcopy(p)
    alimentadores, avisos = _alimentacao_possivel(p, cat, falhas)
    out += alimentadores
    por_circuito: dict = {}
    for r in falhas:
        for i in set(r.faltam) - cobertos:
            por_circuito.setdefault(r.circuito, {})[i] = None
    for circuito, ids in sorted(por_circuito.items(), key=lambda x: el.ordem(x[0])):
        try:
            feito = automatico.completar(ensaio, cat, ids)
        except ErroOperacao as erro:
            return out, [*avisos, str(erro)]
        avisos += [a for a in feito["avisos"] if a not in avisos]
        if feito["eletrodutos"]:
            trechos = [ensaio.eletroduto(i) for i in feito["eletrodutos"]]
            texto = "; ".join(f"{nome(cat, p.elemento(d.origem))} até {nome(cat, p.elemento(d.destino))}"
                              for d in trechos)
            itens = tuple(dict.fromkeys(i for d in trechos for i in (d.origem, d.destino)))
            out.append(Sugestao(f"{circuito}: {len(trechos)} eletroduto(s). {texto}.", itens, ligar=tuple(ids)))
    return out, avisos


def aplicar(p, cat, sugestoes) -> None:
    for s in sugestoes:
        if s.comando:
            ed.vincular_comando(p, cat, [*s.comando[0], *s.comando[1]])
        for a, b in s.alimentar:
            ed.novo_eletroduto(p, cat, a, b)
    ids = [i for s in sugestoes for i in (*s.ligar, *(s.comando[0] + s.comando[1] if s.comando else ()))]
    if ids:
        automatico.completar(p, cat, ids)
