# SPDX-License-Identifier: GPL-3.0-or-later
"""Eletrodutos (automáticos e manuais), comandos, fiação, continuidade, ocupação e relação de cabos."""
from collections import Counter

import pytest

from eletricabim.arquivos import ebim
from eletricabim.calculo import cabos, fiacao, migracao
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op


class Obra:
    def __init__(self, p, cat):
        self.p, self.cat, self.pav = p, cat, p.pavimentos[0].id

    def paredes(self, *trechos):
        for a, b in trechos:
            op.nova_parede(self.p, self.pav, a, b)

    def lancar(self, tipo, x, y, circuito=None, **params):
        e = op.novo_elemento(self.p, self.cat, tipo, self.pav, x, y, params)
        if circuito:
            el.atribuir(self.p, self.cat, [e.id], circuito)
        return e

    def duto(self, a, b, meio=()):
        return ed.trecho_antigo(self.p, self.cat, a.id, b.id, meio)

    def fios(self, duto):
        """Contagem por (circuito, tipo de função) no eletroduto."""
        r = fiacao.calcular_fiacao(self.p, self.cat)
        return Counter(c.funcao for c in r.por_duto.get(duto.id, []))


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def uma_lampada(obra, switches):
    qd = obra.lancar("quadro", 0, 0, nome_qd="QD-1", fases="Bifásico")
    luz = obra.lancar("luz_teto", 3, 2, "C1")
    inter = [obra.lancar("interruptor", 3 + k, 4, funcao=f) for k, f in enumerate(switches)]
    d_qd = obra.duto(qd, luz)
    descidas = [obra.duto(luz, s) for s in inter]
    if inter:
        ed.vincular_comando(obra.p, obra.cat, [luz.id] + [s.id for s in inter])
    return qd, luz, inter, d_qd, descidas


def test_referencia_interruptor_simples(obra):
    _, _, _, d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    assert obra.fios(d_qd) == {"fase": 1, "neutro": 1, "PE": 1}
    assert obra.fios(d_s) == {"fase": 1, "retorno": 1, "PE": 1}


def test_referencia_dois_paralelos_com_descidas_proprias(obra):
    _, _, _, d_qd, (d1, d2) = uma_lampada(obra, ["Paralelo", "Paralelo"])
    assert obra.fios(d_qd) == {"fase": 1, "neutro": 1, "PE": 1}
    assert obra.fios(d1) == {"fase": 1, "paralelo": 2, "PE": 1}
    assert obra.fios(d2) == {"paralelo": 2, "retorno": 1, "PE": 1}


def test_com_intermediario_no_meio_da_cadeia(obra):
    _, _, _, d_qd, descidas = uma_lampada(obra, ["Paralelo", "Intermediário", "Paralelo"])
    assert obra.fios(d_qd) == {"fase": 1, "neutro": 1, "PE": 1}
    assert obra.fios(descidas[0]) == {"fase": 1, "paralelo": 2, "PE": 1}
    assert obra.fios(descidas[1]) == {"paralelo": 4, "PE": 1}             # chega um par e sai outro
    assert obra.fios(descidas[2]) == {"paralelo": 2, "retorno": 1, "PE": 1}


def test_comando_incoerente_e_avisado_sem_adivinhar(obra):
    qd, luz, (s1,), d_qd, (d_s,) = uma_lampada(obra, ["Paralelo"])          # um paralelo sozinho
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert "comando-incompleto" in {a.codigo for a in r.avisos}
    assert obra.fios(d_s) == {"PE": 1}                                       # sem retorno inventado


def test_luz_sem_comando_leva_fase_neutro_pe_e_avisa(obra):
    _, _, _, d_qd, _ = uma_lampada(obra, [])
    assert obra.fios(d_qd) == {"fase": 1, "neutro": 1, "PE": 1}
    assert "luz-sem-comando" in {a.codigo for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos}


def test_tomadas_ff_e_dois_circuitos_no_mesmo_trecho(obra):
    qd = obra.lancar("quadro", 0, 0, nome_qd="QD-1", fases="Bifásico")
    caixa = obra.lancar("luz_teto", 2, 2)
    a = obra.lancar("tomada", 4, 2, "C1")
    b = obra.lancar("tomada_alta", 4, 3, "C2", tensao="220")
    tronco = obra.duto(qd, caixa)
    obra.duto(caixa, a), obra.duto(caixa, b)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert Counter((c.circuito, c.funcao) for c in r.por_duto[tronco.id]) == {
        ("C1", "fase"): 1, ("C1", "neutro"): 1, ("C1", "PE"): 1, ("C2", "fase"): 2, ("C2", "PE"): 1}
    # trecho antigo com dois circuitos: continua na fiação, mas os dois ficam inválidos (formato 4)
    assert {(a.codigo, a.local) for a in r.avisos if a.gravidade == "erro"} == {("trecho-antigo", "C1"),
                                                                              ("trecho-antigo", "C2")}


def _migrar(obra):
    obra.p.formato_origem = 3
    migracao.migrar(obra.p, obra.cat)


# continuidade -------------------------------------------------------------------
def test_continuidade_ate_o_quadro_e_ponto_solto(obra):
    qd, luz, (s,), d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    solta = obra.lancar("tomada", 8, 2, "C2")
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert r.continuidade["C1"].ligado and r.continuidade["C1"].caminhos[luz.id].dutos == [d_qd.id]
    assert not r.continuidade["C2"].ligado and r.continuidade["C2"].soltos == [solta.id]
    assert ("sem-continuidade", "C2") in {(a.codigo, a.local) for a in r.avisos}
    assert r.continuidade["C1"].caminhos[luz.id].metros > 3


def test_sem_continuidade_invalida_o_circuito_no_calculo_do_projeto(obra):
    uma_lampada(obra, ["Simples"])
    _migrar(obra)
    obra.lancar("tomada", 8, 2, "C2")
    r = calcular_projeto(obra.p, obra.cat)
    assert r.circuitos["C1"].valido and not r.circuitos["C2"].valido and not r.quadros["QD-1"].valido


def test_projeto_sem_nenhum_eletroduto_nao_invalida_mas_avisa(obra):
    obra.lancar("quadro", 0, 0, nome_qd="QD-1", fases="Bifásico")
    obra.lancar("tomada", 8, 2, "C2")
    r = calcular_projeto(obra.p, obra.cat)
    assert r.circuitos["C2"].valido and "sem-eletrodutos" in {a.codigo for a in r.avisos}


# edição manual -------------------------------------------------------------------
def test_fiacao_manual_substitui_a_automatica_e_fica_marcada(obra):
    qd, luz, (s,), d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    lista = [["C1", "fase"], ["C1", "retorno"], ["C1", "retorno"], ["C1", "PE"]]
    ed.definir_fiacao(obra.p, d_s.id, lista)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert obra.fios(d_s) == {"fase": 1, "retorno": 2, "PE": 1}
    assert "fiacao-manual" in {a.codigo for a in r.avisos}
    ed.definir_fiacao(obra.p, d_s.id, None)                                 # volta ao automático
    assert obra.fios(d_s) == {"fase": 1, "retorno": 1, "PE": 1}


def test_trecho_sem_pe_invalida_o_circuito(obra):
    qd, luz, (s,), d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    ed.definir_fiacao(obra.p, d_s.id, [["C1", "fase"], ["C1", "retorno"]])
    r = calcular_projeto(obra.p, obra.cat)
    assert not r.circuitos["C1"].valido
    assert ("trecho-sem-pe", "C1") in {(a.codigo, a.local) for a in r.avisos}


@pytest.mark.parametrize("lista", [[["C9", "fase"]], [["C1", "curinga"]], [["C1"]]])
def test_fiacao_manual_invalida_e_recusada(obra, lista):
    *_, (d_s,) = uma_lampada(obra, ["Simples"])
    with pytest.raises(op.ErroOperacao):
        ed.definir_fiacao(obra.p, d_s.id, lista)


def test_excluir_ponto_leva_os_eletrodutos_e_sai_do_comando(obra):
    qd, luz, (s,), d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    op.excluir(obra.p, [s.id])
    assert obra.p.eletroduto(d_s.id) is None and obra.p.eletroduto(d_qd.id) is not None
    assert all(s.id not in c.interruptores for c in obra.p.comandos)


def test_mover_o_ponto_leva_a_ponta_do_eletroduto(obra):
    qd, luz, _, d_qd, _ = uma_lampada(obra, [])
    antes = ed.comprimento(obra.p, d_qd)
    op.mover(obra.p, obra.cat, [luz.id], 3.0, 0.0)
    assert ed.comprimento(obra.p, obra.p.eletroduto(d_qd.id)) > antes + 1


@pytest.mark.parametrize("quem", ["mesmo", "inexistente", "repetido"])
def test_eletroduto_impossivel_e_recusado(obra, quem):
    qd, luz, _, d_qd, _ = uma_lampada(obra, [])
    with pytest.raises(op.ErroOperacao):
        if quem == "mesmo":
            obra.duto(luz, luz)
        elif quem == "inexistente":
            ed.trecho_antigo(obra.p, obra.cat, luz.id, "e999")
        else:
            obra.duto(qd, luz)


# ocupação ----------------------------------------------------------------------
def test_diametro_cresce_com_a_ocupacao_e_manual_pequeno_avisa(obra):
    qd = obra.lancar("quadro", 0, 0, nome_qd="QD-1", fases="Trifásico")
    caixa = obra.lancar("luz_teto", 2, 2)
    tronco = obra.duto(qd, caixa)
    for k in range(6):
        t = obra.lancar("tomada", 4, k, f"C{k + 1}")
        obra.duto(caixa, t)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert r.diametro[tronco.id] >= 25 and r.diametro[tronco.id] > min(r.diametro.values())
    ed.definir_diametro(obra.p, tronco.id, 16)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert r.diametro[tronco.id] == 16 and "ocupacao" in {a.codigo for a in r.avisos}


# lançamento automático ---------------------------------------------------------
def casa_automatica(obra):
    """Duas salas lado a lado."""
    obra.paredes(((0, 0), (8, 0)), ((8, 0), (8, 4)), ((8, 4), (0, 4)), ((0, 4), (0, 0)), ((4, 0), (4, 4)))
    qd = obra.lancar("quadro", 0.2, 3.0, nome_qd="QD-1", fases="Bifásico")
    l1 = obra.lancar("luz_teto", 2, 2, "C1")
    l2 = obra.lancar("luz_teto", 6, 2, "C1")
    s1 = obra.lancar("interruptor", 1.0, 0.2)
    s2 = obra.lancar("interruptor", 5.0, 0.2)
    tomadas = [obra.lancar("tomada", x, 3.8, "C2") for x in (1.5, 2.5, 6.5)]
    ed.vincular_comando(obra.p, obra.cat, [l1.id, s1.id])
    ed.vincular_comando(obra.p, obra.cat, [l2.id, s2.id])
    return qd, [l1, l2], [s1, s2], tomadas


def test_automatico_liga_tudo_de_caixa_a_caixa_e_a_fiacao_fecha(obra):
    qd, luzes, inter, tomadas = casa_automatica(obra)
    res = ed.lancar_automatico(obra.p, obra.cat)
    assert res["eletrodutos"] >= 7 and not res["avisos"]
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert r.continuidade["C1"].ligado and r.continuidade["C2"].ligado
    assert not [a for a in r.avisos if a.gravidade == "erro" or a.codigo in ("comando-incompleto", "luz-sem-comando")]
    for d in obra.p.eletrodutos:
        assert obra.p.elemento(d.origem) and obra.p.elemento(d.destino)
    # parede de um cômodo nunca liga direto à do outro; só pela laje
    for d in obra.p.eletrodutos:
        a, b = obra.p.elemento(d.origem), obra.p.elemento(d.destino)
        if a.parede and b.parede and "quadro" not in (a.tipo, b.tipo):
            assert (a.x - 4) * (b.x - 4) > 0
    # o quadro só sai pela laje
    for d in obra.p.eletrodutos:
        pontas = [obra.p.elemento(d.origem), obra.p.elemento(d.destino)]
        if any(e.tipo == "quadro" for e in pontas):
            assert any(obra.cat[e.tipo]["montagem"] == "teto" or e.automatico for e in pontas if e.tipo != "quadro")


def test_relancar_refaz_os_automaticos_e_mantem_os_manuais(obra):
    qd, luzes, inter, tomadas = casa_automatica(obra)
    manual = obra.duto(qd, luzes[1])
    ed.lancar_automatico(obra.p, obra.cat)
    n, caixas = len(obra.p.eletrodutos), sum(e.automatico for e in obra.p.elementos)
    ed.lancar_automatico(obra.p, obra.cat)
    assert len(obra.p.eletrodutos) == n and sum(e.automatico for e in obra.p.elementos) == caixas
    assert obra.p.eletroduto(manual.id) is not None


def test_automatico_nao_cria_caixa_no_comodo_sem_ponto_de_teto(obra):
    obra.paredes(((0, 0), (8, 0)), ((8, 0), (8, 4)), ((8, 4), (0, 4)), ((0, 4), (0, 0)), ((4, 0), (4, 4)))
    obra.lancar("quadro", 0.2, 3.0, nome_qd="QD-1", fases="Bifásico")
    obra.lancar("tomada", 6.0, 3.8, "C1")
    antes = len(obra.p.elementos)
    res = ed.lancar_automatico(obra.p, obra.cat)
    assert len(obra.p.elementos) == antes and any("C1" in a for a in res["avisos"])
    assert not fiacao.calcular_fiacao(obra.p, obra.cat).continuidade["C1"].ligado


def test_trecho_longo_sai_inteiro_e_a_fiacao_avisa(obra):
    obra.lancar("quadro", 0, 0, nome_qd="QD-1", fases="Bifásico")
    obra.lancar("luz_teto", 40, 0, "C1")
    ed.lancar_automatico(obra.p, obra.cat)
    assert len(obra.p.eletrodutos) == 1 and len(obra.p.elementos) == 2
    f = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert f.continuidade["C1"].ligado and any(a.codigo == "trecho-longo" for a in f.avisos)


def test_sem_quadro_no_pavimento_avisa(obra):
    obra.lancar("tomada", 1, 1, "C1")
    res = ed.lancar_automatico(obra.p, obra.cat)
    assert res["eletrodutos"] == 0 and any("quadro" in a.lower() for a in res["avisos"])


# relação de cabos ----------------------------------------------------------------
def test_relacao_de_cabos_soma_trechos_por_funcao_e_secao(obra):
    qd, luz, (s,), d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    r = cabos.relacao(obra.p, obra.cat)
    m1, m2 = ed.comprimento(obra.p, d_qd), ed.comprimento(obra.p, d_s)
    linhas = [l for l in r.trechos if l.circuito == "C1"]
    assert len(linhas) == 6 and all(l.secao == 1.5 and l.tipo for l in linhas)
    total = {(t.funcao, t.secao): t.liquido for t in r.totais}
    assert total[("fase", 1.5)] == pytest.approx(m1 + m2) and total[("neutro", 1.5)] == pytest.approx(m1)
    assert total[("retorno", 1.5)] == pytest.approx(m2) and total[("PE", 1.5)] == pytest.approx(m1 + m2)
    t = next(t for t in r.totais if t.funcao == "fase")
    assert t.compra == pytest.approx(t.liquido * 1.15)


def test_circuito_sem_eletroduto_fica_no_total_estimado_a_parte(obra):
    uma_lampada(obra, ["Simples"])
    obra.lancar("tomada", 8, 2, "C2")
    r = cabos.relacao(obra.p, obra.cat)
    assert any(l.circuito == "C2" and l.estimado for l in r.estimados)
    assert not any(l.circuito == "C2" for l in r.trechos)
    csv = cabos.csv(r)
    assert "estimado" in csv and "C1" in csv


def test_alimentador_entra_na_relacao_com_o_comprimento_informado(obra):
    uma_lampada(obra, ["Simples"])
    el.alterar_quadro(obra.p, "QD-2", fases=2, pai="QD-1", comprimento=25)
    r = cabos.relacao(obra.p, obra.cat)
    alim = [l for l in r.alimentadores if l.circuito == "Alimentador QD-2"]
    assert sorted(l.funcao for l in alim) == ["PE", "fase", "fase", "neutro"] and all(l.metros == 25 for l in alim)


def test_salvar_e_reabrir_leva_eletrodutos_e_comandos(tmp_path, obra):
    casa_automatica(obra)
    ed.lancar_automatico(obra.p, obra.cat)
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    p = ebim.abrir(tmp_path / "a.ebim")
    assert p.para_dict() == obra.p.para_dict() and p.eletrodutos and p.comandos


def test_editar_eletroduto_automatico_faz_dele_um_manual_que_o_relancamento_mantem(obra):
    casa_automatica(obra)
    ed.lancar_automatico(obra.p, obra.cat)
    d = next(d for d in obra.p.eletrodutos if d.automatico)
    ed.definir_diametro(obra.p, d.id, 32)
    assert not obra.p.eletroduto(d.id).automatico
    ed.lancar_automatico(obra.p, obra.cat)
    assert obra.p.eletroduto(d.id) is not None and obra.p.eletroduto(d.id).diametro == 32


def test_comprimento_estimado_nunca_entra_no_total(obra):
    uma_lampada(obra, ["Simples"])                                   # C1 traçado em 1,5
    obra.lancar("tomada", 8, 2, "C2")                                # C2 em 2,5, sem eletroduto
    r = cabos.relacao(obra.p, obra.cat)
    assert {l.secao for l in r.estimados} == {2.5}
    assert {t.secao for t in r.totais} == {1.5}


def test_pe_sai_com_a_secao_do_pe_e_nao_a_da_fase(obra):
    uma_lampada(obra, [])
    el.alterar_circuito(obra.p, "C1", secao_manual=25.0)
    r = cabos.relacao(obra.p, obra.cat)
    assert {(l.funcao, l.secao) for l in r.trechos} == {("fase", 25.0), ("neutro", 25.0), ("PE", 16.0)}


# comprimento do traçado no cálculo ------------------------------------------------
def comprimento_no_calculo(obra, nome):
    from eletricabim.calculo.do_projeto import entradas
    return next(c for c in entradas(obra.p, obra.cat)[1] if c.nome == nome)


def test_queda_de_tensao_usa_o_comprimento_do_tracado_passando_pelo_interruptor(obra):
    _, _, _, d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    c = comprimento_no_calculo(obra, "C1")
    esperado = ed.comprimento(obra.p, d_qd) + 2 * ed.comprimento(obra.p, d_s)      # vai e volta da descida
    assert c.comprimento == pytest.approx(esperado) and not c.comprimento_estimado
    r = calcular_projeto(obra.p, obra.cat)
    assert "comprimento-estimado" not in {a.codigo for a in r.circuitos["C1"].avisos}


def test_com_paralelos_o_caminho_segue_a_cadeia(obra):
    _, _, _, d_qd, (d1, d2) = uma_lampada(obra, ["Paralelo", "Paralelo"])
    m, a, b = (ed.comprimento(obra.p, d) for d in (d_qd, d1, d2))
    assert comprimento_no_calculo(obra, "C1").comprimento == pytest.approx(m + a + (a + b) + b)


def test_comprimento_informado_manda_e_circuito_incompleto_continua_estimado(obra):
    uma_lampada(obra, ["Simples"])
    obra.lancar("tomada", 8, 2, "C2")                                # sem eletroduto
    assert comprimento_no_calculo(obra, "C2").comprimento_estimado
    el.alterar_circuito(obra.p, "C1", comprimento=33.0)
    c = comprimento_no_calculo(obra, "C1")
    assert c.comprimento == 33.0 and not c.comprimento_estimado


def test_relacao_diz_se_o_comprimento_fora_do_total_foi_informado_ou_estimado(obra):
    uma_lampada(obra, ["Simples"])
    obra.lancar("tomada", 8, 2, "C2")
    el.alterar_circuito(obra.p, "C2", comprimento=20.0)
    r = cabos.relacao(obra.p, obra.cat)
    assert {(l.origem, l.metros) for l in r.estimados} == {("informado", 20.0)}


def test_atalho_novo_nao_deixa_trecho_sem_pe(obra):
    """Achado no teste pela tela: um eletroduto direto quadro-interruptor deixava o trecho do retorno sem PE."""
    qd, luz, (s,), d_qd, (d_s,) = uma_lampada(obra, ["Simples"])
    atalho = obra.duto(qd, s)
    assert obra.fios(atalho) == {"fase": 1, "PE": 1}
    assert obra.fios(d_s) == {"retorno": 1, "PE": 1}
    _migrar(obra)
    r = calcular_projeto(obra.p, obra.cat)
    assert r.circuitos["C1"].valido and "trecho-sem-pe" not in {a.codigo for a in r.avisos}


def test_atalho_ate_um_paralelo_mantem_pe_nos_outros_trechos(obra):
    qd, luz, (s1, s2), d_qd, (d1, d2) = uma_lampada(obra, ["Paralelo", "Paralelo"])
    obra.duto(qd, s1)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    for duto, fios in r.por_duto.items():
        for nome in {c.circuito for c in fios}:
            assert [c.funcao for c in fios if c.circuito == nome].count("PE") == 1, duto
    assert "trecho-sem-pe" not in {a.codigo for a in r.avisos}


# o eletroduto acompanha o ponto movido ------------------------------------------
def _luz_e_tomada(obra):
    a = obra.lancar("luz_teto", 0, 0)
    b = obra.lancar("tomada", 3, 2)
    return a, b, obra.duto(a, b)


def _sem_diagonal(obra, d):
    q = ed.pontos(obra.p, d)
    for a, b in zip(q, q[1:]):
        assert a[:2] == pytest.approx(b[:2]) or a[2] == pytest.approx(b[2]), q


def test_descida_acompanha_o_ponto_movido(obra):
    a, b, d = _luz_e_tomada(obra)
    antes = ed.comprimento(obra.p, d)
    op.mover(obra.p, obra.cat, [b.id], 1, 0)
    assert d.vertices == [[4.0, 2.0, 2.8]]
    assert ed.comprimento(obra.p, d) == pytest.approx(antes + (20 ** 0.5 - 13 ** 0.5))


def test_vertice_manual_longe_das_caixas_nao_se_mexe(obra):
    a = obra.lancar("luz_teto", 0, 0)
    b = obra.lancar("tomada", 3, 2)
    d = obra.duto(a, b, meio=[(1, 1, 2.8), (3, 2, 2.8)])
    op.mover(obra.p, obra.cat, [b.id], 1, 0)
    assert d.vertices == [[1.0, 1.0, 2.8], [4.0, 2.0, 2.8]]


def test_descida_acompanha_a_parede_arrastada(obra):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (5, 0))
    luz = obra.lancar("luz_teto", 1, 2)
    tom = obra.lancar("tomada", 3, 0.1)
    d = obra.duto(luz, tom)
    antes = (tom.x, tom.y)
    op.mover_ponta(obra.p, w.id, 1, (5, 1))
    assert (tom.x, tom.y) != pytest.approx(antes)
    assert d.vertices[-1][:2] == pytest.approx([tom.x, tom.y])
    _sem_diagonal(obra, d)


@pytest.mark.parametrize("altura_inicial", [1.1, 0.3])
def test_mudar_altura_nao_cria_diagonal(obra, altura_inicial):
    op.nova_parede(obra.p, obra.pav, (0, 0), (5, 0))
    a = obra.lancar("tomada", 1, 0.1)
    b = obra.lancar("tomada", 3, 0.1)
    op.alterar_params(obra.p, obra.cat, [b.id], {"altura": altura_inicial})
    d = obra.duto(a, b)
    op.alterar_params(obra.p, obra.cat, [b.id], {"altura": 2.0})
    _sem_diagonal(obra, d)


def test_desfazer_devolve_o_percurso(obra):
    from eletricabim.modelo.documento import Documento
    _, b, d = _luz_e_tomada(obra)
    ident, antes = d.id, [list(v) for v in d.vertices]
    doc = Documento(obra.p)
    doc.executar("mover", lambda p: op.mover(p, obra.cat, [b.id], 1, 0))
    doc.desfazer()
    assert next(x for x in doc.projeto.eletrodutos if x.id == ident).vertices == antes


# achados da revisão da 0.2.0a3 ---------------------------------------------------
@pytest.mark.parametrize("acao", ["mover", "girar"])
def test_levar_as_duas_caixas_juntas_nao_deixa_diagonal(obra, acao):
    op.nova_parede(obra.p, obra.pav, (0, 0), (5, 0))
    luz = obra.lancar("luz_teto", 1, 2)
    tom = obra.lancar("tomada", 3, 0.1)
    d = obra.duto(luz, tom)
    if acao == "mover":
        op.mover(obra.p, obra.cat, [luz.id, tom.id], 0.5, 0.3)
    else:
        op.girar(obra.p, obra.cat, [luz.id, tom.id], (2, 1), 15)
    _sem_diagonal(obra, d)
    assert d.vertices[-1][:2] == pytest.approx([tom.x, tom.y])


@pytest.mark.parametrize("primeiro, segundo", [(("b", 0.3), ("a", 1.1)), (("a", 1.1), ("a", 0.5))])
def test_igualar_e_separar_alturas_na_mesma_parede_nao_cria_diagonal(obra, primeiro, segundo):
    op.nova_parede(obra.p, obra.pav, (0, 0), (5, 0))
    pts = {"a": obra.lancar("tomada", 1, 0.1), "b": obra.lancar("tomada", 3, 0.1)}
    op.alterar_params(obra.p, obra.cat, [pts["b"].id], {"altura": 1.1})
    d = obra.duto(pts["a"], pts["b"])
    for nome, h in (primeiro, segundo):
        op.alterar_params(obra.p, obra.cat, [pts[nome].id], {"altura": h})
        _sem_diagonal(obra, d)


def test_mudar_a_cota_do_piso_leva_os_eletrodutos(obra):
    _, _, d = _luz_e_tomada(obra)
    antes = ed.comprimento(obra.p, d)
    op.alterar_cota(obra.p, obra.pav, 3.0)
    assert ed.comprimento(obra.p, d) == pytest.approx(antes)
    _sem_diagonal(obra, d)


def test_excluir_pavimento_com_eletroduto_e_comando_nao_quebra_o_calculo(obra):
    novo = op.novo_pavimento(obra.p, "Superior", 3.0)
    terreo, obra.pav = obra.pav, novo.id
    uma_lampada(obra, ["Simples"])
    op.excluir_pavimento(obra.p, novo.id)
    assert obra.p.eletrodutos == [] and obra.p.comandos == []
    calcular_projeto(obra.p, obra.cat)
    cabos.relacao(obra.p, obra.cat)


def test_luz_comandada_em_circuito_3f_leva_pe_a_caixa_do_interruptor(obra):
    qd = obra.lancar("quadro", 0, 0, nome_qd="QD-1", fases="Trifásico")
    luz = obra.lancar("luz_teto", 3, 2, "C1")
    s = obra.lancar("interruptor", 3, 4)
    obra.duto(qd, luz)
    descida = obra.duto(luz, s)
    ed.vincular_comando(obra.p, obra.cat, [luz.id, s.id])
    el.alterar_circuito(obra.p, "C1", ligacao="3F")
    assert obra.fios(descida) == {"PE": 1}
