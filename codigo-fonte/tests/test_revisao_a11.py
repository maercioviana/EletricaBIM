# SPDX-License-Identifier: GPL-3.0-or-later
"""Achados da revisão final da 0.2.0a11."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest

from eletricabim.calculo import fiacao
from eletricabim.desenho import folha as fl
from eletricabim.desenho import planta
from eletricabim.desenho.primitivas import Grupo
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra, vista_de
from test_carimbo import medir
from test_interface import comando, janela, sala                               # noqa: F401 (fixture)


def pronto(qapp):
    qapp.processEvents()
    qapp.processEvents()


def casa(projeto, catalogo):
    obra = Obra(projeto, catalogo)
    obra.sala(0, 0, 6, 4)
    obra.quadro(0.2, 2.0)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    chave = obra.lancar("interruptor", 5.8, 2.0)
    obra.lancar("tomada", 3.0, 0.1, "C2")
    obra.comando(luz, chave)
    ed.lancar_automatico(obra.p, obra.cat)
    return obra


def contar(monkeypatch, modulo, nome):
    chamadas = []
    original = getattr(modulo, nome)
    monkeypatch.setattr(modulo, nome, lambda *a, **k: chamadas.append(1) or original(*a, **k))
    return chamadas


# -- 1: o editor não pode levar segundos por ação --
def duas_janelas(obra):
    folha = pr.nova_prancha(obra.p)
    pr.janela_de_planta(obra.p, folha.id, obra.pav, "eletrica", (15, 15, 200, 200))
    pr.janela_de_planta(obra.p, folha.id, obra.pav, "arquitetura", (230, 15, 150, 120))
    return folha


def test_medir_o_que_cabe_nao_calcula_a_fiacao(projeto, catalogo, monkeypatch):
    obra = casa(projeto, catalogo)
    folha = duas_janelas(obra)
    calculos = contar(monkeypatch, fiacao, "calcular_fiacao")
    fl.compor(obra.p, obra.cat, folha.id, medir)
    assert len(calculos) == 1                      # só a janela que desenha a notação dos condutores


def test_cada_janela_monta_a_planta_poucas_vezes(projeto, catalogo, monkeypatch):
    obra = casa(projeto, catalogo)
    folha = duas_janelas(obra)
    cenas = contar(monkeypatch, planta, "cena")
    resultado = fl.compor(obra.p, obra.cat, folha.id, medir)
    assert len(cenas) <= 2 * 6                     # a busca da escala e a planta desenhada
    assert sorted(resultado.escalas) == sorted(j.id for j in obra.p.janelas)
    for j in obra.p.janelas:
        assert resultado.escalas[j.id] == fl.escala_da_janela(obra.p, obra.cat, j)


@pytest.mark.parametrize("largura, altura", [(400, 267), (200, 200), (120, 90), (60, 45), (20, 20)])
def test_a_busca_da_escala_acha_a_mesma_que_a_lista_inteira(projeto, catalogo, largura, altura):
    obra = casa(projeto, catalogo)
    folha = pr.nova_prancha(obra.p)
    j = pr.janela_de_planta(obra.p, folha.id, obra.pav, "eletrica", (10, 10, largura, altura))
    cabem = [n for n in pr.ESCALAS if fl._cabe(j, n, fl.extensao(obra.p, obra.cat, j, n))]
    assert fl.escala_da_janela(obra.p, obra.cat, j) == (cabem[0] if cabem else pr.ESCALAS[-1])


def test_selecionar_uma_janela_nao_refaz_a_planta(janela, qapp, monkeypatch):     # noqa: F811
    sala(janela)
    janela.pranchas.nova()
    um = janela.pranchas.nova_janela()
    janela.pranchas.nova_janela()
    janela.vista_prancha.grab()
    cenas = contar(monkeypatch, planta, "cena")
    janela.vista_prancha.selecionar(um)
    janela.vista_prancha.selecionar("")
    janela.vista_prancha.grab()
    assert cenas == []


# -- 2: renomear camada não pode esvaziar a prancha --
def itens_da_planta(obra, folha):
    (grupo,) = [i for i in fl.compor(obra.p, obra.cat, folha.id, medir).itens if isinstance(i, Grupo)]
    return len(grupo.itens)


@pytest.mark.parametrize("camada", ["Elétrica", "Paredes", "Eletrodutos", "Esquadrias"])
def test_renomear_camada_de_fabrica_mantem_o_conteudo_da_janela(projeto, catalogo, camada):
    obra = casa(projeto, catalogo)
    op.nova_abertura(obra.p, obra.p.paredes[0].id, "porta", 2.0, 0.8, 2.1, 0.0)
    folha = pr.nova_prancha(obra.p)
    pr.janela_de_planta(obra.p, folha.id, obra.pav, "eletrica", (15, 15, 200, 200))
    antes = itens_da_planta(obra, folha)
    op.renomear_camada(obra.p, camada, "Outro nome")
    assert itens_da_planta(obra, folha) == antes
    op.renomear_camada(obra.p, "Outro nome", "Mais outro")
    assert itens_da_planta(obra, folha) == antes
    pr.janela_de_planta(obra.p, folha.id, obra.pav, "eletrica", (230, 15, 150, 120))      # janela criada depois
    assert "Mais outro" in vistas.camadas(obra.p, vista_de(obra.p, obra.p.janelas[-1]))


def test_renomear_camada_leva_junto_o_ajuste_da_janela(projeto, catalogo, tmp_path):
    from eletricabim.arquivos import ebim
    from eletricabim.modelo.projeto import Camada
    obra = casa(projeto, catalogo)
    obra.p.camadas.append(Camada("Notas"))
    folha = pr.nova_prancha(obra.p)
    j = pr.janela_de_planta(obra.p, folha.id, obra.pav, "eletrica")
    vistas.alterar(obra.p, j.vista, camadas={"Notas": True, "Eletrodutos": False})
    op.renomear_camada(obra.p, "Notas", "Anotações")
    op.renomear_camada(obra.p, "Eletrodutos", "Dutos")
    v = vista_de(obra.p, j)
    assert v.camadas == {"Anotações": True, "Dutos": False}
    assert "Anotações" in vistas.camadas(obra.p, v) and "Dutos" not in vistas.camadas(obra.p, v)
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert vistas.camadas(lido, vista_de(lido, lido.janelas[0])) == vistas.camadas(obra.p, v)


def test_renomear_a_camada_fundo_nao_a_liga_nas_janelas(projeto, catalogo):
    folha = pr.nova_prancha(projeto)
    j = pr.janela_de_planta(projeto, folha.id, projeto.pavimentos[0].id, "tudo")
    op.renomear_camada(projeto, "Fundo", "Base")
    v = vista_de(projeto, j)
    assert "Base" not in vistas.camadas(projeto, v)
    v.fundo = True
    assert "Base" in vistas.camadas(projeto, v)


# -- 3: texto digitado no painel e não confirmado não pode se perder --
def escrever(janela, qapp, chave, texto):                                         # noqa: F811
    campo = janela.painel_prancha.campos[chave]
    campo.setFocus()
    campo.selectAll()
    QTest.keyClicks(campo, texto)


def preparar(janela, qapp):                                                       # noqa: F811
    sala(janela)
    ident = janela.pranchas.nova()
    k = janela.pranchas.nova_janela()
    pronto(qapp)
    return ident, k


def test_trocar_de_aba_guarda_o_titulo_digitado(janela, qapp):                    # noqa: F811
    _, k = preparar(janela, qapp)
    escrever(janela, qapp, "x", "33")
    janela.abas_vista.setCurrentIndex(0)
    pronto(qapp)
    assert janela.prancha_ativa is None
    assert pr.janela(janela.doc.projeto, k).x == 33


def test_trocar_para_outra_prancha_guarda_o_titulo_na_janela_certa(janela, qapp):  # noqa: F811
    primeira, k = preparar(janela, qapp)
    outra = janela.pranchas.nova()
    janela.pranchas.ativar(primeira)
    janela.vista_prancha.selecionar(k)
    escrever(janela, qapp, "x", "44")
    janela.abas_vista.setCurrentIndex(2)
    pronto(qapp)
    assert janela.prancha_ativa == outra
    assert pr.janela(janela.doc.projeto, k).x == 44
    assert [pr.prancha(janela.doc.projeto, x).nome for x in (primeira, outra)] == ["Prancha 01", "Prancha 02"]


def test_salvar_guarda_o_nome_digitado(janela, qapp, tmp_path):                   # noqa: F811
    from eletricabim.arquivos import ebim
    ident, _ = preparar(janela, qapp)
    janela.vista_prancha.selecionar("")
    escrever(janela, qapp, "nome", "Planta final")
    janela.doc.caminho = tmp_path / "a.ebim"
    janela.executar_comando("salvar")
    assert ebim.abrir(tmp_path / "a.ebim").pranchas[0].nome == "Planta final"


def test_exportar_usa_o_conteudo_digitado(janela, qapp, tmp_path):                # noqa: F811
    preparar(janela, qapp)
    janela.vista_prancha.selecionar("")
    escrever(janela, qapp, "conteudo", "Detalhe digitado agora")
    janela.perguntar_salvar = lambda *a: str(tmp_path / "a.pdf")
    janela.perguntar_confirmacao = lambda *a: True
    assert janela.pranchas.exportar("atual")
    d = QPdfDocument(None)
    d.load(str(tmp_path / "a.pdf"))
    assert "Detalhe digitado agora" in d.getAllText(0).text()


@pytest.mark.parametrize("acao", ["duplicar", "nova", "editar_carimbo"])
def test_outras_acoes_tambem_guardam_o_digitado(janela, qapp, acao):              # noqa: F811
    ident, _ = preparar(janela, qapp)
    janela.vista_prancha.selecionar("")
    escrever(janela, qapp, "nome", "Guardado")
    janela.executar_dialogo = lambda d: False
    getattr(janela.pranchas, acao)()
    assert pr.prancha(janela.doc.projeto, ident).nome == "Guardado"


def test_fechar_o_programa_considera_o_que_foi_digitado(janela, qapp):            # noqa: F811
    preparar(janela, qapp)
    janela.doc.marcar_salvo()
    janela.vista_prancha.selecionar("")
    escrever(janela, qapp, "nome", "Mudou")
    del janela.confirmar_descarte                       # o de verdade
    perguntas = []
    from PySide6.QtWidgets import QMessageBox
    original = QMessageBox.question
    QMessageBox.question = lambda *a: perguntas.append(1) or QMessageBox.Cancel
    try:
        assert janela.confirmar_descarte() is False
    finally:
        QMessageBox.question = original
        janela.confirmar_descarte = lambda: True
    assert perguntas and janela.doc.projeto.pranchas[0].nome == "Mudou"


# -- 4: na folha personalizada, largura e altura do painel são as da folha --
def digitar(janela, chave, texto):                                                # noqa: F811
    campo = janela.painel_prancha.campos[chave]
    campo.setText(texto)
    campo.editingFinished.emit()


def mostrados(janela):                                                            # noqa: F811
    return tuple(float(janela.painel_prancha.campos[c].text()) for c in ("largura", "altura"))


def test_largura_e_altura_mostradas_sao_as_da_folha(janela, qapp):                # noqa: F811
    ident = janela.pranchas.nova()
    pronto(qapp)
    janela.doc.executar("p", lambda p: pr.alterar(p, ident, formato=pr.PERSONALIZADO))
    folha = lambda: pr.prancha(janela.doc.projeto, ident)                          # noqa: E731
    assert mostrados(janela) == pr.tamanho(folha()) == (700, 500)
    digitar(janela, "largura", "600")
    assert pr.tamanho(folha()) == (600, 500) == mostrados(janela) and folha().paisagem
    digitar(janela, "altura", "900")
    assert pr.tamanho(folha()) == (600, 900) == mostrados(janela) and not folha().paisagem
    digitar(janela, "largura", "900")                                              # quadrada
    assert pr.tamanho(folha()) == (900, 900)
    digitar(janela, "altura", "300")
    assert pr.tamanho(folha()) == (900, 300) == mostrados(janela)
