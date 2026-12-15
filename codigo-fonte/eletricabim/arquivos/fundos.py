# SPDX-License-Identifier: GPL-3.0-or-later
"""Fundos de arquitetura: DXF (linhas) e imagem. Leitura de DXF trazida do plugin Elétrica."""
from __future__ import annotations

import hashlib
import io
import math
import os
import tempfile
from pathlib import Path

from PIL import Image

from ..modelo.operacoes import ErroOperacao
from ..modelo.projeto import Fundo

UNIDADES = {"mm": 0.001, "cm": 0.01, "m": 1.0, "pol": 0.0254, "pé": 0.3048}
INSUNITS = {1: "pol", 2: "pé", 4: "mm", 5: "cm", 6: "m"}
EXT_IMAGEM = (".png", ".jpg", ".jpeg", ".bmp")
MAX_SEGMENTOS = 400_000
_CACHE: dict = {}                     # chave do recurso -> DXF interpretado
_SEGMENTOS: dict = {}                 # (recurso, posição, escala, giro) -> segmentos em metros


class ErroFundo(ValueError):
    pass


def unidade_provavel(bbox) -> str:
    """Quando o DXF não diz a unidade: um edifício tem de 5 a 100 m."""
    d = max(bbox[2] - bbox[0], bbox[3] - bbox[1])
    return "mm" if d > 1500 else "cm" if d > 150 else "m"


def _interpretar(caminho) -> dict:
    import ezdxf
    from ezdxf import bbox as ezbbox
    from ezdxf import path as ezpath
    try:
        doc = ezdxf.readfile(caminho)
    except Exception as e:                                    # noqa: BLE001 - o ezdxf lança vários tipos
        raise ErroFundo(f"Não consegui ler o DXF: {e}") from e
    msp = doc.modelspace()
    try:
        ext = ezbbox.extents(msp)
        flecha = max(ext.size.x, ext.size.y, 1e-9) / 4000.0
    except Exception:                                         # noqa: BLE001
        flecha = 0.01
    camadas, total = {}, 0

    def visitar(e, nivel=0):
        nonlocal total
        t = e.dxftype()
        if t == "INSERT":
            if nivel < 5:
                for v in e.virtual_entities():
                    visitar(v, nivel + 1)
            return
        if t not in ("LINE", "ARC", "CIRCLE", "ELLIPSE", "LWPOLYLINE", "POLYLINE", "SPLINE"):
            return
        try:
            caminhos = [[(v.x, v.y) for v in sub.flattening(flecha)] for sub in ezpath.make_path(e).sub_paths()]
        except Exception:                                     # noqa: BLE001
            return
        for pts in caminhos:
            if len(pts) >= 2:
                camadas.setdefault(e.dxf.get("layer", "0"), []).append(pts)
                total += len(pts) - 1
        if total > MAX_SEGMENTOS:
            raise ErroFundo(f"DXF com mais de {MAX_SEGMENTOS} segmentos: apague hachuras e detalhes antes.")
    for e in msp:
        visitar(e)
    if not camadas:
        raise ErroFundo("O DXF não tem linhas, polilinhas ou arcos no espaço-modelo.")
    xs = [q[0] for pls in camadas.values() for pl in pls for q in pl]
    ys = [q[1] for pls in camadas.values() for pl in pls for q in pl]
    return {"unidade": INSUNITS.get(int(doc.header.get("$INSUNITS", 0) or 0)), "camadas": camadas,
            "bbox": (min(xs), min(ys), max(xs), max(ys)), "segmentos": total}


def ler_dxf(conteudo: bytes) -> dict:
    fd, tmp = tempfile.mkstemp(suffix=".dxf")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(conteudo)
        return _interpretar(tmp)
    finally:
        os.unlink(tmp)


def dxf_do(projeto, fundo) -> dict:
    if fundo.recurso not in _CACHE:
        _CACHE[fundo.recurso] = ler_dxf(projeto.recursos[fundo.recurso])
    return _CACHE[fundo.recurso]


def _chave(conteudo: bytes, ext: str) -> str:
    return hashlib.sha256(conteudo).hexdigest()[:20] + ext


def _ler_bytes(caminho) -> bytes:
    try:
        return Path(caminho).read_bytes()
    except OSError as e:
        raise ErroFundo(f"Não consegui ler o arquivo: {e}") from e


def importar_dxf(projeto, caminho, pav, unidade=None) -> Fundo:
    conteudo = _ler_bytes(caminho)
    dados = ler_dxf(conteudo)
    unidade = unidade or dados["unidade"] or unidade_provavel(dados["bbox"])
    k = UNIDADES[unidade]
    chave = _chave(conteudo, ".dxf")
    _CACHE[chave] = dados
    projeto.recursos[chave] = conteudo
    # canto inferior esquerdo do desenho na origem
    f = Fundo(projeto.novo_id("f"), pav, "dxf", Path(caminho).stem, chave, x=-dados["bbox"][0] * k,
              y=-dados["bbox"][1] * k, escala=k, travado=False, opacidade=0.8, unidade=unidade)
    projeto.fundos.append(f)
    return f


def importar_imagem(projeto, caminho, pav, largura_m: float = 20.0) -> Fundo:
    conteudo = _ler_bytes(caminho)
    try:
        with Image.open(io.BytesIO(conteudo)) as img:
            img.verify()
        with Image.open(io.BytesIO(conteudo)) as img:
            w, h = img.size
    except Exception as e:                                    # noqa: BLE001
        raise ErroFundo(f"Não consegui ler a imagem: {e}") from e
    if largura_m <= 0:
        raise ErroFundo("A largura estimada deve ser positiva.")
    chave = _chave(conteudo, Path(caminho).suffix.lower())
    projeto.recursos[chave] = conteudo
    f = Fundo(projeto.novo_id("f"), pav, "imagem", Path(caminho).stem, chave, escala=largura_m / w,
              largura_px=w, altura_px=h)
    projeto.fundos.append(f)
    return f


def importar(projeto, caminho, pav, **opcoes) -> Fundo:
    ext = Path(caminho).suffix.lower()
    if ext == ".dxf":
        return importar_dxf(projeto, caminho, pav, opcoes.get("unidade"))
    if ext in EXT_IMAGEM:
        return importar_imagem(projeto, caminho, pav, opcoes.get("largura_m", 20.0))
    if ext == ".pdf":
        raise ErroFundo("PDF não é importado nesta versão: exporte a página como imagem (PNG).")
    raise ErroFundo(f"Formato não suportado: {ext or 'sem extensão'}.")


def transformar(f: Fundo, ponto):
    """Coordenada do arquivo (DXF: unidades do desenho; imagem: pixels com y para cima) -> metros."""
    c, s = math.cos(math.radians(f.rotacao)), math.sin(math.radians(f.rotacao))
    x, y = ponto[0] * f.escala, ponto[1] * f.escala
    return f.x + x * c - y * s, f.y + x * s + y * c


def cantos(f: Fundo) -> list:
    return [transformar(f, q) for q in ((0, 0), (f.largura_px, 0), (f.largura_px, f.altura_px), (0, f.altura_px))]


def segmentos(projeto, f: Fundo) -> list:
    """Segmentos do DXF em metros (para desenhar e para os snaps)."""
    if f.tipo != "dxf":
        return []
    chave = (f.recurso, f.x, f.y, f.escala, f.rotacao)
    if chave not in _SEGMENTOS:
        while len(_SEGMENTOS) >= 8:
            _SEGMENTOS.pop(next(iter(_SEGMENTOS)))
        _SEGMENTOS[chave] = [(transformar(f, a), transformar(f, b)) for pls in dxf_do(projeto, f)["camadas"].values()
                             for pl in pls for a, b in zip(pl, pl[1:])]
    return _SEGMENTOS[chave]                           # lista compartilhada: não modificar


def calibrar(projeto, fundo_id, a, b, distancia_real: float) -> float:
    """Reescala o fundo para a distância a-b valer ``distancia_real``; o ponto ``a`` não se move."""
    f = projeto.fundo(fundo_id)
    if f.travado or (projeto.camada(f.camada) and projeto.camada(f.camada).travada):
        raise ErroOperacao(f"O fundo «{f.nome}» está travado.")
    medida = math.dist(a, b)
    if medida < 1e-9 or distancia_real <= 0:
        raise ErroOperacao("Clique dois pontos diferentes e informe uma distância positiva.")
    k = distancia_real / medida
    f.escala *= k
    f.x, f.y = a[0] + (f.x - a[0]) * k, a[1] + (f.y - a[1]) * k
    return k
