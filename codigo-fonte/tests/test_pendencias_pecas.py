# SPDX-License-Identifier: GPL-3.0-or-later
"""Pendências de peças, cadastro e paletas (itens P1 a P12 de docs/plano-0.2.0a16-pendencias.md)."""
import copy
import json

import pytest

from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.calculo import fiacao
from eletricabim.interface import materiais_ui
from eletricabim.materiais import pontos
from eletricabim.materiais.cadastro import Cadastro, Peca
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.catalogo import FABRICA as CATALOGO, Catalogo
from eletricabim.modelo.paleta import Paleta
from obra import Obra
from test_interface import janela                                              # noqa: F401 (fixture)


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def gravar(caminho, dados):
    caminho.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    return caminho


# P1
def test_p1_peca_de_fabrica_que_deixou_de_existir_nao_recusa_o_cadastro_inteiro(tmp_path):
    a = gravar(tmp_path / "c.json", {"pecas": {"caixa:modelo_que_saiu": {"preco": 3.5, "codigo": "X1"},
                                               "minha": {"grupo": "Acessórios", "descricao": "Fita",
                                                         "unidade": "un"}}, "composicoes": {}})
    cad, avisos = Cadastro.carregar(a)
    assert len(avisos) == 1 and "caixa:modelo_que_saiu" in avisos[0] and "recusado" not in avisos[0]
    assert cad.peca("minha").descricao == "Fita" and cad.peca("caixa:modelo_que_saiu") is None
    assert cad.pecas()                                             # a lista não quebra
    cad.gravar()
    assert json.loads(a.read_text(encoding="utf-8"))["pecas"]["caixa:modelo_que_saiu"] == {"preco": 3.5, "codigo": "X1"}


# P2
def test_p2_escolha_nova_numa_opcao_de_um_so_valor_avisa_sem_peca(tmp_path, catalogo, projeto):
    dados = json.loads(CATALOGO.read_text(encoding="utf-8"))
    haste = copy.deepcopy(next(e for e in dados["elementos"] if e["id"] == "haste_terra"))
    next(q for q in haste["params"] if q["key"] == "caixa")["opcoes"].append("De ferro fundido")
    cat, avisos = Catalogo.carregar(gravar(tmp_path / "cat.json", {"elementos": [haste]}))
    assert not avisos
    o = Obra(projeto, cat)
    o.lancar("haste_terra", 1.0, 1.0, caixa="De ferro fundido")
    faltas = [i.descricao for i in pontos.levantar(o.p, cat, Cadastro.carregar(None)[0])
              if i.origem == "sem composição"]
    assert any("De ferro fundido" in x and "sem peça" in x for x in faltas), faltas
    o2 = Obra(type(projeto).novo(), cat)
    o2.lancar("haste_terra", 1.0, 1.0, caixa="Não")                # sem peça de propósito: continua sem aviso
    assert not [i for i in pontos.levantar(o2.p, cat, Cadastro.carregar(None)[0]) if "Não" in i.descricao
                and i.origem == "sem composição"]


# P3
def test_p3_unidade_nao_sai_em_fracao(obra):
    obra.sala()
    obra.lancar("tomada", 2.0, 0.15)
    obra.lancar("tomada", 3.0, 0.15)
    cad = Cadastro.carregar(None)[0]
    cad.definir_composicao("tomada", [{"peca": "caixa:4x2", "qtd": 0.4}])
    (item,) = [i for i in pontos.levantar(obra.p, obra.cat, cad) if i.peca == "caixa:4x2"]
    assert item.unidade == "un" and item.quantidade == 1            # 2 × 0,4 = 0,8: compra-se 1


# P4
def test_p4_duas_janelas_nao_apagam_a_mudanca_uma_da_outra(tmp_path, janela):    # noqa: F811
    arquivo = tmp_path / "pecas.json"
    um, dois = Cadastro.carregar(arquivo)[0], Cadastro.carregar(arquivo)[0]
    janela.mostrar_erro = lambda t: pytest.fail(t)
    for cad, ident in ((um, "fita"), (dois, "cola")):
        janela.cadastro = cad
        assert materiais_ui.alterar_cadastro(janela, lambda c: c.salvar_peca(
            Peca(ident, "Acessórios", ident, "un")))
    assert {"fita", "cola"} <= set(json.loads(arquivo.read_text(encoding="utf-8"))["pecas"])


# P5
def test_p5_erro_na_peca_nova_nao_fecha_a_janela(janela, qapp):                  # noqa: F811
    d = materiais_ui.DialogoNovaPeca(janela)
    d.ident.setText("caixa:4x2")                                     # já existe
    d.descricao.setText("Texto que não pode se perder")
    d.accept()
    assert d.result() == 0 and "Já existe" in d.erro.text()
    d.ident.setText("nova_peca")
    d.preco.setText("abc")
    d.accept()
    assert d.result() == 0 and "Preço" in d.erro.text() and d.descricao.text() == "Texto que não pode se perder"
    d.preco.setText("2,50")
    d.accept()
    assert d.result() == 1 and d.valores().preco == 2.5
    d.deleteLater()


# P7
@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-Infinity"])
def test_p7_numero_impossivel_na_paleta_do_usuario_vale_o_padrao(tmp_path, catalogo, valor):
    a = tmp_path / "paleta.json"
    a.write_text('{"meus": [{"id": "meu:1", "nome": "x", "tipo": "tomada", "params": {"altura": %s, '
                 '"potencia": %s}}]}' % (valor, valor), encoding="utf-8")
    paleta, _ = Paleta.carregar(catalogo, a)
    item = paleta.item("meu:1")
    assert item.params["altura"] == catalogo.padroes("tomada")["altura"]
    assert catalogo.normalizar("tomada", {"potencia": float(valor.replace("Infinity", "inf"))})["potencia"] == \
        catalogo.padroes("tomada")["potencia"]


# P8
def test_p8_numero_de_item_meu_nao_volta_depois_de_removido(tmp_path, catalogo):
    a = tmp_path / "paleta.json"
    paleta = Paleta.carregar(catalogo, a)[0]
    um, dois = paleta.salvar_item("a", "tomada", {}), paleta.salvar_item("b", "tomada", {})
    paleta.remover_item(dois.id)
    paleta.gravar()
    outra = Paleta.carregar(catalogo, a)[0]
    assert outra.salvar_item("c", "tomada", {}).id not in (um.id, dois.id)


# P9
@pytest.mark.parametrize("controle, luz", [("interruptor_inteligente", "luz_teto"),
                                           ("controle_ventilador", "ventilador_teto")])
def test_p9_controle_sem_fiacao_calculada_no_comodo_nao_gera_luz_sem_comando(obra, controle, luz):
    obra.sala(0, 0, 6, 4)
    ponto = obra.lancar(luz, 3.0, 2.0, "C1")
    obra.liga(obra.quadro(0.15, 2.0), ponto, "C1") if ponto.params.get("circuito") else None

    def tem():
        return [a for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if a.codigo == "luz-sem-comando"]
    assert tem()
    obra.lancar(controle, 1.0, 0.15)
    assert not tem()


def test_p9_outro_ponto_de_luz_continua_avisando(obra):
    obra.sala(0, 0, 6, 4)
    obra.liga(obra.quadro(0.15, 2.0), obra.lancar("luz_teto", 3.0, 2.0, "C1"), "C1")
    obra.lancar("controle_ventilador", 1.0, 0.15)                    # controle de ventilador não comanda luz
    assert [a for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if a.codigo == "luz-sem-comando"]


# P10
def test_p10_copia_antiga_do_catalogo_ganha_as_opcoes_e_faixas_novas(tmp_path):
    dados = json.loads(CATALOGO.read_text(encoding="utf-8"))
    ar = copy.deepcopy(next(e for e in dados["elementos"] if e["id"] == "arandela"))
    altura = next(q for q in ar["params"] if q["key"] == "altura")
    fabrica_min = altura["min"]
    altura["min"] = fabrica_min + 0.4
    escolha = next(q for q in ar["params"] if q["tipo"] == "escolha")
    tirada = escolha["opcoes"].pop()
    if escolha["padrao"] == tirada:
        escolha["padrao"] = escolha["opcoes"][0]
    cat, avisos = Catalogo.carregar(gravar(tmp_path / "cat.json", {"elementos": [ar]}))
    ficha = {q["key"]: q for q in cat["arandela"]["params"]}
    assert not avisos and ficha["altura"]["min"] == fabrica_min and tirada in ficha[escolha["key"]]["opcoes"]


# P11
def test_p11_a_mensagem_de_tensao_explica_o_que_fazer(obra):
    obra.sala()
    obra.quadro()
    obra.lancar("tomada", 2.0, 0.15, "C1", tensao="380")
    (a,) = [x for x in calcular_projeto(obra.p, obra.cat).avisos if x.codigo == "tensao-incompativel"]
    assert "Troque a tensão do ponto ou a ligação do circuito" in a.texto


# P12
def test_p12_a_busca_olha_o_tipo_e_as_opcoes_do_item(catalogo):
    paleta = Paleta(catalogo)
    for texto in ("ponto de força", "4x4"):
        assert paleta.buscar(texto), texto
    todos = {i.id for i in paleta.buscar("ponto de força")}
    assert any(paleta.item(i).tipo == "ponto_forca" and "ponto de força" not in paleta.item(i).nome.lower()
               for i in todos)
    assert paleta.buscar("xyzzy") == []
