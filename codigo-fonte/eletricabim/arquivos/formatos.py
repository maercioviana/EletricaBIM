# SPDX-License-Identifier: GPL-3.0-or-later
"""Todos os formatos que o programa importa e exporta, num lugar só. A aba, os diálogos de arquivo, a tabela de
formatos e a linha de comando leem esta lista; um formato novo é mais um ``registrar``.

``importar(janela, caminho)`` e ``exportar(janela, caminho)`` devolvem o recado para a pessoa (vazio: desistiu ou não
há o que dizer) e lançam ``ValueError`` ou ``OSError``."""
from __future__ import annotations

import copy
import io
import json
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from . import dwg, ebim, fundos, modelo3d, pdf, planilha, receber, suite
from .receber import ErroTroca

ESCALA_DA_PLANTA = 50
PONTOS_POR_POLEGADA = 200
BRANCO = 0xFFFFFFFF


@dataclass(frozen=True)
class Formato:
    nome: str
    extensoes: tuple
    importar: object = None
    exportar: object = None
    entra: str = ""                            # o que se aproveita na importação
    sai: str = ""
    le: object = None                          # condição extra (um conversor instalado, por exemplo)
    grava: object = None


TODOS: list = []
SEM_SUPORTE = (
    ("Revit (RVT, RFA)", "formato fechado da Autodesk; no Revit, exporte IFC ou DWG"),
    ("Archicad (PLN, PLA)", "formato fechado da Graphisoft; no Archicad, exporte IFC"),
    ("SketchUp (SKP)", "abra no ArchBIM e receba dele pela suíte"),
    ("Navisworks (NWD, NWC)", "formato fechado da Autodesk; use IFC"),
    ("DWF e DGN", "pedem biblioteca paga; use DWG, DXF ou PDF"),
)


def registrar(*args, **kw) -> Formato:
    f = Formato(*args, **kw)
    TODOS.append(f)
    return f


def de(caminho, sentido: str) -> Formato:
    """``sentido``: "importar" ou "exportar"."""
    ext = Path(caminho).suffix.lower()
    for f in TODOS:
        if ext in f.extensoes and getattr(f, sentido):
            return f
    raise ErroTroca(f"O EletricaBIM não {'importa' if sentido == 'importar' else 'exporta'} arquivos "
                    f"{ext or 'sem extensão'}. Veja «Formatos».")


def filtro(sentido: str, so=None) -> str:
    """Para os diálogos de arquivo. ``so``: só um formato."""
    usados = [f for f in TODOS if getattr(f, sentido) and f in (so or f,)]
    linhas = [f"{f.nome} ({' '.join('*' + e for e in f.extensoes)})" for f in usados]
    if sentido == "importar" and so is None:
        linhas.insert(0, f"Todos os formatos ({' '.join(sorted({'*' + e for f in usados for e in f.extensoes}))})")
    return ";;".join(linhas)


# -- importar ------------------------------------------------------------------------

def _obra(ler):
    def fn(j, caminho):
        obra, recado = ler(caminho), []
        j.pranchas.voltar_a_planta()
        j.doc.executar("Importar modelo", lambda p: recado.append(receber.lancar(p, obra, Path(caminho).stem)))
        j.vista.enquadrar()
        return recado[0]
    return fn


def _imp_ebim(j, caminho):
    return f"Projeto aberto: {Path(caminho).name}." if j.confirmar_descarte() and j.abrir_arquivo(caminho) else ""


def _fundo(j, caminho, **opcoes):
    j.pranchas.voltar_a_planta()
    pav, novo = j.doc.projeto.pavimento_ativo, []
    j.doc.executar("Importar fundo", lambda p: novo.append(fundos.importar(p, caminho, pav, **opcoes)))
    j.vista.enquadrar()
    f = novo[0]
    return (f"Fundo «{f.nome}» importado" + (f" em {f.unidade}" if f.unidade else "")
            + ". Confira uma medida conhecida com «Calibrar» e depois trave o fundo.")


def _imp_dxf(j, caminho):
    unidade = j.perguntar_unidade()
    return "" if unidade is None else _fundo(j, caminho, unidade=unidade or None)


def _imp_dwg(j, caminho):
    unidade = j.perguntar_unidade()
    if unidade is None:
        return ""
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / (Path(caminho).stem + ".dxf")
        dwg.converter(caminho, saida)
        return _fundo(j, saida, unidade=unidade or None)


def _como_png(j, imagem, nome, largura_m):
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / (nome + ".png")
        if not imagem.save(str(saida), "PNG"):
            raise ErroTroca("Não consegui converter a imagem.")
        return _fundo(j, saida, largura_m=largura_m)


def _imp_imagem(j, caminho):
    largura = j.perguntar_numero("Imagem", "Largura estimada da imagem (m):", 20.0)
    if largura is None:
        return ""
    if Path(caminho).suffix.lower() in fundos.EXT_IMAGEM:
        return _fundo(j, caminho, largura_m=largura)
    from PIL import Image
    from PySide6.QtGui import QImage
    buf = io.BytesIO()
    try:
        with Image.open(caminho) as img:
            img.convert("RGB").save(buf, "PNG")
    except Exception as e:                               # noqa: BLE001 - o leitor lança vários tipos
        raise ErroTroca(f"Não consegui ler a imagem: {e}") from e
    return _como_png(j, QImage.fromData(buf.getvalue()), Path(caminho).stem, largura)


def _papel_branco(tamanho):
    from PySide6.QtGui import QImage
    folha = QImage(tamanho, QImage.Format_RGB32)
    if folha.isNull():
        raise ErroTroca("O desenho é grande demais para virar imagem.")
    folha.fill(BRANCO)
    return folha


def _imp_pdf(j, caminho):
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QPainter
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument()
    if doc.load(str(caminho)) != QPdfDocument.Error.None_ or not doc.pageCount():
        raise ErroTroca("Não consegui ler o PDF. Se ele tem senha, retire-a antes.")
    paginas = doc.pageCount()
    pagina = 1.0 if paginas == 1 else j.perguntar_numero("PDF", f"Página (1 a {paginas}):", 1, 0)
    escala = None if pagina is None else j.perguntar_numero("PDF", "Escala do desenho, 1:", 50, 0)
    if escala is None:
        return ""
    k = int(pagina) - 1
    if not 0 <= k < paginas:
        raise ErroTroca(f"O PDF tem {paginas} página(s).")
    tam = doc.pagePointSize(k)                           # pontos de 1/72 de polegada
    passo = min(PONTOS_POR_POLEGADA / 72.0, 9000 / max(tam.width(), tam.height()))
    traco = doc.render(k, QSize(round(tam.width() * passo), round(tam.height() * passo)))
    folha = _papel_branco(traco.size())                  # a página vem com fundo transparente
    pintor = QPainter(folha)
    pintor.drawImage(0, 0, traco)
    pintor.end()
    doc.close()
    return _como_png(j, folha, Path(caminho).stem, tam.width() / 72.0 * 0.0254 * escala)


def _imp_svg(j, caminho):
    from PySide6.QtGui import QPainter
    from PySide6.QtSvg import QSvgRenderer
    svg = QSvgRenderer(str(caminho))
    tam = svg.defaultSize()
    if not svg.isValid() or tam.isEmpty():
        raise ErroTroca("Não consegui ler o SVG.")
    largura = j.perguntar_numero("SVG", "Largura real do desenho (m):", 20.0)
    if largura is None:
        return ""
    folha = _papel_branco(tam * (4000 / max(tam.width(), tam.height())))
    pintor = QPainter(folha)
    svg.render(pintor)
    pintor.end()
    return _como_png(j, folha, Path(caminho).stem, largura)


def _imp_json(j, caminho):
    try:
        corpo = json.loads(Path(caminho).read_text(encoding="utf-8"))
        corpo = {**corpo, "recursos": [], "projeto": {**corpo["projeto"], "fundos": []}}
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ErroTroca(f"Este JSON não é um projeto do EletricaBIM ({type(e).__name__}).") from e
    with tempfile.TemporaryDirectory() as tmp:            # pela mesma porta do .ebim: as mesmas conferências
        pacote = Path(tmp) / Path(caminho).with_suffix(".ebim").name
        with zipfile.ZipFile(pacote, "w") as z:
            z.writestr("projeto.json", json.dumps(corpo))
        try:
            projeto = ebim.abrir(pacote)
        except ebim.ErroArquivo as e:
            raise ErroTroca(str(e)) from e
    if not j.confirmar_descarte():
        return ""
    j._trocar_documento(projeto, None, modificado=True)
    return "Projeto aberto a partir do JSON, sem os fundos. Salve como .ebim."


def _imp_choques(j, caminho):
    return j.troca.mostrar_choques(suite.ler_choques(j.doc.projeto, caminho))


# -- exportar ------------------------------------------------------------------------

def folha_da_tela(j):
    """O que está na tela como folha de papel: a prancha, a vista ou a planta do pavimento (com os fundos)."""
    from ..desenho import folha as desenho_folha
    from ..desenho import pintor_qt
    from ..modelo import vistas
    p, cat = j.doc.projeto, j.catalogo
    if j.prancha_ativa:
        return desenho_folha.compor(p, cat, j.prancha_ativa, pintor_qt.medir, j.cadastro)
    ident = j.vista_aberta
    if not ident:
        p = copy.copy(p)                                  # a vista só serve para desenhar: não entra no projeto
        p.vistas = list(p.vistas)
        v = vistas.nova(p, "planta", p.pavimento_ativo, fundo=True)
        v.camadas = {c.nome: c.visivel for c in p.camadas}
        ident = v.id
    return desenho_folha.pagina_da_vista(p, cat, ident, pintor_qt.medir, ESCALA_DA_PLANTA)


def _exp_pdf(j, caminho):
    pdf.exportar([folha_da_tela(j)], j.doc.projeto.recursos, caminho)
    return ""


def _pintar(j, folha, destino, k):
    from PySide6.QtGui import QPainter

    from ..desenho import pintor_qt
    pintor = QPainter()
    if not pintor.begin(destino):
        raise ErroTroca("Não foi possível gravar. Confira se a pasta existe e se há permissão.")
    pintor.setRenderHint(QPainter.Antialiasing)
    pintor.scale(k, k)
    pintor_qt.pintar(pintor, folha, j.doc.projeto.recursos)
    pintor.end()


def _exp_svg(j, caminho):
    from PySide6.QtCore import QRectF, QSize
    from PySide6.QtSvg import QSvgGenerator
    folha, k = folha_da_tela(j), 10.0
    g = QSvgGenerator()
    g.setFileName(str(caminho))
    g.setResolution(round(25.4 * k))                      # 10 unidades por mm: o tamanho impresso sai certo
    g.setSize(QSize(round(folha.largura * k), round(folha.altura * k)))
    g.setViewBox(QRectF(0, 0, folha.largura * k, folha.altura * k))
    g.setTitle(Path(caminho).stem)
    _pintar(j, folha, g, k)
    return ""


def _exp_imagem(j, caminho):
    from PySide6.QtCore import QSize
    folha = folha_da_tela(j)
    k = min(PONTOS_POR_POLEGADA / 25.4, 12000 / max(folha.largura, folha.altura))
    img = _papel_branco(QSize(round(folha.largura * k), round(folha.altura * k)))
    img.setDotsPerMeterX(round(k * 1000))
    img.setDotsPerMeterY(round(k * 1000))
    _pintar(j, folha, img, k)
    if not img.save(str(caminho)):
        raise ErroTroca("Não foi possível gravar a imagem.")
    return ""


def _exp_dxf(j, caminho):
    modelo3d.salvar_dxf(j.doc.projeto, j.catalogo, caminho)
    return "Em metros, com as camadas do projeto."


def _exp_dwg(j, caminho):
    with tempfile.TemporaryDirectory() as tmp:
        origem = Path(tmp) / "planta.dxf"
        modelo3d.salvar_dxf(j.doc.projeto, j.catalogo, origem)
        dwg.converter(origem, caminho)
    return "Em metros, com as camadas do projeto."


def _exp_3d(salvar):
    """``salvar(projeto, peças, caminho)``"""
    def fn(j, caminho):
        lista = modelo3d.pecas(j.doc.projeto, j.catalogo)
        if not lista:
            raise ErroTroca("Não há nada visível para exportar.")
        salvar(j.doc.projeto, lista, caminho)
        return f"{len(lista)} item(ns) das camadas visíveis."
    return fn


def _malha(salvar):
    return _exp_3d(lambda _p, lista, caminho: salvar(lista, caminho))


def _exp_ebim(j, caminho):
    ebim.salvar(j.doc.projeto, caminho)
    return "É uma cópia: o projeto aberto continua no arquivo de antes."


def _exp_json(j, caminho):
    d = {"formato": ebim.FORMATO, "versao": ebim.VERSAO, "projeto": j.doc.projeto.para_dict()}
    Path(caminho).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return "Todos os dados do projeto em texto, sem os fundos."


def _exp_planilha(j, caminho):
    from ..materiais import lista as materiais
    lista = materiais.levantar(j.doc.projeto, j.catalogo, j.cadastro)
    if Path(caminho).suffix.lower() == ".csv":
        Path(caminho).write_text(planilha.csv_lista(lista, j.doc.projeto), encoding="utf-8-sig")
    else:
        planilha.exportar_lista(lista, j.doc.projeto, caminho)
    return "Lista de materiais do projeto."


_TELA = "a prancha, a vista ou a planta que está na tela"
registrar("Projeto EletricaBIM", (".ebim",), _imp_ebim, _exp_ebim, "o projeto inteiro", "cópia do projeto")
registrar("AutoCAD DXF", (".dxf",), _imp_dxf, _exp_dxf, "linhas como fundo, com captura de pontos",
          "planta de todos os pavimentos, em metros")
registrar("AutoCAD DWG", (".dwg",), _imp_dwg, _exp_dwg, "linhas como fundo, com captura de pontos",
          "planta de todos os pavimentos, em metros", le=dwg.le, grava=dwg.grava)
registrar("PDF", (".pdf",), _imp_pdf, _exp_pdf, "a página como imagem de fundo, na escala", _TELA)
registrar("SVG", (".svg",), _imp_svg, _exp_svg, "o desenho como imagem de fundo", f"{_TELA}, em vetor")
registrar("Imagem", (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".gif"), _imp_imagem, None,
          "imagem de fundo, para calibrar")
registrar("Imagem PNG", (".png",), None, _exp_imagem, sai=_TELA)
registrar("Imagem JPG", (".jpg", ".jpeg"), None, _exp_imagem, sai=_TELA)
registrar("IFC (BIM)", (".ifc",), _obra(receber.ler_ifc), _exp_3d(modelo3d.salvar_ifc),
          "paredes retas, portas, janelas, pilares, vigas, lajes e ambientes editáveis; o resto como fundo",
          "IFC4 com os itens das camadas visíveis, classes e propriedades")
registrar("ArchBIM e TubulaçãoBIM (IGZ)", (".igz",), _obra(receber.ler_igz), _malha(modelo3d.salvar_igz),
          "elementos do ArchBIM editáveis; tubos e outros objetos como fundo", "a elétrica em 3D")
registrar("EstrutCALC", (".ecalc",), _obra(receber.ler_ecalc), None, "pilares, vigas e lajes editáveis")
registrar("ClashBIM", (".clashbim",), _imp_choques, None, "a lista de interferências, com o item de cada uma")
registrar("Wavefront OBJ", (".obj",), None, _malha(modelo3d.salvar_obj), sai="malha 3D com cores")
registrar("glTF binário (GLB)", (".glb",), None, _malha(modelo3d.salvar_glb), sai="malha 3D com cores")
registrar("STL", (".stl",), None, _malha(modelo3d.salvar_stl), sai="malha 3D, sem cores")
registrar("Planilha Excel", (".xlsx",), lambda j, c: j.importar_pecas(c), _exp_planilha, "cadastro de peças e preços",
          "lista de materiais")
registrar("Planilha CSV", (".csv",), None, _exp_planilha, sai="lista de materiais")
registrar("Dados em JSON", (".json",), _imp_json, _exp_json, "projeto que o EletricaBIM exportou em JSON",
          "todos os dados do projeto")
