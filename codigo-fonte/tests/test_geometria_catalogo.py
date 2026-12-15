# SPDX-License-Identifier: GPL-3.0-or-later
import json

import pytest

from eletricabim.desenho import simbolos
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.catalogo import FABRICA, Catalogo

SEG = [((0.0, 0.0), (4.0, 0.0)), ((2.0, -1.0), (2.0, 1.0)), ((0.0, 2.0), (4.0, 2.0))]


@pytest.mark.parametrize("cursor,modo,origem,esperado", [
    ((0.05, 0.04), "ponta", None, (0.0, 0.0)),
    ((2.04, 2.05), "meio", None, (2.0, 2.0)),
    ((2.06, 0.05), "intersecao", None, (2.0, 0.0)),
    ((1.02, 2.03), "perpendicular", (1.0, 3.0), (1.0, 2.0)),
    ((1.26, 0.74), "grade", None, (1.3, 0.7)),
])
def test_cada_modo_de_snap(cursor, modo, origem, esperado):
    ponto, achado = geo.IndiceSnap(SEG).snap(cursor, 0.1, {modo}, origem=origem, passo=0.1)
    assert achado == modo and ponto == pytest.approx(esperado)


def test_ponta_tem_prioridade_e_sem_candidato_devolve_o_cursor():
    ind = geo.IndiceSnap(SEG)
    assert ind.snap((0.02, 0.02), 0.1, {"ponta", "grade"}, passo=0.1)[1] == "ponta"
    assert ind.snap((1.0, 1.0), 0.1, {"ponta", "meio"}) == ((1.0, 1.0), None)
    assert geo.IndiceSnap([]).snap((1.0, 1.0), 0.1, {"ponta"}) == ((1.0, 1.0), None)


def test_orto():
    assert geo.orto((1, 1), (4, 2)) == (4, 1)
    assert geo.orto((1, 1), (2, 5)) == (1, 5)


def paredes_de(projeto, pontos):
    for a, b in pontos:
        op.nova_parede(projeto, projeto.pavimentos[0].id, a, b)
    return projeto.paredes


RET = [((0, 0), (4, 0)), ((4, 0), (4, 3)), ((4, 3), (0, 3)), ((0, 3), (0, 0))]


def test_area_util_da_sala(projeto):
    salas = geo.ambientes(paredes_de(projeto, RET), [])
    assert len(salas) == 1
    assert salas[0].area == pytest.approx(3.85 * 2.85)
    assert salas[0].nome == "" and salas[0].uso == "seco"


def test_parede_em_t_gera_dois_ambientes_e_a_marca_nomeia(projeto):
    from eletricabim.modelo.projeto import Ambiente
    paredes = paredes_de(projeto, RET + [((2, 0), (2, 3))])
    marca = Ambiente("m1", projeto.pavimentos[0].id, 1.0, 1.0, "Banheiro", "banheiro")
    salas = geo.ambientes(paredes, [marca])
    assert sorted((s.nome, s.uso) for s in salas) == [("", "seco"), ("Banheiro", "banheiro")]


def test_contorno_aberto_nao_gera_ambiente(projeto):
    assert geo.ambientes(paredes_de(projeto, RET[:3]), []) == []


# catálogo ---------------------------------------------------------------------
def test_catalogo_tem_as_categorias_e_alturas_do_plugin(catalogo):
    assert set(catalogo.categorias) == {"Tomadas", "Comandos", "Iluminação", "Distribuição", "Entrada", "Dados",
                                        "Solar", "Aterramento"}
    altura = {i: catalogo.normalizar(i, {})["altura"] for i in
              ("tomada", "tomada_media", "tomada_alta", "interruptor", "luz_teto")}
    assert altura == {"tomada": 0.30, "tomada_media": 1.10, "tomada_alta": 2.00, "interruptor": 1.10,
                      "luz_teto": 2.80}
    for item in ("tomada_rj45", "patch_panel", "rack", "ap_wifi", "camera", "caixa_telecom", "painel_fv",
                 "inversor_ongrid", "inversor_offgrid", "banco_baterias", "controlador", "string_box",
                 "medidor_bi", "padrao_entrada", "haste_terra", "bep", "captor_franklin", "dps"):
        assert item in catalogo
    assert not any(e.get("traco") for e in catalogo.elementos)


def test_todo_simbolo_do_catalogo_tem_desenho(catalogo):
    for e in catalogo.elementos:
        assert e["simbolo"] in simbolos.SIMBOLOS, e["id"]
        assert simbolos.primitivas(e["simbolo"], catalogo.normalizar(e["id"], {}))


def test_valor_fora_do_limite_e_limitado(catalogo):
    p = catalogo.normalizar("tomada", {"altura": 99, "postos": "x", "tensao": "999", "potencia": "250"})
    assert (p["altura"], p["postos"], p["tensao"], p["potencia"]) == (3.0, 1, "127", 250.0)


@pytest.mark.parametrize("estrago,trecho", [
    (lambda d: "{ isto não é json", "JSON"),
    (lambda d: d["elementos"][0]["params"][0].pop("min") and None, "min"),
    (lambda d: d["elementos"].append(dict(d["elementos"][0])), "repetido"),
    (lambda d: d["elementos"][0].update(montagem="parede de vidro"), "montagem"),
])
def test_catalogo_do_usuario_com_erro_avisa_e_usa_o_de_fabrica(tmp_path, estrago, trecho):
    dados = json.loads(FABRICA.read_text(encoding="utf-8"))
    texto = estrago(dados)
    arq = tmp_path / "catalogo.json"
    arq.write_text(texto if isinstance(texto, str) else json.dumps(dados), encoding="utf-8")
    cat, avisos = Catalogo.carregar(arq)
    assert "tomada" in cat and len(avisos) == 1 and trecho in avisos[0]


def test_catalogo_do_usuario_valido_substitui_o_de_fabrica(tmp_path):
    dados = json.loads(FABRICA.read_text(encoding="utf-8"))
    dados["elementos"][0]["nome"] = "Tomada da obra"
    arq = tmp_path / "catalogo.json"
    arq.write_text(json.dumps(dados), encoding="utf-8")
    cat, avisos = Catalogo.carregar(arq)
    assert not avisos and cat[dados["elementos"][0]["id"]]["nome"] == "Tomada da obra"


# desenho das paredes ------------------------------------------------------------
def _desenho_parede(projeto, catalogo):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from eletricabim.desenho import planta
    tr = [t for t in planta.cena(projeto, catalogo, projeto.pavimentos[0].id)
          if t.preencher == "parede" and not t.extra.get("so_selecao")]
    return unary_union([Polygon(t.pontos, t.extra.get("furos", [])) for t in tr]), tr


def test_cantos_unidos_sem_dente_e_ponta_livre_sem_sobra(projeto, catalogo):
    paredes_de(projeto, [((0, 0), (4, 0)), ((4, 0), (4, 3))])
    forma, tracos = _desenho_parede(projeto, catalogo)
    assert len(tracos) == 1                                     # uma só peça no canto
    assert forma.bounds == pytest.approx((0.0, -0.075, 4.075, 3.0))
    assert forma.area == pytest.approx((4.0 + 3.0) * 0.15, abs=1e-3)


def test_sala_fechada_e_desenhada_com_o_vazio_e_a_porta_aberta(projeto, catalogo):
    from shapely.geometry import Point
    paredes_de(projeto, RET)
    op.nova_abertura(projeto, projeto.paredes[0].id, "porta", 2.0, 0.9, 2.1, 0.0)
    forma, _ = _desenho_parede(projeto, catalogo)
    assert not forma.covers(Point(2.0, 1.5)) and not forma.covers(Point(2.0, 0.0))
    assert forma.covers(Point(1.0, 0.0)) and forma.covers(Point(4.07, -0.07))
