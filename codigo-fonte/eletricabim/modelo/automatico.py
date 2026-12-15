# SPDX-License-Identifier: GPL-3.0-or-later
"""Lançamento automático: um circuito de cada vez, em árvore a partir do quadro, escolhendo entre várias curvas.

Cada circuito cresce pelo caminho de menor nota (comprimento + descidas + penalidade por cruzamento) até o ponto
que ainda falta, podendo passar por caixas de teto de outros circuitos. Depois, os circuitos que se cruzam são
refeitos e a troca só fica se a nota total do pavimento diminuir. Empates seguem a ordem dos ids.

Só eletrodutos são criados: nenhum ponto nem caixa. O que não couber nas peças lançadas vira aviso.
"""
from __future__ import annotations

import heapq
import math

from shapely.geometry import Point

from ..calculo.circuitos import ErroCalculo
from . import curvas
from . import eletrico as el
from . import eletrodutos as ed
from . import operacoes as op
from . import regras
from . import tracado
from . import vagas

SAIDAS_TESTADAS = 2         # saídas do quadro comparadas no traçado
SAIDAS_NA_REVISAO = 2
VIZINHAS = 5                # na laje, cada caixa de teto testa as outras caixas de teto mais próximas
VOLTAS = 3
VOLTAS_DE_AJUSTE = 2
ORCAMENTO_DA_REVISAO = 120  # cálculos de curva: limite por contagem, não por tempo, para o resultado se repetir


def _ordem(ident: str):
    return (len(ident), ident)


class _Pavimento:
    def __init__(self, p, cat, pav):
        self.p, self.cat, self.pav = p, cat, pav
        self.penalidade = el.config(p).penalidade_cruzamento
        self.teto = ed._teto_de(p, pav)
        self.salas = regras._comodos(p, pav)
        self.area = tracado.area_construida(p, pav)
        self.avisos: list = []
        self._papel: dict = {}
        self._comodo: dict = {}
        self._parede: dict = {}
        self._vizinhas: dict = {}
        self._elementos: dict = {}
        self.calculos = 0
        self.limite = el.config(p).max_eletrodutos_caixa
        self.sem_limite = False                      # só no último recurso, quando não cabe outra caixa
        self.donos_por_lancar: set = set()           # circuitos cujas luminárias ainda guardam vagas para eles
        self.malha = tracado.Malha()
        self.novos: list = []                       # ids postos na malha, na ordem
        self.notas: dict = {}                       # (u, v) -> (nota, curva, quantos «novos» já conferidos)
        for d in p.eletrodutos:
            self.na_malha(d)

    def esquecer(self) -> None:
        """Depois de retirar trechos: uma retirada pode melhorar notas, então nada do guardado vale."""
        self.novos, self.notas, self._elementos = [], {}, {}

    def ainda_vale(self, u, v, curva, ids) -> bool:
        if not ids:
            return True
        a, b = self.el(u), self.el(v)
        pa, pb = (a.x, a.y), (b.x, b.y)
        return not tracado.piora(self.malha, ids, tracado.amostras(pa, pb, curva), [pa, pb])

    # -- consultas -----------------------------------------------------------
    def el(self, ident):
        achado = self._elementos.get(ident)
        if achado is None:
            achado = self._elementos[ident] = self.p.elemento(ident)
        return achado

    def papel(self, ident) -> str:
        if ident not in self._papel:
            self._papel[ident] = regras.papel(self.p, self.cat, self.el(ident))
        return self._papel[ident]

    def comodo(self, ident):
        if ident not in self._comodo:
            self._comodo[ident] = regras.comodo_de(self.salas, self.el(ident))
        return self._comodo[ident]

    def pela_parede(self, u, v) -> bool:
        if (u, v) not in self._parede:
            self._parede[(u, v)] = regras.trecho_parede(self.p, self.cat, self.el(u), self.el(v),
                                                        self.salas) is not None
        return self._parede[(u, v)]

    def teto_em(self, comodo) -> bool:
        return any(e.pav == self.pav and e.tipo in self.cat and self.papel(e.id) == "passagem_teto"
                   and self.comodo(e.id) == comodo for e in self.p.elementos)

    def na_malha(self, d) -> None:
        if (d.pav != self.pav or d.via != "laje" or (d.tipo == "circuito" and not d.circuito)
                or self.p.elemento(d.origem) is None or self.p.elemento(d.destino) is None):
            return
        a, b = self.el(d.origem), self.el(d.destino)
        self.malha.por(d.id, ed.pontos_em_planta(self.p, d), [(a.x, a.y), (b.x, b.y)])
        self.novos.append(d.id)

    # -- vagas ----------------------------------------------------------------
    def vagas_em(self, ident, circuito: str, ocupadas) -> float:
        """Quantos eletrodutos ainda cabem na caixa de teto para este circuito."""
        if self.sem_limite or self.papel(ident) not in ("passagem_teto", "teto_proprio"):
            return math.inf
        livre = self.limite - ocupadas[ident]
        dono = str(self.el(ident).params.get("circuito", "")).strip()
        if dono and dono != circuito and dono in self.donos_por_lancar:
            livre -= 2                                  # a luminária precisa receber o circuito dela
        return livre

    def vizinhas_de_teto(self, ids) -> dict:
        """{caixa: caixas de teto que ela testa}. As mais próximas, mais a árvore mínima entre todas, para que
        nenhuma fique inalcançável por causa do corte."""
        chave = tuple(sorted(ids, key=_ordem))
        if chave not in self._vizinhas:
            onde = {i: (self.el(i).x, self.el(i).y) for i in chave}
            perto = {i: set(sorted((j for j in chave if j != i),
                                   key=lambda j: (round(math.dist(onde[i], onde[j]), 6), _ordem(j)))[:VIZINHAS])
                     for i in chave}
            for i in chave:                                  # simétrico
                for j in list(perto[i]):
                    perto[j].add(i)
            if chave:
                melhor = {j: (math.dist(onde[chave[0]], onde[j]), chave[0]) for j in chave[1:]}
                while melhor:
                    j = min(melhor, key=lambda k: (round(melhor[k][0], 6), _ordem(k)))
                    _, i = melhor.pop(j)
                    perto[i].add(j)
                    perto[j].add(i)
                    for k in melhor:
                        d = math.dist(onde[j], onde[k])
                        if d < melhor[k][0]:
                            melhor[k] = (d, j)
            self._vizinhas[chave] = perto
        return self._vizinhas[chave]

    # -- custo de uma ligação -------------------------------------------------
    def piso_da_nota(self, u, v) -> float:
        """Nunca maior que a nota real: corda mais descidas."""
        a, b = self.el(u), self.el(v)
        za, zb = ed.z_do_ponto(self.p, a), ed.z_do_ponto(self.p, b)
        descidas = abs(za - zb) if self.papel(u) in ("parede", "arandela") and self.papel(v) in (
            "parede", "arandela") else abs(self.teto - za) + abs(self.teto - zb)
        return math.dist((a.x, a.y), (b.x, b.y)) + descidas

    def avaliar(self, u, v, via):
        """(nota, curva) da melhor curva para a ligação."""
        a, b = self.el(u), self.el(v)
        pa, pb = (a.x, a.y), (b.x, b.y)
        za, zb = ed.z_do_ponto(self.p, a), ed.z_do_ponto(self.p, b)
        if via == "parede":
            curva = ed.curva_padrao(a, b, "parede")
            z = regras.cota_livre(self.p, a, b)
            plano = curvas.comprimento(pa, *curvas.controles(pa, pb, curva), pb) if math.dist(pa, pb) > 1e-9 else 0.0
            return plano + abs(z - za) + abs(z - zb), curva
        self.calculos += 1
        escolha = tracado.escolher_curva(pa, pb, self.malha, self.area, self.penalidade,
                                         abs(self.teto - za) + abs(self.teto - zb))
        return escolha.nota, escolha.curva


class _Circuito:
    def __init__(self, obra: _Pavimento, nome: str, quadro, alvo: list):
        self.obra, self.nome, self.q = obra, nome, quadro.id
        self.alvo = alvo                                    # ids que precisam ser ligados
        self.atualizar_nos()

    def atualizar_nos(self) -> None:
        obra = self.obra
        passagens = [e.id for e in obra.p.elementos if e.pav == obra.pav and e.tipo in obra.cat
                     and obra.papel(e.id) == "passagem_teto"]
        self.passagens = passagens
        self._usar(passagens)

    def _usar(self, passagens: list) -> None:
        self.nos = sorted(set(self.alvo) | set(passagens), key=_ordem)
        self.vizinhas = self.obra.vizinhas_de_teto(passagens)

    def sem_caminho_mesmo_sem_limite(self) -> int:
        """Quantos pontos ficariam sem ligação sem limite nenhum. Só segue as ligações permitidas, sem curvas."""
        obra = self.obra
        self._usar(self.passagens)
        ligados, soltos, tem_saida, usados = self._manuais()
        vistos, fila = set(ligados), sorted(ligados, key=_ordem)
        ocupadas = vagas.entradas(obra.p)
        obra.sem_limite = True
        while fila:
            u = fila.pop()
            for v in self.nos:
                if v not in vistos and self._via(u, v, tem_saida, None, usados, ocupadas):
                    novos = {v} | soltos.get(v, set())
                    fila += sorted(novos - vistos, key=_ordem)
                    vistos |= novos
        obra.sem_limite = False
        return sum(i not in vistos for i in self.alvo)

    def _fecharia_a_arvore(self, u, v, ligados, pendentes, ocupadas) -> bool:
        """Uma descida não pode gastar a última vaga que o circuito tem para chegar aos pontos que ainda faltam."""
        obra = self.obra
        if u == self.q or v not in pendentes or len(pendentes) == 1 or obra.papel(v) not in ("parede", "arandela"):
            return False
        if obra.papel(u) not in ("passagem_teto", "teto_proprio") or obra.vagas_em(u, self.nome, ocupadas) > 1:
            return False
        return not any(i != u and i != self.q and obra.papel(i) in ("passagem_teto", "teto_proprio")
                       and 1 <= obra.vagas_em(i, self.nome, ocupadas) < math.inf for i in ligados)

    def _usar_as_com_vaga(self, ligados, ocupadas) -> None:
        """As «vizinhas» são calculadas só entre as caixas que ainda aceitam trecho: uma cheia no meio não pode
        isolar as outras."""
        self._usar([i for i in self.passagens
                    if (self.obra.vagas_em(i, self.nome, ocupadas) >= 1 if i in ligados else self._cabe(i, ocupadas))])

    def _manuais(self):
        """(ligados ao quadro, {id: pedaço solto}, quadro já tem saída, ids que já têm eletroduto)."""
        vizinhos: dict = {}
        usados = set()
        for d in self.obra.p.eletrodutos:
            if d.tipo == "circuito" and d.circuito:      # trecho marcado não conta como ligação feita
                usados.update((d.origem, d.destino))
                if d.circuito == self.nome:
                    vizinhos.setdefault(d.origem, set()).add(d.destino)
                    vizinhos.setdefault(d.destino, set()).add(d.origem)

        def pedaco(inicio):
            visto, fila = {inicio}, [inicio]
            while fila:
                for v in vizinhos.get(fila.pop(), ()):
                    if v not in visto:
                        visto.add(v)
                        fila.append(v)
            return visto
        ligados = pedaco(self.q)
        soltos: dict = {}
        for ident in vizinhos:
            if ident not in ligados and ident not in soltos:
                grupo = pedaco(ident)
                soltos.update({i: grupo for i in grupo})
        return ligados, soltos, bool(vizinhos.get(self.q)), usados

    def _cabe(self, v, ocupadas) -> bool:
        """Chegar num ponto do circuito pede uma vaga; numa caixa que é só passagem, duas (entrar e sair)."""
        return self.obra.vagas_em(v, self.nome, ocupadas) >= (1 if v in self.alvo else 2)

    def _via(self, u, v, tem_saida, saida, usados, ocupadas):
        obra = self.obra
        ru, rv = obra.papel(u), obra.papel(v)
        if v == self.q or ru == "arandela" or (rv == "arandela" and v in usados):
            return None
        if (u != self.q and obra.vagas_em(u, self.nome, ocupadas) < 1) or not self._cabe(v, ocupadas):
            return None
        if u == self.q:
            return "laje" if not tem_saida and rv == "passagem_teto" and saida in (None, v) else None
        if ru in ("passagem_teto", "teto_proprio"):
            if rv == "passagem_teto":
                perto = self.vizinhas.get(u)
                return "laje" if perto is None or v in perto else None
            if v not in self.alvo:
                return None
            if rv == "teto_proprio" or (rv in ("parede", "arandela") and obra.comodo(u) == obra.comodo(v)):
                return "laje"
            return None
        if ru == "parede" and v in self.alvo and rv in ("parede", "arandela") and obra.pela_parede(u, v):
            return "parede"
        return None

    def _avaliar(self, u, v, via, guardadas, provisorios):
        """Nota de uma ligação contra os trechos já criados e os provisórios desta árvore. Trechos novos só pioram
        as outras curvas: o que foi calculado antes continua valendo se nenhum deles atingir a curva escolhida."""
        obra = self.obra
        if via == "parede":
            return obra.avaliar(u, v, via)
        achado = guardadas.get((u, v))
        if achado is not None:                              # calculada já com provisórios desta árvore
            nota, curva, vistos = achado
            if obra.ainda_vale(u, v, curva, provisorios[vistos:]):
                guardadas[(u, v)] = (nota, curva, len(provisorios))
                return nota, curva
        else:
            base = obra.notas.get((u, v))                   # calculada só com os trechos já criados
            if base is not None and obra.ainda_vale(u, v, base[1], obra.novos[base[2]:]):
                obra.notas[(u, v)] = (base[0], base[1], len(obra.novos))
                if obra.ainda_vale(u, v, base[1], provisorios):
                    guardadas[(u, v)] = (base[0], base[1], len(provisorios))
                    return base[0], base[1]
        nota, curva = obra.avaliar(u, v, via)
        guardadas[(u, v)] = (nota, curva, len(provisorios))
        if not provisorios:
            obra.notas[(u, v)] = (nota, curva, len(obra.novos))
        return nota, curva

    def _caminho(self, ligados, soltos, pendentes, tem_saida, saida, usados, guardadas, provisorios, ocupadas):
        """Arestas [(u, v, via, curva, nota)] do conjunto ligado até o ponto pendente mais barato, ou None."""
        obra = self.obra
        fila, melhor, pai, fechado = [], {}, {}, set(ligados)

        def abrir(u, custo):
            # as vagas que o próprio caminho até u já gasta também contam
            no_caminho, x = [], u
            while x in pai:
                no_caminho.append((pai[x][0], x))
                x = pai[x][0]
            gastas, nos_da_arvore = ocupadas, ligados
            if no_caminho:
                gastas = ocupadas.copy()
                for de, ate in no_caminho:
                    gastas.update(i for i in (de, ate) if i != self.q)
                nos_da_arvore = ligados | {ate for _, ate in no_caminho}
            for v in self.nos:
                if v in fechado:
                    continue
                via = self._via(u, v, tem_saida, saida, usados, gastas)
                if via is None:
                    continue
                visto = guardadas.get((u, v))               # nota já calculada só pode piorar: serve de piso
                if self._fecharia_a_arvore(u, v, nos_da_arvore, pendentes, gastas):
                    continue
                piso = custo + (obra.piso_da_nota(u, v) if visto is None else visto[0])
                if piso < melhor.get(v, math.inf):
                    heapq.heappush(fila, (round(piso, 6), _ordem(v), _ordem(u), 0, u, v, via, None, custo))
        for u in sorted(ligados, key=_ordem):
            if u == self.q or u in self.nos:
                abrir(u, 0.0)
        while fila:
            total, ov, ou, avaliada, u, v, via, extra, base = heapq.heappop(fila)
            if v in fechado:
                continue
            if not avaliada:
                nota, curva = self._avaliar(u, v, via, guardadas, provisorios)
                if base + nota < melhor.get(v, math.inf):
                    melhor[v] = base + nota
                    heapq.heappush(fila, (round(base + nota, 6), ov, ou, 1, u, v, via, (curva, nota), base))
                continue
            fechado.add(v)
            pai[v] = (u, via, *extra)
            if v in pendentes or v in soltos:
                trecho = []
                while v in pai:
                    u, via, curva, nota = pai[v]
                    trecho.append((u, v, via, curva, nota))
                    v = u
                return list(reversed(trecho))
            abrir(v, melhor[v])
        return None

    def crescer(self, saida=None):
        """(arestas, nota total, ids que ficaram sem caminho)."""
        obra = self.obra
        guardadas: dict = {}                                # (u, v) -> (nota, curva, nº de provisórios visto)
        ligados, soltos, tem_saida, usados = self._manuais()
        soltos = dict(soltos)
        ligados, usados = set(ligados), set(usados)
        pendentes = [i for i in self.alvo if i not in ligados]
        arestas, total, provisorios = [], 0.0, []
        ocupadas = vagas.entradas(obra.p)                   # eletrodutos criados mais os desta árvore
        self._usar_as_com_vaga(ligados, ocupadas)
        while pendentes:
            trecho = self._caminho(ligados, soltos, set(pendentes), tem_saida, saida, usados, guardadas,
                                   provisorios, ocupadas)
            if trecho is None:
                break
            for u, v, via, curva, nota in trecho:
                arestas.append((u, v, via, curva, nota))
                if u != self.q:
                    ocupadas[u] += 1
                ocupadas[v] += 1
                total += nota
                tem_saida = tem_saida or u == self.q
                usados.update((u, v))
                ligados.add(v)
                ligados |= soltos.get(v, set())
                if via == "laje":
                    a, b = obra.el(u), obra.el(v)
                    pa, pb = (a.x, a.y), (b.x, b.y)
                    chave = f"?{len(provisorios)}"
                    obra.malha.por(chave, curvas.amostrar(pa, *curvas.controles(pa, pb, curva), pb), [pa, pb])
                    provisorios.append(chave)
            pendentes = [i for i in pendentes if i not in ligados]
            self._usar_as_com_vaga(ligados, ocupadas)       # a árvore pode ter enchido uma caixa que ligava outras
        for chave in provisorios:
            obra.malha.tirar(chave)
        return arestas, total, pendentes

    def melhor_arvore(self, quantas: int = SAIDAS_TESTADAS):
        _, _, tem_saida, _ = self._manuais()
        if tem_saida:
            return self.crescer()
        ocupadas = vagas.entradas(self.obra.p)
        saidas = [v for v in self.nos if self.obra.papel(v) == "passagem_teto" and self._cabe(v, ocupadas)]
        saidas.sort(key=lambda v: (round(self.obra.piso_da_nota(self.q, v), 6), _ordem(v)))
        tentativas = [(len(r[2]), round(r[1], 6), k, r) for k, r in
                      enumerate(self.crescer(s) for s in saidas[:quantas])]
        return min(tentativas)[3] if tentativas else ([], 0.0, list(self.alvo))

    def lancar(self, arestas) -> None:
        """Cria os eletrodutos da árvore, cada um inteiro: um trecho longo é avisado, não dividido."""
        obra = self.obra
        for u, v, via, curva, _ in arestas:
            try:
                d = ed.novo_eletroduto(obra.p, obra.cat, u, v, self.nome, via, curva, automatico=True,
                                       salas=obra.salas)
            except op.ErroOperacao as erro:
                obra.avisos.append(f"{self.nome}: um trecho não pôde ser criado. {erro}")
                continue
            obra.na_malha(d)


def _alvos(p, cat, avisos) -> dict:
    """{circuito: [ids que ele precisa alcançar]} — os pontos dele e os interruptores das luzes dele."""
    alvos = {c.nome: [e.id for e in el.pontos_de(p, cat, c.nome)] for c in p.circuitos}
    for comando in p.comandos:
        donos = sorted({str(p.elemento(i).params.get("circuito", "")).strip() for i in comando.luzes
                        if p.elemento(i) is not None} - {""}, key=el.ordem)
        if len(donos) > 1:
            avisos.append(f"Há um comando com luzes de circuitos diferentes ({', '.join(donos)}): os interruptores "
                          "dele não foram traçados.")
        elif donos and donos[0] in alvos:
            alvos[donos[0]] += [i for i in comando.interruptores
                                if p.elemento(i) is not None and i not in alvos[donos[0]]]
    return alvos


def _nota_do_pavimento(obra: _Pavimento) -> float:
    metros = sum(ed.comprimento(obra.p, d) for d in obra.p.eletrodutos if d.pav == obra.pav and d.automatico)
    return metros + obra.penalidade * len(tracado.cruzamentos(obra.p, obra.pav))


def _ajustar_curvas(obra: _Pavimento) -> None:
    """Quando cada curva foi escolhida, as seguintes não existiam. Aqui os trechos automáticos que se cruzam
    escolhem de novo, vendo todos; a troca só fica se a nota do trecho melhorar. Barato: não muda ligações."""
    p = obra.p
    for _ in range(VOLTAS_DE_AJUSTE):
        cruzados = {i for par in tracado.cruzamentos(p, obra.pav) for i in par}
        mudou = False
        for d in [x for x in p.eletrodutos if x.id in cruzados and x.automatico]:
            a, b = obra.el(d.origem), obra.el(d.destino)
            pa, pb = (a.x, a.y), (b.x, b.y)
            obra.malha.tirar(d.id)
            atual = (ed.comprimento_horizontal(p, d) + obra.penalidade * tracado.quantos_cruza(
                obra.malha, ed.pontos_em_planta(p, d), [pa, pb]))
            escolha = tracado.escolher_curva(pa, pb, obra.malha, obra.area, obra.penalidade)
            if escolha.nota < atual - 1e-6:
                antiga, d.curva = d.curva, escolha.curva
                novo = ed.comprimento_horizontal(p, d)         # não trocar para passar (mais) dos 15 m
                d.curva, depois = antiga, d.curva
                velho = ed.comprimento_horizontal(p, d)
                d.curva = depois
                if novo > ed.TRECHO_MAXIMO + 1e-6 and novo > velho + 1e-6:
                    d.curva = antiga
                else:
                    mudou = True
            obra.na_malha(d)
        obra.esquecer()
        if not mudou:
            break


def _revisar(obra: _Pavimento, circuitos: list) -> bool:
    """Devolve True se algum circuito foi trocado."""
    trocou = False
    p = obra.p
    limite = obra.calculos + ORCAMENTO_DA_REVISAO
    for _ in range(VOLTAS):
        cruzados = {i for par in tracado.cruzamentos(p, obra.pav) for i in par}
        nomes = {d.circuito for d in p.eletrodutos if d.id in cruzados and d.automatico}
        melhorou = False
        for c in circuitos:
            if c.nome not in nomes or obra.calculos >= limite:
                continue
            antes = _nota_do_pavimento(obra)
            guardados = (list(p.eletrodutos), list(p.elementos), p.proximo_id, len(obra.avisos))
            seus = [d for d in p.eletrodutos if d.automatico and d.circuito == c.nome and d.pav == obra.pav]
            p.eletrodutos = [d for d in p.eletrodutos if d not in seus]
            for d in seus:
                obra.malha.tirar(d.id)
            obra.esquecer()
            arestas, _, sobra = c.melhor_arvore(SAIDAS_NA_REVISAO)
            c.lancar(arestas)
            if not sobra and len(obra.avisos) == guardados[3] and _nota_do_pavimento(obra) < antes - 1e-6:
                melhorou = trocou = True
                continue
            for d in p.eletrodutos:
                if d not in guardados[0]:
                    obra.malha.tirar(d.id)
            p.eletrodutos, p.elementos, p.proximo_id = guardados[0], guardados[1], guardados[2]
            del obra.avisos[guardados[3]:]
            for d in seus:
                obra.na_malha(d)
            obra.esquecer()
        if not melhorou:
            break
    return trocou


def _arvore(circuito):
    """(arestas, pontos sem caminho, a falta é culpa do limite): primeiro respeitando o limite por caixa."""
    arestas, _, sobra = circuito.melhor_arvore()
    if not sobra:
        return arestas, sobra, False
    # o que não se liga nem sem limite tem outro motivo
    return arestas, sobra, len(sobra) > circuito.sem_caminho_mesmo_sem_limite()


# -- os avisos: dizem onde, e só informam -------------------------------------------

def _nome_do_ponto(obra, e) -> str:
    return obra.cat[e.tipo]["nome"] if e.tipo in obra.cat else e.tipo


def _no_comodo(obra, comodo) -> str:
    if comodo is None:
        return "fora dos cômodos"
    nome = next((m.nome for m in obra.p.ambientes if m.pav == obra.pav and m.nome
                 and obra.salas[comodo].covers(Point(m.x, m.y))), "")
    return f"no cômodo «{nome}»" if nome else "no cômodo sem nome"


def sem_caminho(obra, circuito: str, sobra: list) -> list:
    """Uma frase por cômodo com os pontos do circuito que ficaram sem ligação."""
    grupos: dict = {}
    for ident in sorted(sobra, key=_ordem):
        grupos.setdefault(obra.comodo(ident), []).append(ident)
    algum_teto = any(e.pav == obra.pav and e.tipo in obra.cat and obra.papel(e.id) == "passagem_teto"
                     for e in obra.p.elementos)
    saida = []
    for comodo, ids in grupos.items():
        pontos = ", ".join(f"{_nome_do_ponto(obra, obra.el(i))} ({i})" for i in ids)
        if obra.teto_em(comodo):
            fazer = "Ligue à mão."
        elif comodo is None:
            fazer = "Lance uma caixa de teto perto deles, ou ligue à mão."
        else:
            fazer = "Lance um ponto de luz ou uma caixa de teto no cômodo, ou ligue à mão."
        if not algum_teto:
            fazer += " O quadro só sai para um ponto de luz ou uma caixa de teto."
        saida.append(f"{circuito}: sem caminho a partir do quadro {_no_comodo(obra, comodo)}: {pontos}. {fazer}")
    return saida


def _caixas_cheias(obra) -> list:
    conta = vagas.entradas(obra.p)
    usadas = {i for d in obra.p.eletrodutos if d.pav == obra.pav for i in (d.origem, d.destino)}
    return [f"{_nome_do_ponto(obra, obra.el(i))} ({i}), {_no_comodo(obra, obra.comodo(i))}: {conta[i]} eletrodutos, "
            f"acima do limite de {obra.limite}. Use «Dividir caixa» para dizer onde entra uma caixa nova e o que "
            "passa para ela."
            for i in sorted(usadas, key=_ordem)
            if obra.papel(i) in ("passagem_teto", "teto_proprio") and conta[i] > obra.limite]


def _trechos_longos(obra) -> list:
    saida = []
    for d in obra.p.eletrodutos:
        if d.automatico and d.pav == obra.pav:
            metros = ed.comprimento_horizontal(obra.p, d)
            if metros > ed.TRECHO_MAXIMO + 0.01:
                quem = f"{d.circuito}: eletroduto" if d.circuito else "Eletroduto"
                saida.append(f"{quem} {d.id} tem {metros:.1f}".replace(".", ",")
                             + f" m em planta, mais de {ed.TRECHO_MAXIMO:g} m sem caixa de passagem.")
    return saida


def completar(p, cat, ids) -> dict:
    """Liga só o que falta para ``ids`` (pontos e interruptores), pelas mesmas regras e sem refazer nada do que já
    existe. Devolve {"eletrodutos": [ids criados], "avisos": [por que sobrou alguém]}."""
    try:
        el.config(p)
    except ErroCalculo as erro:
        raise op.ErroOperacao(str(erro)) from erro
    antes, avisos, ids = {d.id for d in p.eletrodutos}, [], set(ids)
    for nome, alvo in _alvos(p, cat, []).items():
        circ = el.circuito(p, nome)
        for v in p.pavimentos:
            aqui = [i for i in alvo if p.elemento(i).pav == v.id and ed._caixa_valida(cat, p.elemento(i))]
            if not ids & set(aqui):
                continue
            quadro = next((e for e in p.elementos if e.tipo == "quadro" and e.pav == v.id
                           and e.params.get("nome_qd", "").strip() == circ.quadro), None)
            if quadro is None:
                avisos.append(f"{v.nome}: não há o quadro {circ.quadro} lançado neste pavimento.")
                continue
            obra = _Pavimento(p, cat, v.id)
            c = _Circuito(obra, nome, quadro, aqui)
            ligados = c._manuais()[0]
            if not (ids & set(aqui)) - ligados:
                continue
            c.alvo = [i for i in aqui if i in ids or i in ligados]       # os já ligados servem de passagem
            c.atualizar_nos()
            arestas, sobra, apertado = _arvore(c)
            c.lancar(arestas)
            if apertado:                                # como no lançamento: liga acima do limite da caixa e avisa
                obra.sem_limite = True
                arestas, _, sobra = c.melhor_arvore()
                c.lancar(arestas)
                obra.sem_limite = False
            novas = {i for d in p.eletrodutos if d.id not in antes for i in (d.origem, d.destino)}
            avisos += obra.avisos + sem_caminho(obra, nome, sobra)
            avisos += [a for a in _caixas_cheias(obra) if any(f"({i})" in a for i in novas) and a not in avisos]
    return {"eletrodutos": [d.id for d in p.eletrodutos if d.id not in antes], "avisos": avisos}


def lancar_automatico(p, cat) -> dict:
    """Refaz os eletrodutos automáticos. Os manuais ficam e contam como ligação já feita do circuito deles."""
    try:
        el.config(p)
    except ErroCalculo as erro:                              # por exemplo, limite por caixa fora de 4 a 16
        raise op.ErroOperacao(str(erro)) from erro
    ed.apagar_automaticos(p)
    avisos: list = []
    alvos = _alvos(p, cat, avisos)
    sem_quadro = set()
    for v in p.pavimentos:
        obra = _Pavimento(p, cat, v.id)
        trabalhos = []
        for c in sorted(p.circuitos, key=lambda c: el.ordem(c.nome)):
            aqui = sorted((i for i in alvos.get(c.nome, []) if p.elemento(i).pav == v.id
                           and ed._caixa_valida(cat, p.elemento(i))), key=_ordem)
            if not aqui:
                continue
            quadro = next((e for e in p.elementos if e.tipo == "quadro" and e.pav == v.id
                           and e.params.get("nome_qd", "").strip() == c.quadro), None)
            if quadro is None:
                if (v.id, c.quadro) not in sem_quadro:
                    sem_quadro.add((v.id, c.quadro))
                    avisos.append(f"{v.nome}: não há o quadro {c.quadro} lançado neste pavimento.")
                continue
            trabalhos.append((c.nome, quadro, aqui))
        if not trabalhos:
            continue
        circuitos = [_Circuito(obra, nome, quadro, aqui) for nome, quadro, aqui in trabalhos]
        obra.donos_por_lancar = {c.nome for c in circuitos}
        for c in circuitos:
            obra.donos_por_lancar.discard(c.nome)
            arestas, sobra, apertado = _arvore(c)
            c.lancar(arestas)
            if apertado:                                    # último recurso: ligar todos, mesmo acima do limite
                obra.sem_limite = True
                arestas, _, sobra = c.melhor_arvore()
                c.lancar(arestas)
                obra.sem_limite = False
            obra.avisos += sem_caminho(obra, c.nome, sobra)
        _ajustar_curvas(obra)
        if _revisar(obra, circuitos):
            _ajustar_curvas(obra)
        obra.avisos += _caixas_cheias(obra) + _trechos_longos(obra)     # conferência sempre
        onde = f"{v.nome}: " if len(p.pavimentos) > 1 else ""
        avisos += [onde + x for x in obra.avisos]
    usados = {x for d in p.eletrodutos for x in (d.origem, d.destino)}
    p.elementos = [e for e in p.elementos if not (e.automatico and e.id not in usados)]
    return {"eletrodutos": sum(d.automatico for d in p.eletrodutos), "avisos": avisos}
