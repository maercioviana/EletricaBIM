# SPDX-License-Identifier: GPL-3.0-or-later
"""O que as duas revisões independentes da 0.2.0a16 acharam."""
import math

import pytest

from eletricabim.arquivos import ebim
from eletricabim.calculo import fiacao
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.modelo import dividir_caixa as dc
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import vistas
from obra import Obra
from test_portas_edicao import copiar_e_conferir


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


# 1 -- a porta copiada para a parede oposta, longe ao longo da parede --------------------------

@pytest.mark.parametrize("dobradica", ["inicio", "fim"])
@pytest.mark.parametrize("distancia, anda, graus", [(4.0, 5.0, 0.0), (1.2, 2.0, 0.0), (3.0, 4.0, 30.0)])
def test_porta_na_parede_oposta_e_o_reflexo_mesmo_andando_muito(obra, distancia, anda, graus, dobradica):
    t = math.radians(graus)

    def q(x, y):
        return (x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t))
    w = op.nova_parede(obra.p, obra.pav, q(0, 0), q(8, 0))
    w2 = op.nova_parede(obra.p, obra.pav, q(8, distancia), q(0, distancia))
    porta = op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.9, 2.1, 0.0, 1, dobradica, "1_folha")
    copiar_e_conferir(obra, w, porta, w2, q(1.0 + anda, distancia), graus)


def test_porta_noutra_parede_da_mesma_linha_continua_em_fila(obra):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (3, 0))
    w2 = op.nova_parede(obra.p, obra.pav, (4, 0), (8, 0))
    porta = op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0, 1, "inicio", "1_folha")
    copiar_e_conferir(obra, w, porta, w2, (6.0, 0.0), 90.0)


# 2 -- cada corte com a sua letra ---------------------------------------------------------------

def corte(obra, x=3.0):
    return vistas.nova(obra.p, "corte", "", opcoes={"x1": x, "y1": -1.0, "x2": x, "y2": 5.0})


def test_duplicar_um_corte_da_letra_e_nome_novos(obra):
    a = corte(obra)
    b = vistas.duplicar(obra.p, a.id)
    assert (vistas.opcao(b, "letra"), b.nome) == ("B", "Corte B")
    assert vistas.opcao(a, "letra") == "A"


def test_letra_repetida_e_recusada_e_o_nome_de_fabrica_acompanha_a_letra(obra):
    a, b = corte(obra), corte(obra, 4.0)
    with pytest.raises(op.ErroOperacao):
        vistas.alterar(obra.p, b.id, opcoes={"letra": "A"})
    assert vistas.opcao(b, "letra") == "B"
    vistas.alterar(obra.p, b.id, opcoes={"letra": "F"})
    assert b.nome == "Corte F"
    vistas.alterar(obra.p, a.id, nome="Pela cozinha")
    vistas.alterar(obra.p, a.id, opcoes={"letra": "K"})
    assert a.nome == "Pela cozinha"


# 3 -- o corte com paredes em mais de uma camada ------------------------------------------------

def test_parede_cortada_nao_pega_a_camada_da_primeira(obra):
    primeira, = obra.paredes(((0, 0), (0, 4)))
    obra.paredes(((6, 0), (6, 4)))
    op.nova_camada(obra.p, "Demolir", "#ff0000")
    primeira.camada = "Demolir"
    v = vistas.nova(obra.p, "corte", "", opcoes={"x1": -1.0, "y1": 2.0, "x2": 7.0, "y2": 2.0},
                    camadas={"Demolir": True})
    cheios = [t for t in desenho_vistas.cena_da_vista(obra.p, obra.cat, v, 50, "médio") if t.extra.get("cortado")]
    assert len(cheios) == 2 and {t.camada for t in cheios} == {"Paredes"}


# 4 -- «Dividir caixa» em projeto antigo --------------------------------------------------------

def test_dividir_nao_deixa_o_ponto_de_luz_sem_eletroduto(obra):
    obra.sala(0, 0, 4, 4)
    quadro = obra.quadro(0.2, 2.0)
    luz = obra.lancar("luz_teto", 2, 2, "C1")
    outros = [quadro, obra.lancar("tomada", 1.0, 3.8, "C1"), obra.lancar("tomada", 3.0, 3.8, "C1")]
    ids = []
    for e in outros:
        d = obra.liga(e, luz, "C1")
        d.circuito = ""                                    # como num trecho antigo, misto
        ids.append(d.id)
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match="sem nenhum eletroduto"):
        dc.aplicar(obra.p, obra.cat, luz.id, (2.8, 2.0), ids)
    assert obra.p.para_dict() == antes


# 5 -- arquivo mexido à mão ---------------------------------------------------------------------

@pytest.mark.parametrize("lista, campo", [("eletrodutos", "origem"), ("eletrodutos", "destino"),
                                          ("eletrodutos", "pav"), ("aberturas", "parede")])
def test_ligacao_quebrada_no_arquivo_e_recusada(obra, tmp_path, lista, campo):
    sul = obra.sala(0, 0, 4, 3)[0]
    op.nova_abertura(obra.p, sul.id, "porta", 1.5, 0.9, 2.1, 0.0)
    a, b = obra.lancar("luz_teto", 1, 1, "C1"), obra.lancar("luz_teto", 3, 1, "C1")
    obra.liga(a, b, "C1")
    ebim.salvar(obra.p, tmp_path / "bom.ebim")
    assert ebim.abrir(tmp_path / "bom.ebim").eletrodutos
    setattr(getattr(obra.p, lista)[0], campo, "nao-existe")
    ebim.salvar(obra.p, tmp_path / "x.ebim")
    with pytest.raises(ebim.ErroArquivo):
        ebim.abrir(tmp_path / "x.ebim")


@pytest.mark.parametrize("opcoes", [{"giro": "x"}, {"corte": "alto"}, {"paredes": 3}])
def test_isometrico_estragado_no_arquivo_e_recusado(obra, tmp_path, opcoes):
    obra.sala(0, 0, 4, 3)
    v = vistas.nova(obra.p, "isometrica", obra.pav)
    v.opcoes = opcoes
    ebim.salvar(obra.p, tmp_path / "x.ebim")
    with pytest.raises(ebim.ErroArquivo):
        ebim.abrir(tmp_path / "x.ebim")


# 6 -- interruptor inteligente não apaga o lembrete de uma luz esquecida ------------------------

def test_luz_sem_interruptor_ainda_e_lembrada_com_interruptor_inteligente_no_comodo(obra):
    obra.sala(0, 0, 6, 4)
    luzes = [obra.lancar("luz_teto", x, 2.0, "C1") for x in (2.0, 4.0)]
    quadro = obra.quadro(0.15, 2.0)
    obra.liga(quadro, luzes[0], "C1")
    obra.liga(luzes[0], luzes[1], "C1")
    obra.lancar("interruptor_inteligente", 3.0, 0.15)
    avisos = fiacao.calcular_fiacao(obra.p, obra.cat).avisos
    assert not [a for a in avisos if a.codigo == "luz-sem-comando"]
    (lembrete,) = {a.texto for a in avisos if a.codigo == "luz-no-inteligente"}
    assert "interruptor inteligente" in lembrete and "confira" in lembrete.lower()
