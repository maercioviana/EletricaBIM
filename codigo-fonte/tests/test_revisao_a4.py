# SPDX-License-Identifier: GPL-3.0-or-later
"""Achados da revisão final da 0.2.0a4."""
import pytest

from eletricabim.arquivos import ebim
from eletricabim.calculo import fiacao, migracao
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import regras, tracado
from obra import Obra
from test_interface import clicar, comando, janela, sala  # noqa: F401


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def test_caixa_lancada_pela_tela_longe_da_parede_nasce_como_teto(janela):
    sala(janela)
    janela.lancar("caixa_passagem")
    clicar(janela, 4.0, 3.0)
    comando(janela, "esc")
    e = janela.doc.projeto.elementos[-1]
    assert e.parede is None and e.params["local"] == "teto" and e.params["altura"] == pytest.approx(2.8)
    assert regras.papel(janela.doc.projeto, janela.catalogo, e) == "passagem_teto"


def test_trecho_marcado_na_arandela_nao_impede_o_novo_lancamento(obra):
    obra.sala()
    qd = obra.quadro()
    luz = obra.lancar("luz_teto", 4, 2, "C1")
    ar = obra.lancar("arandela", 3.0, 0.2, "C1")
    tom = obra.lancar("tomada", 6.0, 0.2, "C2")
    for a, b in ((qd, luz), (luz, ar), (ar, tom)):
        ed.trecho_antigo(obra.p, obra.cat, a.id, b.id)
    obra.p.formato_origem = 3
    migracao.migrar(obra.p, obra.cat)
    so_c2 = next(d for d in obra.p.eletrodutos if {d.origem, d.destino} == {ar.id, tom.id})
    obra.p.eletrodutos.remove(so_c2)
    assert any(not d.circuito for d in obra.p.eletrodutos)
    assert ed.lancar_automatico(obra.p, obra.cat)["avisos"] == []
    r = calcular_projeto(obra.p, obra.cat)
    assert r.circuitos["C1"].valido and not [a for a in r.avisos if a.codigo == "arandela-dupla"]


def test_novo_de_modelo_antigo_tambem_migra(janela, tmp_path):
    import json
    import zipfile
    sala(janela)
    p = janela.doc.projeto
    o = Obra(p, janela.catalogo)
    qd = o.quadro()
    luz = o.lancar("luz_teto", 4, 3, "C1")
    ed.trecho_antigo(p, janela.catalogo, qd.id, luz.id)
    novo = tmp_path / "n.ebim"
    ebim.salvar(p, novo)
    with zipfile.ZipFile(novo) as z:
        corpo = json.loads(z.read("projeto.json"))
    corpo["versao"] = 3
    janela.pasta_modelos.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(janela.pasta_modelos / "Antigo.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps(corpo))
    from PySide6.QtWidgets import QInputDialog
    original = QInputDialog.getItem
    QInputDialog.getItem = staticmethod(lambda *a, **k: (a[3][0], True))
    janela.confirmar_descarte = lambda: True
    try:
        janela.novo_de_modelo()
    finally:
        QInputDialog.getItem = original
    assert [d.circuito for d in janela.doc.projeto.eletrodutos] == ["C1"]


@pytest.mark.parametrize("quantos", [10, 14])
def test_muitos_circuitos_na_mesma_luz_nao_ficam_sobrepostos(quantos):
    # o limite por caixa (A20) não deixa mais o automático levar tantos a uma caixa; a escolha das curvas
    # entre as mesmas duas caixas (que vale para trechos manuais) é conferida direto
    a, b = (0.2, 2.0), (2.0, 2.0)
    malha, meios = tracado.Malha(), []
    for k in range(quantos):
        curva = tracado.escolher_curva(a, b, malha, None, 3.0).curva
        pts = [tuple(q) for q in tracado.amostras(a, b, curva)]
        malha.por(f"d{k}", pts, [a, b])
        meios.append(pts[24])
    perto = min(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for i, a in enumerate(meios) for b in meios[i + 1:])
    assert perto > 0.03                                   # dá para ver e clicar em cada um


def test_caixas_diferentes_no_mesmo_ponto_nao_contam_como_cruzamento(obra):
    obra.sala()
    l1 = obra.lancar("luz_teto", 2, 2, "C1")
    l2 = obra.lancar("luz_teto", 6, 2, "C2")
    baixo = obra.lancar("tomada", 4.0, 0.2, "C1", altura=0.3)
    cima = obra.lancar("tomada_media", 4.0, 0.2, "C2")
    obra.liga(l1, baixo)
    obra.liga(l2, cima)
    assert tracado.cruzamentos(obra.p, obra.pav) == []


def test_trecho_antigo_de_um_circuito_nao_ganha_aviso_de_regra_de_curva(obra):
    obra.sala()
    a = obra.lancar("tomada", 2.0, 0.2, "C1")
    b = obra.lancar("tomada", 5.0, 0.2, "C1")
    d = ed.trecho_antigo(obra.p, obra.cat, a.id, b.id)
    d.circuito = "C1"
    assert regras.problemas(obra.p, obra.cat, d) == [] and tracado.cruzamentos(obra.p, obra.pav) == []


def test_painel_traz_o_motivo_de_cada_ponto_sem_ligacao(obra):
    obra.sala()
    obra.quadro()
    l1 = obra.lancar("luz_teto", 2, 2, "C1")
    l2 = obra.lancar("luz_teto", 6, 2, "C2")
    s = obra.lancar("interruptor", 4.0, 0.2)
    obra.comando(l1, l2, s)
    longe = obra.lancar("tomada", 7.0, 0.2, "C3")
    ed.lancar_automatico(obra.p, obra.cat)
    obra.p.eletrodutos = [d for d in obra.p.eletrodutos if longe.id not in (d.origem, d.destino)]
    avisos = fiacao.calcular_fiacao(obra.p, obra.cat).avisos
    (misto,) = [a for a in avisos if a.codigo == "comando-misto"]
    assert s.id in misto.itens and "circuitos diferentes" in misto.texto
    (solto,) = [a for a in avisos if a.codigo == "ponto-sem-ligacao"]
    assert solto.itens == (longe.id,) and solto.local == "C3" and "eletroduto" in solto.texto
