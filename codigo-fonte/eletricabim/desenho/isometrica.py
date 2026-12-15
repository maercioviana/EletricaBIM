# SPDX-License-Identifier: GPL-3.0-or-later
"""A cena do isométrico e da perspectiva (sem Qt): paredes, piso, pontos na altura deles, quadros e eletrodutos.

O que não depende da escala (sólidos e o que fica escondido) é calculado uma vez e guardado no ``cache``; os
símbolos e rótulos, de tamanho fixo no papel, são postos a cada chamada."""
from __future__ import annotations

import copy
import math

from ..calculo.circuitos import ErroCalculo
from ..calculo.fiacao import calcular_fiacao
from ..modelo import eletrodutos as ed
from ..modelo import estrutura
from ..modelo import geometria as geo
from ..modelo import vistas
from . import ocultas, planta, simbolos, solidos

ESCONDIDA_MM = 0.13                # linha da instalação atrás de uma parede
FINA_MM = 0.13
AFASTAMENTO = 0.02                 # m: o ponto preso fica este tanto à frente da face, para ela não o tapar
_CAMADA_PAREDES = "Paredes"


PARCIAL = ("Neste ângulo só as medidas verticais saem na escala; nos eixos x e y elas mudam. Para medir nos três "
           "eixos, use um dos quatro cantos.")


SEM_ESCALA = ("Com esta inclinação nenhuma medida sai na escala. Para medir, escolha um dos quatro cantos em «Olhando "
              "do», que volta ao isométrico.")


def nos_eixos(v) -> bool:
    """Só nos quatro cantos (45°, 135°, 225° e 315°) os três eixos saem na mesma escala."""
    return na_inclinacao(v) and abs((vistas.opcao(v, "giro") - 45.0 + 45.0) % 90.0 - 45.0) < 0.01


def na_inclinacao(v) -> bool:
    """Com a inclinação do isométrico; em outra, nem as verticais saem na escala."""
    return abs(vistas.opcao(v, "inclinacao") - vistas.INCLINACAO_ISOMETRICA) < 0.01


def texto_da_escala(v, escala: int) -> str:
    """O que se escreve ao lado do título."""
    if v is not None and (v.tipo == "perspectiva" or v.tipo == "isometrica" and not na_inclinacao(v)):
        return "sem escala"
    complemento = "" if v is None or v.tipo != "isometrica" else " nos eixos" if nos_eixos(v) else " nas verticais"
    return f"esc. 1:{escala}{complemento}"


def aviso_da_escala(v) -> str:
    """Por que não se mede no desenho; vazio se os três eixos estão na escala."""
    if v.tipo != "isometrica" or nos_eixos(v):
        return ""
    return PARCIAL if na_inclinacao(v) else SEM_ESCALA


def _pavimentos(p, v) -> list:
    if v.pav:
        return [n for n in p.pavimentos if n.id == v.pav]
    return sorted(p.pavimentos, key=lambda n: n.cota)


def _ancora(p, e) -> tuple:
    """Onde o ponto está no espaço: o preso numa parede, um pouco à frente da face dele."""
    z = p.pavimento(e.pav).cota + float(e.params.get("altura", 0.0))
    if e.parede is None:
        return e.x, e.y, z
    a = math.radians(e.angulo)
    return e.x - math.sin(a) * AFASTAMENTO, e.y + math.cos(a) * AFASTAMENTO, z


def _juntar(segmentos) -> list:
    """Segmentos que se continuam viram uma linha só."""
    linhas: list = []
    for a, b in segmentos:
        if linhas and math.dist(linhas[-1][-1], a) < 1e-4:
            linhas[-1].append(b)
        else:
            linhas.append([a, b])
    return linhas


def _caixa_do_quadro(e, centro) -> list:
    """As faces da caixa do quadro, saindo da parede."""
    largura = float(e.params.get("largura", 0.4))
    altura = float(e.params.get("altura_q", 0.5))
    fundo = float(e.params.get("profundidade", 0.12))
    a = math.radians(e.angulo)
    t, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    de, ate = (0.0, fundo) if e.parede is not None else (-fundo / 2, fundo / 2)
    x, y, z = e.x, e.y, centro

    def canto(s, d, h):
        return (x + t[0] * s + n[0] * d, y + t[1] * s + n[1] * d, z + h)
    w, h = largura / 2, altura / 2
    faces = []
    for pontos, normal in (
            ([(-w, ate, -h), (w, ate, -h), (w, ate, h), (-w, ate, h)], (n[0], n[1], 0.0)),
            ([(w, de, -h), (-w, de, -h), (-w, de, h), (w, de, h)], (-n[0], -n[1], 0.0)),
            ([(w, ate, -h), (w, de, -h), (w, de, h), (w, ate, h)], (t[0], t[1], 0.0)),
            ([(-w, de, -h), (-w, ate, -h), (-w, ate, h), (-w, de, h)], (-t[0], -t[1], 0.0)),
            ([(-w, ate, h), (w, ate, h), (w, de, h), (-w, de, h)], (0.0, 0.0, 1.0)),
            ([(-w, de, -h), (w, de, -h), (w, ate, -h), (-w, ate, -h)], (0.0, 0.0, -1.0))):
        faces.append(solidos.Face([[canto(*q) for q in pontos]], normal))
    return faces


LADOS_DO_REDONDO = 20         # no isométrico: menos faces, menos conta, mesmo desenho na escala do papel


def _prisma(camera, peca, de, ate) -> tuple:
    """(faces, arestas) de uma peça de estrutura entre duas cotas."""
    return prisma_de(camera, estrutura.contorno(peca, LADOS_DO_REDONDO), de, ate,
                     getattr(peca, "forma", "") == "circular")


def prisma_de(camera, c, de, ate, redondo: bool = False) -> tuple:
    """(faces, arestas) do volume de um contorno anti-horário entre duas cotas. No contorno redondo só as
    geratrizes do contorno aparente são desenhadas."""
    lados = list(zip(c, c[1:] + c[:1]))
    faces = []
    for (ax, ay), (bx, by) in lados:
        n = math.hypot(bx - ax, by - ay)
        faces.append(solidos.Face([[(ax, ay, de), (bx, by, de), (bx, by, ate), (ax, ay, ate)]],
                                  ((by - ay) / n, -(bx - ax) / n, 0.0)))
    de_frente = [camera.de_frente(f) for f in faces]
    topo = solidos.Face([[(x, y, ate) for x, y in c]], (0.0, 0.0, 1.0))
    arestas = [((ax, ay, ate), (bx, by, ate)) for (ax, ay), (bx, by) in lados]
    arestas += [((ax, ay, de), (bx, by, de)) for k, ((ax, ay), (bx, by)) in enumerate(lados) if de_frente[k]]
    for k, (x, y) in enumerate(c):
        antes, depois = de_frente[k - 1], de_frente[k]
        if (antes != depois) if redondo else (antes or depois):
            arestas.append(((x, y, de), (x, y, ate)))
    return faces + [topo], arestas


def _esfera(p, v, niveis, camadas) -> tuple:
    """(centro, raio, cota do topo) do que a vista mostra."""
    corte = vistas.opcao(v, "corte") if vistas.opcao(v, "paredes") == "cortadas" else math.inf
    pontos = []
    for nivel in niveis:
        for w in p.paredes:
            if w.pav == nivel.id and w.camada in camadas:
                for x, y in ((w.x1, w.y1), (w.x2, w.y2)):
                    pontos += [(x, y, nivel.cota), (x, y, nivel.cota + min(w.altura, corte))]
        pontos += [(e.x, e.y, nivel.cota + float(e.params.get("altura", 0.0))) for e in p.elementos
                   if e.pav == nivel.id and e.camada in camadas]
        for peca in estrutura.todas(p):
            if peca.pav == nivel.id and peca.camada in camadas:
                de, ate = estrutura.faixa_vertical(p, peca)
                pontos += [(x, y, nivel.cota + z) for x, y in estrutura.contorno(peca, LADOS_DO_REDONDO)
                           for z in (de, ate)]
    if not pontos:
        return (0.0, 0.0, 0.0), 1.0, 0.0
    menor, maior = ([f(q[i] for q in pontos) for i in range(3)] for f in (min, max))
    return tuple((a + b) / 2 for a, b in zip(menor, maior)), max(math.dist(menor, maior) / 2, 0.5), maior[2]


def camera_da_vista(p, v, niveis=None, camadas=None) -> ocultas.Camera:
    """A câmera da vista, com ``alvo``: o centro do que ela mostra, em torno do qual se orbita."""
    esfera = _esfera(p, v, niveis or _pavimentos(p, v), camadas or vistas.camadas(p, v))
    giro, inclinacao = vistas.opcao(v, "giro"), vistas.opcao(v, "inclinacao")
    if v.tipo == "perspectiva":
        camera = ocultas.Perspectiva(giro, inclinacao, vistas.opcao(v, "abertura"), *esfera)
    else:
        camera = ocultas.Camera(giro, inclinacao)
    camera.alvo = esfera[0]
    return camera


def _geometria(p, cat, v) -> dict:
    """Tudo o que não depende da escala."""
    camadas = vistas.camadas(p, v)
    modo = vistas.opcao(v, "paredes")
    transparentes = modo == "transparentes"
    niveis = _pavimentos(p, v)
    camera = camera_da_vista(p, v, niveis, camadas)

    # só as paredes das camadas da vista aparecem e escondem
    recorte = copy.copy(p)
    recorte.paredes = [w for w in p.paredes if w.camada in camadas]
    faces, arestas = [], []
    for nivel in niveis:
        corte = vistas.opcao(v, "corte") if modo == "cortadas" else None
        f, a = solidos.paredes(recorte, nivel.id, corte)
        faces += f
        arestas += a
    pecas = []
    mostrados = {n.id for n in niveis}
    for peca in estrutura.todas(p):
        if peca.pav not in mostrados or peca.camada not in camadas:
            continue
        cota = p.pavimento(peca.pav).cota
        de, ate = estrutura.faixa_vertical(p, peca)
        if modo == "cortadas":                                     # na mesma altura das paredes
            ate = min(ate, vistas.opcao(v, "corte"))
        if ate - de <= 0.005:
            continue
        # 1 mm acima: o topo da peça tapa o topo da parede, que fica na mesma altura
        do_prisma, linhas_ = _prisma(camera, peca, cota + de, cota + ate + 0.001)
        faces += do_prisma
        pecas.append((peca.id, peca.camada, linhas_))
    caixas_dos_quadros = [] if transparentes else [
        f for e in p.elementos if e.tipo == "quadro" and e.pav in mostrados and e.camada in camadas
        for f in _caixa_do_quadro(e, _ancora(p, e)[2])]
    anteparo = ocultas.Anteparo(camera, [] if transparentes else faces + caixas_dos_quadros)

    def plano(q):
        return camera.projetar(q)[:2]

    def dividir(a, b):
        return anteparo.dividir(a, b)

    g = {"camera": camera, "paredes": [], "tampas": [], "piso": [], "salas": [], "pontos": [], "hastes": [],
         "dutos": [], "quadros": {}, "pecas": [], "transparentes": transparentes}
    for ident, camada, linhas_ in pecas:
        g["pecas"].append((ident, camada, [s for a, b in linhas_ for s in dividir(a, b)[0]]))
    for a, b in arestas:
        g["paredes"] += dividir(a, b)[0]                     # das paredes, o escondido não se desenha
    if modo == "cortadas":
        for f in (x for x in faces if x.tampa):
            resto = anteparo.area_visivel(f)
            for parte in getattr(resto, "geoms", [resto]):
                if parte.geom_type == "Polygon" and parte.area > 1e-5:
                    g["tampas"].append(([list(parte.exterior.coords)[:-1],
                                         *[list(i.coords)[:-1] for i in parte.interiors]]))

    if "Ambientes" in camadas:
        for nivel in niveis:
            marcas = [m for m in p.ambientes if m.pav == nivel.id]
            for sala in geo.ambientes(recorte.paredes_do(nivel.id), marcas):
                chao = [(x, y, nivel.cota + 0.002) for x, y in sala.contorno]
                for a, b in zip(chao, chao[1:] + chao[:1]):
                    g["piso"] += dividir(a, b)[0]
                marca = p.ambiente(sala.marca) if sala.marca else None
                onde = (marca.x, marca.y) if marca else sala.centro
                g["salas"].append((sala.nome or "Ambiente", sala.area, plano((onde[0], onde[1], nivel.cota))))

    for e in p.elementos:
        if e.pav not in mostrados or e.camada not in camadas:
            continue
        ancora = _ancora(p, e)
        quadro = e.tipo == "quadro"
        if quadro:
            caixa = _caixa_do_quadro(e, ancora[2])
            de_frente = [f for f in caixa if camera.de_frente(f)]
            visiveis, escondidos_ = [], []
            for a, b in solidos.arestas_de(de_frente):
                a_, b_ = dividir(a, b)
                visiveis += a_
                escondidos_ += b_
            g["quadros"][e.id] = (visiveis, escondidos_)
            a = math.radians(e.angulo)
            fundo = float(e.params.get("profundidade", 0.12))
            avanco = fundo + AFASTAMENTO if e.parede is not None else fundo / 2 + AFASTAMENTO
            ancora = (e.x - math.sin(a) * avanco, e.y + math.cos(a) * avanco, ancora[2])
        oculto = anteparo.esconde(ancora)
        g["pontos"].append((e.id, plano(ancora), oculto, ancora))
        piso = p.pavimento(e.pav).cota
        base = None
        if e.parede is None:
            base = piso
        elif modo == "cortadas" and not quadro:            # acima do corte não há parede desenhada onde ele está
            base = piso + vistas.opcao(v, "corte")
        if vistas.opcao(v, "hastes") and base is not None and e.tipo != "painel_fv" and ancora[2] - base > 0.05:
            pe = (e.x, e.y, base) if e.parede is None else (ancora[0], ancora[1], base)
            g["hastes"].append((e.id, dividir(pe, ancora)))

    for d in p.eletrodutos:
        if d.pav not in mostrados or d.camada not in camadas or not (p.elemento(d.origem) and p.elemento(d.destino)):
            continue
        percurso = ed.pontos(p, d)
        visiveis, escondidos_ = [], []
        for a, b in zip(percurso, percurso[1:]):
            a_, b_ = dividir(a, b)
            visiveis += a_
            escondidos_ += b_
        vistos_ = _juntar(visiveis)
        onde = plano(_meio(percurso))
        if vistas.opcao(v, "ocultas") == "escondida" and not transparentes and vistos_:
            maior = max(vistos_, key=lambda x: sum(math.dist(a, b) for a, b in zip(x, x[1:])))
            onde = _meio_plano(maior)                          # a anotação vai sobre o que aparece
        g["dutos"].append((d.id, vistos_, _juntar(escondidos_), onde))
    return g


def _meio(percurso) -> tuple:
    total = sum(math.dist(a, b) for a, b in zip(percurso, percurso[1:]))
    anda = total / 2
    for a, b in zip(percurso, percurso[1:]):
        d = math.dist(a, b)
        if d >= anda and d > 0:
            return tuple(a[i] + (b[i] - a[i]) * anda / d for i in range(3))
        anda -= d
    return percurso[0]


def _meio_plano(linha) -> tuple:
    total = sum(math.dist(a, b) for a, b in zip(linha, linha[1:]))
    anda = total / 2
    for a, b in zip(linha, linha[1:]):
        d = math.dist(a, b)
        if d >= anda and d > 0:
            return a[0] + (b[0] - a[0]) * anda / d, a[1] + (b[1] - a[1]) * anda / d
        anda -= d
    return linha[0]


def _guardada(p, cat, v, cache) -> dict:
    if cache is None:
        return _geometria(p, cat, v)
    if ("iso", v.id) not in cache:
        cache[("iso", v.id)] = _geometria(p, cat, v)
    return cache[("iso", v.id)]


def escondidos(p, cat, v, cache: dict | None = None) -> int:
    """Quantos pontos estão atrás de alguma parede nesta vista."""
    return sum(1 for _, _, oculto, _ in _guardada(p, cat, v, cache)["pontos"] if oculto)


def _simbolo(p, cat, g, e, onde, tam, ff):
    """Primitivas do ponto no desenho: o símbolo da planta virado para quem olha."""
    if e.tipo == "painel_fv":                              # a pegada dos módulos, deitada no nível deles
        z = p.pavimento(e.pav).cota + float(e.params.get("altura", 0.0))
        a = math.radians(e.angulo)
        for prim in simbolos.prims_solar(e.params):
            pontos = [g["camera"].projetar((e.x + x * math.cos(a) - y * math.sin(a),
                                            e.y + x * math.sin(a) + y * math.cos(a), z))[:2] for x, y in prim[1]]
            yield ("poligono" if prim[0] == "P" else "linha"), pontos, False
        return
    de_pe = copy.copy(e)
    de_pe.x, de_pe.y, de_pe.angulo, de_pe.parede = onde[0], onde[1], 0.0, None
    yield from planta.primitivas_elemento(cat, de_pe, tam, ff)


def cena(p, cat, v, escala: int, detalhe: str, cache: dict | None = None) -> list:
    """Traços no plano do desenho (metros, y para cima)."""
    Traco = planta.Traco
    g = _guardada(p, cat, v, cache)
    camadas = vistas.camadas(p, v)
    como = "igual" if g["transparentes"] else vistas.opcao(v, "ocultas")
    tam = planta.tamanho_simbolo(escala)
    texto = 2.2 * escala / 1000.0
    estilo_paredes = {"clara": True, "largura": FINA_MM} if g["transparentes"] else {}
    out = []
    if _CAMADA_PAREDES in camadas or g["paredes"]:
        for aneis in g["tampas"]:
            out.append(Traco("poligono", aneis[0], _CAMADA_PAREDES, None, "tampa", fechado=True,
                             extra={"furos": aneis[1:]}))
        for linha in _juntar(g["paredes"]):
            out.append(Traco("linha", linha, _CAMADA_PAREDES, None, extra=dict(estilo_paredes)))
    for linha in _juntar(g["piso"]):
        out.append(Traco("linha", linha, "Ambientes", None, extra={"piso": True, "clara": True, "largura": FINA_MM}))
    for ident, camada, segmentos in g["pecas"]:
        for linha in _juntar(segmentos):
            out.append(Traco("linha", linha, camada, ident, extra=dict(estilo_paredes)))
    if vistas.opcao(v, "nomes"):
        for nome, area, onde in g["salas"]:
            rotulo = f"{nome}  {planta._num(area)} m²"
            out.append(Traco("texto", [onde], "Ambientes", None, texto=rotulo, altura=texto))

    def linhas(item, camada, visiveis, atras, **extra):
        for linha in visiveis:
            out.append(Traco("linha", linha, camada, item, extra=dict(extra)))
        if como == "escondida":
            return
        for linha in atras:
            estilo = dict(extra) if como == "igual" else {**extra, "tracejada": True, "largura": ESCONDIDA_MM}
            out.append(Traco("linha", linha, camada, item, extra=estilo))

    fiacao = None
    if detalhe != "baixo" and g["dutos"]:
        try:
            fiacao = calcular_fiacao(p, cat)
        except ErroCalculo:
            fiacao = None
    for ident, visiveis, atras, onde in g["dutos"]:
        d = p.eletroduto(ident)
        linhas(ident, d.camada, visiveis, atras)
        if fiacao is None or (como == "escondida" and not visiveis):
            continue
        out += planta.condutores(fiacao, d, onde, planta.direcao_em(visiveis or atras, onde), tam)
        rotulo = "  ".join(x for x in planta.texto_do_duto(fiacao, ident, detalhe) if x)
        if rotulo:
            out.append(Traco("texto", [(onde[0], onde[1] + tam * 0.5)], d.camada, ident, texto=rotulo,
                             altura=texto * 0.85, extra={"fiacao": True}))

    for ident, (visiveis, atras) in g["hastes"]:
        e = p.elemento(ident)
        linhas(ident, e.camada, _juntar(visiveis), _juntar(atras), haste=True, clara=True, largura=FINA_MM)

    letras, ff = planta.letras_de_comando(p), planta.fase_fase(p)
    for ident, onde, oculto, _ in g["pontos"]:
        e = p.elemento(ident)
        if oculto and como == "escondida":
            continue
        atras = oculto and como == "tracejada"
        ate_x = onde[0]                                   # até onde vai o desenho do ponto: o rótulo começa depois
        if e.tipo == "quadro":
            caixa_v, caixa_o = g["quadros"][ident]
            linhas(ident, e.camada, [list(s) for s in caixa_v], [list(s) for s in caixa_o])
            ate_x = max([x for s in (*caixa_v, *caixa_o) for x, _ in s] or [ate_x])
        else:
            for tipo, pontos, cheio in _simbolo(p, cat, g, e, onde, tam, ff):
                ate_x = max(ate_x, *(x for x, _ in pontos))
                extra = {"tracejada": True, "largura": ESCONDIDA_MM} if atras else {}
                if atras and tipo == "poligono":
                    tipo, pontos = "linha", pontos + pontos[:1]
                out.append(Traco(tipo, pontos, e.camada, ident, "camada" if cheio and not atras else None,
                                 fechado=tipo == "poligono", extra=extra))
        nome = str(e.params.get("nome_qd") or "") if e.tipo == "quadro" else ""
        rotulo = f"{nome} {planta.rotulo_do_ponto(cat, e, detalhe, letras)}".strip()
        if rotulo:
            meia = len(rotulo) * texto * 0.3
            out.append(Traco("texto", [(ate_x + texto * 0.2 + meia, onde[1])], e.camada, ident, texto=rotulo,
                             altura=texto))
    return out
