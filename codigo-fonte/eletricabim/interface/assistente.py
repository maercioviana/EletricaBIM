# SPDX-License-Identifier: GPL-3.0-or-later
"""Assistente: janela flutuante que conduz o projeto elétrico passo a passo, do arquivo novo à emissão.

Cada passo sabe de quais depende e olha o projeto para saber se já foi feito. O que não deixa marca no projeto
(conferir um quadro, emitir) conta como feito quando a pessoa o abre por aqui ou marca."""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QGridLayout, QLabel, QListWidget, QListWidgetItem, QProgressBar, QPushButton,
                               QVBoxLayout, QWidget)

from ..calculo import caminho
from ..calculo.circuitos import ErroCalculo
from ..calculo.do_projeto import calcular_projeto
from ..modelo import eletrico as el
from ..modelo import geometria as geo


@dataclass(frozen=True)
class Passo:
    id: str
    titulo: str
    texto: str
    antes: tuple                  # ids dos antecessores
    botao: str
    acao: object                  # fn(janela)
    feito: object = None          # fn(janela) -> bool; None: só marcando
    aba: str = ""                 # onde o comando fica na faixa


def _categoria(j, *tipos) -> bool:
    return any(e.tipo in tipos for e in j.doc.projeto.elementos)


def _ambientes_prontos(j) -> bool:
    p = j.doc.projeto
    salas = [s for v in p.pavimentos for s in geo.ambientes(p.paredes_do(v.id), [m for m in p.ambientes if m.pav == v.id])]
    return bool(salas) and all(s.marca for s in salas)


def _circuitos_prontos(j) -> bool:
    p = j.doc.projeto
    cargas = [e for e in p.elementos if el.tem_carga(j.catalogo, e)]
    return bool(p.circuitos and cargas) and all(str(e.params.get("circuito", "")).strip() for e in cargas)


def _comandos_prontos(j) -> bool:
    p = j.doc.projeto
    ligados = {i for c in p.comandos for i in c.interruptores}
    chaves = [e for e in p.elementos if el.comanda(j.catalogo, e)]
    return bool(chaves) and all(e.id in ligados for e in chaves)


def _caminho_completo(j) -> bool:
    achados = caminho.verificar(j.doc.projeto, j.catalogo)
    return bool(achados) and all(r.ok for r in achados)


def _calculo_sem_erro(j) -> bool:
    if not _circuitos_prontos(j):
        return False
    try:
        return not any(a.gravidade == "erro" for a in calcular_projeto(j.doc.projeto, j.catalogo).avisos)
    except ErroCalculo:
        return False


_LUZES = ("luz_teto", "plafon_quadrado", "arandela", "ventilador_teto")
_TOMADAS = ("tomada", "tomada_media", "tomada_alta", "ponto_forca")
_comando = lambda nome: (lambda j: j.executar_comando(nome))                                  # noqa: E731
_vista = lambda nome: (lambda j: j.acoes[nome].trigger())                                     # noqa: E731

PASSOS = (
    Passo("arquivo", "Criar e salvar o projeto", "Salve logo no começo: o programa passa a guardar cópias de segurança e as "
          "exportações já sugerem a pasta certa.", (), "Salvar projeto", lambda j: j.salvar(),
          lambda j: j.doc.caminho is not None, "Início"),
    Passo("base", "Trazer a arquitetura", "Receba do ArchBIM, importe um IFC (as paredes entram prontas) ou use um DWG, DXF, "
          "PDF ou imagem como fundo para desenhar por cima. Sem arquivo, vá direto às paredes.", ("arquivo",),
          "Importar arquivo", lambda j: j.troca.importar(), lambda j: bool(j.doc.projeto.fundos or j.doc.projeto.paredes),
          "Importar/Exportar"),
    Passo("escala", "Conferir a escala do fundo", "Clique dois pontos de medida conhecida, digite a medida real e depois trave o "
          "fundo nas Propriedades. Todo comprimento de cabo depende disto. Sem fundo, o passo não se aplica.", ("base",),
          "Calibrar fundo", _comando("calibrar"),
          lambda j: bool(j.doc.projeto.fundos or j.doc.projeto.paredes) and all(f.travado for f in j.doc.projeto.fundos),
          "Arquitetura"),
    Passo("paredes", "Desenhar as paredes", "Clique canto a canto, ou digite as medidas. Feche os cômodos: é o contorno fechado "
          "que o programa reconhece como ambiente.", ("escala",), "Desenhar paredes", _comando("parede"),
          lambda j: len(j.doc.projeto.paredes) >= 3, "Arquitetura"),
    Passo("esquadrias", "Colocar portas e janelas", "A porta define de que lado fica o interruptor, e os vãos impedem que uma "
          "tomada caia no meio de uma janela.", ("paredes",), "Colocar porta", _comando("porta"),
          lambda j: bool(j.doc.projeto.aberturas), "Arquitetura"),
    Passo("ambientes", "Nomear os ambientes", "Clique dentro de cada cômodo e diga o nome e o uso. O uso (cozinha, banheiro, "
          "externo) muda as exigências de tomadas e de proteção DR.", ("paredes",), "Nomear ambiente", _comando("ambiente"),
          _ambientes_prontos, "Arquitetura"),
    Passo("quadro", "Posicionar o quadro", "Perto do centro das cargas, em lugar de acesso fácil e seco. Dele saem todos os "
          "circuitos.", ("ambientes",), "Lançar quadro", lambda j: j.lancar("quadro"), lambda j: _categoria(j, "quadro"),
          "Elétrica"),
    Passo("entrada", "Posicionar o padrão de entrada", "Padrão ou caixa de medição, com as fases, a tensão, o disjuntor e o "
          "condutor da concessionária. O cálculo confere estes dados com o quadro e dimensiona o alimentador.", ("quadro",),
          "Lançar padrão", lambda j: j.lancar("padrao_entrada"), lambda j: _categoria(j, "padrao_entrada", "medidor"),
          "Elétrica"),
    Passo("luzes", "Lançar a iluminação", "Ao menos um ponto de luz no teto de cada cômodo, com a potência prevista nas "
          "Propriedades.", ("ambientes",), "Lançar ponto de luz", lambda j: j.lancar("luz_teto"),
          lambda j: _categoria(j, *_LUZES), "Elétrica"),
    Passo("chaves", "Lançar os interruptores", "Junto à porta, do lado da fechadura.", ("luzes", "esquadrias"),
          "Lançar interruptor", lambda j: j.lancar("interruptor"),
          lambda j: any(el.comanda(j.catalogo, e) for e in j.doc.projeto.elementos), "Elétrica"),
    Passo("tomadas", "Lançar as tomadas", "Uso geral ao longo das paredes e pontos próprios para chuveiro, forno, "
          "ar-condicionado e outros aparelhos fixos.", ("ambientes",), "Lançar tomada", lambda j: j.lancar("tomada"),
          lambda j: _categoria(j, *_TOMADAS), "Elétrica"),
    Passo("circuitos", "Dividir em circuitos", "O automático separa iluminação, tomadas e aparelhos e os liga ao quadro. "
          "Depois, ajuste no painel o que quiser.", ("quadro", "luzes", "tomadas"), "Auto-circuitar",
          lambda j: (j.mostrar_circuitos(), j.circuitos.auto()), _circuitos_prontos, "Circuitos"),
    Passo("comandos", "Ligar interruptores às luzes", "Clique nas luzes e por fim no interruptor, e escolha o tipo dele. "
          "Sem isto, o retorno não entra na fiação.", ("chaves", "luzes"), "Ligar interruptor", _comando("ligarinterruptor"),
          _comandos_prontos, "Eletrodutos"),
    Passo("eletrodutos", "Lançar os eletrodutos", "O automático traça os percursos, cria as caixas que faltam e calcula a "
          "fiação de cada trecho.", ("circuitos", "comandos"), "Lançar automático", _comando("lancareletrodutos"),
          lambda j: bool(j.doc.projeto.eletrodutos), "Eletrodutos"),
    Passo("caminho", "Verificar o caminho", "Confere se cada tomada chega ao quadro e se cada luz fecha o circuito com o "
          "interruptor energizado, e sugere o que ligar.", ("eletrodutos",), "Verificar caminho", _comando("verificarcaminho"),
          _caminho_completo, "Eletrodutos"),
    Passo("calculo", "Dimensionar e testar", "Confere condutores, disjuntores, DR, queda de tensão e continuidade. O passo fecha "
          "quando não resta nenhum erro; os avisos ficam para a sua análise.", ("eletrodutos",), "Testar todos",
          lambda j: (j.mostrar_circuitos(), j.circuitos.testar_todos(), j.mostrar_avisos()), _calculo_sem_erro, "Circuitos"),
    Passo("cargas", "Conferir quadro de cargas e unifilar", "Veja a demanda, o equilíbrio das fases e o diagrama antes de "
          "documentar.", ("calculo",), "Abrir quadro de cargas", lambda j: (j.mostrar_circuitos(), j.circuitos.documentos()),
          aba="Circuitos"),
    Passo("materiais", "Levantar materiais", "Peças dos pontos, cabos, eletrodutos e proteções, com os preços do seu "
          "cadastro.", ("calculo",), "Abrir lista de materiais", lambda j: j.mostrar_materiais(), aba="Materiais"),
    Passo("vistas", "Criar as vistas", "Planta, isométrico ou perspectiva. No 3D, o comando Orbitar gira o modelo.",
          ("calculo",), "Novo isométrico", _vista("nova_isometrica"), lambda j: bool(j.doc.projeto.vistas), "Vistas"),
    Passo("pranchas", "Montar as pranchas", "Crie a folha, insira as vistas e preencha o carimbo.", ("vistas", "cargas"),
          "Nova prancha", _vista("nova_prancha"), lambda j: bool(j.doc.projeto.janelas), "Pranchas"),
    Passo("compatibilizar", "Compatibilizar com as outras disciplinas", "Envie o modelo ao ClashBIM, trate as interferências e "
          "devolva a elétrica ao ArchBIM.", ("eletrodutos",), "Enviar ao ClashBIM", lambda j: j.troca.abrir_menu("ClashBIM"),
          aba="Importar/Exportar"),
    Passo("emitir", "Emitir o projeto", "Exporte as pranchas em PDF e, para outros projetistas, IFC ou DWG. O cálculo é um "
          "apoio: a conferência e a responsabilidade são do profissional.", ("pranchas", "materiais"), "Exportar",
          lambda j: j.troca.exportar(), aba="Importar/Exportar"),
)
POR_ID = {x.id: x for x in PASSOS}


def depois_de(ident: str) -> list:
    """Os sucessores diretos."""
    return [x.id for x in PASSOS if ident in x.antes]


class PainelAssistente(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.marcados: dict = {}               # id -> True, dos passos que o projeto não mostra; vale nesta sessão
        self._projeto = None
        self.feitos: set = set()
        self.atual = PASSOS[0].id
        v = QVBoxLayout(self)
        self.progresso = QProgressBar(maximum=len(PASSOS), format="%v de %m passos")
        v.addWidget(self.progresso)
        self.lista = QListWidget()
        self.lista.setAccessibleName("Passos do projeto")
        for k, x in enumerate(PASSOS, 1):
            self.lista.addItem(QListWidgetItem(f"{k}. {x.titulo}"))
        self.lista.currentRowChanged.connect(lambda k: k >= 0 and self.ir_para(PASSOS[k].id))
        v.addWidget(self.lista, 1)
        self.titulo, self.texto, self.antes, self.depois, self.onde = (QLabel(wordWrap=True) for _ in range(5))
        self.titulo.setStyleSheet("font-weight:600;font-size:14px")
        self.titulo.setTextInteractionFlags(Qt.TextSelectableByMouse)
        for r in (self.antes, self.depois):
            r.setTextFormat(Qt.RichText)
            r.linkActivated.connect(self.ir_para)
        for r in (self.titulo, self.texto, self.antes, self.depois, self.onde):
            v.addWidget(r)
        self.marca = QCheckBox("Já fiz este passo")
        self.marca.clicked.connect(self._marcar)
        v.addWidget(self.marca)
        botoes = QGridLayout()
        self.fazer = QPushButton()
        self.fazer.setStyleSheet("QPushButton{background:#0f766e;color:white;padding:6px;font-weight:600}"
                                 "QPushButton:hover{background:#115e59}")
        self.fazer.clicked.connect(self.executar)
        self.voltar, self.seguir = QPushButton("Anterior"), QPushButton("Próximo")
        self.voltar.clicked.connect(lambda: self._andar(-1))
        self.seguir.clicked.connect(lambda: self._andar(1))
        botoes.addWidget(self.fazer, 0, 0, 1, 2)
        botoes.addWidget(self.voltar, 1, 0)
        botoes.addWidget(self.seguir, 1, 1)
        v.addLayout(botoes)
        self._espera = QTimer(self, singleShot=True, interval=300)       # um lançamento muda o projeto várias vezes
        self._espera.timeout.connect(self.atualizar)

    def agendar(self):
        if self.isVisible():
            self._espera.start()

    def proximo_a_fazer(self) -> str:
        """O primeiro pendente com os antecessores feitos."""
        return next((x.id for x in PASSOS if x.id not in self.feitos and set(x.antes) <= self.feitos), PASSOS[-1].id)

    def atualizar(self):
        j = self.janela
        novo = self._projeto is not j.doc
        if novo:
            self._projeto, self.marcados = j.doc, {}
        era_feito = self.atual in self.feitos
        self.feitos = {x.id for x in PASSOS if (x.feito(j) if x.feito else x.id in self.marcados)}
        if novo or (not era_feito and self.atual in self.feitos):       # terminou este: segue sozinho
            self.atual = self.proximo_a_fazer()
        self._mostrar()

    def ir_para(self, ident: str):
        self.atual = ident
        self._mostrar()

    def _andar(self, passo: int):
        k = [x.id for x in PASSOS].index(self.atual) + passo
        self.ir_para(PASSOS[min(max(k, 0), len(PASSOS) - 1)].id)

    def _marcar(self, sim: bool):
        self.marcados.pop(self.atual, None)
        if sim:
            self.marcados[self.atual] = True
        self.atualizar()

    def executar(self):
        self.fazer_passo(self.atual)

    def fazer_passo(self, ident: str):
        x = POR_ID[ident]
        x.acao(self.janela)
        if x.feito is None:
            self.marcados[x.id] = True
        self.agendar()

    def _ligados(self, ids) -> str:
        return "; ".join(f"<a href='{i}'>{POR_ID[i].titulo}</a>" + (" ✓" if i in self.feitos else " (falta)") for i in ids)

    def _mostrar(self):
        x, proximo = POR_ID[self.atual], self.proximo_a_fazer()
        self.progresso.setValue(len(self.feitos))
        for k, y in enumerate(PASSOS):
            sinal = "✓" if y.id in self.feitos else "▶" if y.id == proximo else "•"
            item = self.lista.item(k)
            item.setText(f"{sinal}  {k + 1}. {y.titulo}")
            item.setForeground(Qt.darkGreen if y.id in self.feitos else
                               self.palette().text() if set(y.antes) <= self.feitos else Qt.gray)
        k = PASSOS.index(x)
        self.lista.blockSignals(True)
        self.lista.setCurrentRow(k)
        self.lista.blockSignals(False)
        self.titulo.setText(f"{k + 1}. {x.titulo}")
        self.texto.setText(x.texto)
        self.antes.setText("<b>Antes deste:</b> " + (self._ligados(x.antes) or "nada, é o primeiro"))
        self.depois.setText("<b>Depois deste:</b> " + (self._ligados(depois_de(x.id)) or "nada, é o último desta linha"))
        self.onde.setText(f"Na faixa: aba {x.aba}" if x.aba else "")
        self.fazer.setText(x.botao)
        self.marca.setVisible(x.feito is None)
        self.marca.setChecked(x.id in self.marcados)
        self.voltar.setEnabled(k > 0)
        self.seguir.setEnabled(k < len(PASSOS) - 1)
