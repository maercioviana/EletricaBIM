# SPDX-License-Identifier: GPL-3.0-or-later
"""Quadro de cargas conferido à mão e a ligação do padrão de entrada ao quadro."""
import pytest
from obra import Obra

from eletricabim.calculo import cabos, caminho, entrada
from eletricabim.calculo import quadro_cargas as qc
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.calculo.fiacao import calcular_fiacao
from eletricabim.desenho import documentos as dd
from eletricabim.desenho.primitivas import Texto
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def casa(o, com_padrao=True):
    """Quadro bifásico em 127/220 V: 600 VA e 1.900 VA na fase A, 1.500 VA na B e um chuveiro de 5.500 VA em AB."""
    o.sala()
    q = o.quadro()
    for nome, tipo, x, va, lig, fases in (("C1", "luz_teto", 4, 600, "F-N", "A"), ("C2", "tomada", 2, 1500, "F-N", "B"),
                                          ("C3", "tomada", 3, 1900, "F-N", "A"), ("C4", "ponto_forca", 6, 5500, "F-F", "AB")):
        o.lancar(tipo, x, 2 if tipo == "luz_teto" else 0.1, nome, potencia=va, tensao="220" if lig == "F-F" else "127")
        el.alterar_circuito(o.p, nome, ligacao=lig, fases=fases, comprimento=10)
    return q, o.lancar("padrao_entrada", -3, 2) if com_padrao else None


def codigos(o):
    return {a.codigo: a for a in calcular_projeto(o.p, o.cat).avisos}


def test_contas_do_quadro_de_cargas_feitas_a_mao(obra):
    casa(obra)
    d = qc.montar(obra.p, obra.cat)
    q, = d.quadros
    assert q.va == 600 + 1500 + 1900 + 5500 and q.va_fase == {"A": 600 + 1900 + 2750, "B": 1500 + 2750}
    ib = {l.circuito: l.ib for l in q.linhas}
    assert ib == pytest.approx({"C1": 600 / 127, "C2": 1500 / 127, "C3": 1900 / 127, "C4": 5500 / 220})
    fase_a, fase_b = 600 / 127 + 1900 / 127 + 25, 1500 / 127 + 25
    assert q.resultado.corrente_fase == pytest.approx({"A": fase_a, "B": fase_b})          # 44,7 A e 36,8 A
    assert q.resultado.geral == 50
    media = (fase_a + fase_b) / 2
    assert q.resultado.desequilibrio == pytest.approx((fase_a - media) / media * 100)
    assert [l.disjuntor for l in q.linhas] == [10, 16, 16, 25]
    # 2 polos do geral, 3 circuitos de 1 polo e 1 de 2; DR: só o que a tabela mostra
    assert q.resultado.posicoes == 2 + 3 + 2 + sum(l.dr.polos for l in q.linhas if l.dr)
    assert qc.total(q)[5:9] == [4, 9500, 5250, 4250]


def test_fases_e_nome_mudados_na_planta_chegam_ao_calculo(obra):
    q, _ = casa(obra)
    op.alterar_params(obra.p, obra.cat, [q.id], {"fases": "Trifásico", "nome_qd": "QDG"})
    (dados,) = el.quadros_do_projeto(obra.p)
    assert (dados.nome, dados.fases) == ("QDG", 3) and {c.quadro for c in obra.p.circuitos} == {"QDG"}
    el.alterar_quadro(obra.p, "QDG", fases=2)
    assert q.params["fases"] == "Bifásico"                                                # e a volta também
    with pytest.raises(op.ErroOperacao, match="só tem"):                                  # há circuito na fase B
        op.alterar_params(obra.p, obra.cat, [q.id], {"fases": "Monofásico"})


def test_renomear_para_quadro_que_ja_existe_nao_mistura_os_circuitos(obra):
    casa(obra)
    outro = obra.quadro(7.8, 2.0, "QD-1")                                                 # nasce com o nome do primeiro
    assert "quadro-repetido" in codigos(obra)
    op.alterar_params(obra.p, obra.cat, [outro.id], {"nome_qd": "QD-2"})
    assert {q.nome for q in el.quadros_do_projeto(obra.p)} == {"QD-1", "QD-2"}
    assert {c.quadro for c in obra.p.circuitos} == {"QD-1"}


def test_sem_entrada_avisa_e_sem_ligacao_tambem(obra):
    casa(obra, com_padrao=False)
    assert "entrada-ausente" in codigos(obra)
    obra.lancar("padrao_entrada", -3, 2)
    achados = codigos(obra)
    assert "entrada-ausente" not in achados and achados["entrada-sem-ligacao"].gravidade == "aviso"


def test_alimentador_sai_do_eletroduto_e_coordena_com_o_disjuntor_do_padrao(obra):
    q, padrao = casa(obra)
    d = obra.liga(padrao, q)
    r = calcular_projeto(obra.p, obra.cat)
    a = r.quadros["QD-1"].alimentador
    assert a.comprimento == pytest.approx(ed.comprimento(obra.p, d)) and a.origem == "traçado"
    assert r.quadros["QD-1"].geral == 50 and a.disjuntor == 63                            # quem protege o cabo é o padrão
    assert a.secao == 25 and a.iz >= 63 and a.pe == 16 and a.valido                       # 16 mm²: 68 A x 0,8 = 54 A
    assert not {"entrada-sem-ligacao", "entrada-disjuntor", "entrada-fases", "entrada-tensao", "entrada-condutor"} & {
        x.codigo for x in r.avisos}
    f = calcular_fiacao(obra.p, obra.cat)
    assert f.alimentadores == {d.id: [("QD-1", ["fase", "fase", "neutro", "PE"], [25, 25, 25, 16])]}
    assert f.diametro[d.id] == 40                                                         # 286 mm² de cabo, 40 % de ø40
    linhas = [l for l in cabos.relacao(obra.p, obra.cat, r).alimentadores]
    assert {l.origem for l in linhas} == {"traçado"} and linhas[0].metros == pytest.approx(a.comprimento)
    el.alterar_quadro(obra.p, "QD-1", comprimento=30.0)                                   # o digitado manda
    assert calcular_projeto(obra.p, obra.cat).quadros["QD-1"].alimentador.comprimento == 30


@pytest.mark.parametrize("params, codigo, gravidade", [
    ({"fases": "Monofásico", "tensao": "127"}, "entrada-fases", "erro"),
    ({"fases": "Trifásico"}, "entrada-fases", "aviso"),
    ({"tensao": "380"}, "entrada-tensao", "erro"),
    ({"disjuntor_geral": 40}, "entrada-disjuntor", "erro"),                              # 44,7 A de demanda
    ({"condutor": 10}, "entrada-condutor", "aviso"),                                     # 50 A para 63 A
    ({"terra": 10}, "entrada-terra", "aviso"),
    ({"demanda_kva": 20}, "entrada-demanda", "erro"),                                    # 63 A x 2 x 127 V = 16 kVA
])
def test_dados_do_padrao_que_nao_combinam_com_o_quadro(obra, params, codigo, gravidade):
    q, padrao = casa(obra)
    ed.lancar_automatico(obra.p, obra.cat)                                                # circuitos com caminho
    obra.liga(padrao, q)
    op.alterar_params(obra.p, obra.cat, [padrao.id], params)
    r = calcular_projeto(obra.p, obra.cat)
    achado = next(a for a in r.avisos if a.codigo == codigo)
    assert achado.gravidade == gravidade and achado.itens == (padrao.id, q.id)
    assert r.quadros["QD-1"].valido == (gravidade != "erro")


def test_verificar_caminho_liga_padrao_medicao_e_quadro(obra):
    q, padrao = casa(obra)
    medidor = obra.lancar("medidor", -0.15, 0.5)
    achados = caminho.verificar(obra.p, obra.cat, [q.id])
    assert [(r.ponto, r.ok) for r in achados] == [(q.id, False)]
    sugestoes, motivos = caminho.sugerir(obra.p, obra.cat, achados)
    assert not motivos and [s.alimentar for s in sugestoes] == [((padrao.id, medidor.id), (medidor.id, q.id))]
    caminho.aplicar(obra.p, obra.cat, sugestoes)
    assert caminho.verificar(obra.p, obra.cat, [q.id])[0].ok
    x = entrada.ligacoes(obra.p, el.quadros_do_projeto(obra.p))["QD-1"]
    assert x.origem is padrao and len(x.dutos) == 2


def test_quadro_alimentado_por_outro(obra):
    q, padrao = casa(obra)
    obra.liga(padrao, q)
    filho = obra.quadro(7.8, 2.0, "QD-2")
    obra.lancar("tomada", 7, 3.9, "C9", potencia=1000)
    el.alterar_circuito(obra.p, "C9", quadro="QD-2", fases="B", comprimento=5)
    d = obra.liga(q, filho)
    assert "quadro-sem-pai" in codigos(obra)                                              # desenhado, mas não informado
    el.alterar_quadro(obra.p, "QD-2", pai="QD-1")                                         # sem digitar comprimento
    r = calcular_projeto(obra.p, obra.cat)
    assert r.quadros["QD-2"].alimentador.comprimento == pytest.approx(ed.comprimento(obra.p, d))
    assert r.quadros["QD-2"].entrada is None and "quadro-sem-pai" not in {a.codigo for a in r.avisos}
    por_nome = {x.nome: x for x in qc.montar(obra.p, obra.cat).quadros}
    assert (por_nome["QD-1"].va, por_nome["QD-1"].pontos) == (10500, 5) and por_nome["QD-2"].pontos == 1
    obra.p.eletrodutos.remove(d)                                                          # sem nada, estima e avisa
    r = calcular_projeto(obra.p, obra.cat)
    assert r.quadros["QD-2"].alimentador.origem == "estimado" and "alimentador-estimado" in {a.codigo for a in r.avisos}
    sugestoes, _ = caminho.sugerir(obra.p, obra.cat, caminho.verificar(obra.p, obra.cat, [filho.id]))
    assert [s.alimentar for s in sugestoes] == [((q.id, filho.id),)]


def test_reserva_do_quadro(obra):
    assert [entrada.reserva(n) for n in (0, 6, 7, 12, 13, 30, 31)] == [0, 2, 3, 3, 4, 4, 5]
    q, _ = casa(obra)
    usadas = calcular_projeto(obra.p, obra.cat).quadros["QD-1"].posicoes
    for cabe, codigo in ((usadas - 1, "quadro-pequeno"), (usadas + 1, "quadro-sem-reserva"), (usadas + 2, None)):
        op.alterar_params(obra.p, obra.cat, [q.id], {"disjuntores": cabe})
        assert {"quadro-pequeno", "quadro-sem-reserva"} & set(codigos(obra)) == ({codigo} if codigo else set())


def test_entrada_aparece_no_unifilar_e_no_quadro_de_cargas(obra):
    q, padrao = casa(obra)
    obra.liga(padrao, q)
    doc = qc.montar(obra.p, obra.cat)

    def medir(texto, altura, negrito=False):
        return len(texto) * altura * 0.55
    textos = [i.texto for f in dd.unifilar(doc, medir) for i in f.itens if isinstance(i, Texto)]
    assert "kWh" in textos and "2P 63 A" in textos and any(t.startswith("Ramal 16 mm²") for t in textos)
    assert any(t.startswith("Entrada: Padrão de entrada, bifásico 220 V") for t in qc.resumo(doc.quadros[0]))
