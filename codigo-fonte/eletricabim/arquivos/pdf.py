# SPDX-License-Identifier: GPL-3.0-or-later
"""Exportação das pranchas em PDF vetorial: uma página por folha, cada uma na sua medida."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QMarginsF, QSizeF
from PySide6.QtGui import QImage, QPageLayout, QPageSize, QPainter, QPdfWriter

from ..desenho import pintor_qt
from ..desenho.primitivas import Figura, Grupo

RESOLUCAO = 1200


class ErroPdf(Exception):
    """Não foi possível gerar o PDF; a mensagem é mostrada ao usuário."""


def _figuras(itens):
    for i in itens:
        if isinstance(i, Figura):
            yield i
        elif isinstance(i, Grupo):
            yield from _figuras(i.itens)


def _pagina(escritor, folha) -> None:
    tamanho = QPageSize(QSizeF(folha.largura, folha.altura), QPageSize.Millimeter, "", QPageSize.ExactMatch)
    escritor.setPageLayout(QPageLayout(tamanho, QPageLayout.Portrait, QMarginsF(0, 0, 0, 0),
                                       QPageLayout.Millimeter, QMarginsF(0, 0, 0, 0)))
    escritor.setPageMargins(QMarginsF(0, 0, 0, 0))


def exportar(folhas, recursos, caminho) -> None:
    """Grava num temporário e troca de uma vez: ou sai o arquivo inteiro, ou o que havia fica como estava."""
    if not folhas:
        raise ErroPdf("Não há prancha para exportar.")
    for figura in (f for folha in folhas for f in _figuras(folha.itens)):
        if QImage.fromData(recursos.get(figura.recurso, b"")).isNull():
            raise ErroPdf("O PDF não foi gerado: uma imagem do projeto (logotipo ou fundo) não pôde ser lida.")
    caminho = Path(caminho)
    tmp = caminho.with_name(caminho.name + ".tmp")
    try:
        escritor = QPdfWriter(str(tmp))
        escritor.setResolution(RESOLUCAO)
        escritor.setCreator("EletricaBIM")
        escritor.setTitle(caminho.stem)
        _pagina(escritor, folhas[0])
        pintor = QPainter()
        if not pintor.begin(escritor):
            raise ErroPdf(f"Não foi possível gravar em {caminho.parent}. Confira se a pasta existe e se há permissão.")
        try:
            for k, folha in enumerate(folhas):
                if k:
                    _pagina(escritor, folha)
                    escritor.newPage()
                pintor.save()
                pintor.scale(RESOLUCAO / 25.4, RESOLUCAO / 25.4)
                pintor_qt.pintar(pintor, folha, recursos)
                pintor.restore()
        finally:
            pintor.end()
        del escritor                                  # solta o arquivo antes da troca
        os.replace(tmp, caminho)
    except OSError as e:
        raise ErroPdf(f"Não foi possível gravar {caminho.name}: feche o arquivo se ele estiver aberto em outro "
                      f"programa. ({e.strerror or e})") from e
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass
