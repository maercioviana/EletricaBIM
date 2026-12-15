# SPDX-License-Identifier: GPL-3.0-or-later
"""Limite de eletrodutos por caixa de teto: aproveita as caixas lançadas e avisa; não cria (A27)."""
import time

import pytest

from eletricabim.arquivos import ebim
from eletricabim.calculo import fiacao
from eletricabim.calculo.circuitos import Config, ErroCalculo
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import regras, vagas
from eletricabim.modelo.projeto import Projeto
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


@pytest.mark.parametrize("valor", [0, 3, 17])
def test_limite_fora_de_4_a_16_e_recusado(valor):
    with pytest.raises(ErroCalculo, match="4 a 16"):
        Config(max_eletrodutos_caixa=valor)


@pytest.mark.parametrize("valor", [4, 16])
def test_limites_4_e_16_sao_aceitos(valor):
    assert Config(max_eletrodutos_caixa=valor).max_eletrodutos_caixa == valor


def test_projeto_salvo_com_limite_fora_da_faixa_ainda_abre(tmp_path, projeto):
    projeto.eletrica["max_eletrodutos_caixa"] = 1
    ebim.salvar(projeto, tmp_path / "a.ebim")
    assert ebim.abrir(tmp_path / "a.ebim").eletrica["max_eletrodutos_caixa"] == 1


# ---------------------------------------------------------------- a cena do projeto de teste

def tres_ambientes(obra):
    p, pav = obra.p, obra.pav
    obra.paredes(((0, 0), (9.45, 0)), ((9.45, 0), (9.45, 3.15)), ((9.45, 3.15), (0, 3.15)), ((0, 3.15), (0, 0)),
                 ((3.15, 0), (3.15, 3.15)), ((6.3, 0), (6.3, 3.15)))
    for nome, x, uso in (("Sala", 1.6, "seco"), ("Quarto", 4.7, "seco"), ("Cozinha", 7.85, "cozinha/serviço")):
        op.novo_ambiente(p, pav, x, 1.6, nome, uso)
    baixo, _, cima, _, d1, d2 = p.paredes
    for w, centro in ((baixo, 1.2), (d1, 0.8), (d2, 0.8)):
        op.nova_abertura(p, w.id, "porta", centro, 0.9, 2.1, 0.0)
    for x in (1.6, 4.7, 7.85):
        op.nova_abertura(p, cima.id, "janela", 9.45 - x, 1.2, 1.0, 1.1)
    obra.quadro(0.2, 2.2)
    luzes = [obra.lancar("luz_teto", x, 1.575, "C1") for x in (1.575, 4.725, 7.875)]
    for (x, y), luz in zip(((1.95, 0.15), (3.35, 1.45), (6.5, 1.45)), luzes):
        obra.comando(luz, obra.lancar("interruptor", x, y))
    for x, y in ((0.55, 3.0), (3.0, 2.2), (2.6, 0.15), (3.65, 3.0), (6.15, 2.2), (4.9, 0.15)):
        obra.lancar("tomada", x, y, "C2")
    for tipo, x, y in (("tomada", 8.0, 0.15), ("tomada_media", 6.75, 3.0), ("tomada_media", 8.9, 3.0),
                       ("tomada_media", 9.3, 1.6)):
        obra.lancar(tipo, x, y, "C3")
    obra.lancar("tomada_alta", 5.75, 3.0, "C4")
    return luzes


def caixas_de_teto(obra):
    return [e for e in obra.p.elementos if regras.papel(obra.p, obra.cat, e) in ("passagem_teto", "teto_proprio")]


def maior(obra):
    n = vagas.entradas(obra.p)
    return max(n[e.id] for e in caixas_de_teto(obra))


def sadio(obra):
    r = calcular_projeto(obra.p, obra.cat)
    f = fiacao.calcular_fiacao(obra.p, obra.cat, r.circuitos)
    assert all(c.ligado for c in f.continuidade.values()), {k: c.soltos for k, c in f.continuidade.items()}
    assert all(c.valido for c in r.circuitos.values())
    for d in obra.p.eletrodutos:
        assert regras.problemas(obra.p, obra.cat, d) == [], (d.id, d.circuito)
    return r


def retrato(obra):
    onde = {e.id: (round(e.x, 6), round(e.y, 6)) for e in obra.p.elementos}
    return sorted((d.circuito, onde[d.origem], onde[d.destino], d.via, str(d.curva)) for d in obra.p.eletrodutos)


def test_tres_ambientes_liga_tudo_e_avisa_as_caixas_cheias(obra):
    tres_ambientes(obra)
    antes = {e.id for e in obra.p.elementos}
    avisos = ed.lancar_automatico(obra.p, obra.cat)["avisos"]
    n = vagas.entradas(obra.p)
    cheias = [e.id for e in caixas_de_teto(obra) if n[e.id] > 6]
    assert {e.id for e in obra.p.elementos} == antes and cheias
    assert len(avisos) == len(cheias) and all(any(f"({i})" in a for a in avisos) for i in cheias)
    r = sadio(obra)
    assert sorted(a.itens[0] for a in r.avisos if a.codigo == "caixa-cheia") == sorted(cheias)


def test_regras_continuam(obra):
    tres_ambientes(obra)
    ed.lancar_automatico(obra.p, obra.cat)
    qd = next(e for e in obra.p.elementos if e.tipo == "quadro")
    saidas = sorted(d.circuito for d in obra.p.eletrodutos if qd.id in (d.origem, d.destino))
    assert saidas == ["C1", "C2", "C3", "C4"] and all(d.circuito and d.curva for d in obra.p.eletrodutos)


def test_limite_maior_nao_avisa_mais_caixas(catalogo):
    quantas = []
    for limite in (6, 12):
        obra = Obra(Projeto.novo(), catalogo)
        tres_ambientes(obra)
        obra.p.eletrica["max_eletrodutos_caixa"] = limite
        quantas.append(len(ed.lancar_automatico(obra.p, obra.cat)["avisos"]))
    assert quantas[1] < quantas[0], quantas


def test_lancar_duas_vezes_igual_e_sem_acumular(obra):
    tres_ambientes(obra)
    ed.lancar_automatico(obra.p, obra.cat)
    antes, n = retrato(obra), len(obra.p.elementos)
    ed.lancar_automatico(obra.p, obra.cat)
    assert retrato(obra) == antes and len(obra.p.elementos) == n


def test_manual_nao_muda(obra):
    luzes = tres_ambientes(obra)
    d = obra.liga(luzes[0], luzes[1], "C2", curva=[[0.3, 0.3], [0.7, 0.3]])
    guardado = (d.origem, d.destino, [list(x) for x in d.curva])
    ed.lancar_automatico(obra.p, obra.cat)
    x = obra.p.eletroduto(d.id)
    assert (x.origem, x.destino, x.curva) == guardado and not x.automatico
    sadio(obra)


def test_lotada_so_com_manuais_avisa_e_o_automatico_nao_acrescenta(obra):
    obra.sala()
    obra.quadro()
    cheia = obra.lancar("caixa_passagem", 4, 2)
    for k in range(7):
        obra.liga(cheia, obra.lancar("tomada", 0.6 + k, 0.2, f"C{k + 1}"))
    nova = obra.lancar("tomada", 4.5, 3.8, "C9")
    ed.lancar_automatico(obra.p, obra.cat)
    assert any(nova.id in (d.origem, d.destino) for d in obra.p.eletrodutos)
    assert [a for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if a.codigo == "caixa-cheia"
            and cheia.id in a.itens]


def test_um_circuito_com_mais_descidas_que_o_limite(obra):
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0)
    obra.lancar("luz_teto", 2, 2, "C2")
    for x in (0.6, 1.4, 2.4, 3.4):
        obra.lancar("tomada", x, 3.8, "C1")
        obra.lancar("tomada", x, 0.2, "C1")
    assert ed.lancar_automatico(obra.p, obra.cat)["avisos"] == []
    assert maior(obra) <= 6
    sadio(obra)


def test_comodo_pequeno_lanca_e_avisa(obra):
    obra.sala(0, 0, 1.35, 1.35)
    obra.quadro(0.2, 0.7, fases="Trifásico")
    obra.lancar("luz_teto", 0.68, 0.68, "C1")
    for k in range(2, 9):
        obra.lancar("tomada", 0.2 + 0.13 * k, 1.2, f"C{k}")
    inicio = time.perf_counter()
    avisos = ed.lancar_automatico(obra.p, obra.cat)["avisos"]
    assert time.perf_counter() - inicio < 10.0
    f = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert all(c.ligado for c in f.continuidade.values())
    assert any("acima do limite de 6" in a for a in avisos)


def test_ponto_fora_de_ambiente_nao_quebra(obra):
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0, fases="Trifásico")
    for k in range(8):
        obra.lancar("tomada", 6.0 + 0.5 * k, 1.0, f"C{k + 1}")
    obra.lancar("caixa_passagem", 7.5, 2.0)                  # fora dos ambientes, lançada à mão
    ed.lancar_automatico(obra.p, obra.cat)
    f = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert all(c.ligado for c in f.continuidade.values())


# ------------------------------------------------------------ achados da revisão final

def sala_e_quarto(obra, tomadas_sala):
    """Dois cômodos de 4 x 4 m: C1 com duas luzes comandadas; C2 na sala; C3 com 6 tomadas no quarto."""
    obra.paredes(((0, 0), (8, 0)), ((8, 0), (8, 4)), ((8, 4), (0, 4)), ((0, 4), (0, 0)), ((4, 0), (4, 4)))
    obra.quadro(0.2, 2.0, fases="Trifásico")
    for x, xs in ((2.0, 1.0), (6.0, 5.0)):
        luz = obra.lancar("luz_teto", x, 2.0, "C1")
        obra.comando(luz, obra.lancar("interruptor", xs, 0.2))
    for k in range(tomadas_sala):
        obra.lancar("tomada", 1.5 + k, 3.8, "C2")
    for x, y in ((5.0, 3.8), (6.0, 3.8), (7.0, 3.8), (6.0, 0.2), (7.0, 0.2), (7.8, 2.0)):
        obra.lancar("tomada", x, y, "C3")


@pytest.mark.parametrize("tomadas_sala", [1, 2])
def test_sala_e_quarto_cabem_no_limite(obra, tomadas_sala):
    sala_e_quarto(obra, tomadas_sala)
    assert ed.lancar_automatico(obra.p, obra.cat)["avisos"] == []
    assert maior(obra) <= 6
    sadio(obra)


def test_trecho_longo_com_varios_circuitos_avisa_cada_caixa_cheia(obra):
    obra.sala(0, 0, 40, 4)
    obra.quadro(0.12, 2.0, fases="Trifásico")
    obra.lancar("luz_teto", 36.0, 2.0, "C1")
    for k in range(7):
        obra.lancar("tomada", 36 + 0.4 * k, 0.12, f"C{k + 1}")
    avisos = ed.lancar_automatico(obra.p, obra.cat)["avisos"]
    n = vagas.entradas(obra.p)
    cheias = [e.id for e in caixas_de_teto(obra) if n[e.id] > 6]
    assert cheias and all(any(f"({i})" in a for a in avisos) for i in cheias), (cheias, avisos)
    assert any("sem caixa de passagem" in a for a in avisos)
    assert all(any(e.id in (d.origem, d.destino) for d in obra.p.eletrodutos)
               for e in obra.p.elementos if e.params.get("circuito"))


def test_limite_antigo_fora_da_faixa_recusa_com_mensagem(obra):
    tres_ambientes(obra)
    obra.p.eletrica["max_eletrodutos_caixa"] = 20
    with pytest.raises(op.ErroOperacao, match="4 a 16"):
        ed.lancar_automatico(obra.p, obra.cat)
