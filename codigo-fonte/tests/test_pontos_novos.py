# SPDX-License-Identifier: GPL-3.0-or-later
"""Pontos novos de Tomadas, Comandos e Iluminação: fiação, circuitos e avisos."""
import json
from collections import Counter

import pytest

from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.calculo.fiacao import calcular_fiacao
from eletricabim.materiais import pontos
from eletricabim.materiais.cadastro import Cadastro
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import esquadrias
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.catalogo import FABRICA, Catalogo
from obra import Obra

NOVOS = ["ponto_forca", "interruptor_tomada", "sensor_presenca", "sensor_presenca_teto", "fotocelula", "minuteria",
         "pulsador", "campainha", "interruptor_inteligente", "controle_ventilador", "ventilador_teto", "luz_emergencia"]
COMANDAM = {"interruptor", "interruptor_tomada", "sensor_presenca", "sensor_presenca_teto", "fotocelula", "minuteria"}
COM_NEUTRO = {"sensor_presenca", "sensor_presenca_teto", "fotocelula", "minuteria"}
SEM_FIACAO = ["pulsador", "campainha", "interruptor_inteligente", "controle_ventilador"]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def sala(obra):
    obra.sala(0, 0, 6, 4)
    obra.quadro(0.2, 2.0)


def avisos(obra, codigo):
    return [a for a in calcular_projeto(obra.p, obra.cat).avisos if a.codigo == codigo]


def condutores_em(obra, ident):
    """{circuito: Counter(função)} em todos os eletrodutos que chegam ao ponto (maior contagem por trecho)."""
    f = calcular_fiacao(obra.p, obra.cat)
    saida: dict = {}
    for d in obra.p.eletrodutos:
        if ident in (d.origem, d.destino):
            for nome, funcao in Counter((c.circuito, c.funcao) for c in f.por_duto.get(d.id, [])):
                saida.setdefault(nome, set()).add(funcao)
    return saida


def test_os_tipos_novos_existem_com_as_marcas(catalogo):
    for ident in NOVOS:
        assert ident in catalogo, ident
    for e in catalogo.elementos:
        assert bool(e.get("comando")) == (e["id"] in COMANDAM), e["id"]
        assert bool(e.get("neutro_no_comando")) == (e["id"] in COM_NEUTRO), e["id"]
        assert bool(e.get("fiacao_nao_calculada")) == (e["id"] in SEM_FIACAO), e["id"]
        assert bool(e.get("sem_comando")) == (e["id"] == "luz_emergencia"), e["id"]
    assert catalogo["interruptor_tomada"]["categoria"] == "Comandos"
    assert catalogo["ventilador_teto"]["categoria"] == catalogo["luz_emergencia"]["categoria"] == "Iluminação"
    p = catalogo.padroes("interruptor_tomada")
    assert (p["teclas"], p["postos"], p["modulo"], p["potencia"]) == (1, 1, "10 A", 100.0)
    assert catalogo.padroes("ponto_forca")["potencia"] == 5500.0 and catalogo.padroes("ponto_forca")["tensao"] == "220"


def conjunto(obra, mesmo_circuito: bool):
    sala(obra)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    chave = obra.lancar("interruptor_tomada", 5.8, 2.0, "C1" if mesmo_circuito else "C2")
    outra = obra.lancar("tomada", 3.0, 3.8, "C1" if mesmo_circuito else "C2")
    obra.comando(luz, chave)
    return luz, chave, outra


@pytest.mark.parametrize("mesmo", [True, False])
def test_conjunto_no_lancamento_automatico(obra, mesmo):
    luz, chave, outra = conjunto(obra, mesmo)
    resultado = ed.lancar_automatico(obra.p, obra.cat)
    f = calcular_fiacao(obra.p, obra.cat)
    assert all(c.ligado for c in f.continuidade.values()), resultado
    ruins = [a for a in f.avisos if a.gravidade == "erro" or a.codigo in ("ponto-sem-ligacao", "comando-incompleto",
                                                                           "ponto-de-outro-circuito")]
    assert ruins == []
    assert all(d.circuito for d in obra.p.eletrodutos)
    na_chave = condutores_em(obra, chave.id)
    if mesmo:
        assert set(na_chave) == {"C1"} and na_chave["C1"] >= {"fase", "neutro", "PE", "retorno"}
    else:
        assert set(na_chave) == {"C1", "C2"}
        assert na_chave["C1"] >= {"fase", "retorno", "PE"} and "neutro" not in na_chave["C1"]
        assert na_chave["C2"] >= {"fase", "neutro", "PE"} and "retorno" not in na_chave["C2"]


def test_conjunto_ligado_a_mao_com_dois_circuitos(obra):
    luz, chave, outra = conjunto(obra, False)
    quadro = next(e for e in obra.p.elementos if e.tipo == "quadro")
    obra.liga(quadro, luz, "C1")
    obra.liga(luz, chave, "C1")
    obra.liga(quadro, outra, "C2")
    obra.liga(outra, chave, "C2")
    f = calcular_fiacao(obra.p, obra.cat)
    assert all(c.ligado for c in f.continuidade.values())
    na_chave = condutores_em(obra, chave.id)
    assert "retorno" in na_chave["C1"] and na_chave["C2"] >= {"fase", "neutro", "PE"}
    assert not [a for a in f.avisos if a.gravidade == "erro"]


@pytest.mark.parametrize("tipo", sorted(COM_NEUTRO))
def test_sensor_fotocelula_e_minuteria_levam_neutro(obra, tipo):
    sala(obra)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    s = obra.lancar(tipo, 5.8, 2.0) if tipo != "sensor_presenca_teto" else obra.lancar(tipo, 4.8, 2.0)
    obra.comando(luz, s)
    ed.lancar_automatico(obra.p, obra.cat)
    assert condutores_em(obra, s.id)["C1"] >= {"fase", "neutro", "retorno", "PE"}
    assert not avisos(obra, "comando-incompleto") and not avisos(obra, "interruptor-sem-comando")


def test_interruptor_comum_continua_sem_neutro(obra):
    sala(obra)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    s = obra.lancar("interruptor", 5.8, 2.0)
    obra.comando(luz, s)
    ed.lancar_automatico(obra.p, obra.cat)
    assert condutores_em(obra, s.id)["C1"] == {"fase", "retorno", "PE"}


def test_dois_sensores_no_mesmo_comando_nao_fazem_paralelo(obra):
    sala(obra)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    obra.comando(luz, obra.lancar("sensor_presenca", 5.8, 2.0), obra.lancar("sensor_presenca", 3.0, 3.8))
    ed.lancar_automatico(obra.p, obra.cat)
    assert avisos(obra, "comando-incompleto")


def test_sensor_sem_luz_avisa_como_interruptor_sem_comando(obra):
    sala(obra)
    obra.lancar("luz_teto", 3.0, 2.0, "C1")
    s = obra.lancar("fotocelula", 5.8, 2.0)
    ed.lancar_automatico(obra.p, obra.cat)
    assert avisos(obra, "interruptor-sem-comando")


@pytest.mark.parametrize("tipo", SEM_FIACAO)
def test_sem_fiacao_calculada_avisa_nao_tem_carga_e_nao_comanda(obra, tipo):
    sala(obra)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    e = obra.lancar(tipo, 5.8, 2.0)
    assert not el.tem_carga(obra.cat, e)
    with pytest.raises(op.ErroOperacao):
        obra.comando(luz, e)
    (aviso,) = avisos(obra, "fiacao-nao-calculada")
    assert aviso.gravidade == "aviso" and aviso.itens == (e.id,) and "não" in aviso.texto


def test_emergencia_nao_aceita_comando_nem_avisa_falta_dele(obra):
    sala(obra)
    e = obra.lancar("luz_emergencia", 5.8, 2.0, "C1")
    obra.lancar("caixa_passagem", 2.0, 2.0)                  # por onde o circuito sai do quadro
    chave = obra.lancar("interruptor", 3.0, 3.8)
    with pytest.raises(op.ErroOperacao):
        obra.comando(e, chave)
    ed.lancar_automatico(obra.p, obra.cat)
    assert not avisos(obra, "luz-sem-comando")
    assert condutores_em(obra, e.id)["C1"] >= {"fase", "neutro", "PE"}
    obra.lancar("luz_teto", 3.0, 2.0, "C1")
    ed.lancar_automatico(obra.p, obra.cat)
    assert avisos(obra, "luz-sem-comando")                          # o ponto de luz comum continua avisando


def test_auto_circuitar_separa_forca_e_manda_ventilador_para_a_iluminacao(obra):
    sala(obra)
    ventilador = obra.lancar("ventilador_teto", 3.0, 2.0)
    luz = obra.lancar("luz_teto", 2.0, 2.0)
    chuveiro = obra.lancar("ponto_forca", 5.8, 3.0)
    ar = obra.lancar("ponto_forca", 5.8, 1.0, aparelho="Ar-condicionado", potencia=1500.0)
    micro = obra.lancar("tomada", 2.0, 0.2, tipo_circuito="TUE", potencia=1500.0, tensao="127")
    conj = obra.lancar("interruptor_tomada", 4.0, 0.2)
    el.auto_circuitar(obra.p, obra.cat)
    p = obra.p
    nome = {e.id: p.elemento(e.id).params["circuito"] for e in (ventilador, luz, chuveiro, ar, micro, conj)}
    assert nome[ventilador.id] == nome[luz.id] and el.circuito(p, nome[luz.id]).tipo == "Iluminação"
    tue = [nome[x.id] for x in (chuveiro, ar, micro)]
    assert len(set(tue)) == 3 and all(el.circuito(p, c).tipo == "TUE" for c in tue)
    assert el.circuito(p, nome[chuveiro.id]).ligacao == "F-F" and el.circuito(p, nome[micro.id]).ligacao == "F-N"
    assert el.circuito(p, nome[conj.id]).tipo == "TUG"


def test_conjunto_atras_da_porta_tambem_avisa(obra):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (6, 0))
    porta = op.nova_abertura(obra.p, w.id, "porta", 3.0, 0.9, 2.1, 0.0)
    s = obra.lancar("interruptor_tomada", 2.3, 0.2)
    obra.lancar("sensor_presenca", 2.0, 0.2)
    assert esquadrias.interruptores_atras(obra.p) == [(s.id, porta.id)]


def test_catalogo_copiado_por_versao_antiga_ganha_tipos_e_marcas(tmp_path):
    dados = json.loads(FABRICA.read_text(encoding="utf-8"))
    dados["elementos"] = [e for e in dados["elementos"] if e["id"] not in NOVOS]
    for e in dados["elementos"]:
        for marca in ("comando", "neutro_no_comando", "sem_comando", "fiacao_nao_calculada"):
            e.pop(marca, None)
    next(e for e in dados["elementos"] if e["id"] == "interruptor")["nome"] = "Meu interruptor"
    arquivo = tmp_path / "catalogo.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    cat, avisos_ = Catalogo.carregar(arquivo)
    assert avisos_ == [] and all(i in cat for i in NOVOS)
    assert cat["interruptor"]["nome"] == "Meu interruptor" and cat["interruptor"]["comando"] is True


def test_pontos_novos_tem_composicao_sem_marca(obra):
    for k, ident in enumerate(NOVOS):
        obra.lancar(ident, 3.0 * k, 0.0)
    cad = Cadastro.carregar(None)[0]
    itens = pontos.levantar(obra.p, obra.cat, cad)
    assert [i.descricao for i in itens if i.origem == "sem composição"] == []
    assert all(cad.peca(i.peca) is not None for i in itens if "{" not in i.peca and i.peca)
    assert {i.peca for i in itens} >= {"acess:conector_forca", "ventilador:teto_luz", "luminaria:emergencia",
                                       "modulo:int_simples", "modulo:tomada_10A"}


def test_ponto_de_forca_nao_leva_o_aparelho_na_lista(obra):
    obra.lancar("ponto_forca", 0.0, 0.0)
    cad = Cadastro.carregar(None)[0]
    descricoes = " ".join(i.descricao.lower() for i in pontos.levantar(obra.p, obra.cat, cad))
    assert "chuveiro" not in descricoes and "saída de fio" in descricoes
