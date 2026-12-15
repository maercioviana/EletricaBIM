# SPDX-License-Identifier: GPL-3.0-or-later
"""Pendências de arquitetura (itens A1 a A7 de docs/plano-0.2.0a16-pendencias.md)."""
import json
import zipfile

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent

from eletricabim.arquivos import ebim
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.interface import barra_opcoes, ferramentas
from eletricabim.modelo import esquadrias, estrutura
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import vistas
from obra import Obra
from test_interface import clicar, comando, janela, pixel, sala                # noqa: F401 (fixture)
from test_interface_pranchas import pronto


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


# A1 (já resolvida: a roda fecha o campo; o teste guarda isso)
def test_a1_a_roda_do_mouse_fecha_o_campo_de_cota(janela, qapp):                 # noqa: F811
    sala(janela)
    janela.vista.selecionar([janela.doc.projeto.paredes[0].id])
    pronto(qapp)
    janela.vista.abrir_campo_cota(0)
    assert janela.vista.campo_cota is not None
    onde = QPointF(100.0, 100.0)
    janela.vista.wheelEvent(QWheelEvent(onde, onde, QPoint(0, 0), QPoint(0, 120), Qt.NoButton, Qt.NoModifier,
                                        Qt.NoScrollPhase, False))
    assert janela.vista.campo_cota is None


# A2
def test_a2_trocar_entre_si_os_nomes_de_dois_tipos(janela, qapp):                # noqa: F811
    a, b = janela.doc.projeto.tipos_parede[:2]
    nomes = (a.nome, b.nome)
    d = barra_opcoes.DialogoTipos(janela)
    janela.mostrar_erro = lambda t: pytest.fail(t)
    d.definir_celula(a.id, "Nome", nomes[1])
    d.definir_celula(b.id, "Nome", nomes[0])
    assert d.gravar()
    p = janela.doc.projeto
    assert (p.tipo_parede(a.id).nome, p.tipo_parede(b.id).nome) == (nomes[1], nomes[0])
    d.deleteLater()


def test_a2_dois_nomes_iguais_continuam_recusados_sem_mudar_nada(janela, qapp):  # noqa: F811
    a, b = janela.doc.projeto.tipos_parede[:2]
    antes, erros = janela.doc.projeto.para_dict(), []
    janela.mostrar_erro = erros.append
    d = barra_opcoes.DialogoTipos(janela)
    d.definir_celula(a.id, "Nome", b.nome)
    assert not d.gravar() and erros and janela.doc.projeto.para_dict() == antes
    d.deleteLater()


# A3
def test_a3_nao_se_solta_a_porta_numa_parede_de_camada_oculta(janela, qapp):     # noqa: F811
    sala(janela)
    sul, norte = janela.doc.projeto.paredes[0], janela.doc.projeto.paredes[2]
    janela.doc.executar("c", lambda p: (op.nova_camada(p, "Outra"), op.definir_camada(p, [norte.id], "Outra")))
    ident = []
    janela.doc.executar("porta", lambda p: ident.append(op.nova_abertura(p, sul.id, "porta", 3.0, 0.9, 2.1, 0.0).id))
    janela.doc.executar("ocultar", lambda p: setattr(p.camada("Outra"), "visivel", False))
    janela.vista.selecionar(ident)
    ferramenta = janela.vista.ferramenta
    ferramenta.vao = (ident[0], 0.0)
    assert ferramenta._destino_do_vao((4.0, 6.0)) is None
    janela.doc.executar("mostrar", lambda p: setattr(p.camada("Outra"), "visivel", True))
    assert ferramenta._destino_do_vao((4.0, 6.0))[0].id == norte.id


# A4
def test_a4_janela_igual_dos_dois_lados_nao_muda_com_o_cursor_nem_com_o_tab(janela, qapp):          # noqa: F811
    modelo = "correr"
    sala(janela)
    comando(janela, "janela")
    janela.barra_opcoes.definir_esquadria(modelo=modelo)
    desenhos = []
    for y in (0.09, -0.09):
        for _ in range(2):
            janela.vista.cursor_mundo = (3.0, y)
            v = janela.vista.ferramenta.previa()
            w = janela.doc.projeto.parede(v["parede"])
            from eletricabim.modelo.projeto import Abertura
            falsa = Abertura("", w.id, "janela", v["centro"], v["largura"], v["altura"], v["peitoril"],
                             lado=v["lado"], dobradica=v["dobradica"], modelo=v["modelo"])
            desenhos.append(str(esquadrias.desenho(w, falsa)))
            janela.vista.tecla_tab()
    assert len(set(desenhos)) == 1
    janela.vista.ferramenta.ponto((3.0, -0.09))
    posta = janela.doc.projeto.aberturas[-1]
    assert str(esquadrias.desenho(janela.doc.projeto.parede(posta.parede), posta)) == desenhos[0]


# A5
@pytest.mark.parametrize("texto", ["0", "0,0", "0,00", "0.0", "0.00", " 0 ", "-0"])
def test_a5_peitoril_zero_escrito_de_qualquer_jeito(janela, qapp, texto):        # noqa: F811
    comando(janela, "janela")
    janela.barra_opcoes.peitoril.setText(texto)
    assert janela.barra_opcoes.esquadria()[3] == 0.0


@pytest.mark.parametrize("texto", ["-0,5", "abc", ""])
def test_a5_peitoril_errado_continua_recusado(janela, qapp, texto):              # noqa: F811
    comando(janela, "janela")
    janela.barra_opcoes.peitoril.setText(texto)
    with pytest.raises(op.ErroOperacao):
        janela.barra_opcoes.esquadria()


# A6
def test_a6_pilar_que_sumiu_com_o_pe_direito_baixado_avisa_e_se_edita(obra):
    a = estrutura.novo_pilar(obra.p, obra.pav, (1, 1), base=3.0, altura=1.0)
    obra.p.pavimento(obra.pav).pe_direito = 3.5
    estrutura.alterar(obra.p, [a.id], altura=None)
    obra.p.pavimento(obra.pav).pe_direito = 2.5
    (aviso,) = [x for x in calcular_projeto(obra.p, obra.cat).avisos if x.codigo == "pilar-sem-altura"]
    assert a.nome in aviso.texto and aviso.itens == (a.id,) and "digite a altura" in aviso.texto
    estrutura.alterar(obra.p, [a.id], angulo=45.0, largura=0.2)          # o resto se edita
    assert obra.p.pilar(a.id).angulo == 45.0
    with pytest.raises(op.ErroOperacao, match="pé-direito"):
        estrutura.alterar(obra.p, [a.id], base=3.2)                       # mexer na base ainda é conferido
    estrutura.alterar(obra.p, [a.id], altura=1.2)
    assert not [x for x in calcular_projeto(obra.p, obra.cat).avisos if x.codigo == "pilar-sem-altura"]


# A7
def estragar(obra, tmp_path, mexer):
    obra.sala()
    estrutura.novo_pilar(obra.p, obra.pav, (1, 1))
    obra.lancar("tomada", 2.0, 0.15)
    vistas.nova(obra.p, "planta", obra.pav)
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    with zipfile.ZipFile(tmp_path / "a.ebim") as z:
        corpo = json.loads(z.read("projeto.json"))
    mexer(corpo["projeto"])
    with zipfile.ZipFile(tmp_path / "b.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps(corpo))
    return tmp_path / "b.ebim"


@pytest.mark.parametrize("mexer, parte", [
    (lambda d: d["pilares"][0].__setitem__("id", d["paredes"][0]["id"]), "repetido"),
    (lambda d: d["elementos"][0].__setitem__("id", d["pilares"][0]["id"]), "repetido"),
    (lambda d: d["pilares"][0].__setitem__("id", 7), "identificador"),
    (lambda d: d["pilares"][0].__setitem__("pav", "sumiu"), "pavimento"),
    (lambda d: d["elementos"][0].__setitem__("pav", "sumiu"), "pavimento"),
    (lambda d: d["vistas"][0].__setitem__("opcoes", [1, 2]), "vista"),
    (lambda d: d["vistas"][0].__setitem__("camadas", "todas"), "vista")])
def test_a7_arquivo_com_dado_impossivel_e_recusado_com_o_motivo(obra, tmp_path, mexer, parte):
    with pytest.raises(ebim.ErroArquivo, match=parte):
        ebim.abrir(estragar(obra, tmp_path, mexer))


def test_a7_arquivo_bom_continua_abrindo(obra, tmp_path):
    assert ebim.abrir(estragar(obra, tmp_path, lambda d: None)).pilares
