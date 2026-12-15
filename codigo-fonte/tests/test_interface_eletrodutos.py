# SPDX-License-Identifier: GPL-3.0-or-later
"""Eletrodutos e fiação na tela: lançar, editar, comandar, testar continuidade, avisos e relação de cabos."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QComboBox, QPlainTextEdit, QPushButton

from eletricabim.modelo import eletrodutos as ed
from test_interface import clicar, comando, esperar, janela, pixel, sala  # noqa: F401


def obra(janela):
    """Sala 8x6, quadro na parede esquerda, uma luz com interruptor (C1) e uma tomada (C2)."""
    sala(janela)
    ids = {}
    for nome, tipo, x, y in (("qd", "quadro", 0.2, 3.0), ("luz", "luz_teto", 4.0, 3.0),
                             ("int", "interruptor", 2.0, 0.2), ("tom", "tomada", 6.0, 5.8)):
        janela.lancar(tipo)
        clicar(janela, x, y)
        ids[nome] = janela.doc.projeto.elementos[-1].id
    comando(janela, "esc")
    for chave, circuito in (("luz", "C1"), ("tom", "C2")):
        janela.vista.selecionar([ids[chave]])
        janela.perguntar_circuito = lambda s, c=circuito: c
        janela.circuitos.atribuir_selecao()
    return ids


def duto_entre(janela, a, b):
    return next(d for d in janela.doc.projeto.eletrodutos if {d.origem, d.destino} == {a, b})


def centro(janela, ident):
    from eletricabim.desenho import planta
    e = janela.doc.projeto.elemento(ident)
    return planta.centro_simbolo(janela.catalogo, e, planta.tamanho_simbolo(janela.vista.escala))


def ligar_comando(janela, ids):
    janela.vista.selecionar([ids["luz"], ids["int"]])
    comando(janela, "comando")


def lancar_tudo(janela):
    ids = obra(janela)
    ligar_comando(janela, ids)
    comando(janela, "lancareletrodutos")
    return ids


def test_aba_de_eletrodutos_na_faixa(janela):
    assert "Eletrodutos" in janela.faixa.abas()


def test_lancamento_automatico_desenha_e_desfaz_de_uma_vez(janela):
    lancar_tudo(janela)
    p = janela.doc.projeto
    assert len(p.eletrodutos) >= 3 and "eletroduto(s)" in janela.mensagem.text()
    desenhados = {t.item for t in janela.vista.tracos() if t.item}
    assert {d.id for d in p.eletrodutos} <= desenhados
    textos = " ".join(t.texto for t in janela.vista.tracos() if t.tipo == "texto")
    assert "a -1- 100VA" in textos and any(t.extra.get("condutor") for t in janela.vista.tracos())
    comando(janela, "desfazer")
    assert not janela.doc.projeto.eletrodutos


def test_eletroduto_manual_clicando_nas_duas_caixas_cria_curva(janela):
    ids = obra(janela)
    perguntas = []
    janela.perguntar_circuito_trecho = lambda opcoes, sugestao: perguntas.append((opcoes, sugestao)) or sugestao
    comando(janela, "eletroduto")
    clicar(janela, *centro(janela, ids["qd"]))
    clicar(janela, 4.0, 4.5)                                    # clique no vazio não vira ponto intermediário
    assert "caixa" in janela.mensagem.text().lower() and not janela.doc.projeto.eletrodutos
    clicar(janela, *centro(janela, ids["luz"]))
    comando(janela, "esc")
    (d,) = janela.doc.projeto.eletrodutos
    assert (d.origem, d.destino, d.automatico, d.circuito) == (ids["qd"], ids["luz"], False, "C1")
    assert d.curva and d.vertices == [] and perguntas == [(["C1", "C2"], "C1")]


def test_cancelar_a_pergunta_do_circuito_nao_cria(janela):
    ids = obra(janela)
    janela.perguntar_circuito_trecho = lambda opcoes, sugestao: None
    comando(janela, "eletroduto")
    clicar(janela, *centro(janela, ids["qd"]))
    clicar(janela, *centro(janela, ids["luz"]))
    comando(janela, "esc")
    assert not janela.doc.projeto.eletrodutos


def test_ponto_de_parede_nao_pergunta_e_recusa_mostra_mensagem(janela):
    ids = obra(janela)

    def nao_pergunte(opcoes, sugestao):
        raise AssertionError("não devia perguntar")
    janela.perguntar_circuito_trecho = nao_pergunte
    comando(janela, "eletroduto")
    clicar(janela, *centro(janela, ids["luz"]))
    clicar(janela, *centro(janela, ids["tom"]))                 # tomada de C2: o circuito é certo
    assert janela.doc.projeto.eletrodutos[0].circuito == "C2"
    comando(janela, "esc")
    comando(janela, "eletroduto")
    clicar(janela, *centro(janela, ids["luz"]))
    clicar(janela, *centro(janela, ids["tom"]))
    assert len(janela.doc.projeto.eletrodutos) == 1 and "já estão ligadas" in janela.mensagem.text()
    comando(janela, "esc")


def test_manual_comecando_no_vazio_avisa(janela):
    obra(janela)
    comando(janela, "eletroduto")
    clicar(janela, 7.0, 3.0)
    assert not janela.doc.projeto.eletrodutos and "caixa" in janela.mensagem.text().lower()


def no_meio_da_curva(janela, d):
    pts = ed.pontos_em_planta(janela.doc.projeto, d)
    return pts[len(pts) // 2]


def test_selecionar_pela_curva_e_arrastar_o_ponto_de_controle(janela):
    ids = obra(janela)
    janela.aplicar("d", lambda p: ed.novo_eletroduto(p, janela.catalogo, ids["qd"], ids["luz"], "C1",
                                                     curva=[[1 / 3, 0.35], [2 / 3, 0.35]], automatico=True))
    d = janela.doc.projeto.eletrodutos[0]
    clicar(janela, *no_meio_da_curva(janela, d))                 # sobre a curva, longe da corda
    assert janela.vista.selecao == [d.id]
    alcas = janela.vista.alcas()
    assert [(t, i) for t, i, _ in alcas] == [("c", 0), ("c", 1)]
    q = alcas[0][2]
    QTest.mousePress(janela.vista, Qt.LeftButton, Qt.NoModifier, pixel(janela, *q))
    QTest.mouseMove(janela.vista, pixel(janela, q[0], q[1] + 1.0))
    QTest.mouseRelease(janela.vista, Qt.LeftButton, Qt.NoModifier, pixel(janela, q[0], q[1] + 1.0))
    d = janela.doc.projeto.eletroduto(d.id)
    assert not d.automatico and janela.vista.alcas()[0][2][1] == pytest.approx(q[1] + 1.0, abs=0.06)


def test_duas_curvas_entre_as_mesmas_caixas_sao_selecionaveis(janela):
    ids = obra(janela)
    for circuito, s in (("C1", 0.15), ("C2", -0.15)):
        janela.aplicar("d", lambda p, c=circuito, s=s: ed.novo_eletroduto(
            p, janela.catalogo, ids["qd"], ids["luz"], c, curva=[[1 / 3, s], [2 / 3, s]]))
    for d in janela.doc.projeto.eletrodutos:
        janela.vista.selecionar([])
        clicar(janela, *no_meio_da_curva(janela, d))
        assert janela.vista.selecao == [d.id]


def test_trocar_o_circuito_e_converter_trecho_antigo_nas_propriedades(janela, qapp):
    ids = obra(janela)
    janela.aplicar("d", lambda p: ed.trecho_antigo(p, janela.catalogo, ids["qd"], ids["luz"]))
    d = janela.doc.projeto.eletrodutos[0]
    janela.aplicar("c", lambda p: setattr(p.eletroduto(d.id), "circuito", "C1"))
    janela.vista.selecionar([d.id])
    assert janela.vista.alcas() == []                            # trecho antigo não tem pontos de controle
    janela.propriedades.campos["converter"].click()
    esperar(qapp)
    assert janela.doc.projeto.eletroduto(d.id).curva
    campo = janela.propriedades.campos["circuito"]
    campo.setCurrentIndex(campo.findData("C2"))
    esperar(qapp)
    assert janela.doc.projeto.eletroduto(d.id).circuito == "C2"
    assert "converter" not in janela.propriedades.campos


def test_clique_no_aviso_de_cruzamento_seleciona_os_dois(janela, qapp):
    ids = obra(janela)
    for nome, x, y in (("a", 3.0, 1.5), ("b", 5.0, 4.5), ("c", 3.0, 4.5), ("d", 5.0, 1.5)):
        janela.lancar("luz_teto")
        clicar(janela, x, y)
        ids[nome] = janela.doc.projeto.elementos[-1].id
    comando(janela, "esc")
    for u, v, c in (("a", "b", "C1"), ("c", "d", "C2")):
        janela.aplicar("d", lambda p, u=u, v=v, c=c: ed.novo_eletroduto(p, janela.catalogo, ids[u], ids[v], c))
    janela.mostrar_avisos()
    esperar(qapp)
    linha = next(i for i, a in enumerate(janela.avisos.avisos) if a.codigo == "cruzamento")
    janela.avisos.ir_para(linha)
    assert sorted(janela.vista.selecao) == sorted(d.id for d in janela.doc.projeto.eletrodutos)


def test_abrir_projeto_antigo_avisa_dos_trechos_marcados(janela, tmp_path):
    import json
    import zipfile
    from eletricabim.arquivos import ebim
    ids = obra(janela)

    def antigos(p):
        ed.trecho_antigo(p, janela.catalogo, ids["qd"], ids["luz"])
        ed.trecho_antigo(p, janela.catalogo, ids["luz"], ids["tom"])
    janela.aplicar("d", antigos)
    vertices = [d.vertices for d in janela.doc.projeto.eletrodutos]
    novo = tmp_path / "n.ebim"
    ebim.salvar(janela.doc.projeto, novo)
    with zipfile.ZipFile(novo) as z:
        corpo = json.loads(z.read("projeto.json"))
    corpo["versao"] = 3
    velho = tmp_path / "v.ebim"
    with zipfile.ZipFile(velho, "w") as z:
        z.writestr("projeto.json", json.dumps(corpo))
    janela.confirmar_descarte = lambda: True
    assert janela.abrir_arquivo(velho)
    dutos = janela.doc.projeto.eletrodutos
    assert [d.vertices for d in dutos] == vertices and sorted(d.circuito for d in dutos) == ["", "C2"]
    assert "1 trecho" in janela.mensagem.text() and "marcado" in janela.mensagem.text()


def test_parametros_de_cruzamento_e_de_caixa_sao_editaveis(janela, qapp):
    from eletricabim.interface.painel_circuitos import DialogoParametros
    from eletricabim.modelo import eletrico as el
    from dataclasses import asdict
    p = janela.doc.projeto
    dialogo = DialogoParametros(asdict(el.config(p)), asdict(el.demanda(p)), janela)
    dialogo.numeros["penalidade_cruzamento"].setText("5,5")
    dialogo.numeros["max_eletrodutos_caixa"].setText("8")
    cfg, _ = dialogo.valores()
    assert cfg["penalidade_cruzamento"] == 5.5 and cfg["max_eletrodutos_caixa"] == 8
    assert isinstance(cfg["max_eletrodutos_caixa"], int)


def test_propriedades_do_eletroduto_trocam_diametro_e_fiacao(janela, qapp):
    ids = lancar_tudo(janela)
    descida = next(d for d in janela.doc.projeto.eletrodutos if ids["int"] in (d.origem, d.destino))
    janela.vista.selecionar([descida.id])
    janela.propriedades.campos["diametro"].setCurrentIndex(janela.propriedades.campos["diametro"].findData(32))
    esperar(qapp)
    assert janela.doc.projeto.eletroduto(descida.id).diametro == 32
    editor = janela.propriedades.campos["fios"]
    assert isinstance(editor, QPlainTextEdit) and "C1 fase" in editor.toPlainText()
    editor.setPlainText("C1 fase\nC1 retorno 2\nC1 PE")
    janela.propriedades.campos["aplicar_fios"].click()
    esperar(qapp)
    assert janela.doc.projeto.eletroduto(descida.id).fios == [
        ["C1", "fase"], ["C1", "retorno"], ["C1", "retorno"], ["C1", "PE"]]
    janela.propriedades.campos["fios_auto"].click()
    esperar(qapp)
    assert janela.doc.projeto.eletroduto(descida.id).fios is None


def test_fiacao_digitada_errada_e_recusada_com_mensagem(janela, qapp):
    lancar_tudo(janela)
    d = janela.doc.projeto.eletrodutos[0]
    janela.vista.selecionar([d.id])
    janela.propriedades.campos["fios"].setPlainText("C7 fase")
    janela.propriedades.campos["aplicar_fios"].click()
    esperar(qapp)
    assert janela.doc.projeto.eletroduto(d.id).fios is None and "circuito" in janela.mensagem.text().lower()


def test_comando_ligar_e_desligar_pela_selecao(janela):
    ids = obra(janela)
    ligar_comando(janela, ids)
    (c,) = janela.doc.projeto.comandos
    assert c.luzes == [ids["luz"]] and c.interruptores == [ids["int"]]
    janela.vista.selecionar([ids["int"]])
    comando(janela, "descomandar")
    assert not janela.doc.projeto.comandos


def test_apagar_automaticos_preserva_o_manual(janela):
    ids = obra(janela)
    janela.aplicar("d", lambda p: ed.trecho_antigo(p, janela.catalogo, ids["qd"], ids["tom"]))
    manual = janela.doc.projeto.eletrodutos[0].id
    comando(janela, "lancareletrodutos")
    assert len(janela.doc.projeto.eletrodutos) > 1
    comando(janela, "apagarautomaticos")
    assert [d.id for d in janela.doc.projeto.eletrodutos] == [manual]


def test_teste_individual_mostra_continuidade_real_e_destaca_o_caminho(janela, qapp):
    ids = lancar_tudo(janela)
    janela.mostrar_circuitos()
    from test_interface import linha_de
    painel = janela.circuitos
    painel.tabela.selectRow(linha_de(painel, "C2"))
    painel.testar_selecionados()
    texto = painel.saida.toPlainText()
    assert "Continuidade até o quadro: OK" in texto and "1 de 1 ponto(s)" in texto
    assert "NÃO verificada" not in texto and janela.vista.realce
    dutos = {d.id for d in janela.doc.projeto.eletrodutos}
    assert set(janela.vista.realce) <= dutos
    solto = duto_entre_ponta(janela, ids["tom"])
    janela.aplicar("apagar", lambda p: p.eletrodutos.remove(p.eletroduto(solto)))
    painel.tabela.selectRow(linha_de(painel, "C2"))
    painel.testar_selecionados()
    assert "Continuidade até o quadro: FALHOU" in painel.saida.toPlainText()
    assert "SOLTO" in painel.saida.toPlainText()


def duto_entre_ponta(janela, ident):
    return next(d.id for d in janela.doc.projeto.eletrodutos if ident in (d.origem, d.destino))


def test_teste_geral_traz_continuidade_de_todos(janela):
    lancar_tudo(janela)
    janela.mostrar_circuitos()
    janela.circuitos.testar_todos()
    texto = janela.circuitos.saida.toPlainText()
    assert texto.count("continuidade ok") == 2 and "ainda não são verificados" not in texto


def test_painel_de_avisos_lista_tudo_e_clique_seleciona(janela):
    ids = obra(janela)                                          # sem eletrodutos
    janela.aplicar("d", lambda p: ed.trecho_antigo(p, janela.catalogo, ids["qd"], ids["luz"]))
    janela.mostrar_avisos()
    painel = janela.avisos
    from eletricabim.calculo.do_projeto import calcular_projeto
    r = calcular_projeto(janela.doc.projeto, janela.catalogo)
    assert painel.lista.count() == len(r.avisos)
    linha = next(i for i in range(painel.lista.count())
                 if "sem caminho" in painel.lista.item(i).text() and "C2" in painel.lista.item(i).text())
    painel.ir_para(linha)
    assert janela.vista.selecao == [ids["tom"]]


def test_painel_de_cabos_mostra_totais_e_exporta_csv(janela, tmp_path):
    lancar_tudo(janela)
    janela.mostrar_cabos()
    painel = janela.cabos
    assert painel.trechos.rowCount() > 0 and painel.totais.rowCount() > 0
    destino = tmp_path / "cabos.csv"
    janela.perguntar_arquivo_csv = lambda: str(destino)
    painel.exportar()
    texto = destino.read_text(encoding="utf-8-sig")
    assert "TOTAIS" in texto and "verde-amarelo" in texto and "1,5" in texto


def test_paineis_acompanham_o_documento(janela):
    lancar_tudo(janela)
    janela.mostrar_cabos()
    n = janela.cabos.trechos.rowCount()
    comando(janela, "desfazer")
    assert janela.cabos.trechos.rowCount() < n


def test_painel_de_propriedades_nao_fica_espremido_pela_faixa(janela, qapp):
    """Achado no teste pela tela: a faixa alargava o centro e o painel Propriedades cortava campos e botões."""
    janela.resize(1360, 800)
    esperar(qapp)
    assert janela.centralWidget().minimumSizeHint().width() <= 560
    assert janela.propriedades.width() >= 280
    janela.faixa.setCurrentIndex(janela.faixa.abas().index("Eletrodutos"))
    esperar(qapp)
    assert janela.propriedades.width() >= 280


def test_faixa_estreita_rola_ate_o_ultimo_botao(janela, qapp):
    from PySide6.QtWidgets import QScrollArea
    janela.resize(1100, 800)
    janela.faixa.setCurrentIndex(janela.faixa.abas().index("Eletrodutos"))
    esperar(qapp)
    pagina = janela.faixa.currentWidget()
    assert isinstance(pagina, QScrollArea)
    assert pagina.horizontalScrollBar().maximum() > 0


def test_roda_do_mouse_rola_a_faixa(janela, qapp):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    janela.resize(1100, 800)
    janela.faixa.setCurrentIndex(janela.faixa.abas().index("Eletrodutos"))
    esperar(qapp)
    pagina = janela.faixa.currentWidget()
    roda = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(), QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                       Qt.NoScrollPhase, False)
    QApplication.sendEvent(pagina.viewport(), roda)
    assert pagina.horizontalScrollBar().value() > 0


def test_alimentador_manual_atraves_da_parede_pela_ferramenta(janela):
    ids = obra(janela)
    qd = janela.doc.projeto.elemento(ids["qd"])
    medidor = []

    def fn(p):
        from eletricabim.modelo import geometria as geo
        from eletricabim.modelo import operacoes as op
        w = p.parede(qd.parede)
        x, y, _ = geo.pose_na_parede(w, qd.t, -qd.lado)
        medidor.append(op.novo_elemento(p, janela.catalogo, "medidor", qd.pav, x, y).id)
    janela.doc.executar("medidor", fn)
    comando(janela, "eletroduto")
    clicar(janela, *centro(janela, medidor[0]))
    clicar(janela, *centro(janela, ids["qd"]))
    comando(janela, "esc")
    (d,) = janela.doc.projeto.eletrodutos
    assert (d.tipo, d.via) == ("alimentador", "parede")
