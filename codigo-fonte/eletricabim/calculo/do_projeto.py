# SPDX-License-Identifier: GPL-3.0-or-later
"""Monta as entradas do cálculo a partir do projeto e acrescenta os avisos de lançamento."""
from __future__ import annotations

import math

from shapely.geometry import Point, Polygon

from ..modelo import estrutura
from ..modelo import eletrico as el
from ..modelo import esquadrias
from ..modelo import geometria as geo
from .circuitos import Aviso, Circuito
from .quadros import calcular

FOLGA_ROTA = 1.2
COMPRIMENTO_MINIMO_ESTIMADO = 3.0
COMPRIMENTO_SEM_QUADRO = 15.0


def salas_dos_pontos(p, pontos) -> dict:
    """{id: ambiente do ponto ou None}. Elemento de parede é testado um pouco à frente dela."""
    salas, out = {}, {}
    for e in pontos:
        if e.pav not in salas:
            salas[e.pav] = [(Polygon(s.contorno), s) for s in
                            geo.ambientes(p.paredes_do(e.pav), [m for m in p.ambientes if m.pav == e.pav])]
        x, y = e.x, e.y
        if e.parede is not None:
            a = math.radians(e.angulo)
            x, y = x - math.sin(a) * 0.2, y + math.cos(a) * 0.2
        out[e.id] = next((sala for poli, sala in salas[e.pav] if poli.covers(Point(x, y))), None)
    return out


def _usos_dos_pontos(p, pontos) -> dict:
    return {i: s.uso if s else "seco" for i, s in salas_dos_pontos(p, pontos).items()}


def _posicao(p, e):
    return e.x, e.y, p.pavimento(e.pav).cota + float(e.params.get("altura", 0.0))


def _comprimento_estimado(p, pontos, qd_elemento) -> float:
    if qd_elemento is None or not pontos:
        return COMPRIMENTO_SEM_QUADRO
    origem = _posicao(p, qd_elemento)
    maior = max(sum(abs(a - b) for a, b in zip(_posicao(p, e), origem)) for e in pontos)
    return max(maior * FOLGA_ROTA, COMPRIMENTO_MINIMO_ESTIMADO)


def entradas(p, cat):
    """(quadros, circuitos, config, demanda, avisos de lançamento)."""
    from .entrada import quadros_para_calculo
    cfg, dem = el.config(p), el.demanda(p)
    avisos = []
    elementos_qd = {e.params.get("nome_qd", "").strip(): e for e in p.elementos if e.tipo == "quadro"}
    quadros = quadros_para_calculo(p)
    for q in quadros:
        if q.nome not in elementos_qd:
            avisos.append(Aviso("quadro-sem-elemento", "aviso", q.nome,
                                f"O quadro {q.nome} não está lançado na planta."))
    for interruptor, porta in esquadrias.interruptores_atras(p):
        avisos.append(Aviso("interruptor-atras-da-porta", "aviso", "projeto",
                            f"Interruptor {interruptor} fica atrás da folha da porta {porta} quando ela é aberta "
                            "(critério de projeto do programa, não é regra de norma).", (interruptor, porta)))
    sem_fiacao = tuple(e.id for e in p.elementos if el.marca(cat, e, "fiacao_nao_calculada"))
    if sem_fiacao:
        avisos.append(Aviso("fiacao-nao-calculada", "aviso", "projeto",
                            f"{len(sem_fiacao)} ponto(s) cuja fiação não é calculada pelo programa (pulsador, "
                            "campainha, interruptor inteligente ou controle de ventilador): projete a ligação à "
                            "parte.", sem_fiacao))
    todos = [e for e in p.elementos if el.tem_carga(cat, e)]
    usos = _usos_dos_pontos(p, todos)
    soltos = [e for e in todos if not e.params["circuito"].strip()]
    if soltos:
        avisos.append(Aviso("ponto-sem-circuito", "aviso", "projeto",
                            f"{len(soltos)} ponto(s) com carga sem circuito."))
    sem_fase = tuple(e.id for e in soltos if el.ligacao_do_ponto(p, e) == "F-F")
    if sem_fase and el.quadro_dos_novos(p).fases < 2:
        avisos.append(Aviso("ponto-sem-fase", "erro", "projeto",
                            f"{len(sem_fase)} ponto(s) de {cfg.v_ff} V sem circuito: o quadro "
                            f"{el.quadro_dos_novos(p).nome} só tem uma fase ({cfg.v_fn} V). Use um quadro bifásico ou "
                            "trifásico, ou mude a tensão do ponto.", sem_fase))
    nomes = {c.nome for c in p.circuitos}
    orfaos = sorted({e.params["circuito"].strip() for e in todos} - nomes - {""}, key=el.ordem)
    for nome in orfaos:
        avisos.append(Aviso("circuito-nao-cadastrado", "aviso", nome,
                            f"Há pontos no circuito {nome}, que não está cadastrado: use «Atribuir»."))
    from .fiacao import comprimentos_tracados
    tracados = comprimentos_tracados(p, cat)
    circuitos = []
    for d in sorted(p.circuitos, key=lambda c: el.ordem(c.nome)):
        pontos = el.pontos_de(p, cat, d.nome)
        if not pontos:
            avisos.append(Aviso("circuito-sem-pontos", "aviso", d.nome, "Circuito sem nenhum ponto."))
        esperada = cfg.v_fn if d.ligacao == "F-N" else cfg.v_ff
        erradas = [e for e in pontos if str(e.params.get("tensao", esperada)) != str(esperada)]
        if erradas:
            avisos.append(Aviso("tensao-incompativel", "aviso", d.nome,
                                f"{len(erradas)} ponto(s) com tensão diferente dos {esperada} V do circuito "
                                f"({d.ligacao} em {cfg.sistema} V). O cálculo usa {esperada} V. Troque a tensão do "
                                "ponto ou a ligação do circuito (nem toda tensão da lista existe neste sistema)."))
        pesados = tuple(e.id for e in pontos if el.pede_circuito_proprio(p, e, d.ligacao))
        if pesados and len(pontos) > 1:
            avisos.append(Aviso("carga-sem-circuito-proprio", "aviso", d.nome,
                                f"{len(pesados)} ponto(s) com mais de {el.CORRENTE_CIRCUITO_PROPRIO:g} A dividindo o "
                                "circuito com outros: cada um deve ter circuito próprio.", pesados))
        estimado = d.comprimento <= 0 and not tracados.get(d.nome)
        if d.comprimento > 0:                                   # o informado pelo projetista manda
            comprimento = d.comprimento
        elif estimado:
            comprimento = _comprimento_estimado(p, pontos, elementos_qd.get(d.quadro))
        else:
            comprimento = tracados[d.nome]
        circuitos.append(Circuito(
            d.nome, d.quadro, d.tipo, d.ligacao, d.fases,
            sum(float(e.params.get("potencia", 0)) for e in pontos), comprimento,
            usos=tuple(sorted({usos[e.id] for e in pontos})) or ("seco",), uso_declarado=d.uso_declarado,
            dr_pedido={"sim": True, "não": False}.get(d.dr), grupo_dr=d.grupo_dr,
            disjuntor_manual=d.disjuntor_manual or None, secao_manual=d.secao_manual or None,
            comprimento_estimado=estimado))
    return quadros, circuitos, cfg, dem, avisos


def calcular_projeto(p, cat):
    quadros, circuitos, cfg, dem, avisos = entradas(p, cat)
    avisos += [Aviso("pilar-sem-altura", "aviso", "projeto",
                     f"Pilar {x.nome}: a base está no pé-direito ou acima dele e ele não aparece em volume. Selecione-o "
                     "e digite a altura, ou baixe a base.", (x.id,)) for x in estrutura.sem_altura(p)]
    r = calcular(quadros, circuitos, cfg, dem)
    from . import entrada
    avisos += entrada.conferir(p, cat, quadros, r, cfg) + entrada.contar_posicoes(p, cat, quadros, circuitos, r)
    if p.eletrodutos:
        from .fiacao import calcular_fiacao
        f = calcular_fiacao(p, cat, r.circuitos, r.quadros)
        for a in f.avisos:
            c = r.circuitos.get(a.local)
            if c is not None:
                c.avisos.append(a)
                if a.gravidade == "erro":
                    c.valido = False
        for q in r.quadros.values():              # circuito inválido invalida o quadro e os de cima
            if any(not r.circuitos[c.nome].valido for c in circuitos if c.quadro == q.nome):
                q.valido = False
        avisos += f.avisos
    elif circuitos:
        avisos.append(Aviso("sem-eletrodutos", "aviso", "projeto",
                            "Não há eletrodutos lançados: continuidade e fiação não foram verificadas."))
    pais = {q.nome: q.pai for q in quadros}
    for nome in list(r.quadros):
        pai = pais.get(nome)
        while pai and not r.quadros[nome].valido:
            r.quadros[pai].valido = False
            pai = pais.get(pai)
    r.avisos = avisos + r.avisos
    return r
