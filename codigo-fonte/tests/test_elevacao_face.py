# SPDX-License-Identifier: GPL-3.0-or-later
"""A face de uma parede vista de dentro, o tipo de vista «elevação» e o arquivo 9."""
import json
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.modelo import faces
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes as ed_paredes
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def sala(obra):
    """4 × 3 m pelos eixos, paredes de 15 cm: por dentro 3,85 × 2,85. Ordem: sul, leste, norte, oeste."""
    return obra.sala(0, 0, 4, 3)


def do_ambiente(obra, ponto=(2, 1.5)):
    return [faces.face(obra.p, *x) for x in faces.faces_do_ambiente(obra.p, obra.pav, ponto)]


def perto(a, b):
    return a == pytest.approx(b, abs=0.003)


def test_sala_retangular_tem_quatro_faces_viradas_para_dentro(obra):
    s, l, n, o = sala(obra)
    lista = faces.faces_do_ambiente(obra.p, obra.pav, (2, 1.5))
    assert [w for w, _, _ in lista] == [n.id, l.id, s.id, o.id]              # horário, a começar do norte
    norte, leste, sul, oeste = do_ambiente(obra)
    assert perto([f.largura for f in (norte, leste, sul, oeste)], [3.85, 2.85, 3.85, 2.85])
    for f in (norte, leste, sul, oeste):
        assert perto(f.direita, (-f.normal[1], f.normal[0]))


def test_a_direita_e_o_canto_esquerdo_de_quem_olha_de_dentro(obra):
    sala(obra)
    norte, leste, sul, oeste = do_ambiente(obra)
    # quem está dentro e olha para o norte tem o leste à direita; para o sul, o oeste
    assert perto(norte.direita, (1, 0)) and perto(norte.origem, (0.075, 2.925))
    assert perto(sul.direita, (-1, 0)) and perto(sul.origem, (3.925, 0.075))
    assert perto(leste.direita, (0, -1)) and perto(leste.origem, (3.925, 2.925))
    assert perto(oeste.direita, (0, 1)) and perto(oeste.origem, (0.075, 0.075))
    assert perto(norte.normal, (0, -1)) and perto(sul.normal, (0, 1))


def test_parede_dividida_continua_uma_face_so(obra):
    s, *_ = sala(obra)
    partes = ed_paredes.dividir(obra.p, obra.cat, s.id, (1.5, 0))
    lista = faces.faces_do_ambiente(obra.p, obra.pav, (2, 1.5))
    assert len(lista) == 4
    (sul,) = [f for f in do_ambiente(obra) if perto(f.normal, (0, 1))]
    assert perto(sul.largura, 3.85) and set(partes) == set(sul.paredes)


def test_parede_entre_dois_ambientes_tem_um_lado_para_cada_um(obra):
    obra.sala(0, 0, 8, 3)
    (meio,) = obra.paredes(((3, 0), (3, 3)))
    a, b = faces.face(obra.p, meio.id, 1), faces.face(obra.p, meio.id, -1)
    assert perto([a.largura, b.largura], [2.85, 2.85]) and perto(a.normal, (-b.normal[0], -b.normal[1]))
    assert perto(a.direita, (-b.direita[0], -b.direita[1]))


def test_parede_corrida_diante_de_dois_ambientes_tem_uma_face_para_cada(obra):
    """A parede sul passa inteira diante dos dois ambientes: a posição (t) diz qual dos dois se quer."""
    s, *_ = obra.sala(0, 0, 8, 3)
    obra.paredes(((3, 0), (3, 3)))
    achadas = []
    for ponto in ((1.5, 1.5), (5.5, 1.5)):
        (item,) = [x for x in faces.faces_do_ambiente(obra.p, obra.pav, ponto) if x[0] == s.id]
        achadas.append(faces.face(obra.p, *item))
    assert perto([f.largura for f in achadas], [2.85, 4.85])
    assert perto(achadas[0].origem, (2.925, 0.075)) and perto(achadas[1].origem, (7.925, 0.075))
    lado = faces.faces_do_ambiente(obra.p, obra.pav, (1.5, 1.5))[2][1]
    assert perto(faces.face(obra.p, s.id, lado).largura, 4.85)           # sem posição: o trecho mais comprido


def test_degrau_curto_nao_vira_elevacao(obra):
    obra.paredes(((0, 0), (4, 0)), ((4, 0), (4, 1.5)), ((4, 1.5), (4.15, 1.5)), ((4.15, 1.5), (4.15, 3)),
                 ((4.15, 3), (0, 3)), ((0, 3), (0, 0)))
    assert len(do_ambiente(obra, (1, 1))) == 5


def test_ambiente_em_l_tem_seis_faces(obra):
    obra.paredes(((0, 0), (6, 0)), ((6, 0), (6, 2)), ((6, 2), (3, 2)), ((3, 2), (3, 4)), ((3, 4), (0, 4)),
                 ((0, 4), (0, 0)))
    lista = do_ambiente(obra, (1, 1))
    assert len(lista) == 6 and perto(sorted(f.largura for f in lista), [1.85, 2.0, 2.85, 3.0, 3.85, 5.85])
    assert perto(sum(f.largura for f in lista), 19.4)


def test_parede_inclinada_e_parede_solta(obra):
    (w,) = obra.paredes(((0, 0), (3.4641, 2.0)))                            # 4 m a 30°
    for lado in (1, -1):
        f = faces.face(obra.p, w.id, lado)
        assert perto(f.largura, 4.0) and f.ambiente == "" and f.letra == "" and f.paredes == {w.id}
        assert abs(f.normal[0] * f.direita[0] + f.normal[1] * f.direita[1]) < 1e-9


def test_face_que_nao_existe(obra):
    s, *_ = sala(obra)
    assert faces.face(obra.p, "nada", 1) is None
    assert faces.faces_do_ambiente(obra.p, obra.pav, (20, 20)) == []


def test_vista_de_elevacao(obra):
    s, *_ = sala(obra)
    op.novo_ambiente(obra.p, obra.pav, 2, 1.5, "Sala", "seco")
    lado, t = next((l, t) for w, l, t in faces.faces_do_ambiente(obra.p, obra.pav, (2, 1.5)) if w == s.id)
    v = vistas.nova(obra.p, "elevacao", obra.pav, opcoes={"parede": s.id, "lado": lado, "t": t})
    assert vistas.TIPOS["elevacao"] == "Elevação"
    assert vistas.OPCOES_ELEVACAO == {"parede": "", "lado": 1, "t": None, "descidas": True, "cotas": True, "nome_auto": False}
    assert [vistas.opcao(v, k) for k in ("parede", "lado", "descidas", "cotas")] == [s.id, lado, True, True]
    assert vistas.titulo_sugerido(obra.p, v) == "ELEVAÇÃO – SALA – C" and v.nome == "Elevação – Sala – C"
    assert vistas.motivo_sem_base(obra.p, v) == ""
    vistas.alterar(obra.p, v.id, opcoes={"descidas": False, "cotas": False})
    assert vistas.opcao(v, "cotas") is False
    op.excluir(obra.p, [s.id])
    assert vistas.motivo_sem_base(obra.p, v) == "Parede excluída"
    assert vistas.titulo_sugerido(obra.p, v).startswith("ELEVAÇÃO")


def test_elevacao_sem_ambiente_tem_titulo_do_pavimento(obra):
    (w,) = obra.paredes(((0, 0), (3, 0)))
    v = vistas.nova(obra.p, "elevacao", obra.pav, opcoes={"parede": w.id, "lado": 1})
    assert vistas.titulo_sugerido(obra.p, v) == "ELEVAÇÃO – PAREDE – TÉRREO"


@pytest.mark.parametrize("opcoes", [{}, {"parede": "nada"}, {"parede": "X", "lado": 2}, {"lado": 0},
                                    {"giro": 10}, {"descidas": "sim"}, {"parede": 3},
                                    {"parede": "X", "t": "meio"}])
def test_elevacao_recusa_opcoes_sem_mudar_nada(obra, opcoes):
    s, *_ = sala(obra)
    opcoes = {k: (s.id if v == "X" else v) for k, v in opcoes.items()}
    antes = obra.p.para_dict()
    with pytest.raises(pr.ErroPrancha):
        vistas.nova(obra.p, "elevacao", obra.pav, opcoes=opcoes)
    assert obra.p.para_dict() == antes


def test_isometrica_nao_aceita_opcao_de_elevacao(obra):
    v = vistas.nova(obra.p, "isometrica", obra.pav)
    with pytest.raises(pr.ErroPrancha):
        vistas.alterar(obra.p, v.id, opcoes={"cotas": True})


def test_arquivo_9(obra, tmp_path):
    s, *_ = sala(obra)
    vistas.nova(obra.p, "elevacao", obra.pav, opcoes={"parede": s.id, "lado": 1})
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert ebim.VERSAO == 12 and lido.formato_origem == 12 and lido.para_dict() == obra.p.para_dict()
    with zipfile.ZipFile(tmp_path / "a.ebim") as z:
        corpo = json.loads(z.read("projeto.json"))
    with zipfile.ZipFile(tmp_path / "oito.ebim", "w") as z:
        z.writestr("projeto.json", json.dumps(dict(corpo, versao=8)))
    assert ebim.abrir(tmp_path / "oito.ebim").para_dict() == obra.p.para_dict()
