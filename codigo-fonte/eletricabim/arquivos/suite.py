# SPDX-License-Identifier: GPL-3.0-or-later
"""Comunicação com os programas da mesma suíte: ArchBIM, TubulacaoBIM, EstrutCALC e ClashBIM.

Dois caminhos. A pasta de troca (Documentos\\ArchBIM\\Troca, a mesma que o ArchBIM já usa) serve a todos. Com o
ArchBIM ou o TubulacaoBIM abertos e a «Ponte de IA (MCP)» deles ligada, a conversa é direta: um soquete só deste
computador (127.0.0.1), uma linha JSON por pedido, e o modelo entra ou sai do documento aberto na hora."""
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path

from . import modelo3d, receber

PROGRAMAS = {
    "ArchBIM": {"rotulo": "ArchBIM", "papel": "arquitetura: manda paredes, vãos e estrutura; recebe a elétrica em 3D",
                "formato": "igz", "linha_de_comando": True, "ponte": True},
    "TubulacaoBIM": {"rotulo": "TubulaçãoBIM", "papel": "tubulação: manda o traçado; recebe a elétrica em 3D",
                     "formato": "igz", "linha_de_comando": True, "ponte": True},
    "EstrutCALC": {"rotulo": "EstrutCALC", "papel": "estrutura: manda pilares, vigas e lajes; recebe a planta em DXF",
                   "formato": "dxf", "linha_de_comando": False, "ponte": False},
    "ClashBIM": {"rotulo": "ClashBIM", "papel": "interferências: recebe o IFC e devolve os choques encontrados",
                 "formato": "ifc", "linha_de_comando": True, "ponte": False},
}
PROTOCOLO = 2
LIMITE_RESPOSTA = 64 * 1024 * 1024


class ErroSuite(ValueError):
    pass


def nome_de_arquivo(nome: str) -> str:
    return re.sub(r"[^\w\- ]", "_", nome or "").strip() or "projeto"


def pasta_de_troca() -> Path:
    base = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Documents" / "ArchBIM" / "Troca"
    base.mkdir(parents=True, exist_ok=True)
    return base


def executavel(programa: str) -> Path | None:
    exe = f"{programa}.exe"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{programa}") as k:
            achado = Path(winreg.QueryValueEx(k, "InstallLocation")[0]) / exe
            if achado.is_file():
                return achado
    except (ImportError, OSError):
        pass
    padrao = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / programa / exe
    return padrao if padrao.is_file() else None


def abrir(programa: str, arquivos=()) -> None:
    exe = executavel(programa)
    if exe is None:
        raise ErroSuite(f"O {programa} não está instalado neste computador.")
    extras = [str(a) for a in arquivos] if PROGRAMAS[programa]["linha_de_comando"] else []
    try:
        subprocess.Popen([str(exe), *extras], cwd=str(exe.parent))
    except OSError as e:
        raise ErroSuite(f"Não consegui abrir o {programa}: {e}") from e


# -- pasta de troca --------------------------------------------------------------

def gravar_envio(p, cat, programa: str, pasta: Path | None = None) -> Path:
    formato = PROGRAMAS[programa]["formato"]
    destino = (pasta or pasta_de_troca()) / f"{nome_de_arquivo(p.nome)}-eletrica-{programa}.{formato}"
    lista = modelo3d.pecas(p, cat)
    if not lista:
        raise ErroSuite("O projeto ainda não tem nada visível para enviar.")
    if formato == "dxf":
        modelo3d.salvar_dxf(p, cat, destino)
    elif formato == "ifc":
        modelo3d.salvar_ifc(p, lista, destino)
    else:
        modelo3d.salvar_igz(lista, destino)
    return destino


def recebidos(pasta: Path) -> list:
    """Os arquivos da pasta que outro programa deixou e o EletricaBIM sabe ler, do mais novo para o mais antigo.
    O ArchBIM põe no fim do nome para quem é: o que vai para outro programa não aparece."""
    lidos = (".igz", ".ifc", ".dxf", ".ecalc", ".clashbim")
    outros = tuple(f"-{n}" for n in PROGRAMAS)
    achados = [f for f in Path(pasta).iterdir() if f.is_file() and f.suffix.lower() in lidos
               and "-eletrica-" not in f.name and not f.stem.endswith(outros)]
    return sorted(achados, key=lambda f: f.stat().st_mtime, reverse=True)


# -- conversa direta ---------------------------------------------------------------

@dataclass(frozen=True)
class Documento:
    """Um documento aberto agora no ArchBIM ou no TubulacaoBIM."""
    programa: str
    porta: int
    instancia: str
    ident: str
    nome: str


def _pedir(porta: int, ferramenta: str, tempo: float, **extra) -> dict:
    pedido = json.dumps({"id": 1, "tool": ferramenta, **extra}) + "\n"
    try:
        with socket.create_connection(("127.0.0.1", porta), timeout=min(tempo, 2.0)) as s:
            s.settimeout(tempo)
            s.sendall(pedido.encode())
            resposta = b""
            while not resposta.endswith(b"\n") and len(resposta) < LIMITE_RESPOSTA:
                parte = s.recv(65536)
                if not parte:
                    break
                resposta += parte
        r = json.loads(resposta)
    except (OSError, ValueError) as e:
        raise ErroSuite(f"O outro programa não respondeu: {e}") from e
    if not isinstance(r, dict) or not r.get("ok"):
        raise ErroSuite(f"O outro programa recusou o pedido: {r.get('error') if isinstance(r, dict) else r}")
    return r.get("result") or {}


def documentos(programa: str, registro: Path | None = None) -> list:
    """Os documentos abertos com a ponte ligada. O registro diz só a porta; quem responde é a janela viva."""
    if not PROGRAMAS[programa]["ponte"]:
        return []
    registro = registro or Path(os.environ.get("LOCALAPPDATA", "")) / programa / "ai-bridges"
    saida = []
    for arquivo in sorted(registro.glob("*.json")):
        try:
            d = json.loads(arquivo.read_text(encoding="utf-8"))
            if d.get("protocol") != PROTOCOLO or d.get("host") != "127.0.0.1" or not 0 < int(d["port"]) < 65536:
                continue
            for x in _pedir(int(d["port"]), "list_documents", 3.0).get("documents", []):
                saida.append(Documento(programa, int(d["port"]), x["instance_id"], x["document_id"],
                                       x.get("name") or "Sem título"))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue                                  # registro de uma janela que já fechou
    return saida


def _rodar(doc: Documento, codigo: str) -> None:
    r = _pedir(doc.porta, "run_python", 120.0, instance_id=doc.instancia, document_id=doc.ident, args={"code": codigo})
    if r.get("error"):
        raise ErroSuite(f"O {doc.programa} não concluiu: {str(r['error']).strip().splitlines()[-1]}")


_ENVIAR = """
from pathlib import Path
from core.group import Group
from core.insert import import_document_as_component
from core.mesh import Mesh
from core.scene import Scene
from formats import igz
_c = Scene()
igz.load_into(_c, Path({arquivo!r}))
for _g in [g for g in groups if (getattr(g, "ext", None) or {{}}).get("eletricabim") == {projeto!r}]:
    groups.remove(_g)
_m = import_document_as_component(scene, _c, {nome!r})
_g = Group(Mesh(), name={nome!r})
_g.adopt([_m])
_g.ext = {{"eletricabim": {projeto!r}}}
groups.append(_g)
"""
_RECEBER = """
from pathlib import Path
from formats import igz
igz.save_scene(scene, Path({arquivo!r}))
"""


def enviar_ao_vivo(p, cat, doc: Documento, pasta: Path | None = None) -> Path:
    """Põe a elétrica no documento aberto, num grupo só. Mandar de novo troca o grupo; lá, Ctrl+Z desfaz."""
    arquivo = gravar_envio(p, cat, doc.programa, pasta)
    _rodar(doc, _ENVIAR.format(arquivo=str(arquivo), projeto=p.nome, nome=f"Elétrica · {p.nome}"))
    return arquivo


def receber_ao_vivo(doc: Documento, pasta: Path | None = None) -> Path:
    """Uma cópia do documento como está na tela, mesmo sem salvar. O documento de lá não muda."""
    destino = (pasta or pasta_de_troca()) / f"{nome_de_arquivo(Path(doc.nome).stem)}-{doc.programa}-EletricaBIM.igz"
    destino.unlink(missing_ok=True)
    _rodar(doc, _RECEBER.format(arquivo=str(destino)))
    if not destino.is_file():
        raise ErroSuite(f"O {doc.programa} não gravou o modelo.")
    return destino


# -- resultado do ClashBIM ------------------------------------------------------------

@dataclass(frozen=True)
class Choque:
    item: str                     # id no EletricaBIM
    outro: str
    teste: str
    ponto: tuple
    profundidade: float
    situacao: str
    comentario: str


def ler_choques(p, caminho) -> list:
    """Os choques em que um dos lados é deste projeto, do mais fundo ao mais raso."""
    try:
        import ifcopenshell.guid
    except ImportError as e:
        raise ErroSuite("Esta instalação não tem o leitor de IFC.") from e
    meus = {}
    for lista in (p.paredes, p.aberturas, p.elementos, p.eletrodutos, p.pilares, p.sapatas, p.vigas, p.lajes):
        meus.update({ifcopenshell.guid.compress(modelo3d.guid(x.id).hex): x.id for x in lista})
    try:
        with zipfile.ZipFile(caminho) as z:
            if z.getinfo("project.json").file_size > receber.MAX_ARQUIVO:
                raise ErroSuite("O arquivo é grande demais.")
            d = json.loads(z.read("project.json"))
        saida = []
        for teste, itens in (d.get("results") or {}).items():
            for c in itens:
                a, b = meus.get(c["a_id"]), meus.get(c["b_id"])
                if a or b:
                    saida.append(Choque(a or b, b if a and b else (c["b_id"] if a else c["a_id"]), teste,
                                        tuple(float(v) for v in c["point"]), abs(float(c.get("depth") or 0.0)),
                                        str(c.get("status") or ""), str(c.get("comment") or "")))
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:
        if isinstance(e, ErroSuite):
            raise
        raise ErroSuite(f"Não consegui ler o projeto do ClashBIM: {e}") from e
    return sorted(saida, key=lambda c: -c.profundidade)
