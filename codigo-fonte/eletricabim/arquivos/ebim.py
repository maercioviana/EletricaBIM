# SPDX-License-Identifier: GPL-3.0-or-later
"""Arquivo de projeto .ebim (ZIP com JSON e fundos), recuperação automática e modelos de projeto."""
from __future__ import annotations

import json
import msvcrt
import os
import shutil
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from ..modelo import estrutura
from ..modelo.projeto import Projeto

# 4: circuito e curva nos eletrodutos; 5: tipos de parede, eixos e lado das portas; 6: modelo das esquadrias;
# 7: pranchas, janelas e carimbo; 8: vistas; 9: elevações; 10: pilares e sapatas;
# 11: perspectiva e inclinação das vistas em 3D; 12: tabelas nas pranchas.
# Versões antigas recusam o arquivo novo, em vez de perder essas informações sem avisar.
FORMATO, VERSAO = "ebim", 12
PROIBIDOS = '<>:"/\\|?*'


class ErroArquivo(Exception):
    """Problema ao ler ou gravar; a mensagem é mostrada ao usuário."""


def _recursos_usados(projeto) -> set:
    """Arquivos guardados dentro do projeto que ele ainda usa: fundos e o logotipo do carimbo."""
    logo = projeto.carimbo.get("logo")
    return {f.recurso for f in projeto.fundos} | ({logo} if logo else set())


def salvar(projeto: Projeto, caminho, copia_anterior: bool = True) -> None:
    """Grava num temporário e troca de uma vez. A versão anterior fica em ``.bak``."""
    caminho = Path(caminho)
    tmp = caminho.with_name(caminho.name + ".tmp")
    usados = sorted(_recursos_usados(projeto))
    corpo = {"formato": FORMATO, "versao": VERSAO, "projeto": projeto.para_dict(), "recursos": usados}
    try:
        with open(tmp, "wb") as arq:
            with zipfile.ZipFile(arq, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("projeto.json", json.dumps(corpo, ensure_ascii=False, indent=1, allow_nan=False))
                for chave in usados:
                    z.writestr("recursos/" + chave, projeto.recursos[chave])
            arq.flush()
            os.fsync(arq.fileno())
        if copia_anterior and caminho.exists():
            shutil.copy2(caminho, caminho.with_name(caminho.name + ".bak"))
        os.replace(tmp, caminho)
    except (OSError, KeyError, ValueError) as e:
        raise ErroArquivo(f"Não foi possível salvar {caminho.name}: {e}") from e
    finally:
        if tmp.exists():
            tmp.unlink()


def abrir(caminho) -> Projeto:
    nome = Path(caminho).name
    try:
        with zipfile.ZipFile(caminho) as z:
            corpo = json.loads(z.read("projeto.json").decode("utf-8"))
            if corpo.get("formato") != FORMATO:
                raise ErroArquivo(f"{nome} não é um projeto do EletricaBIM.")
            if int(corpo["versao"]) > VERSAO:
                raise ErroArquivo(f"{nome} foi salvo por uma versão mais nova do programa. Atualize o EletricaBIM.")
            recursos = {c: z.read("recursos/" + c) for c in corpo["recursos"]}
        projeto = Projeto.de_dict(corpo["projeto"], recursos)
        try:
            estrutura.conferir_projeto(projeto)
        except ValueError as e:
            raise ErroArquivo(f"Não foi possível abrir {nome}: {e}") from e
        projeto.formato_origem = int(corpo["versao"])
        if not projeto.pavimentos or not _recursos_usados(projeto) <= set(recursos):
            raise ErroArquivo(f"{nome} está incompleto.")
        return projeto
    except ErroArquivo:
        raise
    except (OSError, zipfile.BadZipFile, KeyError, ValueError, TypeError, AttributeError, EOFError) as e:
        raise ErroArquivo(f"Não foi possível abrir {nome}: arquivo ausente, danificado ou de outro formato "
                          f"({type(e).__name__}).") from e


# -- recuperação ---------------------------------------------------------------

@dataclass
class Pendente:
    arquivo: Path
    origem: str | None
    quando: float


class Recuperacao:
    """Cada sessão mantém um arquivo de trava aberto. Trava livre com cópia presente = sessão interrompida."""

    def __init__(self, pasta):
        self.pasta = Path(pasta)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.base = self.pasta / f"rec-{uuid.uuid4().hex[:12]}"
        self._trava = open(self.base.with_suffix(".trava"), "wb")
        msvcrt.locking(self._trava.fileno(), msvcrt.LK_NBLCK, 1)

    def gravar(self, projeto, origem) -> None:
        salvar(projeto, self.base.with_suffix(".ebim"), copia_anterior=False)
        self.base.with_suffix(".json").write_text(json.dumps({"origem": str(origem) if origem else None}),
                                                  encoding="utf-8")

    def limpar(self) -> None:
        """Apaga a cópia desta sessão (o projeto foi salvo ou descartado)."""
        for s in (".ebim", ".json"):
            self.base.with_suffix(s).unlink(missing_ok=True)

    def _soltar(self):
        if not self._trava.closed:
            self._trava.seek(0)
            msvcrt.locking(self._trava.fileno(), msvcrt.LK_UNLCK, 1)
            self._trava.close()

    def simular_queda(self) -> None:
        self._soltar()

    def encerrar(self) -> None:
        self.limpar()
        self._soltar()
        self.base.with_suffix(".trava").unlink(missing_ok=True)

    @staticmethod
    def _abandonada(trava: Path) -> bool:
        try:
            with open(trava, "r+b") as f:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            return True
        except OSError:
            return False

    def pendentes(self) -> list:
        out = []
        for arq in self.pasta.glob("rec-*.ebim"):
            trava = arq.with_suffix(".trava")
            if arq.stem == self.base.name or (trava.exists() and not self._abandonada(trava)):
                continue
            try:
                origem = json.loads(arq.with_suffix(".json").read_text(encoding="utf-8")).get("origem")
            except (OSError, ValueError):
                origem = None
            out.append(Pendente(arq, origem, arq.stat().st_mtime))
        return sorted(out, key=lambda p: -p.quando)

    def remover(self, item: Pendente) -> None:
        for s in (".ebim", ".json", ".trava"):
            item.arquivo.with_suffix(s).unlink(missing_ok=True)


# -- modelos de projeto ----------------------------------------------------------

def salvar_modelo(projeto, nome: str, pasta) -> Path:
    nome = nome.strip()
    if not nome or any(c in PROIBIDOS for c in nome):
        raise ErroArquivo("Nome de modelo inválido (não use " + PROIBIDOS + ").")
    Path(pasta).mkdir(parents=True, exist_ok=True)
    destino = Path(pasta) / f"{nome}.ebim"
    salvar(projeto, destino)
    return destino


def listar_modelos(pasta) -> list:
    return [(a.stem, a) for a in sorted(Path(pasta).glob("*.ebim"))] if Path(pasta).exists() else []


def de_modelo(caminho) -> Projeto:
    p = abrir(caminho)
    p.nome = "Sem título"
    return p
