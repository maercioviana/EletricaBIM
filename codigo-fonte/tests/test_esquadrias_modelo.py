# SPDX-License-Identifier: GPL-3.0-or-later
"""Modelos de porta e janela, os desenhos e o formato 6."""
import json
import math
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.desenho import planta
from eletricabim.modelo import esquadrias
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from obra import Obra

PORTAS = {"1_folha": (0.90, 2.10, 0.0), "2_folhas": (1.60, 2.10, 0.0), "correr": (2.00, 2.10, 0.0),
          "vao": (1.00, 2.10, 0.0)}
JANELAS = {"correr": (1.20, 1.00, 1.10), "basculante": (0.60, 0.60, 1.60), "maxim_ar": (0.80, 0.60, 1.50)}
TODOS = [("porta", m) for m in PORTAS] + [("janela", m) for m in JANELAS] + [("janela", "simples")]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def parede(obra, a=(0, 0), b=(6, 0)):
    return op.nova_parede(obra.p, obra.pav, a, b)


def lancar(obra, w, tipo, modelo, centro=3.0, **kw):
    m = next(x for x in esquadrias.MODELOS if x.tipo == tipo and x.id == modelo)
    return op.nova_abertura(obra.p, w.id, tipo, centro, m.largura, m.altura, m.peitoril, modelo=modelo, **kw)


def arredonda(linhas):
    return [[(round(x, 6) + 0.0, round(y, 6) + 0.0) for x, y in l] for l in linhas]


def locais(w, ab):
    """Desenho em coordenadas da parede: (ao longo, de lado)."""
    c = math.dist((w.x1, w.y1), (w.x2, w.y2))
    ux, uy = (w.x2 - w.x1) / c, (w.y2 - w.y1) / c
    return [([((x - w.x1) * ux + (y - w.y1) * uy, -(x - w.x1) * uy + (y - w.y1) * ux) for x, y in linha], t)
            for linha, t in esquadrias.desenho(w, ab)]


def test_tabela_de_modelos_com_as_medidas_iniciais():
    assert {m.id: (m.largura, m.altura, m.peitoril) for m in esquadrias.lancaveis("porta")} == PORTAS
    assert {m.id: (m.largura, m.altura, m.peitoril) for m in esquadrias.lancaveis("janela")} == JANELAS
    assert [m.id for m in esquadrias.MODELOS if m.tipo == "janela" and m.id == "simples"] == ["simples"]


def desenho_da_a8(w, ab):
    """O desenho que a 0.2.0a8 fazia, reproduzido ponto a ponto."""
    c = math.dist((w.x1, w.y1), (w.x2, w.y2))
    ux, uy = (w.x2 - w.x1) / c, (w.y2 - w.y1) / c
    nx, ny = -uy, ux
    ini = (w.x1 + ux * (ab.centro - ab.largura / 2), w.y1 + uy * (ab.centro - ab.largura / 2))
    fim = (ini[0] + ux * ab.largura, ini[1] + uy * ab.largura)
    if ab.tipo == "porta":
        s = 1 if ab.dobradica == "inicio" else -1
        pivo = ini if s == 1 else fim
        mx, my = nx * ab.lado, ny * ab.lado
        a = (pivo[0] + mx * w.espessura / 2, pivo[1] + my * w.espessura / 2)
        arco = [(a[0] + ab.largura * (math.cos(math.pi / 2 * i / 12) * ux * s + math.sin(math.pi / 2 * i / 12) * mx),
                 a[1] + ab.largura * (math.cos(math.pi / 2 * i / 12) * uy * s + math.sin(math.pi / 2 * i / 12) * my))
                for i in range(13)]
        return [[a, (a[0] + mx * ab.largura, a[1] + my * ab.largura)], arco]
    return [[(ini[0] + nx * k * w.espessura / 2, ini[1] + ny * k * w.espessura / 2),
             (fim[0] + nx * k * w.espessura / 2, fim[1] + ny * k * w.espessura / 2)] for k in (-1, 0, 1)]


@pytest.mark.parametrize("lado, dobradica", [(1, "inicio"), (-1, "inicio"), (1, "fim"), (-1, "fim")])
def test_arquivo_formato_5_abre_com_o_mesmo_desenho(tmp_path, obra, lado, dobradica):
    w = parede(obra, (0, 0), (6, 2))
    porta = op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0, lado=lado, dobradica=dobradica)
    janela = op.nova_abertura(obra.p, w.id, "janela", 4.5, 1.2, 1.0, 1.1, lado=lado, dobradica=dobradica)
    dados = obra.p.para_dict()
    for a in dados["aberturas"]:
        a.pop("modelo")
    with zipfile.ZipFile(tmp_path / "v5.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps({"formato": "ebim", "versao": 5, "projeto": dados, "recursos": []}))
    lido = ebim.abrir(tmp_path / "v5.ebim")
    for original, ident, nome in ((porta, porta.id, "1_folha"), (janela, janela.id, "simples")):
        ab = lido.abertura(ident)
        assert ab.modelo == "" and esquadrias.modelo_de(ab).id == nome
        achado = planta._esquadria(lido.parede(ab.parede), ab)
        assert arredonda(achado) == arredonda(desenho_da_a8(w, original))


def test_formato_6_guarda_o_modelo_e_o_7_e_recusado(tmp_path, obra):
    w = parede(obra)
    ab = lancar(obra, w, "porta", "correr")
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert ebim.VERSAO == 12 and lido.abertura(ab.id).modelo == "correr" and lido.para_dict() == obra.p.para_dict()
    with zipfile.ZipFile(tmp_path / "a.ebim") as z:
        corpo = json.loads(z.read("projeto.json"))
    with zipfile.ZipFile(tmp_path / "b.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps(dict(corpo, versao=ebim.VERSAO + 1)))
    with pytest.raises(ebim.ErroArquivo, match="mais nova"):
        ebim.abrir(tmp_path / "b.ebim")


@pytest.mark.parametrize("tipo, modelo", TODOS)
@pytest.mark.parametrize("lado, dobradica", [(1, "inicio"), (-1, "fim")])
@pytest.mark.parametrize("pontas", [((0, 0), (6, 0)), ((6, 0), (0, 0)), ((1, 1), (5, 4.5))])
def test_o_desenho_fica_na_faixa_do_vao(obra, tipo, modelo, lado, dobradica, pontas):
    w = parede(obra, *pontas)
    c = math.dist(*pontas)
    ab = lancar(obra, w, tipo, modelo, c / 2, lado=lado, dobradica=dobradica)
    desenho = locais(w, ab)
    assert desenho
    for linha, _ in desenho:
        assert len(linha) >= 2
        for s, _fora in linha:
            assert c / 2 - ab.largura / 2 - 1e-6 <= s <= c / 2 + ab.largura / 2 + 1e-6


def de_lado(w, ab, so_fora=True):
    """Pontos que saem da espessura da parede, de lado."""
    return [fora for linha, _ in locais(w, ab) for _, fora in linha
            if not so_fora or abs(fora) > w.espessura / 2 + 1e-6]


def test_duas_folhas_com_dois_arcos_e_pivos_nas_duas_ombreiras(obra):
    w = parede(obra)
    ab = lancar(obra, w, "porta", "2_folhas")
    linhas = [l for l, _ in locais(w, ab)]
    arcos = [l for l in linhas if len(l) > 2]
    folhas = [l for l in linhas if len(l) == 2]
    assert len(arcos) == 2 and len(folhas) == 2
    assert sorted(round(f[0][0], 6) for f in folhas) == [2.2, 3.8]
    for f in folhas:
        assert math.dist(*f) == pytest.approx(0.8)
    for arco, folha in zip(sorted(arcos, key=lambda a: a[-1][0]), sorted(folhas)):
        assert all(math.dist(q, folha[0]) == pytest.approx(0.8) for q in arco)
    assert min(de_lado(w, ab)) > 0
    ab.lado = -1
    assert max(de_lado(w, ab)) < 0


def test_porta_de_correr_tem_folhas_sobrepostas_e_seta_que_inverte(obra):
    w = parede(obra)
    ab = lancar(obra, w, "porta", "correr")

    def partes():
        folhas = [l for l, _ in locais(w, ab) if abs(l[0][1]) < w.espessura / 2]
        seta = [l for l, _ in locais(w, ab) if abs(l[0][1]) > w.espessura / 2]
        return folhas, seta
    folhas, seta = partes()
    assert len(folhas) == 2 and seta
    (a0, a1), (b0, b1) = sorted(sorted(q[0] for q in f) for f in folhas)
    assert a0 == pytest.approx(2.0) and b1 == pytest.approx(4.0) and b0 < a1          # sobrepostas no meio
    assert folhas[0][0][1] != pytest.approx(folhas[1][0][1])
    ponta = seta[0][-1][0]
    assert ponta < 3.0 and seta[0][0][1] > 0                                          # «inicio»: aponta ao começo
    ab.dobradica = "fim"
    assert partes()[1][0][-1][0] > 3.0
    ab.lado = -1
    assert partes()[1][0][0][1] < 0


def test_vao_livre_so_tem_linhas_tracejadas(obra):
    w = parede(obra)
    desenho = locais(w, lancar(obra, w, "porta", "vao"))
    assert len(desenho) == 2 and all(t for _, t in desenho)
    assert sorted(round(l[0][1], 6) for l, _ in desenho) == [-0.075, 0.075]


@pytest.mark.parametrize("modelo, tracejado", [("basculante", False), ("maxim_ar", True)])
def test_v_das_janelas_fica_do_lado_de_abrir(obra, modelo, tracejado):
    w = parede(obra)
    ab = lancar(obra, w, "janela", modelo)
    (v,) = [(l, t) for l, t in locais(w, ab) if any(abs(f) > w.espessura / 2 + 1e-6 for _, f in l)]
    assert len(v[0]) == 3 and v[1] is tracejado and v[0][1][0] == pytest.approx(3.0) and v[0][1][1] > 0.075
    ab.lado = -1
    assert min(de_lado(w, ab)) < -0.075 and not [f for f in de_lado(w, ab) if f > 0]


def test_os_sete_desenhos_sao_diferentes(obra):
    vistos = set()
    for k, (tipo, modelo) in enumerate(TODOS[:-1]):
        w = parede(obra, (0, 3 * k), (6, 3 * k))
        ab = lancar(obra, w, tipo, modelo)
        ab.largura = 1.2
        vistos.add(repr([(arredonda([[(x, y - 3 * k) for x, y in l]])[0], t) for l, t in esquadrias.desenho(w, ab)]))
    assert len(vistos) == 7


def test_a_planta_marca_as_linhas_tracejadas(obra, catalogo):
    w = parede(obra)
    ab = lancar(obra, w, "porta", "vao")
    tracos = [t for t in planta.cena(obra.p, catalogo, obra.pav) if t.item == ab.id and t.tipo == "linha"]
    assert tracos and all(t.extra.get("tracejada") for t in tracos)


def test_trocar_o_modelo_mantem_posicao_e_medidas(obra):
    w = parede(obra)
    ab = lancar(obra, w, "porta", "1_folha")
    op.trocar_modelo(obra.p, ab.id, "correr")
    assert (ab.modelo, ab.centro, ab.largura, ab.altura) == ("correr", 3.0, 0.9, 2.1)
    for errado in ("basculante", "inventado", "simples"):
        with pytest.raises(op.ErroOperacao):
            op.trocar_modelo(obra.p, ab.id, errado)
    with pytest.raises(op.ErroOperacao):
        lancar_errado = op.nova_abertura(obra.p, w.id, "porta", 5.0, 0.9, 2.1, 0.0, modelo="maxim_ar")
    obra.p.camada("Esquadrias").travada = True
    with pytest.raises(op.ErroOperacao, match="travada"):
        op.trocar_modelo(obra.p, ab.id, "vao")


@pytest.mark.parametrize("tipo, modelo", TODOS[:-1])
def test_copiar_espelhar_dividir_e_unir_mantem_o_modelo(obra, catalogo, tipo, modelo):
    w = parede(obra, (0, 0), (6, 1))
    c = math.dist((0, 0), (6, 1))
    ab = lancar(obra, w, tipo, modelo, c / 2 + 0.6, lado=-1, dobradica="fim")

    def refletido(q):                                              # reflexão na reta y = x - 8
        return q[1] + 8, q[0] - 8

    def conjunto(linhas):
        return sorted((round(x, 4) + 0.0, round(y, 4) + 0.0) for l in linhas for x, y in l)
    esperado = conjunto([[refletido(q) for q in l] for l in planta._esquadria(w, ab)])
    (novo,) = paredes.espelhar(obra.p, catalogo, [w.id], (8, 0), (9, 1))
    (espelhada,) = [o for o in obra.p.aberturas if o.parede == novo]
    assert espelhada.modelo == modelo and conjunto(planta._esquadria(obra.p.parede(novo), espelhada)) == esperado
    (copia,) = op.copiar(obra.p, catalogo, [w.id], 0, 5)
    assert [o.modelo for o in obra.p.aberturas if o.parede == copia] == [modelo]
    desenho = conjunto(planta._esquadria(w, ab))
    um, dois = paredes.dividir(obra.p, catalogo, w.id, (1.2, 0.2))
    assert obra.p.abertura(ab.id).modelo == modelo and obra.p.abertura(ab.id).parede == dois
    assert conjunto(planta._esquadria(obra.p.parede(dois), obra.p.abertura(ab.id))) == desenho
    paredes.unir(obra.p, catalogo, um, (0.5, 0.08), dois, (5.0, 0.83))
    assert conjunto(planta._esquadria(obra.p.parede(um), obra.p.abertura(ab.id))) == desenho


@pytest.mark.parametrize("tipo, modelo", TODOS)
@pytest.mark.parametrize("lado, dobradica", [(1, "inicio"), (-1, "fim")])
def test_inverter_o_sentido_da_parede_nao_muda_o_desenho(obra, tipo, modelo, lado, dobradica):
    w = parede(obra)
    if modelo == "simples":
        ab = op.nova_abertura(obra.p, w.id, tipo, 2.0, 1.2, 1.0, 1.1, lado=lado, dobradica=dobradica)
    else:
        ab = lancar(obra, w, tipo, modelo, 2.0, lado=lado, dobradica=dobradica)

    def partes():
        return sorted((sorted((round(x, 4) + 0.0, round(y, 4) + 0.0) for x, y in l), t)
                      for l, t in esquadrias.desenho(obra.p.parede(w.id), obra.p.abertura(ab.id)))
    antes = partes()
    op.redefinir_pontas(obra.p, w.id, (6.0, 0.0), (0.0, 0.0))
    assert partes() == antes
