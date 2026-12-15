# SPDX-License-Identifier: GPL-3.0-or-later
"""«Dividir caixa» (sem Qt): quando uma caixa de teto passa do limite, a pessoa diz onde entra uma caixa nova e quais
eletrodutos passam para ela. O programa só cria a caixa pedida e, para um circuito que fique dos dois lados, um
eletroduto dele entre as duas. O que for mexido vira manual: um novo lançamento não o desfaz."""
from __future__ import annotations

from dataclasses import dataclass

from . import eletrico as el
from . import eletrodutos as ed
from . import operacoes as op
from . import regras
from . import tracado
from . import vagas

PERTO = 0.10                # m: a caixa nova não pode ficar em cima da cheia


@dataclass(frozen=True)
class Ligacao:
    duto: str
    circuito: str
    tipo: str
    outro: str               # o elemento na outra ponta
    texto: str


@dataclass(frozen=True)
class Previsao:
    na_cheia: int
    na_nova: int
    ligacoes: list           # circuitos que precisam de um eletroduto entre as duas caixas


def pode_dividir(p, cat, ident) -> bool:
    e = p.elemento(ident)
    return e is not None and e.tipo in cat and regras.papel(p, cat, e) in ("passagem_teto", "teto_proprio")


def cheias(p, cat) -> list:
    """As caixas e pontos de teto acima do limite, da mais cheia para a menos."""
    conta, limite = vagas.entradas(p), el.config(p).max_eletrodutos_caixa
    ids = [i for i, n in conta.items() if n > limite and pode_dividir(p, cat, i)]
    return sorted(ids, key=lambda i: (-conta[i], len(i), i))


def _nome(cat, e) -> str:
    if e.tipo == "quadro":
        return f"Quadro {e.params.get('nome_qd') or ''}".strip()
    return cat[e.tipo]["nome"] if e.tipo in cat else e.tipo


def ligacoes(p, cat, caixa_id) -> list:
    """Cada eletroduto que chega na caixa, com o circuito e para onde vai."""
    saida = []
    for d in p.eletrodutos:
        if caixa_id not in (d.origem, d.destino):
            continue
        outro = p.elemento(d.destino if d.origem == caixa_id else d.origem)
        quem = d.circuito or ("alimentador" if d.tipo == "alimentador" else "sem circuito")
        saida.append(Ligacao(d.id, d.circuito, d.tipo, outro.id,
                             f"{quem}  →  {_nome(cat, outro)} ({outro.id})  [eletroduto {d.id}]"))
    return sorted(saida, key=lambda x: (el.ordem(x.circuito) if x.circuito else (), x.duto))


def _a_ligar(p, cat, caixa_id, lista, escolhidos) -> list:
    """(tipo, circuito) que precisam de um eletroduto entre as duas caixas: os que ficam dos dois lados e os do
    próprio ponto cheio (a luz continua precisando do circuito dela)."""
    do_ponto = regras.circuitos_do_ponto(p, cat, p.elemento(caixa_id))
    fica = {(x.tipo, x.circuito) for x in lista if x.duto not in escolhidos}
    vai = {(x.tipo, x.circuito) for x in lista if x.duto in escolhidos}
    return sorted((k for k in vai if k in fica or (k[0] == "circuito" and k[1] in do_ponto)),
                  key=lambda k: (k[0], el.ordem(k[1]) if k[1] else ()))


def previsao(p, cat, caixa_id, escolhidos) -> Previsao:
    """Quantos eletrodutos ficariam em cada caixa."""
    lista = ligacoes(p, cat, caixa_id)
    ids = set(escolhidos) & {x.duto for x in lista}
    unir = _a_ligar(p, cat, caixa_id, lista, ids)
    return Previsao(len(lista) - len(ids) + len(unir), len(ids) + len(unir), [c or t for t, c in unir])


def _curva(p, cat, a, b):
    """Na laje, a melhor curva contra o que já existe."""
    malha = tracado.Malha()
    for d in p.eletrodutos:
        if d.pav == a.pav and d.via == "laje" and not (d.tipo == "circuito" and not d.circuito):
            u, v = p.elemento(d.origem), p.elemento(d.destino)
            if u is not None and v is not None:
                malha.por(d.id, ed.pontos_em_planta(p, d), [(u.x, u.y), (v.x, v.y)])
    return tracado.escolher_curva((a.x, a.y), (b.x, b.y), malha, tracado.area_construida(p, a.pav),
                                  el.config(p).penalidade_cruzamento).curva


def aplicar(p, cat, caixa_id, onde, escolhidos) -> str:
    """Cria a caixa em ``onde``, leva para ela os eletrodutos escolhidos e liga o que ficar dos dois lados.
    Devolve o id da caixa nova. Chamar dentro de ``Documento.executar``; recusa sem mudar nada."""
    foto = p.para_dict()
    try:
        return _aplicar(p, cat, caixa_id, onde, list(dict.fromkeys(escolhidos)))
    except BaseException:
        p.aplicar_dict(foto)                       # sem o Desfazer por fora, também não muda nada
        raise


def _aplicar(p, cat, caixa_id, onde, escolhidos) -> str:
    if not pode_dividir(p, cat, caixa_id):
        raise op.ErroOperacao("Só se divide uma caixa ou um ponto de teto.")
    cheia = p.elemento(caixa_id)
    lista = ligacoes(p, cat, caixa_id)
    if not escolhidos:
        raise op.ErroOperacao("Marque ao menos um eletroduto para passar para a caixa nova.")
    for ident in escolhidos:
        if ident not in {x.duto for x in lista}:
            raise op.ErroOperacao(f"O eletroduto {ident} não chega nessa caixa.")
    x, y = float(onde[0]), float(onde[1])
    if abs(x - cheia.x) < PERTO and abs(y - cheia.y) < PERTO:
        raise op.ErroOperacao("A caixa nova ficaria no mesmo lugar da cheia: clique um pouco mais longe.")
    unir = _a_ligar(p, cat, caixa_id, lista, set(escolhidos))
    if any(tipo != "circuito" or not circuito for tipo, circuito in unir):
        raise op.ErroOperacao("Eletrodutos sem circuito (alimentador ou outros) do mesmo tipo vão juntos: marque "
                              "todos eles, ou nenhum.")
    if cheia.tipo not in regras.CAIXAS and len(lista) - len(escolhidos) + len(unir) == 0:
        raise op.ErroOperacao("O ponto de teto ficaria sem nenhum eletroduto: deixe ao menos um nele.")
    eh_caixa = cheia.tipo in regras.CAIXAS
    params = {"altura": cheia.params.get("altura") if eh_caixa else p.pavimento(cheia.pav).pe_direito,
              "modelo": cheia.params.get("modelo") if eh_caixa else "Octogonal 4x4", "local": "teto"}
    nova = op.novo_elemento(p, cat, cheia.tipo if eh_caixa else ed.CAIXA, cheia.pav, x, y, params)
    nova.parede, nova.x, nova.y, nova.automatico = None, x, y, False     # de teto, onde a pessoa clicou
    nova.params.update(params)
    salas = regras._comodos(p, cheia.pav)
    aqui = regras.comodo_de(salas, nova)
    for ident in escolhidos:
        d = p.eletroduto(ident)
        op._livre(p, d)
        if d.origem == caixa_id:
            d.origem = nova.id
        else:
            d.destino = nova.id
        a, b = p.elemento(d.origem), p.elemento(d.destino)
        d.vertices, d.automatico = [], False
        d.via = "laje" if d.via != "parede" else d.via
        d.curva = [list(c) for c in (_curva(p, cat, a, b) if d.via == "laje" else ed.curva_padrao(a, b, d.via))]
        ruins = [r.texto for r in regras.problemas(p, cat, d) if r.recusa]
        ponta = b if a.id == nova.id else a
        if regras.papel(p, cat, ponta) in ("parede", "arandela") and regras.comodo_de(salas, ponta) != aqui:
            ruins.append("a descida para um ponto de parede sai de uma caixa do mesmo cômodo.")
        if ruins:
            texto = next(i.texto for i in lista if i.duto == ident)
            raise op.ErroOperacao(f"Não dá para levar {texto} para a caixa nova: {ruins[0]}")
    for _, circuito in unir:
        ed.novo_eletroduto(p, cat, caixa_id, nova.id, circuito, via="laje", curva=_curva(p, cat, cheia, nova))
    return nova.id
