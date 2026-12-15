# SPDX-License-Identifier: GPL-3.0-or-later
"""Carimbo: dados, valores automáticos, revisões, logotipo e desenho em milímetros."""
import struct
import zlib

import pytest

from eletricabim.desenho import carimbo as desenho
from eletricabim.desenho.primitivas import Area, Figura, Linha, Texto
from eletricabim.modelo import carimbo as mc
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas


def medir(texto, altura, negrito=False):
    return len(texto) * altura * 0.6


def png(w=200, h=100):
    def bloco(tipo, dados):
        return struct.pack(">I", len(dados)) + tipo + dados + struct.pack(">I", zlib.crc32(tipo + dados))
    linhas = b"".join(b"\x00" + b"\x00\x00\x00" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + bloco(b"IDAT", zlib.compress(linhas)) + bloco(b"IEND", b""))


@pytest.fixture
def folha(projeto):
    return pr.nova_prancha(projeto)                       # A3 paisagem 420 × 297


def textos(itens):
    return [i.texto for i in itens if isinstance(i, Texto)]


def desenhar(p, prancha, escalas=()):
    return desenho.desenhar(p, prancha, list(escalas), medir)


def test_valores_automaticos(projeto, folha):
    pav = projeto.pavimentos[0].id
    v = mc.valores(projeto, folha.id, [])
    assert (v["escala"], v["formato"], v["prancha"], v["revisao"], v["conteudo"]) == ("sem escala", "A3", "01/01", "", "")
    assert v["disciplina"] == "Instalações elétricas" and v["obra"] == ""
    pr.janela_de_planta(projeto, folha.id, pav)
    j = pr.janela_de_planta(projeto, folha.id, pav, "dados")
    assert mc.valores(projeto, folha.id, [50, 50])["escala"] == "1:50"
    v = mc.valores(projeto, folha.id, [50, 100])
    assert v["escala"] == "indicada"
    assert v["conteudo"] == "PLANTA DE PONTOS E ELETRODUTOS – TÉRREO; PLANTA DE DADOS – TÉRREO"
    vistas.alterar(projeto, j.vista, titulo="Rede")
    assert mc.valores(projeto, folha.id, [50])["conteudo"].endswith("; Rede")
    pr.alterar(projeto, folha.id, conteudo="Meu conteúdo", formato=pr.PERSONALIZADO)
    v = mc.valores(projeto, folha.id, [50])
    assert v["conteudo"] == "Meu conteúdo" and v["formato"] == "700 × 500 mm"


def test_numeracao_segue_a_ordem(projeto, folha):
    outra = pr.nova_prancha(projeto)
    assert mc.valores(projeto, outra.id, [])["prancha"] == "02/02"
    pr.mover_ordem(projeto, outra.id, -1)
    assert mc.valores(projeto, outra.id, [])["prancha"] == "01/02"
    assert mc.valores(projeto, folha.id, [])["prancha"] == "02/02"


def test_campos_do_projeto_valem_para_todas(projeto, folha):
    outra = pr.nova_prancha(projeto)
    mc.definir(projeto, "obra", "Casa da praça")
    assert all(mc.valores(projeto, x.id, [])["obra"] == "Casa da praça" for x in (folha, outra))
    for chamada in (lambda: mc.definir(projeto, "escala", "1:1"), lambda: mc.definir(projeto, "nada", "x"),
                    lambda: mc.definir(projeto, "obra", 3), lambda: mc.remover_campo(projeto, "obra"),
                    lambda: mc.acrescentar_campo(projeto, "  "), lambda: mc.definir_norte(projeto, float("nan")),
                    lambda: mc.renomear(projeto, "nada", "x"), lambda: mc.ocultar(projeto, "nada", True)):
        antes = projeto.para_dict()
        with pytest.raises(pr.ErroPrancha):
            chamada()
        assert projeto.para_dict() == antes


def test_data_so_na_primeira_vez(projeto):
    mc.iniciar(projeto, "27/11/2026")
    mc.iniciar(projeto, "01/01/2027")
    assert mc.valor(projeto, "data") == "27/11/2026"
    mc.definir(projeto, "data", "")
    mc.iniciar(projeto, "01/01/2027")
    assert mc.valor(projeto, "data") == ""                # apagada de propósito continua apagada


def test_revisoes_sao_por_prancha_ou_em_todas(projeto, folha):
    outra = pr.nova_prancha(projeto)
    mc.acrescentar_revisao(projeto, folha.id, "Emissão inicial", "27/11/2026", "MV")
    mc.acrescentar_revisao(projeto, folha.id, "Ajuste", "28/11/2026", "MV")
    assert [r["codigo"] for r in folha.revisoes] == ["R00", "R01"] and outra.revisoes == []
    assert mc.valores(projeto, folha.id, [])["revisao"] == "R01"
    mc.acrescentar_revisao(projeto, folha.id, "Geral", "29/11/2026", "MV", todas=True)
    assert [r["codigo"] for r in folha.revisoes] == ["R00", "R01", "R02"]
    assert [r["codigo"] for r in outra.revisoes] == ["R00"] and outra.revisoes[0]["descricao"] == "Geral"
    mc.remover_revisao(projeto, folha.id, 1)
    mc.acrescentar_revisao(projeto, folha.id, "Depois", "30/11/2026", "MV")
    assert [r["codigo"] for r in folha.revisoes] == ["R00", "R02", "R03"]
    with pytest.raises(pr.ErroPrancha):
        mc.remover_revisao(projeto, folha.id, 9)


def test_carimbo_de_180_no_canto_inferior_direito(projeto, folha):
    itens, ret, avisos = desenhar(projeto, folha)
    x, y, w, h = ret
    assert w == pytest.approx(180) and x + w == pytest.approx(410) and y + h == pytest.approx(287) and avisos == []
    ts = textos(itens)
    for rotulo in ("OBRA", "CLIENTE", "ENDEREÇO", "DISCIPLINA", "CONTEÚDO", "RESPONSÁVEL TÉCNICO", "CREA/CAU",
                   "ART/RRT", "DESENHO", "VERIFICAÇÃO", "APROVAÇÃO", "DATA", "ESCALA", "FORMATO", "REVISÃO",
                   "PRANCHA", "REV", "DESCRIÇÃO", "POR"):
        assert rotulo in ts, rotulo
    assert "01/01" in ts and "sem escala" in ts and "Instalações elétricas" in ts
    for i in itens:
        if isinstance(i, Texto):
            assert x - 0.01 <= i.x and i.x + i.w <= x + w + 0.01 and y - 0.01 <= i.y and i.y + i.h <= y + h + 0.01


def test_revisoes_aumentam_o_carimbo_para_cima(projeto, folha):
    _, (_, y0, _, h0), _ = desenhar(projeto, folha)
    for k in range(3):
        mc.acrescentar_revisao(projeto, folha.id, f"Rev {k}", "27/11/2026", "MV")
    itens, (_, y1, _, h1), _ = desenhar(projeto, folha)
    assert h1 == pytest.approx(h0 + 10) and y1 + h1 == pytest.approx(y0 + h0)
    ts = textos(itens)
    assert {"R00", "R01", "R02", "Rev 2"} <= set(ts)
    assert ts.count("R02") == 2                            # na tabela e no campo «Revisão»


def test_ocultar_renomear_e_acrescentar(projeto, folha):
    mc.definir(projeto, "crea", "A12345-6")
    mc.ocultar(projeto, "crea", True)
    mc.renomear(projeto, "obra", "Empreendimento")
    chave = mc.acrescentar_campo(projeto, "Contrato")
    mc.definir(projeto, chave, "CT-99")
    itens, _, _ = desenhar(projeto, folha)
    ts = textos(itens)
    assert "CREA/CAU" not in ts and "A12345-6" not in ts and mc.oculto(projeto, "crea")
    assert "EMPREENDIMENTO" in ts and "OBRA" not in ts and "CONTRATO" in ts and "CT-99" in ts
    def caixa(texto):
        return next(i for i in itens if isinstance(i, Texto) and i.texto == texto)
    assert caixa("ART/RRT").x < 410 - 180 + 130            # o vizinho ocupa a largura do campo oculto
    mc.remover_campo(projeto, chave)
    assert "CONTRATO" not in textos(desenhar(projeto, folha)[0])
    for c in ("responsavel", "art"):
        mc.ocultar(projeto, c, True)
    _, (_, _, _, menor), _ = desenhar(projeto, folha)
    mc.ocultar(projeto, "art", False)
    _, (_, _, _, maior), _ = desenhar(projeto, folha)
    assert maior == pytest.approx(menor + 8)               # linha sem campo sai


def test_logotipo_fica_na_coluna_sem_distorcer(projeto, folha):
    itens, (x, _, _, _), _ = desenhar(projeto, folha)
    obra_sem = next(i for i in itens if isinstance(i, Texto) and i.texto == "OBRA").x
    mc.definir_logo(projeto, png(200, 100))
    chave = projeto.carimbo["logo"]
    assert chave.startswith("logo-") and chave.endswith(".png") and projeto.recursos[chave] == png(200, 100)
    itens, _, _ = desenhar(projeto, folha)
    (fig,) = [i for i in itens if isinstance(i, Figura)]
    a, b, c, d, e, f = fig.matriz
    assert (fig.recurso, fig.largura_px, fig.altura_px, b, c) == (chave, 200, 100, 0, 0)
    assert a == pytest.approx(d) and a * 200 <= 40.001 and d * 100 <= 24.001 and e >= x
    assert e + a * 200 <= x + 40.001
    assert next(i for i in itens if isinstance(i, Texto) and i.texto == "OBRA").x == pytest.approx(obra_sem + 40)
    mc.definir_logo(projeto, None)
    assert not projeto.carimbo.get("logo") and not [i for i in desenhar(projeto, folha)[0] if isinstance(i, Figura)]


def test_logotipo_aceita_jpeg_e_recusa_o_resto(projeto):
    from PIL import Image
    import io
    saida = io.BytesIO()
    Image.new("RGB", (30, 20), "red").save(saida, "JPEG")
    mc.definir_logo(projeto, saida.getvalue())
    assert projeto.carimbo["logo"].endswith(".jpg") and mc.dimensoes_imagem(saida.getvalue()) == (30, 20)
    antes = projeto.para_dict()
    for ruim in (b"", b"GIF89a....", b"\x89PNG\r\n\x1a\ncurto", b"\xff\xd8\xff", png() + b"\x00" * (2 * 1024 * 1024),
                 png(1, 1)[:24]):
        with pytest.raises(pr.ErroPrancha):
            mc.definir_logo(projeto, ruim)
    assert projeto.para_dict() == antes


def test_texto_longo_diminui_e_avisa_sem_cortar(projeto, folha):
    mc.definir(projeto, "obra", "Residência " * 12)
    itens, _, avisos = desenhar(projeto, folha)
    t = next(i for i in itens if isinstance(i, Texto) and i.texto.startswith("Residência"))
    assert avisos == [] and desenho.ALTURA_MINIMA <= t.altura < 2.6 and medir(t.texto, t.altura) <= t.w + 1e-6
    longo = "Residência com um nome enorme " * 20
    mc.definir(projeto, "obra", longo)
    itens, _, avisos = desenhar(projeto, folha)
    t = next(i for i in itens if isinstance(i, Texto) and i.texto.startswith("Residência"))
    assert t.altura == desenho.ALTURA_MINIMA and t.texto == longo.strip()
    assert [a.codigo for a in avisos] == ["texto-nao-cabe"] and "OBRA" in avisos[0].texto


def test_quebra_de_linha_digitada_vira_espaco(projeto, folha):
    mc.definir(projeto, "endereco", "Rua A\nCasa 2")
    assert "Rua A Casa 2" in textos(desenhar(projeto, folha)[0])


def test_folha_estreita_reduz_o_carimbo_inteiro(projeto):
    prancha = pr.nova_prancha(projeto, "A5", False)        # 148 × 210; área útil 128
    itens, (x, y, w, h), avisos = desenhar(projeto, prancha)
    assert w == pytest.approx(128) and x == pytest.approx(10) and y + h == pytest.approx(200)
    assert [a.codigo for a in avisos] == ["carimbo-reduzido", "letra-pequena"]   # T6: a letra fica miúda
    for i in itens:
        pontos = (i.pontos if isinstance(i, Linha) else [q for anel in i.aneis for q in anel]
                  if isinstance(i, Area) else [(i.x, i.y), (i.x + i.w, i.y + i.h)])
        assert all(9.99 <= qx <= 138.01 and 9.99 <= qy <= 200.01 for qx, qy in pontos)


def test_carimbo_nunca_passa_da_altura_util(projeto):
    prancha = pr.nova_prancha(projeto, "A4", True)
    pr.alterar(projeto, prancha.id, margem_sup=60.0, margem_inf=60.0)     # área útil com 90 de altura
    for k in range(12):
        mc.acrescentar_revisao(projeto, prancha.id, f"R {k}", "", "")
    _, (_, y, _, h), avisos = desenhar(projeto, prancha)
    assert y >= 59.99 and h <= 90.01 and "carimbo-reduzido" in [a.codigo for a in avisos]


def test_sem_carimbo(projeto, folha):
    pr.alterar(projeto, folha.id, com_carimbo=False)
    assert desenhar(projeto, folha) == ([], None, [])
