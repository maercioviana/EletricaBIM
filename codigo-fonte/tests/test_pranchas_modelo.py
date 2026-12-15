# SPDX-License-Identifier: GPL-3.0-or-later
"""Pranchas e janelas no projeto: formatos, operações, camadas, encaixe e arquivo."""
import json
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import vista_de
from eletricabim.modelo.documento import Documento
from eletricabim.modelo.operacoes import ErroOperacao

TAMANHOS = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297),
            "A5": (148, 210), "ANSI A": (215.9, 279.4), "ANSI B": (279.4, 431.8), "ANSI C": (431.8, 558.8),
            "ANSI D": (558.8, 863.6), "ANSI E": (863.6, 1117.6), "ARCH D": (609.6, 914.4),
            "ARCH E": (914.4, 1219.2), "A0 alongada": (841, 1500), "A1 alongada": (594, 1050)}


def test_formatos_nas_duas_orientacoes(projeto):
    assert dict(pr.FORMATOS) == TAMANHOS
    prancha = pr.nova_prancha(projeto)
    for nome, (menor, maior) in TAMANHOS.items():
        pr.alterar(projeto, prancha.id, formato=nome, paisagem=True)
        assert pr.tamanho(prancha) == (maior, menor)
        pr.alterar(projeto, prancha.id, paisagem=False)
        assert pr.tamanho(prancha) == (menor, maior)


def test_personalizado_e_area_util(projeto):
    prancha = pr.nova_prancha(projeto)
    pr.alterar(projeto, prancha.id, formato=pr.PERSONALIZADO)
    assert pr.tamanho(prancha) == (700, 500)                     # medidas iniciais, como no plugin de tubulação
    pr.alterar(projeto, prancha.id, largura=300.0, altura=900.0, margem_esq=25.0)
    assert pr.tamanho(prancha) == (900, 300)
    assert pr.area_util(prancha) == (25, 10, 865, 280)


def test_criar_duplicar_ordenar_e_excluir(projeto):
    pav = projeto.pavimentos[0].id
    a = pr.nova_prancha(projeto)
    b = pr.nova_prancha(projeto, "A1", False)
    assert [x.nome for x in projeto.pranchas] == ["Prancha 01", "Prancha 02"]
    assert (a.formato, a.paisagem, a.margem_esq, a.margem_dir, a.margem_sup, a.margem_inf) == ("A3", True, 10, 10, 10, 10)
    assert a.moldura and a.com_carimbo and a.revisoes == []
    j = pr.janela_de_planta(projeto, a.id, pav)
    c = pr.duplicar(projeto, a.id)
    assert [x.id for x in projeto.pranchas] == [a.id, c.id, b.id] and c.nome == "Prancha 01 (cópia)"
    (copia,) = [x for x in projeto.janelas if x.prancha == c.id]
    assert copia.id != j.id and (copia.x, copia.w, copia.vista) == (j.x, j.w, j.vista)
    pr.mover_ordem(projeto, b.id, -5)
    assert [x.id for x in projeto.pranchas] == [b.id, a.id, c.id]
    pr.excluir(projeto, a.id)
    assert [x.id for x in projeto.pranchas] == [b.id, c.id] and [x.prancha for x in projeto.janelas] == [c.id]
    d = pr.nova_prancha(projeto)
    assert d.nome == "Prancha 01"                                # o primeiro nome livre
    assert projeto.item(d.id) is None and projeto.item(copia.id) is None


def test_janela_nova_ocupa_a_area_util_menos_o_titulo_e_o_carimbo(projeto):
    prancha = pr.nova_prancha(projeto)                           # A3 paisagem, 420 × 297
    pav = projeto.pavimentos[0].id
    j = pr.janela_de_planta(projeto, prancha.id, pav)
    assert (j.x, j.y, j.w, j.h) == (10, 10, 400, 267)
    v = vista_de(projeto, j)
    assert (v.tipo, v.disciplina, j.automatica, v.detalhe, j.cx, j.cy) == ("planta", "eletrica", True, "médio", None, None)
    assert not j.contorno and not v.fundo and j.mostrar_titulo
    k = pr.janela_de_planta(projeto, prancha.id, pav, "dados", reserva_inferior=60.0)
    assert k.h == 207
    m = pr.janela_de_planta(projeto, prancha.id, pav, retangulo=(20, 30, 100, 80))
    assert (m.x, m.y, m.w, m.h) == (20, 30, 100, 80)
    n = pr.duplicar_janela(projeto, m.id)
    assert (n.x, n.y) != (m.x, m.y) and n.id != m.id
    pr.excluir_janela(projeto, n.id)
    assert [x.id for x in projeto.janelas] == [j.id, k.id, m.id]


@pytest.mark.parametrize("campos", [
    {"formato": "B7"}, {"formato": "Personalizado", "largura": 0.0}, {"formato": "Personalizado", "largura": -10.0},
    {"formato": "Personalizado", "altura": 1e9}, {"formato": "Personalizado", "altura": float("nan")},
    {"margem_esq": -1.0}, {"margem_esq": 101.0}, {"margem_sup": float("inf")}, {"margem_dir": "dez"},
    {"nome": "   "}, {"paisagem": 1}, {"inventado": 3},
])
def test_prancha_recusa_valores_absurdos_sem_mudar_nada(projeto, campos):
    prancha = pr.nova_prancha(projeto)
    antes = projeto.para_dict()
    with pytest.raises(pr.ErroPrancha):
        pr.alterar(projeto, prancha.id, **campos)
    assert projeto.para_dict() == antes and issubclass(pr.ErroPrancha, ErroOperacao)


def test_margens_nao_podem_comer_a_folha(projeto):
    prancha = pr.nova_prancha(projeto, "A5", False)              # 148 × 210
    antes = projeto.para_dict()
    with pytest.raises(pr.ErroPrancha, match="área útil"):
        pr.alterar(projeto, prancha.id, margem_esq=60.0, margem_dir=60.0)
    assert projeto.para_dict() == antes


@pytest.mark.parametrize("campos", [
    {"w": 19.0}, {"h": 0.0}, {"w": float("nan")}, {"x": float("inf")}, {"w": 1e9}, {"escala": 0}, {"escala": -50},
    {"escala": 9999}, {"escala": "x"}, {"detalhe": "máximo"}, {"disciplina": "hidráulica"}, {"cx": 1.0},
    {"cx": float("nan"), "cy": 0.0}, {"cx": 1e12, "cy": 0.0}, {"camadas": {"Paredes": "sim"}}, {"contorno": "não"},
    {"prancha": "x"}, {"id": "x"}, {"inventado": 1},
])
def test_janela_recusa_valores_absurdos_sem_mudar_nada(projeto, campos):
    prancha = pr.nova_prancha(projeto)
    j = pr.janela_de_planta(projeto, prancha.id, projeto.pavimentos[0].id)
    antes = projeto.para_dict()
    with pytest.raises(pr.ErroPrancha):
        pr.alterar_janela(projeto, j.id, **campos)
    assert projeto.para_dict() == antes


def test_janela_aceita_mudancas_validas_e_ids_inexistentes_sao_recusados(projeto):
    prancha = pr.nova_prancha(projeto)
    pav = projeto.pavimentos[0].id
    j = pr.janela_de_planta(projeto, prancha.id, pav)
    pr.alterar_janela(projeto, j.id, escala=75, automatica=False, cx=2, cy=-3)
    assert (j.escala, j.cx, j.cy) == (75, 2.0, -3.0)
    pr.alterar_janela(projeto, j.id, cx=None, cy=None)
    assert j.cx is None and j.cy is None
    for chamada in (lambda: pr.alterar(projeto, "nada", nome="a"), lambda: pr.excluir(projeto, "nada"),
                    lambda: pr.janela_de_planta(projeto, "nada", pav), lambda: pr.janela_de_planta(projeto, prancha.id, "nada"),
                    lambda: pr.excluir_janela(projeto, "nada"), lambda: pr.duplicar(projeto, "nada")):
        with pytest.raises(pr.ErroPrancha):
            chamada()


def test_desfazer_volta_prancha_e_janela(projeto):
    doc = Documento(projeto)
    prancha = doc.executar("prancha", lambda p: pr.nova_prancha(p))
    doc.executar("janela", lambda p: pr.janela_de_planta(p, prancha.id, p.pavimentos[0].id))
    doc.executar("mover", lambda p: pr.alterar_janela(p, p.janelas[0].id, x=50.0))
    doc.desfazer()
    assert doc.projeto.janelas[0].x == 10
    doc.desfazer()
    doc.desfazer()
    assert doc.projeto.pranchas == [] and doc.projeto.janelas == []
    doc.refazer()
    assert [x.nome for x in doc.projeto.pranchas] == ["Prancha 01"]


def test_camadas_da_janela_por_disciplina_sem_depender_da_tela(projeto):
    prancha = pr.nova_prancha(projeto)
    j = pr.janela_de_planta(projeto, prancha.id, projeto.pavimentos[0].id)
    v = vista_de(projeto, j)
    arquitetura = {"Paredes", "Eixos", "Esquadrias", "Ambientes", "Pilares"}
    for c in projeto.camadas:
        c.visivel = False                                        # a tela de desenho não manda na janela
    assert list(pr.DISCIPLINAS) == ["eletrica", "dados", "solar", "aterramento", "arquitetura", "estrutura",
                                    "fundacoes", "tudo"]
    esperado = {"eletrica": arquitetura | {"Elétrica", "Eletrodutos"}, "dados": arquitetura | {"Dados"},
                "solar": arquitetura | {"Solar"}, "aterramento": arquitetura | {"Aterramento"},
                "arquitetura": arquitetura, "estrutura": {"Paredes", "Eixos", "Pilares", "Vigas", "Lajes"},
                "fundacoes": {"Eixos", "Pilares", "Fundações"}}
    for chave, camadas in esperado.items():
        v.disciplina = chave
        assert vistas.camadas(projeto, v) == camadas, chave
    from eletricabim.modelo.projeto import Camada
    projeto.camadas.append(Camada("Minha"))
    v.disciplina = "eletrica"
    assert "Minha" not in vistas.camadas(projeto, v)
    v.camadas = {"Minha": True, "Eixos": False}
    assert vistas.camadas(projeto, v) == esperado["eletrica"] - {"Eixos"} | {"Minha"}
    v.camadas, v.disciplina = {}, "tudo"
    todas = vistas.camadas(projeto, v)
    assert "Minha" in todas and "Fundo" not in todas and esperado["dados"] <= todas
    v.fundo = True
    assert "Fundo" in vistas.camadas(projeto, v)


def test_titulo_sugerido(projeto):
    prancha = pr.nova_prancha(projeto)
    j = pr.janela_de_planta(projeto, prancha.id, projeto.pavimentos[0].id)
    v = vista_de(projeto, j)
    assert vistas.titulo_sugerido(projeto, v) == "PLANTA DE PONTOS E ELETRODUTOS – TÉRREO"
    v.pav = "sumiu"
    assert vistas.titulo_sugerido(projeto, v) == "PLANTA DE PONTOS E ELETRODUTOS"


def test_encaixe_nas_margens_e_nas_outras_janelas(projeto):
    prancha = pr.nova_prancha(projeto)                           # margens: x 10..410, y 10..287
    outra = pr.janela_de_planta(projeto, prancha.id, projeto.pavimentos[0].id, retangulo=(100, 50, 80, 60))
    assert pr.encaixar(prancha, [], (11.5, 8.6, 50, 40)) == (10, 10, 50, 40)
    assert pr.encaixar(prancha, [], (13.0, 13.0, 50, 40)) == (13.0, 13.0, 50, 40)
    assert pr.encaixar(prancha, [], (358.8, 246.1, 50, 40)) == (360, 247, 50, 40)   # bordas direita e de baixo
    assert pr.encaixar(prancha, [outra], (181.2, 51.0, 50, 40)) == (180, 50, 50, 40)
    assert pr.encaixar(prancha, [outra], (30.0, 108.9, 50, 40)) == (30.0, 110, 50, 40)
    assert pr.encaixar(prancha, [], (50, 50, 358.7, 40), bordas="d") == (50, 50, 360, 40)
    assert pr.encaixar(prancha, [], (11.4, 11.4, 100, 100), bordas="es") == (10, 10, 101.4, 101.4)
    assert pr.encaixar(prancha, [], (11.4, 11.4, 100, 100), bordas="d") == (11.4, 11.4, 100, 100)


def pronto(projeto):
    prancha = pr.nova_prancha(projeto)
    prancha.revisoes.append({"codigo": "R00", "descricao": "Emissão", "data": "27/11/2026", "por": "M"})
    j = pr.janela_de_planta(projeto, prancha.id, projeto.pavimentos[0].id)
    pr.alterar_janela(projeto, j.id, cx=1.0, cy=2.0)
    vistas.alterar(projeto, j.vista, camadas={"Dados": True})
    projeto.recursos["logo-abc.png"] = b"\x89PNG\r\n\x1a\nimagem"
    projeto.carimbo.update(campos={"obra": "Casa"}, logo="logo-abc.png")
    return projeto


def test_salvar_e_abrir_guarda_pranchas_janelas_carimbo_e_logotipo(projeto, tmp_path):
    p = pronto(projeto)
    ebim.salvar(p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert ebim.VERSAO == 12 and lido.formato_origem == 12 and lido.para_dict() == p.para_dict()
    assert lido.recursos["logo-abc.png"] == p.recursos["logo-abc.png"]
    rec = ebim.Recuperacao(tmp_path / "rec")
    rec.gravar(p, None)
    assert ebim.abrir(rec.base.with_suffix(".ebim")).recursos == lido.recursos
    rec.encerrar()


def test_logotipo_citado_e_ausente_e_projeto_incompleto(projeto, tmp_path):
    ebim.salvar(pronto(projeto), tmp_path / "a.ebim")
    with zipfile.ZipFile(tmp_path / "a.ebim") as z:
        corpo = json.loads(z.read("projeto.json"))
    with zipfile.ZipFile(tmp_path / "b.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps(dict(corpo, recursos=[])))
    with pytest.raises(ebim.ErroArquivo, match="incompleto"):
        ebim.abrir(tmp_path / "b.ebim")


def test_formato_6_abre_sem_pranchas(projeto, tmp_path):
    velho = projeto.para_dict()
    for chave in ("pranchas", "janelas", "carimbo"):
        velho.pop(chave)
    with zipfile.ZipFile(tmp_path / "v6.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps({"formato": "ebim", "versao": 6, "projeto": velho, "recursos": []}))
    lido = ebim.abrir(tmp_path / "v6.ebim")
    assert (lido.pranchas, lido.janelas, lido.carimbo, lido.formato_origem) == ([], [], {}, 6)
