# SPDX-License-Identifier: GPL-3.0-or-later
"""Criação automática de circuitos: tensão do ponto, quadro sem fases suficientes e carga acima de 10 A."""
import pytest

from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import operacoes as op


@pytest.fixture
def lancar(projeto, catalogo):
    pav = projeto.pavimentos[0].id

    def novo(tipo, x=1.0, **params):
        return op.novo_elemento(projeto, catalogo, tipo, pav, x, 1.0, params)
    novo.quadro = lambda fases="Bifásico": novo("quadro", 0.0, nome_qd="QD-1", fases=fases)
    return novo


def codigos(projeto, catalogo):
    return [a.codigo for a in calcular_projeto(projeto, catalogo).avisos]


@pytest.mark.parametrize("tipo", ["tomada", "luz_teto"])
def test_ponto_de_220_v_fica_entre_fases(projeto, catalogo, lancar, tipo):
    lancar.quadro()
    e220 = lancar(tipo, 1, tensao="220", potencia=600)
    e127 = lancar(tipo, 2, tensao="127", potencia=600)
    el.auto_circuitar(projeto, catalogo)
    c220, c127 = (el.circuito(projeto, e.params["circuito"]) for e in (e220, e127))
    assert (c220.ligacao, c220.fases, c127.ligacao) == ("F-F", "AB", "F-N")
    assert calcular_projeto(projeto, catalogo).circuitos[c220.nome].tensao == 220
    assert "tensao-incompativel" not in codigos(projeto, catalogo)


def test_220_v_em_sistema_220_380_continua_fase_e_neutro(projeto, catalogo, lancar):
    lancar.quadro("Trifásico")
    el.definir_config(projeto, sistema="220/380")
    e = lancar("tomada", tensao="220")
    el.auto_circuitar(projeto, catalogo)
    assert el.circuito(projeto, e.params["circuito"]).ligacao == "F-N"


def test_quadro_de_uma_fase_nao_impede_os_outros_circuitos(projeto, catalogo, lancar):
    lancar.quadro("Monofásico")
    luz, chuveiro = lancar("luz_teto", 1), lancar("tomada_alta", 2, tensao="220", potencia=5500)
    assert len(el.auto_circuitar(projeto, catalogo)) == 1
    assert luz.params["circuito"] and not chuveiro.params["circuito"]
    avisos = calcular_projeto(projeto, catalogo).avisos
    achado = next(a for a in avisos if a.codigo == "ponto-sem-fase")
    assert achado.gravidade == "erro" and achado.itens == (chuveiro.id,)
    assert el.auto_circuitar(projeto, catalogo) == []


def test_carga_acima_de_10_a_tem_circuito_proprio(projeto, catalogo, lancar):
    lancar.quadro()
    leves = [lancar("tomada", x, potencia=100) for x in (1, 3)]
    pesada = lancar("tomada", 2, potencia=1500)                    # 11,8 A em 127 V, entre as leves
    no_limite = lancar("tomada", 4, potencia=1270)                 # 10,0 A: não passa de 10 A
    pesada220 = lancar("tomada", 5, potencia=1500, tensao="220")   # 6,8 A em 220 V
    leve220 = lancar("tomada", 6, potencia=100, tensao="220")
    el.auto_circuitar(projeto, catalogo)
    nome = pesada.params["circuito"]
    assert el.pontos_de(projeto, catalogo, nome) == [pesada]
    assert leves[0].params["circuito"] == leves[1].params["circuito"] == no_limite.params["circuito"]
    assert pesada220.params["circuito"] == leve220.params["circuito"]
    assert "carga-sem-circuito-proprio" not in codigos(projeto, catalogo)


def test_avisa_carga_acima_de_10_a_dividindo_circuito(projeto, catalogo, lancar):
    lancar.quadro()
    a, b = lancar("tomada", 1, potencia=1500), lancar("tomada", 2, potencia=100)
    el.atribuir(projeto, catalogo, [a.id, b.id], "C1")
    avisos = [x for x in calcular_projeto(projeto, catalogo).avisos if x.codigo == "carga-sem-circuito-proprio"]
    assert [(x.local, x.itens) for x in avisos] == [("C1", (a.id,))]
