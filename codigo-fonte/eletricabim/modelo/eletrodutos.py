# SPDX-License-Identifier: GPL-3.0-or-later
"""Eletrodutos de caixa a caixa e comandos de iluminação: percurso, comprimento e edição.

Cada eletroduto de energia tem um circuito e é uma curva Bézier entre duas caixas, com descidas verticais. As regras
de ligação estão em :mod:`regras`, a escolha das curvas em :mod:`tracado` e o lançamento em :mod:`automatico`.
Trechos salvos até a 0.2.0a3 continuam em segmentos retos até serem convertidos ou lançados de novo.
"""
from __future__ import annotations

import math

from shapely.geometry import Point, Polygon

from . import curvas
from . import eletrico as el
from . import geometria as geo
from . import operacoes as op
from . import regras
from . import tracado
from .projeto import Comando, Eletroduto

TRECHO_MAXIMO = 15.0              # m horizontais sem caixa
CAIXA = "caixa_passagem"
DIAMETROS = (16, 20, 25, 32, 40, 50)
FUNCOES = ("fase", "neutro", "PE", "retorno", "paralelo")


def eh_teto(cat, e) -> bool:
    return e.tipo in cat and (cat[e.tipo]["montagem"] == "teto" or regras.caixa_de_teto(cat, e))


def z_do_ponto(p, e) -> float:
    """Cota absoluta da caixa. No quadro, os eletrodutos saem pelo topo."""
    z = p.pavimento(e.pav).cota + float(e.params.get("altura", 0.0))
    if e.tipo == "quadro":
        z += float(e.params.get("altura_q", 0.5)) / 2
    return z


def posicao(p, e):
    return (e.x, e.y, z_do_ponto(p, e))


def cota_do_trecho(p, d) -> float:
    """Cota absoluta em que corre a parte curva: na laje, ou na altura do trecho de parede."""
    if d.via == "parede":
        a, b = p.elemento(d.origem), p.elemento(d.destino)
        livre = regras.cota_livre(p, a, b)
        return min(z_do_ponto(p, a), z_do_ponto(p, b)) if livre is None else livre
    return _teto_de(p, d.pav)


def curva_em_planta(p, d):
    """(A, C1, C2, B) da curva de um eletroduto não antigo."""
    a, b = p.elemento(d.origem), p.elemento(d.destino)
    pa, pb = (a.x, a.y), (b.x, b.y)
    return (pa, *curvas.controles(pa, pb, d.curva), pb)


def pontos(p, d) -> list:
    """Percurso completo em 3D. Curva: descida na origem, curva na cota do trecho e descida no destino.
    Trecho antigo: caixa de origem, vértices intermediários e caixa de destino."""
    pa, pb = posicao(p, p.elemento(d.origem)), posicao(p, p.elemento(d.destino))
    if d.curva is None:
        return [pa] + [tuple(v) for v in d.vertices] + [pb]
    z = cota_do_trecho(p, d)
    plano = curvas.amostrar(*curva_em_planta(p, d)) if math.dist(pa[:2], pb[:2]) > 1e-9 else [pa[:2], pb[:2]]
    saida = [pa]
    for q in [(x, y, z) for x, y in plano] + [pb]:
        if math.dist(q, saida[-1]) > 1e-9:
            saida.append(q)
    return saida


def pontos_em_planta(p, d) -> list:
    if d.curva is None:
        return [(q[0], q[1]) for q in pontos(p, d)]
    a, b = p.elemento(d.origem), p.elemento(d.destino)
    return list(map(tuple, tracado.amostras((a.x, a.y), (b.x, b.y), d.curva).tolist()))


def comprimento_horizontal(p, d) -> float:
    if d.curva is None:
        q = pontos(p, d)
        return sum(math.dist(a[:2], b[:2]) for a, b in zip(q, q[1:]))
    a, c1, c2, b = curva_em_planta(p, d)
    return curvas.comprimento(a, c1, c2, b) if math.dist(a, b) > 1e-9 else 0.0


def comprimento(p, d) -> float:
    if d.curva is None:
        q = pontos(p, d)
        return sum(math.dist(a, b) for a, b in zip(q, q[1:]))
    z = cota_do_trecho(p, d)
    return (comprimento_horizontal(p, d) + abs(z - z_do_ponto(p, p.elemento(d.origem)))
            + abs(z - z_do_ponto(p, p.elemento(d.destino))))


def _teto_de(p, pav) -> float:
    v = p.pavimento(pav)
    return v.cota + v.pe_direito


def rota_padrao(p, cat, a, b) -> list:
    """Vértices intermediários: mesma parede segue na horizontal; caso contrário sobe à laje e desce."""
    pa, pb = posicao(p, a), posicao(p, b)
    if "quadro" not in (a.tipo, b.tipo) and geo.mesma_face(p, a, b) is not None:
        return [] if abs(pa[2] - pb[2]) < op.MESMA_ALTURA else [(pa[0], pa[1], pb[2])]
    laje = _teto_de(p, a.pav)
    meio = []
    if not eh_teto(cat, a) and abs(pa[2] - laje) > 0.05:
        meio.append((pa[0], pa[1], laje))
    if not eh_teto(cat, b) and abs(pb[2] - laje) > 0.05:
        meio.append((pb[0], pb[1], laje))
    return meio


def _livre(p, camada="Eletrodutos"):
    c = p.camada(camada)
    if c is not None and c.travada:
        raise op.ErroOperacao(f"A camada «{camada}» está travada.")


def _caixa_valida(cat, e):
    return e is not None and e.tipo in cat and cat[e.tipo]["categoria"] not in ("Solar", "Aterramento")


def _pontas_validas(p, cat, origem, destino):
    a, b = p.elemento(origem), p.elemento(destino)
    if not _caixa_valida(cat, a) or not _caixa_valida(cat, b):
        raise op.ErroOperacao("O eletroduto liga uma caixa a outra: escolha dois elementos elétricos.")
    if a.id == b.id:
        raise op.ErroOperacao("O eletroduto precisa de duas caixas diferentes.")
    return a, b


def trecho_antigo(p, cat, origem, destino, vertices=None, automatico=False) -> Eletroduto:
    """Trecho em segmentos, sem circuito, como até a 0.2.0a3. Só para projetos antigos e testes deles."""
    a, b = _pontas_validas(p, cat, origem, destino)
    if any({d.origem, d.destino} == {a.id, b.id} for d in p.eletrodutos):
        raise op.ErroOperacao("Essas duas caixas já estão ligadas por um eletroduto.")
    camada = op._camada_nova(p, "Eletrodutos")
    meio = [tuple(float(c) for c in v) for v in vertices] if vertices else rota_padrao(p, cat, a, b)
    d = Eletroduto(p.novo_id("d"), a.pav, a.id, b.id, [list(v) for v in meio], automatico=automatico, camada=camada)
    p.eletrodutos.append(d)
    return d


ARCO_PAREDE = 0.10          # |s| do arco de parede: alonga cerca de 1,5 % (o limite é 2 %)
CURVA_PADRAO = 0.15


def curva_padrao(a, b, via: str) -> list:
    s = CURVA_PADRAO
    if via == "parede":
        r = math.radians(a.angulo)
        lado = (b.x - a.x) * math.cos(r) + (b.y - a.y) * math.sin(r)    # perp(corda) · normal da face
        s = ARCO_PAREDE if lado >= 0 else -ARCO_PAREDE
    return [[1 / 3, s], [2 / 3, s]]


def _recusar(p, cat, d, salas=None):
    ruins = [x for x in regras.problemas(p, cat, d, salas) if x.recusa]
    if ruins:
        raise op.ErroOperacao(ruins[0].texto)


def novo_eletroduto(p, cat, origem, destino, circuito=None, via=None, curva=None, automatico=False,
                    salas=None) -> Eletroduto:
    """``salas``: os cômodos já calculados, para quem cria muitos trechos sem mexer nas paredes."""
    a, b = _pontas_validas(p, cat, origem, destino)
    tipo = regras.tipo_de_trecho(cat, a, b)
    if tipo == "outro" and "arandela" in (a.tipo, b.tipo):
        raise op.ErroOperacao("A arandela é ponto de luz: não recebe eletroduto de dados, solar ou aterramento.")
    if tipo != "circuito":
        circuito = ""
    else:
        if not circuito:
            sugestao, certa = regras.circuito_sugerido(p, cat, a, b)
            if not certa:
                raise op.ErroOperacao("Escolha o circuito deste eletroduto.")
            circuito = sugestao
        if el.circuito(p, circuito) is None:
            raise op.ErroOperacao(f"O circuito {circuito} não está cadastrado.")
    if any({d.origem, d.destino} == {a.id, b.id} and d.circuito == circuito and d.tipo == tipo
           for d in p.eletrodutos):
        raise op.ErroOperacao("Essas duas caixas já estão ligadas por um eletroduto deste circuito.")
    pela_parede = (tipo == "circuito" and regras.trecho_parede(p, cat, a, b) is not None
                   or tipo == "alimentador" and regras.atraves_da_parede(p, a, b))
    via = via or ("parede" if pela_parede else "laje")
    camada = op._camada_nova(p, "Eletrodutos")
    d = Eletroduto(p.novo_id("d"), a.pav, a.id, b.id, [], automatico=automatico, camada=camada, circuito=circuito,
                   curva=[list(x) for x in (curva or curva_padrao(a, b, via))], via=via, tipo=tipo)
    p.eletrodutos.append(d)
    try:
        _recusar(p, cat, d, salas)
    except op.ErroOperacao:
        p.eletrodutos.remove(d)
        raise
    return d


def definir_circuito(p, cat, did, nome) -> None:
    d = p.eletroduto(did)
    if d is None or d.tipo != "circuito":
        raise op.ErroOperacao("Só eletroduto de circuito terminal tem circuito.")
    _livre(p, d.camada)
    if el.circuito(p, nome) is None:
        raise op.ErroOperacao(f"O circuito {nome} não está cadastrado.")
    if any(x.id != d.id and {x.origem, x.destino} == {d.origem, d.destino} and x.circuito == nome
           for x in p.eletrodutos):
        raise op.ErroOperacao("Essas duas caixas já estão ligadas por um eletroduto deste circuito.")
    antes = (d.circuito, d.automatico, d.fios)
    d.circuito, d.automatico = nome, False
    if d.fios is not None and any(c != nome for c, _ in d.fios):
        d.fios = None
    try:
        _recusar(p, cat, d)
    except op.ErroOperacao:
        d.circuito, d.automatico, d.fios = antes
        raise


def mover_controle(p, did, indice, xy) -> None:
    d = p.eletroduto(did)
    if d is None or d.curva is None:
        raise op.ErroOperacao("Este eletroduto não tem pontos de controle.")
    a, c1, c2, b = curva_em_planta(p, d)
    novos = [c1, c2]
    novos[indice] = (float(xy[0]), float(xy[1]))
    d = _editar(p, did)
    if math.dist(a, b) > 1e-9:
        d.curva = curvas.relativa(a, b, *novos)


def converter_em_curva(p, cat, did) -> None:
    d = p.eletroduto(did)
    if d is None or d.curva is not None:
        raise op.ErroOperacao("Escolha um trecho antigo, ainda em segmentos.")
    a, b = p.elemento(d.origem), p.elemento(d.destino)
    tipo = regras.tipo_de_trecho(cat, a, b)
    if tipo == "circuito" and not d.circuito:
        raise op.ErroOperacao("Só um trecho antigo de um circuito pode ser convertido em curva.")
    d = _editar(p, did)
    d.tipo = tipo
    d.via = "parede" if tipo == "circuito" and regras.trecho_parede(p, cat, a, b) is not None else "laje"
    d.curva, d.vertices = curva_padrao(a, b, d.via), []


def _editar(p, did) -> Eletroduto:
    d = p.eletroduto(did)
    if d is None:
        raise op.ErroOperacao("Eletroduto não encontrado.")
    _livre(p, d.camada)
    d.automatico = False                          # editado à mão: o automático não refaz
    return d


def definir_diametro(p, did, mm) -> None:
    if mm and mm not in DIAMETROS:
        raise op.ErroOperacao(f"Diâmetro fora da lista: {mm} mm.")
    _editar(p, did).diametro = int(mm or 0)


def definir_fiacao(p, did, lista) -> None:
    alvo = p.eletroduto(did)
    if lista is not None and alvo is not None and alvo.circuito:
        if any(len(item) == 2 and item[0] != alvo.circuito for item in lista):
            raise op.ErroOperacao(f"Este eletroduto é do circuito {alvo.circuito}: só aceita condutores dele.")
    _definir_fiacao(p, did, lista)


def _definir_fiacao(p, did, lista) -> None:
    """``lista`` de [circuito, função] substitui a fiação automática do trecho; None volta ao automático."""
    d = p.eletroduto(did)
    if d is None:
        raise op.ErroOperacao("Eletroduto não encontrado.")
    _livre(p, d.camada)
    if lista is None:
        d.fios = None
        return
    nomes = {c.nome for c in p.circuitos}
    limpa = []
    for item in lista:
        if len(item) != 2 or item[0] not in nomes or item[1] not in FUNCOES:
            raise op.ErroOperacao("Cada condutor é «circuito função», com circuito cadastrado e função: "
                                  + ", ".join(FUNCOES) + ".")
        limpa.append([item[0], item[1]])
    d.fios = limpa


_SINONIMOS = {"f": "fase", "fase": "fase", "n": "neutro", "neutro": "neutro", "t": "PE", "terra": "PE", "pe": "PE",
              "r": "retorno", "retorno": "retorno", "p": "paralelo", "paralelo": "paralelo", "viajante": "paralelo"}


def ler_fiacao(texto: str) -> list:
    """Linhas «circuito função [quantidade]» viram a lista de [circuito, função]."""
    out = []
    for linha in texto.splitlines():
        partes = linha.split()
        if not partes:
            continue
        quantidade = 1
        if len(partes) == 3 and partes[2].isdigit():
            quantidade = int(partes.pop())
        if len(partes) != 2 or partes[1].lower() not in _SINONIMOS or not 1 <= quantidade <= 20:
            raise op.ErroOperacao(f"Linha de fiação não entendida: «{linha.strip()}». Use «C1 retorno 2».")
        out += [[partes[0], _SINONIMOS[partes[1].lower()]] for _ in range(quantidade)]
    if not out:
        raise op.ErroOperacao("A lista de condutores está vazia. Use «Voltar ao automático» para refazer.")
    return out


def escrever_fiacao(pares) -> str:
    contagem = {}
    for circuito, funcao in pares:
        contagem[(circuito, funcao)] = contagem.get((circuito, funcao), 0) + 1
    return "\n".join(f"{c} {f}" + (f" {n}" if n > 1 else "") for (c, f), n in contagem.items())


# -- comandos de iluminação ----------------------------------------------------

def vincular_comando(p, cat, ids) -> Comando:
    itens = [p.elemento(i) for i in ids]
    luzes = [e.id for e in itens if e is not None and e.tipo in cat and cat[e.tipo]["categoria"] == "Iluminação"
             and not el.marca(cat, e, "sem_comando")]
    inter = [e.id for e in itens if e is not None and el.comanda(cat, e)]
    if not luzes or not inter:
        raise op.ErroOperacao("Selecione ao menos um ponto de luz que aceite comando e um interruptor ou sensor.")
    for c in p.comandos:                          # cada luz pertence a um único comando
        c.luzes = [i for i in c.luzes if i not in luzes]
    _limpar_comandos(p)
    c = Comando(p.novo_id("k"), luzes, inter)
    p.comandos.append(c)
    return c


def ligar_interruptor(p, cat, luzes, chave, tipo, funcao="Simples", teclas=1) -> Comando:
    """Faz de ``chave`` um ``tipo`` com a função e as teclas dadas e a liga às luzes.

    Paralelo ou intermediário entra no comando que as luzes já têm, se ele ainda espera o par. Com uma tecla só, um
    interruptor que já comanda outras luzes passa a comandar todas juntas."""
    e = p.elemento(chave)
    if e is None or not el.comanda(cat, e) or tipo not in cat or not cat[tipo].get("comando"):
        raise op.ErroOperacao("Escolha um interruptor ou sensor que comande luzes.")
    for i in (*luzes, chave):
        _livre(p, p.elemento(i).camada)
    circuitos = {str(p.elemento(i).params.get("circuito", "")).strip() for i in luzes} - {""}
    if len(circuitos) > 1:
        raise op.ErroOperacao(f"As luzes são de circuitos diferentes ({', '.join(sorted(circuitos, key=el.ordem))}): "
                              "ligue as de cada circuito separadamente.")
    op.trocar_tipo(p, cat, [chave], tipo)
    chaves_param = {q["key"] for q in cat[tipo]["params"]}
    op.alterar_params(p, cat, [chave], {k: v for k, v in (("funcao", funcao), ("teclas", int(teclas)))
                                        if k in chaves_param})
    de_par = ("Paralelo", "Intermediário")
    outras = []
    if "funcao" in chaves_param and funcao in de_par:
        atuais = {c.id: c for c in p.comandos if set(c.luzes) & set(luzes)}
        if len(atuais) == 1:
            (atual,) = atuais.values()
            antigas = [p.elemento(i) for i in atual.interruptores if i != chave]
            if antigas and set(luzes) == set(atual.luzes) and all(
                    s is not None and s.params.get("funcao") in de_par for s in antigas):
                outras = [s.id for s in antigas]
    seus = [c for c in p.comandos if chave in c.interruptores and not set(c.luzes) <= set(luzes)]
    limite = int(teclas) if "teclas" in chaves_param else 1
    if limite == 1 and len(seus) == 1 and not outras and seus[0].interruptores == [chave]:
        luzes, seus = [*seus[0].luzes, *(i for i in luzes if i not in seus[0].luzes)], []
        juntas = {str(p.elemento(i).params.get("circuito", "")).strip() for i in luzes if p.elemento(i)} - {""}
        if len(juntas) > 1:
            raise op.ErroOperacao("Este interruptor já comanda luzes de outro circuito.")
    if len(seus) >= limite:
        raise op.ErroOperacao(f"Este interruptor já comanda {len(seus)} grupo(s) de luzes: aumente o número de teclas.")
    return vincular_comando(p, cat, [*luzes, *outras, chave])


def desvincular(p, ids) -> None:
    alvo = set(ids)
    for c in p.comandos:
        c.luzes = [i for i in c.luzes if i not in alvo]
        c.interruptores = [i for i in c.interruptores if i not in alvo]
    _limpar_comandos(p)


def _limpar_comandos(p):
    p.comandos = [c for c in p.comandos if c.luzes and c.interruptores]


# -- lançamento automático -------------------------------------------------------

def _frente(e):
    if e.parede is None:
        return e.x, e.y
    a = math.radians(e.angulo)
    return e.x - math.sin(a) * 0.2, e.y + math.cos(a) * 0.2


def apagar_automaticos(p) -> None:
    p.eletrodutos = [d for d in p.eletrodutos if not d.automatico]
    usados = {x for d in p.eletrodutos for x in (d.origem, d.destino)}
    p.elementos = [e for e in p.elementos if not (e.automatico and e.id not in usados)]


def lancar_automatico(p, cat) -> dict:
    """Refaz os eletrodutos automáticos (ver :mod:`automatico`)."""
    from .automatico import lancar_automatico as lancar     # automático importa este módulo
    return lancar(p, cat)
