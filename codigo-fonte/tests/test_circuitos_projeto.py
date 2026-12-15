# SPDX-License-Identifier: GPL-3.0-or-later
"""Circuitos e quadros dentro do projeto."""
import json
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.documento import Documento


def casa(p, cat):
    """Sala seca (x de 0 a 4) e banheiro (x de 4 a 7), um quadro e seis circuitos como na seção 9."""
    pav = p.pavimentos[0].id
    for a, b in [((0, 0), (7, 0)), ((7, 0), (7, 3)), ((7, 3), (0, 3)), ((0, 3), (0, 0)), ((4, 0), (4, 3))]:
        op.nova_parede(p, pav, a, b)
    op.novo_ambiente(p, pav, 2, 1.5, "Sala", "seco")
    op.novo_ambiente(p, pav, 5.5, 1.5, "Banheiro", "banheiro")
    quadro = op.novo_elemento(p, cat, "quadro", pav, 0.2, 2.0, {"nome_qd": "QD-1", "fases": "Bifásico"})

    def ponto(tipo, x, y, va, **params):
        return op.novo_elemento(p, cat, tipo, pav, x, y, dict(potencia=va, **params))
    dados = [("C1", "luz_teto", 2, 1.5, 600, "F-N", "A", 15), ("C2", "tomada", 1.0, 0.2, 1500, "F-N", "B", 18),
             ("C3", "tomada_media", 2.0, 0.2, 1900, "F-N", "A", 12), ("C4", "tomada", 5.0, 0.2, 600, "F-N", "B", 10),
             ("C5", "tomada_alta", 6.0, 0.2, 5500, "F-F", "AB", 12), ("C6", "tomada_alta", 3.0, 0.2, 1500, "F-F", "AB", 15)]
    ids = {}
    for nome, tipo, x, y, va, lig, fases, comp in dados:
        e = ponto(tipo, x, y, va)
        el.atribuir(p, cat, [e.id], nome)
        el.alterar_circuito(p, nome, ligacao=lig, fases=fases, comprimento=comp)
        ids[nome] = e.id
    return quadro, ids


def test_atribuir_cria_o_circuito_com_tipo_e_ligacao_dos_pontos(projeto, catalogo):
    pav = projeto.pavimentos[0].id
    luz = op.novo_elemento(projeto, catalogo, "luz_teto", pav, 1, 1)
    chuveiro = op.novo_elemento(projeto, catalogo, "tomada_alta", pav, 2, 1, {"tensao": "220"})
    el.atribuir(projeto, catalogo, [luz.id], "C1")
    el.atribuir(projeto, catalogo, [chuveiro.id], "C2")
    c1, c2 = el.circuito(projeto, "C1"), el.circuito(projeto, "C2")
    assert (c1.tipo, c1.ligacao, c1.quadro) == ("Iluminação", "F-N", "QD-1")
    assert (c2.tipo, c2.ligacao) == ("TUE", "F-F")
    assert luz.params["circuito"] == "C1"


def test_ponto_sem_carga_nao_entra_em_circuito(projeto, catalogo):
    e = op.novo_elemento(projeto, catalogo, "interruptor", projeto.pavimentos[0].id, 1, 1)
    with pytest.raises(op.ErroOperacao):
        el.atribuir(projeto, catalogo, [e.id], "C1")
    with pytest.raises(op.ErroOperacao):
        el.atribuir(projeto, catalogo, [], "C1")


def test_o_exemplo_calcula_pelo_projeto(projeto, catalogo):
    casa(projeto, catalogo)
    r = calcular_projeto(projeto, catalogo)
    c = r.circuitos
    assert [(c[n].disjuntor, c[n].secao) for n in ("C1", "C2", "C3", "C4", "C5", "C6")] == [
        (10, 1.5), (16, 2.5), (16, 2.5), (10, 2.5), (25, 4), (10, 2.5)]
    assert c["C5"].dv == pytest.approx(1.44, abs=0.006)
    q = r.quadros["QD-1"]
    assert q.geral == 63 and q.corrente_fase["A"] == pytest.approx(51.50, abs=0.006)


def test_dr_vem_do_ambiente_onde_o_ponto_esta(projeto, catalogo):
    _, ids = casa(projeto, catalogo)
    r = calcular_projeto(projeto, catalogo)
    assert r.circuitos["C4"].dr_exigencia == "obrigatório" and r.circuitos["C2"].dr is None
    op.mover(projeto, catalogo, [ids["C2"]], 4.5, 0.0)                    # a tomada vai para o banheiro
    r = calcular_projeto(projeto, catalogo)
    assert r.circuitos["C2"].dr_exigencia == "obrigatório" and r.circuitos["C2"].dr.corrente == 25


def test_comprimento_sem_informar_e_estimado_e_avisado(projeto, catalogo):
    casa(projeto, catalogo)
    el.alterar_circuito(projeto, "C2", comprimento=0)
    r = calcular_projeto(projeto, catalogo)
    assert "comprimento-estimado" in {a.codigo for a in r.circuitos["C2"].avisos}


def test_avisos_de_lancamento(projeto, catalogo):
    casa(projeto, catalogo)
    pav = projeto.pavimentos[0].id
    op.novo_elemento(projeto, catalogo, "tomada", pav, 3, 2.8)                          # sem circuito
    alto = op.novo_elemento(projeto, catalogo, "tomada", pav, 3.5, 2.8, {"tensao": "380"})
    el.atribuir(projeto, catalogo, [alto.id], "C2")
    el.alterar_circuito(projeto, "C7", quadro="QD-1")                                    # circuito vazio
    cods = {(a.codigo, a.local) for a in calcular_projeto(projeto, catalogo).avisos}
    assert ("ponto-sem-circuito", "projeto") in cods
    assert ("tensao-incompativel", "C2") in cods and ("circuito-sem-pontos", "C7") in cods


def test_quadro_citado_sem_elemento_e_avisado(projeto, catalogo):
    e = op.novo_elemento(projeto, catalogo, "tomada", projeto.pavimentos[0].id, 1, 1)
    el.atribuir(projeto, catalogo, [e.id], "C1")
    assert "quadro-sem-elemento" in {a.codigo for a in calcular_projeto(projeto, catalogo).avisos}


def test_subquadro_parametros_e_demanda(projeto, catalogo):
    casa(projeto, catalogo)
    el.alterar_quadro(projeto, "QD-2", fases=2, pai="QD-1", comprimento=25)
    for n in ("C3", "C4"):
        el.alterar_circuito(projeto, n, quadro="QD-2")
    el.definir_demanda(projeto, fatores={"Iluminação": 0.8, "TUG": 0.8, "TUE": 1.0}, norma="teste")
    r = calcular_projeto(projeto, catalogo)
    assert r.quadros["QD-1"].geral == 50 and r.quadros["QD-2"].alimentador.secao == 4
    el.definir_config(projeto, esquema="TT")
    assert "tt-sem-dr" in {a.codigo for a in calcular_projeto(projeto, catalogo).avisos}


@pytest.mark.parametrize("acao", [
    lambda p: el.alterar_circuito(p, "C1", ligacao="F-F", fases="A"),      # fases não combinam
    lambda p: el.alterar_circuito(p, "C1", fases="C"),                     # quadro bifásico
    lambda p: el.alterar_quadro(p, "QD-1", pai="QD-1", comprimento=5),     # ciclo
    lambda p: el.definir_demanda(p, fatores={"TUG": 1.5}),
    lambda p: el.definir_config(p, sistema="110/220"),
])
def test_alteracao_impossivel_e_recusada_sem_mudar_nada(projeto, catalogo, acao):
    casa(projeto, catalogo)
    doc = Documento(projeto)
    antes = projeto.para_dict()
    with pytest.raises(op.ErroOperacao):
        doc.executar("x", acao)
    assert projeto.para_dict() == antes


def test_trocar_a_ligacao_ajusta_as_fases_quando_nao_informadas(projeto, catalogo):
    casa(projeto, catalogo)
    el.alterar_circuito(projeto, "C1", ligacao="F-F", fases=None)
    assert el.circuito(projeto, "C1").fases == "AB"


def test_remover_circuito_solta_os_pontos(projeto, catalogo):
    _, ids = casa(projeto, catalogo)
    el.remover_circuito(projeto, "C1")
    assert el.circuito(projeto, "C1") is None and projeto.elemento(ids["C1"]).params["circuito"] == ""


def test_auto_circuitar_separa_por_tipo_e_balanceia(projeto, catalogo):
    pav = projeto.pavimentos[0].id
    for k in range(14):
        op.novo_elemento(projeto, catalogo, "luz_teto", pav, k, 0, {"potencia": 100})
    for k in range(3):
        op.novo_elemento(projeto, catalogo, "tomada_media", pav, k, 2, {"potencia": 900})
    for k in range(2):
        op.novo_elemento(projeto, catalogo, "tomada_alta", pav, k, 4, {"potencia": 5000, "tensao": "220"})
    el.alterar_quadro(projeto, "QD-1", fases=2)
    criados = el.auto_circuitar(projeto, catalogo)
    tipos = [el.circuito(projeto, n).tipo for n in criados]
    assert tipos.count("Iluminação") == 2 and tipos.count("TUG") == 2 and tipos.count("TUE") == 2
    assert all(e.params["circuito"] for e in projeto.elementos)
    q = calcular_projeto(projeto, catalogo).quadros["QD-1"]
    assert q.desequilibrio < 12
    assert el.auto_circuitar(projeto, catalogo) == []


def test_copia_e_arquivo_levam_os_circuitos(tmp_path, projeto, catalogo):
    casa(projeto, catalogo)
    arq = tmp_path / "a.ebim"
    ebim.salvar(projeto, arq)
    p2 = ebim.abrir(arq)
    assert p2.para_dict() == projeto.para_dict() and len(p2.circuitos) == 6
    with zipfile.ZipFile(arq) as z:
        assert json.loads(z.read("projeto.json"))["versao"] == 12           # versões antigas recusam em vez de perder dados


def test_arquivo_da_versao_0_1_abre_sem_circuitos(tmp_path, projeto, catalogo):
    op.novo_elemento(projeto, catalogo, "tomada", projeto.pavimentos[0].id, 1, 1)
    d = projeto.para_dict()
    for chave in ("quadros", "circuitos", "eletrica", "demanda"):
        d.pop(chave)
    arq = tmp_path / "velho.ebim"
    with zipfile.ZipFile(arq, "w") as z:
        z.writestr("projeto.json", json.dumps({"formato": "ebim", "versao": 1, "projeto": d, "recursos": []}))
    p = ebim.abrir(arq)
    assert p.circuitos == [] and p.quadros == [] and len(p.elementos) == 1


def test_o_exemplo_distribuido_com_o_programa_abre():
    from pathlib import Path
    arq = Path(__file__).resolve().parent.parent / "exemplo" / "casa-exemplo.ebim"
    if arq.exists():
        assert ebim.abrir(arq).paredes
