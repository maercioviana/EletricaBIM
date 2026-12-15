# SPDX-License-Identifier: GPL-3.0-or-later
"""Itens da paleta: os de fábrica, a busca, os favoritos, os recentes e os itens do usuário."""
import json

import pytest

from eletricabim.modelo import paleta as pm
from eletricabim.modelo.paleta import ErroPaleta, Paleta


@pytest.fixture
def arquivo(tmp_path):
    return tmp_path / "paleta.json"


def carregar(catalogo, arquivo=None):
    p, avisos = Paleta.carregar(catalogo, arquivo)
    assert avisos == []
    return p


def todos(p):
    return [i for aba in p.abas() for _, itens in p.grupos(aba) for i in itens]


def por_nome(p, nome):
    (i,) = [i for i in todos(p) if i.nome == nome]
    return i


def test_abas_e_grupos(catalogo):
    p = carregar(catalogo)
    assert p.abas() == catalogo.categorias
    assert [g for g, _ in p.grupos("Tomadas")] == ["Uso geral", "Aparelhos", "Especiais", "Pontos de força"]
    assert [g for g, _ in p.grupos("Comandos")] == ["Interruptores", "Conjuntos", "Automáticos", "Outros"]
    assert [g for g, _ in p.grupos("Iluminação")] == ["Teto", "Parede", "Externa e piso", "Especiais"]
    assert len(todos(p)) >= 90 - 20 and len({i.id for i in todos(p)}) == len(todos(p))


def test_todo_tipo_do_catalogo_tem_item_e_todo_item_e_valido(catalogo):
    p = carregar(catalogo)
    assert {e["id"] for e in catalogo.elementos} <= {i.tipo for i in todos(p)}
    dados = json.loads(pm.FABRICA.read_text(encoding="utf-8"))["itens"]
    assert len(dados) == len(todos(p))                                  # nenhum item de fábrica foi descartado
    for d in dados:
        assert d["aba"] == catalogo[d["tipo"]]["categoria"], d["id"]
        chaves = {q["key"]: q for q in catalogo[d["tipo"]]["params"]}
        for k, v in d["params"].items():
            assert k in chaves, (d["id"], k)
            assert catalogo.normalizar(d["tipo"], {k: v})[k] == v, (d["id"], k, v)
    for i in todos(p):
        assert i.nome and i.grupo and not i.do_usuario


@pytest.mark.parametrize("nome, potencia, tensao", [
    ("Geladeira", 300, "127"), ("Lavadora", 1000, "127"), ("Lava-louça", 1500, "127"), ("Micro-ondas", 1500, "127"),
    ("Forno elétrico", 2000, "127"), ("Chuveiro", 5500, "220"), ("Torneira elétrica", 5500, "220"),
    ("Cooktop", 6000, "220"), ("Aquecedor", 3000, "220"), ("Ar-condicionado", 1500, "220"), ("Bomba", 750, "127"),
    ("Portão", 500, "127")])
def test_aparelhos_com_a_potencia_a_tensao_e_tue_da_proposta(catalogo, nome, potencia, tensao):
    i = por_nome(carregar(catalogo), nome)
    cheios = catalogo.normalizar(i.tipo, i.params)
    assert (cheios["potencia"], cheios["tensao"], cheios["tipo_circuito"]) == (potencia, tensao, "TUE")
    assert i.grupo in ("Aparelhos", "Pontos de força")
    if i.tipo == "ponto_forca":
        assert cheios["aparelho"] == nome


@pytest.mark.parametrize("texto, quer", [("chuveiro", "Chuveiro"), ("emergencia", "Luminária de emergência"),
                                         ("EMERGÊNCIA", "Luminária de emergência"), ("tomada 20", "Tomada dupla 20 A"),
                                         ("  Spot  ", "Spot embutido")])
def test_busca_sem_acento_nem_maiuscula(catalogo, texto, quer):
    assert quer in [i.nome for i in carregar(catalogo).buscar(texto)]


@pytest.mark.parametrize("texto", ["", "   ", "xyzzy", "((", "[a-z]+", "chuveiro xyzzy"])
def test_busca_sem_resultado_ou_estranha(catalogo, texto):
    assert carregar(catalogo).buscar(texto) == []


def test_caractere_especial_e_procurado_como_texto(catalogo):
    achados = carregar(catalogo).buscar("(")
    assert achados and all("(" in i.nome for i in achados)


def test_busca_alcanca_todas_as_abas(catalogo):
    abas = {i.aba for i in carregar(catalogo).buscar("tomada")}
    assert {"Tomadas", "Comandos", "Dados"} <= abas


def test_favoritos_recentes_e_itens_meus_ficam_gravados(catalogo, arquivo):
    p = carregar(catalogo, arquivo)
    chuveiro, spot = por_nome(p, "Chuveiro"), por_nome(p, "Spot embutido")
    p.alternar_favorito(chuveiro.id)
    p.alternar_favorito(spot.id)
    for k in range(12):
        p.usar(todos(p)[k].id)
    p.usar(chuveiro.id)
    meu = p.salvar_item("Tomada da bancada", "tomada_media",
                        {"postos": 2, "altura": 1.2, "circuito": "C9", "potencia": 700.0})
    p.gravar()
    q = carregar(catalogo, arquivo)
    assert [i.id for i in q.favoritos()] == [chuveiro.id, spot.id]
    recentes = [i.id for i in q.recentes()]
    assert len(recentes) == 8 and recentes[0] == chuveiro.id and recentes[1] == todos(q)[11].id
    lido = q.item(meu.id)
    assert lido.do_usuario and (lido.aba, lido.grupo, lido.nome) == ("Tomadas", "Meus itens", "Tomada da bancada")
    assert lido.params["postos"] == 2 and lido.params["altura"] == 1.2 and "circuito" not in lido.params
    assert q.grupos("Tomadas")[-1][0] == "Meus itens"
    q.alternar_favorito(chuveiro.id)
    assert [i.id for i in q.favoritos()] == [spot.id]


def test_remover_so_item_meu_e_sai_dos_favoritos(catalogo, arquivo):
    p = carregar(catalogo, arquivo)
    with pytest.raises(ErroPaleta):
        p.remover_item(por_nome(p, "Chuveiro").id)
    meu = p.salvar_item("X", "luz_teto", {})
    p.alternar_favorito(meu.id)
    p.usar(meu.id)
    p.remover_item(meu.id)
    assert p.item(meu.id) is None and p.favoritos() == [] and p.recentes() == []


def test_nomes_repetidos_ganham_numero_e_nome_vazio_e_recusado(catalogo, arquivo):
    p = carregar(catalogo, arquivo)
    nomes = [p.salvar_item("Meu", "luz_teto", {}).nome for _ in range(3)]
    assert nomes == ["Meu", "Meu (2)", "Meu (3)"]
    assert p.salvar_item("Chuveiro", "ponto_forca", {}).nome == "Chuveiro (2)"
    for nome, tipo in (("  ", "luz_teto"), ("Y", "tipo_que_nao_existe")):
        with pytest.raises(ErroPaleta):
            p.salvar_item(nome, tipo, {})


def test_identificacao_do_ponto_nao_vai_para_o_item(catalogo, arquivo):
    p = carregar(catalogo, arquivo)
    q = p.salvar_item("Quadro 18", "quadro", {"nome_qd": "QD-7", "disjuntores": 18})
    assert q.params == {k: v for k, v in q.params.items() if k != "nome_qd"} and q.params["disjuntores"] == 18


def test_item_com_tipo_ou_opcao_inexistente_nao_quebra_nem_se_perde(catalogo, arquivo):
    arquivo.write_text(json.dumps({"favoritos": ["meu:1", "nao_existe"], "recentes": ["nao_existe"], "meus": [
        {"id": "meu:1", "nome": "De outro catálogo", "tipo": "tipo_ausente", "params": {}},
        {"id": "meu:2", "nome": "Com opção estranha", "tipo": "luz_teto",
         "params": {"modelo": "Inventado", "opcao_ausente": 3, "potencia": "muito"}}]}), encoding="utf-8")
    p = carregar(catalogo, arquivo)
    assert p.item("meu:1") is None and p.favoritos() == [] and p.recentes() == []
    estranho = p.item("meu:2")
    assert "opcao_ausente" not in estranho.params and estranho.params["modelo"] == "Ponto de luz"
    p.salvar_item("Novo", "luz_teto", {})
    p.gravar()
    gravado = json.loads(arquivo.read_text(encoding="utf-8"))
    assert [m["id"] for m in gravado["meus"]][:2] == ["meu:1", "meu:2"] and len(gravado["meus"]) == 3
    assert len({m["id"] for m in gravado["meus"]}) == 3


@pytest.mark.parametrize("ruim", ["{", "[1, 2]", '{"meus": 5}', '{"meus": [{"nome": 3}]}', '{"favoritos": [1]}'])
def test_arquivo_danificado_vale_vazio_e_nao_e_sobrescrito(catalogo, arquivo, ruim):
    arquivo.write_text(ruim, encoding="utf-8")
    p, avisos = Paleta.carregar(catalogo, arquivo)
    assert len(avisos) == 1 and "paleta" in avisos[0].lower() and todos(p) and p.favoritos() == []
    p.alternar_favorito(todos(p)[0].id)
    with pytest.raises(ErroPaleta, match="não foi grava"):
        p.gravar()
    assert arquivo.read_text(encoding="utf-8") == ruim


def test_pasta_no_lugar_do_arquivo_ou_sem_arquivo(catalogo, tmp_path):
    pasta = tmp_path / "paleta.json"
    pasta.mkdir()
    p, avisos = Paleta.carregar(catalogo, pasta)
    assert avisos
    with pytest.raises(ErroPaleta):
        p.gravar()
    with pytest.raises(ErroPaleta):
        carregar(catalogo).gravar()
    assert list(tmp_path.iterdir()) == [pasta]                          # nada foi criado ao lado
