# SPDX-License-Identifier: GPL-3.0-or-later
"""Pendências de pranchas e telas (itens T1 a T11 de docs/plano-0.2.0a16-pendencias.md)."""
import struct
import zlib

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from eletricabim.desenho import carimbo as desenho_carimbo
from eletricabim.desenho import folha as fl
from eletricabim.desenho import planta
from eletricabim.modelo import carimbo as mc
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra
from test_carimbo import medir, png
from test_folha import todos
from test_interface import comando, janela, sala                               # noqa: F401 (fixture)
from test_interface_layout import acao
from test_interface_pranchas import pronto


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


# T1
def test_t1_enter_e_tab_num_campo_do_painel_continuam_no_painel(janela, qapp):   # noqa: F811
    sala(janela)
    janela.vistas.nova_planta()
    janela.activateWindow()
    pronto(qapp)
    for chave, tecla, depois in (("nome", Qt.Key_Return, "nome"), ("titulo", Qt.Key_Tab, "pav")):
        campo = janela.painel_vista.campos[chave]
        campo.setFocus()
        campo.selectAll()
        QTest.keyClicks(campo, f"novo {chave}")
        QTest.keyClick(campo, tecla)
        pronto(qapp)
        assert QApplication.focusWidget() is janela.painel_vista.campos[depois], (chave, QApplication.focusWidget())


# T2
def png_estragado() -> bytes:
    bom = png(8, 8)
    i = bom.index(b"IDAT")
    n = struct.unpack(">I", bom[i - 4:i])[0]
    lixo = bytes(n)
    return bom[:i + 4] + lixo + struct.pack(">I", zlib.crc32(b"IDAT" + lixo)) + bom[i + 8 + n:]


def test_t2_logotipo_png_com_corpo_estragado_e_recusado(projeto):
    mc.definir_logo(projeto, png(8, 8))
    chave = projeto.carimbo["logo"]
    for ruim in (png_estragado(), png(8, 8)[:-20]):
        with pytest.raises(pr.ErroPrancha, match="inteira"):
            mc.definir_logo(projeto, ruim)
    assert projeto.carimbo["logo"] == chave


# T3
def test_t3_a_recusa_sai_da_linha_quando_a_mudanca_seguinte_da_certo(janela, qapp):  # noqa: F811
    sala(janela)
    ident = janela.vistas.nova_planta()
    assert not janela.aplicar("x", lambda p: vistas.alterar(p, ident, nome=""))
    erro = janela.mensagem.text()
    assert erro
    assert janela.aplicar("y", lambda p: vistas.alterar(p, ident, nome="Outra"))
    assert janela.mensagem.text() != erro
    janela.mensagem.setText("Aviso importante que não é recusa.")
    assert janela.aplicar("z", lambda p: vistas.alterar(p, ident, nome="Mais uma"))
    assert janela.mensagem.text() == "Aviso importante que não é recusa."


def test_t3_a_ajuda_da_vista_sai_quando_a_vista_e_excluida(janela, qapp):        # noqa: F811
    sala(janela)
    ident = janela.vistas.nova_planta()
    from eletricabim.interface import vistas_ui
    assert janela.mensagem.text() == vistas_ui.AJUDA
    janela.perguntar_confirmacao = lambda *a: True
    janela.vistas.excluir(ident)
    pronto(qapp)
    assert janela.mensagem.text() != vistas_ui.AJUDA


# T4
@pytest.mark.parametrize("margem", [0.0, 1.0, 2.5, 4.0])
def test_t4_o_aviso_de_previa_nao_cobre_a_moldura(projeto, catalogo, margem):
    f = pr.nova_prancha(projeto)
    pr.alterar(projeto, f.id, margem_inf=margem, com_carimbo=False)
    folha = fl.compor(projeto, catalogo, f.id, medir)
    (caixa,) = [i for i in todos(folha.itens) if getattr(i, "aneis", None) and i.preencher == "#ffffff"] \
        if False else [i for i in todos(folha.itens) if getattr(i, "aneis", None)
                       and abs(max(y for _, y in i.aneis[0]) - min(y for _, y in i.aneis[0]) - 3.9) < 0.01]
    xs, ys = zip(*caixa.aneis[0])
    ax, ay, aw, ah = pr.area_util(pr.prancha(projeto, f.id))
    assert min(xs) >= ax + 0.4 and max(xs) <= ax + aw - 0.4 and max(ys) <= ay + ah - 0.4, (xs, ys, ay + ah)


# T5
def test_t5_prancha_personalizada_sem_anterior(projeto):
    f = pr.nova_prancha(projeto, pr.PERSONALIZADO)
    assert pr.tamanho(f) == (420.0, 297.0)


# T6
def test_t6_carimbo_reduzido_com_letra_pequena_demais_avisa(projeto, catalogo):
    f = pr.nova_prancha(projeto, "A5", False)
    mc.definir(projeto, "obra", "Residência com um nome de obra bastante comprido para apertar o carimbo")
    folha = fl.compor(projeto, catalogo, f.id, medir)
    miudos = [i for i in todos(folha.itens) if getattr(i, "texto", "") and i.altura < desenho_carimbo.ALTURA_MINIMA
              - 0.01]
    avisos = [a for a in folha.avisos if a.codigo == "letra-pequena"]
    assert bool(miudos) == bool(avisos) and len(avisos) <= 1
    assert miudos, "a cena precisa reduzir o carimbo para valer como teste"


# T8
def test_t8_vista_sem_pavimento_apaga_os_comandos_que_dependem_dele(janela, qapp):  # noqa: F811
    sala(janela)
    janela.doc.executar("pav", lambda p: op.novo_pavimento(p, "Superior", 3.0))
    superior = janela.doc.projeto.pavimentos[-1].id
    janela.ativar_pavimento(superior)
    janela.vistas.nova_planta()
    assert acao(janela, "pdf_vista").isEnabled()
    janela.aplicar("x", lambda p: op.excluir_pavimento(p, superior))
    pronto(qapp)
    for chave in ("colocar_vista", "pdf_vista", "duplicar_vista"):
        a = acao(janela, chave)
        assert not a.isEnabled() and "excluído" in a.toolTip(), (chave, a.toolTip())
    assert acao(janela, "excluir_vista").isEnabled() and acao(janela, "renomear_vista").isEnabled()


# T9
def test_t9_duas_vistas_nao_ficam_com_o_mesmo_nome(obra):
    a = vistas.nova(obra.p, "planta", obra.pav, nome="Elétrica")
    with pytest.raises(pr.ErroPrancha, match="Já há uma vista"):
        vistas.nova(obra.p, "planta", obra.pav, nome="Elétrica")
    b = vistas.nova(obra.p, "planta", obra.pav)
    with pytest.raises(pr.ErroPrancha, match="Já há uma vista"):
        vistas.alterar(obra.p, b.id, nome="Elétrica")
    vistas.alterar(obra.p, a.id, nome="Elétrica", detalhe="alto")          # o próprio nome não atrapalha
    assert [v.nome for v in obra.p.vistas].count("Elétrica") == 1


# T10
def test_t10_o_menu_do_botao_direito_e_descartado(janela, qapp, monkeypatch):    # noqa: F811
    sala(janela)
    janela.vistas.nova_planta()
    monkeypatch.setattr(janela, "_abrir_menu", lambda menu, onde: None)
    for _ in range(3):
        janela.mostrar_menu(("vista", janela.vista_aberta), QPoint(0, 0))
    from PySide6.QtCore import QCoreApplication, QEvent
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert janela.findChildren(QMenu, "menu_de_folha") == []


# T11
def test_t11_anotacoes_dos_condutores_nao_ficam_umas_sobre_as_outras(obra):
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0, fases="Trifásico")
    obra.lancar("luz_teto", 2, 2, "C1")
    for k in range(2, 9):
        obra.lancar("tomada", 0.4 * k, 3.8, f"C{k}")
    from eletricabim.modelo import eletrodutos as ed
    ed.lancar_automatico(obra.p, obra.cat)
    rotulos = [t for t in planta.cena(obra.p, obra.cat, obra.pav, 50, "médio") if t.extra.get("fiacao")]
    assert len(rotulos) >= 10

    def caixa(t):
        (x, y), = t.pontos
        meia = len(t.texto) * t.altura * 0.3
        return x - meia, y - t.altura * 0.5, x + meia, y + t.altura * 0.5
    cobertos = []
    for i, a in enumerate(rotulos):
        for b in rotulos[i + 1:]:
            ax0, ay0, ax1, ay1 = caixa(a)
            bx0, by0, bx1, by1 = caixa(b)
            if min(ax1, bx1) - max(ax0, bx0) > 0.01 and min(ay1, by1) - max(ay0, by0) > 0.01:
                cobertos.append((a.item, b.item))
    assert not cobertos, cobertos
