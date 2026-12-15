# SPDX-License-Identifier: GPL-3.0-or-later
"""Quadro de cargas e unifilar: dados, folhas, PDF, Excel, CSV e a janela."""
import openpyxl
import pytest

from eletricabim.arquivos import planilha
from eletricabim.calculo import demanda_light as dl
from eletricabim.calculo import quadro_cargas as qc
from eletricabim.desenho import documentos as dd
from eletricabim.desenho.primitivas import Area, Linha, Texto
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import operacoes as op
from test_circuitos_projeto import casa


def medir(texto, altura, negrito=False):
    return len(texto) * altura * 0.55


def textos(folhas):
    return [i.texto for f in folhas for i in f.itens if isinstance(i, Texto)]


def dentro(folhas):
    """Nada sai da folha e nenhum texto passa da moldura."""
    for f in folhas:
        for i in f.itens:
            pontos = (i.pontos if isinstance(i, Linha) else [q for a in i.aneis for q in a] if isinstance(i, Area)
                      else [(i.x, i.y), (i.x + i.w, i.y + i.h)])
            for x, y in pontos:
                assert 9.9 <= x <= f.largura - 9.9 and 9.9 <= y <= f.altura - 9.9, i


@pytest.fixture
def obra(projeto, catalogo):
    casa(projeto, catalogo)
    return projeto


def test_linhas_e_somas(obra, catalogo):
    doc = qc.montar(obra, catalogo)
    q, = doc.quadros
    c5 = next(l for l in q.linhas if l.circuito == "C5")
    assert (c5.descricao, c5.va, c5.va_fase, c5.polos) == ("Banheiro", 5500, {"A": 2750, "B": 2750}, 2)
    assert (c5.disjuntor, c5.secao, c5.neutro, c5.pe) == (25, 4, None, 4) and c5.dr.corrente == 25
    assert q.va == 11600 and q.va_fase == {"A": 6000, "B": 5600}
    assert q.resultado.geral == 63
    assert any("NÃO VERIFICADA" in n for n in doc.notas) and doc.demanda is None


def test_subquadro_soma_no_de_cima_e_aparece_como_ramal(obra, catalogo):
    el.alterar_quadro(obra, "QD-2", fases=2, pai="QD-1", comprimento=25.0)
    for nome in ("C3", "C4"):
        el.alterar_circuito(obra, nome, quadro="QD-2")
    doc = qc.montar(obra, catalogo)
    por_nome = {q.nome: q for q in doc.quadros}
    assert por_nome["QD-1"].va == 11600 and por_nome["QD-2"].va == 2500
    folhas = dd.unifilar(doc, medir)
    dentro(folhas)
    assert len(folhas) == 2 and any(t.startswith("→ QD-2") for t in textos(folhas[:1]))


def test_invalido_sai_marcado_em_tudo(obra, catalogo, tmp_path):
    el.alterar_circuito(obra, "C5", dr="não")
    doc = qc.montar(obra, catalogo)
    assert "INVÁLIDO" in textos(dd.quadro_de_cargas(doc, medir))
    assert any("C5" in t and "INVÁLIDO" in t for t in textos(dd.unifilar(doc, medir)))
    assert any("QUADRO INVÁLIDO" in x for x in qc.resumo(doc.quadros[0]))
    assert "INVÁLIDO" in planilha.csv_cargas(doc)


def test_aviso_de_interrupcao_em_toda_folha_do_unifilar(obra, catalogo):
    for f in dd.unifilar(qc.montar(obra, catalogo), medir):
        assert "NÃO VERIFICADA" in " ".join(textos([f]))


def test_muitos_circuitos_dividem_as_folhas_sem_perder_nenhum(projeto, catalogo):
    pav = projeto.pavimentos[0].id
    op.novo_elemento(projeto, catalogo, "quadro", pav, 0, 0, {"nome_qd": "QD-1", "fases": "Trifásico"})
    for k in range(60):
        e = op.novo_elemento(projeto, catalogo, "tomada", pav, k % 10, 1 + k // 10)
        el.atribuir(projeto, catalogo, [e.id], f"C{k + 1}")
        if k < 12:
            el.alterar_circuito(projeto, f"C{k + 1}", grupo_dr="G1", dr="sim")
    doc = qc.montar(projeto, catalogo)
    for montar in (dd.quadro_de_cargas, dd.unifilar):
        folhas = montar(doc, medir)
        dentro(folhas)
        achados = textos(folhas)
        assert len(folhas) > 1
        for k in range(60):
            assert sum(t == f"C{k + 1}" or t.startswith(f"C{k + 1} ·") for t in achados) == 1, k
    assert textos(dd.unifilar(doc, medir)).count("DR") == 1              # um só DR para os doze


def test_excel_e_csv(obra, catalogo, tmp_path):
    obra.demanda = dict(obra.demanda, light={"atividade": dl.PADRAO, "area": 70.0})
    el.alterar_quadro(obra, "QD/2:a", fases=1)                           # nome que o Excel não aceita em aba
    obra.ambientes[0].nome = "=1+1"
    doc = qc.montar(obra, catalogo)
    planilha.exportar_cargas(doc, tmp_path / "q.xlsx")
    wb = openpyxl.load_workbook(tmp_path / "q.xlsx")
    aba = wb["QD-1"]
    assert [c.value for c in aba[1]] == qc.CABECALHO
    assert aba["G6"].value == 5500 and aba["G8"].value == 11600 and aba["A8"].value == "TOTAL"
    assert (aba["B2"].value, aba["B2"].data_type) == ("=1+1", "s")       # texto, nunca fórmula
    assert any("DEMANDA DA ENTRADA" in str(l[0].value) for l in wb["Notas e avisos"])
    csv = planilha.csv_cargas(doc)
    assert "C1;'=1+1;Iluminação;F-N A;127;1;600;600;;;4,72;1P 10 A;1,5;1,5;1,5;15;1,54;—;ok" in csv


def test_projeto_vazio(projeto, catalogo):
    doc = qc.montar(projeto, catalogo)
    assert doc.quadros == [] and dd.unifilar(doc, medir) == []


def test_janela_classifica_desfaz_e_exporta(qapp, tmp_path):
    from eletricabim.interface import documentos_ui
    from eletricabim.interface.janela import JanelaPrincipal
    j = JanelaPrincipal(pasta_dados=tmp_path / "dados", pasta_local=tmp_path / "local")
    j.confirmar_descarte = lambda: True
    casa(j.doc.projeto, j.catalogo)
    j.atualizar_tudo()
    d = documentos_ui.DialogoDocumentos(j)
    assert "sem classe" in d.conta.toPlainText() and d.tabela.rowCount() == 6
    assert "light" not in j.doc.projeto.demanda                          # só abrir não muda o projeto
    d.classificar("C5", "Chuveiro")
    assert "Chuveiro: 1 un., 5,50 kVA" in d.conta.toPlainText()
    d.area.setText("abc")
    d.area.setModified(True)
    d._area_mudou()
    assert "inválida" in d.recado.text()
    d.area.setText("100,5")
    d.area.setModified(True)
    d._area_mudou()
    assert j.doc.projeto.demanda["light"]["area"] == 100.5
    for formato in ("pdf", "xlsx", "csv"):
        alvo = tmp_path / f"saida.{formato}"
        j.perguntar_salvar = lambda *a, alvo=alvo: str(alvo)
        d.exportar(formato)
        assert alvo.stat().st_size > 500, d.recado.text()
    assert (tmp_path / "saida.pdf").read_bytes()[:5] == b"%PDF-"
    j.doc.desfazer()
    j.doc.desfazer()
    d.atualizar()
    assert "sem classe" in d.conta.toPlainText()
    j.fechar_sessao()
