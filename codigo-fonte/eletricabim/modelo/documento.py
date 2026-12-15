# SPDX-License-Identifier: GPL-3.0-or-later
"""Histórico de desfazer e refazer por fotografias do projeto inteiro."""
from __future__ import annotations

from . import vistas

LIMITE = 200


class Documento:
    def __init__(self, projeto):
        self.projeto = projeto
        self.caminho = None
        self._desfazer, self._refazer = [], []     # (descrição, fotografia, número do estado)
        self._estado = self._ultimo = self._salvo = 0
        self.ouvintes = []
        self.ajustes = [vistas.atualizar_nomes]     # o que se acerta junto de cada mudança, no mesmo Desfazer

    @property
    def pode_desfazer(self) -> bool:
        return bool(self._desfazer)

    @property
    def pode_refazer(self) -> bool:
        return bool(self._refazer)

    @property
    def modificado(self) -> bool:
        return self._estado != self._salvo

    @property
    def revisao(self) -> int:
        return self._estado

    def marcar_salvo(self) -> None:
        self._salvo = self._estado

    def marcar_modificado(self) -> None:
        self._salvo = -1

    def _avisar(self):
        for f in list(self.ouvintes):
            f()

    def executar(self, descricao: str, fn):
        """Aplica ``fn(projeto)`` como um passo de desfazer. Se lançar exceção, nada muda."""
        antes = self.projeto.para_dict()
        try:
            resultado = fn(self.projeto)
            if self.projeto.para_dict() != antes:
                for ajuste in self.ajustes:
                    ajuste(self.projeto)
        except BaseException:
            self.projeto.aplicar_dict(antes)
            self._avisar()
            raise
        if self.projeto.para_dict() != antes:
            self._desfazer.append((descricao, antes, self._estado))
            del self._desfazer[:-LIMITE]
            self._refazer.clear()
            self._ultimo += 1
            self._estado = self._ultimo
            self._avisar()
        return resultado

    def _trocar(self, de, para):
        if not de:
            return None
        descricao, foto, estado = de.pop()
        para.append((descricao, self.projeto.para_dict(), self._estado))
        self.projeto.aplicar_dict(foto)
        self._estado = estado
        self._avisar()
        return descricao

    def desfazer(self):
        return self._trocar(self._desfazer, self._refazer)

    def refazer(self):
        return self._trocar(self._refazer, self._desfazer)
