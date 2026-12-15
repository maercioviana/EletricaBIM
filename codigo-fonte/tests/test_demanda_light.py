# SPDX-License-Identifier: GPL-3.0-or-later
"""Demanda da entrada pela Light. Os gabaritos são os exemplos oficiais do RECON-BT 2026 (p. 91 e 101 a 106)."""
import pytest

from eletricabim.calculo import demanda_light as dl
from eletricabim.calculo.circuitos import ErroCalculo
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.projeto import Projeto

AR, MOTOR = "Ar-condicionado (janela, split)", "Motor ou bomba"


def perto(v, tol=0.011):
    return pytest.approx(v, abs=tol)


def test_exemplo_oficial_residencial_caso_1():
    r = dl.calcular(dl.PADRAO, 70, 2.5, {"Chuveiro": [4.4], "Torneira elétrica": [3.25], AR: [0.584] * 2, MOTOR: [1.52]})
    assert [r.parcelas[k] for k in range(1, 7)] == [perto(v) for v in (1.88, 7.65, 1.17, 0, 1.52, 0)]
    assert r.demanda == perto(12.22) and r.instalada == perto(12.84) and r.instalada_kw == perto(11.81)


def test_exemplo_oficial_residencial_caso_2_com_carga_minima():
    r = dl.calcular(dl.PADRAO, 300, 6.0, {"Chuveiro": [4.4] * 3, "Torneira elétrica": [3.25] * 2, "Sauna": [9.0],
                                          AR: [0.584] * 2 + [0.877] * 3, MOTOR: [1.52, 0.87, 0.66]})
    assert [r.parcelas[k] for k in (1, 2, 3, 5)] == [perto(v) for v in (4.80, 23.12, 2.66, 1.93)]
    assert r.demanda == perto(32.51, 0.02) and any("carga mínima de 9,00" in a for a in r.avisos)


def test_exemplos_oficiais_nao_residenciais():
    loja = dl.calcular("Loja", 180, 8.2, {"Chuveiro": [4.4], AR: [1.989] * 2})
    assert loja.demanda == perto(14.94)
    escola = dl.calcular("Escola", 1250, 53.0, {"Chuveiro": [4.4] * 8, "Ar-condicionado central": [49.54],
                                                MOTOR: [6.02, 4.04]})
    assert escola.parcelas[1] == perto(30.10) and escola.demanda == perto(105.85, 0.02)


def test_exemplos_oficiais_de_apartamento_e_de_condominio():
    ap = dl.calcular(dl.PADRAO, 80, 3.5, {"Chuveiro": [4.4], "Torneira elétrica": [3.25], AR: [0.584] * 2})
    assert ap.demanda == perto(11.32)
    servico = dl.calcular("Garagem, área de serviço (residencial)", 110, 3.0, {"Chuveiro": [4.4], MOTOR: [2.7, 4.04]})
    assert servico.demanda == perto(11.86)


def test_exemplos_oficiais_de_motores():
    sete = dl.calcular("Loja", 0, 0, {MOTOR: [6.02] * 4 + [4.04, 2.70, 1.52]})
    assert sete.parcelas[5] == perto(15.25)
    desiguais = dl.calcular("Loja", 0, 0, {MOTOR: [48.73, 6.02]})
    assert desiguais.parcelas[5] == perto(48.73)                 # vale o maior motor


def test_limites_das_tabelas():
    assert dl.progressiva(12, dl.ATIVIDADES[dl.PADRAO][1]) == pytest.approx(5.07 + 0.48)
    assert dl.calcular(dl.PADRAO, 0, 0, {AR: [1.0] * 5}).parcelas[3] == perto(3.5)
    assert dl.calcular("Loja", 0, 0, {AR: [1.0] * 5}).parcelas[3] == perto(5.0)
    assert dl.calcular("Loja", 0, 0, {"Chuveiro": [1.0] * 30}).parcelas[2] == perto(9.0)
    assert dl.calcular("Loja", 0, 0, {"Equipamento médico": [30.0, 90.0]}).parcelas[6] == perto(90.0)
    assert any("Tabela 6.8" in a for a in dl.calcular("Loja", 0, 0, {MOTOR: [1.0] * 11}).avisos)


@pytest.mark.parametrize("args", [("Padaria", 1, 1, {}), ("Loja", -1, 1, {}), ("Loja", 1, float("nan"), {}),
                                  ("Loja", 1, 1, {"Foguete": [1.0]})])
def test_dados_impossiveis_sao_recusados(args):
    with pytest.raises(ErroCalculo):
        dl.calcular(*args)


@pytest.fixture
def casa(projeto, catalogo):
    pav = projeto.pavimentos[0].id
    for a, b in [((0, 0), (10, 0)), ((10, 0), (10, 7)), ((10, 7), (0, 7)), ((0, 7), (0, 0))]:
        op.nova_parede(projeto, pav, a, b)
    for x, nome, tipo, va in ((1, "C1", "luz_teto", 500), (2, "C2", "tomada", 2000), (3, "C3", "tomada_alta", 4400)):
        e = op.novo_elemento(projeto, catalogo, tipo, pav, x, 3, {"potencia": va})
        el.atribuir(projeto, catalogo, [e.id], nome)
    return projeto


def test_pelo_projeto_a_carga_sem_classe_entra_inteira_e_avisa(casa, catalogo):
    r = dl.do_projeto(casa, catalogo)
    assert r.area == perto(9.85 * 6.85, 0.01)
    assert r.parcelas[1] == perto(1.875) and r.sem_classe == perto(4.4) and r.demanda == perto(6.275)
    assert any("sem classe" in a for a in r.avisos)


def test_classe_e_area_ficam_no_arquivo_e_mudam_a_conta(casa, catalogo):
    el.alterar_circuito(casa, "C3", classe_carga="Chuveiro")
    casa.demanda = dict(casa.demanda, light={"atividade": dl.PADRAO, "area": 100.0})
    lido = Projeto.de_dict(casa.para_dict(), {})
    r = dl.do_projeto(lido, catalogo)
    assert (r.parcelas[2], r.sem_classe) == (perto(4.4), 0) and r.area == 100
    assert r.grupos[0].instalada == perto(3.0)                   # 0,030 × 100
    assert "DEMANDA DA ENTRADA" in "\n".join(dl.texto(r))
    el.definir_demanda(lido, norma="outra")                      # os parâmetros gerais não apagam os da Light
    assert lido.demanda["light"]["area"] == 100.0
    el.alterar_circuito(lido, "C3", classe_carga=dl.RESERVA)
    assert dl.do_projeto(lido, catalogo).parcelas[2] == 0


def test_classe_desconhecida_e_recusada(casa):
    with pytest.raises(op.ErroOperacao):
        el.alterar_circuito(casa, "C3", classe_carga="Foguete")
