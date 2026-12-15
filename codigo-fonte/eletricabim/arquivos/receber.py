# SPDX-License-Identifier: GPL-3.0-or-later
"""Arquitetura e estrutura que vêm de outros programas: IFC, IGZ (ArchBIM, TubulaçãoBIM) e ECALC (EstrutCALC).

Cada leitor devolve uma ``Obra``: paredes, vãos, peças de estrutura e ambientes que viram itens editáveis, e contornos
em planta de todo o resto (tubos, móveis, telhados…), que entram como fundo DXF. ``lancar`` põe a obra no projeto."""
from __future__ import annotations

import io
import json
import math
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from ..modelo import estrutura
from ..modelo import operacoes as op
from . import fundos

MAX_ARQUIVO = 600 * 1024 * 1024       # bytes: acima disto, descompactado, é recusado
PERTO = 0.002                         # m: um item nesta distância de outro igual é o mesmo, e não entra de novo
LONGE = 20_000.0                      # m: coordenadas de mapa (UTM): a obra é trazida para a origem


class ErroTroca(ValueError):
    pass


@dataclass
class ParedeLida:
    a: tuple
    b: tuple
    espessura: float
    altura: float
    z: float
    vaos: list = field(default_factory=list)          # {tipo, centro, largura, altura, peitoril}


@dataclass
class Obra:
    niveis: list = field(default_factory=list)         # (nome, cota, pé-direito)
    paredes: list = field(default_factory=list)
    pilares: list = field(default_factory=list)        # {x, y, largura, comprimento, angulo, z, altura, forma}
    vigas: list = field(default_factory=list)          # {a, b, largura, altura, topo}
    lajes: list = field(default_factory=list)          # {pontos, espessura, topo}
    ambientes: list = field(default_factory=list)      # {x, y, z, nome}
    contornos: dict = field(default_factory=dict)      # camada -> [(z, geometria em planta)]
    avisos: list = field(default_factory=list)

    def contorno(self, camada, z, geom):
        if not geom.is_empty:
            self.contornos.setdefault(camada, []).append((z, geom))


# -- IGZ ---------------------------------------------------------------------

def _json_do_igz(caminho) -> dict:
    try:
        bruto = Path(caminho).read_bytes()
        if bruto[:2] == b"PK":
            with zipfile.ZipFile(io.BytesIO(bruto)) as z:
                if z.getinfo("document.json").file_size > MAX_ARQUIVO:
                    raise ErroTroca("O arquivo é grande demais.")
                bruto = z.read("document.json")
        d = json.loads(bruto)
        if not isinstance(d["scene"], dict):
            raise KeyError("scene")
        return d["scene"]
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:
        if isinstance(e, ErroTroca):
            raise
        raise ErroTroca(f"Não consegui ler o IGZ: {e}") from e


def _vezes(m, q) -> tuple:                             # matriz 4x4 por colunas
    return tuple(m[i] * q[0] + m[4 + i] * q[1] + m[8 + i] * q[2] + m[12 + i] for i in range(3)) if m else tuple(q)


def _compor(m, n):
    if not m or not n:
        return m or n
    return [sum(m[k * 4 + i] * n[j * 4 + k] for k in range(4)) for j in range(4) for i in range(4)]


def _eixo_da_parede(d) -> list:
    pts = [tuple(q[:2]) for q in d["pontos"]]
    ref = d.get("referencia", "eixo")
    if ref == "eixo":
        return pts
    meia = d["espessura"] / 2 * (-1 if ref == "face esquerda" else 1)      # positivo: o eixo fica à esquerda do traçado
    fechada = bool(d.get("fechada"))
    trechos = list(zip(pts, pts[1:] + pts[:1])) if fechada else list(zip(pts, pts[1:]))
    if len(trechos) == 1:
        (a, b), c = trechos[0], math.dist(*trechos[0])
        n = (-(b[1] - a[1]) / c * meia, (b[0] - a[0]) / c * meia)
        return [(a[0] + n[0], a[1] + n[1]), (b[0] + n[0], b[1] + n[1])]
    lado = LineString([*pts, pts[0]] if fechada else pts).offset_curve(meia, join_style="mitre")
    saida = list(lado.coords)
    return saida[:-1] if fechada and math.dist(saida[0], saida[-1]) < 1e-6 else saida


def _elemento_archbim(obra, d, m, paredes) -> bool:
    """Um elemento do ArchBIM pelos parâmetros dele; False se não há equivalente (vai como contorno)."""
    plano = lambda q: _vezes(m, (*q[:2], float(d.get("z", 0.0))))                        # noqa: E731
    tipo, elev = d["tipo"], float(d.get("elevacao") or 0.0)
    if tipo == "parede":
        eixo = [plano(q) for q in _eixo_da_parede(d)]
        pares = list(zip(eixo, eixo[1:] + eixo[:1])) if d.get("fechada") else list(zip(eixo, eixo[1:]))
        lidas = [ParedeLida(a[:2], b[:2], float(d["espessura"]), float(d["altura"]), a[2] + elev) for a, b in pares]
        paredes[d["id"]] = lidas
        obra.paredes += lidas
    elif tipo == "pilar":
        x, y, z = plano(d["ponto"])
        giro = math.degrees(math.atan2(m[1], m[0])) if m else 0.0
        redondo = "circ" in d.get("secao", "") or "redond" in d.get("secao", "")
        obra.pilares.append({"x": x, "y": y, "largura": float(d["largura"]), "altura": float(d["altura"]), "z": z + elev,
                             "comprimento": float(d["largura"] if redondo else d["profundidade"]),
                             "angulo": float(d.get("angulo", 0.0)) + giro, "forma": "circular" if redondo else "retangular"})
    elif tipo == "viga":
        eixo = [plano(q) for q in _eixo_da_parede({**d, "espessura": d["largura"]})]
        for a, b in zip(eixo, eixo[1:]):
            obra.vigas.append({"a": a[:2], "b": b[:2], "largura": float(d["largura"]), "altura": float(d["profundidade"]),
                               "topo": a[2] + float(d["topo"])})
    elif tipo == "laje":
        pts = [plano(q) for q in d["pontos"]]
        e = float(d["espessura"])
        topo = pts[0][2] + float(d.get("nivel") or 0.0) + (0.0 if d.get("plano", "topo").endswith("topo") else e)
        obra.lajes.append({"pontos": [q[:2] for q in pts], "espessura": e, "topo": topo})
    else:
        return False
    return True


def ler_igz(caminho) -> Obra:
    cena, obra = _json_do_igz(caminho), Obra()
    protos, paredes, vaos = cena.get("protos") or [], {}, []
    dados = ((cena.get("plugin_data") or {}).get("archbim") or {}).get("pavimentos") or []
    obra.niveis = [(str(v["nome"]), float(v["cota"]), float(v.get("altura") or 2.8)) for v in dados]
    nomes = {c.get("name"): c.get("visible", True) for c in cena.get("layers") or [] if isinstance(c, dict)}

    def contornos(g, m, nivel=0):
        malha = protos[g["proto"]] if isinstance(g.get("proto"), int) and g["proto"] < len(protos) else g
        partes, zs = [], []
        for f in malha.get("faces") or []:
            pts = [_vezes(m, q) for q in f["vertices"]]
            zs += [q[2] for q in pts]
            plano = Polygon([q[:2] for q in pts]).buffer(0) if len(pts) > 2 else Polygon()
            if plano.area > 1e-7:
                partes.append(plano)
        if nivel < 8:
            for filho in (malha.get("groups") or []) + ((g.get("groups") or []) if malha is not g else []):
                p2, z2 = contornos(filho, _compor(m, filho.get("xform")), nivel + 1)
                partes, zs = partes + p2, zs + z2
        return partes, zs

    for g in cena.get("groups") or []:
        if g.get("hidden") or nomes.get(g.get("layer"), True) is False:
            continue
        if isinstance(g.get("ext"), dict) and "eletricabim" in g["ext"]:      # a elétrica que este programa mandou
            continue
        m, d = g.get("xform"), (g.get("ext") or {}).get("archbim") if isinstance(g.get("ext"), dict) else None
        try:
            if isinstance(d, dict) and d.get("tipo") in ("porta", "janela"):
                vaos.append(d)
                continue
            if isinstance(d, dict) and d.get("tipo") and _elemento_archbim(obra, d, m, paredes):
                continue
            partes, zs = contornos(g, m)
        except (KeyError, TypeError, ValueError, IndexError) as e:
            obra.avisos.append(f"«{g.get('name', 'grupo')}» não foi lido ({type(e).__name__}).")
            continue
        if partes:
            nome = d["tipo"] if isinstance(d, dict) and d.get("tipo") else g.get("layer") or (
                g.get("ifc") or {}).get("class") or g.get("name") or "Modelo"
            obra.contorno(str(nome), min(zs), unary_union(partes))
    for d in vaos:
        trechos = paredes.get(d.get("parede")) or []
        if 0 <= int(d.get("segmento", 0)) < len(trechos):
            trechos[int(d.get("segmento", 0))].vaos.append({
                "tipo": d["tipo"], "centro": float(d["posicao"]), "largura": float(d["largura"]),
                "altura": float(d["altura"]), "peitoril": float(d.get("peitoril") or 0.0)})
    return obra


# -- ECALC ---------------------------------------------------------------------

def ler_ecalc(caminho) -> Obra:
    """Pilares, vigas e lajes do modelo do edifício ou, sem ele, do pavimento tipo."""
    try:
        d = json.loads(Path(caminho).read_text(encoding="utf-8"))
        if d["versao"] != 1:
            raise ErroTroca("Este projeto é de uma versão do EstrutCALC que o EletricaBIM ainda não conhece.")
        pavs = (d.get("modelo") or {}).get("pavimentos") or []
        if not any(v.get("pilares") for v in pavs) and d.get("edificio"):
            e = d["edificio"]
            pavs = [{**e, "nome": f"Pavimento {k + 1}"} for k in range(int(e.get("n_pavimentos", 1)))]
        obra, z = Obra(), 0.0
        for v in pavs:
            pe = float(v["pe_direito"])
            obra.niveis.append((v["nome"], z, pe))
            por_nome = {q["nome"]: q for q in v["pilares"]}
            for q in v["pilares"]:
                obra.pilares.append({"x": q["x"], "y": q["y"], "largura": q["bx"], "comprimento": q["by"], "angulo": 0.0,
                                     "z": z, "altura": pe, "forma": "retangular"})
            for q in v["vigas"]:
                a, b = por_nome[q["p1"]], por_nome[q["p2"]]
                obra.vigas.append({"a": (a["x"], a["y"]), "b": (b["x"], b["y"]), "largura": q["b"], "altura": q["h"],
                                   "topo": z + pe})
            for q in v["lajes"]:
                obra.lajes.append({"pontos": [(q["x0"], q["y0"]), (q["x1"], q["y0"]), (q["x1"], q["y1"]), (q["x0"], q["y1"])],
                                   "espessura": q["h"], "topo": z + pe})
            z += pe
        return obra
    except (OSError, ValueError, KeyError, TypeError) as e:
        if isinstance(e, ErroTroca):
            raise
        raise ErroTroca(f"Não consegui ler o projeto do EstrutCALC: {e}") from e


# -- IFC -------------------------------------------------------------------------

def _retangulo(geom):
    """(a, b, espessura, quanto do retângulo está cheio): o eixo longo do menor retângulo que envolve a planta."""
    r = geom.minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        return None
    q = list(r.exterior.coords)
    if math.dist(q[0], q[1]) < math.dist(q[1], q[2]):
        q = q[1:] + q[1:2]
    meio = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)                            # noqa: E731
    return meio(q[0], q[3]), meio(q[1], q[2]), math.dist(q[1], q[2]), geom.area / max(r.area, 1e-9)


def _emendar(paredes) -> None:
    """Num IFC cada parede vai até a face da outra: leva as pontas para o encontro dos eixos, como se desenha aqui."""
    from ..modelo.juncoes import _cruzar, _unit
    novos = []
    for w in paredes:
        pontas = []
        for ponta, outra in ((w.a, w.b), (w.b, w.a)):
            melhor = ponta
            for v in paredes:
                if v is w or abs(v.z - w.z) > 0.5:
                    continue
                limite = (w.espessura + v.espessura) / 2 + 0.03
                if LineString([v.a, v.b]).distance(Point(ponta)) > limite:
                    continue
                u = _unit(outra, ponta)
                s = _cruzar(ponta, u, v.a, _unit(v.a, v.b))
                q = None if s is None else (ponta[0] + u[0] * s, ponta[1] + u[1] * s)
                if q and abs(s) <= limite + 0.05 and math.dist(q, outra) > 0.1:
                    melhor = q
                    break
            pontas.append(melhor)
        novos.append(pontas)
    for w, (a, b) in zip(paredes, novos):
        c, velho = math.dist(a, b), w.a
        u = ((b[0] - a[0]) / c, (b[1] - a[1]) / c)
        desloca = (velho[0] - a[0]) * u[0] + (velho[1] - a[1]) * u[1]
        for v in w.vaos:
            v["centro"] += desloca
        w.a, w.b = a, b


def ler_ifc(caminho) -> Obra:
    try:
        import ifcopenshell
        import ifcopenshell.geom
        import ifcopenshell.util.element
        import ifcopenshell.util.unit
    except ImportError as e:
        raise ErroTroca("Esta instalação não tem o leitor de IFC.") from e
    import numpy as np
    try:
        f = ifcopenshell.open(str(caminho))
    except Exception as e:                                  # noqa: BLE001 - o leitor lança vários tipos
        raise ErroTroca(f"Não consegui ler o IFC: {e}") from e
    obra, metro = Obra(), ifcopenshell.util.unit.calculate_unit_scale(f)
    andares = sorted((float(s.Elevation or 0.0) * metro, s.Name or "Pavimento") for s in f.by_type("IfcBuildingStorey"))
    for k, (cota, nome) in enumerate(andares):
        pe = andares[k + 1][0] - cota if k + 1 < len(andares) else 2.8
        obra.niveis.append((nome, cota, pe if 1.0 < pe < 20 else 2.8))
    cfg = ifcopenshell.geom.settings()
    cfg.set("use-world-coords", True)
    it = ifcopenshell.geom.iterator(cfg, f, 1, exclude=["IfcOpeningElement"])
    vaos = []
    tem = it.initialize()
    while tem:
        forma = it.get()
        produto = f.by_id(forma.id)
        v = np.array(forma.geometry.verts).reshape(-1, 3)
        tri = np.array(forma.geometry.faces, dtype=int).reshape(-1, 3)
        tem = it.next()
        if not len(tri):
            continue
        z0, z1 = float(v[:, 2].min()), float(v[:, 2].max())
        plano = unary_union([t for t in (Polygon(v[k][:, :2]) for k in tri) if t.area > 1e-8]).buffer(0.0005).buffer(-0.0005)
        if plano.is_empty or plano.area < 1e-5:
            continue
        eh = produto.is_a
        ret = _retangulo(plano)
        if eh("IfcSpace"):
            q = plano.representative_point()
            obra.ambientes.append({"x": q.x, "y": q.y, "z": z0, "nome": produto.LongName or produto.Name or "Ambiente"})
        elif eh("IfcWall") and ret and ret[3] > 0.85 and 0.02 < ret[2] < 1.5 and z1 - z0 > 0.2:
            obra.paredes.append(ParedeLida(ret[0], ret[1], round(ret[2], 3), round(z1 - z0, 3), z0))
        elif (eh("IfcDoor") or eh("IfcWindow")) and ret:
            vaos.append(("porta" if eh("IfcDoor") else "janela", ret, z0, z1))
        elif eh("IfcColumn") and ret:
            a, b, larg, cheio = ret
            obra.pilares.append({"x": (a[0] + b[0]) / 2, "y": (a[1] + b[1]) / 2, "largura": larg, "comprimento": math.dist(a, b),
                                 "angulo": math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - 90.0, "z": z0,
                                 "altura": z1 - z0, "forma": "circular" if cheio < 0.8 and math.dist(a, b) < larg * 1.05
                                 else "retangular"})
        elif eh("IfcBeam") and ret and ret[3] > 0.85:
            obra.vigas.append({"a": ret[0], "b": ret[1], "largura": ret[2], "altura": z1 - z0, "topo": z1})
        elif eh("IfcSlab") and plano.geom_type == "Polygon" and not plano.interiors and z1 - z0 < 1.0:
            obra.lajes.append({"pontos": list(plano.simplify(0.001).exterior.coords)[:-1], "espessura": z1 - z0, "topo": z1})
        else:
            if eh("IfcWall"):
                obra.avisos.append(f"A parede «{produto.Name or produto.GlobalId}» não é reta e entrou só como desenho.")
            obra.contorno(produto.is_a()[3:], z0, plano)
    for tipo, (a, b, _, _), z0, z1 in vaos:
        meio = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        perto = [w for w in obra.paredes if w.z - 0.05 <= z0 < w.z + w.altura
                 and LineString([w.a, w.b]).distance(meio) < w.espessura / 2 + 0.15]
        if not perto:
            obra.avisos.append(f"Uma {tipo} sem parede por perto ficou de fora.")
            continue
        w = min(perto, key=lambda w: LineString([w.a, w.b]).distance(meio))
        w.vaos.append({"tipo": tipo, "centro": LineString([w.a, w.b]).project(meio), "largura": round(math.dist(a, b), 3),
                       "altura": round(z1 - z0, 3), "peitoril": round(max(z0 - w.z, 0.0), 3)})
    _emendar(obra.paredes)
    return obra


# -- no projeto --------------------------------------------------------------------

def _deslocar(obra) -> tuple:
    xs = [q for w in obra.paredes for q in (w.a, w.b)] + [(s["x"], s["y"]) for s in obra.pilares] \
        + [q for s in obra.lajes for q in s["pontos"]] + [g.bounds[:2] for gs in obra.contornos.values() for _, g in gs]
    if not xs:
        return 0.0, 0.0
    x, y = min(q[0] for q in xs), min(q[1] for q in xs)
    return (math.floor(x), math.floor(y)) if max(abs(x), abs(y)) > LONGE else (0.0, 0.0)


def _dxf(contornos) -> bytes:
    import ezdxf
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6
    for camada, geom in contornos:
        nome = "".join("_" if c in '<>/\\":;?*|=`' else c for c in camada)[:200] or "Modelo"
        for g in getattr(geom, "geoms", [geom]):
            if g.geom_type == "Polygon":
                for anel in (g.exterior, *g.interiors):
                    doc.modelspace().add_lwpolyline(list(anel.coords), dxfattribs={"layer": nome})
    texto = io.StringIO()
    doc.write(texto)
    return texto.getvalue().encode("utf-8")


_UM = {"pilares": "pilar"}


def lancar(p, obra: Obra, nome: str) -> str:
    """Põe a obra no projeto e devolve o resumo. O que já existe igual fica como está, para poder receber de novo."""
    dx, dy = _deslocar(obra)
    t = lambda q: (q[0] - dx, q[1] - dy)                                                   # noqa: E731
    niveis = {}
    for titulo, cota, pe in obra.niveis:
        v = next((v for v in p.pavimentos if abs(v.cota - cota) < 0.05), None)
        if v is None:
            livre, k = titulo.strip() or "Pavimento", 2
            while any(x.nome == livre for x in p.pavimentos):
                livre, k = f"{titulo.strip() or 'Pavimento'} ({k})", k + 1
            v = op.novo_pavimento(p, livre, cota, pe)
        niveis[v.id] = v
    ordem = sorted(niveis.values() or p.pavimentos, key=lambda v: v.cota)
    pav_de = lambda z: next((v for v in reversed(ordem) if v.cota <= z + 0.3), ordem[0])     # noqa: E731
    feitos, recusas = Counter(), list(obra.avisos)

    def tentar(o_que, fn):
        try:
            novo = fn()
            feitos[o_que] += 1
            return novo
        except (op.ErroOperacao, ValueError) as e:
            recusas.append(f"{o_que}: {e}")
            return None
    igual = lambda *pares: all(math.dist(a, b) < PERTO for a, b in pares)                    # noqa: E731
    existentes = list(p.paredes)
    for w in obra.paredes:
        a, b, pav = t(w.a), t(w.b), pav_de(w.z)
        velha = next((x for x in existentes if x.pav == pav.id and (igual(((x.x1, x.y1), a), ((x.x2, x.y2), b)) or
                                                                     igual(((x.x1, x.y1), b), ((x.x2, x.y2), a)))), None)
        if velha is not None:
            feitos["iguais"] += 1
            invertida = not igual(((velha.x1, velha.y1), a))
            parede, c = velha, math.dist(a, b)
        else:
            parede, invertida, c = tentar("paredes", lambda: op.nova_parede(p, pav.id, a, b, w.espessura, w.altura)), False, 0
            if parede is None:
                continue
        for v in w.vaos:
            centro = c - v["centro"] if invertida else v["centro"]
            if any(x.parede == parede.id and abs(x.centro - centro) < 0.02 for x in p.aberturas):
                continue
            tentar(v["tipo"] + "s", lambda: op.nova_abertura(p, parede.id, v["tipo"], centro, v["largura"], v["altura"],
                                                             v["peitoril"]))
    for s in obra.pilares:
        (x, y), pav = t((s["x"], s["y"])), pav_de(s["z"])
        if any(q.pav == pav.id and igual(((q.x, q.y), (x, y))) for q in p.pilares):
            feitos["iguais"] += 1
            continue
        tentar("pilares", lambda: estrutura.novo_pilar(
            p, pav.id, (x, y), forma=s["forma"], largura=s["largura"], comprimento=s["comprimento"], angulo=s["angulo"],
            base=round(s["z"] - pav.cota, 4), altura=s["altura"]))
    for s in obra.vigas:
        a, b = t(s["a"]), t(s["b"])
        pav = pav_de(s["topo"] - s["altura"] - 0.5)
        if any(q.pav == pav.id and igual(((q.x1, q.y1), a), ((q.x2, q.y2), b)) for q in p.vigas):
            feitos["iguais"] += 1
            continue
        tentar("vigas", lambda: estrutura.nova_viga(p, pav.id, a, b, largura=s["largura"], altura=s["altura"],
                                                    topo=round(s["topo"] - pav.cota, 4)))
    for s in obra.lajes:
        pts, pav = [t(q) for q in s["pontos"]], pav_de(s["topo"] - s["espessura"])
        forma = Polygon(pts)
        nivel = round(s["topo"] - pav.cota, 4)
        if any(q.pav == pav.id and abs(q.nivel - nivel) < 0.01 and Polygon(q.pontos).symmetric_difference(forma).area < 0.01
               for q in p.lajes):
            feitos["iguais"] += 1
            continue
        tentar("lajes", lambda: estrutura.nova_laje(p, pav.id, pts, espessura=s["espessura"], posicao="nivel", nivel=nivel))
    for s in obra.ambientes:
        (x, y), pav = t((s["x"], s["y"])), pav_de(s["z"])
        if any(m.pav == pav.id and math.dist((m.x, m.y), (x, y)) < 0.3 for m in p.ambientes):
            continue
        tentar("ambientes", lambda: op.novo_ambiente(p, pav.id, x, y, s["nome"], "seco"))
    por_pav: dict = {}
    for camada, itens in obra.contornos.items():
        for z, geom in itens:
            por_pav.setdefault(pav_de(z).id, []).append((camada, translate(geom, -dx, -dy)))
    for pav, itens in por_pav.items():
        fundo(p, pav, _dxf(itens), nome)
        feitos["fundos"] += 1
    if not feitos:
        raise ErroTroca("O arquivo não tem nada que o EletricaBIM reconheça." + "".join(f" {r}" for r in recusas[:2]))
    iguais = feitos.pop("iguais", 0)
    texto = "Recebido: " + (", ".join(f"{n} {_UM.get(o, o[:-1]) if n == 1 else o}" for o, n in feitos.items()) or "nada novo") + "."
    if iguais:
        texto += f" {iguais} item(ns) já estavam no projeto."
    if dx or dy:
        texto += f" As coordenadas eram de mapa: a obra foi trazida para a origem (−{dx:.0f}; −{dy:.0f})."
    if feitos["ambientes"]:
        texto += " Confira o uso (seco, molhado) de cada ambiente."
    if recusas:
        texto += f" {len(recusas)} ressalva(s): " + " ".join(recusas[:3])
    return texto


def fundo(p, pav, conteudo: bytes, nome: str):
    """Um DXF em metros, na posição em que está. Um fundo de mesmo nome no pavimento é trocado."""
    dados = fundos.ler_dxf(conteudo)
    chave = fundos._chave(conteudo, ".dxf")
    fundos._CACHE[chave] = dados
    p.recursos[chave] = conteudo
    p.fundos = [f for f in p.fundos if not (f.pav == pav and f.nome == nome and f.tipo == "dxf")]
    f = fundos.Fundo(p.novo_id("f"), pav, "dxf", nome, chave, escala=1.0, travado=True, opacidade=0.8, unidade="m")
    p.fundos.append(f)
    return f
