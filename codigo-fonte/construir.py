# SPDX-License-Identifier: GPL-3.0-or-later
"""Gera o instalador: testes, PyInstaller (pasta), autoteste do pacote, licenças, código-fonte e NSIS.

Uso: .venv\\Scripts\\python.exe construir.py
"""
import importlib.metadata as md
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from eletricabim import __version__ as VERSAO  # noqa: E402

CONSTRUCAO, DIST, SAIDA = RAIZ / "build", RAIZ / "dist", RAIZ / "instalador" / "saida"
PACOTE = DIST / "EletricaBIM"
MAKENSIS = Path(r"C:\Program Files (x86)\NSIS\makensis.exe")
FORA = ["tkinter", "matplotlib", "pytest", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
        "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtMultimedia", "PySide6.Qt3DCore", "PySide6.QtCharts",
        "PySide6.QtDataVisualization", "reportlab"]
BIBLIOTECAS = ["PySide6", "PySide6_Essentials", "shiboken6", "ezdxf", "shapely", "numpy", "pillow", "fonttools",
               "pyparsing", "typing_extensions", "openpyxl", "et_xmlfile", "ifcopenshell", "pyinstaller"]
FONTES = ["eletricabim", "tests", "tests-plugin", "docs", "instalador/eletricabim.nsi", "instalador/licencas", "LICENSE", "exemplo/gerar_exemplo.py",
          "construir.py", "inicio.py", "pyproject.toml"]


def rodar(*args, **kw):
    print(">", " ".join(str(a) for a in args[:6]), "...", flush=True)
    r = subprocess.run([str(a) for a in args], cwd=RAIZ, stdin=subprocess.DEVNULL, **kw)
    if r.returncode != 0:
        sys.exit(f"FALHOU com código {r.returncode}: {args[0]} {args[1] if len(args) > 1 else ''}")


def gerar_icone() -> Path:
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PIL import Image
    from PySide6.QtWidgets import QApplication

    from eletricabim.interface.icones import icone_programa
    app = QApplication.instance() or QApplication([])
    CONSTRUCAO.mkdir(exist_ok=True)
    png, ico = CONSTRUCAO / "icone.png", CONSTRUCAO / "eletricabim.ico"
    assert icone_programa(256).save(str(png))
    Image.open(png).save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    os.environ.pop("QT_QPA_PLATFORM")
    del app
    return ico


def licencas_e_fontes():
    destino = PACOTE / "licencas"
    destino.mkdir(exist_ok=True)
    for nome in ("GPL-3.0.txt", "LGPL-3.0.txt"):
        shutil.copyfile(RAIZ / "instalador" / "licencas" / nome, destino / nome)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", destino / "Python.txt")
    linhas = [f"EletricaBIM {VERSAO} — GPL-3.0-or-later (ver GPL-3.0.txt). Sem qualquer garantia.",
              "O código-fonte do EletricaBIM está em codigo-fonte.zip, nesta instalação.", "",
              "Bibliotecas incluídas (versão, licença declarada, página do projeto):"]
    for nome in BIBLIOTECAS:
        try:
            d = md.distribution(nome)
        except md.PackageNotFoundError:
            continue
        meta = d.metadata
        lic = meta.get("License-Expression") or (meta.get("License") or "").split("\n")[0][:80] or "ver arquivos"
        urls = meta.get_all("Project-URL") or []
        linhas.append(f"- {nome} {d.version}: {lic}. {meta.get('Home-page') or (urls[0] if urls else '')}")
        for f in d.files or []:
            if any(s in f.name.upper() for s in ("LICEN", "COPYING")) and f.suffix.lower() in ("", ".txt", ".md",
                                                                                              ".rst"):
                origem = Path(d.locate_file(f))
                if origem.is_file():
                    shutil.copyfile(origem, destino / f"{nome}-{f.name}".replace(" ", "_"))
    linhas += ["", "Qt e PySide6 são usados sob a LGPL-3.0. As bibliotecas do Qt ficam em arquivos separados",
               "(pasta _internal\\PySide6) e podem ser substituídas. Código-fonte: https://download.qt.io e",
               "https://code.qt.io/cgit/pyside/pyside-setup.git",
               "ANTES DE DISTRIBUIR A TERCEIROS: garanta a oferta do código-fonte do Qt e das demais bibliotecas."]
    (destino / "LEIA-ME.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    with zipfile.ZipFile(PACOTE / "codigo-fonte.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for item in FONTES:
            caminho = RAIZ / item
            arquivos = [caminho] if caminho.is_file() else [a for a in caminho.rglob("*") if a.is_file()]
            for a in arquivos:
                if "__pycache__" not in a.parts and a.suffix != ".pyc":
                    z.write(a, a.relative_to(RAIZ))


def autoteste(exe: Path):
    with tempfile.TemporaryDirectory() as tmp:
        saida = Path(tmp) / "autoteste.txt"
        r = subprocess.run([str(exe), "--autoteste", str(saida)], timeout=180, stdin=subprocess.DEVNULL)
        texto = saida.read_text(encoding="utf-8") if saida.exists() else "(sem relatório)"
    print(texto)
    if r.returncode != 0 or not texto.rstrip().endswith("OK"):
        sys.exit(f"Autoteste de {exe} falhou (código {r.returncode}).")
    print("autoteste: código 0")


def main():
    rodar(sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests")
    ico = gerar_icone()
    if PACOTE.exists():
        shutil.rmtree(PACOTE)
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "EletricaBIM",
            "--icon", ico, "--distpath", DIST, "--workpath", CONSTRUCAO, "--specpath", CONSTRUCAO,
            "--add-data", f"{RAIZ / 'eletricabim' / 'dados'}{os.pathsep}eletricabim/dados",
            "--collect-submodules", "ezdxf", "--collect-data", "ezdxf",
            "--collect-all", "ifcopenshell"]
    for m in FORA:
        args += ["--exclude-module", m]
    rodar(*args, RAIZ / "inicio.py")
    shutil.copyfile(ico, PACOTE / "eletricabim.ico")
    licencas_e_fontes()
    autoteste(PACOTE / "EletricaBIM.exe")
    SAIDA.mkdir(parents=True, exist_ok=True)
    instalador = SAIDA / f"EletricaBIM-{VERSAO}-instalador.exe"
    tamanho = sum(a.stat().st_size for a in PACOTE.rglob("*") if a.is_file()) // 1024
    rodar(MAKENSIS, "/V2", "/INPUTCHARSET", "UTF8", f"/DVERSAO={VERSAO}", f"/DORIGEM={PACOTE}",
          f"/DSAIDA={instalador}", f"/DTAMANHO={tamanho}", RAIZ / "instalador" / "eletricabim.nsi")
    print(f"\nInstalador: {instalador} ({instalador.stat().st_size / 1e6:.1f} MB; instalado {tamanho / 1024:.0f} MB)")


if __name__ == "__main__":
    main()
