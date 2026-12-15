# SPDX-License-Identifier: GPL-3.0-or-later
"""Tela de desenho da arquitetura: barra de opções, comprimento digitado, retângulo, eixos e propriedades."""
import math

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from eletricabim.interface import barra_opcoes, ferramentas_parede
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from test_interface import clicar, comando, janela, pixel                       # noqa: F401 (fixture)


def paredes(j):
    return [((round(w.x1, 4), round(w.y1, 4)), (round(w.x2, 4), round(w.y2, 4))) for w in j.doc.projeto.paredes]


def areas(j):
    p = j.doc.projeto
    return sorted(round(s.area, 2) for s in geo.ambientes(p.paredes_do(p.pavimento_ativo), []))


def mouse(j, x, y):
    QTest.mouseMove(j.vista, pixel(j, x + 0.4, y + 0.4))       # o Qt ignora um movimento para o mesmo lugar
    QTest.mouseMove(j.vista, pixel(j, x, y))


def desenhar(j, *textos):
    comando(j, "parede")
    for t in textos:
        comando(j, t)


def test_comprimento_digitado_na_direcao_do_mouse(janela):
    desenhar(janela, "1;1")
    mouse(janela, 3.0, 1.0)
    comando(janela, "3,5")
    assert paredes(janela) == [((1, 1), (4.5, 1))]
    mouse(janela, 4.5, 3.0)
    comando(janela, "2")
    assert paredes(janela)[1] == ((4.5, 1), (4.5, 3))


def test_com_ortogonal_o_cursor_torto_sai_reto(janela):
    janela.botoes["orto"].setChecked(True)
    desenhar(janela, "1;1")
    mouse(janela, 4.0, 1.35)
    comando(janela, "3")
    assert paredes(janela) == [((1, 1), (4, 1))]


@pytest.mark.parametrize("texto", ["abc", "0", "-2", "1e9", "500", "3;;2", "@<"])
def test_entrada_errada_avisa_nao_muda_e_a_ferramenta_continua(janela, texto):
    desenhar(janela, "1;1")
    mouse(janela, 3.0, 1.0)
    revisao = janela.doc.revisao
    comando(janela, texto)
    assert janela.doc.revisao == revisao and janela.mensagem.text()
    assert type(janela.vista.ferramenta).__name__ == "DesenharParede"
    comando(janela, "2")
    assert paredes(janela) == [((1, 1), (3, 1))]


def test_sem_direcao_pede_para_apontar_com_o_mouse(janela):
    desenhar(janela, "1;1")
    mouse(janela, 1.0, 1.0)
    comando(janela, "3")
    assert not paredes(janela) and "direção" in janela.mensagem.text()


def test_barra_aparece_so_nas_ferramentas_de_parede(janela, qapp):
    barra = janela.barra_opcoes
    assert not barra.isVisible()
    for nome in ("parede", "rec"):
        comando(janela, nome)
        qapp.processEvents()
        assert barra.isVisible(), nome
    for nome in ("ambiente", "se", "mover"):
        comando(janela, nome)
        qapp.processEvents()
        assert not barra.isVisible(), nome


def test_tipo_da_barra_vale_para_a_proxima_parede(janela):
    comando(janela, "parede")
    assert janela.barra_opcoes.tipo().id == "tp15"
    janela.barra_opcoes.definir(tipo="tp25")
    for t in ("1;1", "@4;0", "esc"):
        comando(janela, t)
    (w,) = janela.doc.projeto.paredes
    assert (w.tipo, w.espessura, w.altura) == ("tp25", 0.25, 2.8)


def test_face_esquerda_em_quatro_lados_fecha_sem_fresta(janela):
    comando(janela, "parede")
    janela.barra_opcoes.definir(linha="direita")                  # desenhando anti-horário, a face de fora é a direita
    for t in ("1;1", "@3,3;0", "@0;3,3", "@-3,3;0", "1;1"):
        comando(janela, t)
    assert len(paredes(janela)) == 4 and areas(janela) == [9.0]
    xs = [v for w in paredes(janela) for v, _ in w]
    assert min(xs) == pytest.approx(1.075) and max(xs) == pytest.approx(4.225)
    assert janela.vista.ferramenta.pontos == []                   # fechou: começa outra sequência


def test_face_esquerda_ao_longo_da_sequencia_ajusta_o_canto_anterior(janela):
    comando(janela, "parede")
    janela.barra_opcoes.definir(linha="esquerda")
    for t in ("1;1", "@3;0", "@0;2", "esc"):
        comando(janela, t)
    assert paredes(janela) == [((1, 0.925), (4.075, 0.925)), ((4.075, 0.925), (4.075, 3))]


def test_backspace_volta_um_trecho_e_continua_dele(janela):
    desenhar(janela, "1;1", "@3;0", "@0;2")
    QTest.keyClick(janela.linha, Qt.Key_Backspace)
    assert paredes(janela) == [((1, 1), (4, 1))] and janela.vista.ferramenta.pontos[-1] == (4.0, 1.0)
    comando(janela, "@0;4")
    assert paredes(janela)[-1] == ((4, 1), (4, 5))
    QTest.keyClick(janela.vista, Qt.Key_Backspace)
    QTest.keyClick(janela.vista, Qt.Key_Backspace)
    assert paredes(janela) == [] and janela.vista.ferramenta.pontos == [(1.0, 1.0)]
    QTest.keyClick(janela.vista, Qt.Key_Backspace)
    assert janela.vista.ferramenta.pontos == []


def test_backspace_com_texto_so_apaga_o_texto(janela):
    desenhar(janela, "1;1", "@3;0")
    janela.linha.setText("12")
    QTest.keyClick(janela.linha, Qt.Key_Backspace)
    assert janela.linha.text() == "1" and len(paredes(janela)) == 1


def test_o_elastico_mostra_comprimento_e_angulo(janela):
    desenhar(janela, "1;1")
    mouse(janela, 1.0, 3.0)
    assert janela.vista.ferramenta.rotulo() == "2,00 m  ·  90°"


def test_retangulo_pela_medida_interna(janela):
    comando(janela, "rec")
    janela.barra_opcoes.definir(linha="interna")
    for t in ("1;1", "@9,30;3"):
        comando(janela, t)
    assert len(paredes(janela)) == 4 and areas(janela) == [27.9]
    comando(janela, "desfazer")
    assert not paredes(janela)


def test_retangulo_por_cliques_e_sem_duplicar_o_lado_comum(janela):
    comando(janela, "rec")
    clicar(janela, 1.0, 1.0)
    clicar(janela, 4.0, 4.0)
    clicar(janela, 4.0, 1.0)
    clicar(janela, 6.0, 4.0)
    assert len(paredes(janela)) == 7 and areas(janela) == [round(1.85 * 2.85, 2), round(2.85 * 2.85, 2)]
    clicar(janela, 1.0, 1.0)
    clicar(janela, 4.0, 4.0)
    assert len(paredes(janela)) == 7 and "já" in janela.mensagem.text()


@pytest.mark.parametrize("texto", ["@0;3", "@3;abc", "3", "@;"])
def test_retangulo_com_entrada_errada(janela, texto):
    comando(janela, "rec")
    comando(janela, "1;1")
    comando(janela, texto)
    assert not paredes(janela) and janela.mensagem.text()
    assert isinstance(janela.vista.ferramenta, ferramentas_parede.Retangulo)
    comando(janela, "1;1")
    comando(janela, "@2;2")
    assert len(paredes(janela)) == 4


def test_eixo_aparece_nos_dois_pavimentos_e_da_snap(janela):
    comando(janela, "ex")
    comando(janela, "2;0")
    comando(janela, "@0;5")
    (e,) = janela.doc.projeto.eixos
    assert e.nome == "A" and any(t.item == e.id and t.texto == "A" for t in janela.vista.tracos())
    janela.criar_pavimento("Superior", 3.0)
    assert any(t.item == e.id for t in janela.vista.tracos())
    ponto, modo = janela.vista.ajustar_ponto((2.03, 2.5))
    assert ponto == pytest.approx((2.0, 2.5)) and modo
    comando(janela, "esc")
    clicar(janela, 2.0, 3.0)
    assert janela.vista.selecao == [e.id]
    assert janela.propriedades.campos["nome_eixo"].text() == "A"
    comando(janela, "apagar")
    assert not janela.doc.projeto.eixos


def test_guia_de_alinhamento_so_nas_ferramentas_de_parede(janela):
    desenhar(janela, "1;1", "@0;2", "esc")
    comando(janela, "parede")
    mouse(janela, 5.04, 3.03)
    assert janela.vista.cursor_mundo == pytest.approx((5.0, 3.0)) and janela.vista.guias
    mouse(janela, 5.04, 2.96)                                     # alinhada em Y com a ponta (1; 3)
    assert janela.vista.cursor_mundo[1] == pytest.approx(3.0)
    comando(janela, "se")
    assert not janela.vista.guias


def test_janela_de_tipos_cria_altera_e_exclui_num_passo(janela):
    desenhar(janela, "1;1", "@3;0", "esc")
    d = barra_opcoes.DialogoTipos(janela)
    d.definir_celula("tp15", "Espessura (m)", "0,20")
    d.novo("Muro", "0,12", "2")
    d.excluir("tp10")
    assert d.gravar()
    p = janela.doc.projeto
    assert [t.nome for t in p.tipos_parede] == ["Parede 15 cm", "Parede 25 cm", "Muro"]
    assert p.paredes[0].espessura == 0.20
    comando(janela, "desfazer")
    assert [t.id for t in p.tipos_parede] == ["tp15", "tp25", "tp10"] and p.paredes[0].espessura == 0.15


@pytest.mark.parametrize("valor", ["abc", "-1", "0", ""])
def test_janela_de_tipos_recusa_medida_errada(janela, valor):
    erros = []
    janela.mostrar_erro = erros.append
    d = barra_opcoes.DialogoTipos(janela)
    d.definir_celula("tp15", "Altura (m)", valor)
    revisao = janela.doc.revisao
    assert not d.gravar() and erros and janela.doc.revisao == revisao


def test_janela_de_tipos_aberta_e_aceita_sem_mudar_nao_suja(janela):
    revisao = janela.doc.revisao
    assert barra_opcoes.DialogoTipos(janela).gravar() and janela.doc.revisao == revisao


def test_propriedades_da_parede_e_da_porta(janela, qapp):
    desenhar(janela, "1;1", "@4;0", "esc")
    (w,) = janela.doc.projeto.paredes
    janela.vista.selecionar([w.id])
    qapp.processEvents()
    tipo = janela.propriedades.campos["tipo_parede"]
    assert tipo.currentData() == "tp15"
    tipo.setCurrentIndex(tipo.findData("tp25"))
    qapp.processEvents()
    assert janela.doc.projeto.paredes[0].espessura == 0.25
    janela.doc.executar("porta", lambda p: op.nova_abertura(p, w.id, "porta", 2.0, 0.9, 2.1, 0.0))
    janela.vista.selecionar([janela.doc.projeto.aberturas[0].id])
    qapp.processEvents()
    for chave, valor in (("lado", -1), ("dobradica", "fim")):
        campo = janela.propriedades.campos[chave]
        campo.setCurrentIndex(campo.findData(valor))
        qapp.processEvents()
    ab = janela.doc.projeto.aberturas[0]
    assert (ab.lado, ab.dobradica) == (-1, "fim")
