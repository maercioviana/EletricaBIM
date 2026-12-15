# SPDX-License-Identifier: GPL-3.0-or-later
"""O que cada ponto pode fazer no trajeto de um circuito e quando uma ligação é permitida."""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import Point, Polygon

from . import eletrico as el
from . import geometria as geo

CAIXAS = ("caixa_passagem", "caixa_passagem_maior")
OUTRAS_DISCIPLINAS = ("Dados", "Solar", "Aterramento")


@dataclass(frozen=True)
class Problema:
    codigo: str
    texto: str
    recusa: bool = False          # True: o traçado manual não deixa criar


def categoria(cat, e) -> str:
    return cat[e.tipo]["categoria"] if e.tipo in cat else ""


def caixa_de_teto(cat, e) -> bool:
    return e.tipo in CAIXAS and (e.automatico or e.params.get("local") == "teto")


def papel(p, cat, e) -> str:
    if e.tipo == "quadro":
        return "quadro"
    if e.tipo in CAIXAS:
        antiga = ("local" not in e.params and e.parede is None
                  and float(e.params.get("altura", 0.0)) >= p.pavimento(e.pav).pe_direito - 0.05)
        return "passagem_teto" if caixa_de_teto(cat, e) or antiga else "caixa_parede"
    if e.tipo == "arandela":
        return "arandela"
    if e.tipo in cat and cat[e.tipo]["montagem"] == "teto":
        return "passagem_teto" if categoria(cat, e) == "Iluminação" else "teto_proprio"
    return "parede"


def circuitos_do_ponto(p, cat, e) -> set:
    achados = {str(e.params.get("circuito", "")).strip()}
    if el.comanda(cat, e):
        for c in p.comandos:
            if e.id in c.interruptores:
                for lid in c.luzes:
                    luz = p.elemento(lid)
                    if luz is not None:
                        achados.add(str(luz.params.get("circuito", "")).strip())
    return achados - {""}


def tipo_de_trecho(cat, a, b) -> str:
    cats = (categoria(cat, a), categoria(cat, b))
    if any(c in OUTRAS_DISCIPLINAS for c in cats):
        return "outro"
    servico = [x.tipo == "quadro" or categoria(cat, x) == "Entrada" for x in (a, b)]
    return "alimentador" if all(servico) else "circuito"


# -- parede ---------------------------------------------------------------------

AFASTAMENTO_COSTAS = 0.5     # m ao longo da parede para duas caixas contarem como «de costas»


def atraves_da_parede(p, a, b) -> bool:
    """Caixas de costas uma para a outra, nas duas faces da mesma parede (medidor e quadro)."""
    achado = geo.mesma_face(p, a, b, oposta=True)
    return achado is not None and abs(achado[0] - achado[1]) <= AFASTAMENTO_COSTAS

def _alimenta_pela_parede(cat, e) -> bool:
    return categoria(cat, e) in ("Tomadas", "Comandos")


def trecho_parede(p, cat, a, b, salas=None):
    """Cota absoluta em que o trecho pode correr dentro da parede (a mais baixa livre das duas), ou None."""
    if a.id == b.id:
        return None
    alimenta = (_alimenta_pela_parede(cat, a), _alimenta_pela_parede(cat, b))
    if not any(alimenta):
        return None
    if not all(x or e.tipo == "arandela" for x, e in zip(alimenta, (a, b))):
        return None
    z = cota_livre(p, a, b)
    if z is None:
        return None
    salas = _comodos(p, a.pav) if salas is None else salas      # passar atrás de uma divisória é dobrar um canto
    return z if comodo_de(salas, a) == comodo_de(salas, b) else None


def cota_livre(p, a, b):
    """Só a geometria: mesma parede e face, sem porta no intervalo e sem janela na altura do percurso."""
    from . import eletrodutos as ed
    achado = geo.mesma_face(p, a, b)
    if achado is None:
        return None
    sa, sb, vaos = achado
    inicio, fim = sorted((sa, sb))

    def cruza(o, de, ate):
        _, centro, largura, _, _ = o
        return de < centro + largura / 2 - 1e-6 and ate > centro - largura / 2 + 1e-6
    if any(o[0] == "porta" and cruza(o, inicio, fim) for o in vaos):
        return None
    piso = p.pavimento(a.pav).cota
    za, zb = ed.z_do_ponto(p, a), ed.z_do_ponto(p, b)

    def livre(z):
        for o in vaos:
            tipo, centro, largura, altura, peitoril = o
            if tipo == "porta":
                continue
            de, ate = piso + peitoril, piso + peitoril + altura
            if cruza(o, inicio, fim) and de + 1e-6 < z < ate - 1e-6:
                return False
            for s, ze in ((sa, za), (sb, zb)):           # a parte vertical, junto à outra ponta
                baixo, alto = sorted((z, ze))
                if (centro - largura / 2 + 1e-6 < s < centro + largura / 2 - 1e-6
                        and baixo < ate - 1e-6 and alto > de + 1e-6):
                    return False
        return True
    return next((z for z in sorted((za, zb)) if livre(z)), None)


# -- circuito sugerido -----------------------------------------------------------

def circuito_sugerido(p, cat, a, b) -> tuple:
    """(sugestão, certa). Certa só quando as pontas de parede ou arandela apontam um único circuito."""
    donos = [circuitos_do_ponto(p, cat, e) for e in (a, b) if papel(p, cat, e) in ("parede", "arandela")]
    donos = [d for d in donos if d]
    if donos:
        comuns = set.intersection(*donos)
        if len(comuns) == 1:
            return next(iter(comuns)), True
    for e in (b, a):
        achados = circuitos_do_ponto(p, cat, e)
        if achados:
            return sorted(achados, key=el.ordem)[0], False
    return "", False


# -- problemas de um trecho ------------------------------------------------------

def _comodos(p, pav) -> list:
    return [Polygon(s.contorno) for s in geo.ambientes(p.paredes_do(pav), [m for m in p.ambientes if m.pav == pav])]


def comodo_de(salas, e):
    """Índice do cômodo do ponto (None: fora de todos). Ponto de parede é testado um pouco à frente dela."""
    x, y = e.x, e.y
    if e.parede is not None:
        a = math.radians(e.angulo)
        x, y = x - math.sin(a) * 0.2, y + math.cos(a) * 0.2
    return next((k for k, s in enumerate(salas) if s.covers(Point(x, y))), None)


def _ligados(arestas, de, ate) -> bool:
    vizinhos: dict = {}
    for u, v in arestas:
        vizinhos.setdefault(u, []).append(v)
        vizinhos.setdefault(v, []).append(u)
    visto, fila = {de}, [de]
    while fila:
        for v in vizinhos.get(fila.pop(), []):
            if v not in visto:
                visto.add(v)
                fila.append(v)
    return ate in visto


def problemas(p, cat, d, salas=None) -> list:
    """Regras que o eletroduto de um circuito descumpre agora. Vazio para trechos antigos mistos e outros tipos."""
    a, b = p.elemento(d.origem), p.elemento(d.destino)
    if d.tipo != "circuito" or not d.circuito or a is None or b is None:
        return []
    out: dict = {}

    def achou(codigo, texto, recusa=False):
        out[codigo] = Problema(codigo, texto, recusa)
    circ = el.circuito(p, d.circuito)
    outros = [x for x in p.eletrodutos if x.id != d.id and x.tipo == "circuito" and x.circuito]
    papeis = {e.id: papel(p, cat, e) for e in (a, b)}
    for e in (a, b):
        quem = papeis[e.id]
        donos = circuitos_do_ponto(p, cat, e)
        if quem == "arandela" and any(e.id in (x.origem, x.destino) for x in outros):
            achou("arandela-dupla", "A arandela é fim de linha: já tem um eletroduto.", True)
        if quem in ("parede", "arandela") and donos and d.circuito not in donos:
            achou("ponto-de-outro-circuito", "Esse ponto é de outro circuito.", True)
        if quem == "teto_proprio" and donos and d.circuito not in donos:
            achou("teto-de-outro-circuito", "Esse ponto de teto é de outro circuito e não serve de passagem.")
        if quem == "caixa_parede" and d.automatico:
            achou("caixa-parede", "Caixa de passagem de parede só pode ser usada em trecho manual.")
        if quem == "quadro" and circ is not None:
            if str(e.params.get("nome_qd", "")).strip() != circ.quadro:
                achou("quadro-de-outro-circuito", "O circuito não sai deste quadro: é de outro quadro.", True)
            elif any(x.circuito == d.circuito and e.id in (x.origem, x.destino) for x in outros):
                achou("segunda-saida", "O circuito já tem uma saída neste quadro: só pode haver uma saída.", True)
    if d.curva is None:
        pass                                  # trecho antigo em segmentos: não há «via» escolhida para conferir
    elif d.via == "parede":
        if trecho_parede(p, cat, a, b, salas) is None:
            achou("parede-proibida", "O trecho pela parede deixou de ser permitido (parede, face, vão ou tipo de ponto).")
    else:
        teto = [papeis[e.id] in ("passagem_teto", "teto_proprio") for e in (a, b)]
        if not all(teto):
            permitido = False
            if "quadro" in papeis.values():
                permitido = any(teto)
            elif any(teto):
                salas = _comodos(p, d.pav) if salas is None else salas
                permitido = comodo_de(salas, a) == comodo_de(salas, b) or "caixa_parede" in papeis.values()
            elif "caixa_parede" in papeis.values():
                permitido = True
            if not permitido:
                achou("laje-outro-comodo", "Ligação pela laje fora das regras: da caixa de teto só se desce a um ponto "
                                           "do mesmo cômodo.")
    mesmas = [(x.origem, x.destino) for x in outros if x.circuito == d.circuito]
    if _ligados(mesmas, d.origem, d.destino):
        achou("anel", "Este trecho fecha um anel no circuito.")
    return list(out.values())
