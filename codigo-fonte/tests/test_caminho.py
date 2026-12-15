# SPDX-License-Identifier: GPL-3.0-or-later
"""Ligar interruptor, verificar caminho, ligações sugeridas e os traços dos condutores."""
import pytest
from obra import Obra
from test_interface import janela                                               # noqa: F401

from eletricabim.calculo import caminho
from eletricabim.calculo.fiacao import calcular_fiacao
from eletricabim.desenho import planta, simbolos
from eletricabim.interface import ferramentas
from eletricabim.modelo import automatico
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo.operacoes import ErroOperacao


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def casa(o, comandada=False):
    o.sala()
    q = o.quadro()
    luz = o.lancar("luz_teto", 4.0, 2.0, "C1")
    s = o.lancar("interruptor", 7.8, 2.0)
    t = o.lancar("tomada", 4.0, 0.1, "C2")
    if comandada:
        ed.ligar_interruptor(o.p, o.cat, [luz.id], s.id, "interruptor")
    return q, luz, s, t


def por_ponto(o, ids=None):
    return {r.ponto: r for r in caminho.verificar(o.p, o.cat, ids)}


def test_sem_eletroduto_tudo_falha_e_a_sugestao_completa(obra):
    q, luz, s, t = casa(obra, comandada=True)
    antes = obra.p.para_dict()
    achados = caminho.verificar(obra.p, obra.cat)
    assert {r.ponto for r in achados if not r.ok} == {luz.id, t.id}
    assert "Interruptor sem energia" in por_ponto(obra)[luz.id].texto
    sugestoes, motivos = caminho.sugerir(obra.p, obra.cat, achados)
    assert len(sugestoes) == 2 and not motivos
    assert obra.p.para_dict() == antes                                  # sugerir não muda nada
    caminho.aplicar(obra.p, obra.cat, sugestoes)
    assert all(r.ok for r in caminho.verificar(obra.p, obra.cat))
    funcoes = {c.funcao for x in calcular_fiacao(obra.p, obra.cat).por_duto.values() for c in x}
    assert funcoes == {"fase", "neutro", "retorno", "PE"}


def test_interruptor_com_energia_e_luz_sem_retorno(obra):
    """Falta só um pedaço: a sugestão cria só ele e não mexe no que já existe."""
    q, luz, s, t = casa(obra, comandada=True)
    d = obra.liga(q, luz, "C1")
    r = por_ponto(obra, [s.id])
    assert set(r) == {luz.id} and not r[luz.id].ok and r[luz.id].faltam == (s.id,)
    feito = automatico.completar(obra.p, obra.cat, [s.id])
    assert len(feito["eletrodutos"]) == 1 and obra.p.eletroduto(d.id) is not None
    assert por_ponto(obra)[luz.id].ok and not por_ponto(obra)[t.id].ok
    assert automatico.completar(obra.p, obra.cat, [s.id])["eletrodutos"] == []


def test_luz_sem_interruptor_ganha_sugestao_de_comando_do_mesmo_comodo(obra):
    _, luz, s, t = casa(obra)
    achados = caminho.verificar(obra.p, obra.cat)
    assert "não tem comando" in por_ponto(obra)[luz.id].texto and not por_ponto(obra)[s.id].ok
    sugestoes, _ = caminho.sugerir(obra.p, obra.cat, achados)
    assert sugestoes[0].comando == ((luz.id,), (s.id,))
    caminho.aplicar(obra.p, obra.cat, sugestoes)
    assert all(r.ok for r in caminho.verificar(obra.p, obra.cat))


def test_sem_circuito_e_sem_quadro_dizem_o_motivo(obra):
    obra.sala()
    t = obra.lancar("tomada", 4.0, 0.1)
    assert "Sem circuito" in por_ponto(obra)[t.id].texto
    from eletricabim.modelo import eletrico as el
    el.atribuir(obra.p, obra.cat, [t.id], "C1")
    assert "não está lançado" in por_ponto(obra)[t.id].texto


def test_ligar_interruptor_troca_o_tipo_e_junta_os_paralelos(obra):
    _, luz, s, _ = casa(obra)
    outro = obra.lancar("interruptor", 1.0, 3.9)
    meio = obra.lancar("interruptor", 3.0, 3.9)
    ed.ligar_interruptor(obra.p, obra.cat, [luz.id], s.id, "interruptor", "Paralelo")
    ed.ligar_interruptor(obra.p, obra.cat, [luz.id], meio.id, "interruptor", "Intermediário")
    c = ed.ligar_interruptor(obra.p, obra.cat, [luz.id], outro.id, "interruptor", "Paralelo")
    assert c.interruptores == [s.id, meio.id, outro.id] and len(obra.p.comandos) == 1
    c = ed.ligar_interruptor(obra.p, obra.cat, [luz.id], s.id, "sensor_presenca")      # outro tipo: só ele comanda
    assert c.interruptores == [s.id] and s.tipo == "sensor_presenca"


def test_teclas_limitam_os_grupos_e_uma_tecla_junta(obra):
    _, luz, s, _ = casa(obra, comandada=True)
    b, c, d = (obra.lancar("luz_teto", x, 3.0, "C1") for x in (2.0, 5.0, 6.0))
    ed.ligar_interruptor(obra.p, obra.cat, [b.id], s.id, "interruptor", "Simples", 2)
    assert len(obra.p.comandos) == 2
    with pytest.raises(ErroOperacao, match="teclas"):
        ed.ligar_interruptor(obra.p, obra.cat, [c.id], s.id, "interruptor", "Simples", 2)
    obra.p.comandos = []
    ed.ligar_interruptor(obra.p, obra.cat, [luz.id], s.id, "interruptor", "Simples", 1)
    junto = ed.ligar_interruptor(obra.p, obra.cat, [d.id], s.id, "interruptor", "Simples", 1)
    assert junto.luzes == [luz.id, d.id] and len(obra.p.comandos) == 1
    outra = obra.lancar("luz_teto", 3.0, 1.0, "C9")
    with pytest.raises(ErroOperacao, match="circuitos diferentes"):
        ed.ligar_interruptor(obra.p, obra.cat, [luz.id, outra.id], s.id, "interruptor")


def test_tracos_da_norma():
    """Fase cruza, neutro cruza com gancho, retorno fica de um lado, terra fica de um lado com barra."""
    def alturas(funcao):
        linhas, _ = planta.tracos_dos_condutores([funcao], 1.0, 1.0)
        return [[y for _, y in linha] for linha in linhas]
    assert alturas("fase") == [[1.0, -1.0]] and alturas("retorno") == alturas("paralelo") == [[1.0, 0]]
    assert alturas("neutro") == [[1.0, 1.0, -1.0]] and alturas("PE") == [[0, 1.0], [1.0, 1.0]]


def test_planta_desenha_um_traco_por_condutor_e_os_rotulos_da_norma(obra):
    _, luz, s, t = casa(obra, comandada=True)
    caminho.aplicar(obra.p, obra.cat, caminho.sugerir(obra.p, obra.cat, caminho.verificar(obra.p, obra.cat))[0])
    f = calcular_fiacao(obra.p, obra.cat)
    tracos = planta.cena(obra.p, obra.cat, obra.pav)
    for d, fios in f.por_duto.items():
        esperado = sum(2 if c.funcao == "PE" else 1 for c in fios)         # a proteção leva a haste e a barra
        assert sum(bool(x.extra.get("condutor")) and x.item == d for x in tracos) == esperado
    rotulo = {x.item: x.texto for x in tracos if x.tipo == "texto"}
    assert rotulo[luz.id].startswith("a -1- ") and rotulo[s.id] == "a" and rotulo[t.id].startswith("-2-")


def test_altura_e_funcao_mudam_o_simbolo():
    def cheios(nome, **p):
        return sum(x[-1] is True for x in simbolos.primitivas(nome, p) if x[0] in "PC")
    assert [cheios("tomada", altura=h) for h in (0.3, 1.1, 2.0)] == [0, 1, 1]
    assert [cheios("interruptor", funcao=f) for f in ("Simples", "Paralelo", "Intermediário")] == [0, 1, 1]
    assert len({repr(simbolos.primitivas("interruptor", {"teclas": n})) for n in (1, 2, 3)}) == 3


@pytest.fixture
def tela(janela, monkeypatch):                                                  # noqa: F811
    o = Obra(janela.doc.projeto, janela.catalogo)
    itens = casa(o)
    janela.atualizar_tudo()
    janela.erros = []
    monkeypatch.setattr(janela, "mostrar_erro", janela.erros.append)
    return janela, o, itens


def test_ferramenta_luzes_depois_interruptor_e_energia(tela, monkeypatch):
    j, o, (_, luz, s, _) = tela
    perguntas = []
    monkeypatch.setattr(j, "perguntar_confirmacao", lambda *a: perguntas.append(a) or True)
    monkeypatch.setattr(j.caminho, "escolher", lambda luzes, chave: ("interruptor", "Dimmer", 1))
    j.executar_comando("ligarinterruptor")
    f = j.vista.ferramenta
    assert isinstance(f, ferramentas.LigarInterruptor)
    f.ponto(planta.centro_simbolo(j.catalogo, s, 0.25))
    assert "Primeiro" in j.mensagem.text() and not perguntas
    f.ponto((luz.x + 0.1, luz.y))
    assert f.luzes == [luz.id]
    f.ponto(planta.centro_simbolo(j.catalogo, s, 0.25))
    p = j.doc.projeto
    assert p.elemento(s.id).params["funcao"] == "Dimmer" and p.comandos[0].luzes == [luz.id]
    assert len(perguntas) == 1 and "QD-1" in perguntas[0][1] and f.luzes == []
    assert caminho.energizado(p, j.catalogo, s.id, "C1") and "energizado" in j.mensagem.text()


def test_paralelo_espera_o_par(tela, monkeypatch):
    j, o, (_, luz, s, _) = tela
    par = o.lancar("interruptor", 1.0, 3.9)
    monkeypatch.setattr(j, "perguntar_confirmacao", lambda *a: False)
    monkeypatch.setattr(j.caminho, "escolher", lambda *a: ("interruptor", "Paralelo", 1))
    assert j.caminho.ligar([luz.id], s.id) == "par"
    assert j.caminho.ligar([luz.id], par.id) == "feito"
    assert j.doc.projeto.comandos[0].interruptores == [s.id, par.id] and "sem energia" in j.mensagem.text()


def test_janela_de_tipos_e_verificar_caminho(tela):
    from eletricabim.interface.caminho_ui import DialogoInterruptor
    j, o, (_, luz, s, t) = tela
    d = DialogoInterruptor(j, [luz.id], s.id)
    assert d.escolhido() == ("interruptor", "Simples", 1) and d.sizeHint().height() <= 690
    j.executar_comando("verificarcaminho")
    w = j.caminho.tela
    assert w.isVisible() and w.tabela.rowCount() == 3 and w.lista.count() == 2
    w._mostrar([t.id])
    assert j.vista.selecao == [t.id]
    w.ligar()
    assert all(r.ok for r in w.resultados) and not w.b_ligar.isEnabled() and not j.erros
    j.doc.desfazer()
    assert not j.doc.projeto.eletrodutos


def test_lancamento_automatico_abre_as_sugestoes_quando_sobra_falha(tela):
    j, _, (_, luz, s, _) = tela
    j.executar_comando("lancareletrodutos")                                     # luz e interruptor ainda sem comando
    assert j.caminho.tela.isVisible() and j.caminho.tela.sugestoes[0].comando == ((luz.id,), (s.id,))
    j.caminho.tela.ligar()
    assert all(r.ok for r in caminho.verificar(j.doc.projeto, j.catalogo))


def test_caixa_cheia_nao_impede_a_sugestao_mas_e_avisada(obra):
    _, luz, s, _ = casa(obra, comandada=True)
    for k in range(6):                                                           # enche a caixa da luminária
        c = obra.lancar("tomada", 0.6 + k, 3.9, f"C{k + 3}")
        obra.liga(luz, c, f"C{k + 3}")
    sugestoes, motivos = caminho.sugerir(obra.p, obra.cat, caminho.verificar(obra.p, obra.cat, [luz.id]))
    assert sugestoes and any("acima do limite" in x for x in motivos)
    caminho.aplicar(obra.p, obra.cat, sugestoes)
    assert por_ponto(obra)[luz.id].ok
