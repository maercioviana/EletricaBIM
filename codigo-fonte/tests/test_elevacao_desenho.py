# SPDX-License-Identifier: GPL-3.0-or-later
"""O desenho da elevação: contorno, vãos, pontos da face, cotas, descidas, prancha e PDF."""
import pytest

from eletricabim.arquivos import pdf
from eletricabim.desenho import elevacao
from eletricabim.desenho import folha as fl
from eletricabim.desenho import pintor_qt
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.desenho.primitivas import Texto
from eletricabim.interface import pranchas_ui
from eletricabim.modelo import faces
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from eletricabim.modelo.projeto import Pavimento
from obra import Obra
from test_carimbo import medir
from test_folha import textos, todos
from test_pdf import abrir, escuros_na_linha, imagem

SUL = 2.925          # x de um ponto na face sul que fica a 1,00 m do canto esquerdo (o de leste: x = 3,925)


@pytest.fixture
def obra(projeto, catalogo):
    o = Obra(projeto, catalogo)
    o.s, o.l, o.n, o.o = o.sala(0, 0, 4, 3)
    op.novo_ambiente(o.p, o.pav, 2, 1.5, "Sala", "seco")
    return o


def faces_da_sala(obra):
    """Norte, leste, sul, oeste: (parede, lado, t)."""
    return faces.faces_do_ambiente(obra.p, obra.pav, (2, 1.5))


def elevacao_de(obra, item, **opcoes):
    w, lado, t = item
    return vistas.nova(obra.p, "elevacao", obra.pav, opcoes={"parede": w, "lado": lado, "t": t, **opcoes})


def cena(obra, v, detalhe="médio", escala=50):
    return desenho_vistas.cena_da_vista(obra.p, obra.cat, v, escala, detalhe)


def contem(traco, *qs):
    return all(any(abs(x - a) < 0.006 and abs(y - b) < 0.006 for x, y in traco.pontos) for a, b in qs)


def do_item(tracos, ident):
    return [t for t in tracos if t.item == ident]


def limites(tracos):
    xs = [x for t in tracos for x, _ in t.pontos]
    ys = [y for t in tracos for _, y in t.pontos]
    return min(xs), min(ys), max(xs), max(ys)


def escritos(tracos):
    return [t.texto for t in tracos if t.tipo == "texto"]


def test_contorno_das_quatro_faces(obra):
    for item, largura in zip(faces_da_sala(obra), (3.85, 2.85, 3.85, 2.85)):
        tracos = cena(obra, elevacao_de(obra, item))
        piso = [t for t in tracos if t.extra.get("piso")]
        assert len(piso) == 1 and contem(piso[0], (0, 0), (largura, 0))
        assert any(contem(t, (0, 2.8), (largura, 2.8)) for t in tracos)
        assert any(contem(t, (0, 0), (0, 2.8)) for t in tracos)
        assert any(contem(t, (largura, 0), (largura, 2.8)) for t in tracos)
        assert limites(tracos) == pytest.approx((0, 0, largura, 2.8), abs=0.006)     # sem pontos, nada além


def test_vaos_nas_duas_faces_da_mesma_parede_saem_espelhados(projeto, catalogo):
    o = Obra(projeto, catalogo)
    o.sala(0, 0, 8, 3)
    (meio,) = o.paredes(((3, 0), (3, 3)))
    porta = op.nova_abertura(o.p, meio.id, "porta", 1.0, 0.8, 2.1, 0.0)
    janela = op.nova_abertura(o.p, meio.id, "janela", 2.2, 0.6, 1.0, 1.1)
    achados = {}
    for lado in (1, -1):
        v = elevacao_de(o, (meio.id, lado, None))
        tracos = cena(o, v)
        for ab in (porta, janela):
            (t,) = do_item(tracos, ab.id)
            assert t.fechado and t.camada == "Esquadrias"
            achados[(faces.face(o.p, meio.id, lado).normal[0] > 0, ab.id)] = limites([t])
    # voltada para x+ (direita = +y, canto esquerdo em y = 0,075): a porta vai de y 0,6 a 1,4
    assert achados[(True, porta.id)] == pytest.approx((0.525, 0.0, 1.325, 2.1), abs=0.006)
    assert achados[(False, porta.id)] == pytest.approx((1.525, 0.0, 2.325, 2.1), abs=0.006)
    assert achados[(True, janela.id)] == pytest.approx((1.825, 1.1, 2.425, 2.1), abs=0.006)
    assert achados[(False, janela.id)] == pytest.approx((0.425, 1.1, 1.025, 2.1), abs=0.006)


def test_so_os_pontos_daquela_face_na_altura_deles(obra):
    boa = obra.lancar("tomada", SUL, 0.15, "C1", altura=0.30)
    fora_de_face = obra.lancar("tomada", SUL, -0.15, "C1", altura=0.30)           # a outra face da mesma parede
    teto = obra.lancar("luz_teto", 2.0, 1.5, "C1")
    outra_parede = obra.lancar("tomada", 2.0, 2.85, "C1", altura=0.30)
    apagada = obra.lancar("tomada", 1.0, 0.15, "C1", altura=1.10)
    apagada.camada = "Dados"
    obra.p.pavimentos.append(Pavimento("pv2", "Superior", 2.8))
    op.nova_parede(obra.p, "pv2", (0, 0), (4, 0))
    de_cima = op.novo_elemento(obra.p, obra.cat, "tomada", "pv2", SUL, 0.15, {"altura": 0.30})
    sul = faces_da_sala(obra)[2]
    v = elevacao_de(obra, sul)
    vistas.alterar(obra.p, v.id, camadas={"Dados": False})
    achados = elevacao.pontos_da_face(obra.p, vistas.face_da_vista(obra.p, v))
    assert [e.id for e, _, _ in achados] == [boa.id, apagada.id]                   # a camada é filtro do desenho
    assert achados[0][1:] == pytest.approx((1.0, 0.30), abs=0.006)
    tracos = cena(obra, v)
    assert do_item(tracos, boa.id)
    for e in (fora_de_face, teto, outra_parede, apagada, de_cima):
        assert not do_item(tracos, e.id), e.id
    simbolo = limites([t for t in do_item(tracos, boa.id) if t.tipo != "texto"])
    assert (simbolo[0] + simbolo[2]) / 2 == pytest.approx(1.0, abs=0.13) and abs(simbolo[1] - 0.30) < 0.2
    assert any("-1-" in t for t in escritos(do_item(tracos, boa.id)))
    assert not any("h=" in t for t in escritos(tracos))
    assert "h=0,30" in " ".join(escritos(cena(obra, v, "alto")))


def test_cotas_de_altura_e_de_distancia_ao_canto_esquerdo(obra):
    t = obra.lancar("tomada", SUL, 0.15, "C1", altura=0.30)
    obra.lancar("tomada", SUL, 0.15, "C1", altura=1.10)                            # mesmo u: uma cota só
    obra.lancar("tomada", SUL - 0.12, 0.15, "C1", altura=2.20)                     # u = 1,12: textos não se cobrem
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    tracos = cena(obra, v)
    assert "0,30" in escritos(do_item(tracos, t.id))
    distancias = [x for x in tracos if x.tipo == "texto" and x.extra.get("cota")]
    assert sorted(x.texto for x in distancias) == ["1,00", "1,12"]
    assert all(x.pontos[0][1] < 0 for x in distancias)                             # sob a linha do piso
    (a, b) = distancias
    assert abs(a.pontos[0][1] - b.pontos[0][1]) >= a.altura                        # em linhas diferentes
    vistas.alterar(obra.p, v.id, opcoes={"cotas": False})
    sem = escritos(cena(obra, v))
    assert not {"1,00", "1,12", "0,30", "1,10"} & set(sem) and any("-1-" in x for x in sem)


def test_quadro_sai_na_medida_dele_com_o_nome(obra):
    q = obra.quadro(SUL, 0.15)
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    tracos = do_item(cena(obra, v), q.id)
    x0, y0, x1, y1 = limites([t for t in tracos if t.tipo == "poligono"])
    assert (x1 - x0, y1 - y0) == pytest.approx((q.params.get("largura", 0.4), q.params.get("altura_q", 0.5)), abs=0.006)
    assert (y0 + y1) / 2 == pytest.approx(q.params["altura"], abs=0.006)
    assert any("QD-1" in x for x in escritos(tracos))


def test_descidas_ate_o_teto_e_opcao_de_desligar(obra):
    tomada = obra.lancar("tomada", SUL, 0.15, "C1", altura=0.30)
    luz = obra.lancar("luz_teto", 2.0, 1.5, "C1")
    obra.liga(obra.quadro(0.15, 1.5), luz, "C1")                    # sem quadro não há fios a anotar
    d = obra.liga(luz, tomada, "C1")
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    tracos = cena(obra, v)
    linhas = [t for t in do_item(tracos, d.id) if t.tipo == "linha" and not t.extra.get("condutor")]
    assert len(linhas) == 1 and limites(linhas) == pytest.approx((1.0, 0.30, 1.0, 2.8), abs=0.006)
    notacoes = [t for t in do_item(tracos, d.id) if t.tipo == "texto"]
    assert notacoes and notacoes[0].texto.startswith("1") and notacoes[0].extra.get("fiacao")
    assert "ø" in [t.texto for t in do_item(cena(obra, v, "alto"), d.id) if t.tipo == "texto"][0]
    assert not [t for t in do_item(cena(obra, v, "baixo"), d.id) if t.tipo == "texto"]
    vistas.alterar(obra.p, v.id, opcoes={"descidas": False})
    assert not do_item(cena(obra, v), d.id)


def test_eletroduto_pela_parede_entre_dois_pontos_da_face_sai_inteiro(obra):
    a = obra.lancar("tomada", SUL, 0.15, "C1", altura=0.30)
    b = obra.lancar("tomada", SUL - 1.5, 0.15, "C1", altura=1.10)
    d = obra.liga(a, b, "C1")
    assert d.via == "parede"
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    linhas = [t for t in do_item(cena(obra, v), d.id) if t.tipo == "linha"]
    assert len(linhas) == 1 and contem(linhas[0], (1.0, 0.30), (2.5, 1.10))


def test_dois_eletrodutos_da_mesma_caixa_nao_escrevem_um_sobre_o_outro(obra):
    tomada = obra.lancar("tomada", SUL, 0.15, "C1", altura=0.30)
    luzes = [obra.lancar("luz_teto", x, 1.5, "C1") for x in (1.0, 2.0)]
    obra.liga(obra.quadro(0.15, 1.5), luzes[0], "C1")              # uma só saída do quadro por circuito
    for luz in luzes:
        obra.liga(luz, tomada, "C1")
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    from test_pendencias_vistas import caixa_do_texto, sobrepostos
    textos = [caixa_do_texto(t) for t in cena(obra, v) if t.extra.get("fiacao")]
    assert len(textos) == 2 and not sobrepostos(textos)


def prancha_com(obra, v, escala=50):
    folha = pr.nova_prancha(obra.p)
    j = pr.nova_janela(obra.p, folha.id, v.id, (30, 30, 150, 110))
    pr.alterar_janela(obra.p, j.id, escala=escala, automatica=False, mostrar_titulo=True, norte=True)
    return folha, j


def test_mudar_o_ponto_ou_o_ambiente_muda_a_vista_e_a_prancha(obra):
    t = obra.lancar("tomada", SUL, 0.15, "C1", altura=0.30)
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    folha, _ = prancha_com(obra, v)
    antes = fl.compor(obra.p, obra.cat, folha.id, medir)
    assert "1,00" in textos(antes.itens)
    op.mover(obra.p, obra.cat, [t.id], 0.5, 0.0)
    assert "0,50" in textos(fl.compor(obra.p, obra.cat, folha.id, medir).itens)
    obra.paredes(((1.5, 0.0), (1.5, 3.0)))                          # a face encurta: fica o trecho de leste
    tracos = cena(obra, v)
    assert limites([x for x in tracos if x.extra.get("piso")])[2] == pytest.approx(2.35, abs=0.006)
    assert "0,50" in escritos(tracos)


def test_a_prancha_de_elevacao_nao_leva_norte_nem_complemento_na_escala(obra):
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    folha, _ = prancha_com(obra, v)
    composta = fl.compor(obra.p, obra.cat, folha.id, medir)
    escrito = textos(composta.itens)
    assert "N" not in escrito and "1  ELEVAÇÃO – SALA – C    esc. 1:50" in escrito
    assert composta.avisos == [] or all(a.codigo not in pranchas_ui.CONFIRMAR for a in composta.avisos)


def test_parede_excluida_avisa_e_pede_confirmacao(obra):
    obra.lancar("tomada", SUL, 0.15, "C1", altura=0.30)
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    folha, _ = prancha_com(obra, v)
    op.excluir(obra.p, [obra.s.id])
    assert cena(obra, v) == []
    composta = fl.compor(obra.p, obra.cat, folha.id, medir)
    aviso = next(a for a in composta.avisos if a.codigo == "pavimento-removido")
    assert aviso.codigo in pranchas_ui.CONFIRMAR and "parede" in aviso.texto.lower()
    assert "Parede excluída" in textos(composta.itens)
    aba = fl.folha_da_vista(obra.p, obra.cat, v.id, medir)
    assert "Parede excluída" in textos(aba.itens) and aba.avisos


def test_em_1_50_a_face_de_3_85_m_mede_77_mm_no_pdf(qapp, obra, tmp_path):
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    folha, _ = prancha_com(obra, v)
    composta = fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir)
    teto = [i for i in todos(composta.itens) if getattr(i, "pontos", None) and len(i.pontos) == 2
            and abs(i.pontos[0][1] - i.pontos[1][1]) < 1e-6
            and abs(abs(i.pontos[0][0] - i.pontos[1][0]) - 77.0) < 0.05]
    assert len(teto) >= 2                                            # a linha do piso e a do pé-direito
    pdf.exportar([composta], obra.p.recursos, tmp_path / "e.pdf")
    largura, altura = pr.tamanho(folha)
    img = imagem(abrir(tmp_path / "e.pdf"), 0, largura, altura)
    y = min(i.pontos[0][1] for i in teto)
    xs = [x for x in escuros_na_linha(img, y) if teto[0].pontos[0][0] - 8 < x < teto[0].pontos[0][0] + 88]
    assert max(xs) - min(xs) == pytest.approx(77.0, abs=0.8)


def test_nenhum_rotulo_cortado_na_aba_da_vista(qapp, obra):
    obra.lancar("tomada", 3.75, 0.15, "C1", altura=0.30)             # junto ao canto esquerdo
    obra.lancar("tomada", 0.25, 0.15, "C10", altura=2.75)            # junto ao canto direito e ao teto
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    aba = fl.folha_da_vista(obra.p, obra.cat, v.id, pintor_qt.medir)
    rotulos = [i for i in todos(aba.itens) if isinstance(i, Texto)]
    assert rotulos
    for i in rotulos:
        x0, y0, x1, y1 = fl._caixa_do_texto(i, pintor_qt.medir)
        assert x0 >= -0.01 and y0 >= -0.01 and x1 <= aba.largura + 0.01 and y1 <= aba.altura + 0.01, i.texto


def test_anotacao_de_trecho_horizontal_fica_acima_da_linha(obra):
    a = obra.lancar("tomada", SUL, 0.15, "C1", altura=1.10)
    b = obra.lancar("tomada", SUL - 1.5, 0.15, "C1", altura=1.10)
    obra.liga(obra.quadro(0.15, 1.5), obra.lancar("luz_teto", 2.0, 1.5, "C1"), "C1")
    obra.liga(obra.p.elementos[-1], a, "C1")
    d = obra.liga(a, b, "C1")
    v = elevacao_de(obra, faces_da_sala(obra)[2])
    tracos = do_item(cena(obra, v), d.id)
    (rotulo,) = [t for t in tracos if t.tipo == "texto"]
    (u, z), = rotulo.pontos
    assert z >= 1.10 + rotulo.altura * 0.6 and u == pytest.approx(1.75, abs=0.05)


def test_anotacao_da_descida_passa_para_a_direita_se_a_esquerda_cruzar_um_vao_ou_o_canto(obra):
    obra.liga(obra.quadro(0.15, 1.5), obra.lancar("luz_teto", 2.0, 1.5, "C1"), "C1")
    luz = obra.p.elementos[-1]
    junto_da_porta = obra.lancar("tomada", SUL - 1.0, 0.15, "C1", altura=0.30)           # u = 2,00
    op.nova_abertura(obra.p, obra.s.id, "porta", 2.25, 0.4, 2.1, 0.0)                    # vão de u 1,475 a 1,875
    d = obra.liga(luz, junto_da_porta, "C1")
    v = elevacao_de(obra, faces_da_sala(obra)[2])

    def meio(duto):
        (t,) = [t for t in do_item(cena(obra, v), duto.id) if t.tipo == "texto"]
        return t.pontos[0][0], len(t.texto) * t.altura * 0.3
    u, meia = meio(d)
    assert u - meia >= 2.0                                         # à esquerda cruzaria o lado do vão
    no_canto = obra.lancar("tomada", 3.85, 0.08, "C1", altura=0.30)                      # u = 0,075
    u, meia = meio(obra.liga(luz, no_canto, "C1"))
    assert u - meia >= 0.075
