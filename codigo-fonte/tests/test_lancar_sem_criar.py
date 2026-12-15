# SPDX-License-Identifier: GPL-3.0-or-later
"""O lançamento automático cria só eletrodutos: nenhum ponto nem caixa (A27, no lugar da A20)."""
import pytest

from eletricabim.modelo import automatico
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from eletricabim.modelo import regras, vagas
from eletricabim.modelo.projeto import Pavimento, Projeto
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def dois_comodos(obra):
    obra.paredes(((0, 0), (8, 0)), ((8, 0), (8, 4)), ((8, 4), (0, 4)), ((0, 4), (0, 0)), ((4, 0), (4, 4)))


def sala_com_luz(obra):
    obra.sala()
    obra.quadro()
    obra.lancar("luz_teto", 4, 2, "C1")
    obra.lancar("tomada", 6.0, 3.8, "C2")


def comodo_sem_teto(obra):
    dois_comodos(obra)
    obra.quadro(0.2, 3.0)
    obra.lancar("tomada", 6.0, 3.8, "C1")


def muitas_descidas(obra):
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0)
    obra.lancar("luz_teto", 2, 2, "C2")
    for x in (0.6, 1.4, 2.4, 3.4):
        obra.lancar("tomada", x, 3.8, "C1")
        obra.lancar("tomada", x, 0.2, "C1")


def muitos_circuitos(obra):
    """Sete circuitos de tomada e uma luz só: cada circuito precisa descer do teto."""
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0, fases="Trifásico")
    obra.lancar("luz_teto", 2, 2, "C1")
    for k in range(2, 9):
        obra.lancar("tomada", 0.4 * k, 3.8, f"C{k}")


def sala_comprida(obra):
    obra.sala(0, 0, 30, 4)
    obra.quadro(0.2, 2.0)
    obra.lancar("luz_teto", 28.0, 2.0, "C1")


CENAS = (sala_com_luz, comodo_sem_teto, muitas_descidas, muitos_circuitos, sala_comprida)


def ids(p):
    return {e.id for e in p.elementos}


def retrato(p):
    return sorted((d.circuito, d.origem, d.destino, d.via, str(d.curva)) for d in p.eletrodutos)


def maior(obra):
    n = vagas.entradas(obra.p)
    return max(n[e.id] for e in obra.p.elementos
               if regras.papel(obra.p, obra.cat, e) in ("passagem_teto", "teto_proprio"))


def ligado(p, e):
    return any(e.id in (d.origem, d.destino) for d in p.eletrodutos)


@pytest.mark.parametrize("cena", CENAS, ids=lambda c: c.__name__)
def test_nenhum_elemento_a_mais(obra, cena):
    cena(obra)
    antes = ids(obra.p)
    ed.lancar_automatico(obra.p, obra.cat)
    assert ids(obra.p) == antes


def test_trecho_longo_sai_inteiro(obra):
    sala_comprida(obra)
    ed.lancar_automatico(obra.p, obra.cat)
    assert max(ed.comprimento_horizontal(obra.p, d) for d in obra.p.eletrodutos) > ed.TRECHO_MAXIMO


def test_aproveita_caixa_do_usuario_antes_de_passar_do_limite(catalogo):
    achados = []
    for com_caixa in (False, True):
        o = Obra(Projeto.novo(), catalogo)
        muitos_circuitos(o)
        if com_caixa:
            o.lancar("caixa_passagem", 3.0, 2.0)
        ed.lancar_automatico(o.p, o.cat)
        achados.append(maior(o))
    assert achados[1] < achados[0], achados


def test_sem_outra_caixa_liga_acima_do_limite(obra):
    muitos_circuitos(obra)
    ed.lancar_automatico(obra.p, obra.cat)
    assert all(ligado(obra.p, e) for e in obra.p.elementos if e.params.get("circuito"))
    assert maior(obra) > 6


def test_caixa_antiga_do_programa(obra):
    """Projeto salvo antes: a caixa que o programa criou fica enquanto um trecho a usar."""
    sala_com_luz(obra)
    usada, sem_uso = obra.lancar("caixa_passagem", 2.0, 2.0), obra.lancar("caixa_passagem", 6.0, 1.0)
    usada.automatico = sem_uso.automatico = True
    luz = next(e for e in obra.p.elementos if e.tipo == "luz_teto")
    manual = obra.liga(luz, usada, "C1")
    ed.lancar_automatico(obra.p, obra.cat)
    assert usada.id in ids(obra.p) and sem_uso.id not in ids(obra.p)
    assert obra.p.eletroduto(manual.id) is not None
    primeiro = retrato(obra.p)
    ed.lancar_automatico(obra.p, obra.cat)
    assert retrato(obra.p) == primeiro


def test_comodo_so_com_tomadas_nao_ganha_ligacao_proibida(obra):
    dois_comodos(obra)
    obra.quadro(0.2, 3.0)
    obra.lancar("luz_teto", 2.0, 2.0, "C1")
    for x, y in ((5.0, 3.8), (6.5, 3.8), (7.8, 2.0), (6.0, 0.2)):
        obra.lancar("tomada", x, y, "C2")
    ed.lancar_automatico(obra.p, obra.cat)
    for d in obra.p.eletrodutos:
        assert not [x for x in regras.problemas(obra.p, obra.cat, d) if x.recusa], d.id
        a, b = obra.p.elemento(d.origem), obra.p.elemento(d.destino)
        if d.via == "laje" and "quadro" not in (a.tipo, b.tipo):
            assert not (a.parede and b.parede)


def test_trecho_manual_nao_muda(obra):
    sala_com_luz(obra)
    qd, luz = (next(e for e in obra.p.elementos if e.tipo == t) for t in ("quadro", "luz_teto"))
    d = obra.liga(qd, luz, "C1")
    guardado = (d.origem, d.destino, d.circuito, [list(x) for x in d.curva])
    ed.lancar_automatico(obra.p, obra.cat)
    x = obra.p.eletroduto(d.id)
    assert (x.origem, x.destino, x.circuito, x.curva) == guardado and not x.automatico


# -- os avisos dizem onde -------------------------------------------------------------

def avisos_de(obra):
    return ed.lancar_automatico(obra.p, obra.cat)["avisos"]


def test_aviso_de_ponto_sem_caminho_diz_o_comodo_e_os_pontos(obra):
    dois_comodos(obra)
    op.novo_ambiente(obra.p, obra.pav, 6.0, 2.0, "Quarto", "seco")
    obra.quadro(0.2, 3.0)
    obra.lancar("luz_teto", 2.0, 2.0, "C1")
    a, b = obra.lancar("tomada", 6.0, 3.8, "C2"), obra.lancar("tomada", 7.8, 2.0, "C2")
    (aviso,) = avisos_de(obra)
    assert aviso == (f"C2: sem caminho a partir do quadro no cômodo «Quarto»: Tomada ({a.id}), Tomada ({b.id}). "
                     "Lance um ponto de luz ou uma caixa de teto no cômodo, ou ligue à mão."), aviso


def test_aviso_em_comodo_sem_nome_e_fora_dos_comodos(obra):
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0)
    obra.lancar("luz_teto", 2.0, 2.0, "C1")
    obra.lancar("tomada", 7.0, 1.0, "C2")
    (aviso,) = avisos_de(obra)
    assert aviso.startswith("C2: sem caminho a partir do quadro fora dos cômodos: Tomada (") and         aviso.endswith("Lance uma caixa de teto perto deles, ou ligue à mão."), aviso
    o = Obra(Projeto.novo(), obra.cat)
    dois_comodos(o)
    o.quadro(0.2, 3.0)
    o.lancar("luz_teto", 2.0, 2.0, "C1")
    o.lancar("tomada", 6.0, 3.8, "C2")
    assert "no cômodo sem nome:" in avisos_de(o)[0]


def test_sem_nenhum_ponto_de_teto(obra):
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0)
    obra.lancar("tomada", 2.0, 3.8, "C1")
    res = ed.lancar_automatico(obra.p, obra.cat)
    qd = next(e for e in obra.p.elementos if e.tipo == "quadro")
    assert res["eletrodutos"] == 0 and not ligado(obra.p, qd)
    (aviso,) = res["avisos"]
    assert aviso.endswith("O quadro só sai para um ponto de luz ou uma caixa de teto."), aviso


def test_aviso_de_comodo_que_tem_ponto_de_teto_manda_ligar_a_mao(obra):
    """Com ponto de teto no cômodo, o que falta não é caixa: a frase não manda lançar uma."""
    sala_com_luz(obra)
    tomada = next(e for e in obra.p.elementos if e.tipo == "tomada")
    (aviso,) = automatico.sem_caminho(automatico._Pavimento(obra.p, obra.cat, obra.pav), "C2", [tomada.id])
    assert aviso.endswith(f"Tomada ({tomada.id}). Ligue à mão."), aviso


def test_aviso_de_caixa_cheia_diz_o_comodo_e_o_que_fazer(obra):
    muitos_circuitos(obra)
    op.novo_ambiente(obra.p, obra.pav, 1.0, 1.0, "Sala", "seco")
    luz = next(e for e in obra.p.elementos if e.tipo == "luz_teto")
    avisos = avisos_de(obra)
    n = vagas.entradas(obra.p)[luz.id]
    assert avisos == [f"Ponto de luz ({luz.id}), no cômodo «Sala»: {n} eletrodutos, acima do limite de 6. Use "
                      "«Dividir caixa» para dizer onde entra uma caixa nova e o que passa para ela."], avisos


def test_aviso_de_trecho_longo(obra):
    sala_comprida(obra)
    avisos = avisos_de(obra)
    longos = [d for d in obra.p.eletrodutos if ed.comprimento_horizontal(obra.p, d) > ed.TRECHO_MAXIMO]
    assert longos and avisos == [
        f"C1: eletroduto {d.id} tem {ed.comprimento_horizontal(obra.p, d):.1f}".replace(".", ",")
        + " m em planta, mais de 15 m sem caixa de passagem." for d in longos], avisos


def test_dois_pavimentos_um_sem_ponto_de_teto(obra):
    sala_com_luz(obra)
    obra.p.pavimentos.append(Pavimento("pv2", "Superior", 3.0))
    for a_, b_ in (((0, 0), (4, 0)), ((4, 0), (4, 4)), ((4, 4), (0, 4)), ((0, 4), (0, 0))):
        op.nova_parede(obra.p, "pv2", a_, b_)
    op.novo_elemento(obra.p, obra.cat, "quadro", "pv2", 0.2, 2.0, {"nome_qd": "QD-1", "fases": "Bifásico"})
    de_cima = op.novo_elemento(obra.p, obra.cat, "tomada", "pv2", 2.0, 3.8, {"circuito": "C2"})
    res = ed.lancar_automatico(obra.p, obra.cat)
    assert res["eletrodutos"] > 0 and not ligado(obra.p, de_cima)
    (aviso,) = res["avisos"]
    assert aviso.startswith("Superior: C2: sem caminho") and de_cima.id in aviso


@pytest.mark.parametrize("como", ["copiar", "espelhar"])
def test_copia_de_caixa_antiga_do_programa_e_da_pessoa(obra, como):
    """A cópia foi a pessoa que fez: o lançamento não pode apagá-la como se fosse do programa."""
    sala_com_luz(obra)
    antiga = obra.lancar("caixa_passagem", 6.0, 1.0)
    antiga.automatico = True
    if como == "copiar":
        (nova,) = op.copiar(obra.p, obra.cat, [antiga.id], 0.0, 2.0)
    else:
        (nova,) = paredes.espelhar(obra.p, obra.cat, [antiga.id], (0.0, 2.0), (8.0, 2.0), manter=True)
    copia = obra.p.elemento(nova)
    assert not copia.automatico and regras.papel(obra.p, obra.cat, copia) == "passagem_teto"
    ed.apagar_automaticos(obra.p)
    assert nova in ids(obra.p)
