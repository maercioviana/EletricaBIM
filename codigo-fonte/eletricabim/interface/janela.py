# SPDX-License-Identifier: GPL-3.0-or-later
"""Janela principal: faixa de opções, painéis, planta, linha de comando e barras."""
from __future__ import annotations

import datetime
import os
import shutil
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QFileDialog, QFormLayout,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox,
                               QPushButton, QStackedWidget, QTabBar, QToolBar, QToolButton, QVBoxLayout, QWidget)

from .. import __version__
from ..arquivos import ebim, fundos
from ..calculo import caminho, migracao
from ..calculo.circuitos import ErroCalculo
from ..desenho import planta
from ..materiais.cadastro import Cadastro
from ..modelo import dividir_caixa
from ..modelo import eletrico
from ..modelo import eletrodutos as ed
from ..modelo import operacoes as op
from ..modelo import paredes as ed_paredes
from ..modelo import vagas
from ..modelo import pranchas as pr_modelo
from ..modelo.catalogo import FABRICA, Catalogo
from ..modelo.documento import Documento
from ..modelo.paleta import Paleta
from ..modelo.projeto import USOS, Fundo, Projeto
from . import dividir_ui
from . import (barra_opcoes, comandos, ferramentas, ferramentas_parede, icones, materiais_ui, paineis,
               painel_circuitos, paineis_eletricos)
from . import paleta as paleta_tela
from . import assistente, caminho_ui, tabelas_ui, troca_ui
from . import barra_tela, painel_prancha, painel_vista, pranchas_ui, vista_desenho, vista_prancha, vistas_ui
from .faixa import Faixa
from .vista import VistaPlanta

FILTRO = "Projeto do EletricaBIM (*.ebim)"
FERRAMENTAS_DE_PAREDE = {"aparar": "Aparar", "unir": "Unir", "alinhar": "Alinhar", "paralela": "Paralela",
                         "dividir": "Dividir", "espelhar": "Espelhar", "medir": "Medir"}
INTERVALO_RECUPERACAO = 60_000


def pasta_padrao(variavel: str) -> Path:
    return Path(os.environ.get(variavel) or Path.home()) / "EletricaBIM"


class _Mensagem(QLabel):
    """A linha de mensagens: no máximo duas linhas, para um caminho comprido não empurrar a janela para fora da
    tela. O texto inteiro aparece ao parar o mouse."""

    def __init__(self):
        super().__init__("")
        self.setWordWrap(True)
        self.setMaximumHeight(2 * self.fontMetrics().lineSpacing() + 6)

    def setText(self, texto):
        super().setText(texto)
        self.setToolTip(texto)


class JanelaPrincipal(QMainWindow):
    def __init__(self, pasta_dados=None, pasta_local=None):
        super().__init__()
        self.pasta_dados = Path(pasta_dados or pasta_padrao("APPDATA"))
        self.pasta_local = Path(pasta_local or pasta_padrao("LOCALAPPDATA"))
        self.pasta_modelos = self.pasta_dados / "modelos"
        self.pasta_dados.mkdir(parents=True, exist_ok=True)
        self.catalogo, self.avisos_iniciais = Catalogo.carregar(self.pasta_dados / "catalogo.json")
        self.cadastro, avisos_pecas = Cadastro.carregar(self.pasta_dados / "pecas.json")
        self.avisos_iniciais = list(self.avisos_iniciais) + avisos_pecas
        self.paleta, avisos_paleta = Paleta.carregar(self.catalogo, self.pasta_dados / "paleta.json")
        self.avisos_iniciais = list(self.avisos_iniciais) + avisos_paleta
        self.recuperacao = ebim.Recuperacao(self.pasta_local / "recuperacao")
        self._revisao_recuperada = None
        self.doc = Documento(Projeto.novo())
        self.setWindowIcon(icones.icone_programa())
        self.resize(1360, 860)
        self.setDockOptions(QMainWindow.AnimatedDocks | QMainWindow.AllowTabbedDocks)

        self.vista = VistaPlanta(self)
        self.vista_prancha = vista_prancha.VistaPrancha(self)
        self.prancha_ativa = None                      # vista aberta; não entra no projeto nem no desfazer
        self.pranchas = pranchas_ui.ControlePranchas(self)
        self.vista_desenho = vista_desenho.VistaDesenho(self)
        self.vista_aberta = None                       # como a prancha ativa: não entra no projeto
        self.lancamento = (None, 0, [])                # avisos do último lançamento automático
        self._recusa = ""                              # a recusa que está na linha de mensagens
        self.vistas_abertas: list = []                 # as que têm aba
        self.vistas = vistas_ui.ControleVistas(self)
        self._tela_mostrada, self._aba_da_planta = "planta", "Início"
        self.mensagem = _Mensagem()
        self.mensagem.setStyleSheet("color:#374151;padding:2px 6px")
        self.linha = QLineEdit(placeholderText="Comando (parede, porta, mover…) ou ponto (2,5;3  @1;0  @3<90)")
        self.troca = troca_ui.ControleTroca(self)
        self.caminho = caminho_ui.ControleCaminho(self)
        self._criar_acoes()
        self._criar_centro()
        self._criar_paineis()
        self._criar_barra_status()

        self.vista.selecao_mudou.connect(self.propriedades.atualizar)
        self.vista.ferramenta_mudou.connect(self.propriedades.atualizar)
        self.vista.ferramenta_mudou.connect(lambda: self.barra_opcoes.mostrar(self.vista.ferramenta.opcoes))
        self.linha.installEventFilter(self)
        self.vista.mensagem.connect(self.mensagem.setText)
        self.vista.coordenada.connect(self._coordenada)
        self.linha.returnPressed.connect(self._enter)
        QShortcut(QKeySequence(Qt.Key_Escape), self).activated.connect(self._esc)   # com o foco onde estiver
        QShortcut(QKeySequence(Qt.Key_F8), self).activated.connect(self._f8)
        self.doc.ouvintes.append(self.atualizar_tudo)

        self.temporizador = QTimer(self)
        self.temporizador.timeout.connect(self.salvar_recuperacao)
        self.temporizador.start(INTERVALO_RECUPERACAO)
        self.config = QSettings(str(self.pasta_dados / "janela.ini"), QSettings.IniFormat)
        if self.config.value("geometria") is not None:
            self.restoreGeometry(self.config.value("geometria"))
            self.restoreState(self.config.value("estado"))
        self.atualizar_tudo()
        self.vista.selecionar_ferramenta()

    # ------------------------------------------------------------ montagem -----------------------------------
    def _acao(self, rotulo, icone, fn, atalho=None, dica=""):
        a = QAction(icones.icone(icone), rotulo, self)
        a.triggered.connect(lambda _=False: fn())
        if atalho:
            a.setShortcut(QKeySequence(atalho))
        a.setToolTip((dica or rotulo) + (f" ({QKeySequence(atalho).toString()})" if atalho else ""))
        self.addAction(a)
        return a

    def _criar_acoes(self):
        cmd = lambda nome: (lambda: self.executar_comando(nome))        # noqa: E731
        A = self._acao
        self.a_novo = A("Novo", "novo", self.novo, QKeySequence.New)
        self.a_modelo = A("De modelo", "modelo", self.novo_de_modelo, dica="Novo projeto a partir de um modelo")
        self.a_abrir = A("Abrir", "abrir", self.dialogo_abrir, QKeySequence.Open)
        self.a_salvar = A("Salvar", "salvar", self.salvar, QKeySequence.Save)
        self.a_salvar_como = A("Salvar como", "salvar", self.salvar_como, "Ctrl+Shift+S")
        self.a_salvar_modelo = A("Virar modelo", "modelo", self.salvar_como_modelo,
                                 dica="Salvar o projeto atual como modelo")
        self.a_desfazer = A("Desfazer", "desfazer", cmd("desfazer"), QKeySequence.Undo)
        self.a_refazer = A("Refazer", "refazer", cmd("refazer"), QKeySequence.Redo)
        selecao = [A("Selecionar", "selecionar", cmd("selecionar")), A("Filtrar seleção", "filtrar", cmd("filtrar"))]
        modificar = [A(r, i, cmd(i)) for r, i in (("Mover", "mover"), ("Copiar", "copiar"), ("Girar", "girar"),
                                                  ("Espelhar", "espelhar"))]
        modificar += [A(r, "espelhar", cmd(i), dica=d) for r, i, d in (
            ("Espelhar ↔", "espelharh", "Troca esquerda e direita, como se vê na planta"),
            ("Espelhar ↕", "espelharv", "Troca cima e baixo, como se vê na planta"))]
        modificar.append(A("Apagar", "apagar", cmd("apagar")))
        paredes = [A(r, i, cmd(i)) for r, i in (
            ("Aparar/estender", "aparar"), ("Unir cantos", "unir"), ("Alinhar", "alinhar"),
            ("Paralela", "paralela"), ("Dividir", "dividir"))]
        desenhar = [A(r, i, cmd(c)) for r, i, c in (
            ("Parede", "parede", "parede"), ("Retângulo", "retangulo", "retangulo"), ("Eixo", "eixo", "eixo"))]
        desenhar.append(A("Tipos de parede", "tipos", self.abrir_tipos))
        esquadrias = [A(r, i, cmd(c)) for r, i, c in (
            ("Porta", "porta", "porta"), ("Janela", "janela", "janela"), ("Ambiente", "ambiente", "ambiente"))]
        pavimentos = [A("Novo pavimento", "pavimento", self.dialogo_pavimento),
                      A("Excluir pavimento", "apagar", self.excluir_pavimento_ativo)]
        fundo = [A("Importar DXF ou imagem", "importar", self.dialogo_fundo),
                 A("Calibrar", "calibrar", cmd("calibrar"))]
        categorias = []
        for c in self.catalogo.categorias:
            primeiro = next(e for e in self.catalogo.elementos if e["categoria"] == c)
            a = QAction(icones.icone_elemento(primeiro["simbolo"], self.catalogo.padroes(primeiro["id"])), c, self)
            a.triggered.connect(lambda _=False, c=c: self.abrir_paleta(c))
            categorias.append(a)
        catalogo = A("Editar catálogo", "catalogo", self.editar_catalogo,
                     dica="Cria a cópia editável do catálogo e mostra onde ela está")
        no_painel = lambda nome: (lambda: (self.mostrar_circuitos(), getattr(self.circuitos, nome)()))   # noqa: E731
        circuitos = [A("Painel", "camadas", self.mostrar_circuitos, dica="Mostrar o painel de circuitos"),
                     A("Auto-circuitar", "modelo", no_painel("auto")),
                     A("Atribuir", "ambiente", no_painel("atribuir_selecao"), dica="Atribuir os pontos selecionados")]
        testes = [A("Testar selecionado", "selecionar", no_painel("testar_selecionados")),
                  A("Testar todos", "enquadrar", no_painel("testar_todos"))]
        dados_eletricos = [A("Parâmetros", "catalogo", no_painel("parametros")),
                           A("Quadro", "pavimento", no_painel("editar_quadro"))]
        dutos = [A("Lançar automático", "modelo", cmd("lancareletrodutos"),
                   dica="Refaz os eletrodutos automáticos; os editados à mão ficam"),
                 A("Eletroduto manual", "parede", cmd("eletroduto"))]
        editar_dutos = [A("Dividir caixa", "dividir", cmd("dividircaixa"),
                          dica="Caixa cheia: você diz onde entra a nova e quais eletrodutos passam para ela"),
                        A("Apagar automáticos", "apagar", cmd("apagarautomaticos"))]
        comandos_luz = [A("Ligar interruptor", "interruptor", cmd("ligarinterruptor"),
                          dica="Clique nos pontos de luz e depois no interruptor: escolha o tipo e confira a energia")]
        outros_comandos = [A("Ligar seleção", "selecionar", cmd("comando"),
                             dica="Liga as luzes e os interruptores já selecionados, sem mudar o tipo deles"),
                           A("Desfazer comando", "apagar", cmd("descomandar"))]
        verificar = [A("Verificar caminho", "caminho", cmd("verificarcaminho"),
                         dica="Confere, até o quadro, as tomadas e os circuitos de luz e interruptor; com itens "
                              "selecionados, só eles")]
        relatorios = [A("Avisos", "ambiente", self.mostrar_avisos, dica="Todos os avisos do projeto"),
                      A("Relação de cabos", "camadas", self.mostrar_cabos)]
        vista = [A("Enquadrar", "enquadrar", cmd("enquadrar")), A("Camadas", "camadas", self.mostrar_camadas)]

        self.faixa = Faixa()
        self.faixa.grupo("Início", "Arquivo", [self.a_novo, self.a_modelo, self.a_abrir, self.a_salvar,
                                               self.a_salvar_como, self.a_salvar_modelo])
        self.faixa.grupo("Editar", "Histórico", [self.a_desfazer, self.a_refazer])
        self.faixa.grupo("Editar", "Seleção", selecao)
        self.faixa.grupo("Editar", "Modificar", modificar, empilhado=True)
        self.faixa.grupo("Editar", "Paredes", paredes, empilhado=True)
        self.faixa.grupo("Editar", "Eletrodutos", editar_dutos, empilhado=True)
        self.faixa.grupo("Editar", "Conferir", [A("Medir", "medir", cmd("medir"))])
        self.faixa.grupo("Arquitetura", "Desenhar", desenhar)
        self.faixa.grupo("Arquitetura", "Esquadrias", esquadrias)
        self.faixa.grupo("Arquitetura", "Estrutura", [
            A("Pilar", "pilar", cmd("pilar"), dica="Pilar: um clique por peça. Só desenho, sem cálculo"),
            A("Viga", "viga", cmd("viga"), dica="Viga: dois cliques, em sequência. Só desenho, sem cálculo"),
            A("Laje", "laje", cmd("laje"), dica="Laje: contorno clicado ou um clique no cômodo (escolha na barra de "
                                              "opções). Só desenho, sem cálculo"),
            A("Sapata", "sapata", cmd("sapata"), dica="Sapata: um clique por peça. Só desenho, sem cálculo")],
            empilhado=True)
        self.faixa.grupo("Arquitetura", "Pavimentos", pavimentos)
        self.faixa.grupo("Arquitetura", "Fundo", fundo)
        self.faixa.grupo("Elétrica", "Lançar (paletas)", categorias)
        self.faixa.grupo("Elétrica", "Catálogo", [catalogo])
        self.faixa.grupo("Eletrodutos", "Traçado", dutos)
        self.faixa.grupo("Eletrodutos", "Interruptor", comandos_luz)
        self.faixa.grupo("Eletrodutos", "Caminho", verificar)
        self.faixa.grupo("Eletrodutos", "Comandos", outros_comandos, empilhado=True)
        self.faixa.grupo("Eletrodutos", "Conferir", relatorios, empilhado=True)
        self.faixa.grupo("Circuitos", "Circuitos", circuitos)
        self.faixa.grupo("Circuitos", "Teste", testes)
        passo = lambda nome: (lambda: self.assistente.fazer_passo(nome))          # noqa: E731 (marca o passo como feito)
        self.faixa.grupo("Circuitos", "Conferir", [
            A("Conferir quadro de cargas e unifilar", "tabela", passo("cargas"),
              dica="Demanda da entrada, quadro de cargas e diagrama unifilar, com exportação em PDF, Excel e CSV")])
        self.faixa.grupo("Circuitos", "Dados do projeto", dados_eletricos)
        materiais = [A("Levantar materiais", "camadas", passo("materiais"),
                       dica="Abre a lista de materiais: peças dos pontos, cabos, eletrodutos e proteções"),
                     A("Cadastro de peças", "catalogo", self.abrir_cadastro,
                       dica="Descrição, código, preço e composição de cada ponto"),
                     A("Regras do projeto", "modelo", self.abrir_regras,
                       dica="Sobra de eletroduto e regras de acessórios deste projeto")]
        self.faixa.grupo("Materiais", "Materiais", materiais)
        self._acoes_de_folhas()
        self.faixa.grupo("Tabelas", "Ver e inserir em prancha", [
            A(rotulo, icone, lambda c=chave: self.abrir_tabelas(c), dica=dica) for rotulo, icone, chave, dica in (
                ("Quadro de cargas", "tabela", "cargas", "Uma tabela por quadro"),
                ("Circuitos", "tabela", "circuitos", "Ib, In, Iz, seções, queda de tensão e DR"),
                ("Cabos", "eletroduto", "cabos", "Resumo e cabos por circuito"),
                ("Eletrodutos", "eletroduto", "eletrodutos", "Trechos, diâmetros e ocupação"),
                ("Materiais", "camadas", "materiais", "Lista de materiais"),
                ("Orçamento", "catalogo", "orcamento", "Materiais com os preços do cadastro de peças"),
                ("Simbologia", "modelo", "simbologia", "Todos os símbolos usados no projeto, com a descrição"))])
        self.faixa.grupo("Tabelas", "Prancha", [self.acoes["inserir_tabela"]])
        k = lambda *chaves: [self.acoes[c] for c in chaves]                          # noqa: E731
        self.faixa.grupo("Vistas", "Criar", k("nova_isometrica", "nova_perspectiva", "nova_planta", "nova_elevacao",
                                              "elevacoes_do_ambiente", "fachadas", "novo_corte"))
        self.faixa.grupo("Vistas", "Navegar", k("orbitar"))
        self.faixa.grupo("Vistas", "Vista", k("duplicar_vista", "renomear_vista", "excluir_vista", "fechar_vista"))
        self.faixa.grupo("Vistas", "Usar", k("colocar_vista", "pdf_vista"))
        self.faixa.grupo("Pranchas", "Prancha", k("nova_prancha", "duplicar_prancha", "renomear_prancha",
                                                  "prancha_antes", "prancha_depois", "excluir_prancha"))
        self.faixa.grupo("Pranchas", "Janelas", k("inserir_vista", "inserir_tabela", "janela_de_planta", "enquadrar_janela",
                                                  "duplicar_janela", "excluir_janela"))
        self.faixa.grupo("Pranchas", "Carimbo", k("editar_carimbo"))
        self.faixa.grupo("Pranchas", "Saída", k("pdf_desta", "pdf_algumas", "pdf_todas"))
        t = self.troca
        so = lambda fn, *ext: (lambda: fn(formato=t.de_extensoes(*ext)))                  # noqa: E731
        self.faixa.grupo("Importar/Exportar", "Importar", [
            A("Importar…", "importar", lambda: t.importar(), dica="Todos os formatos que o programa lê"),
            A("DWG ou DXF", "importar", so(t.importar, ".dwg", ".dxf"), dica="Desenho do AutoCAD, como fundo"),
            A("IFC", "importar", so(t.importar, ".ifc"), dica="Modelo BIM: paredes, vãos e estrutura entram editáveis"),
            A("PDF ou imagem", "importar", so(t.importar, ".pdf", ".svg", ".png"), dica="Como fundo, na escala")],
            empilhado=True)
        self.faixa.grupo("Importar/Exportar", "Exportar", [
            A("Exportar…", "exportar", lambda: t.exportar(), dica="Todos os formatos que o programa grava"),
            A("PDF", "exportar", so(t.exportar, ".pdf"), dica="A prancha, a vista ou a planta que está na tela"),
            A("DWG ou DXF", "exportar", so(t.exportar, ".dwg", ".dxf"), dica="Planta em metros, com as camadas"),
            A("IFC", "exportar", so(t.exportar, ".ifc"), dica="IFC4, para Revit, Archicad, ClashBIM e outros"),
            A("Malha 3D", "exportar", so(t.exportar, ".obj", ".glb", ".stl"), dica="OBJ, GLB ou STL"),
            A("Planilha", "exportar", so(t.exportar, ".xlsx", ".csv"), dica="Lista de materiais em Excel ou CSV")],
            empilhado=True)
        self.faixa.grupo("Importar/Exportar", "Programas da suíte", [
            A(d["rotulo"], i, lambda n=n: t.abrir_menu(n), dica=f"{d['rotulo']}, {d['papel']}")
            for (n, d), i in zip(troca_ui.suite.PROGRAMAS.items(), ("parede", "eletroduto", "pilar", "unir"))],
            empilhado=True)
        self.acoes["receber_troca"] = A("Receber da troca", "importar", t.receber_da_pasta,
                                        dica="O que os outros programas deixaram na pasta de troca")
        self.faixa.grupo("Importar/Exportar", "Pasta de troca", [
            self.acoes["receber_troca"], A("Abrir pasta", "abrir", t.abrir_pasta)], empilhado=True)
        self.faixa.grupo("Importar/Exportar", "Ajuda", [
            A("Formatos", "catalogo", t.mostrar_formatos, dica="O que se lê e o que se grava em cada formato")])
        self.faixa.grupo("Propriedades", "Planta", vista)

        rapida = QToolBar("Acesso rápido")
        rapida.setObjectName("acesso_rapido")
        rapida.setMovable(False)
        for a in (self.a_novo, self.a_abrir, self.a_salvar, self.a_desfazer, self.a_refazer):
            rapida.addAction(a)
        self.addToolBar(rapida)

    def _acoes_de_folhas(self):
        """Os comandos de vistas e pranchas, cada um uma só ``QAction``."""
        p, v = self.pranchas, self.vistas
        tabela = (
            ("nova_isometrica", "Isométrico", "isometrico", v.nova_isometrica, "Nova vista isométrica"),
            ("nova_perspectiva", "Perspectiva", "perspectiva", v.nova_perspectiva,
             "Nova vista em perspectiva: o que está longe aparece menor. Não tem escala"),
            ("orbitar", "Orbitar", "orbitar", self._trocar_orbita,
             "Girar o isométrico ou a perspectiva arrastando com o botão esquerdo; Esc encerra. Sem ligar o comando, "
             "Shift + botão do meio também gira"),
            ("nova_planta", "Planta", "porta", v.nova_planta, "Nova vista de planta"),
            ("nova_elevacao", "Elevação de parede", "parede", v.apontar_parede,
             "Uma face de parede vista de dentro: clique do lado que quer ver"),
            ("elevacoes_do_ambiente", "Elevações do ambiente", "ambiente", v.apontar_ambiente,
             "Uma elevação para cada face: clique dentro do ambiente"),
            ("fachadas", "Fachadas", "retangulo", v.fachadas, "As quatro fachadas de uma vez"),
            ("novo_corte", "Corte", "dividir", lambda: v.apontar_corte(),
             "Trace a linha na planta: dois cliques na linha e um do lado que se olha"),
            ("duplicar_vista", "Duplicar vista", "copiar", v.duplicar, ""),
            ("renomear_vista", "Renomear vista", "modelo", v.renomear, ""),
            ("excluir_vista", "Excluir vista", "apagar", v.excluir, ""),
            ("fechar_vista", "Fechar aba", "apagar", v.fechar, "A vista continua no projeto"),
            ("colocar_vista", "Colocar na prancha", "salvar_como", v.colocar, ""),
            ("pdf_vista", "PDF da vista", "salvar", v.exportar_pdf, "Só o desenho, numa escala à sua escolha"),
            ("nova_prancha", "Nova prancha", "novo", p.nova, "Folha de impressão com carimbo"),
            ("duplicar_prancha", "Duplicar", "copiar", p.duplicar, "Duplicar a prancha"),
            ("renomear_prancha", "Renomear", "modelo", p.renomear, "Renomear a prancha"),
            ("prancha_antes", "Mover para antes", "pavimento", lambda: p.mover(-1), ""),
            ("prancha_depois", "Mover para depois", "pavimento", lambda: p.mover(1), ""),
            ("excluir_prancha", "Excluir", "apagar", p.excluir, "Excluir a prancha"),
            ("inserir_vista", "Inserir vista", "porta", v.inserir, "Pôr uma vista na prancha"),
            ("inserir_tabela", "Inserir tabelas", "tabela", self.abrir_tabelas,
             "Cálculos, materiais, orçamento e simbologia em forma de tabela na prancha"),
            ("janela_de_planta", "Janela de planta", "porta", p.nova_janela, "Cria uma vista de planta e a coloca"),
            ("enquadrar_janela", "Enquadrar desenho", "enquadrar", p.enquadrar_janela,
             "Arrastar o desenho dentro da janela"),
            ("abrir_vista", "Abrir a vista", "ambiente", p.abrir_vista_da_janela, "Ajustar o que a janela mostra"),
            ("duplicar_janela", "Duplicar janela", "copiar", p.duplicar_janela, ""),
            ("excluir_janela", "Excluir janela", "apagar", p.excluir_janela, ""),
            ("editar_carimbo", "Editar carimbo", "modelo", p.editar_carimbo, ""),
            ("pdf_desta", "PDF desta", "salvar", lambda: p.exportar("atual"), "PDF desta prancha"),
            ("pdf_algumas", "PDF de algumas…", "salvar", p.exportar_algumas, ""),
            ("pdf_todas", "PDF de todas", "salvar", lambda: p.exportar("todas"), ""),
            ("ver_tudo", "Ver tudo", "enquadrar", lambda: self._papel_da_tela().enquadrar(), "Mostrar tudo"),
            ("aproximar", "Aproximar", "enquadrar", lambda: self._papel_da_tela().aproximar_no_meio(1.4), ""),
            ("afastar", "Afastar", "enquadrar", lambda: self._papel_da_tela().aproximar_no_meio(1 / 1.4), ""),
        )
        self.acoes = {}
        for chave, rotulo, icone, fn, dica in tabela:
            acao = self._acao(rotulo, icone, fn, dica=dica)
            acao.setProperty("dica", acao.toolTip())
            self.acoes[chave] = acao
        self.acoes["orbitar"].setCheckable(True)

    def _trocar_orbita(self):
        ligada = self.acoes["orbitar"].isChecked()
        self.vista_desenho.ligar_orbita(ligada)
        self.mensagem.setText("Orbitar: arraste para girar o modelo; para cima e para baixo muda a inclinação. Esc encerra."
                              if ligada else vistas_ui.AJUDA_3D)

    def _papel_da_tela(self):
        return self.vista_prancha if self.tela == "prancha" else self.vista_desenho

    def menu_de(self, alvo) -> list:
        """Os comandos do botão direito: todos também estão na faixa ou na barra."""
        chaves = {"janela": ("enquadrar_janela", "abrir_vista", "duplicar_janela", "excluir_janela"),
                  "tabela": ("inserir_tabela", "duplicar_janela", "excluir_janela"),
                  "folha": ("inserir_vista", "inserir_tabela", "janela_de_planta", "editar_carimbo", "ver_tudo", "pdf_desta"),
                  "vista": ("orbitar", "colocar_vista", "ver_tudo", "duplicar_vista", "renomear_vista", "excluir_vista",
                            "pdf_vista", "fechar_vista"),
                  "prancha": ("duplicar_prancha", "renomear_prancha", "prancha_antes", "prancha_depois",
                              "excluir_prancha", "pdf_desta")}[alvo[0]]
        return [self.acoes[c] for c in chaves]

    def mostrar_menu(self, alvo, onde):
        menu = QMenu(self)
        menu.setObjectName("menu_de_folha")
        menu.addActions(self.menu_de(alvo))
        self._abrir_menu(menu, onde)
        menu.deleteLater()                      # cada botão direito cria um: sem isto eles se acumulam

    def _abrir_menu(self, menu, onde):
        menu.exec(onde)

    def perguntar_escala(self, atual):
        opcoes = [f"1:{n}" for n in pr_modelo.ESCALAS]
        texto, ok = QInputDialog.getItem(self, "PDF da vista", "Escala:", opcoes,
                                         opcoes.index(f"1:{atual}") if f"1:{atual}" in opcoes else 0, False)
        return int(texto[2:]) if ok else None

    def _criar_centro(self):
        centro = QWidget()
        lay = QVBoxLayout(centro)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.faixa)
        self.barra_opcoes = barra_opcoes.BarraOpcoes(self)
        lay.addWidget(self.barra_opcoes)
        self.abas_vista = QTabBar()
        self.abas_vista.setExpanding(False)
        self.abas_vista.setDocumentMode(True)
        self.abas_vista.currentChanged.connect(lambda i: self._pedir_aba(self.abas_vista.tabData(i)))
        lay.addWidget(self.abas_vista)
        self.barra_tela = barra_tela.BarraTela(self)
        lay.addWidget(self.barra_tela)
        self.pilha = QStackedWidget()
        self.pilha.addWidget(self.vista)
        self.pilha.addWidget(self.vista_prancha)
        self.pilha.addWidget(self.vista_desenho)
        lay.addWidget(self.pilha, 1)
        self.controle_planta = QWidget()                  # só vale para a planta
        controle = QHBoxLayout(self.controle_planta)
        controle.setContentsMargins(6, 2, 6, 2)
        self.c_escala = QComboBox()
        for e in planta.ESCALAS:
            self.c_escala.addItem(f"1:{e}", e)
        self.c_escala.setCurrentIndex(planta.ESCALAS.index(50))
        self.c_escala.currentIndexChanged.connect(self._vista_mudou)
        self.c_detalhe = QComboBox()
        self.c_detalhe.addItems(planta.DETALHES)
        self.c_detalhe.setCurrentText("médio")
        self.c_detalhe.currentIndexChanged.connect(self._vista_mudou)
        b = QPushButton("Camadas")
        b.clicked.connect(self.mostrar_camadas)
        for rotulo, w in (("Escala", self.c_escala), ("Detalhe", self.c_detalhe)):
            controle.addWidget(QLabel(rotulo))
            controle.addWidget(w)
        controle.addWidget(b)
        controle.addStretch(1)
        lay.addWidget(self.controle_planta)
        lay.addWidget(self.mensagem)
        lay.addWidget(self.linha)
        self.setCentralWidget(centro)

    def _doca(self, titulo, widget, area, nome):
        d = QDockWidget(titulo, self)
        d.setObjectName(nome)
        d.setWidget(widget)
        self.addDockWidget(area, d)
        return d

    def _criar_paineis(self):
        self.navegador = paineis.Navegador(self)
        self.propriedades = paineis.Propriedades(self)
        self.paletas = paleta_tela.PaletaTela(self)
        self.camadas = paineis.Camadas(self)
        d_nav = self._doca("Navegador de projeto", self.navegador, Qt.LeftDockWidgetArea, "navegador")
        self.painel_prancha = painel_prancha.PainelPrancha(self)
        self.pilha_propriedades = QStackedWidget()
        self.pilha_propriedades.addWidget(self.propriedades)
        self.pilha_propriedades.addWidget(self.painel_prancha)
        self.painel_vista = painel_vista.PainelVista(self)
        self.pilha_propriedades.addWidget(self.painel_vista)
        d_prop = self._doca("Propriedades", self.pilha_propriedades, Qt.LeftDockWidgetArea, "propriedades")
        self.doca_paletas = self._doca("Paletas de ferramentas", self.paletas, Qt.RightDockWidgetArea, "paletas")
        self.doca_camadas = self._doca("Camadas", self.camadas, Qt.RightDockWidgetArea, "camadas")
        self.circuitos = painel_circuitos.PainelCircuitos(self)
        self.doca_circuitos = self._doca("Circuitos", self.circuitos, Qt.BottomDockWidgetArea, "circuitos")
        self.doca_circuitos.hide()
        self.avisos = paineis_eletricos.PainelAvisos(self)
        self.doca_avisos = self._doca("Avisos", self.avisos, Qt.BottomDockWidgetArea, "avisos")
        self.cabos = paineis_eletricos.PainelCabos(self)
        self.doca_cabos = self._doca("Relação de cabos", self.cabos, Qt.BottomDockWidgetArea, "cabos")
        self.materiais = materiais_ui.PainelMateriais(self)
        self.doca_materiais = self._doca("Lista de materiais", self.materiais, Qt.BottomDockWidgetArea, "materiais")
        for d, painel in ((self.doca_avisos, self.avisos), (self.doca_cabos, self.cabos),
                          (self.doca_materiais, self.materiais)):
            self.tabifyDockWidget(self.doca_circuitos, d)
            d.hide()                              # calculam só quando aparecem
            d.visibilityChanged.connect(lambda visivel, painel=painel: visivel and painel.atualizar())
        self.choques = troca_ui.PainelChoques(self)
        self.doca_choques = self._doca("Interferências", self.choques, Qt.BottomDockWidgetArea, "interferencias")
        self.tabifyDockWidget(self.doca_circuitos, self.doca_choques)
        self.doca_choques.hide()
        self.assistente = assistente.PainelAssistente(self)
        self.doca_assistente = self._doca("Assistente de projeto", self.assistente, Qt.RightDockWidgetArea, "assistente")
        self.doca_assistente.setFloating(True)
        self.doca_assistente.resize(380, 600)
        self.doca_assistente.hide()
        self.doca_assistente.visibilityChanged.connect(lambda visivel: visivel and self.assistente.atualizar())
        a_assistente = self.doca_assistente.toggleViewAction()
        a_assistente.setIcon(icones.icone("assistente"))
        a_assistente.setText("Assistente")
        a_assistente.setToolTip("Liga ou desliga a janela que conduz o projeto passo a passo")
        self.faixa.grupo("Início", "Ajuda", [a_assistente])
        self.tabifyDockWidget(self.doca_paletas, self.doca_camadas)
        self.doca_paletas.raise_()
        self.resizeDocks([d_nav, self.doca_paletas], [300, 310], Qt.Horizontal)
        self.resizeDocks([d_nav, d_prop], [230, 520], Qt.Vertical)
        mostrar = [d.toggleViewAction() for d in (d_nav, d_prop, self.doca_paletas, self.doca_camadas)]
        for a, i in zip(mostrar, ("pavimento", "ambiente", "catalogo", "camadas")):
            a.setIcon(icones.icone(i))
        self.faixa.grupo("Propriedades", "Painéis", mostrar)

    def _criar_barra_status(self):
        s = self.statusBar()
        self.rotulo_coord = QLabel("X 0,00  Y 0,00")
        self.rotulo_coord.setMinimumWidth(230)
        s.addWidget(self.rotulo_coord)
        self.botoes = {}
        for nome, rotulo, attr in (("snap", "SNAP", "snap_on"), ("orto", "ORTO", "orto_on"),
                                   ("grade", "GRADE", "grade_on")):
            b = QPushButton(rotulo)
            b.setCheckable(True)
            b.setChecked(getattr(self.vista, attr))
            b.setFocusPolicy(Qt.NoFocus)
            if nome == "orto":
                b.setToolTip("Ortogonal (F8)")
            b.setStyleSheet("QPushButton{padding:1px 8px}QPushButton:checked{background:#0f766e;color:white}")
            b.toggled.connect(lambda v, attr=attr: (setattr(self.vista, attr, v), self.vista.update()))
            self.botoes[nome] = b
            s.addPermanentWidget(b)
        self.c_pav = QComboBox()
        self.c_pav.currentIndexChanged.connect(lambda i: self._pedir_pavimento(self.c_pav.itemData(i)))
        s.addPermanentWidget(QLabel("Pavimento"))
        s.addPermanentWidget(self.c_pav)

    # ------------------------------------------------------------ estado --------------------------------------
    def atualizar_tudo(self):
        p = self.doc.projeto
        if p.pavimento(p.pavimento_ativo) is None:
            p.pavimento_ativo = p.pavimentos[0].id
        for w in (self.c_pav, self.abas_vista):
            w.blockSignals(True)
        self.c_pav.clear()
        while self.abas_vista.count():
            self.abas_vista.removeTab(0)
        if self.prancha_ativa and not any(x.id == self.prancha_ativa for x in p.pranchas):
            self.prancha_ativa = None                      # a prancha aberta deixou de existir (desfazer)
        existentes = {v.id for v in p.vistas}
        self.vistas_abertas = [v for v in self.vistas_abertas if v in existentes]
        if self.vista_aberta and self.vista_aberta not in existentes:
            self.vista_aberta = None
            if self.mensagem.text() == vistas_ui.AJUDA:       # a ajuda da vista sai com ela
                self.mensagem.setText("")
        for i, v in enumerate(p.pavimentos):
            self.c_pav.addItem(v.nome, v.id)
            self.abas_vista.addTab(v.nome)
            self.abas_vista.setTabData(i, ("pavimento", v.id))
            if v.id == p.pavimento_ativo:
                self.c_pav.setCurrentIndex(i)
                self.abas_vista.setCurrentIndex(i)
        for folha in p.pranchas:
            i = self.abas_vista.addTab(folha.nome)
            self.abas_vista.setTabData(i, ("prancha", folha.id))
            if folha.id == self.prancha_ativa:
                self.abas_vista.setCurrentIndex(i)
        for ident in self.vistas_abertas:
            v = next(x for x in p.vistas if x.id == ident)
            i = self.abas_vista.addTab(v.nome)
            self.abas_vista.setTabData(i, ("vista", ident))
            self.abas_vista.setTabButton(i, QTabBar.RightSide, self._botao_de_fechar(ident))
            if ident == self.vista_aberta:
                self.abas_vista.setCurrentIndex(i)
        for w in (self.c_pav, self.abas_vista):
            w.blockSignals(False)
        self.navegador.atualizar()
        self.camadas.atualizar()
        self.barra_opcoes.atualizar()
        self.vista.atualizar()
        tela = self.tela
        self.pilha.setCurrentWidget({"planta": self.vista, "prancha": self.vista_prancha,
                                     "vista": self.vista_desenho}[tela])
        self.controle_planta.setVisible(tela == "planta")
        if tela != "planta":
            self.barra_opcoes.hide()
        self.vista_prancha.atualizar()
        self.vista_desenho.atualizar()
        self.pilha_propriedades.setCurrentWidget({"planta": self.propriedades, "prancha": self.painel_prancha,
                                                  "vista": self.painel_vista}[tela])
        self.painel_prancha.atualizar()
        self.painel_vista.atualizar()
        self.barra_tela.atualizar_estado()
        self._acompanhar_a_faixa(tela)
        self.circuitos.atualizar()
        for doca, painel in ((self.doca_avisos, self.avisos), (self.doca_cabos, self.cabos)):
            if not doca.isHidden():
                painel.atualizar()
        self.atualizar_materiais()
        self.assistente.agendar()
        self.a_desfazer.setEnabled(self.doc.pode_desfazer)
        self.a_refazer.setEnabled(self.doc.pode_refazer)
        arquivo = Path(self.doc.caminho).name if self.doc.caminho else p.nome
        self.setWindowTitle(f"{arquivo}{' *' if self.doc.modificado else ''} — EletricaBIM {__version__} (prévia: parte elétrica incompleta)")

    @property
    def tela(self) -> str:
        """O que está no meio: «planta», «prancha» ou «vista»."""
        return "prancha" if self.prancha_ativa else "vista" if self.vista_aberta else "planta"

    def guardar_digitado(self):
        self.painel_prancha.confirmar_pendente()
        self.painel_vista.confirmar_pendente()
        self.barra_tela.confirmar_pendente()

    def _acompanhar_a_faixa(self, tela):
        """Ao entrar numa vista ou prancha a faixa mostra a aba dela; ao voltar à planta, a de antes. Só quando a
        tela muda: a aba que a pessoa escolher depois fica."""
        anterior = self._tela_mostrada
        if tela == anterior:
            return
        self._tela_mostrada = tela
        proprias = {"prancha": "Pranchas", "vista": "Vistas"}
        abas = self.faixa.abas()
        atual = abas[self.faixa.currentIndex()]
        if tela == "planta":
            if atual == proprias.get(anterior):
                self.faixa.setCurrentIndex(abas.index(self._aba_da_planta))
            return
        if anterior == "planta":
            self._aba_da_planta = atual
        self.faixa.setCurrentIndex(abas.index(proprias[tela]))

    def _botao_de_fechar(self, ident):
        botao = QToolButton()
        botao.setText("×")
        botao.setAutoRaise(True)
        botao.setToolTip("Fechar a aba (a vista continua no projeto)")
        botao.clicked.connect(lambda _=False: QTimer.singleShot(0, self, lambda: self.vistas.fechar(ident)))
        return botao

    def _vista_mudou(self, *_):
        self.vista.escala = self.c_escala.currentData()
        self.vista.detalhe = self.c_detalhe.currentText()
        self.vista.update()

    def _coordenada(self, x, y, snap):
        self.rotulo_coord.setText(f"X {x:.2f}  Y {y:.2f}".replace(".", ",") + (f"   [{snap}]" if snap else ""))

    def recusar(self, texto):
        """Uma recusa na linha de mensagens; ela sai quando a mudança seguinte der certo."""
        self._recusa = texto
        self.mensagem.setText(texto)

    def limpar_recusa(self):
        if self._recusa and self.mensagem.text() == self._recusa:
            self.mensagem.setText("")
        self._recusa = ""

    def aplicar(self, descricao, fn) -> bool:
        try:
            self.doc.executar(descricao, fn)
            self.limpar_recusa()
            return True
        except (op.ErroOperacao, fundos.ErroFundo) as e:
            self.recusar(str(e))
            self.atualizar_tudo()
            return False

    def ativar_pavimento(self, pav):
        self.guardar_digitado()
        p = self.doc.projeto
        if not pav or not p.pavimento(pav):
            return
        saiu_da_prancha = self.tela != "planta"
        self.prancha_ativa = self.vista_aberta = None
        if pav != p.pavimento_ativo:
            p.pavimento_ativo = pav                       # troca de vista: não entra no desfazer
            self.vista.selecao = []
            self.vista.selecionar_ferramenta()
            self.atualizar_tudo()
        elif saiu_da_prancha:
            self.vista.selecionar_ferramenta()
            self.atualizar_tudo()

    def _pedir_aba(self, dado):
        if dado:
            tipo, chave = dado
            abrir = {"pavimento": self.ativar_pavimento, "prancha": self.pranchas.ativar,
                     "vista": self.vistas.abrir}[tipo]
            QTimer.singleShot(0, self, lambda: abrir(chave))

    def _pedir_pavimento(self, pav):
        """Dos seletores: adiado, porque a troca reconstrói o próprio seletor."""
        if pav:
            QTimer.singleShot(0, self, lambda: self.ativar_pavimento(pav))

    # ------------------------------------------------------------ comandos ------------------------------------
    def _esc(self):
        self.linha.clear()
        if self.prancha_ativa:
            self.vista_prancha.cancelar()
            return
        if self.vista_aberta:
            if self.vista_desenho.orbitando:
                self.acoes["orbitar"].trigger()
            return
        self.vista.ferramenta.cancelar()
        self.vista.update()

    def espelhar_no_lugar(self, eixo):
        ids = list(self.vista.selecao)
        self.vista.selecionar_ferramenta()
        if self.aplicar("Espelhar", lambda p: ed_paredes.espelhar_no_lugar(p, self.catalogo, ids, eixo)):
            self.vista.selecionar(ids)

    def filtrar_selecao(self):
        grupos = ferramentas_parede.categorias_da_selecao(self.doc.projeto, self.catalogo, self.vista.selecao)
        ficam = self.perguntar_filtro({nome: len(ids) for nome, ids in grupos.items()})
        if ficam is not None:
            manter = {i for nome, ids in grupos.items() if nome in ficam for i in ids}
            self.vista.selecionar([i for i in self.vista.selecao if i in manter])

    def perguntar_filtro(self, contagem):
        d = ferramentas_parede.DialogoFiltro(contagem, self)
        return d.marcados() if d.exec() else None

    def eventFilter(self, objeto, ev):
        if (objeto is self.linha and ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Tab
                and self.vista.tecla_tab()):
            return True
        if (objeto is self.linha and ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Backspace
                and not self.linha.text()):
            self.vista.ferramenta.voltar()
            self.vista.update()
            return True
        return super().eventFilter(objeto, ev)

    def abrir_tipos(self):
        barra_opcoes.DialogoTipos(self).exec()

    def _f8(self):
        self.botoes["orto"].toggle()
        self.mensagem.setText(f"Ortogonal {'ligado' if self.vista.orto_on else 'desligado'} (F8).")
        self.vista.reajustar_cursor()

    def _enter(self):
        texto = self.linha.text().strip()
        self.linha.clear()
        if not texto:
            self.vista.ferramenta.concluir()
            return
        try:
            if comandos.parece_ponto(texto) or texto[0].isdigit() or texto[0] in "+-.,":
                if self.tela != "planta":
                    self.mensagem.setText("Para desenhar, volte à planta (aba do pavimento).")
                else:
                    ferramentas.digitar(self.vista, texto)
            else:
                self.executar_comando(comandos.resolver(texto))
        except comandos.ErroComando as e:
            self.mensagem.setText(str(e))
        self.vista.update()

    def executar_comando(self, nome):
        v = self.vista
        if nome == "orbitar":
            acao = self.acoes["orbitar"]
            acao.trigger() if acao.isEnabled() else self.mensagem.setText(barra_tela.PRECISA["em_3d"])
            return
        if self.tela != "planta":
            if nome == "apagar":                           # nunca apaga o que ficou na planta
                if self.prancha_ativa:
                    self.vista_prancha.apagar_selecionada()
                else:
                    self.mensagem.setText("Numa vista não se apaga nada: volte à planta para editar o projeto.")
                return
            if nome == "enquadrar":
                (self.vista_prancha if self.prancha_ativa else self.vista_desenho).enquadrar()
                return
            if nome not in pranchas_ui.NA_PRANCHA:
                self.pranchas.voltar_a_planta()
        if nome in ("mover", "copiar", "girar", "apagar", "espelhar", "espelharh", "espelharv",
                    "filtrar") and not v.selecao:
            v.selecionar_ferramenta()
            self.mensagem.setText("Selecione os itens primeiro e repita o comando.")
            return
        if nome == "selecionar":
            v.selecionar_ferramenta()
        elif nome in ("espelharh", "espelharv"):
            self.espelhar_no_lugar("horizontal" if nome == "espelharh" else "vertical")
        elif nome == "parede":
            v.usar(ferramentas.DesenharParede(v))
        elif nome in FERRAMENTAS_DE_PAREDE:
            v.usar(getattr(ferramentas_parede, FERRAMENTAS_DE_PAREDE[nome])(v))
        elif nome == "filtrar":
            self.filtrar_selecao()
        elif nome == "retangulo":
            v.usar(ferramentas_parede.Retangulo(v))
        elif nome == "eixo":
            v.usar(ferramentas_parede.CriarEixo(v))
        elif nome in ("porta", "janela"):
            v.usar(ferramentas.InserirAbertura(v, nome))
        elif nome == "dividircaixa":
            self.dividir_caixa()
        elif nome in ("pilar", "sapata"):
            v.usar(ferramentas.LancarPeca(v, nome))
        elif nome in ("viga", "laje", "lajecomodo"):
            v.usar({"viga": ferramentas.LancarViga, "laje": ferramentas.DesenharLaje,
                    "lajecomodo": ferramentas.LajeNoComodo}[nome](v))
        elif nome == "ambiente":
            v.usar(ferramentas.NomearAmbiente(v))
        elif nome in ("mover", "copiar"):
            v.usar(ferramentas.MoverCopiar(v, copiar=nome == "copiar"))
        elif nome == "girar":
            v.usar(ferramentas.Girar(v))
        elif nome == "apagar":
            ids = list(v.selecao)
            self.aplicar("Apagar", lambda p: op.excluir(p, ids))
        elif nome == "calibrar":
            alvo = self._fundo_para_calibrar()
            if alvo is None:
                self.mensagem.setText("Importe um fundo neste pavimento (ou selecione um) para calibrar.")
            else:
                v.usar(ferramentas.Calibrar(v, alvo))
        elif nome in ("desfazer", "refazer"):
            v.selecionar_ferramenta()
            feito = self.doc.desfazer() if nome == "desfazer" else self.doc.refazer()
            self.mensagem.setText(f"{nome.capitalize()}: {feito}" if feito else f"Nada para {nome}.")
        elif nome == "enquadrar":
            v.enquadrar()
        elif nome == "salvar":
            self.salvar()
        elif nome == "eletroduto":
            v.selecionar([])
            v.usar(ferramentas.LancarEletroduto(v))
        elif nome == "lancareletrodutos":
            v.selecionar_ferramenta()
            self.lancar_eletrodutos()
        elif nome == "apagarautomaticos":
            v.selecionar_ferramenta()
            if self.aplicar("Apagar eletrodutos automáticos", ed.apagar_automaticos):
                self.mensagem.setText("Eletrodutos automáticos apagados; os feitos ou editados à mão ficaram.")
        elif nome == "ligarinterruptor":
            luzes = list(v.selecao)
            v.selecionar([])
            v.usar(ferramentas.LigarInterruptor(v, luzes))
        elif nome == "verificarcaminho":
            ids = [i for i in v.selecao if self.doc.projeto.elemento(i) is not None]
            v.selecionar_ferramenta()
            self.caminho.abrir(ids or None)
        elif nome in ("comando", "descomandar"):
            ids = list(v.selecao)
            if nome == "comando":
                if self.aplicar("Ligar comando", lambda p: ed.vincular_comando(p, self.catalogo, ids)):
                    self.mensagem.setText("Comando ligado. O tipo (simples, paralelo, intermediário) vem da "
                                          "«Função» de cada interruptor.")
            elif self.aplicar("Desfazer comando", lambda p: ed.desvincular(p, ids)):
                self.mensagem.setText("Comando desfeito nos itens selecionados.")
        elif nome in ("orto", "grade", "snap"):
            self.botoes[nome].toggle()

    def _fundo_para_calibrar(self):
        p = self.doc.projeto
        do_pav = [f for f in p.fundos if f.pav == p.pavimento_ativo]
        marcado = next((i for i in self.vista.selecao if isinstance(p.item(i), Fundo)), None)
        return marcado or (do_pav[-1].id if do_pav else None)

    def lancar(self, tipo, params=None):
        self.pranchas.voltar_a_planta()
        self.vista.selecao = []
        self.vista.usar(ferramentas.LancarElemento(self.vista, tipo, params))
        self.vista.setFocus()

    def abrir_paleta(self, categoria):
        self.paletas.abrir_aba(categoria)
        self.doca_paletas.show()
        self.doca_paletas.raise_()

    def lancar_eletrodutos(self):
        resultado = {}
        if not self.aplicar("Lançar eletrodutos",
                            lambda p: resultado.update(ed.lancar_automatico(p, self.catalogo))):
            return
        texto = f"{resultado['eletrodutos']} eletroduto(s) lançado(s) automaticamente."
        if not resultado["eletrodutos"] and not self.doc.projeto.circuitos:
            texto += " Antes, crie os circuitos (aba Circuitos) e lance o quadro."
        # no painel Avisos eles ficam inteiros até o projeto mudar; na linha de mensagens não cabem
        self.lancamento = (self.doc, self.doc.revisao, list(resultado["avisos"]))
        falhas = [r for r in caminho.verificar(self.doc.projeto, self.catalogo) if not r.ok]
        if falhas:
            texto += f" {len(falhas)} ponto(s) sem caminho completo: veja a janela «Verificar caminho»."
        if resultado["avisos"]:
            texto += f" {len(resultado['avisos'])} aviso(s): veja o painel Avisos."
        self.mensagem.setText(texto)
        cheias = dividir_caixa.cheias(self.doc.projeto, self.catalogo)
        if cheias:                                   # a pessoa decide onde entra a caixa nova: a planta fica grande
            self.doca_avisos.hide()
            self._pedir_divisao(cheias[0], texto)
            return
        if resultado["avisos"]:
            self.mostrar_avisos()
        if falhas:
            self.caminho.abrir()

    # -- dividir caixa --
    def _pedir_divisao(self, ident, antes=""):
        p = self.doc.projeto
        e = p.elemento(ident)
        self.ativar_pavimento(e.pav)
        QApplication.processEvents()                  # o painel fechado devolve a altura antes de enquadrar
        q = self.vista.para_tela((e.x, e.y))
        if not self.vista.rect().adjusted(60, 60, -60, -60).contains(q.toPoint()):
            self.vista.centralizar((e.x, e.y), self.vista.zoom)
        self.vista.selecionar([ident])
        self.vista.usar(ferramentas.DividirCaixa(self.vista, ident))
        quantos = vagas.entradas(p)[ident]
        limite = eletrico.config(p).max_eletrodutos_caixa
        self.mensagem.setText(f"{antes} Caixa {ident} com {quantos} eletrodutos (limite {limite}): clique onde quer "
                              "a caixa nova, ou Esc.".strip())

    def dividir_caixa(self):
        """Pelo comando: a caixa selecionada ou, sem seleção, a mais cheia."""
        p, ids = self.doc.projeto, list(self.vista.selecao)
        self.vista.selecionar_ferramenta()
        if not ids:
            ids = dividir_caixa.cheias(p, self.catalogo)[:1]
        if len(ids) != 1 or p.elemento(ids[0]) is None:
            self.mensagem.setText("Selecione uma caixa ou um ponto de teto e repita «Dividir caixa».")
        elif not dividir_caixa.pode_dividir(p, self.catalogo, ids[0]):
            self.mensagem.setText("Só se divide uma caixa ou um ponto de teto.")
        elif not dividir_caixa.ligacoes(p, self.catalogo, ids[0]):
            self.mensagem.setText("Nenhum eletroduto chega nessa caixa: não há o que dividir.")
        else:
            self._pedir_divisao(ids[0])

    def perguntar_divisao(self, caixa, onde):
        """Os eletrodutos que passam para a caixa nova, ou None se a pessoa cancelar."""
        d = dividir_ui.DialogoDividir(self, caixa)
        try:
            return d.marcados() if d.exec() else None
        finally:
            d.deleteLater()

    def dividir_aqui(self, caixa, onde):
        ids = self.perguntar_divisao(caixa, onde)
        if ids is None:
            self.mensagem.setText("Nada mudou. Clique outro lugar, ou Esc para encerrar.")
            return
        feita = []
        try:
            self.doc.executar("Dividir caixa", lambda p: feita.append(
                dividir_caixa.aplicar(p, self.catalogo, caixa, onde, ids)))
        except op.ErroOperacao as e:
            self.mensagem.setText(str(e))             # a ferramenta continua: escolha outro lugar ou outros
            return
        n = vagas.entradas(self.doc.projeto)
        texto = f"Caixa nova {feita[0]} com {n[feita[0]]} eletrodutos; a {caixa} ficou com {n[caixa]}."
        self.vista.selecionar_ferramenta()
        self.mensagem.setText(texto)
        restam = dividir_caixa.cheias(self.doc.projeto, self.catalogo)
        if restam:
            self._pedir_divisao(restam[0], texto)

    def avisos_do_lancamento(self) -> list:
        """Os avisos do último lançamento, enquanto o projeto for o mesmo daquele momento."""
        doc, revisao, avisos = self.lancamento
        return avisos if doc is self.doc and revisao == self.doc.revisao else []

    def _mostrar_doca(self, doca, painel):
        doca.show()
        doca.raise_()
        painel.atualizar()

    def mostrar_avisos(self):
        self._mostrar_doca(self.doca_avisos, self.avisos)

    def mostrar_cabos(self):
        self._mostrar_doca(self.doca_cabos, self.cabos)

    # ------------------------------------------------------------ materiais -----------------------------------
    def mostrar_materiais(self):
        self._mostrar_doca(self.doca_materiais, self.materiais)

    def atualizar_materiais(self):
        if not self.doca_materiais.isHidden():
            self.materiais.atualizar()

    def abrir_tabelas(self, chave=""):
        self.guardar_digitado()
        tabelas_ui.DialogoTabelas(self, chave).exec()

    def abrir_cadastro(self):
        materiais_ui.DialogoCadastro(self).exec()

    def abrir_regras(self):
        materiais_ui.DialogoRegras(self).exec()

    def perguntar_salvar(self, titulo, nome, filtro):
        caminho, _ = QFileDialog.getSaveFileName(self, titulo, str(self.pasta_de_trabalho() / nome), filtro)
        if caminho and not Path(caminho).suffix:
            caminho += Path(nome).suffix
        return caminho

    def perguntar_abrir_planilha(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Importar cadastro de peças", str(self.pasta_de_trabalho()),
                                                 materiais_ui.FILTRO_XLSX)
        return caminho

    def _escolher_da_lista(self, titulo, rotulo, opcoes):
        """``opcoes``: [(texto, valor)]; devolve o valor ou None."""
        textos = [t for t, _ in opcoes]
        texto, ok = QInputDialog.getItem(self, titulo, rotulo, textos, 0, False)
        return opcoes[textos.index(texto)][1] if ok else None

    def perguntar_prancha_destino(self):
        opcoes = [(f"{k:02d}  {x.nome}", x.id) for k, x in enumerate(self.doc.projeto.pranchas, 1)]
        return self._escolher_da_lista("Colocar na prancha", "Prancha:",
                                       [*opcoes, ("Prancha nova", vistas_ui.NOVA)])

    def perguntar_vista(self):
        return self._escolher_da_lista("Inserir vista", "Vista:", [(v.nome, v.id) for v in self.doc.projeto.vistas])

    def executar_dialogo(self, dialogo) -> bool:
        return bool(dialogo.exec())

    def perguntar_pranchas(self):
        d = painel_prancha.DialogoPranchas(self.doc.projeto, self.prancha_ativa, self)
        return d.marcadas() if self.executar_dialogo(d) else None

    def perguntar_numero(self, titulo, rotulo, padrao, casas=2):
        valor, ok = QInputDialog.getDouble(self, titulo, rotulo, padrao, 0.01 if casas else 1, 100000, casas)
        return valor if ok else None

    def perguntar_unidade(self):
        """A unidade de um DXF; "": a do arquivo ou a provável pelo tamanho; None: desistiu."""
        itens = ["Automática (do arquivo ou pelo tamanho)"] + list(fundos.UNIDADES)
        u, ok = QInputDialog.getItem(self, "Unidade do desenho", "Unidade do desenho:", itens, 0, False)
        return (u if u in fundos.UNIDADES else "") if ok else None

    def importar_pecas(self, caminho) -> str:
        d = materiais_ui.DialogoCadastro(self)
        try:
            d.importar(caminho)
        finally:
            d.deleteLater()
        return ""

    def perguntar_confirmacao(self, titulo, texto) -> bool:
        return QMessageBox.question(self, titulo, texto, QMessageBox.Yes | QMessageBox.No,
                                    QMessageBox.No) == QMessageBox.Yes

    def perguntar_nova_peca(self):
        d = materiais_ui.DialogoNovaPeca(self)
        while d.exec():
            try:
                return d.valores()
            except ValueError as e:
                self.mostrar_erro(str(e))
        return None

    def salvar_item_da_selecao(self):
        p = self.doc.projeto
        escolhidos = [p.elemento(i) for i in self.vista.selecao]
        if len(escolhidos) != 1 or escolhidos[0] is None or escolhidos[0].tipo not in self.catalogo:
            self.mensagem.setText("Selecione um ponto para salvar como item da paleta.")
            return
        e = escolhidos[0]
        nome = self.perguntar_nome_item(self.catalogo[e.tipo]["nome"])
        if nome and self.paletas.salvar_item(nome, e.tipo, dict(e.params)):
            self.mensagem.setText(f"Item «{nome.strip()}» salvo na paleta, no grupo «Meus itens».")

    def perguntar_nome_item(self, sugestao):
        nome, ok = QInputDialog.getText(self, "Salvar como item da paleta", "Nome do item:", text=sugestao)
        return nome.strip() if ok else None

    def perguntar_arquivo_csv(self):
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar relação de cabos",
                                                 str(self.pasta_de_trabalho() / "cabos.csv"), "Planilha CSV (*.csv)")
        return caminho

    def mostrar_circuitos(self):
        self.doca_circuitos.show()
        self.doca_circuitos.raise_()

    def perguntar_circuito_trecho(self, opcoes, sugestao):
        """Circuito do eletroduto que está sendo traçado; None cancela."""
        if not opcoes:
            self.mostrar_erro("Cadastre um circuito antes (aba Circuitos) para traçar este eletroduto.")
            return None
        nome, ok = QInputDialog.getItem(self, "Circuito do eletroduto", "Este eletroduto é de qual circuito?",
                                        opcoes, opcoes.index(sugestao) if sugestao in opcoes else 0, False)
        return nome if ok else None

    def perguntar_circuito(self, sugestao):
        nome, ok = QInputDialog.getText(self, "Atribuir circuito", "Nome do circuito:", text=sugestao)
        return nome.strip() if ok else None

    def perguntar_parametros(self, cfg, dem):
        d = painel_circuitos.DialogoParametros(cfg, dem, self)
        while d.exec():
            try:
                return d.valores()
            except ValueError:
                self.mostrar_erro("Há um número ilegível nos parâmetros.")
        return None

    def perguntar_quadro(self, quadros):
        d = painel_circuitos.DialogoQuadro(quadros, self)
        while d.exec():
            try:
                return d.valores()
            except ValueError:
                self.mostrar_erro("Comprimento ilegível.")
        return None

    def mostrar_camadas(self):
        self.doca_camadas.show()
        self.doca_camadas.raise_()

    # ------------------------------------------------------------ perguntas (substituídas nos testes) ---------
    def mostrar_erro(self, texto):
        QMessageBox.warning(self, "EletricaBIM", texto)

    def confirmar_descarte(self) -> bool:
        """True se pode abandonar o projeto atual."""
        self.guardar_digitado()
        if not self.doc.modificado:
            return True
        r = QMessageBox.question(self, "EletricaBIM", "Salvar as alterações antes de continuar?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if r == QMessageBox.Save:
            return self.salvar()
        return r == QMessageBox.Discard

    def perguntar_ambiente(self, nome, uso):
        d = QDialog(self)
        d.setWindowTitle("Ambiente")
        form = QFormLayout(d)
        e = QLineEdit(nome)
        c = QComboBox()
        c.addItems(USOS)
        c.setCurrentText(uso)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(d.accept)
        botoes.rejected.connect(d.reject)
        form.addRow("Nome", e)
        form.addRow("Uso", c)
        form.addRow(botoes)
        return (e.text().strip(), c.currentText()) if d.exec() else None

    def perguntar_distancia(self, medida):
        v, ok = QInputDialog.getDouble(
            self, "Calibrar", f"Distância medida: {medida:.4f} m.\nDistância REAL entre os pontos (m):",
            round(medida, 4), 0.001, 1e6, 4)
        return v if ok else None

    # ------------------------------------------------------------ pavimentos e fundos -------------------------
    def criar_pavimento(self, nome, cota) -> bool:
        novo = []
        ok = self.aplicar("Novo pavimento", lambda p: novo.append(op.novo_pavimento(p, nome, cota)))
        if ok:
            self.ativar_pavimento(novo[0].id)
        return ok

    def dialogo_pavimento(self):
        ultimo = self.doc.projeto.pavimentos[-1]
        nome, ok = QInputDialog.getText(self, "Novo pavimento", "Nome:", text="Pavimento superior")
        if not ok:
            return
        cota, ok = QInputDialog.getDouble(self, "Novo pavimento", "Cota do piso (m):",
                                          ultimo.cota + ultimo.pe_direito + 0.12, -100, 500, 2)
        if ok:
            self.criar_pavimento(nome, cota)

    def excluir_pavimento_ativo(self):
        p = self.doc.projeto
        v = p.pavimento(p.pavimento_ativo)
        if QMessageBox.question(self, "Excluir pavimento",
                                f"Excluir «{v.nome}» e tudo o que está nele? (Dá para desfazer.)") == QMessageBox.Yes:
            self.aplicar("Excluir pavimento", lambda pj: op.excluir_pavimento(pj, v.id))
            self.vista.selecionar([])

    def importar_fundo(self, caminho, **opcoes) -> bool:
        self.pranchas.voltar_a_planta()
        pav = self.doc.projeto.pavimento_ativo
        novo = []
        try:
            self.doc.executar("Importar fundo", lambda p: novo.append(fundos.importar(p, caminho, pav, **opcoes)))
        except (fundos.ErroFundo, op.ErroOperacao) as e:
            self.mostrar_erro(str(e))
            return False
        self.vista.enquadrar()
        f = novo[0]
        self.mensagem.setText(
            f"Fundo «{f.nome}» importado" + (f" em {f.unidade}" if f.unidade else "")
            + ". Confira uma medida conhecida com «Calibrar» e depois trave o fundo.")
        return True

    def dialogo_fundo(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Importar fundo", "",
                                                 "DXF e imagens (*.dxf *.png *.jpg *.jpeg *.bmp)")
        if not caminho:
            return
        opcoes = {}
        if caminho.lower().endswith(".dxf"):
            itens = ["Automática (do arquivo ou pelo tamanho)"] + list(fundos.UNIDADES)
            u, ok = QInputDialog.getItem(self, "Unidade do DXF", "Unidade do desenho:", itens, 0, False)
            if not ok:
                return
            opcoes["unidade"] = u if u in fundos.UNIDADES else None
        else:
            largura, ok = QInputDialog.getDouble(self, "Imagem", "Largura estimada da imagem (m):", 20.0, 0.1,
                                                 5000, 2)
            if not ok:
                return
            opcoes["largura_m"] = largura
        self.importar_fundo(caminho, **opcoes)

    def travar_fundo(self, fundo_id, travado):
        self.aplicar("Travar fundo", lambda p: setattr(p.fundo(fundo_id), "travado", bool(travado)))

    def editar_catalogo(self):
        destino = self.pasta_dados / "catalogo.json"
        if not destino.exists():
            shutil.copyfile(FABRICA, destino)
        QMessageBox.information(
            self, "Catálogo", f"Catálogo editável:\n{destino}\n\nEdite com um editor de texto e reinicie o "
            "programa. Se houver erro, o programa avisa e usa o catálogo de fábrica. Para voltar ao de fábrica, "
            "apague o arquivo. Itens e opções novos de uma atualização aparecem mesmo com o seu arquivo.")
        if hasattr(os, "startfile"):
            os.startfile(self.pasta_dados)

    # ------------------------------------------------------------ arquivos ------------------------------------
    def _trocar_documento(self, projeto, caminho=None, modificado=False):
        self.doc = Documento(projeto)
        self.doc.caminho = caminho
        if modificado:
            self.doc.marcar_modificado()
        self.doc.ouvintes.append(self.atualizar_tudo)
        self.recuperacao.limpar()
        self._revisao_recuperada = None
        self.vista.selecao = []
        self.prancha_ativa = self.vista_aberta = None
        self.vistas_abertas = []
        self.vista.selecionar_ferramenta()
        self.atualizar_tudo()
        self.vista.enquadrar()

    def novo(self):
        if self.confirmar_descarte():
            self._trocar_documento(Projeto.novo())

    def novo_de_modelo(self):
        modelos = ebim.listar_modelos(self.pasta_modelos)
        if not modelos:
            QMessageBox.information(self, "Modelos", "Ainda não há modelos. Monte um projeto e use «Virar modelo».")
            return
        nome, ok = QInputDialog.getItem(self, "Novo a partir de modelo", "Modelo:", [n for n, _ in modelos], 0, False)
        if ok and self.confirmar_descarte():
            try:
                projeto = ebim.de_modelo(dict(modelos)[nome])
                marcados = self._migrar(projeto)
                self._trocar_documento(projeto, modificado=True)
                self._avisar_marcados(marcados)
            except ebim.ErroArquivo as e:
                self.mostrar_erro(str(e))

    def salvar_como_modelo(self):
        nome, ok = QInputDialog.getText(self, "Salvar como modelo", "Nome do modelo:")
        if ok:
            try:
                ebim.salvar_modelo(self.doc.projeto, nome, self.pasta_modelos)
                self.mensagem.setText(f"Modelo «{nome.strip()}» salvo.")
            except ebim.ErroArquivo as e:
                self.mostrar_erro(str(e))

    def abrir_arquivo(self, caminho) -> bool:
        try:
            projeto = ebim.abrir(caminho)
            for f in projeto.fundos:                      # DXF danificado é recusado antes de trocar
                if f.tipo == "dxf":
                    fundos.dxf_do(projeto, f)
        except (ebim.ErroArquivo, fundos.ErroFundo) as e:
            self.mostrar_erro(str(e))
            return False
        marcados = self._migrar(projeto)
        self._trocar_documento(projeto, Path(caminho))
        self._avisar_marcados(marcados)
        return True

    def _migrar(self, projeto) -> int:
        """Projeto de versão anterior: dá circuito aos eletrodutos que levam um só, sem mudar o desenho."""
        try:
            return migracao.migrar(projeto, self.catalogo)
        except ErroCalculo as e:
            self.mostrar_erro(f"Não foi possível classificar os eletrodutos antigos: {e}")
            return 0

    def _avisar_marcados(self, marcados: int):
        if marcados:
            self.mensagem.setText(f"Projeto de versão anterior: {marcados} trecho(s) de eletroduto ficaram marcados "
                                  "(mais de um circuito ou nenhum). Veja Avisos; «Lançar automático» refaz.")

    def dialogo_abrir(self):
        caminho, _ = QFileDialog.getOpenFileName(self, "Abrir projeto", str(self.pasta_de_trabalho()), FILTRO)
        if caminho and self.confirmar_descarte():
            self.abrir_arquivo(caminho)

    def salvar_em(self, caminho) -> bool:
        try:
            ebim.salvar(self.doc.projeto, caminho)
        except ebim.ErroArquivo as e:
            self.mostrar_erro(str(e))
            return False
        self.doc.caminho = Path(caminho)
        self.doc.marcar_salvo()
        self.recuperacao.limpar()
        self.atualizar_tudo()
        self.mensagem.setText(f"Salvo em {caminho}")
        return True

    def salvar(self) -> bool:
        self.guardar_digitado()
        return self.salvar_em(self.doc.caminho) if self.doc.caminho else self.salvar_como()

    def pasta_de_trabalho(self) -> Path:
        """Pasta sugerida nas janelas de arquivo: a do projeto aberto ou Documentos. Nunca a do programa."""
        if self.doc.caminho:
            return Path(self.doc.caminho).parent
        return Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation) or Path.home())

    def salvar_como(self) -> bool:
        self.guardar_digitado()
        sugestao = str(self.doc.caminho or self.pasta_de_trabalho() / f"{self.doc.projeto.nome}.ebim")
        caminho, _ = QFileDialog.getSaveFileName(self, "Salvar projeto", sugestao, FILTRO)
        if not caminho:
            return False
        if not caminho.lower().endswith(".ebim"):
            caminho += ".ebim"
        return self.salvar_em(caminho)

    # ------------------------------------------------------------ recuperação ---------------------------------
    def salvar_recuperacao(self):
        marca = (id(self.doc), self.doc.revisao)
        if not self.doc.modificado or marca == self._revisao_recuperada:
            return
        try:
            self.recuperacao.gravar(self.doc.projeto, self.doc.caminho)
            self._revisao_recuperada = marca
        except (ebim.ErroArquivo, OSError) as e:
            self.mensagem.setText(f"Salvamento automático falhou: {e}")

    def recuperar(self, item) -> bool:
        try:
            projeto = ebim.abrir(item.arquivo)
        except ebim.ErroArquivo as e:
            self.mostrar_erro(str(e))
            return False
        marcados = self._migrar(projeto)
        self._trocar_documento(projeto, Path(item.origem) if item.origem else None, modificado=True)
        self._avisar_marcados(marcados)
        self.salvar_recuperacao()                          # só apaga a cópia antiga depois de ter a nova
        self.recuperacao.remover(item)
        return True

    def oferecer_recuperacao(self):
        for item in self.recuperacao.pendentes():
            quando = datetime.datetime.fromtimestamp(item.quando).strftime("%d/%m/%Y %H:%M")
            r = QMessageBox.question(
                self, "Recuperar trabalho",
                f"O programa foi fechado sem salvar em {quando}\n{item.origem or '(projeto ainda sem arquivo)'}\n\n"
                "Recuperar? («Descartar» apaga a cópia; «Cancelar» guarda para depois.)",
                QMessageBox.Yes | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Yes)
            if r == QMessageBox.Yes:
                self.recuperar(item)
                return
            if r == QMessageBox.Discard:
                self.recuperacao.remover(item)

    # ------------------------------------------------------------ encerramento --------------------------------
    def fechar_sessao(self):
        self.temporizador.stop()
        self.recuperacao.encerrar()

    def closeEvent(self, ev):
        if not self.confirmar_descarte():
            ev.ignore()
            return
        self.config.setValue("geometria", self.saveGeometry())
        self.config.setValue("estado", self.saveState())
        self.config.setValue("assistente", "0" if self.doca_assistente.isHidden() else "1")
        self.fechar_sessao()
        ev.accept()
