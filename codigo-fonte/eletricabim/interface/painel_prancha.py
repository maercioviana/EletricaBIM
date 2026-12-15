# SPDX-License-Identifier: GPL-3.0-or-later
"""Propriedades da prancha e da janela selecionada, e os diálogos do carimbo e das pranchas a exportar."""
from __future__ import annotations

import copy
import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QGridLayout, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton, QScrollArea, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..desenho import tabelas
from ..modelo import carimbo as mc
from ..modelo import pranchas as pr
from ..modelo import vistas
from ..modelo.projeto import Projeto
from . import tabelas_ui
from .formulario import Formulario, ler_numero, numero


def _ler_escala(texto) -> int:
    parte = texto.strip()
    if parte.startswith("1:"):
        parte = parte[2:]
    try:
        return int(parte.strip())
    except ValueError as e:
        raise pr.ErroPrancha(f"Escala inválida: «{texto.strip()}». Escreva, por exemplo, 1:75.") from e


class PainelPrancha(Formulario):
    def _preencher(self):
        ativa = self.janela.prancha_ativa
        p = self.janela.doc.projeto
        folha = next((x for x in p.pranchas if x.id == ativa), None)
        if folha is None:
            return None
        selecionada = next((x for x in pr.janelas_de(p, ativa) if x.id == self.janela.vista_prancha.selecionada),
                           None)
        if selecionada is not None:
            self._da_janela(p, selecionada)
        else:
            self._da_prancha(p, folha)
        return list(self.janela.vista_prancha.folha().avisos)

    # -- janela: onde e em que escala; o que mostrar é da vista --
    def _mudar_janela(self, ident, **campos):
        self.janela.aplicar("Mudar janela", lambda p: pr.alterar_janela(p, ident, **campos))

    def _medidas(self, j):
        for chave, rotulo in (("x", "X (mm)"), ("y", "Y (mm)"), ("w", "Largura (mm)"), ("h", "Altura (mm)")):
            self._linha(chave, rotulo, numero(getattr(j, chave)),
                        lambda t, c=chave: self._numero_da_janela(j.id, c, t))

    def _da_tabela(self, p, j):
        self._titulo(f"Tabela {pr.numero(p, j)}")
        opcoes = [(nome, chave) for chave, nome in tabelas.disponiveis(p)]
        if j.tabela not in [c for _, c in opcoes]:
            opcoes.insert(0, (pr.titulo_da_tabela(j.tabela), j.tabela))
        self._escolha("tabela", "Tabela", opcoes, j.tabela, lambda x: self._mudar_janela(j.id, tabela=x))
        self._medidas(j)
        self._marca("mostrar_titulo", "Mostrar título", j.mostrar_titulo,
                    lambda x: self._mudar_janela(j.id, mostrar_titulo=bool(x)))
        self._botao("ajustar_altura", "Ajustar altura à tabela", lambda: tabelas_ui.ajustar_altura(self.janela, j.id))
        cortada = any(a.codigo == "tabela-cortada" and a.janela == j.id for a in self.janela.vista_prancha.folha().avisos)
        if cortada:
            self._botao("continuar", "Continuar em outra janela",
                        lambda: tabelas_ui.colocar(self.janela, j.prancha, [j.tabela], j.id))
        self._botao("duplicar", "Duplicar janela", self.janela.pranchas.duplicar_janela)
        self._botao("excluir", "Excluir janela", self.janela.pranchas.excluir_janela)

    def _da_janela(self, p, j):
        if j.tabela:
            self._da_tabela(p, j)
            return
        v = vistas.da_janela(p, j)
        self._titulo(f"Janela {pr.numero(p, j)}")
        self._escolha("vista", "Vista", [(x.nome, x.id) for x in p.vistas], j.vista,
                      lambda x: self._mudar_janela(j.id, vista=x, cx=None, cy=None))
        self._botao("abrir_vista", "Abrir a vista (o que ela mostra)", lambda: self.janela.vistas.abrir(j.vista))

        escala = QComboBox()
        escala.setEditable(True)
        escala.setInsertPolicy(QComboBox.NoInsert)
        calculada = self.janela.vista_prancha.folha().escalas.get(j.id, j.escala)
        escala.addItem(f"Automática (1:{calculada})" if j.automatica else "Automática")
        for n in pr.ESCALAS:
            escala.addItem(f"1:{n}")
        escala.setCurrentIndex(0)
        if not j.automatica:
            escala.setCurrentIndex(max(escala.findText(f"1:{j.escala}"), 0))
            escala.setEditText(f"1:{j.escala}")

        def da_lista(i):
            if i == 0:
                self._mudar_janela(j.id, automatica=True)
            else:
                self._mudar_janela(j.id, automatica=False, escala=_ler_escala(escala.itemText(i)))

        def digitada():
            texto = escala.currentText()
            if texto.startswith("Autom"):
                self._mudar_janela(j.id, automatica=True)
            else:
                self._mudar_janela(j.id, automatica=False, escala=_ler_escala(texto))
        self._sinal(escala.activated, da_lista)
        self._sinal(escala.lineEdit().editingFinished, digitada)
        self.campos["escala"] = escala
        self._form.addRow("Escala", escala)

        self._medidas(j)
        marcas = [("mostrar_titulo", "Mostrar título e escala"), ("contorno", "Imprimir o contorno"),
                  ("norte", "Seta do norte"), ("escala_grafica", "Escala gráfica")]
        for chave, rotulo in marcas:
            self._marca(chave, rotulo, getattr(j, chave),
                        lambda x, c=chave: self._mudar_janela(j.id, **{c: bool(x)}))
        self._botao("centralizar", "Centralizar o desenho", lambda: self._mudar_janela(j.id, cx=None, cy=None))
        self._botao("duplicar", "Duplicar janela", self.janela.pranchas.duplicar_janela)
        self._botao("excluir", "Excluir janela", self.janela.pranchas.excluir_janela)
        if v is None:
            self._titulo("A vista desta janela não existe mais.")

    def _numero_da_janela(self, ident, chave, texto):
        valor = ler_numero(texto)
        atual = getattr(pr.janela(self.janela.doc.projeto, ident), chave)
        if numero(valor) != numero(atual):              # sair do campo sem mexer não arredonda nada
            self._mudar_janela(ident, **{chave: valor})

    # -- prancha --
    def _mudar_prancha(self, ident, **campos):
        self.janela.aplicar("Mudar prancha", lambda p: pr.alterar(p, ident, **campos))

    def _da_prancha(self, p, folha):
        self._titulo("Prancha")
        self._linha("nome", "Nome", folha.nome, lambda t: self._mudar_prancha(folha.id, nome=t))
        self._escolha("formato", "Formato", [(n, n) for n in (*pr.FORMATOS, pr.PERSONALIZADO)], folha.formato,
                      lambda v: self._mudar_prancha(folha.id, formato=v))
        self._escolha("orientacao", "Orientação", [("Paisagem", True), ("Retrato", False)], folha.paisagem,
                      lambda v: self._mudar_prancha(folha.id, paisagem=bool(v)))
        largura, altura = pr.tamanho(folha)
        for chave, rotulo, valor in (("largura", "Largura (mm)", largura), ("altura", "Altura (mm)", altura)):
            campo = self._linha(chave, rotulo, numero(valor), lambda t, c=chave: self._lado_da_folha(folha.id, c, t))
            campo.setEnabled(folha.formato == pr.PERSONALIZADO)
        for chave, rotulo in (("margem_esq", "Margem esquerda"), ("margem_dir", "Margem direita"),
                              ("margem_sup", "Margem superior"), ("margem_inf", "Margem inferior")):
            self._linha(chave, rotulo, numero(getattr(folha, chave)),
                        lambda t, c=chave: self._numero_da_prancha(folha.id, c, t))
        self._marca("moldura", "Moldura da folha", folha.moldura,
                    lambda v: self._mudar_prancha(folha.id, moldura=bool(v)))
        self._marca("com_carimbo", "Com carimbo", folha.com_carimbo,
                    lambda v: self._mudar_prancha(folha.id, com_carimbo=bool(v)))
        sugerido = mc.valores(p, folha.id, [])["conteudo"] if not folha.conteudo else ""
        self._linha("conteudo", "Conteúdo", folha.conteudo,
                    lambda t: self._mudar_prancha(folha.id, conteudo=t), sugerido)
        self._botao("carimbo", "Editar carimbo…", self.janela.pranchas.editar_carimbo)
        self._botao("inserir_vista", "Inserir vista…", lambda: self.janela.vistas.inserir())
        self._botao("inserir_tabela", "Inserir tabelas…", lambda: self.janela.abrir_tabelas())
        self._botao("nova_janela", "Nova janela de planta", self.janela.pranchas.nova_janela)
        if self._fora_da_area(p, folha):
            self._botao("ajustar", "Ajustar janelas à folha", lambda: self._ajustar(folha.id))

    def _numero_da_prancha(self, ident, chave, texto):
        valor = ler_numero(texto)
        if numero(valor) != numero(getattr(pr.prancha(self.janela.doc.projeto, ident), chave)):
            self._mudar_prancha(ident, **{chave: valor})

    def _lado_da_folha(self, ident, chave, texto):
        """O número digitado é o da folha como ela aparece; a orientação acompanha as duas medidas."""
        valor = ler_numero(texto)
        folha = pr.prancha(self.janela.doc.projeto, ident)
        largura, altura = pr.tamanho(folha)
        if numero(valor) == numero(largura if chave == "largura" else altura):
            return
        largura, altura = (valor, altura) if chave == "largura" else (largura, valor)
        deitada = folha.paisagem if largura == altura else largura > altura
        self._mudar_prancha(ident, largura=largura, altura=altura, paisagem=deitada)

    @staticmethod
    def _dentro(folha, j) -> tuple:
        """A janela trazida para dentro da área útil, com espaço para o título."""
        ax, ay, aw, ah = pr.area_util(folha)
        espaco = pr.espaco_do_titulo(j)
        w, h = min(j.w, aw), max(min(j.h, ah - espaco), pr.MINIMO_JANELA)
        x, y = min(max(j.x, ax), ax + aw - w), min(max(j.y, ay), max(ay + ah - espaco - h, ay))
        return x, y, w, h

    def _fora_da_area(self, p, folha) -> bool:
        return any(self._dentro(folha, j) != (j.x, j.y, j.w, j.h) for j in pr.janelas_de(p, folha.id))

    def _ajustar(self, ident):
        def fn(p):
            folha = pr.prancha(p, ident)
            for j in pr.janelas_de(p, ident):
                x, y, w, h = self._dentro(folha, j)
                pr.alterar_janela(p, j.id, x=x, y=y, w=w, h=h)
        self.janela.aplicar("Ajustar janelas à folha", fn)


class DialogoCarimbo(QDialog):
    """Mexe numa cópia do projeto; ``aplicar_em`` leva tudo de uma vez, num só passo de desfazer."""

    def __init__(self, janela, prancha_id):
        super().__init__(janela)
        self.janela, self.prancha_id = janela, prancha_id
        original = janela.doc.projeto
        self.rascunho = Projeto.de_dict(original.para_dict(), dict(original.recursos))
        self.setWindowTitle("Carimbo")
        self.resize(760, 720)
        v = QVBoxLayout(self)
        nota = QLabel("Os valores abaixo valem para todas as pranchas. Conteúdo é de cada prancha (no painel de "
                      "propriedades); escala, formato, revisão e número saem sozinhos.")
        nota.setWordWrap(True)
        v.addWidget(nota)
        self._rolagem = QScrollArea()
        self._rolagem.setWidgetResizable(True)
        v.addWidget(self._rolagem, 1)
        novo = QPushButton("Acrescentar campo…")
        novo.clicked.connect(lambda _=False: self.acrescentar_campo())
        v.addWidget(novo)

        linha = QHBoxLayout()
        self.estado_logo = QLabel()
        escolher = QPushButton("Escolher logotipo…")
        escolher.clicked.connect(lambda _=False: self.escolher_logo())
        retirar = QPushButton("Retirar")
        retirar.clicked.connect(lambda _=False: self.retirar_logo())
        self.norte = QLineEdit(numero(mc.norte(self.rascunho)))
        self.norte.setMaximumWidth(70)
        for w in (self.estado_logo, escolher, retirar):
            linha.addWidget(w)
        linha.addStretch(1)
        linha.addWidget(QLabel("Norte (graus, sentido horário; 0 = para cima)"))
        linha.addWidget(self.norte)
        v.addLayout(linha)

        v.addWidget(QLabel("Revisões desta prancha"))
        self.revisoes = QTableWidget(0, 4)
        self.revisoes.setHorizontalHeaderLabels(["Rev", "Descrição", "Data", "Por"])
        self.revisoes.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.revisoes.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.revisoes.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.revisoes.setMaximumHeight(140)
        v.addWidget(self.revisoes)
        linha = QHBoxLayout()
        self.nova_revisao = {"descricao": QLineEdit(placeholderText="Descrição"),
                             "data": QLineEdit(datetime.date.today().strftime("%d/%m/%Y")),
                             "por": QLineEdit(placeholderText="Por")}
        for chave, campo in self.nova_revisao.items():
            linha.addWidget(campo, 3 if chave == "descricao" else 1)
        self.todas = QCheckBox("Acrescentar a todas")
        incluir = QPushButton("Acrescentar revisão")
        incluir.clicked.connect(lambda _=False: self.acrescentar_revisao())
        excluir = QPushButton("Remover a marcada")
        excluir.clicked.connect(lambda _=False: self.remover_revisao())
        for w in (self.todas, incluir, excluir):
            linha.addWidget(w)
        v.addLayout(linha)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)
        self.valores, self.rotulos, self.ocultos = {}, {}, {}
        self._montar_campos()
        self._mostrar_logo()
        self._mostrar_revisoes()

    def _montar_campos(self):
        p = self.rascunho
        corpo = QWidget()
        grade = QGridLayout(corpo)
        for coluna, texto in enumerate(("Nome do campo", "Valor", "")):
            grade.addWidget(QLabel(texto), 0, coluna)
        self.valores, self.rotulos, self.ocultos = {}, {}, {}
        extras = dict(mc.extras(p))
        campos = [c for c, _ in mc.CAMPOS_DO_PROJETO] + list(extras) + [c for c, _ in mc.CAMPOS_DA_PRANCHA]
        for linha, chave in enumerate(campos, 1):
            self.rotulos[chave] = QLineEdit(mc.rotulo(p, chave))
            grade.addWidget(self.rotulos[chave], linha, 0)
            if chave in dict(mc.CAMPOS_DA_PRANCHA):
                grade.addWidget(QLabel("(de cada prancha)"), linha, 1)
            else:
                self.valores[chave] = QLineEdit(mc.valor(p, chave))
                grade.addWidget(self.valores[chave], linha, 1)
            self.ocultos[chave] = QCheckBox("Ocultar")
            self.ocultos[chave].setChecked(mc.oculto(p, chave))
            grade.addWidget(self.ocultos[chave], linha, 2)
            if chave in extras:
                remover = QPushButton("Remover")
                remover.clicked.connect(lambda _=False, c=chave: self.remover_campo(c))
                grade.addWidget(remover, linha, 3)
        grade.setColumnStretch(1, 2)
        grade.setColumnStretch(0, 1)
        grade.setRowStretch(len(campos) + 1, 1)
        velho = self._rolagem.takeWidget()
        if velho is not None:
            velho.hide()
            velho.deleteLater()
        self._rolagem.setWidget(corpo)

    def _sincronizar(self):
        """Leva o que está digitado para a cópia, só onde mudou."""
        p = self.rascunho
        for chave, campo in self.valores.items():
            if campo.text() != mc.valor(p, chave):
                mc.definir(p, chave, campo.text())
        for chave, campo in self.rotulos.items():
            if campo.text() != mc.rotulo(p, chave):
                mc.renomear(p, chave, campo.text())
        for chave, campo in self.ocultos.items():
            if campo.isChecked() != mc.oculto(p, chave):
                mc.ocultar(p, chave, campo.isChecked())

    def _ler_norte(self):
        if self.norte.text() != numero(mc.norte(self.rascunho)):
            mc.definir_norte(self.rascunho, ler_numero(self.norte.text()))

    def _tentar(self, fazer) -> bool:
        try:
            fazer()
        except (pr.ErroPrancha, OSError) as e:
            self.janela.mostrar_erro(str(e))
            return False
        return True

    def acrescentar_campo(self, nome=None):
        if nome is None:
            nome, ok = QInputDialog.getText(self, "Campo novo", "Nome do campo:")
            if not ok:
                return
        self._sincronizar()
        if self._tentar(lambda: mc.acrescentar_campo(self.rascunho, nome)):
            self._montar_campos()

    def remover_campo(self, chave):
        self._sincronizar()
        if self._tentar(lambda: mc.remover_campo(self.rascunho, chave)):
            self._montar_campos()

    def _mostrar_logo(self):
        self.estado_logo.setText("Logotipo: guardado no projeto" if self.rascunho.carimbo.get("logo")
                                 else "Sem logotipo")

    def escolher_logo(self, caminho=None):
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(self, "Logotipo", str(self.janela.pasta_de_trabalho()),
                                                     "Imagens (*.png *.jpg *.jpeg)")
            if not caminho:
                return

        def ler():
            arquivo = Path(caminho)
            if arquivo.stat().st_size > mc.LOGO_MAXIMO:
                raise pr.ErroPrancha("O logotipo passa de 2 MB: reduza a imagem.")
            mc.definir_logo(self.rascunho, arquivo.read_bytes())
        if self._tentar(ler):
            self._mostrar_logo()

    def retirar_logo(self):
        mc.definir_logo(self.rascunho, None)
        self._mostrar_logo()

    def _mostrar_revisoes(self):
        lista = pr.prancha(self.rascunho, self.prancha_id).revisoes
        self.revisoes.setRowCount(len(lista))
        for i, r in enumerate(lista):
            for coluna, chave in enumerate(("codigo", "descricao", "data", "por")):
                self.revisoes.setItem(i, coluna, QTableWidgetItem(str(r.get(chave, ""))))

    def acrescentar_revisao(self):
        textos = [self.nova_revisao[c].text() for c in ("descricao", "data", "por")]
        if self._tentar(lambda: mc.acrescentar_revisao(self.rascunho, self.prancha_id, *textos,
                                                       todas=self.todas.isChecked())):
            self.nova_revisao["descricao"].clear()
            self._mostrar_revisoes()

    def remover_revisao(self):
        if self._tentar(lambda: mc.remover_revisao(self.rascunho, self.prancha_id, self.revisoes.currentRow())):
            self._mostrar_revisoes()

    def conferir(self) -> bool:
        return self._tentar(lambda: (self._sincronizar(), self._ler_norte()))

    def accept(self):
        if self.conferir():
            super().accept()

    def aplicar_em(self, p):
        self._sincronizar()
        self._ler_norte()
        p.carimbo = copy.deepcopy(self.rascunho.carimbo)
        logo = p.carimbo.get("logo")
        if logo:
            p.recursos[logo] = self.rascunho.recursos[logo]
        novas = {x.id: x.revisoes for x in self.rascunho.pranchas}
        for folha in p.pranchas:
            if folha.id in novas:
                folha.revisoes = copy.deepcopy(novas[folha.id])


class DialogoPranchas(QDialog):
    """Quais pranchas vão para o PDF."""

    def __init__(self, projeto, atual, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Pranchas para o PDF")
        v = QVBoxLayout(self)
        self.lista = QListWidget()
        for k, folha in enumerate(projeto.pranchas, 1):
            item = QListWidgetItem(f"{k:02d}  {folha.nome}")
            item.setData(Qt.UserRole, folha.id)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if folha.id == atual else Qt.Unchecked)
            self.lista.addItem(item)
        v.addWidget(self.lista)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)

    def marcadas(self) -> list:
        itens = (self.lista.item(i) for i in range(self.lista.count()))
        return [i.data(Qt.UserRole) for i in itens if i.checkState() == Qt.Checked]
