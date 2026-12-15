# SPDX-License-Identifier: GPL-3.0-or-later
"""Interface com QtTest. Cada janela é destruída ao fim do teste (ver conftest)."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from eletricabim.interface.janela import JanelaPrincipal


@pytest.fixture
def janela(qapp, tmp_path):
    j = JanelaPrincipal(pasta_dados=tmp_path / "dados", pasta_local=tmp_path / "local")
    j.resize(1400, 850)
    j.show()
    qapp.processEvents()
    j.vista.centralizar((4.0, 3.0), 90.0)          # 90 px por metro
    j.confirmar_descarte = lambda: True
    yield j
    j.fechar_sessao()


def pixel(janela, x, y):
    q = janela.vista.para_tela((x, y))
    return QPoint(round(q.x()), round(q.y()))


def clicar(janela, x, y, modificador=Qt.NoModifier):
    QTest.mouseMove(janela.vista, pixel(janela, x, y))
    QTest.mouseClick(janela.vista, Qt.LeftButton, modificador, pixel(janela, x, y))


def comando(janela, texto):
    janela.linha.setText(texto)
    QTest.keyClick(janela.linha, Qt.Key_Return)


def sala(janela):
    comando(janela, "parede")
    for ponto in ("0;0", "@8;0", "@0;6", "@-8;0", "0;0"):
        comando(janela, ponto)
    comando(janela, "esc")


def test_parede_por_coordenadas(janela):
    sala(janela)
    p = janela.doc.projeto
    assert [(w.x1, w.y1, w.x2, w.y2) for w in p.paredes] == [
        (0, 0, 8, 0), (8, 0, 8, 6), (8, 6, 0, 6), (0, 6, 0, 0)]


def test_parede_por_cliques_com_grade(janela):
    comando(janela, "pa")
    clicar(janela, 1.02, 0.98)
    clicar(janela, 4.01, 1.03)
    comando(janela, "esc")
    (w,) = janela.doc.projeto.paredes
    assert (w.x1, w.y1, w.x2, w.y2) == pytest.approx((1.0, 1.0, 4.0, 1.0), abs=1e-6)


def test_comando_ruim_avisa_e_nao_altera(janela):
    antes = janela.doc.projeto.para_dict()
    comando(janela, "parede")
    for texto in ("2,5;", "abc", "@1<"):
        comando(janela, texto)
        assert janela.mensagem.text()
    assert janela.doc.projeto.para_dict() == antes


def test_lancar_interruptor_e_porta(janela):
    sala(janela)
    janela.lancar("interruptor")
    clicar(janela, 1.0, 0.3)
    comando(janela, "porta")
    clicar(janela, 4.0, 0.0)
    comando(janela, "esc")
    p = janela.doc.projeto
    (e,) = p.elementos
    assert e.parede == p.paredes[0].id and e.y == pytest.approx(0.075) and e.params["altura"] == 1.10
    (a,) = p.aberturas
    assert a.tipo == "porta" and a.parede == p.paredes[0].id and a.centro == pytest.approx(4.0, abs=0.06)


def test_abertura_recusada_mostra_mensagem(janela):
    sala(janela)
    comando(janela, "porta")
    clicar(janela, 0.05, 0.0)
    assert not janela.doc.projeto.aberturas and "não cabe" in janela.mensagem.text()


def test_altura_em_dois_pontos_de_uma_vez_e_desfazer(janela):
    sala(janela)
    janela.lancar("tomada")
    clicar(janela, 2.0, 0.2)
    clicar(janela, 5.0, 0.2)
    comando(janela, "esc")
    ids = [e.id for e in janela.doc.projeto.elementos]
    janela.vista.selecionar(ids)
    janela.propriedades.definir("altura", 1.30)
    assert [e.params["altura"] for e in janela.doc.projeto.elementos] == [1.30, 1.30]
    comando(janela, "u")
    assert [e.params["altura"] for e in janela.doc.projeto.elementos] == [0.30, 0.30]
    comando(janela, "rf")
    assert janela.doc.projeto.elementos[0].params["altura"] == 1.30


def test_trocar_o_tipo_pelo_seletor(janela):
    janela.lancar("tomada")
    clicar(janela, 2.0, 2.0)
    comando(janela, "esc")
    janela.vista.selecionar([janela.doc.projeto.elementos[0].id])
    janela.propriedades.definir_tipo("tomada_alta")
    e = janela.doc.projeto.elementos[0]
    assert e.tipo == "tomada_alta" and e.params["altura"] == 2.00


def test_selecionar_clicando_mover_e_apagar(janela):
    sala(janela)
    clicar(janela, 4.0, 0.0)
    assert janela.vista.selecao == [janela.doc.projeto.paredes[0].id]
    comando(janela, "mover")
    comando(janela, "0;0")
    comando(janela, "@0;-1")
    assert janela.doc.projeto.paredes[0].y1 == pytest.approx(-1.0)
    QTest.keyClick(janela.vista, Qt.Key_Delete)
    assert len(janela.doc.projeto.paredes) == 3


def test_girar_pela_linha_de_comando(janela):
    sala(janela)
    janela.vista.selecionar([janela.doc.projeto.paredes[0].id])
    comando(janela, "gi")
    comando(janela, "0;0")
    comando(janela, "90")
    w = janela.doc.projeto.paredes[0]
    assert (w.x2, w.y2) == pytest.approx((0.0, 8.0), abs=1e-6)


def test_arrastar_ponta_da_parede(janela):
    comando(janela, "pa")
    comando(janela, "1;1")
    comando(janela, "4;1")
    comando(janela, "esc")
    janela.vista.selecionar([janela.doc.projeto.paredes[0].id])
    QTest.mousePress(janela.vista, Qt.LeftButton, Qt.NoModifier, pixel(janela, 4, 1))
    QTest.mouseMove(janela.vista, pixel(janela, 5, 1))
    QTest.mouseRelease(janela.vista, Qt.LeftButton, Qt.NoModifier, pixel(janela, 5, 1))
    assert janela.doc.projeto.paredes[0].x2 == pytest.approx(5.0, abs=0.02)


def test_camada_oculta_nao_aparece_nem_e_selecionada(janela):
    sala(janela)
    assert any(t.camada == "Paredes" for t in janela.vista.tracos())
    janela.camadas.definir_visivel("Paredes", False)
    assert not any(t.camada == "Paredes" for t in janela.vista.tracos())
    clicar(janela, 4.0, 0.0)
    assert janela.vista.selecao == []


def test_ambiente_nomeado_mostra_area(janela):
    sala(janela)
    janela.perguntar_ambiente = lambda nome, uso: ("Sala", "seco")
    comando(janela, "am")
    clicar(janela, 4.0, 3.0)
    textos = [t.texto for t in janela.vista.tracos() if t.texto]
    assert any("Sala" in t and "45,92" in t for t in textos)       # 7,85 x 5,85


def test_pavimentos_cada_um_com_os_seus_itens(janela):
    sala(janela)
    janela.criar_pavimento("Superior", 2.9)
    assert not [t for t in janela.vista.tracos() if t.item]
    janela.ativar_pavimento(janela.doc.projeto.pavimentos[0].id)
    assert [t for t in janela.vista.tracos() if t.item]


def test_salvar_reabrir_e_arquivo_ruim_nao_troca_o_projeto(janela, tmp_path):
    sala(janela)
    arq = tmp_path / "casa.ebim"
    assert janela.salvar_em(arq) and not janela.doc.modificado
    janela.novo()
    assert not janela.doc.projeto.paredes
    assert janela.abrir_arquivo(arq) and len(janela.doc.projeto.paredes) == 4
    ruim = tmp_path / "ruim.ebim"
    ruim.write_bytes(b"lixo")
    erros = []
    janela.mostrar_erro = erros.append
    assert not janela.abrir_arquivo(ruim)
    assert len(janela.doc.projeto.paredes) == 4 and erros


def test_recuperacao_depois_de_queda(qapp, tmp_path):
    a = JanelaPrincipal(pasta_dados=tmp_path / "d", pasta_local=tmp_path / "l")
    a.doc.executar("parede", lambda p: __import__("eletricabim.modelo.operacoes", fromlist=["x"]).nova_parede(
        p, p.pavimentos[0].id, (0, 0), (3, 0)))
    a.salvar_recuperacao()
    a.recuperacao.simular_queda()
    b = JanelaPrincipal(pasta_dados=tmp_path / "d", pasta_local=tmp_path / "l")
    (item,) = b.recuperacao.pendentes()
    b.recuperar(item)
    assert len(b.doc.projeto.paredes) == 1 and b.doc.modificado and not b.recuperacao.pendentes()
    b.fechar_sessao()


def test_fundo_importar_calibrar_e_travar(janela, tmp_path):
    from PIL import Image
    arq = tmp_path / "planta.png"
    Image.new("RGB", (800, 600), "white").save(arq)
    assert janela.importar_fundo(arq, largura_m=16.0)
    f = janela.doc.projeto.fundos[0]
    janela.perguntar_distancia = lambda medida: 4.0
    comando(janela, "ca")
    comando(janela, "0;0")
    comando(janela, "8;0")
    assert f.id and janela.doc.projeto.fundos[0].escala == pytest.approx(0.01)
    janela.travar_fundo(f.id, True)
    clicar(janela, 2.0, 2.0)
    assert janela.vista.selecao == []


def test_faixa_so_mostra_o_que_funciona(janela):
    assert janela.faixa.abas() == ["Início", "Editar", "Arquitetura", "Elétrica", "Eletrodutos", "Circuitos", "Materiais", "Tabelas",
                                   "Vistas", "Pranchas", "Importar/Exportar", "Propriedades"]


def test_catalogo_com_erro_e_avisado(qapp, tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "catalogo.json").write_text("{", encoding="utf-8")
    j = JanelaPrincipal(pasta_dados=tmp_path / "d", pasta_local=tmp_path / "l")
    assert j.avisos_iniciais and "JSON" in j.avisos_iniciais[0] and "tomada" in j.catalogo
    j.fechar_sessao()


# pelos controles de verdade: o painel é recriado durante o evento do próprio controle ------------------------
def esperar(qapp, vezes=3):
    for _ in range(vezes):
        qapp.processEvents()


def test_campo_do_painel_altera_e_o_programa_continua(janela, qapp):
    sala(janela)
    janela.lancar("tomada")
    clicar(janela, 2.0, 0.2)
    comando(janela, "esc")
    janela.vista.selecionar([janela.doc.projeto.elementos[0].id])
    for valor in (0.50, 0.70, 0.90):
        campo = janela.propriedades.campos["altura"]
        campo.setFocus()
        campo.selectAll()
        QTest.keyClicks(campo, f"{valor:.2f}".replace(".", ","))
        QTest.keyClick(campo, Qt.Key_Return)
        esperar(qapp)
        assert janela.doc.projeto.elementos[0].params["altura"] == pytest.approx(valor)
    janela.propriedades.campos["tensao"].setCurrentText("220")
    esperar(qapp)
    janela.propriedades.seletor.setCurrentIndex(janela.propriedades.seletor.findData("tomada_media"))
    esperar(qapp)
    e = janela.doc.projeto.elementos[0]
    assert (e.tipo, e.params["tensao"], e.params["altura"]) == ("tomada_media", "220", pytest.approx(0.90))


def test_marcar_na_tabela_de_camadas(janela, qapp):
    sala(janela)
    for estado in (Qt.Unchecked, Qt.Checked, Qt.Unchecked):
        linha = next(r for r in range(janela.camadas.tabela.rowCount())
                     if janela.camadas.tabela.item(r, 0).data(Qt.UserRole) == "Paredes")
        janela.camadas.tabela.item(linha, 1).setCheckState(estado)
        esperar(qapp)
        assert janela.doc.projeto.camada("Paredes").visivel == (estado == Qt.Checked)


def test_trocar_de_pavimento_pelo_navegador_e_pelas_abas(janela, qapp):
    janela.criar_pavimento("Superior", 2.9)
    terreo, superior = [v.id for v in janela.doc.projeto.pavimentos]
    for alvo in (terreo, superior, terreo):
        arvore = janela.navegador
        grupo = arvore.topLevelItem(0).child(0)
        item = next(grupo.child(i) for i in range(grupo.childCount())
                    if grupo.child(i).data(0, Qt.UserRole)[1] == alvo)
        area = arvore.visualItemRect(item)
        ponto = QPoint(min(area.center().x(), arvore.viewport().width() - 4), area.center().y())
        assert arvore.itemAt(ponto) is item          # o clique precisa cair dentro da área visível
        QTest.mouseClick(arvore.viewport(), Qt.LeftButton, Qt.NoModifier, ponto)
        esperar(qapp)
        assert janela.doc.projeto.pavimento_ativo == alvo
    janela.abas_vista.setCurrentIndex(1)
    esperar(qapp)
    janela.c_pav.setCurrentIndex(0)
    esperar(qapp)
    assert janela.doc.projeto.pavimento_ativo == terreo


def test_travar_fundo_pela_caixa_do_painel(janela, qapp, tmp_path):
    from PIL import Image
    from PySide6.QtWidgets import QCheckBox
    arq = tmp_path / "p.png"
    Image.new("RGB", (100, 100), "white").save(arq)
    janela.importar_fundo(arq, largura_m=4.0)
    janela.vista.selecionar([janela.doc.projeto.fundos[0].id])
    janela.propriedades.widget().findChild(QCheckBox).click()
    esperar(qapp)
    assert janela.doc.projeto.fundos[0].travado


def test_tecla_esc_encerra_o_comando_mesmo_com_o_foco_na_linha(janela, qapp):
    janela.activateWindow()
    janela.linha.setFocus()
    comando(janela, "parede")
    comando(janela, "0;0")
    janela.linha.setText("3;")
    QTest.keyClick(janela.linha, Qt.Key_Escape)
    esperar(qapp)
    assert type(janela.vista.ferramenta).__name__ == "Selecionar" and janela.linha.text() == ""


def test_calibrar_por_cliques_nao_arredonda_para_a_grade(janela, tmp_path):
    from PIL import Image
    arq = tmp_path / "planta.png"
    Image.new("RGB", (800, 600), "white").save(arq)
    janela.importar_fundo(arq, largura_m=8.0)
    janela.vista.centralizar((4.0, 3.0), 90.0)
    assert janela.vista.grade_on
    medidas = []
    janela.perguntar_distancia = lambda medida: medidas.append(medida) or None
    comando(janela, "ca")
    clicar(janela, 1.23, 2.0)
    clicar(janela, 2.17, 2.0)                 # na grade de 10 cm daria 1,00 m
    assert medidas == [pytest.approx(0.94, abs=0.012)] and janela.vista.grade_on


@pytest.mark.parametrize("foco", ["linha", "vista"])
def test_f8_liga_e_desliga_o_ortogonal_durante_a_parede(janela, qapp, foco):
    janela.activateWindow()
    comando(janela, "parede")
    alvo = getattr(janela, foco)
    alvo.setFocus()
    assert not janela.vista.orto_on
    QTest.keyClick(alvo, Qt.Key_F8)
    assert janela.vista.orto_on and janela.botoes["orto"].isChecked() and "ligado" in janela.mensagem.text()
    assert type(janela.vista.ferramenta).__name__ == "DesenharParede"          # o comando continua
    QTest.keyClick(alvo, Qt.Key_F8)
    assert not janela.vista.orto_on and not janela.botoes["orto"].isChecked()


def test_orto_prende_o_segundo_ponto_e_f8_solta_o_terceiro(janela, qapp):
    janela.activateWindow()
    comando(janela, "parede")
    clicar(janela, 1.0, 1.0)
    QTest.keyClick(janela.vista, Qt.Key_F8)
    clicar(janela, 4.0, 1.6)                      # fica na horizontal
    QTest.keyClick(janela.vista, Qt.Key_F8)
    clicar(janela, 5.0, 3.0)                      # livre, em ângulo
    comando(janela, "esc")
    a, b = janela.doc.projeto.paredes
    assert (a.x2, a.y2) == pytest.approx((4.0, 1.0)) and (b.x2, b.y2) == pytest.approx((5.0, 3.0))


def test_f8_atualiza_a_previa_sem_mexer_o_mouse(janela, qapp):
    janela.activateWindow()
    comando(janela, "parede")
    clicar(janela, 1.0, 1.0)
    QTest.mouseMove(janela.vista, pixel(janela, 4.0, 1.6))
    assert janela.vista.cursor_mundo == pytest.approx((4.0, 1.6))
    QTest.keyClick(janela.vista, Qt.Key_F8)
    assert janela.vista.cursor_mundo == pytest.approx((4.0, 1.0))


# circuitos ----------------------------------------------------------------------------------------------------
def montar_circuitos(janela, qapp):
    from test_circuitos_projeto import casa
    janela.aplicar("casa", lambda p: casa(p, janela.catalogo))
    janela.mostrar_circuitos()
    esperar(qapp)
    return janela.circuitos


def linha_de(painel, nome):
    return next(r for r in range(painel.tabela.rowCount()) if painel.tabela.item(r, 0).text() == nome)


def texto_da_celula(painel, nome, coluna):
    return painel.tabela.item(linha_de(painel, nome), painel.COLUNAS.index(coluna)).text()


def test_tabela_mostra_o_exemplo(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    assert painel.tabela.rowCount() == 6
    assert [texto_da_celula(painel, "C5", c) for c in ("In (A)", "mm²", "DR", "Situação")] == [
        "25", "4", "25 A · 30 mA · 2P", "ok"]
    assert "QD-1" in painel.resumo.text() and "63 A" in painel.resumo.text() and "51,5" in painel.resumo.text()


def test_selecionar_linha_destaca_os_pontos_e_testa_um_circuito(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    painel.tabela.selectRow(linha_de(painel, "C4"))
    esperar(qapp)
    assert [janela.doc.projeto.elemento(i).params["circuito"] for i in janela.vista.selecao] == ["C4"]
    painel.testar_selecionados()
    texto = painel.saida.toPlainText()
    assert "C4" in texto and "obrigatório" in texto and "Continuidade" in texto and "C5" not in texto


def test_testar_todos_lista_os_avisos_inclusive_o_de_interrupcao(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    painel.testar_todos()
    texto = painel.saida.toPlainText()
    assert "NÃO VERIFICADA" in texto and "não definido" in texto and all(f"C{k}" in texto for k in range(1, 7))


def test_editar_pelo_formulario_em_lote_e_desfazer(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    from PySide6.QtCore import QItemSelectionModel
    modelo = painel.tabela.selectionModel()
    for nome in ("C2", "C6"):
        modelo.select(painel.tabela.model().index(linha_de(painel, nome), 0),
                      QItemSelectionModel.Select | QItemSelectionModel.Rows)
    esperar(qapp)
    campo = painel.campos["dr"]
    campo.setCurrentIndex(campo.findData("sim"))
    esperar(qapp)
    assert [c.dr for c in janela.doc.projeto.circuitos if c.nome in ("C2", "C6")] == ["sim", "sim"]
    assert texto_da_celula(painel, "C2", "DR").startswith("25 A")
    assert sorted(painel.selecionados()) == ["C2", "C6"]                  # a seleção sobrevive à atualização
    comando(janela, "u")
    esperar(qapp)
    assert [c.dr for c in janela.doc.projeto.circuitos if c.nome in ("C2", "C6")] == ["auto", "auto"]


def test_desligar_dr_obrigatorio_marca_invalido_na_tabela(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    painel.tabela.selectRow(linha_de(painel, "C5"))
    esperar(qapp)
    campo = painel.campos["dr"]
    campo.setCurrentIndex(campo.findData("não"))
    esperar(qapp)
    assert texto_da_celula(painel, "C5", "Situação") == "INVÁLIDO" and "INVÁLIDO" in painel.resumo.text()


def test_digitar_comprimento_no_formulario(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    painel.tabela.selectRow(linha_de(painel, "C2"))
    esperar(qapp)
    for valor in ("40", "55"):
        campo = painel.campos["comprimento"]
        campo.setFocus()
        campo.selectAll()
        QTest.keyClicks(campo, valor)
        QTest.keyClick(campo, Qt.Key_Return)
        esperar(qapp)
        assert next(c for c in janela.doc.projeto.circuitos if c.nome == "C2").comprimento == float(valor)


def test_edicao_recusada_mostra_o_motivo(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    painel.tabela.selectRow(linha_de(painel, "C1"))
    esperar(qapp)
    painel.alterar("fases", "C")
    assert "fase" in janela.mensagem.text()
    assert next(c for c in janela.doc.projeto.circuitos if c.nome == "C1").fases == "A"


def test_atribuir_selecao_e_auto_circuitar(janela, qapp):
    janela.lancar("luz_teto")
    clicar(janela, 2.0, 2.0)
    clicar(janela, 5.0, 2.0)
    janela.lancar("tomada")
    clicar(janela, 3.0, 4.0)
    comando(janela, "esc")
    luzes = [e.id for e in janela.doc.projeto.elementos if e.tipo == "luz_teto"]
    janela.vista.selecionar(luzes)
    janela.perguntar_circuito = lambda sugestao: "C9"
    janela.circuitos.atribuir_selecao()
    esperar(qapp)
    assert [c.nome for c in janela.doc.projeto.circuitos] == ["C9"]
    janela.circuitos.auto()
    esperar(qapp)
    assert sorted(c.nome for c in janela.doc.projeto.circuitos) == ["C10", "C9"]


def test_parametros_demanda_e_quadros_pelo_painel(janela, qapp):
    painel = montar_circuitos(janela, qapp)
    janela.perguntar_parametros = lambda cfg, dem: (dict(cfg, esquema="TT"),
                                                    dict(dem, norma="Light RECON-BT", fatores={"TUG": 0.8}))
    painel.parametros()
    esperar(qapp)
    painel.testar_todos()
    assert "TT" in painel.saida.toPlainText() and "não verificável" in painel.saida.toPlainText()
    janela.perguntar_quadro = lambda quadros: ("QD-2", {"fases": 2, "pai": "QD-1", "comprimento": 25.0})
    painel.editar_quadro()
    esperar(qapp)
    assert "QD-2" in painel.resumo.text()


def test_dialogos_de_parametros_e_quadro_devolvem_o_que_mostram(janela, qapp):
    from eletricabim.interface.painel_circuitos import DialogoParametros, DialogoQuadro
    from eletricabim.modelo import eletrico as el
    montar_circuitos(janela, qapp)
    p = janela.doc.projeto
    from dataclasses import asdict
    d = DialogoParametros(asdict(el.config(p)), asdict(el.demanda(p)), janela)
    cfg, dem = d.valores()
    assert cfg == asdict(el.config(p)) and dem["fatores"] == {} and dem["norma"] == "NBR 5410"
    d.fatores["TUG"].setText("0,8")
    assert d.valores()[1]["fatores"] == {"TUG": 0.8}
    nome, campos = DialogoQuadro(el.quadros_do_projeto(p), janela).valores()
    assert nome == "QD-1" and campos["fases"] == 2 and campos["pai"] == ""


def test_autoteste_cobre_a_aba_circuitos_e_a_versao(qapp, tmp_path):
    from eletricabim import __version__
    from eletricabim.interface.app import autoteste
    saida = tmp_path / "r.txt"
    codigo = autoteste(qapp, saida)
    texto = saida.read_text(encoding="utf-8")
    assert codigo == 0 and texto.endswith("OK"), texto
    assert f"versão: {__version__}" in texto
    assert "abas: Início, Editar, Arquitetura, " in texto and ", Propriedades" in texto
    assert "linhas e XLSX: ok" in texto
    assert "circuitos: 2 criados, calculados, testados e reabertos" in texto


def test_autoteste_exercita_eletrodutos(qapp, tmp_path):
    from eletricabim.interface.app import autoteste
    saida = tmp_path / "r.txt"
    assert autoteste(qapp, saida) == 0, saida.read_text(encoding="utf-8")
    assert "continuidade, fiação, avisos e CSV de cabos: ok" in saida.read_text(encoding="utf-8")


def test_titulo_diz_que_e_previa(janela):
    from eletricabim import __version__
    assert __version__ == "0.2.0a21"
    assert "0.2.0a21 (prévia: parte elétrica incompleta)" in janela.windowTitle()
