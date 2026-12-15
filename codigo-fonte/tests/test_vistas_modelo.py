# SPDX-License-Identifier: GPL-3.0-or-later
"""Vistas no projeto: operações, camadas, títulos, migração das janelas da 0.2.0a11 e arquivo 8."""
import json
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from eletricabim.modelo.documento import Documento
from eletricabim.modelo.projeto import Camada


@pytest.fixture
def pav(projeto):
    return projeto.pavimentos[0].id


def test_criar_vistas_com_nomes_sem_repetir(projeto, pav):
    a = vistas.nova(projeto, "planta", pav)
    b = vistas.nova(projeto, "planta", pav)
    c = vistas.nova(projeto, "isometrica", pav)
    d = vistas.nova(projeto, "isometrica", "")
    assert [v.nome for v in projeto.vistas] == ["Planta – Térreo", "Planta – Térreo (2)", "Isométrico – Térreo",
                                               "Isométrico – Geral"]
    assert (a.tipo, a.pav, a.disciplina, a.detalhe, a.camadas, a.titulo, a.fundo, a.opcoes) == \
           ("planta", pav, "eletrica", "médio", {}, "", False, {})
    assert vistas.vista(projeto, b.id) is b and projeto.item(a.id) is None and d.pav == "" and c.pav == pav
    e = vistas.nova(projeto, "planta", pav, "Minha", disciplina="dados", detalhe="alto", titulo="T", fundo=True)
    assert (e.nome, e.disciplina, e.detalhe, e.titulo, e.fundo) == ("Minha", "dados", "alto", "T", True)
    assert vistas.TIPOS == {"planta": "Planta", "isometrica": "Isométrico", "elevacao": "Elevação", "fachada": "Fachada",
                            "corte": "Corte", "perspectiva": "Perspectiva"}


def test_opcoes_do_isometrico(projeto, pav):
    v = vistas.nova(projeto, "isometrica", pav)
    assert vistas.OPCOES_ISOMETRICA == {"giro": 225.0, "paredes": "cortadas", "corte": 1.2, "ocultas": "tracejada",
                                        "nomes": False, "hastes": True, "inclinacao": vistas.INCLINACAO_ISOMETRICA}
    assert vistas.CANTOS == {"Sudoeste": 225.0, "Sudeste": 315.0, "Nordeste": 45.0, "Noroeste": 135.0}
    assert all(vistas.opcao(v, k) == x for k, x in vistas.OPCOES_ISOMETRICA.items())
    vistas.alterar(projeto, v.id, opcoes={"giro": -45, "paredes": "inteiras"})
    vistas.alterar(projeto, v.id, opcoes={"corte": 2, "nomes": True})
    assert (vistas.opcao(v, "giro"), vistas.opcao(v, "paredes"), vistas.opcao(v, "corte"),
            vistas.opcao(v, "nomes"), vistas.opcao(v, "ocultas")) == (315.0, "inteiras", 2.0, True, "tracejada")


@pytest.mark.parametrize("campos", [
    {"opcoes": {"giro": float("nan")}}, {"opcoes": {"giro": "norte"}}, {"opcoes": {"corte": 0}},
    {"opcoes": {"corte": 100}}, {"opcoes": {"corte": float("inf")}}, {"opcoes": {"paredes": "baixas"}},
    {"opcoes": {"ocultas": "sumir"}}, {"opcoes": {"nomes": "sim"}}, {"opcoes": {"inventada": 1}}, {"opcoes": 3},
    {"opcoes": {"corte": 2.0, "giro": "x"}}, {"disciplina": "gás"}, {"detalhe": "máximo"}, {"camadas": {"a": 1}},
    {"titulo": 3}, {"fundo": "não"}, {"nome": "  "}, {"pav": "nada"}, {"tipo": "planta"}, {"id": "x"},
    {"inventado": 1},
])
def test_vista_recusa_valores_sem_mudar_nada(projeto, pav, campos):
    v = vistas.nova(projeto, "isometrica", pav)
    antes = projeto.para_dict()
    with pytest.raises(pr.ErroPrancha):
        vistas.alterar(projeto, v.id, **campos)
    assert projeto.para_dict() == antes


def test_criacao_invalida(projeto, pav):
    antes = projeto.para_dict()
    for chamada in (lambda: vistas.nova(projeto, "corte", pav), lambda: vistas.nova(projeto, "planta", ""),
                    lambda: vistas.nova(projeto, "planta", "nada"),
                    lambda: vistas.nova(projeto, "isometrica", "nada"),
                    lambda: vistas.nova(projeto, "planta", pav, disciplina="x"),
                    lambda: vistas.vista(projeto, "nada"), lambda: vistas.excluir(projeto, "nada")):
        with pytest.raises(pr.ErroPrancha):
            chamada()
    assert projeto.para_dict() == antes


def test_pavimento_de_planta_nao_pode_ficar_vazio_e_pavimento_excluido_nao_impede_ajustes(projeto, pav):
    v = vistas.nova(projeto, "planta", pav)
    with pytest.raises(pr.ErroPrancha):
        vistas.alterar(projeto, v.id, pav="")
    outro = op.novo_pavimento(projeto, "Superior", 3.0)
    vistas.alterar(projeto, v.id, pav=outro.id)
    op.excluir_pavimento(projeto, outro.id)
    assert vistas.vista(projeto, v.id).pav == outro.id
    vistas.alterar(projeto, v.id, titulo="ainda dá para ajustar")


def test_a_mesma_vista_em_varias_janelas_e_excluir_leva_as_janelas(projeto, pav):
    v = vistas.nova(projeto, "isometrica", pav)
    outra = vistas.nova(projeto, "planta", pav)
    a, b = pr.nova_prancha(projeto), pr.nova_prancha(projeto)
    j1 = pr.nova_janela(projeto, a.id, v.id)
    pr.nova_janela(projeto, a.id, v.id, (10, 10, 100, 80))
    pr.nova_janela(projeto, b.id, v.id)
    fica = pr.nova_janela(projeto, b.id, outra.id)
    assert j1.vista == v.id and vistas.usos(projeto, v.id) == ["Prancha 01", "Prancha 02"]
    with pytest.raises(pr.ErroPrancha):
        pr.nova_janela(projeto, a.id, "nada")
    vistas.excluir(projeto, v.id)
    assert [x.id for x in projeto.janelas] == [fica.id] and [x.id for x in projeto.vistas] == [outra.id]
    assert vistas.usos(projeto, outra.id) == ["Prancha 02"]


def test_duplicar_vista_e_excluir_prancha_nao_apaga_vistas(projeto, pav):
    v = vistas.nova(projeto, "isometrica", pav)
    vistas.alterar(projeto, v.id, opcoes={"corte": 2.0}, camadas={"Dados": True})
    c = vistas.duplicar(projeto, v.id)
    assert c.id != v.id and c.nome == "Isométrico – Térreo (cópia)" and c.opcoes == v.opcoes
    c.opcoes["corte"], c.camadas["Dados"] = 3.0, False
    assert v.opcoes["corte"] == 2.0 and v.camadas["Dados"] is True
    a = pr.nova_prancha(projeto)
    pr.nova_janela(projeto, a.id, v.id)
    pr.excluir(projeto, a.id)
    assert len(projeto.vistas) == 2


def test_janela_de_planta_cria_uma_vista_nova_a_cada_vez(projeto, pav):
    a = pr.nova_prancha(projeto)
    j = pr.janela_de_planta(projeto, a.id, pav, "dados", (10, 10, 100, 80))
    k = pr.janela_de_planta(projeto, a.id, pav, "dados")
    assert j.vista != k.vista and (j.x, j.y, j.w, j.h) == (10, 10, 100, 80)
    assert vistas.vista(projeto, j.vista).disciplina == "dados"
    antes = projeto.para_dict()
    with pytest.raises(pr.ErroPrancha):
        pr.janela_de_planta(projeto, a.id, pav, "dados", (10, 10, 5, 5))
    assert projeto.para_dict() == antes                       # janela recusada não deixa vista sobrando


def test_titulos_camadas_e_carimbo_vem_da_vista(projeto, pav):
    from eletricabim.modelo import carimbo as mc
    iso = vistas.nova(projeto, "isometrica", pav)
    geral = vistas.nova(projeto, "isometrica", "")
    assert vistas.titulo_sugerido(projeto, iso) == "ISOMÉTRICO – TÉRREO"
    assert vistas.titulo_sugerido(projeto, geral) == "ISOMÉTRICO – GERAL"
    assert {"Paredes", "Elétrica", "Eletrodutos"} <= vistas.camadas(projeto, iso)
    a = pr.nova_prancha(projeto)
    pr.nova_janela(projeto, a.id, iso.id)
    pr.nova_janela(projeto, a.id, geral.id)
    assert mc.valores(projeto, a.id, [50])["conteudo"] == "ISOMÉTRICO – TÉRREO; ISOMÉTRICO – GERAL"
    vistas.alterar(projeto, geral.id, titulo="Perspectiva")
    assert mc.valores(projeto, a.id, [50])["conteudo"].endswith("; Perspectiva")


def test_renomear_camada_atualiza_as_vistas(projeto, pav):
    projeto.camadas.append(Camada("Notas"))
    v = vistas.nova(projeto, "planta", pav, camadas={"Notas": True})
    op.renomear_camada(projeto, "Notas", "Anotações")
    assert v.camadas == {"Anotações": True} and "Anotações" in vistas.camadas(projeto, v)


def test_desfazer_exclusao_de_vista_em_uso(projeto, pav):
    doc = Documento(projeto)
    v = doc.executar("v", lambda p: vistas.nova(p, "isometrica", p.pavimentos[0].id).id)
    a = doc.executar("a", lambda p: pr.nova_prancha(p).id)
    doc.executar("j", lambda p: pr.nova_janela(p, a, v))
    antes = doc.projeto.para_dict()
    doc.executar("excluir", lambda p: vistas.excluir(p, v))
    assert doc.projeto.vistas == [] and doc.projeto.janelas == []
    doc.desfazer()
    assert doc.projeto.para_dict() == antes


def test_salvar_e_abrir_na_versao_8(projeto, pav, tmp_path):
    v = vistas.nova(projeto, "isometrica", "")
    vistas.alterar(projeto, v.id, opcoes={"giro": 45.0}, camadas={"Dados": True})
    a = pr.nova_prancha(projeto)
    pr.nova_janela(projeto, a.id, v.id)
    ebim.salvar(projeto, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert ebim.VERSAO == 12 and lido.formato_origem == 12 and lido.para_dict() == projeto.para_dict()


def janela_a11(ident, prancha, pav, **campos):
    """Uma janela como a 0.2.0a11 gravava."""
    base = {"id": ident, "prancha": prancha, "x": 10.0, "y": 10.0, "w": 100.0, "h": 80.0, "tipo": "planta",
            "pav": pav, "disciplina": "eletrica", "escala": 50, "automatica": True, "detalhe": "médio", "cx": None,
            "cy": None, "camadas": {}, "titulo": "", "mostrar_titulo": True, "contorno": False, "fundo": False,
            "norte": False, "escala_grafica": False}
    return {**base, **campos}


def projeto_7(projeto, pav, janelas):
    d = projeto.para_dict()
    d.pop("vistas")
    d["pranchas"] = [{"id": "f90", "nome": "Prancha 01"}, {"id": "f91", "nome": "Prancha 02"}]
    d["janelas"] = janelas
    d["proximo_id"] = 200
    return d


def abrir_dict(d, tmp_path, versao=7):
    with zipfile.ZipFile(tmp_path / "v.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps({"formato": "ebim", "versao": versao, "projeto": d, "recursos": []}))
    return ebim.abrir(tmp_path / "v.ebim")


def test_janelas_da_a11_viram_vistas_e_so_as_identicas_se_unem(projeto, pav, tmp_path):
    janelas = [janela_a11("j1", "f90", pav, x=15.0, escala=75, automatica=False),
               janela_a11("j2", "f91", pav, norte=True),                          # mesmos ajustes de conteúdo
               janela_a11("j3", "f91", pav, titulo="Detalhe"),
               janela_a11("j4", "f91", pav, disciplina="dados"),
               janela_a11("j5", "f91", pav, detalhe="alto"),
               janela_a11("j6", "f91", pav, camadas={"Eixos": False}),
               janela_a11("j7", "f91", pav, fundo=True),
               janela_a11("j8", "f91", "sumiu")]
    lido = abrir_dict(projeto_7(projeto, pav, janelas), tmp_path)
    por_janela = {j.id: vistas.vista(lido, j.vista) for j in lido.janelas}
    assert por_janela["j1"] is por_janela["j2"] and len(lido.vistas) == 7
    assert len({por_janela[k].id for k in ("j1", "j3", "j4", "j5", "j6", "j7", "j8")}) == 7
    j1 = lido.janelas[0]
    assert (j1.x, j1.escala, j1.automatica) == (15.0, 75, False) and lido.janelas[1].norte
    assert (por_janela["j3"].titulo, por_janela["j4"].disciplina, por_janela["j5"].detalhe,
            por_janela["j6"].camadas, por_janela["j7"].fundo, por_janela["j8"].pav) == \
           ("Detalhe", "dados", "alto", {"Eixos": False}, True, "sumiu")
    nomes = [v.nome for v in lido.vistas]
    assert len(set(nomes)) == 7 and nomes[0] == "Planta – Térreo"
    assert all(v.tipo == "planta" for v in lido.vistas) and lido.formato_origem == 7
    assert lido.novo_id("x") not in [v.id for v in lido.vistas] and int(lido.vistas[0].id[1:]) >= 200
    ebim.salvar(lido, tmp_path / "novo.ebim")
    assert ebim.abrir(tmp_path / "novo.ebim").para_dict() == lido.para_dict()


def test_formato_6_abre_sem_vistas(projeto, tmp_path):
    d = projeto.para_dict()
    for chave in ("vistas", "pranchas", "janelas", "carimbo"):
        d.pop(chave)
    lido = abrir_dict(d, tmp_path, 6)
    assert (lido.vistas, lido.janelas) == ([], [])


def test_projeto_futuro_e_recusado(projeto, tmp_path):
    with pytest.raises(ebim.ErroArquivo, match="mais nova"):
        abrir_dict(projeto.para_dict(), tmp_path, ebim.VERSAO + 1)
