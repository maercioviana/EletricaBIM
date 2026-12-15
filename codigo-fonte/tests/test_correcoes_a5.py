# SPDX-License-Identifier: GPL-3.0-or-later
"""Falhas achadas no projeto de teste de três ambientes (27/11/2026)."""
import os
from pathlib import Path

import pytest

from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from obra import Obra
from test_interface import janela  # noqa: F401


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def tres_ambientes(obra):
    obra.paredes(((0, 0), (9.45, 0)), ((9.45, 0), (9.45, 3.15)), ((9.45, 3.15), (0, 3.15)), ((0, 3.15), (0, 0)),
                 ((3.15, 0), (3.15, 3.15)), ((6.3, 0), (6.3, 3.15)))
    op.novo_ambiente(obra.p, obra.pav, 7.8, 1.5, "Cozinha", "cozinha/serviço")
    sala = [obra.lancar("tomada", x, y) for x, y in ((0.55, 3.0), (3.0, 2.2), (2.6, 0.15))]
    quarto = [obra.lancar("tomada", x, y) for x, y in ((3.65, 3.0), (6.15, 2.2), (4.9, 0.15))]
    cozinha = [obra.lancar("tomada_media", x, y) for x, y in ((6.75, 3.0), (8.9, 3.0), (9.3, 1.6))]
    cozinha.append(obra.lancar("tomada", 8.0, 0.15))
    return sala + quarto, cozinha


def circuitos_de(obra, pontos):
    return {obra.p.elemento(e.id).params["circuito"] for e in pontos}


def test_auto_circuitar_nao_mistura_cozinha_com_outros_ambientes(obra):
    secos, cozinha = tres_ambientes(obra)
    el.auto_circuitar(obra.p, obra.cat)
    assert circuitos_de(obra, cozinha).isdisjoint(circuitos_de(obra, secos))
    assert all(circuitos_de(obra, secos)) and all(circuitos_de(obra, cozinha))


def test_ponto_de_luz_de_teto_nasce_com_100_va(obra):
    for tipo in ("luz_teto", "plafon_quadrado"):
        assert obra.lancar(tipo, 1, 1).params["potencia"] == 100.0


def test_alimentador_atraves_da_parede_nao_sobe_a_laje(obra):
    obra.sala()
    qd = obra.lancar("quadro", 0.2, 2.2, nome_qd="QD-1")
    medidor = obra.lancar("medidor", -0.2, 2.2)
    assert qd.parede == medidor.parede and qd.lado != medidor.lado
    d = obra.liga(medidor, qd)
    assert (d.tipo, d.via) == ("alimentador", "parede")
    assert ed.comprimento(obra.p, d) < 0.6                   # 0,15 m de parede mais 0,25 m de diferença de altura
    assert max(z for _, _, z in ed.pontos(obra.p, d)) <= ed.z_do_ponto(obra.p, qd) + 1e-9


def test_alimentador_afastado_continua_pela_laje(obra):
    obra.sala()
    qd = obra.lancar("quadro", 0.2, 3.0, nome_qd="QD-1")
    medidor = obra.lancar("medidor", -0.2, 1.0)              # mesma parede, outra face, mas a 2 m
    assert obra.liga(medidor, qd).via == "laje"


def test_texto_da_relacao_de_cabos_fala_das_curvas(janela):
    janela.mostrar_cabos()
    texto = janela.cabos.resumo.text()
    assert "curva" in texto and "sem curvas" not in texto


def test_salvar_e_exportar_sugerem_a_pasta_de_documentos(janela, tmp_path, monkeypatch):
    from PySide6.QtCore import QStandardPaths
    from PySide6.QtWidgets import QFileDialog
    documentos = Path(QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation))
    pedidos = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda pai, titulo, sugestao, filtro: pedidos.append(sugestao) or ("", "")))
    monkeypatch.setattr(QFileDialog, "getOpenFileName",
                        staticmethod(lambda pai, titulo, pasta, filtro: pedidos.append(pasta) or ("", "")))
    janela.salvar_como()
    janela.perguntar_arquivo_csv()
    janela.confirmar_descarte = lambda: True
    janela.dialogo_abrir()
    assert [Path(pedidos[0]).parent, Path(pedidos[1]).parent, Path(pedidos[2])] == [documentos] * 3
    assert os.path.basename(pedidos[0]).endswith(".ebim")
    destino = tmp_path / "obra" / "casa.ebim"                 # depois de salvo, a pasta é a do projeto
    destino.parent.mkdir()
    assert janela.salvar_em(destino)
    pedidos.clear()
    janela.perguntar_arquivo_csv()
    assert Path(pedidos[0]).parent == destino.parent
