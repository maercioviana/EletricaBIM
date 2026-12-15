# SPDX-License-Identifier: GPL-3.0-or-later
"""Do padrão de entrada aos quadros: quem alimenta cada quadro, por onde, com que proteção, e o espaço no quadro.

O disjuntor do padrão protege o alimentador do quadro principal: é com ele que o alimentador tem de coordenar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from . import demanda_light, fiacao
from .circuitos import Aviso, ErroCalculo
from .quadros import Quadro
from .tabelas import TABELAS

TIPOS_DE_ENTRADA = ("padrao_entrada", "medidor")       # na ordem de preferência: o padrão tem todos os dados
FOLGA_ROTA = 1.2
COMPRIMENTO_SEM_POSICAO = 15.0
NOMES_DAS_FASES = {1: "monofásico", 2: "bifásico", 3: "trifásico"}


@dataclass(frozen=True)
class Entrada:
    """O que está escrito no padrão (ou na caixa de medição) que alimenta um quadro; 0 = o ponto não tem o dado."""
    id: str
    nome: str
    fases: int
    tensao: int
    disjuntor: float
    condutor: float
    terra: float
    demanda_kva: float
    ligada: bool                     # há eletroduto até o quadro


@dataclass(frozen=True)
class Ligacao:
    origem: object = None            # elemento de entrada, ou o do quadro de cima
    metros: float = 0.0
    dutos: tuple = ()                # () = sem caminho desenhado


def _numero(e, chave) -> float:
    try:
        v = float(e.params.get(chave) or 0)
    except (TypeError, ValueError):
        return 0.0
    return v if math.isfinite(v) and v > 0 else 0.0


def nome_do_quadro(e) -> str:
    return str(e.params.get("nome_qd", "")).strip() if e.tipo == "quadro" else ""


def entradas_da_planta(p) -> list:
    """Os padrões; se não houver nenhum, as caixas de medição."""
    for tipo in TIPOS_DE_ENTRADA:
        achados = [e for e in p.elementos if e.tipo == tipo]
        if achados:
            return achados
    return []


def ligacoes(p, dados) -> dict:
    """{quadro: Ligacao} pelos eletrodutos de alimentação. O caminho não atravessa um terceiro quadro: lá dentro a
    proteção é outra."""
    por_nome: dict = {}
    for e in p.elementos:
        if nome_do_quadro(e):
            por_nome.setdefault(nome_do_quadro(e), []).append(e)
    dutos = [d for d in p.eletrodutos if d.tipo == "alimentador"]
    na_planta = entradas_da_planta(p)
    out = {}
    for q in dados:
        meus, de_cima = por_nome.get(q.nome, []), por_nome.get(q.pai, []) if q.pai else []
        grupos = [de_cima] if q.pai else [[e for e in p.elementos if e.tipo == t] for t in TIPOS_DE_ENTRADA]
        permitidos = {e.id for e in meus + de_cima} | {e.id for e in p.elementos if e.tipo != "quadro"}
        g = fiacao._grafo(p, [d for d in dutos if d.origem in permitidos and d.destino in permitidos])
        achado, arvores = None, {}
        for grupo in grupos:
            caminhos = [(c, o) for o in grupo for m in meus for c in [fiacao._caminho(g, o.id, m.id, arvores)] if c]
            if caminhos:
                (trechos, metros), origem = min(caminhos, key=lambda x: x[0][1])
                achado = Ligacao(origem, metros, tuple(trechos))
                break
        if achado is None and q.pai:
            achado = Ligacao(next(iter(de_cima), None))
        elif achado is None:                         # várias entradas sem ligação: não dá para saber qual é a dele
            achado = Ligacao(na_planta[0] if len(na_planta) == 1 else None)
        out[q.nome] = achado
    return out


def _estimado(p, a, b) -> float:
    """Em linha quebrada, com folga, quando não há eletroduto desenhado."""
    if a is None or b is None:
        return COMPRIMENTO_SEM_POSICAO
    reta = abs(a.x - b.x) + abs(a.y - b.y) + abs(ed.z_do_ponto(p, a) - ed.z_do_ponto(p, b))
    return max(reta * FOLGA_ROTA, 1.0)


def quadros_para_calculo(p) -> list:
    """O comprimento digitado manda; sem ele, vale o do eletroduto desenhado. O quadro alimentado por outro e sem
    nenhum dos dois recebe uma estimativa, para o projeto inteiro não ficar sem cálculo."""
    dados = el.quadros_do_projeto(p)
    achadas = ligacoes(p, dados)
    out = []
    for q in dados:
        x = achadas[q.nome]
        metros, origem = q.comprimento, "informado"
        if metros <= 0 and x.dutos:
            metros, origem = max(x.metros, 0.01), "traçado"
        elif metros <= 0 and q.pai:
            meu = next((e for e in p.elementos if nome_do_quadro(e) == q.nome), None)
            metros, origem = _estimado(p, x.origem, meu), "estimado"
        protecao = _numero(x.origem, "disjuntor_geral") if x.origem is not None and not q.pai else 0.0
        out.append(Quadro(q.nome, q.fases, q.pai or None, metros, q.idr_geral, q.secao_manual or None, origem,
                          (int(protecao) if protecao == int(protecao) else protecao) or None))
    return out


def _n(v, casas=1) -> str:
    return f"{v:.{casas}f}".replace(".", ",").removesuffix("," + "0" * casas)


def conferir(p, cat, quadros, r, cfg) -> list:
    """Avisos da entrada e dos alimentadores. Preenche ``entrada`` nos resultados e invalida o quadro que não pode
    ser ligado como está."""
    if not p.circuitos:
        return []
    avisos, achadas = [], ligacoes(p, el.quadros_do_projeto(p))
    ids_do = {q.nome: tuple(e.id for e in p.elementos if nome_do_quadro(e) == q.nome) for q in quadros}

    def avisar(codigo, gravidade, local, texto, itens=()):
        avisos.append(Aviso(codigo, gravidade, local, texto, tuple(itens)))
        if gravidade == "erro":
            r.quadros[local].valido = False
    for q in quadros:
        simbolos = [p.elemento(i) for i in ids_do[q.nome]]
        outras = {el.FASES_DO_QUADRO.get(x.params.get("fases"), q.fases) for x in simbolos} - {q.fases}
        if outras:
            avisar("quadro-fases-diferentes", "aviso", q.nome,
                   f"O quadro {q.nome} está na planta com {max(outras)} fase(s) e no cálculo com {q.fases}. Escolha as "
                   "fases de novo em «Quadro».", ids_do[q.nome])
        if len({x.pav for x in simbolos}) < len(simbolos):
            avisar("quadro-repetido", "aviso", q.nome, f"Há mais de um quadro chamado {q.nome} no mesmo pavimento: dê a "
                   "cada um a sua identificação.", ids_do[q.nome])
        if q.pai is not None:
            _do_filho(p, q, achadas[q.nome], ids_do, avisar)
    if not entradas_da_planta(p):
        avisar("entrada-ausente", "aviso", "projeto", "Não há padrão de entrada nem caixa de medição na planta: a "
               "ligação do quadro à rede não foi conferida.")
        return avisos
    por_entrada: dict = {}                                      # id -> (Entrada, itens, quadro, {fase: A})
    for q in quadros:
        if q.pai is not None:
            continue
        x = achadas[q.nome]
        e = x.origem
        if e is None:
            avisar("entrada-sem-ligacao", "aviso", q.nome, f"O quadro {q.nome} não está ligado a nenhuma das entradas "
                   "da planta: lance o eletroduto do alimentador.", ids_do[q.nome])
            continue
        d = r.quadros[q.nome].entrada = Entrada(
            e.id, cat[e.tipo]["nome"] if e.tipo in cat else e.tipo, el.FASES_DO_QUADRO.get(e.params.get("fases"), q.fases),
            int(_numero(e, "tensao")), _numero(e, "disjuntor_geral"), _numero(e, "condutor"), _numero(e, "terra"),
            _numero(e, "demanda_kva"), bool(x.dutos))
        itens = (e.id, *ids_do[q.nome])
        if not d.ligada:
            vizinho = next(iter(_vizinhos(p, q.nome)), None)
            if vizinho:
                avisar("quadro-sem-pai", "aviso", q.nome, f"O {q.nome} está ligado ao {vizinho} na planta, mas no "
                       f"cálculo sai direto da entrada, e a carga de um não soma no outro. Se o {vizinho} o alimenta, "
                       "informe em «Quadro», «Alimentado por».", ids_do[q.nome])
            else:
                avisar("entrada-sem-ligacao", "aviso", q.nome, f"Não há eletroduto entre {d.nome} ({e.id}) e o quadro "
                       f"{q.nome}. Use «Verificar caminho» para ligar.", itens)
        if d.fases < q.fases:
            avisar("entrada-fases", "erro", q.nome, f"INVÁLIDO: o fornecimento na entrada é {NOMES_DAS_FASES[d.fases]} e "
                   f"o quadro {q.nome} é {NOMES_DAS_FASES[q.fases]}: falta fase para alimentá-lo.", itens)
        elif d.fases > q.fases:
            avisar("entrada-fases", "aviso", q.nome, f"O fornecimento na entrada é {NOMES_DAS_FASES[d.fases]} e o quadro "
                   f"{q.nome} é {NOMES_DAS_FASES[q.fases]}: sobra fase sem uso nele.", itens)
        certa = cfg.v_fn if d.fases == 1 else cfg.v_ff
        if d.tensao and d.tensao != certa:
            avisar("entrada-tensao", "erro", q.nome, f"INVÁLIDO: a entrada está com {d.tensao} V e, no sistema "
                   f"{cfg.sistema} V, o fornecimento {NOMES_DAS_FASES[d.fases]} é de {certa} V. Corrija a tensão da "
                   "entrada ou o sistema em «Parâmetros».", itens)
        soma = por_entrada.setdefault(e.id, (d, itens, q.nome, {}))[3]
        for f, i in r.quadros[q.nome].corrente_fase.items():
            soma[f] = soma.get(f, 0.0) + i
    for d, itens, nome, soma in por_entrada.values():
        _protecao(p, cat, cfg, d, itens, nome, max(soma.values(), default=0.0), avisar)
    return avisos


def _protecao(p, cat, cfg, d, itens, quadro, ib, avisar) -> None:
    """O disjuntor da entrada diante da corrente, do condutor dela e da demanda."""
    if not d.disjuntor:
        avisar("entrada-disjuntor", "aviso", quadro, "A entrada está sem o disjuntor geral.", itens)
        return
    if ib > d.disjuntor + 1e-9:
        avisar("entrada-disjuntor", "erro", quadro, f"INVÁLIDO: a corrente de demanda é de {_n(ib)} A por fase e o "
               f"disjuntor da entrada é de {_n(d.disjuntor)} A.", itens)
    menores = [s for s in TABELAS.secoes if s <= d.condutor + 1e-9]
    if menores and d.condutor <= TABELAS.secoes[-1]:         # acima da tabela não há com o que comparar
        iz = (TABELAS.ampacidade(cfg.metodo, cfg.isolacao, 3 if d.fases > 1 else 2, menores[-1])
              * TABELAS.fator_temperatura(cfg.temperatura, cfg.isolacao))
        if d.disjuntor > iz + 1e-9:
            avisar("entrada-condutor", "aviso", quadro, f"O condutor da entrada ({_n(d.condutor)} mm², {_n(iz)} A pelo "
                   f"método {cfg.metodo}) não coordena com o disjuntor de {_n(d.disjuntor)} A. Confira na tabela da "
                   "concessionária.", itens)
    if d.terra and d.condutor and d.terra < TABELAS.secao_pe(d.condutor) - 1e-9:
        avisar("entrada-terra", "aviso", quadro, f"O condutor de terra da entrada ({_n(d.terra)} mm²) é menor que os "
               f"{_n(TABELAS.secao_pe(d.condutor))} mm² que correspondem a fases de {_n(d.condutor)} mm².", itens)
    kva, fonte = d.demanda_kva, "escrita na entrada"
    if p.demanda.get("light"):
        try:
            calculada = demanda_light.do_projeto(p, cat).demanda
        except ErroCalculo:                                  # a janela de demanda mostra o motivo
            calculada = 0.0
        if calculada > kva:
            kva, fonte = calculada, "calculada pela Light"
    suporta = d.disjuntor * cfg.v_fn * d.fases / 1000.0
    if kva > suporta + 1e-9:
        avisar("entrada-demanda", "erro", quadro, f"INVÁLIDO: a demanda {fonte} é de {_n(kva, 2)} kVA e o disjuntor de "
               f"{_n(d.disjuntor)} A da entrada suporta {_n(suporta, 2)} kVA.", itens)


def _vizinhos(p, nome) -> list:
    """Quadros com eletroduto de alimentação direto até este."""
    out = []
    for d in p.eletrodutos:
        pontas = [p.elemento(i) for i in (d.origem, d.destino)]
        if d.tipo == "alimentador" and None not in pontas:
            nomes = [nome_do_quadro(e) for e in pontas]
            if nome in nomes:
                out += [n for n in nomes if n and n != nome]
    return out


def _do_filho(p, q, ligacao, ids_do, avisar) -> None:
    if q.origem == "estimado":
        avisar("alimentador-estimado", "aviso", q.nome, f"O alimentador do {q.nome} não tem eletroduto nem comprimento "
               f"informado: calculado com {_n(q.comprimento)} m estimados.", ids_do[q.nome])
    elif not ligacao.dutos and p.eletrodutos and ids_do[q.nome] and ids_do[q.pai]:
        avisar("alimentador-sem-eletroduto", "aviso", q.nome, f"Não há eletroduto entre o {q.pai} e o {q.nome}. Use "
               "«Verificar caminho» para ligar.", (*ids_do[q.pai], *ids_do[q.nome]))


# -- espaço no quadro --
def reserva(circuitos: int) -> int:
    """Espaços de reserva da NBR 5410, 6.5.4.7, pelo número de circuitos. Lidos em fonte secundária: conferir na
    norma."""
    if circuitos <= 0:
        return 0
    return 2 if circuitos <= 6 else 3 if circuitos <= 12 else 4 if circuitos <= 30 else math.ceil(0.15 * circuitos)


def contar_posicoes(p, cat, quadros, circuitos, r) -> list:
    """Uma posição por polo de disjuntor, DR e DPS. Preenche ``posicoes``, ``cabe`` e ``reserva`` nos resultados."""
    polos = {"F-N": 1, "F-F": 2, "3F": 3}
    avisos = []
    for q in quadros:
        rq = r.quadros[q.nome]
        meus = [c for c in circuitos if c.quadro == q.nome and el.pontos_de(p, cat, c.nome)]
        filhos = [x for x in quadros if x.pai == q.nome]
        if not meus and not filhos:
            continue
        drs = {}                                             # o DR de grupo conta uma vez
        for c in meus:
            dr = r.circuitos[c.nome].dr
            if dr is not None:
                drs[("grupo", dr.grupo) if dr.grupo else ("circuito", c.nome)] = dr.polos
        rq.posicoes = (q.fases + (rq.idr.polos if rq.idr else 0) + sum(polos[c.ligacao] for c in meus)
                       + sum(drs.values()) + sum(x.fases for x in filhos))
        for e in p.elementos:
            if e.tipo == "dps":
                onde = str(e.params.get("quadro", "")).strip()
                if onde == q.nome or not onde and len(quadros) == 1:
                    rq.posicoes += int(_numero(e, "polos"))
        rq.reserva = reserva(len(meus) + len(filhos))
        simbolos = [e for e in p.elementos if nome_do_quadro(e) == q.nome]
        rq.cabe = max((int(_numero(e, "disjuntores")) for e in simbolos), default=0)
        if not rq.cabe:
            continue
        ids = tuple(e.id for e in simbolos)
        if rq.posicoes > rq.cabe:
            avisos.append(Aviso("quadro-pequeno", "aviso", q.nome,
                                f"{q.nome}: são necessárias {rq.posicoes} posições num quadro de {rq.cabe} (1 posição por "
                                "polo de disjuntor, DR e DPS). Escolha um quadro com mais posições.", ids))
        elif rq.posicoes + rq.reserva > rq.cabe:
            avisos.append(Aviso("quadro-sem-reserva", "aviso", q.nome,
                                f"{q.nome}: sobram {rq.cabe - rq.posicoes} de {rq.cabe} posições, e a reserva para "
                                f"ampliação é de {rq.reserva} (NBR 5410, 6.5.4.7). Escolha um quadro de pelo menos "
                                f"{rq.posicoes + rq.reserva} posições.", ids))
    return avisos
