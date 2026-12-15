# SPDX-License-Identifier: GPL-3.0-or-later
"""DWG por um conversor que já esteja no computador; nenhum é embutido. O ODA e o CADCraft leem e gravam; o LibreDWG
que vem com o ArchBIM e o TubulacaoBIM só lê."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import suite
from .receber import ErroTroca

SEM_LEITOR = ("Não há conversor de DWG neste computador (ODA File Converter, CADCraft, ArchBIM ou TubulaçãoBIM). "
              "No programa de CAD, salve como DXF.")
SEM_GRAVADOR = "Gravar DWG pede o ODA File Converter ou o CADCraft instalado. Exporte em DXF: o AutoCAD abre igual."


def _cadcraft():
    padrao = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "CADCraft" / "cadcraft-cli.exe"
    return str(padrao) if padrao.is_file() else shutil.which("cadcraft-cli")


def _libredwg():
    for programa in ("ArchBIM", "TubulacaoBIM"):
        exe = suite.executavel(programa)
        achado = exe and exe.parent / "_internal" / "vendor" / "libredwg" / "bin" / "dwg2dxf.exe"
        if achado and achado.is_file():
            return str(achado)
    return shutil.which("dwg2dxf")


def _tem_oda() -> bool:
    from ezdxf.addons import odafc
    return odafc.is_installed()


def le() -> bool:
    return bool(_tem_oda() or _cadcraft() or _libredwg())


def grava() -> bool:
    return bool(_tem_oda() or _cadcraft())


def _rodar(*comando) -> str:
    try:
        r = subprocess.run([str(c) for c in comando], capture_output=True, timeout=300,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErroTroca(f"O conversor de DWG falhou: {e}") from e
    return (r.stderr or r.stdout).decode("utf-8", "replace").strip()[-300:]


def converter(origem, destino) -> None:
    """DWG para DXF ou DXF para DWG, conforme as extensões. A origem não muda."""
    origem, destino = Path(origem).resolve(), Path(destino).resolve()
    lendo = origem.suffix.lower() == ".dwg"
    if not (le() if lendo else grava()):
        raise ErroTroca(SEM_LEITOR if lendo else SEM_GRAVADOR)
    with tempfile.TemporaryDirectory() as tmp:          # nomes simples: conversores tropeçam em acento
        a, b = Path(tmp) / f"entra{origem.suffix.lower()}", Path(tmp) / f"sai{destino.suffix.lower()}"
        shutil.copyfile(origem, a)
        if _tem_oda():
            from ezdxf.addons import odafc
            try:
                odafc.convert(a, b)
                recado = ""
            except Exception as e:                       # noqa: BLE001 - programa externo
                recado = str(e)
        elif _cadcraft():
            recado = _rodar(_cadcraft(), "convert", a, b)
        else:
            recado = _rodar(_libredwg(), "-y", "-o", b, a)
        if not b.is_file() or not b.stat().st_size:
            raise ErroTroca(f"O conversor de DWG não gerou o arquivo. {recado}")
        if lendo:
            _consertar(b)
        shutil.copyfile(b, destino)


def _consertar(dxf: Path) -> None:
    """O DXF do LibreDWG às vezes traz identificador zerado, que a leitura normal recusa."""
    import ezdxf
    from ezdxf import recover
    try:
        ezdxf.readfile(dxf)
        return
    except Exception:                                    # noqa: BLE001
        pass
    linhas, limpas = dxf.read_bytes().decode("latin-1").split("\n"), []
    for k in range(0, len(linhas) - 1, 2):
        if not (linhas[k].strip() == "5" and linhas[k + 1].strip() == "0"):
            limpas += linhas[k:k + 2]
    dxf.write_bytes("\n".join(limpas).encode("latin-1"))
    try:
        recover.readfile(dxf)[0].saveas(dxf)
    except Exception as e:                               # noqa: BLE001
        raise ErroTroca(f"O DWG foi convertido, mas o desenho não pôde ser lido: {e}") from e
