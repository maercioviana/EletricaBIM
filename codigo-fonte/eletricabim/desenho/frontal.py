# SPDX-License-Identifier: GPL-3.0-or-later
"""Fachadas e cortes (sem Qt): o edifício visto de frente, na horizontal, com todos os pavimentos empilhados.

No desenho, ``u`` é a distância para a direita de quem olha (a própria coordenada do projeto, quando se olha a
favor de um eixo) e ``z`` é a altura. A fachada fecha portas e janelas, para não se ver o interior por elas. O
corte guarda só o que está do lado olhado, até o alcance, e preenche o que o plano atravessa."""
from __future__ import annotations

import copy
import math

from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from ..modelo import eletrodutos as ed
from ..modelo import estrutura
from ..modelo import geometria as geo
from ..modelo import vistas
from . import isometrica, ocultas, planta, solidos

_RECUO = 0.002          # m: o fechamento do vão fica um pouco para dentro, sem tapar o contorno dele
_NO_PLANO = 0.0005      # m: meia espessura do plano de corte
_FAIXA = 0.002          # m: até onde se olha, de cada lado do plano, para saber se a peça o atravessa
_MARGEM_DO_NIVEL = 0.4  # m: quanto as linhas de piso e de pé-direito passam do desenho


class Frontal(ocultas.Camera):
    """Vista horizontal, sem ampliação. ``giro``: de onde se olha, em graus anti-horários a partir do leste."""
    ampliacao = 1.0

    def __init__(self, giro: float):
        t = math.radians(giro)
        s, c = (round(f(t), 12) + 0.0 for f in (math.sin, math.cos))
        self.direcao = (c, s, 0.0)
        self.direita = (-s, c, 0.0)
        self.cima = (0.0, 0.0, 1.0)


class Corte:
    """O volume que o corte mostra: ``s`` ao longo da linha (0 a ``comprimento``), ``f`` para o lado olhado."""

    def __init__(self, v):
        x1, y1, x2, y2 = (vistas.opcao(v, n) for n in ("x1", "y1", "x2", "y2"))
        self.origem = (x1, y1)
        self.comprimento = math.dist((x1, y1), (x2, y2))
        self.ao_longo = ((x2 - x1) / self.comprimento, (y2 - y1) / self.comprimento)
        olha = vistas.opcao(v, "olha")
        self.adiante = (-self.ao_longo[1] * olha, self.ao_longo[0] * olha)
        self.alcance = vistas.opcao(v, "alcance")
        self.giro = math.degrees(math.atan2(-self.adiante[1], -self.adiante[0])) % 360
        self.dentro = self.faixa(_NO_PLANO, self.alcance)

    def ponto(self, s, f) -> tuple:
        return (self.origem[0] + self.ao_longo[0] * s + self.adiante[0] * f,
                self.origem[1] + self.ao_longo[1] * s + self.adiante[1] * f)

    def faixa(self, de, ate) -> Polygon:
        return orient(Polygon([self.ponto(0, de), self.ponto(self.comprimento, de),
                               self.ponto(self.comprimento, ate), self.ponto(0, ate)]), 1.0)

    def coordenadas(self, q) -> tuple:
        dx, dy = q[0] - self.origem[0], q[1] - self.origem[1]
        return (dx * self.ao_longo[0] + dy * self.ao_longo[1], dx * self.adiante[0] + dy * self.adiante[1])

    def atravessa(self, forma) -> list:
        """[(s0, s1)] em que a forma em planta existe dos dois lados do plano: encostar nele não é cortar."""
        def trechos(de, ate):
            saida = []
            for parte in solidos._poligonos(forma.intersection(self.faixa(de, ate))):
                ss = [self.coordenadas(q)[0] for q in parte.exterior.coords]
                saida.append((min(ss), max(ss)))
            return saida
        atras = trechos(-_FAIXA, -_NO_PLANO)
        return [(max(a, c), min(b, d)) for a, b in trechos(_NO_PLANO, _FAIXA) for c, d in atras
                if min(b, d) - max(a, c) > 0.002]

    def aparar(self, a, b):
        """O pedaço do segmento 3D que está dentro do volume, ou None."""
        sa, fa = self.coordenadas(a)
        sb, fb = self.coordenadas(b)
        de, ate = 0.0, 1.0
        for ini, fim, menor, maior in ((sa, sb, 0.0, self.comprimento), (fa, fb, 0.0, self.alcance)):
            if abs(fim - ini) < 1e-12:
                if not menor - 1e-6 <= ini <= maior + 1e-6:
                    return None
                continue
            t0, t1 = sorted(((menor - ini) / (fim - ini), (maior - ini) / (fim - ini)))
            de, ate = max(de, t0), min(ate, t1)
        if ate - de <= 1e-9:
            return None
        return tuple(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)) for t in (de, ate))

    def contem(self, q) -> bool:
        s, f = self.coordenadas(q)
        return -1e-6 <= s <= self.comprimento + 1e-6 and 0.0 <= f <= self.alcance


def _fechamentos(p, walls, cota_de) -> list:
    """Uma face por lado de cada porta ou janela, um pouco para dentro da parede: na fachada não se vê por ela."""
    por_id = {w.id: w for w in walls}
    faces = []
    for ab in p.aberturas:
        w = por_id.get(ab.parede)
        if w is None:
            continue
        for lado in (1, -1):
            faces.append(solidos.Face([_retangulo_do_vao(w, ab, lado, -_RECUO, cota_de[w.pav])],
                                      (*_normal(w, lado), 0.0)))
    return faces


def _normal(w, lado) -> tuple:
    ux, uy, _ = geo.eixo(w)
    return -uy * lado, ux * lado


def _retangulo_do_vao(w, ab, lado, folga, cota) -> list:
    ux, uy, _ = geo.eixo(w)
    nx, ny = _normal(w, lado)
    afasta = w.espessura / 2 + folga
    de, ate = ((w.x1 + ux * t + nx * afasta, w.y1 + uy * t + ny * afasta)
               for t in (ab.centro - ab.largura / 2, ab.centro + ab.largura / 2))
    z0, z1 = cota + ab.peitoril, cota + ab.peitoril + ab.altura
    return [(*de, z0), (*ate, z0), (*ate, z1), (*de, z1)]


def _pecas(p, camadas, corte) -> tuple:
    """([(peça, faces, arestas, redondo)], [(peça, forma em planta, de, ate)]) das peças de estrutura."""
    volumes, inteiras = [], []
    for peca in estrutura.todas(p):
        if peca.camada not in camadas or p.pavimento(peca.pav) is None:
            continue
        cota = p.pavimento(peca.pav).cota
        de, ate = estrutura.faixa_vertical(p, peca)
        if ate - de <= 0.005:
            continue
        contorno = estrutura.contorno(peca, isometrica.LADOS_DO_REDONDO)
        forma = Polygon(contorno)
        inteiras.append((peca, forma, cota + de, cota + ate))
        redondo = getattr(peca, "forma", "") == "circular"
        if corte is None:
            partes = [contorno]
        else:
            partes = [list(orient(x, 1.0).exterior.coords)[:-1]
                      for x in solidos._poligonos(forma.intersection(corte.dentro))]
        for parte in partes:
            volumes.append((peca, parte, cota + de, cota + ate, redondo))
    return volumes, inteiras


def _geometria(p, cat, v) -> dict:
    """Tudo o que não depende da escala."""
    camadas = vistas.camadas(p, v)
    corte = Corte(v) if v.tipo == "corte" else None
    camera = Frontal(corte.giro if corte else vistas.opcao(v, "giro"))
    recorte = copy.copy(p)
    recorte.paredes = [w for w in p.paredes if w.camada in camadas]
    faces, arestas, cheios, usados = [], [], {}, set()

    def cortado(chave, forma, z0, z1):
        for s0, s1 in corte.atravessa(forma):
            us = sorted(camera.projetar((*corte.ponto(s, 0.0), 0.0))[0] for s in (s0, s1))
            cheios.setdefault(chave, []).append(box(us[0], z0, us[1], z1))

    for nivel in p.pavimentos:
        walls = recorte.paredes_do(nivel.id)
        if not walls:
            continue
        usados.add(nivel.id)
        fatias, alturas = solidos._fatias(recorte, walls, None)
        if corte is not None:
            for za, zb, forma in fatias:
                cortado(("Paredes", None), forma, nivel.cota + za, nivel.cota + zb)    # como as linhas
            fatias = [(za, zb, solidos._limpo(forma.intersection(corte.dentro))) for za, zb, forma in fatias]
        das_paredes = (solidos._laterais(fatias, nivel.cota)
                       + solidos._topos(fatias, walls, alturas, None, nivel.cota))
        faces += das_paredes
        arestas += solidos.arestas_de(das_paredes)

    volumes, inteiras = _pecas(p, camadas, corte)
    de_pecas = []
    for peca, contorno, z0, z1, redondo in volumes:
        usados.add(peca.pav)
        do_prisma, linhas_ = isometrica.prisma_de(camera, contorno, z0, z1, redondo)
        faces += do_prisma
        de_pecas.append((peca.id, peca.camada, linhas_))
    if corte is not None:
        for peca, forma, z0, z1 in inteiras:
            usados.add(peca.pav)
            cortado((peca.camada, peca.id), forma, z0, z1)

    cota_de = {n.id: n.cota for n in p.pavimentos}
    tampos = [] if corte is not None else _fechamentos(recorte, recorte.paredes, cota_de)
    anteparo = ocultas.Anteparo(camera, faces + tampos)

    def visivel(a, b) -> list:
        if corte is not None:
            pedaco = corte.aparar(a, b)
            if pedaco is None:
                return []
            a, b = pedaco
        return anteparo.dividir(a, b)[0]

    g = {"camera": camera, "paredes": [s for a, b in arestas for s in anteparo.dividir(a, b)[0]], "pecas": [],
         "vaos": [], "pontos": [], "dutos": [], "cheios": [], "usados": usados}
    for ident, camada, linhas_ in de_pecas:
        g["pecas"].append((ident, camada, [s for a, b in linhas_ for s in anteparo.dividir(a, b)[0]]))
    for (camada, ident), retangulos in cheios.items():
        unido = unary_union(retangulos).buffer(1e-4, join_style="mitre").buffer(-1e-4, join_style="mitre")
        for parte in solidos._poligonos(unido):
            parte = parte.simplify(0.0005)
            g["cheios"].append((camada, ident, [list(anel.coords)[:-1]
                                                for anel in (parte.exterior, *parte.interiors)]))

    por_id = {w.id: w for w in recorte.paredes}
    for ab in p.aberturas:
        w = por_id.get(ab.parede)
        if w is None or ab.camada not in camadas:
            continue
        for lado in (1, -1):
            if sum(n * d for n, d in zip(_normal(w, lado), camera.direcao)) <= 0.05:
                continue                                    # de costas ou de perfil
            q = _retangulo_do_vao(w, ab, lado, 0.0, cota_de[w.pav])
            segmentos = [s for a, b in zip(q, q[1:] + q[:1]) for s in visivel(a, b)]
            if segmentos:
                g["vaos"].append((ab.id, ab.camada, segmentos))

    salas: dict = {}

    def num_comodo(pav, q) -> bool:
        if pav not in salas:
            salas[pav] = [Polygon(s.contorno) for s in geo.ambientes(recorte.paredes_do(pav), [])]
        return any(s.contains(Point(q)) for s in salas[pav])

    for e in p.elementos:
        if e.camada not in camadas or p.pavimento(e.pav) is None:
            continue
        ancora = isometrica._ancora(p, e)
        if e.parede is not None:
            a = math.radians(e.angulo)
            de_frente = -math.sin(a) * camera.direcao[0] + math.cos(a) * camera.direcao[1]
            if de_frente <= 0.05:
                continue
        if corte is None:
            if num_comodo(e.pav, ancora[:2]):
                continue                                    # a fachada mostra o que está do lado de fora
        elif not corte.contem(ancora):
            continue
        if not anteparo.esconde(ancora):
            g["pontos"].append((e.id, camera.projetar(ancora)[:2]))

    if corte is not None:
        for d in p.eletrodutos:
            if d.camada not in camadas or not (p.elemento(d.origem) and p.elemento(d.destino)):
                continue
            percurso = ed.pontos(p, d)
            segmentos = [s for a, b in zip(percurso, percurso[1:]) for s in visivel(a, b)]
            if segmentos:
                g["dutos"].append((d.id, d.camada, segmentos))
    return g


def _guardada(p, cat, v, cache) -> dict:
    if cache is None:
        return _geometria(p, cat, v)
    if ("frontal", v.id) not in cache:
        cache[("frontal", v.id)] = _geometria(p, cat, v)
    return cache[("frontal", v.id)]


def _niveis(p, usados, tracos, texto) -> list:
    """As linhas de piso e de pé-direito dos pavimentos que têm alguma coisa, com o nome e a cota de cada piso."""
    us = [u for t in tracos if t.tipo != "texto" for u, _ in t.pontos]
    if not us:
        return []
    u0, u1 = min(us) - _MARGEM_DO_NIVEL, max(us) + _MARGEM_DO_NIVEL
    saida = []
    for nivel in p.pavimentos:
        if nivel.id not in usados:
            continue
        for z in (nivel.cota, nivel.cota + nivel.pe_direito):
            saida.append(planta.Traco("linha", [(u0, z), (u1, z)], "Paredes", None,
                                      extra={"nivel": True, "tracejada": True, "clara": True, "largura": 0.13}))
        rotulo = f"{nivel.nome}  {planta._num(nivel.cota)}"
        saida.append(planta.Traco("texto", [(u0 - len(rotulo) * texto * 0.3 - texto * 0.3, nivel.cota + texto * 0.2)],
                                  "Paredes", None, texto=rotulo, altura=texto))
    return saida


def cena(p, cat, v, escala: int, detalhe: str, cache: dict | None = None) -> list:
    """Traços no plano da vista, em metros."""
    g = _guardada(p, cat, v, cache)
    tam = planta.tamanho_simbolo(escala)
    texto = 2.2 * escala / 1000.0
    out = []
    for camada, ident, aneis in g["cheios"]:
        out.append(planta.Traco("poligono", aneis[0], camada, ident, "tampa", fechado=True,
                                extra={"cortado": True, "furos": aneis[1:]}))
    for linha in isometrica._juntar(g["paredes"]):
        out.append(planta.Traco("linha", linha, "Paredes", None))
    for ident, camada, segmentos in [*g["pecas"], *g["vaos"], *g["dutos"]]:
        for linha in isometrica._juntar(segmentos):
            out.append(planta.Traco("linha", linha, camada, ident))
    letras, ff = planta.letras_de_comando(p), planta.fase_fase(p)
    for ident, onde in g["pontos"]:
        e = p.elemento(ident)
        ate_x = onde[0]
        for tipo, pontos, cheio in isometrica._simbolo(p, cat, g, e, onde, tam, ff):
            ate_x = max(ate_x, *(x for x, _ in pontos))
            out.append(planta.Traco(tipo, pontos, e.camada, ident, "camada" if cheio else None,
                                    fechado=tipo == "poligono"))
        rotulo = (str(e.params.get("nome_qd") or "") if e.tipo == "quadro"
                  else planta.rotulo_do_ponto(cat, e, detalhe, letras))
        if rotulo and detalhe != "baixo":
            meia = len(rotulo) * texto * 0.3
            out.append(planta.Traco("texto", [(ate_x + texto * 0.2 + meia, onde[1])], e.camada, ident, texto=rotulo,
                                    altura=texto))
    return out + _niveis(p, g["usados"], out, texto)
