# SPDX-License-Identifier: GPL-3.0-or-later
"""Tipos de parede, eixos, lado da porta e formato 5."""
import json
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.desenho import planta
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.documento import Documento
from obra import Obra

FABRICA = [("tp15", "Parede 15 cm", 0.15, 2.80), ("tp25", "Parede 25 cm", 0.25, 2.80),
           ("tp10", "Divisória 10 cm", 0.10, 2.80)]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def tipos(p):
    return [(t.id, t.nome, t.espessura, t.altura) for t in p.tipos_parede]


def areas(p):
    return sorted(round(s.area, 3) for s in geo.ambientes(p.paredes_do(p.pavimentos[0].id), p.ambientes))


def porta_desenhada(p, ab):
    return [[(round(x, 6), round(y, 6)) for x, y in linha] for linha in planta._esquadria(p.parede(ab.parede), ab)]


def como_formato_4(p, caminho):
    """Grava o projeto como a versão anterior gravava: sem as chaves novas."""
    dados = p.para_dict()
    for chave in ("tipos_parede", "eixos"):
        dados.pop(chave, None)
    for w in dados["paredes"]:
        w.pop("tipo", None)
    for a in dados["aberturas"]:
        a.pop("lado", None)
        a.pop("dobradica", None)
    corpo = {"formato": "ebim", "versao": 4, "projeto": dados, "recursos": []}
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("projeto.json", json.dumps(corpo))


def test_projeto_novo_traz_os_tres_tipos(projeto):
    assert tipos(projeto) == FABRICA and projeto.eixos == []


def test_formato_4_abre_igual_e_ganha_os_tipos(tmp_path, obra):
    w = obra.sala(0, 0, 4, 3)[0]
    ab = op.nova_abertura(obra.p, w.id, "porta", 2.0, 0.9, 2.1, 0.0)
    desenho, medidas = porta_desenhada(obra.p, ab), areas(obra.p)
    como_formato_4(obra.p, tmp_path / "v4.ebim")
    lido = ebim.abrir(tmp_path / "v4.ebim")
    assert [w.tipo for w in lido.paredes] == [""] * 4 and tipos(lido) == FABRICA and lido.eixos == []
    (porta,) = lido.aberturas
    assert (porta.lado, porta.dobradica) == (1, "inicio")
    assert areas(lido) == medidas and porta_desenhada(lido, porta) == desenho
    assert lido.formato_origem == 4


def test_formato_5_guarda_tipos_eixos_e_porta_e_o_6_e_recusado(tmp_path, obra):
    p = obra.p
    w = op.nova_parede(p, obra.pav, (0, 0), (4, 0), 0.25, 2.8, "tp25")
    ab = op.nova_abertura(p, w.id, "porta", 2.0, 0.9, 2.1, 0.0, lado=-1, dobradica="fim")
    novo = op.novo_tipo(p, "Muro", 0.20, 2.0)
    op.novo_eixo(p, (0, 0), (0, 5))
    ebim.salvar(p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert ebim.VERSAO == 12 and lido.formato_origem == 12 and lido.para_dict() == p.para_dict()
    assert lido.tipo_parede(novo.id).nome == "Muro" and lido.abertura(ab.id).dobradica == "fim"
    with zipfile.ZipFile(tmp_path / "a.ebim") as z:
        corpo = json.loads(z.read("projeto.json"))
    assert corpo["versao"] == 12
    with zipfile.ZipFile(tmp_path / "b.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps(dict(corpo, versao=ebim.VERSAO + 1)))
    with pytest.raises(ebim.ErroArquivo, match="mais nova"):
        ebim.abrir(tmp_path / "b.ebim")


def test_quem_apagou_todos_os_tipos_nao_os_recebe_de_volta(tmp_path, projeto):
    for t in list(projeto.tipos_parede):
        op.excluir_tipo(projeto, t.id)
    ebim.salvar(projeto, tmp_path / "a.ebim")
    assert ebim.abrir(tmp_path / "a.ebim").tipos_parede == []


def test_tipos_novos_nao_repetem_identificador(projeto):
    ids = [op.novo_tipo(projeto, f"T{k}", 0.1 + k / 100, 2.8).id for k in range(30)]
    assert len(set(ids) | {"tp15", "tp25", "tp10"}) == 33


@pytest.mark.parametrize("nome, espessura, altura", [("", 0.1, 2.8), ("Parede 15 cm", 0.1, 2.8), ("X", 0, 2.8),
                                                     ("X", 0.1, -1), ("X", float("nan"), 2.8)])
def test_tipo_invalido_e_recusado(projeto, nome, espessura, altura):
    with pytest.raises(op.ErroOperacao):
        op.novo_tipo(projeto, nome, espessura, altura)
    assert len(projeto.tipos_parede) == 3


def test_alterar_o_tipo_altera_as_paredes_dele(obra):
    p = obra.p
    do_tipo = op.nova_parede(p, obra.pav, (0, 0), (4, 0), 0.15, 2.8, "tp15")
    solta = op.nova_parede(p, obra.pav, (0, 2), (4, 2))
    tomada = obra.lancar("tomada", 2.0, 0.2)
    op.alterar_tipo(p, "tp15", espessura=0.20, altura=3.0)
    assert (do_tipo.espessura, do_tipo.altura) == (0.20, 3.0) and (solta.espessura, solta.altura) == (0.15, 2.8)
    assert p.elemento(tomada.id).y == pytest.approx(0.10)                 # o ponto continua na face


def test_tipo_em_que_uma_janela_deixa_de_caber_nao_muda_nada(obra):
    p = obra.p
    w = op.nova_parede(p, obra.pav, (0, 0), (4, 0), 0.15, 2.8, "tp15")
    janela = op.nova_abertura(p, w.id, "janela", 2.0, 1.2, 1.2, 1.1)
    doc, antes = Documento(p), p.para_dict()
    with pytest.raises(op.ErroOperacao, match=janela.id):
        doc.executar("tipo", lambda pj: op.alterar_tipo(pj, "tp15", altura=2.0))
    assert p.para_dict() == antes


def test_mudar_uma_parede_ou_excluir_o_tipo_torna_personalizada(obra):
    p = obra.p
    a = op.nova_parede(p, obra.pav, (0, 0), (4, 0), 0.15, 2.8, "tp15")
    b = op.nova_parede(p, obra.pav, (0, 2), (4, 2), 0.15, 2.8, "tp15")
    op.alterar_parede(p, a.id, espessura=0.15)                            # o mesmo valor não descaracteriza
    assert p.parede(a.id).tipo == "tp15"
    op.alterar_parede(p, a.id, espessura=0.18)
    assert p.parede(a.id).tipo == ""
    op.excluir_tipo(p, "tp15")
    assert p.parede(b.id).tipo == "" and p.parede(b.id).espessura == 0.15 and p.tipo_parede("tp15") is None
    op.definir_tipo_parede(p, [a.id, b.id], "tp25")
    assert [(w.tipo, w.espessura) for w in p.paredes] == [("tp25", 0.25)] * 2


def test_nomes_automaticos_dos_eixos(projeto):
    nomes = [op.novo_eixo(projeto, a, b).nome for a, b in (((0, 0), (0, 5)), ((3, 0), (3.2, 5)), ((0, 0), (5, 0)),
                                                          ((0, 3), (5, 3)))]
    assert nomes == ["A", "B", "1", "2"]
    with pytest.raises(op.ErroOperacao, match="nome"):
        op.novo_eixo(projeto, (9, 0), (9, 5), "A")
    with pytest.raises(op.ErroOperacao, match="nome"):
        op.renomear_eixo(projeto, projeto.eixos[1].id, "A")
    op.renomear_eixo(projeto, projeto.eixos[1].id, "F")
    assert op.novo_eixo(projeto, (7, 0), (7, 5)).nome == "B"
    with pytest.raises(op.ErroOperacao):
        op.novo_eixo(projeto, (1, 1), (1, 1.01))


def test_depois_de_z_vem_aa(projeto):
    nomes = [op.novo_eixo(projeto, (k, 0), (k, 5)).nome for k in range(28)]
    assert nomes[25:] == ["Z", "AA", "AB"]


def test_eixo_se_move_gira_apaga_e_respeita_camada(obra, catalogo):
    p = obra.p
    e = op.novo_eixo(p, (0, 0), (0, 5))
    assert p.item(e.id) is e and p.pav_do_item(e) == p.pavimento_ativo and p.camada("Eixos")
    op.mover(p, catalogo, [e.id], 2.0, 1.0)
    assert (p.eixo(e.id).x1, p.eixo(e.id).y1) == (2.0, 1.0)
    op.girar(p, catalogo, [e.id], (2.0, 1.0), -90)
    assert (p.eixo(e.id).x2, p.eixo(e.id).y2) == pytest.approx((7.0, 1.0))
    with pytest.raises(op.ErroOperacao):
        op.excluir_camada(p, "Eixos")
    p.camada("Eixos").travada = True
    with pytest.raises(op.ErroOperacao, match="travada"):
        op.excluir(p, [e.id])
    p.camada("Eixos").travada = False
    op.excluir(p, [e.id])
    assert p.eixos == []


def test_desfazer_devolve_tipos_e_eixos(projeto):
    doc = Documento(projeto)
    doc.executar("eixo", lambda p: op.novo_eixo(p, (0, 0), (0, 5)))
    doc.executar("tipo", lambda p: op.excluir_tipo(p, "tp25"))
    doc.desfazer()
    assert [t.id for t in projeto.tipos_parede] == ["tp15", "tp25", "tp10"] and len(projeto.eixos) == 1
    doc.desfazer()
    assert projeto.eixos == []


@pytest.mark.parametrize("lado, dobradica", [(1, "inicio"), (-1, "inicio"), (1, "fim"), (-1, "fim")])
def test_porta_desenhada_conforme_lado_e_dobradica(obra, lado, dobradica):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (4, 0))
    ab = op.nova_abertura(obra.p, w.id, "porta", 2.0, 0.9, 2.1, 0.0, lado=lado, dobradica=dobradica)
    folha, arco = planta._esquadria(w, ab)
    pivo_x, outro_x = (1.55, 2.45) if dobradica == "inicio" else (2.45, 1.55)
    assert folha[0] == pytest.approx((pivo_x, 0.075 * lado))
    assert folha[1] == pytest.approx((pivo_x, 0.975 * lado))             # folha aberta a 90 graus
    assert arco[0] == pytest.approx((outro_x, 0.075 * lado)) and arco[-1] == pytest.approx(folha[1])


def test_alterar_abertura_aceita_lado_e_dobradica_e_a_copia_os_mantem(obra, catalogo):
    p = obra.p
    w = op.nova_parede(p, obra.pav, (0, 0), (4, 0))
    ab = op.nova_abertura(p, w.id, "porta", 2.0, 0.9, 2.1, 0.0)
    op.alterar_abertura(p, ab.id, lado=-1, dobradica="fim", largura=0.8)
    assert (ab.lado, ab.dobradica, ab.largura) == (-1, "fim", 0.8)
    for ruim in ({"lado": 0}, {"dobradica": "meio"}):
        with pytest.raises(op.ErroOperacao):
            op.alterar_abertura(p, ab.id, **ruim)
    (novo,) = op.copiar(p, catalogo, [w.id], 0, 3)
    (copiada,) = [a for a in p.aberturas if a.parede == novo]
    assert (copiada.lado, copiada.dobradica) == (-1, "fim")
