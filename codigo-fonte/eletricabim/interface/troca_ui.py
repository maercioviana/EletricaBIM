# SPDX-License-Identifier: GPL-3.0-or-later
"""Aba «Importar/Exportar»: arquivos de qualquer formato registrado e a conversa com os programas da suíte."""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QLabel, QMenu, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from ..arquivos import formatos, pdf, suite
from ..arquivos.ebim import PROIBIDOS
from .paineis_eletricos import _tabela

PONTE_DESLIGADA = "Conversa direta: abra o {0} e ligue nele Extensões > Ponte de IA (MCP)"
SITUACOES = {"new": "novo", "active": "ativo", "reviewed": "analisado", "approved": "aprovado", "resolved": "resolvido"}


class PainelChoques(QWidget):
    """As interferências que o ClashBIM achou; um clique mostra o item na planta."""
    COLUNAS = ("Item", "Com", "Prof. (mm)", "Situação", "Teste", "Comentário")

    def __init__(self, janela):
        super().__init__()
        self.janela, self.choques = janela, []
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.resumo = QLabel("Importe o projeto salvo no ClashBIM (.clashbim) para ver aqui as interferências.")
        v.addWidget(self.resumo)
        self.tabela = _tabela(self.COLUNAS)
        self.tabela.cellClicked.connect(lambda linha, _: self.ir_para(linha))
        v.addWidget(self.tabela)

    def mostrar(self, choques):
        self.choques = choques
        self.tabela.setRowCount(len(choques))
        for i, c in enumerate(choques):
            textos = (self._nome(c.item), self._nome(c.outro), f"{c.profundidade * 1000:.0f}",
                      SITUACOES.get(c.situacao.lower(), c.situacao), c.teste, c.comentario)
            for k, texto in enumerate(textos):
                self.tabela.setItem(i, k, QTableWidgetItem(texto))
        self.tabela.resizeColumnsToContents()
        self.resumo.setText(f"{len(choques)} interferência(s) com itens deste projeto. Clique numa para ver na planta.")

    def _nome(self, ident) -> str:
        p, cat = self.janela.doc.projeto, self.janela.catalogo
        e = p.elemento(ident)
        if e is not None:
            return f"{cat[e.tipo]['nome'] if e.tipo in cat else e.tipo} {ident}"
        item = p.item(ident)
        return f"{type(item).__name__} {ident}" if item is not None else "item do outro modelo"

    def ir_para(self, linha):
        c, j = self.choques[linha], self.janela
        item = j.doc.projeto.item(c.item)
        if item is None:
            j.mensagem.setText("Este item já foi apagado do projeto.")
            return
        j.ativar_pavimento(j.doc.projeto.pav_do_item(item))
        j.vista.selecionar_ferramenta()
        j.vista.selecionar([c.item])
        j.vista.centralizar(c.ponto[:2])


class ControleTroca:
    def __init__(self, janela):
        self.janela = janela
        self.vigia = None
        self._conhecidos: dict = {}

    # -- arquivos --
    def _com_espera(self, fn, *args):
        """Roda com a ampulheta; a falha vira aviso e devolve None."""
        j = self.janela
        j.guardar_digitado()
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            return fn(*args)
        except (ValueError, OSError, pdf.ErroPdf) as e:      # ErroOperacao, ErroTroca e os dos leitores são ValueError
            falha = str(e)
        finally:
            QGuiApplication.restoreOverrideCursor()
        j.mostrar_erro(falha)
        return None

    def importar(self, caminho=None, formato=None) -> bool:
        j = self.janela
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(j, "Importar", str(j.pasta_de_trabalho()),
                                                     formatos.filtro("importar", formato))
        if not caminho:
            return False
        recado = self._com_espera(lambda: formatos.de(caminho, "importar").importar(j, caminho))
        if recado:
            j.mensagem.setText(recado)
        return bool(recado)

    def exportar(self, caminho=None, formato=None) -> bool:
        j = self.janela
        if caminho is None:
            base = "".join("-" if c in PROIBIDOS else c for c in j.doc.projeto.nome).strip() or "projeto"
            caminho, escolhido = QFileDialog.getSaveFileName(
                j, "Exportar", str(j.pasta_de_trabalho() / base), formatos.filtro("exportar", formato))
            if caminho and not any(Path(caminho).suffix.lower() in f.extensoes for f in formatos.TODOS if f.exportar):
                f = next(f for f in formatos.TODOS if f.exportar and escolhido.startswith(f.nome + " ("))
                caminho += f.extensoes[0]
                if Path(caminho).exists() and not j.perguntar_confirmacao(
                        "Exportar", f"{Path(caminho).name} já existe. Substituir?"):
                    return False
        if not caminho:
            return False
        recado = self._com_espera(lambda: formatos.de(caminho, "exportar").exportar(j, caminho))
        if recado is None:
            return False
        j.mensagem.setText(f"Exportado: {caminho}. {recado}".strip())
        return True

    def de_extensoes(self, *extensoes):
        """Os formatos que leem ou gravam alguma destas extensões, para os botões diretos."""
        return tuple(f for f in formatos.TODOS if set(extensoes) & set(f.extensoes))

    def tabela_de_formatos(self) -> QDialog:
        d = QDialog(self.janela)
        d.setWindowTitle("Formatos de arquivo")
        d.resize(900, 560)
        v = QVBoxLayout(d)
        linhas = [(f.nome, " ".join(f.extensoes), self._situacao(f.importar, f.entra, f.le),
                   self._situacao(f.exportar, f.sai, f.grava)) for f in formatos.TODOS]
        linhas += [(nome, "", "não: " + motivo, "não") for nome, motivo in formatos.SEM_SUPORTE]
        t = QTableWidget(len(linhas), 4)
        t.setHorizontalHeaderLabels(["Formato", "Extensões", "Importa", "Exporta"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setWordWrap(True)
        for i, textos in enumerate(linhas):
            for k, texto in enumerate(textos):
                t.setItem(i, k, QTableWidgetItem(texto))
        for k, largura in enumerate((190, 120, 290, 260)):
            t.setColumnWidth(k, largura)
        t.resizeRowsToContents()
        v.addWidget(t)
        fechar = QDialogButtonBox(QDialogButtonBox.Close)
        fechar.rejected.connect(d.reject)
        v.addWidget(fechar)
        return d

    @staticmethod
    def _situacao(funcao, texto, condicao) -> str:
        if not funcao:
            return "não"
        return texto if condicao is None or condicao() else f"{texto} (falta um conversor de DWG neste computador)"

    def mostrar_formatos(self):
        d = self.tabela_de_formatos()
        d.exec()
        d.deleteLater()

    # -- suíte --
    def menu_do(self, programa) -> QMenu:
        dados, rotulo = suite.PROGRAMAS[programa], suite.PROGRAMAS[programa]["rotulo"]
        m = QMenu(rotulo, self.janela)
        instalado = suite.executavel(programa) is not None
        if dados["ponte"]:
            abertos = suite.documentos(programa)
            for d in abertos:
                m.addAction(f"Receber agora de «{d.nome}»", lambda d=d: self.receber_de(d))
                m.addAction(f"Enviar agora para «{d.nome}»", lambda d=d: self.enviar_para(d))
            if not abertos:
                m.addAction(PONTE_DESLIGADA.format(rotulo)).setEnabled(False)
            m.addSeparator()
        origem = {"EstrutCALC": ".ecalc", "ClashBIM": ".clashbim"}.get(programa, ".igz")
        texto = "Trazer as interferências de um arquivo…" if programa == "ClashBIM" else f"Receber de um arquivo {origem}…"
        m.addAction(texto, lambda: self.importar(formato=self.de_extensoes(origem)))
        m.addAction(f"Enviar e abrir o {rotulo}", lambda: self.enviar_por_arquivo(programa)).setEnabled(instalado)
        m.addAction(f"Só abrir o {rotulo}" + ("" if instalado else " (não instalado)"),
                    lambda: self._com_espera(suite.abrir, programa)).setEnabled(instalado)
        return m

    def abrir_menu(self, programa):
        menu = self._com_espera(self.menu_do, programa)
        self.janela._abrir_menu(menu, QCursor.pos())
        menu.deleteLater()

    def receber_de(self, documento):
        arquivo = self._com_espera(suite.receber_ao_vivo, documento)
        if arquivo:
            self._conhecidos[arquivo.name] = arquivo.stat().st_mtime      # fui eu que pedi: não é novidade
            self.importar(arquivo)

    def enviar_para(self, documento):
        j = self.janela
        if self._com_espera(suite.enviar_ao_vivo, j.doc.projeto, j.catalogo, documento):
            j.mensagem.setText(f"A elétrica entrou em «{documento.nome}», num grupo só. Enviar de novo troca o grupo.")

    def enviar_por_arquivo(self, programa):
        j = self.janela
        arquivo = self._com_espera(suite.gravar_envio, j.doc.projeto, j.catalogo, programa)
        if not arquivo:
            return
        arquivos = [arquivo]
        if programa == "ClashBIM":                            # compara com os modelos que os outros deixaram
            arquivos += sorted(f for f in arquivo.parent.glob("*.ifc") if f != arquivo and "-eletrica-" not in f.name)
        if self._com_espera(lambda: suite.abrir(programa, arquivos) or True) is None:
            return
        recado = f"Enviado: {arquivo}."
        if not suite.PROGRAMAS[programa]["linha_de_comando"]:
            QGuiApplication.clipboard().setText(str(arquivo))
            recado += f" No {programa}, use «Importar base DWG/DXF» e cole o caminho, que já foi copiado."
        j.mensagem.setText(recado)

    # -- pasta de troca --
    def receber_da_pasta(self):
        menu, pasta = QMenu(self.janela), suite.pasta_de_troca()
        for f in suite.recebidos(pasta)[:15]:
            menu.addAction(f.name, lambda f=f: self.importar(f))
        if menu.isEmpty():
            menu.addAction("Nada para receber na pasta de troca").setEnabled(False)
        self._anotar(pasta)
        self.janela.acoes["receber_troca"].setText("Receber da troca")
        self.janela._abrir_menu(menu, QCursor.pos())
        menu.deleteLater()

    def abrir_pasta(self):
        if hasattr(os, "startfile"):
            os.startfile(str(suite.pasta_de_troca()))

    def _anotar(self, pasta):
        self._conhecidos = {f.name: f.stat().st_mtime for f in suite.recebidos(pasta)}

    def acompanhar(self, ligado: bool, pasta=None):
        """Avisa quando outro programa deixa um arquivo na pasta de troca."""
        if self.vigia is not None:
            self.vigia.deleteLater()
            self.vigia = None
        if not ligado:
            return
        pasta = Path(pasta) if pasta else suite.pasta_de_troca()
        self._anotar(pasta)
        self.vigia = QFileSystemWatcher([str(pasta)], self.janela)
        espera = QTimer(self.vigia, singleShot=True, interval=1200)        # o arquivo ainda pode estar sendo gravado
        espera.timeout.connect(lambda: self._chegou(pasta))
        self.vigia.directoryChanged.connect(lambda _: espera.start())

    def _chegou(self, pasta):
        novos = [f for f in suite.recebidos(pasta) if self._conhecidos.get(f.name) != f.stat().st_mtime]
        if novos:
            self.janela.acoes["receber_troca"].setText(f"Receber da troca ({len(novos)})")
            self.janela.mensagem.setText(f"Chegou «{novos[0].name}» na pasta de troca. Para usar: Importar/Exportar > "
                                         "Receber da troca.")

    def mostrar_choques(self, choques) -> str:
        if not choques:
            return "Nenhuma interferência com itens deste projeto nesse arquivo."
        j = self.janela
        j.choques.mostrar(choques)
        j.doca_choques.show()
        j.doca_choques.raise_()
        return f"{len(choques)} interferência(s) com itens deste projeto."
