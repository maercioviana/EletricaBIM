# SPDX-License-Identifier: GPL-3.0-or-later
"""Variações dos pontos: peças, composições e símbolos."""
import pytest

from eletricabim.desenho import simbolos
from eletricabim.materiais import pontos
from eletricabim.materiais.cadastro import Cadastro
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.catalogo import Catalogo
from obra import Obra

CATALOGO = Catalogo.carregar()[0]
VARIACOES = ("acessorio", "local", "modelo", "instalacao", "luz", "aparelho", "caixa", "funcao", "classe", "tipo")
TOMADAS = ("tomada", "tomada_media", "tomada_alta")
ESPERADAS = {
    "tomada*": {"acessorio": ["Nenhum", "USB"], "local": ["Parede", "Piso", "Externa com tampa"]},
    "luz_teto": {"modelo": ["Ponto de luz", "Plafon", "Lustre", "Pendente", "Tubular LED", "Spot embutido",
                            "Trilho", "Fita LED"]},
    "plafon_quadrado": {"instalacao": ["Embutir", "Sobrepor"]},
    "arandela": {"modelo": ["Arandela interna", "Arandela externa", "Balizador", "Refletor", "Poste de jardim",
                            "Luminária de piso", "Fita LED"]},
}


def casos():
    for ficha in CATALOGO.elementos:
        for q in ficha["params"]:
            if q["tipo"] == "escolha" and q["key"] in VARIACOES:
                for valor in q["opcoes"]:
                    yield ficha["id"], q["key"], valor


@pytest.fixture
def cad():
    return Cadastro.carregar(None)[0]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def lista(obra, cad):
    return pontos.levantar(obra.p, obra.cat, cad)


@pytest.mark.parametrize("chave", ESPERADAS)
def test_opcoes_novas_com_o_padrao_de_antes(catalogo, chave):
    for ident in (TOMADAS if chave == "tomada*" else (chave,)):
        for opcao, valores in ESPERADAS[chave].items():
            q = next(q for q in catalogo[ident]["params"] if q["key"] == opcao)
            assert q["opcoes"] == valores and q["padrao"] == valores[0], (ident, opcao)


@pytest.mark.parametrize("ident, chave, valor", list(casos()))
def test_cada_variacao_tem_pecas_cadastradas(obra, cad, ident, chave, valor):
    op.novo_elemento(obra.p, obra.cat, ident, obra.pav, 0.0, 0.0, {chave: valor})     # «tipo» também é nome de opção
    itens = lista(obra, cad)
    assert [i.descricao for i in itens if i.origem == "sem composição"] == []
    for i in itens:                       # ou está no cadastro, ou a composição monta a descrição (ex.: DPS classe III)
        assert cad.peca(i.peca) is not None or i.descricao not in ("", i.peca), i.peca


@pytest.mark.parametrize("ident, params, quer", [
    ("tomada", {}, {"caixa:4x2": 1, "placa:4x2": 1, "modulo:tomada_10A": 1}),
    ("tomada_media", {}, {"caixa:4x2": 1, "placa:4x2": 1, "modulo:tomada_10A": 2}),
    ("luz_teto", {}, {"caixa:octogonal": 1, "luminaria:ponto": 1}),
    ("plafon_quadrado", {}, {"caixa:octogonal": 1, "luminaria:painel_led": 1}),
    ("arandela", {}, {"caixa:4x2": 1, "luminaria:arandela": 1}),
    ("tomada", {"acessorio": "USB"}, {"caixa:4x2": 1, "placa:4x2": 1, "modulo:tomada_10A": 1, "modulo:usb": 1}),
    ("tomada", {"local": "Piso"}, {"caixa:4x2": 1, "placa:piso": 1, "modulo:tomada_10A": 1}),
    ("tomada", {"local": "Externa com tampa"}, {"caixa:4x2": 1, "placa:externa": 1, "modulo:tomada_10A": 1}),
    ("luz_teto", {"modelo": "Spot embutido"}, {"caixa:octogonal": 1, "luminaria:spot": 1}),
    ("luz_teto", {"modelo": "Fita LED"}, {"caixa:octogonal": 1, "luminaria:fita_led": 1, "luminaria:fonte_led": 1}),
    ("plafon_quadrado", {"instalacao": "Sobrepor"}, {"caixa:octogonal": 1, "luminaria:painel_led_sobrepor": 1}),
    ("arandela", {"modelo": "Balizador"}, {"caixa:4x2": 1, "luminaria:balizador": 1}),
])
def test_pecas_de_cada_caso(obra, cad, ident, params, quer):
    obra.lancar(ident, 0.0, 0.0, **params)
    assert {i.peca: i.quantidade for i in lista(obra, cad)} == quer


def test_nenhuma_peca_tem_marca(cad):
    marcas = ("weg", "tramontina", "pial", "legrand", "schneider", "siemens", "steck", "margirius", "tigre", "amanco")
    assert not [p.descricao for p in cad.pecas() if any(m in p.descricao.lower() for m in marcas)]


def desenho(ident, **params):
    ficha = CATALOGO[ident]
    return repr(simbolos.primitivas(ficha["simbolo"], CATALOGO.normalizar(ident, params)))


def test_cada_tipo_novo_tem_um_simbolo_proprio():
    unicos = {}
    for ident in ("ponto_forca", "interruptor_tomada", "sensor_presenca", "fotocelula", "minuteria", "pulsador",
                  "campainha", "interruptor_inteligente", "controle_ventilador", "ventilador_teto",
                  "luz_emergencia", "interruptor", "tomada", "luz_teto", "arandela", "caixa_passagem", "quadro"):
        unicos.setdefault(desenho(ident), []).append(ident)
    assert [v for v in unicos.values() if len(v) > 1] == []


@pytest.mark.parametrize("ident, chave", [("luz_teto", "modelo"), ("arandela", "modelo"), ("tomada", "local"),
                                          ("tomada", "acessorio"), ("plafon_quadrado", "instalacao"),
                                          ("ventilador_teto", "luz")])
def test_cada_variacao_se_ve_no_simbolo(ident, chave):
    q = next(q for q in CATALOGO[ident]["params"] if q["key"] == chave)
    vistos = [desenho(ident, **{chave: v}) for v in q["opcoes"]]
    assert len(set(vistos)) == len(vistos)


def test_variacao_desconhecida_desenha_o_simbolo_padrao():
    for ident in ("luz_teto", "arandela", "tomada"):
        assert simbolos.primitivas(CATALOGO[ident]["simbolo"], {"modelo": "inventado", "local": "Lua"})


def test_na_planta_o_ponto_de_forca_leva_a_sigla_do_aparelho(obra):
    from eletricabim.desenho import planta
    obra.lancar("ponto_forca", 0.0, 0.0, "C3")
    obra.lancar("ponto_forca", 3.0, 0.0, aparelho="Cooktop")
    textos = sorted(t.texto for t in planta.cena(obra.p, obra.cat, obra.pav) if t.tipo == "texto")
    assert textos == ["CH -3- 5500VA", "CK 5500VA"]
