# SPDX-License-Identifier: GPL-3.0-or-later
"""Planta de um pavimento como primitivas (sem Qt) e escolha de itens pelo ponto ou pela janela."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from ..modelo import eletrodutos as ed
from ..modelo import esquadrias
from ..modelo import estrutura
from ..modelo import geometria as geo
from ..modelo import juncoes
from ..modelo import vistas
from . import simbolos

DETALHES = ["baixo", "médio", "alto"]
ESCALAS = [20, 25, 50, 75, 100, 125, 200]
SIMBOLO_MM = 5.0              # tamanho do símbolo no papel


@dataclass
class Traco:
    tipo: str                 # "linha" | "poligono" | "texto"
    pontos: list
    camada: str
    item: str | None = None
    preencher: str | None = None   # "camada" (cor cheia) | "parede" | "ambiente" | "branco"
    texto: str = ""
    altura: float = 0.0            # altura do texto em metros
    fechado: bool = False
    extra: dict = field(default_factory=dict)


def tamanho_simbolo(escala: int) -> float:
    return SIMBOLO_MM * escala / 1000.0


def _visiveis(projeto):
    return {c.nome for c in projeto.camadas if c.visivel}


def _selecionaveis(projeto):
    return {c.nome for c in projeto.camadas if c.visivel and not c.travada}


def _num(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def retangulo_abertura(w, ab, folga: float = 0.0):
    ux, uy, _ = geo.eixo(w)
    nx, ny = -uy, ux
    e = w.espessura / 2 + folga
    pts = []
    for s, lado in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
        t = ab.centro + s * ab.largura / 2
        pts.append((w.x1 + ux * t + nx * e * lado, w.y1 + uy * t + ny * e * lado))
    return pts


def _aneis(geom):
    for p in getattr(geom, "geoms", [geom]):
        if not p.is_empty and p.geom_type == "Polygon":
            yield list(p.exterior.coords)[:-1]


def recortar_vaos(forma, paredes, aberturas):
    """Tira da geometria os vãos das aberturas das paredes dadas."""
    ids = {w.id: w for w in paredes}
    vaos = [Polygon(retangulo_abertura(ids[a.parede], a, 0.002)) for a in aberturas if a.parede in ids]
    return forma.difference(unary_union(vaos)) if vaos else forma


def _esquadria(w, ab):
    """Só as linhas do símbolo (o tracejado vem de esquadrias.desenho)."""
    return [linha for linha, _ in esquadrias.desenho(w, ab)]


def centro_simbolo(cat, e, tam: float):
    """Elementos presos na parede têm o símbolo deslocado para fora dela."""
    if e.parede is None:
        return e.x, e.y
    a = math.radians(e.angulo)
    return e.x - math.sin(a) * tam / 2, e.y + math.cos(a) * tam / 2


SIGLAS = {"fase": "F", "neutro": "N", "PE": "T", "retorno": "R", "paralelo": "P"}
LEGENDA_FIOS = "F fase · N neutro · T terra (PE) · R retorno · P paralelo (viajante)"


def notacao(condutores) -> str:
    """«C1 1F 1N 1T | C2 …» para os condutores de um eletroduto."""
    grupos = {}
    for c in condutores:
        g = grupos.setdefault(c.circuito, {})
        g[c.funcao] = g.get(c.funcao, 0) + 1
    return " | ".join(f"{nome} " + " ".join(f"{g[f]}{s}" for f, s in SIGLAS.items() if f in g)
                      for nome, g in grupos.items())


def percurso_em_planta(projeto, cat, d, tam: float) -> list:
    """Pontos 2D do eletroduto. Curva: a calculada, de caixa a caixa. Trecho antigo: do centro dos símbolos."""
    if d.curva is not None:
        return ed.pontos_em_planta(projeto, d)           # a curva desenhada é a curva calculada
    a, b = projeto.elemento(d.origem), projeto.elemento(d.destino)
    meio = [(v[0], v[1]) for v in d.vertices]
    pts = [centro_simbolo(cat, a, tam), *meio, centro_simbolo(cat, b, tam)]
    limpos = [pts[0]]
    for q in pts[1:-1]:
        if all(math.dist(q, r) > 0.02 for r in (limpos[-1], (a.x, a.y), (b.x, b.y))):
            limpos.append(q)
    return limpos + [pts[-1]]


SECAO_SUBENTENDIDA = 1.5       # mm²: a norma só manda escrever as outras
DIAMETRO_SUBENTENDIDO = 20     # mm: o menor que o programa usa; a legenda da folha diz isso
LEGENDA_TRACOS = (("fase", "fase"), ("neutro", "neutro"), ("retorno", "retorno"), ("PE", "terra (PE)"))
LEGENDA_OMITIDOS = (f"Em cima, o circuito; embaixo, a seção em mm². Sem indicação: 1,5 mm² e eletroduto de "
                    f"ø{DIAMETRO_SUBENTENDIDO} mm.")


def numero_do_circuito(nome: str) -> str:
    """«C12» vira «12», como a norma escreve; outros nomes ficam inteiros."""
    return nome[1:] if nome[:1].upper() == "C" and nome[1:].isdigit() else nome


def letras_de_comando(projeto) -> dict:
    """{id: letras} das luzes e dos interruptores. shortcut: a letra vem da ordem dos comandos e muda se um anterior
    for desfeito; guardar no projeto se alguém precisar dela fixa."""
    out: dict = {}
    for k, c in enumerate(projeto.comandos):
        letra = chr(97 + k % 26) * (k // 26 + 1)
        for ident in dict.fromkeys((*c.luzes, *c.interruptores)):
            out[ident] = (out[ident] + " " if ident in out else "") + letra
    return out


def fase_fase(projeto) -> set:
    """Circuitos cujas tomadas levam os dois traços de fase/fase."""
    return {c.nome for c in projeto.circuitos if c.ligacao == "F-F"}


def rotulo_do_ponto(cat, e, detalhe: str, letras: dict, altura=None) -> str:
    """Letra do comando, -circuito- e potência, como a norma pede ao lado do símbolo; ``altura``: a da vista."""
    partes = []
    if e.tipo == "ponto_forca":                       # o símbolo é um só: a sigla diz qual é o aparelho
        partes.append(simbolos.SIGLAS_DE_APARELHO.get(e.params.get("aparelho"), ""))
    partes.append(letras.get(e.id, ""))
    if e.params.get("circuito"):
        partes.append(f"-{numero_do_circuito(str(e.params['circuito']))}-")
    ficha = cat[e.tipo] if e.tipo in cat else None
    tomada = ficha is not None and (ficha["categoria"] == "Tomadas" or e.tipo == "interruptor_tomada")
    watts = float(e.params.get("potencia") or 0)
    if detalhe != "baixo" and watts and ficha and ficha["categoria"] in ("Tomadas", "Comandos", "Iluminação") \
            and not (tomada and watts == 100):        # 100 VA é o que a norma deixa subentendido na tomada
        nome = next((q["rotulo"] for q in ficha["params"] if q["key"] == "potencia"), "")
        partes.append(f"{watts:g}".replace(".", ",") + ("VA" if "VA" in nome else "W"))
    if detalhe == "alto":
        partes.append(f"h={_num(float(e.params.get('altura', 0.0)) if altura is None else altura)}")
    if ficha is None:
        partes.append(f"tipo ausente: {e.tipo}")
    return " ".join(x for x in partes if x)


def direcao_em(linhas, ponto) -> tuple:
    """Direção (unitária, para a direita) do segmento mais perto do ponto."""
    segmentos = [(a, b) for linha in linhas for a, b in zip(linha, linha[1:]) if math.dist(a, b) > 1e-9]
    if not segmentos:
        return 1.0, 0.0
    a, b = min(segmentos, key=lambda s: LineString(s).distance(Point(ponto)))
    c = math.dist(a, b)
    x, y = (b[0] - a[0]) / c, (b[1] - a[1]) / c
    return (-x, -y) if x < -1e-6 or (abs(x) <= 1e-6 and y < 0) else (x, y)


def tracos_dos_condutores(funcoes, passo: float, h: float) -> tuple:
    """([linhas], largura): os traços da NBR 5444 ao longo de uma linha em y = 0, começando em x = 0. Fase cruza;
    neutro cruza com um gancho; retorno (e o paralelo, que é um retorno entre interruptores) fica de um lado só;
    proteção fica de um lado, com a barra em cima."""
    linhas, x = [], 0.0
    ordem = {"neutro": 0, "fase": 1, "paralelo": 2, "retorno": 3, "PE": 4}
    for k, funcao in enumerate(sorted(funcoes, key=ordem.get)):
        if k:
            x += passo
        if funcao == "neutro":
            x += 0 if not k else passo * 0.6
            linhas.append([(x - passo * 0.7, h), (x, h), (x, -h)])
        elif funcao == "PE":
            x += passo * 0.6 if k else 0
            linhas += [[(x, 0), (x, h)], [(x - passo * 0.6, h), (x + passo * 0.6, h)]]
        else:
            linhas.append([(x, h), (x, -h if funcao == "fase" else 0)])
    return linhas, x


def _por_circuito(f, did) -> list:
    """[(circuito, [funções], [seções])] dos condutores do trecho."""
    grupos: dict = {}
    for c, secao in zip(f.por_duto.get(did, []), f.secoes.get(did, [])):
        g = grupos.setdefault(c.circuito, ([], []))
        g[0].append(c.funcao)
        g[1].append(secao)
    return [(nome, *g) for nome, g in grupos.items()] + f.alimentadores.get(did, [])


def condutores(f, d, meio, direcao, tam: float) -> list:
    """Os traços dos condutores sobre o eletroduto ``d``, centrados em ``meio``."""
    grupos = _por_circuito(f, d.id)
    passo, h, linhas, x0 = tam * 0.2, tam * 0.3, [], 0.0
    for _, funcoes, _ in grupos:
        desenho, largura = tracos_dos_condutores(funcoes, passo, h)
        linhas += [[(x + x0, y) for x, y in linha] for linha in desenho]
        x0 += largura + passo * 3
    tx, ty = direcao
    desloca = (x0 - passo * 3) / 2
    return [Traco("linha", [(meio[0] + (x - desloca) * tx - y * ty, meio[1] + (x - desloca) * ty + y * tx)
                            for x, y in linha], d.camada, d.id, extra={"condutor": True}) for linha in linhas]


def texto_do_duto(f, did, detalhe: str) -> tuple:
    """(número do circuito, seção e diâmetro) do trecho; o segundo pode ser vazio."""
    grupos = _por_circuito(f, did)
    secoes = sorted({s for _, _, g in grupos for s in g} - {SECAO_SUBENTENDIDA})
    embaixo = "/".join(f"{s:g}".replace(".", ",") for s in secoes)
    if f.diametro.get(did, DIAMETRO_SUBENTENDIDO) != DIAMETRO_SUBENTENDIDO or detalhe == "alto":
        embaixo += f" ø{f.diametro[did]}"
    return " | ".join(numero_do_circuito(nome) for nome, _, _ in grupos), embaixo.strip() if grupos or detalhe == "alto" else ""


def _aparar(pts, centro, raio) -> list:
    """Tira do começo do percurso o que fica dentro do símbolo: lá dentro, um risco muda o que o símbolo diz."""
    k = next((i for i, q in enumerate(pts) if math.dist(q, centro) > raio), None)
    if not k:                                           # já começa fora, ou cabe inteiro dentro
        return pts
    dentro, fora = pts[k - 1], pts[k]
    for _ in range(30):                                 # bisseção: a borda entre os dois pontos
        meio = ((dentro[0] + fora[0]) / 2, (dentro[1] + fora[1]) / 2)
        dentro, fora = (dentro, meio) if math.dist(meio, centro) > raio else (meio, fora)
    return [fora, *pts[k:]]


# símbolos redondos e vazados, e o raio deles
_RAIOS = {"luz": 0.4, "arandela": 0.3, "interruptor": 0.24, "caixa": 0.34, "pulsador": 0.26, "minuteria": 0.36}


def _raio(cat, e, tam) -> float:
    return _RAIOS.get(cat[e.tipo]["simbolo"], 0.0) * tam if e.tipo in cat else 0.0


def _meio_do_percurso(pts):
    total = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    anda = total / 2
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        if d >= anda and d > 0:
            t = anda / d
            return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        anda -= d
    return pts[0]


def _eletrodutos(projeto, cat, pav, tam, texto, detalhe, vis):
    desta = [d for d in projeto.eletrodutos if d.pav == pav and d.camada in vis
             and projeto.elemento(d.origem) and projeto.elemento(d.destino)]
    if not desta:
        return []
    from ..calculo.circuitos import ErroCalculo
    from ..calculo.fiacao import calcular_fiacao
    try:                                              # «baixo» não escreve a notação: não precisa da fiação
        f = None if detalhe == "baixo" else calcular_fiacao(projeto, cat)
    except ErroCalculo:
        f = None
    out = []
    for d in desta:
        pts = percurso = percurso_em_planta(projeto, cat, d, tam)
        if d.curva is not None:                        # num ponto de parede, a linha chega até o símbolo dele
            a, b = projeto.elemento(d.origem), projeto.elemento(d.destino)
            ate_a = [centro_simbolo(cat, a, tam)] if a.parede is not None else []
            ate_b = [centro_simbolo(cat, b, tam)] if b.parede is not None else []
            pts = ate_a + list(pts) + ate_b
        a, b = projeto.elemento(d.origem), projeto.elemento(d.destino)
        pts = _aparar(pts, centro_simbolo(cat, a, tam), _raio(cat, a, tam))
        pts = _aparar(pts[::-1], centro_simbolo(cat, b, tam), _raio(cat, b, tam))[::-1]
        out.append(Traco("linha", pts, d.camada, d.id))     # cheia: teto ou parede. Tracejada seria piso
        if detalhe == "baixo" or f is None:
            continue
        meio = _meio_do_percurso(percurso)
        tx, ty = direcao_em([percurso], meio)
        out += condutores(f, d, meio, (tx, ty), tam)
        altura = texto * 0.85
        for lado, rotulo in zip((1, -1), texto_do_duto(f, d.id, detalhe)):     # circuito em cima, seção embaixo
            if rotulo:
                longe = tam * 0.36 + altura * 0.5 * abs(tx) + len(rotulo) * altura * 0.3 * abs(ty)
                out.append(Traco("texto", [(meio[0] - ty * longe * lado, meio[1] + tx * longe * lado)], d.camada,
                                 d.id, texto=rotulo, altura=altura, extra={"fiacao": True}))
    return out


def _afastar_anotacoes(tracos) -> list:
    """Anotações de condutores que se cobririam sobem, uma de cada vez, até achar lugar; as outras não saem do
    lugar."""
    postas: list = []
    for t in tracos:
        if not t.extra.get("fiacao"):
            continue
        (x, y), = t.pontos
        meia, alta = len(t.texto) * t.altura * 0.3, t.altura * 0.5
        for degrau in range(40):
            ny = y + (degrau // 2 + 1) * t.altura * 1.1 * (1 if degrau % 2 else -1) if degrau else y
            if not any(min(x + meia, b[2]) - max(x - meia, b[0]) > 0.01
                       and min(ny + alta, b[3]) - max(ny - alta, b[1]) > 0.01 for b in postas):
                break
        t.pontos = [(x, ny)]
        postas.append((x - meia, ny - alta, x + meia, ny + alta))
    return tracos


def primitivas_elemento(cat, e, tam: float, ff=()):
    """Primitivas do símbolo em coordenadas do mundo: (tipo, pontos, preenchido). ``ff``: circuitos fase/fase."""
    if e.tipo == "painel_fv":
        prims, escala = simbolos.prims_solar(e.params), 1.0
    else:
        nome = cat[e.tipo]["simbolo"] if e.tipo in cat else None
        prims, escala = simbolos.primitivas(
            nome, {**e.params, "fase_fase": e.params.get("circuito") in ff}) if nome else [("C", 0, 0, 0.35, False)], tam
    cx, cy = centro_simbolo(cat, e, tam)
    c, s = math.cos(math.radians(e.angulo)), math.sin(math.radians(e.angulo))

    def f(x, y):
        x, y = x * escala, y * escala
        return cx + x * c - y * s, cy + x * s + y * c
    for p in prims:
        if p[0] == "L" and len(p) > 2:                  # letra: fica em pé em qualquer parede
            (lx, ly), (wx, wy) = p[2], f(*p[2])
            yield "linha", [(wx + (x - lx) * escala, wy + (y - ly) * escala) for x, y in p[1]], False
        elif p[0] == "L":
            yield "linha", [f(*q) for q in p[1]], False
        elif p[0] == "P":
            yield "poligono", [f(*q) for q in p[1]], p[2]
        elif p[0] == "C":
            yield "poligono", [f(p[1] + p[3] * math.cos(k * math.pi / 12), p[2] + p[3] * math.sin(k * math.pi / 12))
                               for k in range(24)], p[4]
        elif p[0] == "A":
            _, ax, ay, r, a0, a1 = p
            yield "linha", [f(ax + r * math.cos(math.radians(a0 + (a1 - a0) * i / 12)),
                              ay + r * math.sin(math.radians(a0 + (a1 - a0) * i / 12))) for i in range(13)], False


def _sapatas(projeto, pav, texto, vis) -> list:
    out = []
    for s in projeto.sapatas:
        if s.pav != pav or s.camada not in vis:
            continue
        c = estrutura.contorno(s)
        out.append(Traco("linha", c + c[:1], s.camada, s.id, extra={"tracejada": True}))
        onde = (s.x, min(y for _, y in c) - texto * 0.8)
        out.append(Traco("texto", [onde], s.camada, s.id, texto=s.nome, altura=texto))
    return out


def _pilares(projeto, pav, texto, vis) -> list:
    out = []
    for x in projeto.pilares:
        if x.pav != pav or x.camada not in vis:
            continue
        c = estrutura.contorno(x)
        out.append(Traco("poligono", c, x.camada, x.id, "parede", fechado=True))
        onde = (max(q for q, _ in c) + len(x.nome) * texto * 0.3 + texto * 0.2, max(q for _, q in c) + texto * 0.5)
        out.append(Traco("texto", [onde], x.camada, x.id, texto=x.nome, altura=texto))
    return out


def _cm(metros) -> str:
    return f"{round(metros * 100, 1):g}".replace(".", ",")


def _vigas(projeto, pav, texto, vis) -> list:
    """Duas linhas tracejadas: a viga está acima do plano em que a planta é cortada."""
    out = []
    for v in projeto.vigas:
        if v.pav != pav or v.camada not in vis:
            continue
        a, b, c, d = estrutura.contorno(v)
        for lado in ((a, b), (d, c)):
            out.append(Traco("linha", list(lado), v.camada, v.id, extra={"tracejada": True}))
        rotulo = f"{v.nome} {_cm(v.largura)}×{_cm(v.altura)}"
        meio = ((v.x1 + v.x2) / 2, (v.y1 + v.y2) / 2)
        comprimento = math.dist((v.x1, v.y1), (v.x2, v.y2))
        nx, ny = -(v.y2 - v.y1) / comprimento, (v.x2 - v.x1) / comprimento
        if ny < -1e-9 or (abs(ny) <= 1e-9 and nx < 0):
            nx, ny = -nx, -ny                                   # em cima; numa viga em pé, à direita
        longe = v.largura / 2 + abs(nx) * len(rotulo) * texto * 0.3 + texto * 0.8
        out.append(Traco("texto", [(meio[0] + nx * longe, meio[1] + ny * longe)], v.camada, v.id, texto=rotulo,
                         altura=texto))
    return out


def _lajes(projeto, pav, tam, texto, vis) -> list:
    """Só o contorno, em traço fino: o que está embaixo continua à vista."""
    out = []
    for x in projeto.lajes:
        if x.pav != pav or x.camada not in vis:
            continue
        c = estrutura.contorno(x)
        out.append(Traco("linha", c + c[:1], x.camada, x.id, extra={"largura": 0.13}))
        forma = Polygon(c)
        meio = forma.representative_point()
        onde = (meio.x, meio.y + 1.6 * tam)                     # acima do ponto de luz do centro
        if not forma.contains(Point(onde)):
            onde = (meio.x, meio.y)
        out.append(Traco("texto", [onde], x.camada, x.id, texto=f"{x.nome} h={_cm(x.espessura)}", altura=texto))
    return out


def _linhas_de_corte(projeto, tam, vis) -> list:
    """A linha de cada corte, com setas para o lado que se olha e a letra nas duas pontas; some junto com os eixos."""
    camada = next((c.nome for c in projeto.camadas if (c.origem or c.nome) == "Eixos"), "Eixos")
    out = []
    if camada not in vis:
        return out
    marca = {"linha_de_corte": True}
    from . import frontal                                   # importação tardia: o desenho frontal usa a planta
    for v in projeto.vistas:
        if v.tipo != "corte":
            continue
        corte = frontal.Corte(v)
        a, b = corte.ponto(0, 0), corte.ponto(corte.comprimento, 0)
        out.append(Traco("linha", [a, b], camada, None, extra={**marca, "tracejada": True}))
        nx, ny = corte.adiante
        tx, ty = corte.ao_longo
        for x, y in (a, b):
            ponta = (x + nx * tam * 1.2, y + ny * tam * 1.2)
            out.append(Traco("linha", [(x, y), ponta], camada, None, extra={**marca, "largura": 0.5}))
            asa = tam * 0.3
            out.append(Traco("poligono", [ponta, (ponta[0] - nx * asa + tx * asa * 0.6,
                                                  ponta[1] - ny * asa + ty * asa * 0.6),
                                          (ponta[0] - nx * asa - tx * asa * 0.6,
                                           ponta[1] - ny * asa - ty * asa * 0.6)],
                             camada, None, "camada", fechado=True, extra=dict(marca)))
            out.append(Traco("texto", [(ponta[0] + nx * tam * 0.6, ponta[1] + ny * tam * 0.6)], camada, None,
                             texto=vistas.opcao(v, "letra"), altura=tam * 0.7, extra={**marca, "min_px": 10}))
    return out


def cena(projeto, cat, pav, escala: int = 50, detalhe: str = "médio", camadas: set | None = None) -> list:
    """``camadas``: as que entram; None: as ligadas na tela de desenho."""
    vis = _visiveis(projeto) if camadas is None else set(camadas)
    tam = tamanho_simbolo(escala)
    texto = 2.2 * escala / 1000.0
    out = []
    paredes = projeto.paredes_do(pav)
    ids_paredes = {w.id for w in paredes}
    if "Ambientes" in vis or any(m.camada in vis for m in projeto.ambientes):
        for s in geo.ambientes(paredes, [m for m in projeto.ambientes if m.pav == pav]):
            camada = projeto.ambiente(s.marca).camada if s.marca else "Ambientes"
            if camada not in vis:
                continue
            rotulo = f"{s.nome or 'Ambiente'}  {_num(s.area)} m²"
            base = projeto.ambiente(s.marca) if s.marca else None
            ancora = (base.x, base.y) if base else s.centro
            ancora = (ancora[0], ancora[1] - 1.6 * tam)               # abaixo do ponto de luz central
            if detalhe == "alto" and s.uso != "seco":
                rotulo += f"  ({s.uso})"
            out.append(Traco("poligono", s.contorno, camada, None, "ambiente", fechado=True))
            out.append(Traco("texto", [ancora], camada, s.marca, texto=rotulo, altura=texto,
                             extra={"min_px": 10}))
    out += _sapatas(projeto, pav, texto, vis)                       # embaixo de tudo o mais
    mostradas = [w for w in paredes if w.camada in vis]
    juntas = juncoes.poligonos(mostradas)                          # cantos acabados em qualquer ângulo
    if detalhe == "baixo":
        for w in mostradas:
            out.append(Traco("linha", [(w.x1, w.y1), (w.x2, w.y2)], w.camada, w.id, extra={"grossa": True}))
    else:
        for camada in dict.fromkeys(w.camada for w in mostradas):         # desenho: uma peça unida por camada
            desta = [w for w in mostradas if w.camada == camada]
            forma = recortar_vaos(juncoes.unir([juntas[w.id] for w in desta if w.id in juntas]), desta,
                                  projeto.aberturas)
            for parte in getattr(forma, "geoms", [forma]):
                if not parte.is_empty and parte.geom_type == "Polygon":
                    out.append(Traco("poligono", list(parte.exterior.coords)[:-1], camada, None, "parede",
                                     fechado=True,
                                     extra={"furos": [list(f.coords)[:-1] for f in parte.interiors]}))
        for w in mostradas:                                        # por parede: seleção, janela e destaque
            forma = recortar_vaos(juntas.get(w.id, Polygon()), [w], projeto.aberturas)
            for anel in _aneis(forma):
                out.append(Traco("poligono", anel, w.camada, w.id, "parede", fechado=True,
                                 extra={"so_selecao": True}))
    for ab in projeto.aberturas:
        if ab.parede not in ids_paredes or ab.camada not in vis:
            continue
        w = projeto.parede(ab.parede)
        for linha, tracejada in esquadrias.desenho(w, ab):
            out.append(Traco("linha", linha, ab.camada, ab.id, extra={"tracejada": True} if tracejada else {}))
    for e in projeto.eixos:
        if e.camada not in vis:
            continue
        a, b = (e.x1, e.y1), (e.x2, e.y2)
        c = math.dist(a, b)
        raio = tam * 0.6
        centro = (a[0] - (b[0] - a[0]) / c * raio, a[1] - (b[1] - a[1]) / c * raio)   # bolinha antes do começo
        bolinha = [(centro[0] + raio * math.cos(k * math.pi / 12), centro[1] + raio * math.sin(k * math.pi / 12))
                   for k in range(24)]
        out.append(Traco("linha", [a, b], e.camada, e.id, extra={"tracejada": True}))
        out.append(Traco("poligono", bolinha, e.camada, e.id, fechado=True))
        out.append(Traco("texto", [centro], e.camada, e.id, texto=e.nome, altura=raio, extra={"min_px": 9}))
    out += _lajes(projeto, pav, tam, texto, vis)
    out += _vigas(projeto, pav, texto, vis)
    out += _pilares(projeto, pav, texto, vis)                       # por cima das paredes
    out += _linhas_de_corte(projeto, tam, vis)
    out += _afastar_anotacoes(_eletrodutos(projeto, cat, pav, tam, texto, detalhe, vis))
    letras, ff = letras_de_comando(projeto), fase_fase(projeto)
    for e in projeto.elementos:
        if e.pav != pav or e.camada not in vis:
            continue
        for tipo, pts, cheio in primitivas_elemento(cat, e, tam, ff):
            out.append(Traco(tipo, pts, e.camada, e.id, "camada" if cheio else None, fechado=tipo == "poligono"))
        cx, cy = centro_simbolo(cat, e, tam)
        rotulo = rotulo_do_ponto(cat, e, detalhe, letras)
        if rotulo:                                     # o texto é centrado: começa logo depois do símbolo
            para_a_esquerda = e.parede is not None and math.sin(math.radians(e.angulo)) > 0.5
            longe = (tam * 0.6 + len(rotulo) * texto * 0.3) * (-1 if para_a_esquerda else 1)   # fora da parede
            out.append(Traco("texto", [(cx + longe, cy)], e.camada, e.id,
                             texto=rotulo, altura=texto))
    return out


def escolher(projeto, cat, pav, ponto, tol: float, escala: int = 50, depois_de: str | None = None) -> str | None:
    """Item mais ao topo sob o ponto: elemento, abertura, parede, marca de ambiente e, por último, fundo.
    ``depois_de``: o que já está selecionado; num segundo clique no mesmo ponto vem o eletroduto em pé que ele
    esconde (sem comprimento em planta)."""
    ok = _selecionaveis(projeto)
    tam = tamanho_simbolo(escala)
    cand = []
    for e in projeto.elementos:
        if e.pav == pav and e.camada in ok:
            d = min(math.dist(ponto, centro_simbolo(cat, e, tam)), math.dist(ponto, (e.x, e.y)))
            if d <= max(tam / 2, tol):
                cand.append((d, e.id))
    if cand:
        if depois_de in {i for _, i in cand}:
            for d in projeto.eletrodutos:
                if (d.pav == pav and d.camada in ok and depois_de in (d.origem, d.destino)
                        and projeto.elemento(d.origem) and projeto.elemento(d.destino)
                        and ed.comprimento_horizontal(projeto, d) < 0.02):
                    return d.id
        return min(cand)[1]
    for d in projeto.eletrodutos:
        if d.pav == pav and d.camada in ok and projeto.elemento(d.origem) and projeto.elemento(d.destino):
            pts = percurso_em_planta(projeto, cat, d, tam)
            dist = min(geo.distancia_segmento(ponto, a, b) for a, b in zip(pts, pts[1:]))
            if dist <= tol:
                cand.append((dist, d.id))
    if cand:
        return min(cand)[1]
    paredes = {w.id: w for w in projeto.paredes_do(pav)}
    for ab in projeto.aberturas:
        w = paredes.get(ab.parede)
        if w and ab.camada in ok and Polygon(retangulo_abertura(w, ab)).distance(Point(ponto)) <= tol / 2:
            return ab.id
    for x in projeto.pilares:
        if x.pav == pav and x.camada in ok and Polygon(estrutura.contorno(x)).distance(Point(ponto)) <= tol / 2:
            return x.id
    # viga e laje se escolhem pela linha desenhada: o meio da parede e o miolo da laje continuam livres
    for v in projeto.vigas:
        if v.pav == pav and v.camada in ok:
            a, b, c, d = estrutura.contorno(v)
            if min(geo.distancia_segmento(ponto, a, b), geo.distancia_segmento(ponto, d, c)) <= tol / 2:
                return v.id
    no_corpo = any(w.camada in ok and geo.distancia_segmento(ponto, (w.x1, w.y1), (w.x2, w.y2))
                   < w.espessura / 2 - 0.001 for w in paredes.values())
    for x in projeto.lajes:
        if x.pav == pav and x.camada in ok and not no_corpo \
                and Polygon(estrutura.contorno(x)).exterior.distance(Point(ponto)) <= tol / 2:
            return x.id
    for w in paredes.values():
        if w.camada in ok and geo.distancia_segmento(ponto, (w.x1, w.y1), (w.x2, w.y2)) <= w.espessura / 2 + tol:
            cand.append((geo.distancia_segmento(ponto, (w.x1, w.y1), (w.x2, w.y2)), w.id))
    if cand:
        return min(cand)[1]
    for e in projeto.eixos:
        if e.camada in ok and geo.distancia_segmento(ponto, (e.x1, e.y1), (e.x2, e.y2)) <= tol:
            return e.id
    for s in reversed(projeto.sapatas):
        if s.pav == pav and s.camada in ok and Polygon(estrutura.contorno(s)).distance(Point(ponto)) <= tol:
            return s.id
    for m in projeto.ambientes:
        if m.pav == pav and m.camada in ok and math.dist(ponto, (m.x, m.y)) <= max(tam, tol):
            return m.id
    return None


def escolher_fundo(projeto, pav, ponto, tol: float) -> str | None:
    from ..arquivos import fundos
    ok = _selecionaveis(projeto)
    for f in reversed(projeto.fundos):
        if f.pav != pav or f.travado or f.camada not in ok:
            continue
        if f.tipo == "imagem" and Polygon(fundos.cantos(f)).covers(Point(ponto)):
            return f.id
        if f.tipo == "dxf" and any(geo.distancia_segmento(ponto, a, b) <= tol
                                   for a, b in geo.IndiceSnap(fundos.segmentos(projeto, f)).perto(ponto, tol)):
            return f.id
    return None


def na_janela(tracos, a, b, cruzando: bool) -> list:
    """Itens dentro da janela. ``cruzando``: basta tocar; senão precisa estar inteiro dentro."""
    area = box(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
    geoms: dict = {}
    for t in tracos:
        if t.item and t.tipo != "texto":
            g = LineString(t.pontos + ([t.pontos[0]] if t.fechado else []))
            geoms.setdefault(t.item, []).append(g)
    teste = (lambda g: area.intersects(g)) if cruzando else (lambda g: area.covers(g))
    junta = any if cruzando else all
    return [i for i, gs in geoms.items() if junta(teste(g) for g in gs)]
