# SPDX-License-Identifier: GPL-3.0-or-later
"""O projeto em três dimensões, para os outros programas: IFC, IGZ, OBJ, STL e GLB (sem Qt).

Cada item vira uma ``Peca`` feita de prismas (contorno em planta entre duas cotas) e de tubos (percurso e raio). Todos
os formatos saem daqui, então todos mostram a mesma coisa. Metros, Z para cima."""
from __future__ import annotations

import json
import math
import struct
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from shapely.affinity import rotate
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from ..desenho import planta
from ..modelo import eletrodutos as ed
from ..modelo import estrutura, juncoes

AUTOR = "EletricaBIM"
LADOS_DO_TUBO = 8
CAIXA = 0.05                        # m: meia medida da caixa 4x2/4x4 que representa um ponto
# o que casa com os layers que o ArchBIM usa ao mandar a planta em DXF
CAMADAS_DXF = {"Paredes": "PAREDES", "Esquadrias": "ESQUADRIAS", "Pilares": "PILARES", "Vigas": "VIGAS", "Lajes": "LAJES"}


@dataclass
class Peca:
    id: str
    nome: str
    classe: str                     # IFC4
    pav: str
    cor: tuple                      # (r, g, b) de 0 a 1
    camada: str
    prismas: list = field(default_factory=list)      # (Polygon, z0, z1)
    tubos: list = field(default_factory=list)        # ([(x, y, z), ...], raio)
    dados: dict = field(default_factory=dict)        # vai para o IFC como propriedades


def guid(ident: str) -> uuid.UUID:
    """O mesmo item tem sempre o mesmo identificador: é por ele que o resultado do ClashBIM volta ao item."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"eletricabim:{ident}")


def _rgb(hexa: str) -> tuple:
    return tuple(int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _poligonos(geom):
    for g in getattr(geom, "geoms", [geom]):
        if g.geom_type == "Polygon" and g.area > 1e-6:
            yield orient(g, 1.0)


def _paredes(p, pav, cor):
    walls = p.paredes_do(pav.id)
    formas = juncoes.poligonos(walls) if walls else {}
    for w in walls:
        if w.id not in formas:
            continue
        peca = Peca(w.id, f"Parede {w.id}", "IfcWall", w.pav, cor(w.camada), w.camada,
                    dados={"Espessura": w.espessura, "Altura": w.altura})
        vaos = [(Polygon(planta.retangulo_abertura(w, a, 0.003)), a) for a in p.aberturas if a.parede == w.id]
        niveis = sorted({0.0, w.altura, *(min(max(z, 0.0), w.altura) for _, a in vaos
                                          for z in (a.peitoril, a.peitoril + a.altura))})
        for za, zb in zip(niveis, niveis[1:]):
            if zb - za < 0.001:
                continue
            abertos = [f for f, a in vaos if a.peitoril <= za + 0.001 and a.peitoril + a.altura >= zb - 0.001]
            forma = formas[w.id].difference(unary_union(abertos)) if abertos else formas[w.id]
            peca.prismas += [(g, pav.cota + za, pav.cota + zb) for g in _poligonos(forma)]
        yield peca
        for forma, a in vaos:                     # a folha, no meio da parede
            folha = forma.intersection(_faixa_do_eixo(w, 0.02))
            yield Peca(a.id, f"{a.tipo.capitalize()} {a.id}", "IfcDoor" if a.tipo == "porta" else "IfcWindow", w.pav,
                       cor(a.camada), a.camada,
                       [(g, pav.cota + a.peitoril, pav.cota + a.peitoril + a.altura) for g in _poligonos(folha)],
                       dados={"Largura": a.largura, "Altura": a.altura, "Peitoril": a.peitoril})


def _faixa_do_eixo(w, meia):
    c = math.dist((w.x1, w.y1), (w.x2, w.y2))
    nx, ny = -(w.y2 - w.y1) / c * meia, (w.x2 - w.x1) / c * meia
    return Polygon([(w.x1 + nx, w.y1 + ny), (w.x1 - nx, w.y1 - ny), (w.x2 - nx, w.y2 - ny), (w.x2 + nx, w.y2 + ny)])


_CLASSE_ESTRUTURA = {"Pilar": "IfcColumn", "Sapata": "IfcFooting", "Viga": "IfcBeam", "Laje": "IfcSlab"}


def _classe_do_ponto(cat, e) -> str:
    if e.tipo == "quadro":
        return "IfcElectricDistributionBoard"
    if e.tipo.startswith("luz") or (e.tipo in cat and cat[e.tipo]["categoria"] == "Iluminação"):
        return "IfcLightFixture"
    if e.tipo.startswith("interruptor"):
        return "IfcSwitchingDevice"
    if e.tipo.startswith("tomada"):
        return "IfcOutlet"
    return "IfcJunctionBox" if "caixa" in e.tipo else "IfcFlowTerminal"


def pecas(p, cat) -> list:
    """Tudo o que está em camada visível, na ordem dos pavimentos."""
    visiveis = {c.nome for c in p.camadas if c.visivel}
    cor = lambda camada: _rgb(p.camada(camada).cor if p.camada(camada) else "#374151")     # noqa: E731
    saida = []
    for pav in p.pavimentos:
        saida += _paredes(p, pav, cor)
        for s in estrutura.todas(p):
            if s.pav != pav.id:
                continue
            de, ate = estrutura.faixa_vertical(p, s)
            if ate - de > 0.001:
                saida.append(Peca(s.id, s.nome, _CLASSE_ESTRUTURA[type(s).__name__], s.pav, cor(s.camada), s.camada,
                                  [(Polygon(estrutura.contorno(s)), pav.cota + de, pav.cota + ate)]))
        for e in p.elementos:
            if e.pav != pav.id:
                continue
            nome = cat[e.tipo]["nome"] if e.tipo in cat else e.tipo
            z, meia, fundo, alto = pav.cota + float(e.params.get("altura", 0.0)), CAIXA, CAIXA, CAIXA
            if e.tipo == "quadro":
                meia, fundo, alto = (float(e.params.get(k, v)) / 2 for k, v in (("largura", 0.4), ("profundidade", 0.12),
                                                                               ("altura_q", 0.5)))
            w = p.parede(e.parede) if e.parede else None
            giro = math.degrees(math.atan2(w.y2 - w.y1, w.x2 - w.x1)) if w else e.angulo
            caixa = rotate(box(e.x - meia, e.y - fundo, e.x + meia, e.y + fundo), giro, origin=(e.x, e.y))
            dados = {k: v for k, v in e.params.items() if isinstance(v, (str, int, float, bool)) and v != ""}
            saida.append(Peca(e.id, nome, _classe_do_ponto(cat, e), e.pav, cor(e.camada), e.camada,
                              [(caixa, z - alto, z + alto)],
                              dados={"Tipo": e.tipo, **dados}))
        for d in p.eletrodutos:
            if d.pav == pav.id and p.elemento(d.origem) and p.elemento(d.destino):
                saida.append(Peca(d.id, f"Eletroduto {d.id}", "IfcCableCarrierSegment", d.pav, cor(d.camada), d.camada,
                                  tubos=[(ed.pontos(p, d), (d.diametro or 25) / 2000.0)],
                                  dados={"Circuito": d.circuito, "Diametro_mm": d.diametro or 0, "Via": d.via}))
    return [x for x in saida if x.camada in visiveis and (x.prismas or x.tubos)]


# -- faces -------------------------------------------------------------------

def _anel_do_tubo(a, b, raio):
    c = math.dist(a, b)
    d = [(q - o) / c for o, q in zip(a, b)]
    u = (1.0, 0.0, 0.0) if abs(d[2]) > 0.9 else (-d[1] / math.hypot(d[0], d[1]), d[0] / math.hypot(d[0], d[1]), 0.0)
    v = (d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0])
    return [tuple(raio * (math.cos(t) * u[i] + math.sin(t) * v[i]) for i in range(3))
            for t in (2 * math.pi * k / LADOS_DO_TUBO for k in range(LADOS_DO_TUBO))]


def faces(peca) -> list:
    """[(anel de fora, [furos])] com os pontos em 3D, anti-horários vistos de fora."""
    saida = []
    for g, z0, z1 in peca.prismas:
        g = orient(g, 1.0)
        aneis = [list(g.exterior.coords)[:-1]] + [list(i.coords)[:-1] for i in g.interiors]
        topo = [[(q[0], q[1], z1) for q in anel] for anel in aneis]
        fundo = [[(q[0], q[1], z0) for q in reversed(anel)] for anel in aneis]
        saida += [(topo[0], topo[1:]), (fundo[0], fundo[1:])]
        for anel in aneis:
            saida += [([(*a[:2], z0), (*b[:2], z0), (*b[:2], z1), (*a[:2], z1)], [])
                      for a, b in zip(anel, anel[1:] + anel[:1])]
    for pontos, raio in peca.tubos:
        # shortcut: cada trecho é um cilindro próprio, sem emenda nos cantos; trocar se alguém medir volume por aqui
        for a, b in zip(pontos, pontos[1:]):
            if math.dist(a, b) < 1e-6:
                continue
            anel = _anel_do_tubo(a, b, raio)
            de, para = ([tuple(o + r for o, r in zip(c, q)) for q in anel] for c in (a, b))
            saida += [([de[k], de[k - 1], para[k - 1], para[k]][::-1], []) for k in range(len(anel))]
            saida += [(de[::-1], []), (para, [])]
    return saida


def triangulos(peca) -> list:
    from ezdxf.math import Vec2
    from ezdxf.math.triangulation import mapbox_earcut_2d
    saida = []
    for fora, furos in faces(peca):
        if len(fora) <= 4 and not furos:
            saida += [(fora[0], fora[k], fora[k + 1]) for k in range(1, len(fora) - 1)]
            continue
        n = [sum((a[j] - b[j]) * (a[k] + b[k]) for a, b in zip(fora, fora[1:] + fora[:1]))
             for j, k in ((1, 2), (2, 0), (0, 1))]                    # normal de Newell
        eixo = max(range(3), key=lambda i: abs(n[i]))
        i, j = [(1, 2), (2, 0), (0, 1)][eixo]
        volta = {(round(q[i], 6), round(q[j], 6)): q for anel in (fora, *furos) for q in anel}
        for tri in mapbox_earcut_2d([Vec2(q[i], q[j]) for q in fora], [[Vec2(q[i], q[j]) for q in f] for f in furos]):
            t = [(round(v.x, 6), round(v.y, 6)) for v in tri]
            area = (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[2][0] - t[0][0]) * (t[1][1] - t[0][1])
            saida.append(tuple(volta[q] for q in (t if (area > 0) == (n[eixo] > 0) else t[::-1])))
    return saida


# -- malhas --------------------------------------------------------------------

def salvar_obj(lista, caminho) -> None:
    linhas, n = [f"# {AUTOR}, metros, Z para cima", f"mtllib {Path(caminho).stem}.mtl"], 1
    cores = {}
    for x in lista:
        cores.setdefault(x.camada, x.cor)
        linhas += [f"o {x.nome.replace(' ', '_')}_{x.id}", f"usemtl {x.camada.replace(' ', '_')}"]
        for t in triangulos(x):
            linhas += ["v %.5f %.5f %.5f" % q for q in t] + [f"f {n} {n + 1} {n + 2}"]
            n += 3
    Path(caminho).write_text("\n".join(linhas) + "\n", encoding="utf-8")
    Path(caminho).with_suffix(".mtl").write_text("".join(
        f"newmtl {c.replace(' ', '_')}\nKd {r:.4f} {g:.4f} {b:.4f}\n" for c, (r, g, b) in cores.items()), encoding="utf-8")


def salvar_stl(lista, caminho) -> None:
    ts = [t for x in lista for t in triangulos(x)]
    dados = bytearray(AUTOR.encode().ljust(80) + struct.pack("<I", len(ts)))
    for t in ts:                                     # normal zerada: quem lê calcula pela ordem dos vértices
        dados += struct.pack("<12fH", 0, 0, 0, *t[0], *t[1], *t[2], 0)
    Path(caminho).write_bytes(dados)


def salvar_glb(lista, caminho) -> None:
    """glTF 2.0 binário: um nó por item, uma cor por camada. O formato é Y para cima."""
    binario, vistas, acessos, malhas, nos = bytearray(), [], [], [], []
    camadas = list(dict.fromkeys(x.camada for x in lista))
    cor = {x.camada: x.cor for x in lista}
    for x in lista:
        pts = [(q[0], q[2], -q[1]) for t in triangulos(x) for q in t]
        if not pts:
            continue
        vistas.append({"buffer": 0, "byteOffset": len(binario), "byteLength": 12 * len(pts), "target": 34962})
        binario += struct.pack(f"<{3 * len(pts)}f", *(v for q in pts for v in q))
        menor, maior = ([struct.unpack("<f", struct.pack("<f", f(q[i] for q in pts)))[0] for i in range(3)]
                        for f in (min, max))
        acessos.append({"bufferView": len(vistas) - 1, "componentType": 5126, "count": len(pts), "type": "VEC3",
                        "min": menor, "max": maior})
        malhas.append({"primitives": [{"attributes": {"POSITION": len(acessos) - 1}, "material": camadas.index(x.camada)}]})
        nos.append({"mesh": len(malhas) - 1, "name": f"{x.nome} [{x.id}]"})
    doc = {"asset": {"version": "2.0", "generator": AUTOR}, "scene": 0, "scenes": [{"nodes": list(range(len(nos)))}],
           "nodes": nos, "meshes": malhas, "accessors": acessos, "bufferViews": vistas,
           "buffers": [{"byteLength": len(binario)}],
           "materials": [{"name": c, "doubleSided": True, "pbrMetallicRoughness": {
               "baseColorFactor": [*cor[c], 1.0], "metallicFactor": 0.0, "roughnessFactor": 0.9}} for c in camadas]}
    texto = json.dumps(doc, ensure_ascii=False).encode()
    texto += b" " * (-len(texto) % 4)
    Path(caminho).write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(texto) + len(binario))
                              + struct.pack("<I4s", len(texto), b"JSON") + texto
                              + struct.pack("<I4s", len(binario), b"BIN\0") + binario)


def salvar_igz(lista, caminho) -> None:
    """O formato do ArchBIM, do TubulaçãoBIM e do IngeTrazo: um grupo por item, com a camada e a classe IFC."""
    grupos = [{"name": f"{x.nome} [{x.id}]", "uid": guid(x.id).hex, "layer": f"Elétrica · {x.camada}",
               "ifc": {"class": x.classe, "name": x.nome}, "edges": [],
               "faces": [{"vertices": [list(q) for q in fora], **({"holes": [[list(q) for q in f] for f in furos]}
                                                                  if furos else {}), "color": [*x.cor, 1.0]}
                         for fora, furos in faces(x)]} for x in lista]
    camadas = [{"name": c} for c in dict.fromkeys(g["layer"] for g in grupos)]
    Path(caminho).write_text(json.dumps({"igz_format": 1, "app_version": AUTOR, "scene": {
        "edges": [], "faces": [], "groups": grupos, "layers": camadas}}, ensure_ascii=False), encoding="utf-8")


# -- IFC -------------------------------------------------------------------------

def salvar_ifc(p, lista, caminho) -> None:
    """IFC4 em metros, com extrusões e varreduras (editáveis em outros programas), não malhas."""
    import ifcopenshell
    import ifcopenshell.guid
    f = ifcopenshell.file(schema="IFC4")
    novo = f.create_entity
    ident = lambda x: ifcopenshell.guid.compress(guid(x).hex)                       # noqa: E731
    pt = lambda *c: novo("IfcCartesianPoint", [float(v) for v in c])                 # noqa: E731
    origem = novo("IfcAxis2Placement3D", pt(0, 0, 0))
    local = lambda pai=None: novo("IfcLocalPlacement", pai, origem)                  # noqa: E731
    contexto = novo("IfcGeometricRepresentationContext", None, "Model", 3, 1e-5, origem)
    corpo = novo("IfcGeometricRepresentationSubContext", "Body", "Model", None, None, None, None, contexto, None,
                 "MODEL_VIEW", None)
    unidades = novo("IfcUnitAssignment", [novo("IfcSIUnit", None, t, None, n) for t, n in (
        ("LENGTHUNIT", "METRE"), ("AREAUNIT", "SQUARE_METRE"), ("VOLUMEUNIT", "CUBIC_METRE"), ("PLANEANGLEUNIT", "RADIAN"))])
    projeto = novo("IfcProject", ident("projeto"), None, p.nome or "Projeto", RepresentationContexts=[contexto],
                   UnitsInContext=unidades)
    terreno = novo("IfcSite", ident("terreno"), Name="Terreno", ObjectPlacement=local())
    predio = novo("IfcBuilding", ident("edificio"), Name=p.nome or "Edificação", ObjectPlacement=local(terreno.ObjectPlacement))
    andares = {}
    for v in p.pavimentos:
        lugar = novo("IfcLocalPlacement", predio.ObjectPlacement, novo("IfcAxis2Placement3D", pt(0, 0, v.cota)))
        andares[v.id] = novo("IfcBuildingStorey", ident(v.id), Name=v.nome, ObjectPlacement=lugar, Elevation=float(v.cota))
    for pai, filhos in ((projeto, [terreno]), (terreno, [predio]), (predio, list(andares.values()))):
        novo("IfcRelAggregates", ident("rel " + pai.GlobalId), RelatingObject=pai, RelatedObjects=filhos)
    estilos = {}

    def estilo(cor):
        if cor not in estilos:
            sombra = novo("IfcSurfaceStyleShading", novo("IfcColourRgb", None, *cor))
            estilos[cor] = novo("IfcSurfaceStyle", None, "BOTH", [sombra])
        return estilos[cor]
    curva = lambda anel: novo("IfcPolyline", [pt(*q[:2]) for q in anel] + [pt(*anel[0][:2])])      # noqa: E731
    por_andar = {i: [] for i in andares}
    for x in lista:
        cota, solidos = p.pavimento(x.pav).cota, []
        for g, z0, z1 in x.prismas:
            fora, furos = list(g.exterior.coords)[:-1], [list(i.coords)[:-1] for i in g.interiors]
            perfil = (novo("IfcArbitraryProfileDefWithVoids", "AREA", None, curva(fora), [curva(i) for i in furos]) if furos
                      else novo("IfcArbitraryClosedProfileDef", "AREA", None, curva(fora)))
            solidos.append(novo("IfcExtrudedAreaSolid", perfil, novo("IfcAxis2Placement3D", pt(0, 0, z0 - cota)),
                                novo("IfcDirection", [0.0, 0.0, 1.0]), float(z1 - z0)))
        for pontos, raio in x.tubos:                  # um disco por trecho reto: nem todo leitor varre numa poligonal
            for a, b in zip(pontos, pontos[1:]):
                linha = novo("IfcPolyline", [pt(a[0], a[1], a[2] - cota), pt(b[0], b[1], b[2] - cota)])
                solidos.append(novo("IfcSweptDiskSolid", linha, float(raio)))
        for s in solidos:
            novo("IfcStyledItem", s, [estilo(x.cor)])
        tipo = "AdvancedSweptSolid" if x.tubos else "SweptSolid"
        forma = novo("IfcProductDefinitionShape", None, None, [novo("IfcShapeRepresentation", corpo, "Body", tipo, solidos)])
        campos = {"OverallWidth": x.dados["Largura"], "OverallHeight": x.dados["Altura"]} if x.classe in (
            "IfcDoor", "IfcWindow") else {}
        item = novo(x.classe, ident(x.id), Name=x.nome, ObjectType=x.camada, Tag=x.id, Representation=forma,
                    ObjectPlacement=local(andares[x.pav].ObjectPlacement), **campos)
        por_andar[x.pav].append(item)
        if x.dados:
            valor = lambda v: novo("IfcBoolean" if isinstance(v, bool) else "IfcReal" if isinstance(v, (int, float))   # noqa: E731
                                   else "IfcLabel", v if isinstance(v, (bool, str)) else float(v))
            props = novo("IfcPropertySet", ident("pset " + x.id), Name="EletricaBIM", HasProperties=[
                novo("IfcPropertySingleValue", str(k), None, valor(v), None) for k, v in x.dados.items() if v != ""])
            if props.HasProperties:
                novo("IfcRelDefinesByProperties", ident("rpset " + x.id), RelatedObjects=[item],
                     RelatingPropertyDefinition=props)
    for i, itens in por_andar.items():
        if itens:
            novo("IfcRelContainedInSpatialStructure", ident("cont " + i), RelatedElements=itens, RelatingStructure=andares[i])
    f.header.file_name.originating_system = AUTOR
    f.write(str(caminho))


# -- planta em DXF -----------------------------------------------------------------

def salvar_dxf(p, cat, caminho, pavs=None) -> None:
    """Planta em tamanho real (metros), uma camada do DXF por camada do projeto. Com mais de um
    pavimento, o nome dele vem antes do da camada e o desenho fica na cota do piso."""
    import ezdxf
    from ezdxf import colors
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    varios = len(pavs or p.pavimentos) > 1
    for pav in p.pavimentos:
        if pavs and pav.id not in pavs:
            continue
        for t in planta.cena(p, cat, pav.id):
            if t.extra.get("so_selecao"):
                continue
            camada = CAMADAS_DXF.get(t.camada, t.camada)
            nome = "".join("_" if c in '<>/\\":;?*|=`' else c for c in (f"{pav.nome} - {camada}" if varios else camada))
            if nome not in doc.layers:
                c = p.camada(t.camada)
                doc.layers.add(nome).rgb = colors.RGB.from_hex(c.cor if c else "#374151")
            atributos = {"layer": nome}
            if t.extra.get("tracejada"):
                atributos["linetype"] = "DASHED"
            if t.tipo == "texto":
                msp.add_text(t.texto, height=t.altura, dxfattribs=atributos).set_placement(t.pontos[0])
            elif len(t.pontos) >= 2:
                for pts in (t.pontos, *t.extra.get("furos", [])):
                    e = msp.add_lwpolyline([q[:2] for q in pts], close=bool(t.fechado), dxfattribs=atributos)
                    e.dxf.elevation = pav.cota
    doc.saveas(caminho)


def resumo(lista) -> str:
    return ", ".join(f"{n} {c[3:]}" for c, n in Counter(x.classe for x in lista).most_common())
