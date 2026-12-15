# SPDX-License-Identifier: GPL-3.0-or-later
"""Peças que vêm dos pontos lançados."""
import json
from collections import Counter

import pytest

from eletricabim.materiais.cadastro import Cadastro
from eletricabim.materiais import pontos
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo.catalogo import FABRICA, Catalogo
from obra import Obra
from test_caixas_lotadas import tres_ambientes


@pytest.fixture
def cad():
    return Cadastro.carregar(None)[0]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def quantidades(itens):
    total = Counter()
    for i in itens:
        total[i.peca] += i.quantidade
    return total


def test_cena_de_tres_ambientes(obra, cad):
    tres_ambientes(obra)
    obra.lancar("dps", 0.2, 1.7)
    obra.lancar("caixa_passagem", 4.2, 1.6, modelo="Octogonal 4x4")   # a caixa de passagem é lançada pela pessoa
    ed.lancar_automatico(obra.p, obra.cat)
    itens = pontos.levantar(obra.p, obra.cat, cad)
    q = quantidades(itens)
    assert q["caixa:4x2"] == 13 and q["caixa:4x4"] == 1 and q["caixa:octogonal"] == 3 + 1
    assert q["tampa:cega"] == 1
    assert q["modulo:tomada_10A"] == 14 and q["modulo:int_simples"] == 3
    assert q["placa:4x2"] == 13 and q["placa:4x4"] == 1
    assert q["quadro:12"] == 1 and q["dps:II"] == 3
    assert all(i.origem == "pontos" and i.quantidade > 0 and i.codigo == "" and i.preco is None for i in itens)
    (modulos,) = [i for i in itens if i.peca == "modulo:tomada_10A"]
    tomadas = {e.id for e in obra.p.elementos if e.tipo.startswith("tomada")}
    assert set(modulos.elementos) == tomadas and len(modulos.elementos) == 11


def test_todos_os_tipos_do_catalogo_tem_composicao(obra, cad):
    for k, e in enumerate(obra.cat.elementos):
        obra.lancar(e["id"], 3.0 * k, 0.0)
    itens = pontos.levantar(obra.p, obra.cat, cad)
    assert [i for i in itens if i.origem == "sem composição"] == []
    cobertos = {x for i in itens for x in i.elementos}
    assert cobertos == {e.id for e in obra.p.elementos}
    assert all(i.descricao and i.grupo and i.unidade for i in itens)


def test_opcoes_mudam_as_pecas(obra, cad):
    obra.lancar("tomada", 0, 0, modulo="20 A", postos=3, caixa="4x4")
    obra.lancar("interruptor", 3, 0, funcao="Paralelo", teclas=2)
    obra.lancar("painel_fv", 6, 0, linhas=2, colunas=4)
    obra.lancar("haste_terra", 9, 0, caixa="Não")
    obra.lancar("caixa_passagem_maior", 12, 0)
    itens = pontos.levantar(obra.p, obra.cat, cad)
    q = quantidades(itens)
    assert q["modulo:tomada_20A"] == 3 and "modulo:tomada_10A" not in q and q["caixa:4x4"] == 1
    assert q["modulo:int_paralelo"] == 2 and q["solar:modulo_fv"] == 8 and "terra:caixa_inspecao" not in q
    (grande,) = [i for i in itens if i.peca.startswith("caixa_grande:")]
    assert "20 × 20 × 10 cm" in grande.descricao and "Plástica" in grande.descricao and "{" not in grande.peca


def test_preco_do_cadastro_entra_no_item(obra, cad):
    from dataclasses import replace
    cad.salvar_peca(replace(cad.peca("caixa:4x2"), codigo="C42", preco=2.5))
    obra.lancar("tomada", 0, 0)
    obra.lancar("tomada", 3, 0)
    (caixa,) = [i for i in pontos.levantar(obra.p, obra.cat, cad) if i.peca == "caixa:4x2"]
    assert (caixa.codigo, caixa.preco, caixa.quantidade, caixa.total) == ("C42", 2.5, 2, 5.0)


@pytest.mark.parametrize("preparo", ["sem_composicao", "opcao_desconhecida", "tipo_ausente"])
def test_o_que_nao_tem_composicao_aparece_com_a_contagem(obra, cad, preparo):
    a, b = obra.lancar("tomada", 0, 0), obra.lancar("tomada", 3, 0)
    if preparo == "sem_composicao":
        cad.definir_composicao("tomada", [])
    elif preparo == "opcao_desconhecida":
        for e in (a, b):
            e.params = dict(e.params, caixa="redonda", modulo="32 A")
    else:
        for e in (a, b):
            e.tipo = "tipo_de_outro_catalogo"
    itens = pontos.levantar(obra.p, obra.cat, cad)
    (faltam,) = [i for i in itens if i.origem == "sem composição"]
    assert faltam.quantidade == 2 and set(faltam.elementos) == {a.id, b.id}


def test_opcao_parcialmente_prevista_ainda_avisa_o_que_falta(obra, cad):
    e = obra.lancar("tomada", 0, 0)
    e.params = dict(e.params, modulo="32 A")                   # a caixa é conhecida, o módulo não
    itens = pontos.levantar(obra.p, obra.cat, cad)
    assert quantidades([i for i in itens if i.origem == "pontos"])["caixa:4x2"] == 1
    (faltam,) = [i for i in itens if i.origem == "sem composição"]
    assert "módulo" in faltam.descricao.lower() or "modulo" in faltam.descricao.lower()


def test_catalogo_copiado_por_versao_antiga_nao_esconde_itens_nem_opcoes(tmp_path):
    dados = json.loads(FABRICA.read_text(encoding="utf-8"))
    dados["elementos"] = [e for e in dados["elementos"] if e["id"] != "arandela"]      # item que não existia
    tomada = next(e for e in dados["elementos"] if e["id"] == "tomada")
    tomada["params"] = [q for q in tomada["params"] if q["key"] != "modulo"]           # opção que não existia
    next(q for q in tomada["params"] if q["key"] == "potencia")["padrao"] = 150.0       # edição do usuário
    tomada["nome"] = "Tomada do meu jeito"
    arq = tmp_path / "catalogo.json"
    arq.write_text(json.dumps(dados), encoding="utf-8")
    cat, avisos = Catalogo.carregar(arq)
    assert avisos == [] and "arandela" in cat
    assert cat["tomada"]["nome"] == "Tomada do meu jeito"
    assert cat.padroes("tomada")["potencia"] == 150.0 and cat.padroes("tomada")["modulo"] == "10 A"
    assert json.loads(arq.read_text(encoding="utf-8")) == dados               # o arquivo do usuário não muda


def test_ponto_de_projeto_antigo_usa_o_padrao_da_opcao_que_nao_tinha(obra, cad):
    e = obra.lancar("tomada", 0, 0, postos=2)
    del e.params["modulo"]                                     # gravado antes de a opção existir
    itens = pontos.levantar(obra.p, obra.cat, cad)
    assert quantidades(itens)["modulo:tomada_10A"] == 2
    assert [i for i in itens if i.origem == "sem composição"] == []
    assert "modulo" not in e.params                            # levantar a lista não muda o projeto
