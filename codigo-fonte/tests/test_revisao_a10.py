# SPDX-License-Identifier: GPL-3.0-or-later
"""Achados da revisão final da 0.2.0a10."""
import json

import pytest
from PySide6.QtCore import QPoint

from eletricabim.calculo.fiacao import calcular_fiacao
from eletricabim.interface.janela import JanelaPrincipal
from eletricabim.materiais import pontos
from eletricabim.materiais.cadastro import Cadastro
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo.catalogo import FABRICA, Catalogo
from eletricabim.modelo.paleta import Paleta
from obra import Obra
from test_interface import janela                                               # noqa: F401 (fixture)
from test_interface_paleta import ident, itens, pronto


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


# -- 1: duas janelas não podem apagar o que a outra salvou --
def test_duas_janelas_nao_apagam_itens_e_favoritos_uma_da_outra(janela, qapp, tmp_path):  # noqa: F811
    outra = JanelaPrincipal(pasta_dados=janela.pasta_dados, pasta_local=tmp_path / "local2")
    chuveiro, spot = ident(janela, "Chuveiro"), ident(janela, "Spot embutido")
    janela.paletas.salvar_item("Meu chuveiro", "ponto_forca", {"potencia": 7500.0})
    janela.paletas.alternar_favorito(chuveiro)
    outra.paletas.clicar(spot)                                   # a outra só usa um item
    pronto(qapp)
    outra.paletas.alternar_favorito(spot)
    outra.paletas.salvar_item("Meu spot", "luz_teto", {})
    p = Paleta.carregar(janela.catalogo, janela.pasta_dados / "paleta.json")[0]
    meus = sorted(i.nome for _, g in p.grupos("Tomadas") + p.grupos("Iluminação") for i in g if i.do_usuario)
    assert meus == ["Meu chuveiro", "Meu spot"]
    assert [i.id for i in p.favoritos()] == [chuveiro, spot]
    outra.fechar_sessao()


def test_arquivo_que_estraga_com_o_programa_aberto_nao_e_sobrescrito(janela, qapp):  # noqa: F811
    janela.paletas.alternar_favorito(ident(janela, "Chuveiro"))
    arquivo = janela.pasta_dados / "paleta.json"
    arquivo.write_text("{ estragado", encoding="utf-8")
    erros = []
    janela.mostrar_erro = erros.append
    janela.paletas.clicar(ident(janela, "Spot embutido"))
    pronto(qapp)
    assert erros == []
    janela.paletas.alternar_favorito(ident(janela, "Cooktop"))
    assert erros and arquivo.read_text(encoding="utf-8") == "{ estragado"


# -- 2: tipos que o usuário pôs no catálogo continuam na paleta --
def test_tipo_do_usuario_aparece_na_paleta(tmp_path):
    dados = json.loads(FABRICA.read_text(encoding="utf-8"))
    base = next(e for e in dados["elementos"] if e["id"] == "tomada")
    dados["elementos"] += [dict(base, id="tomada_industrial", nome="Tomada industrial"),
                           dict(base, id="coisa_minha", nome="Coisa minha", categoria="Usuário")]
    arquivo = tmp_path / "catalogo.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    cat, avisos = Catalogo.carregar(arquivo)
    assert avisos == []
    p = Paleta.carregar(cat, None)[0]
    assert "Usuário" in p.abas()
    grupos = dict(p.grupos("Tomadas"))
    assert [i.nome for i in grupos["Outros"]] == ["Tomada industrial"]
    assert [i.tipo for _, g in p.grupos("Usuário") for i in g] == ["coisa_minha"]
    assert [i.nome for i in p.buscar("industrial")] == ["Tomada industrial"]


def test_catalogo_de_fabrica_nao_ganha_item_repetido(catalogo):
    p = Paleta.carregar(catalogo, None)[0]
    assert sum(len(g) for aba in p.abas() for _, g in p.grupos(aba)) == 85


# -- 3: composição do usuário que não prevê a opção nova avisa --
COMPOSICAO_ANTIGA = [{"peca": "caixa:4x2", "qtd": 1, "quando": {"caixa": "4x2"}},
                     {"peca": "placa:4x2", "qtd": 1, "quando": {"caixa": "4x2"}},
                     {"peca": "modulo:tomada_10A", "qtd": {"opcao": "postos"}, "quando": {"modulo": "10 A"}}]


@pytest.mark.parametrize("params, rotulo", [({"local": "Piso"}, "Instalação"), ({"acessorio": "USB"}, "Acessório")])
def test_composicao_antiga_do_usuario_avisa_a_opcao_que_nao_preve(obra, params, rotulo):
    cad = Cadastro.carregar(None)[0]
    cad.definir_composicao("tomada", COMPOSICAO_ANTIGA)
    e = obra.lancar("tomada", 0.0, 0.0, **params)
    faltas = [i for i in pontos.levantar(obra.p, obra.cat, cad) if i.origem == "sem composição"]
    assert len(faltas) == 1 and rotulo in faltas[0].descricao and "sua composição" in faltas[0].descricao
    assert faltas[0].elementos == (e.id,)


def test_composicao_antiga_com_ponto_no_padrao_nao_avisa(obra):
    cad = Cadastro.carregar(None)[0]
    cad.definir_composicao("tomada", COMPOSICAO_ANTIGA)
    obra.lancar("tomada", 0.0, 0.0)
    assert [i for i in pontos.levantar(obra.p, obra.cat, cad) if i.origem == "sem composição"] == []


def test_composicao_antiga_de_luz_avisa_o_modelo(obra):
    cad = Cadastro.carregar(None)[0]
    cad.definir_composicao("luz_teto", [{"peca": "caixa:octogonal", "qtd": 1}, {"peca": "luminaria:ponto", "qtd": 1}])
    obra.lancar("luz_teto", 0.0, 0.0, modelo="Fita LED")
    faltas = [i.descricao for i in pontos.levantar(obra.p, obra.cat, cad) if i.origem == "sem composição"]
    assert len(faltas) == 1 and "Modelo" in faltas[0] and "Fita LED" in faltas[0]


# -- 4: sensor em circuito fase-fase recebe a outra fase para se alimentar --
@pytest.mark.parametrize("tipo", ["sensor_presenca", "fotocelula", "minuteria"])
def test_sensor_em_circuito_fase_fase_recebe_as_duas_fases(obra, tipo):
    obra.sala(0, 0, 6, 4)
    obra.quadro(0.2, 2.0)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1", tensao="220")
    s = obra.lancar(tipo, 5.8, 2.0)
    el.alterar_circuito(obra.p, "C1", ligacao="F-F", fases="AB")
    obra.comando(luz, s)
    ed.lancar_automatico(obra.p, obra.cat)
    f = calcular_fiacao(obra.p, obra.cat)
    (trecho,) = [d for d in obra.p.eletrodutos if s.id in (d.origem, d.destino)]
    fios = f.por_duto[trecho.id]
    assert sorted(x.fase for x in fios if x.funcao == "fase") == ["A", "B"]
    assert {x.funcao for x in fios} == {"fase", "retorno", "PE"}


def test_interruptor_comum_em_fase_fase_continua_com_uma_fase(obra):
    obra.sala(0, 0, 6, 4)
    obra.quadro(0.2, 2.0)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1", tensao="220")
    s = obra.lancar("interruptor", 5.8, 2.0)
    el.alterar_circuito(obra.p, "C1", ligacao="F-F", fases="AB")
    obra.comando(luz, s)
    ed.lancar_automatico(obra.p, obra.cat)
    f = calcular_fiacao(obra.p, obra.cat)
    (trecho,) = [d for d in obra.p.eletrodutos if s.id in (d.origem, d.destino)]
    assert [x.fase for x in f.por_duto[trecho.id] if x.funcao == "fase"] == ["A"]


# -- 5: a paleta não pode saltar debaixo do mouse depois de um clique --
def posicao(janela, chave):                                                       # noqa: F811
    grade, linha = janela.paletas.achar(chave)
    return grade.mapTo(janela.paletas, grade.visualItemRect(grade.item(linha)).center())


def test_clicar_nao_move_os_itens_e_os_recentes_entram_ao_voltar_na_aba(janela, qapp):  # noqa: F811
    janela.paletas.abrir_aba("Tomadas")
    pronto(qapp)
    dupla, tripla = ident(janela, "Tomada dupla 10 A"), ident(janela, "Tomada tripla 10 A")
    antes = posicao(janela, tripla)
    janela.paletas.clicar(dupla)
    pronto(qapp)
    assert posicao(janela, tripla) == antes and "Recentes" not in janela.paletas.titulos_da_aba()
    janela.paletas.abrir_aba("Comandos")
    pronto(qapp)
    assert janela.paletas.titulos_da_aba()[0] == "Recentes" and janela.paletas.itens_visiveis()[0] == dupla
    janela.paletas.abrir_aba("Tomadas")
    pronto(qapp)
    assert janela.paletas.titulos_da_aba()[0] == "Recentes"
