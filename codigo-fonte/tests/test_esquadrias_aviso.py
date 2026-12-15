# SPDX-License-Identifier: GPL-3.0-or-later
"""Aviso de interruptor atrás da folha da porta (critério de projeto)."""
import pytest

from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import esquadrias, paredes
from eletricabim.modelo import operacoes as op
from obra import Obra
from test_interface import janela                                               # noqa: F401 (fixture)

CODIGO = "interruptor-atras-da-porta"


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def cena(obra, ao_contrario=False, **porta):
    """Parede de 0 a 6; porta de 1 folha de x = 2,55 a 3,45, abrindo para y > 0, dobradiça em x = 2,55."""
    pontas = ((6, 0), (0, 0)) if ao_contrario else ((0, 0), (6, 0))
    w = op.nova_parede(obra.p, obra.pav, *pontas)
    lado = porta.pop("lado", -1 if ao_contrario else 1)
    dobradica = porta.pop("dobradica", "fim" if ao_contrario else "inicio")
    modelo = porta.pop("modelo", "1_folha")
    ab = op.nova_abertura(obra.p, w.id, "porta", 3.0, porta.pop("largura", 0.9), 2.1, 0.0, lado=lado,
                          dobradica=dobradica, modelo=modelo)
    return w, ab


def interruptor(obra, x, y=0.2):
    return obra.lancar("interruptor", x, y)


def pares(obra):
    return esquadrias.interruptores_atras(obra.p)


@pytest.mark.parametrize("ao_contrario", [False, True])
@pytest.mark.parametrize("x, y, avisa", [(2.3, 0.2, True), (1.75, 0.2, True), (1.5, 0.2, False),
                                         (3.7, 0.2, False), (2.3, -0.2, False)])
def test_so_do_lado_da_dobradica_na_face_de_abrir_ate_uma_folha(obra, ao_contrario, x, y, avisa):
    _, ab = cena(obra, ao_contrario)
    s = interruptor(obra, x, y)
    assert pares(obra) == ([(s.id, ab.id)] if avisa else [])


@pytest.mark.parametrize("mudanca, x, y", [({"dobradica": "fim"}, 3.7, 0.2), ({"lado": -1}, 2.3, -0.2)])
def test_acompanha_dobradica_e_lado(obra, mudanca, x, y):
    _, ab = cena(obra, **mudanca)
    s = interruptor(obra, x, y)
    assert pares(obra) == [(s.id, ab.id)]


def test_duas_folhas_avisam_dos_dois_lados_com_meia_largura(obra):
    _, ab = cena(obra, modelo="2_folhas", largura=1.6)              # vão de 2,2 a 3,8; folhas de 0,8
    a, b, longe = interruptor(obra, 2.0), interruptor(obra, 4.2), interruptor(obra, 5.0)
    assert sorted(pares(obra)) == sorted([(a.id, ab.id), (b.id, ab.id)])


@pytest.mark.parametrize("modelo", ["correr", "vao"])
def test_porta_sem_folha_de_abrir_nao_avisa(obra, modelo):
    cena(obra, modelo=modelo)
    interruptor(obra, 2.3)
    assert pares(obra) == []


def test_janela_tomada_e_interruptor_solto_nao_contam(obra):
    w, ab = cena(obra)
    op.excluir(obra.p, [ab.id])
    op.nova_abertura(obra.p, w.id, "janela", 3.0, 0.9, 1.0, 1.1)
    interruptor(obra, 2.3)
    assert pares(obra) == []
    _, outra = cena(obra)
    obra.p.elementos.clear()
    obra.lancar("tomada", 2.3, 0.2)
    solto = interruptor(obra, 2.3, 3.0)
    assert solto.parede is None and pares(obra) == []


def test_parede_de_canto_nao_e_verificada(obra):
    cena(obra)
    op.nova_parede(obra.p, obra.pav, (2.4, 0), (2.4, 3))
    interruptor(obra, 2.55, 0.5)
    assert pares(obra) == []


def test_vale_no_trecho_alinhado_depois_de_dividir(obra, catalogo):
    w, ab = cena(obra)
    s = interruptor(obra, 2.0)
    paredes.dividir(obra.p, catalogo, w.id, (2.4, 0))
    assert obra.p.elemento(s.id).parede != obra.p.abertura(ab.id).parede
    assert pares(obra) == [(s.id, ab.id)]


def test_o_calculo_traz_o_aviso_com_os_dois_itens(obra, catalogo):
    _, ab = cena(obra)
    s = interruptor(obra, 2.3)
    (aviso,) = [a for a in calcular_projeto(obra.p, catalogo).avisos if a.codigo == CODIGO]
    assert aviso.gravidade == "aviso" and aviso.itens == (s.id, ab.id) and "critério de projeto" in aviso.texto
    assert "norma" in aviso.texto and obra.p.elemento(s.id).x == pytest.approx(2.3)        # nada é movido


def test_clicar_no_aviso_seleciona_os_dois(janela, qapp):                         # noqa: F811
    feitos = []

    def montar(p):
        o = Obra(p, janela.catalogo)
        _, ab = cena(o)
        feitos.extend([interruptor(o, 2.3).id, ab.id])
    janela.doc.executar("cena", montar)
    janela.mostrar_avisos()
    qapp.processEvents()
    linha = next(i for i, a in enumerate(janela.avisos.avisos) if a.codigo == CODIGO)
    janela.avisos.ir_para(linha)
    assert set(janela.vista.selecao) == set(feitos)
