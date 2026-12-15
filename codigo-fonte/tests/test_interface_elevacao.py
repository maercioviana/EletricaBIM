# SPDX-License-Identifier: GPL-3.0-or-later
"""Elevações na tela: os dois comandos, o clique que escolhe a face, o painel, o navegador e as pranchas."""
from PySide6.QtWidgets import QLabel

from eletricabim.interface import ferramentas
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import vistas
from test_interface import clicar, comando, janela, sala                       # noqa: F401 (fixture)
from test_interface_layout import acao, botao_visivel, ir_para_aba, na_faixa
from test_interface_pranchas import itens_do_navegador, passos, pronto
from test_interface_vistas import abas, campos, marcar, vista, vs

CHAVES = ("nova_elevacao", "elevacoes_do_ambiente")


def rotulos(j):
    return " ".join(w.text() for w in j.painel_vista.widget().findChildren(QLabel))


def preparar(janela, qapp):                                                       # noqa: F811
    sala(janela)                                                                  # 8 × 6 pelos eixos
    pronto(qapp)


def textos_da_aba(j):
    from test_folha import textos
    return textos(j.vista_desenho.folha().itens)


def test_comandos_na_faixa_apagados_com_dica_ate_haver_paredes(janela, qapp):     # noqa: F811
    assert {acao(janela, c) for c in CHAVES} <= na_faixa(janela, "Vistas")
    for chave, parte in zip(CHAVES, ("parede", "ambiente")):
        a = acao(janela, chave)
        assert not a.isEnabled() and parte in a.toolTip().lower(), (chave, a.toolTip())
    preparar(janela, qapp)
    assert all(acao(janela, c).isEnabled() for c in CHAVES)


def test_o_clique_dos_dois_lados_da_parede_cria_faces_diferentes(janela, qapp):   # noqa: F811
    preparar(janela, qapp)
    janela.pranchas.nova()
    achadas = []
    for y in (0.3, -0.3):
        acao(janela, "nova_elevacao").trigger()
        pronto(qapp)
        assert janela.tela == "planta" and isinstance(janela.vista.ferramenta, ferramentas.ElevacaoDeParede)
        assert "parede" in janela.mensagem.text().lower()
        antes = passos(janela)
        clicar(janela, 3.0, y)
        pronto(qapp)
        assert janela.tela == "vista" and passos(janela) == antes + 1
        achadas.append(vistas.face_da_vista(janela.doc.projeto, vista(janela, janela.vista_aberta)))
    assert achadas[0].normal[1] > 0.99 and achadas[1].normal[1] < -0.99
    assert abs(achadas[0].largura - 7.85) < 0.01 and abs(achadas[1].largura - 8.15) < 0.01
    assert isinstance(janela.vista.ferramenta, ferramentas.Selecionar)


def test_clique_longe_de_parede_ou_fora_de_ambiente_avisa_e_nao_cria(janela, qapp):  # noqa: F811
    preparar(janela, qapp)
    for chave, ponto, parte in (("nova_elevacao", (4.0, 3.0), "parede"),
                                ("elevacoes_do_ambiente", (9.5, 3.0), "ambiente")):
        acao(janela, chave).trigger()
        janela.mensagem.setText("")
        antes = passos(janela)
        janela.vista.ferramenta.ponto(ponto)
        assert parte in janela.mensagem.text().lower() and not vs(janela) and passos(janela) == antes
        assert janela.tela == "planta"


def test_elevacoes_do_ambiente_num_passo_so_e_desfazer_tira_todas(janela, qapp):  # noqa: F811
    preparar(janela, qapp)
    janela.doc.executar("amb", lambda p: op.novo_ambiente(p, p.pavimento_ativo, 4.0, 3.0, "Sala", "seco"))
    antes = passos(janela)
    acao(janela, "elevacoes_do_ambiente").trigger()
    clicar(janela, 4.0, 2.0)
    pronto(qapp)
    assert len(vs(janela)) == 4 and passos(janela) == antes + 1
    assert [v.nome for v in vs(janela)] == [f"Elevação – Sala – {x}" for x in "ABCD"]
    assert janela.vista_aberta == vs(janela)[0].id
    assert abas(janela)[-1] == ("Elevação – Sala – A", ("vista", vs(janela)[0].id))
    nos = [i.text(0) for i in itens_do_navegador(janela)]
    assert "Elevações" in nos and "Elevação – Sala – D" in nos
    comando(janela, "desfazer")
    pronto(qapp)
    assert not vs(janela) and janela.tela == "planta"


def test_painel_e_barra_da_elevacao(janela, qapp):                                # noqa: F811
    preparar(janela, qapp)
    ident = janela.vistas.elevacoes_do_ambiente((4.0, 3.0))[2]
    janela.vistas.abrir(ident)
    pronto(qapp)
    c = campos(janela)
    assert {"nome", "titulo", "disciplina", "detalhe", "descidas", "cotas"} <= set(c)
    assert not {"pav", "fundo", "giro", "corte", "paredes"} & set(c)
    assert "Parede: Ambiente – C" in rotulos(janela)
    assert not any(janela.barra_tela.campos[n].isEnabled() for n in ("canto", "giro", "paredes", "corte", "ocultas"))
    assert janela.barra_tela.campos["detalhe"].isEnabled()
    for nome in ("descidas", "cotas"):
        marcar(janela, nome, False)
        assert vistas.opcao(vista(janela, ident), nome) is False
    comando(janela, "desfazer")
    assert vistas.opcao(vista(janela, ident), "cotas") is True and campos(janela)["cotas"].isChecked()


def test_colocar_e_inserir_a_elevacao_numa_prancha(janela, qapp, tmp_path):       # noqa: F811
    preparar(janela, qapp)
    a, b = janela.vistas.elevacoes_do_ambiente((4.0, 3.0))[:2]
    assert janela.vistas.colocar("nova", a)
    assert janela.vistas.inserir(b)
    pronto(qapp)
    assert janela.tela == "prancha" and [j.vista for j in janela.doc.projeto.janelas] == [a, b]
    assert not janela.vista_prancha.grab().isNull()
    janela.perguntar_salvar = lambda *x: str(tmp_path / "e.pdf")
    janela.perguntar_confirmacao = lambda *x: True
    assert janela.pranchas.exportar("atual") and (tmp_path / "e.pdf").read_bytes()[:4] == b"%PDF"


def test_excluir_a_parede_com_a_aba_aberta_e_desfazer(janela, qapp):              # noqa: F811
    preparar(janela, qapp)
    ident = janela.vistas.elevacoes_do_ambiente((4.0, 3.0))[0]
    janela.vistas.abrir(ident)
    parede = vistas.opcao(vista(janela, ident), "parede")
    assert janela.aplicar("Apagar", lambda p: op.excluir(p, [parede]))
    pronto(qapp)
    assert janela.tela == "vista" and janela.vista_aberta == ident
    assert "Parede excluída" in textos_da_aba(janela) and not janela.vista_desenho.grab().isNull()
    assert "a parede desta vista foi excluída" in rotulos(janela).lower()
    comando(janela, "desfazer")
    pronto(qapp)
    assert "Parede excluída" not in textos_da_aba(janela)


def test_os_dois_comandos_alcancaveis_em_1366_por_690(janela, qapp):              # noqa: F811
    preparar(janela, qapp)
    janela.resize(1366, 690)
    ir_para_aba(janela, "Vistas", qapp)
    pagina = janela.faixa.widget(janela.faixa.abas().index("Vistas"))
    from PySide6.QtWidgets import QToolButton
    botoes = {b.defaultAction(): b for b in pagina.findChildren(QToolButton) if b.defaultAction()}
    for chave in CHAVES:
        assert botao_visivel(botoes[acao(janela, chave)]), chave
    assert (janela.width(), janela.height()) == (1366, 690)
