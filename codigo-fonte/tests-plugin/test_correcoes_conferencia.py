"""Os quatro problemas apontados na conferência de 26/11/2026 (mais o DR acima da série)."""
import math

import pytest

import circuitos as cc


# 1 -- tensão 380 V no formulário do circuito -------------------------------
def test_salvar_circuito_de_380_mantem_380(montar):
    painel = montar([(7600, 380)])
    painel.tab.selectRow(0)
    assert painel.f_tensao.currentText() == "380"
    painel.salvar()
    assert painel.circuitos[0]["tensao"] == 380


# 2 -- disjuntor geral acima da série ----------------------------------------
def quadro_200A():
    return cc.protecoes_quadro([{"nome": "C1", "carga": 44000, "ligacao": "F-N", "fase": "A", "tensao": 220}], 1,
                               {"idr_geral": True}, fator_demanda=1.0)


def test_geral_acima_da_serie_fica_invalido_com_aviso():
    r = quadro_200A()
    assert r["disjuntor_geral"] is None
    assert r["idr_geral"]["in"] is None
    assert len(r["avisos"]) == 1 and "200" in r["avisos"][0] and "125" in r["avisos"][0]


def test_idr_geral_nao_e_cortado_em_100():
    r = cc.protecoes_quadro([{"nome": "C1", "carga": 24200, "ligacao": "F-N", "fase": "A", "tensao": 220}], 1,
                            {"idr_geral": True}, fator_demanda=1.0)          # 110 A -> geral 125 A
    assert r["disjuntor_geral"] == 125
    assert r["idr_geral"]["in"] is None
    assert any("DR" in a for a in r["avisos"])


def test_geral_dentro_da_serie_nao_tem_aviso():
    r = cc.protecoes_quadro([{"nome": "C1", "carga": 8800, "ligacao": "F-N", "fase": "A", "tensao": 220}], 1,
                            fator_demanda=1.0)
    assert r["disjuntor_geral"] == 40 and r["avisos"] == []


# 3 -- circuito sem solução ---------------------------------------------------
@pytest.mark.parametrize("carga,cfg", [(40000, None), (22000, {"temp": 55, "agrup": 9})])
def test_circuito_sem_disjuntor_possivel_e_invalido_com_um_aviso(carga, cfg):
    r = cc.dimensionar_circuito(carga, "F-N", 220, "TUE", 15, cfg=cfg)
    assert r["valido"] is False
    assert r["disjuntor"] is None
    assert len(r["avisos"]) == 1 and r["avisos"][0].startswith("INVÁLIDO")


def test_so_a_queda_de_tensao_falha_mantem_disjuntor_de_serie_mas_invalida():
    r = cc.dimensionar_circuito(2200, "F-N", 220, "TUG", 2000)
    assert r["valido"] is False
    assert r["disjuntor"] == 10 and r["ib"] <= r["disjuntor"] <= r["iz"]
    assert len(r["avisos"]) == 1 and "queda" in r["avisos"][0]


def test_circuito_normal_e_valido():
    r = cc.dimensionar_circuito(5500, "F-F", 220, "TUE", 15)
    assert r["valido"] is True and r["avisos"] == []
    assert r["ib"] <= r["disjuntor"] <= r["iz"]


def test_dr_de_circuito_nao_e_cortado_em_100():
    c = {"nome": "C1", "qd": "QD-1", "tipo": "TUE", "ligacao": "F-N", "fase": "A", "local": "Banheiro",
         "ib": 110.0, "disjuntor": 125}
    d = cc.planejar_dr([c])["C1"]
    assert d["dr"] and d["in"] is None


def test_circuito_invalido_nao_aparece_como_ok_na_simulacao():
    c = {"nome": "C1", "carga": 40000, "ligacao": "F-N", "fase": "A", "tensao": 220, "tipo": "TUE",
         "disjuntor": None, "valido": False}
    assert cc.simular([c], nf=1)["estados"]["C1"]["estado"] == "invalido"


# 4 -- ramal de entrada --------------------------------------------------------
def test_ramal_em_rede_220_380():
    import entrada
    r = entrada.dimensionar("Outra", 30.0, 1.0, "Trifásico", rede="220/380 V")
    assert r["corrente"] == pytest.approx(30000 / (3 * 220))
    assert r["tensao"] == "380"
    assert "220/380 V" in entrada.texto_relatorio(r)


def test_ramal_monofasico_220_380():
    import entrada
    r = entrada.dimensionar("Outra", 8.0, 1.0, "Monofásico", rede="220/380 V")
    assert r["corrente"] == pytest.approx(8000 / 220) and r["tensao"] == "220"


def test_ramal_sem_rede_usa_a_tabela_e_informa():
    import entrada
    r = entrada.dimensionar("Outra", 30.0, 1.0, "Trifásico")
    assert r["corrente"] == pytest.approx(30000 / (3 * 127)) and r["tensao"] == "220"
    assert r["rede"] == "127/220 V"
    assert any("tensão da rede" in a for a in r["avisos"])


def test_dialogo_do_ramal_deixa_escolher_a_rede(qapp):
    import importlib.util
    import sys
    import types
    # o diálogo vive no __init__ do plugin, que importa core.history e tools.base do IngeTrazo
    for nome, attrs in {"core": {}, "core.history": {"Command": object}, "tools": {},
                        "tools.base": {"Tool": object}}.items():
        m = types.ModuleType(nome)
        m.__dict__.update(attrs)
        sys.modules.setdefault(nome, m)
    from conftest import PLUGIN
    spec = importlib.util.spec_from_file_location("plugin_eletrica", PLUGIN + "/__init__.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    dlg = mod.DialogRamal(None, None)
    dlg.rede.setCurrentText("220/380 V")
    dlg.carga.setValue(30.0)
    dlg.calcular()
    assert dlg.res["rede"] == "220/380 V" and dlg.res["tensao"] == "380"


# telas e relatórios com circuito e quadro inválidos ---------------------------
def test_telas_e_relatorios_suportam_resultado_invalido(montar):
    import circ_ui
    import pranchas
    painel = montar([(40000, 220), (5500, 220)])
    inv = next(c for c in painel.circuitos if c["nome"] == "C1")
    assert inv["valido"] is False and inv["disjuntor"] is None
    col = painel.COLS.index("Disj. A")
    linha = painel.circuitos.index(inv)
    assert painel.tab.item(linha, col).text() == "INVÁLIDO"
    painel.tab.selectRow(linha)
    painel.salvar()

    prot = cc.protecoes_quadro(painel.circuitos, 3, painel.cfg, fator_demanda=1.0)
    assert prot["disjuntor_geral"] is None
    textos = [circ_ui.DialogProtecoes.texto(painel, painel.cfg)]
    assert "INVÁLIDO" in textos[0]
    textos.append(cc.csv(painel.circuitos, painel.dr))
    assert "INVÁLIDO" in textos[1]
    circ_ui.DialogQuadro(painel)
    circ_ui.DialogSimulacao(painel)
    mat = circ_ui.DialogMateriais(painel)
    descricoes = [d for _, itens in mat.secoes for d, *_ in itens]
    assert descricoes and not any("None" in d for d in descricoes)
    avisos = mat.rel.lista_materiais(painel.m, painel.circuitos, painel.dr, painel.cfg)[1]
    assert any("C1" in a for a in avisos)
    circ_ui.DialogDesenhoQuadro(painel)
    for img, _ in (pranchas.renderizar_unifilar(painel.circuitos, painel.dr, prot),
                   mat.rel.renderizar_quadro("QD-1", painel.circuitos, painel.dr, prot, 3, "220 V")):
        assert not img.isNull()
    assert cc.txt_a(None) == "INVÁLIDO" and cc.txt_a(40) == "40 A"


def test_ajuste_manual_incoerente_marca_invalido(montar):
    painel = montar([(5500, 220)])
    painel.tab.selectRow(0)
    painel.f_disj.setCurrentText("10")
    painel.salvar()
    c = painel.circuitos[0]
    assert c["valido"] is False and c["avisos"]
