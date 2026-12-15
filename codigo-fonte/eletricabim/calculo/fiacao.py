# SPDX-License-Identifier: GPL-3.0-or-later
"""Fiação por eletroduto, continuidade até o quadro e ocupação.

Cada circuito usa só os eletrodutos dele. Os trechos antigos sem circuito (marcados) só entram quando os próprios
não ligam tudo, e então o circuito fica inválido.
Cada condutor percorre o menor caminho, pelos eletrodutos, entre os dois elementos que liga; num mesmo trecho,
o mesmo condutor conta uma vez. Fase, neutro e PE são um por circuito; retornos e paralelos, um por comando.
Ocupação máxima de 40 % e diâmetros: valores de REFERÊNCIA do plugin.
"""
from __future__ import annotations

import heapq
import math
from collections import Counter
from dataclasses import dataclass, field

from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from ..modelo import regras
from ..modelo import tracado
from .circuitos import Aviso

D_CABO = {1.5: 3.1, 2.5: 3.9, 4: 4.5, 6: 5.1, 10: 6.7, 16: 7.9, 25: 10.0, 35: 11.2, 50: 13.1, 70: 15.2, 95: 17.6}
D_UTIL = {16: 13.0, 20: 17.0, 25: 21.0, 32: 28.0, 40: 36.0, 50: 46.0}
OCUPACAO = 0.40
DIAMETRO_MINIMO = 20


@dataclass(frozen=True)
class Condutor:
    circuito: str
    funcao: str              # fase | neutro | PE | retorno | paralelo
    fase: str = ""           # A, B ou C quando é fase
    ref: str = ""            # distingue retornos e paralelos


@dataclass
class Caminho:
    dutos: list
    metros: float


@dataclass
class Continuidade:
    ligado: bool = True
    caminhos: dict = field(default_factory=dict)       # id do ponto -> Caminho até o quadro
    soltos: list = field(default_factory=list)


@dataclass
class Fiacao:
    por_duto: dict = field(default_factory=dict)       # id -> [Condutor]
    diametro: dict = field(default_factory=dict)
    secoes: dict = field(default_factory=dict)         # id -> [mm² de cada condutor, na ordem de por_duto]
    continuidade: dict = field(default_factory=dict)
    avisos: list = field(default_factory=list)
    alimentadores: dict = field(default_factory=dict)      # duto -> [(quadro, [funções], [seções])]


def _grafo(p, dutos):
    g = {}
    for d in dutos:
        if p.elemento(d.origem) is None or p.elemento(d.destino) is None:
            continue
        m = ed.comprimento(p, d)
        g.setdefault(d.origem, []).append((d.destino, m, d.id))
        g.setdefault(d.destino, []).append((d.origem, m, d.id))
    return g


def _arvore(g, origem):
    """Menores caminhos a partir de ``origem``: (distâncias, {nó: (anterior, eletroduto)})."""
    dist, pai, fila = {origem: 0.0}, {}, [(0.0, origem)]
    while fila:
        d, u = heapq.heappop(fila)
        if d > dist.get(u, math.inf):
            continue
        for v, m, duto in g.get(u, []):
            if d + m < dist.get(v, math.inf):
                dist[v], pai[v] = d + m, (u, duto)
                heapq.heappush(fila, (d + m, v))
    return dist, pai


def _caminho(g, origem, destino, arvores):
    """(ids dos eletrodutos, metros) do menor caminho, ou None."""
    if origem not in arvores:
        arvores[origem] = _arvore(g, origem)
    dist, pai = arvores[origem]
    if destino not in dist:
        return None
    seq, x = [], destino
    while x != origem:
        x, duto = pai[x]
        seq.append(duto)
    return list(reversed(seq)), dist[destino]


def _cadeia(chaves):
    """Interruptores na ordem da corrente; None se o comando estiver incompleto."""
    funcoes = [s.params.get("funcao", "Simples") for s in chaves]
    pontas = [s for s, f in zip(chaves, funcoes) if f != "Intermediário"]
    meio = [s for s, f in zip(chaves, funcoes) if f == "Intermediário"]
    if len(chaves) == 1 and funcoes[0] in ("Simples", "Dimmer"):
        return list(chaves)
    if len(pontas) == 2 and all(s.params.get("funcao") == "Paralelo" for s in pontas):
        return [pontas[0]] + meio + [pontas[1]]
    return None


def _quadros_lancados(p) -> dict:
    return {e.params.get("nome_qd", "").strip(): e for e in p.elementos if e.tipo == "quadro"}


def _necessarios(p, cat, nome) -> list:
    """Ids que o circuito precisa alcançar: os pontos dele e os interruptores das luzes dele."""
    pontos = [e.id for e in el.pontos_de(p, cat, nome)]
    chaves = [i for c in p.comandos if set(c.luzes) & set(pontos) for i in c.interruptores if p.elemento(i)]
    return pontos + chaves


def grafo_do_circuito(p, cat, nome):
    """(grafo, usa_antigo). Só os trechos do circuito; os marcados entram se os próprios não ligarem tudo."""
    proprios = [d for d in p.eletrodutos if d.tipo == "circuito" and d.circuito == nome]
    g = _grafo(p, proprios)
    c = el.circuito(p, nome)
    q = _quadros_lancados(p).get(c.quadro) if c else None
    if q is None:
        return g, False
    alvo = _necessarios(p, cat, nome)
    alcance = _arvore(g, q.id)[0]
    if all(i in alcance for i in alvo):
        return g, False
    marcados = {d.id: d for d in p.eletrodutos if d.tipo == "circuito" and not d.circuito}
    if not marcados:
        return g, False
    junto = _grafo(p, proprios + list(marcados.values()))
    arvores: dict = {}
    usa = any(caminho and set(caminho[0]) & set(marcados)
              for caminho in (_caminho(junto, q.id, i, arvores) for i in alvo))
    return junto, usa


def comprimentos_tracados(p, cat) -> dict:
    """{circuito: metros do quadro ao ponto mais distante pelo caminho da corrente}. Só circuitos com todos os
    pontos (e os interruptores deles) ligados ao quadro por eletrodutos."""
    if not p.eletrodutos:
        return {}
    quadros = _quadros_lancados(p)
    comando_da_luz = {i: c for c in p.comandos for i in c.luzes}
    out = {}
    for c in p.circuitos:
        q, pontos = quadros.get(c.quadro), el.pontos_de(p, cat, c.nome)
        if q is None or not pontos:
            continue
        maior = 0.0
        g, arvores = grafo_do_circuito(p, cat, c.nome)[0], {}
        for e in pontos:
            passos = [q.id]
            comando = comando_da_luz.get(e.id)
            if comando is not None and cat[e.tipo]["categoria"] == "Iluminação" and c.ligacao != "3F":
                cadeia = _cadeia([p.elemento(i) for i in comando.interruptores if p.elemento(i) is not None])
                passos += [s.id for s in cadeia or []]
            passos.append(e.id)
            trechos = [_caminho(g, a, b, arvores) for a, b in zip(passos, passos[1:])]
            if any(t is None for t in trechos):
                break
            maior = max(maior, sum(t[1] for t in trechos))
        else:
            out[c.nome] = maior
    return out


def diametro_para(secoes) -> int:
    """Menor eletroduto (mm, a partir do mínimo) com Σ áreas dos cabos ≤ 40 % da área útil."""
    area = sum(math.pi * (D_CABO.get(s, 4.0) / 2) ** 2 for s in secoes)
    for dn in ed.DIAMETROS:
        if dn >= DIAMETRO_MINIMO and area <= OCUPACAO * math.pi * (D_UTIL[dn] / 2) ** 2 + 1e-9:
            return dn
    return 0                                                                  # não cabe em nenhum


def _cabe(secoes, dn) -> bool:
    return sum(math.pi * (D_CABO.get(s, 4.0) / 2) ** 2 for s in secoes) <= OCUPACAO * math.pi * (D_UTIL[dn] / 2) ** 2


# controle sem fiação calculada -> o que ele comanda
_CONTROLES = {"interruptor_inteligente": None, "controle_ventilador": "ventilador_teto"}


def _controles_no_comodo(p, luz) -> set:
    """Os controles sem fiação calculada no mesmo cômodo que podem comandar este ponto (o próprio controle tem o
    aviso de que a fiação dele não é calculada)."""
    salas = regras._comodos(p, luz.pav)
    comodo = regras.comodo_de(salas, luz)
    return set() if comodo is None else {
        e.tipo for e in p.elementos if e.pav == luz.pav and e.tipo in _CONTROLES
        and _CONTROLES[e.tipo] in (None, luz.tipo) and regras.comodo_de(salas, e) == comodo}


def _motivos(p, cat, continuidade, avisar) -> None:
    """Por que cada ponto ficou sem ligação, com o item para clicar."""
    for comando in p.comandos:
        donos = sorted({str(p.elemento(i).params.get("circuito", "")).strip() for i in comando.luzes
                        if p.elemento(i) is not None} - {""}, key=el.ordem)
        if len(donos) > 1:
            avisar("comando-misto", "aviso", "projeto",
                   f"Comando com luzes de circuitos diferentes ({', '.join(donos)}): o lançamento automático não "
                   "traça os interruptores dele. Separe os comandos por circuito.",
                   tuple(comando.interruptores))
    quadros = _quadros_lancados(p)
    for c in p.circuitos:
        cont = continuidade.get(c.nome)
        for ident in cont.soltos if cont else ():
            e = p.elemento(ident)
            nome = cat[e.tipo]["nome"] if e.tipo in cat else e.tipo
            if c.quadro not in quadros:
                motivo = f"não há o quadro {c.quadro} lançado na planta."
            else:
                motivo = ("nenhum eletroduto do circuito chega até ele a partir do quadro. Use «Lançar automático» "
                          "ou ligue à mão; se continuar, não há caminho permitido pelas regras de ligação.")
            avisar("ponto-sem-ligacao", "aviso", c.nome, f"{nome} ({ident}): {motivo}", (ident,))


def _avisos_de_lancamento(p, cat, marcados, avisar) -> None:
    salas: dict = {}
    entradas_por_caixa: Counter = Counter()
    for d in p.eletrodutos:
        entradas_por_caixa.update((d.origem, d.destino))
        if d.id in marcados:
            # o projeto não guarda por que ficou sem circuito: a frase cobre os dois motivos
            avisar("trecho-marcado", "aviso", "projeto",
                   f"Eletroduto {d.id} sem circuito: é um trecho antigo com mais de um circuito, ou o circuito dele "
                   "foi removido. Dê um circuito a ele, ou lance de novo e apague-o se ficar sem uso.", (d.id,))
        elif d.tipo == "circuito":
            if d.pav not in salas:
                salas[d.pav] = regras._comodos(p, d.pav)
            for x in regras.problemas(p, cat, d, salas[d.pav]):
                avisar(x.codigo, "aviso", d.circuito, f"Eletroduto {d.id}: {x.texto}", (d.id,))
    for pav in p.pavimentos:
        for um, outro in tracado.cruzamentos(p, pav.id):
            avisar("cruzamento", "aviso", "projeto", f"Os eletrodutos {um} e {outro} se cruzam na laje.",
                   (um, outro))
    maximo = el.config(p).max_eletrodutos_caixa
    for ident, quantos in entradas_por_caixa.items():
        e = p.elemento(ident)
        if e is not None and e.tipo != "quadro" and quantos > maximo:
            nome = cat[e.tipo]["nome"] if e.tipo in cat else e.tipo
            avisar("caixa-cheia", "aviso", "projeto",
                   f"{nome} {ident}: {quantos} eletrodutos na mesma caixa (limite {maximo}, critério de projeto, "
                   "não é valor de norma).", (ident,))


def _dos_alimentadores(p, res_quadros) -> dict:
    """Os condutores de cada trecho de alimentador; só os que o cálculo dimensionou."""
    if not any(r.alimentador for r in res_quadros.values()):
        return {}
    from .entrada import ligacoes                          # ela importa este módulo
    out: dict = {}
    for nome, x in ligacoes(p, el.quadros_do_projeto(p)).items():
        r = res_quadros.get(nome)
        if r is None or r.alimentador is None:
            continue
        funcoes = ["fase"] * len(r.corrente_fase) + ["neutro", "PE"]
        secoes = [r.alimentador.secao] * (len(funcoes) - 1) + [r.alimentador.pe]
        for d in x.dutos:
            out.setdefault(d, []).append((nome, funcoes, secoes))
    return out


def secao_do(condutor, resultados) -> float:
    r = resultados.get(condutor.circuito)
    if r is None:
        return 2.5
    if condutor.funcao == "PE":
        return r.pe
    return r.secao


def calcular_fiacao(p, cat, resultados=None, quadros=None) -> Fiacao:
    """``resultados`` e ``quadros``: os dicionários do cálculo; calculados se não vierem."""
    return _calcular(p, cat, resultados, unico=False, res_quadros=quadros)


def calcular_fiacao_antiga(p, cat) -> Fiacao:
    """Como até a 0.2.0a3: todos os trechos numa rede só. Serve apenas para migrar projetos salvos."""
    return _calcular(p, cat, {}, unico=True)


def _calcular(p, cat, resultados, unico: bool, res_quadros=None) -> Fiacao:
    if resultados is None:
        from .do_projeto import entradas
        from .quadros import calcular
        quadros, circuitos, cfg, dem, _ = entradas(p, cat)
        res = calcular(quadros, circuitos, cfg, dem)
        resultados, res_quadros = res.circuitos, res.quadros
    out = Fiacao(alimentadores={} if unico else _dos_alimentadores(p, res_quadros or {}))
    fios: dict = {d.id: {} for d in p.eletrodutos}            # dict como conjunto ordenado
    quadros = _quadros_lancados(p)
    comando_da_luz = {i: c for c in p.comandos for i in c.luzes}

    def avisar(codigo, grav, local, texto, itens=()):
        out.avisos.append(Aviso(codigo, grav, local, texto, tuple(itens)))
    rede = _grafo(p, p.eletrodutos) if unico else None
    redes: dict = {}                                          # circuito -> (grafo, árvores já calculadas)

    def rede_de(nome):
        if nome not in redes:
            redes[nome] = (rede if unico else grafo_do_circuito(p, cat, nome)[0], {})
        return redes[nome]

    def passar(a, b, condutor) -> bool:
        g, arvores = rede_de(condutor.circuito)
        achado = _caminho(g, a, b, arvores)
        if achado is None:
            return False
        for duto in achado[0]:
            fios[duto][condutor] = None
            fios[duto][Condutor(condutor.circuito, "PE")] = None   # C13: todo trecho que leva o circuito leva o PE
        return True

    for c in sorted(p.circuitos, key=lambda c: el.ordem(c.nome)):
        pts = el.pontos_de(p, cat, c.nome)
        cont = Continuidade()
        out.continuidade[c.nome] = cont
        q = quadros.get(c.quadro)
        g, arvores = rede_de(c.nome)
        for e in pts:
            achado = _caminho(g, q.id, e.id, arvores) if q else None
            if achado is None:
                cont.soltos.append(e.id)
            else:
                cont.caminhos[e.id] = Caminho(achado[0], achado[1])
        cont.ligado = bool(pts) and not cont.soltos
        if p.eletrodutos and cont.soltos:
            avisar("sem-continuidade", "erro", c.nome,
                   f"INVÁLIDO: {len(cont.soltos)} ponto(s) sem caminho de eletrodutos até o quadro {c.quadro}.")
        if q is None:
            continue
        fases = [Condutor(c.nome, "fase", f) for f in c.fases]
        neutro = [] if c.ligacao == "F-F" else [Condutor(c.nome, "neutro")]
        pe = Condutor(c.nome, "PE")
        comandados: dict = {}
        for e in pts:
            if e.id in cont.soltos:
                continue
            passar(q.id, e.id, pe)
            comando = comando_da_luz.get(e.id)
            if cat[e.tipo]["categoria"] == "Iluminação" and comando is not None and c.ligacao != "3F":
                comandados.setdefault(comando.id, (comando, []))[1].append(e)
                continue
            if cat[e.tipo]["categoria"] == "Iluminação":
                if comando is not None:          # 3F: os retornos não são lançados, mas a caixa leva PE (C13)
                    chaves = [i for i in comando.interruptores if p.elemento(i) is not None]
                    if not all([passar(q.id, i, pe) for i in chaves]):
                        avisar("sem-continuidade", "erro", c.nome,
                               "INVÁLIDO: há interruptor sem caminho de eletrodutos até o quadro.")
                        cont.ligado = False
                # a de emergência é assim de propósito; e há controle no cômodo cuja fiação não é calculada
                if not el.marca(cat, e, "sem_comando"):
                    controles = _controles_no_comodo(p, e)
                    if not controles:
                        avisar("luz-sem-comando", "aviso", c.nome,
                               "Há ponto de luz sem comando: a fiação dele não passa por interruptor.")
                    elif controles == {"interruptor_inteligente"}:    # serve a qualquer luz: não dá para saber a qual
                        avisar("luz-no-inteligente", "aviso", c.nome,
                               "Há ponto de luz sem interruptor ligado num cômodo com interruptor inteligente: "
                               "confira se é ele que a comanda.")
            for x in fases + neutro:
                passar(q.id, e.id, x)
        for kid, (comando, luzes) in comandados.items():
            chaves = [p.elemento(i) for i in comando.interruptores if p.elemento(i) is not None]
            interrompida, outras = fases[0], fases[1:]
            for e in luzes:                                    # o que vai direto à lâmpada
                for x in neutro + outras:
                    passar(q.id, e.id, x)
            ok = True
            for s in chaves:                                   # PE em todas as caixas de interruptor
                ok = passar(q.id, s.id, pe) and ok
                if el.marca(cat, s, "neutro_no_comando"):      # sensor, fotocélula e minuteria se alimentam:
                    for x in neutro or outras:                 # sem neutro (fase-fase), pela outra fase
                        ok = passar(q.id, s.id, x) and ok
            if not ok:
                avisar("sem-continuidade", "erro", c.nome,
                       "INVÁLIDO: há interruptor sem caminho de eletrodutos até o quadro.")
                cont.ligado = False
                continue
            cadeia = _cadeia(chaves)
            if cadeia is None:
                avisar("comando-incompleto", "aviso", c.nome,
                       "Comando incompleto: use um interruptor simples, ou dois paralelos (com intermediários "
                       "entre eles). Os retornos deste comando não foram lançados.")
                continue
            passar(q.id, cadeia[0].id, interrompida)
            for k, (a, b) in enumerate(zip(cadeia, cadeia[1:])):
                for via in (1, 2):
                    passar(a.id, b.id, Condutor(c.nome, "paralelo", ref=f"{kid}-{k}-{via}"))
            for e in luzes:
                passar(cadeia[-1].id, e.id, Condutor(c.nome, "retorno", ref=kid))
    for c in p.comandos:
        for s in c.interruptores:
            e = p.elemento(s)
            if e is not None and not any(p.elemento(i) and p.elemento(i).params.get("circuito") for i in c.luzes):
                avisar("comando-sem-circuito", "aviso", "projeto", "Há comando cujas luzes não têm circuito.")
                break
    soltos_inter = [e for e in p.elementos if el.comanda(cat, e)
                    and not any(e.id in c.interruptores for c in p.comandos)]
    if soltos_inter:
        avisar("interruptor-sem-comando", "aviso", "projeto",
               f"{len(soltos_inter)} interruptor(es) sem ponto de luz comandado.")

    marcados = {d.id for d in p.eletrodutos if d.tipo == "circuito" and not d.circuito}
    longos: list = []
    for d in p.eletrodutos:
        if not unico:
            usados = {x.circuito for x in fios.get(d.id, {})}
            if d.id in marcados:
                for nome in sorted(usados, key=el.ordem):
                    avisar("trecho-antigo", "erro", nome,
                           f"INVÁLIDO: o circuito passa pelo eletroduto {d.id}, trecho antigo sem separação por "
                           "circuito. Lance os eletrodutos de novo.", (d.id,))
        if d.tipo != "circuito" and not unico:                  # alimentador e outras disciplinas
            out.por_duto[d.id] = []
            secoes = [s for _, _, g in out.alimentadores.get(d.id, []) for s in g]
            out.diametro[d.id] = d.diametro or (diametro_para(secoes) or max(ed.DIAMETROS) if secoes else ed.DIAMETROS[1])
            if secoes and not _cabe(secoes, out.diametro[d.id]):
                avisar("ocupacao", "aviso", "projeto", f"Eletroduto {d.id} (alimentador): ocupação acima de 40 % em "
                       f"{out.diametro[d.id]} mm. Aumente ou divida.", (d.id,))
            continue
        manual = d.fios is not None and (unico or d.id not in marcados or bool(fios[d.id]))
        if manual:
            contagem = Counter()
            lista = []
            for nome, funcao in d.fios:
                c = el.circuito(p, nome)
                contagem[(nome, funcao)] += 1
                fase = c.fases[(contagem[(nome, funcao)] - 1) % len(c.fases)] if c and funcao == "fase" else ""
                lista.append(Condutor(nome, funcao, fase, f"manual-{contagem[(nome, funcao)]}"))
            avisar("fiacao-manual", "aviso", "projeto", f"Eletroduto {d.id}: fiação corrigida à mão.")
        else:
            lista = list(fios.get(d.id, {}))
        out.por_duto[d.id] = lista
        for nome in dict.fromkeys(x.circuito for x in lista):          # C13
            if not any(x.circuito == nome and x.funcao == "PE" for x in lista):
                avisar("trecho-sem-pe", "erro", nome, f"INVÁLIDO: eletroduto {d.id} leva o circuito sem PE.")
        secoes = out.secoes[d.id] = [secao_do(x, resultados) for x in lista]
        necessario = diametro_para(secoes)
        out.diametro[d.id] = d.diametro or necessario or max(ed.DIAMETROS)
        if secoes and not _cabe(secoes, out.diametro[d.id]):
            avisar("ocupacao", "aviso", "projeto",
                   f"Eletroduto {d.id}: ocupação acima de 40 % em {out.diametro[d.id]} mm. Aumente ou divida.")
        if ed.comprimento_horizontal(p, d) > ed.TRECHO_MAXIMO + 0.01:
            longos.append(d.id)
    if longos:
        avisar("trecho-longo", "aviso", "projeto",
               f"{len(longos)} trecho(s) com mais de {ed.TRECHO_MAXIMO:g} m sem caixa de passagem: "
               f"{', '.join(longos)}.", tuple(longos))
    if not unico:
        _avisos_de_lancamento(p, cat, marcados, avisar)
        if p.eletrodutos:
            _motivos(p, cat, out.continuidade, avisar)
    out.avisos = list(dict.fromkeys(out.avisos))
    return out
