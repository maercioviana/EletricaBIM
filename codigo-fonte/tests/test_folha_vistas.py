# SPDX-License-Identifier: GPL-3.0-or-later
"""A folha montada pelas vistas: a mesma vista em várias pranchas, o desenho da 0.2.0a11 e a folha da vista."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from eletricabim.arquivos import ebim
from eletricabim.desenho import folha as fl
from eletricabim.desenho import planta
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.desenho.primitivas import Grupo, Texto
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra
from test_carimbo import medir
from test_folha import caixa, textos

RAIZ = Path(__file__).resolve().parents[1]
ANTERIOR = RAIZ / "backup-versoes" / "0.2.0a11"


@pytest.fixture
def obra(projeto, catalogo):
    o = Obra(projeto, catalogo)
    o.sala(0, 0, 6, 4)
    o.quadro(0.2, 2.0)
    luz = o.lancar("luz_teto", 3.0, 2.0, "C1")
    chave = o.lancar("interruptor", 5.8, 2.0)
    o.lancar("tomada", 3.0, 0.1, "C2")
    o.comando(luz, chave)
    ed.lancar_automatico(o.p, o.cat)
    return o


def grupos(folha):
    return [i for i in folha.itens if isinstance(i, Grupo)]


def test_cena_da_vista_de_planta_e_a_planta_de_sempre(obra):
    v = vistas.nova(obra.p, "planta", obra.pav, disciplina="arquitetura", detalhe="alto")
    assert desenho_vistas.cena_da_vista(obra.p, obra.cat, v, 50) == \
        planta.cena(obra.p, obra.cat, obra.pav, 50, "alto", vistas.camadas(obra.p, v))
    assert desenho_vistas.cena_da_vista(obra.p, obra.cat, v, 50, "baixo") == \
        planta.cena(obra.p, obra.cat, obra.pav, 50, "baixo", vistas.camadas(obra.p, v))


def test_a_mesma_vista_em_duas_pranchas_com_escalas_diferentes(obra):
    v = vistas.nova(obra.p, "planta", obra.pav, disciplina="arquitetura")
    a, b = pr.nova_prancha(obra.p), pr.nova_prancha(obra.p)
    for folha, escala in ((a, 50), (b, 100)):
        j = pr.nova_janela(obra.p, folha.id, v.id, (20, 20, 250, 180))
        pr.alterar_janela(obra.p, j.id, escala=escala, automatica=False)

    def larguras():
        saida = []
        for folha in (a, b):
            (g,) = grupos(fl.compor(obra.p, obra.cat, folha.id, medir))
            x0, _, x1, _ = caixa(g.itens)
            saida.append(x1 - x0)
        return saida
    um, dois = larguras()
    assert um == pytest.approx(2 * dois, rel=0.02)
    obra.paredes(((6.0, 0.0), (9.0, 0.0)))                               # muda o projeto
    novo_um, novo_dois = larguras()
    assert novo_um - um == pytest.approx(60, abs=2) and novo_dois - dois == pytest.approx(30, abs=1)
    conteudo = lambda: [grupos(fl.compor(obra.p, obra.cat, x.id, medir))[0].itens for x in (a, b)]   # noqa: E731
    antigo = conteudo()
    vistas.alterar(obra.p, v.id, titulo="Casa", camadas={"Paredes": False})        # muda a vista
    for folha in (a, b):
        composta = fl.compor(obra.p, obra.cat, folha.id, medir)
        assert any(t.startswith("1  Casa    esc.") for t in textos(composta.itens))
    assert all(depois != antes_ for depois, antes_ in zip(conteudo(), antigo))


# -- aceitação 3: o projeto da 0.2.0a11 continua com o mesmo desenho --
PROGRAMA = r'''
import dataclasses, json, sys
sys.path.insert(0, sys.argv[1])
from eletricabim.arquivos import ebim
from eletricabim.desenho import folha as fl
from eletricabim.modelo.catalogo import Catalogo
def medir(t, a, n=False):
    return len(t) * a * 0.6
def limpo(v):
    if dataclasses.is_dataclass(v):
        return [type(v).__name__, {f.name: limpo(getattr(v, f.name)) for f in dataclasses.fields(v)
                                  if f.name != "janela"}]
    if isinstance(v, (list, tuple)):
        return [limpo(x) for x in v]
    if isinstance(v, float):
        return round(v, 6)
    return v
p = ebim.abrir(sys.argv[2])
cat = Catalogo.carregar()[0]
saida = []
for folha in p.pranchas:
    f = fl.compor(p, cat, folha.id, medir)
    saida.append({"itens": limpo(f.itens), "so_tela": limpo(f.so_tela), "avisos": limpo(f.avisos)})
print(json.dumps(saida, sort_keys=True))
'''

CRIAR_NA_ANTERIOR = r'''
import sys
sys.path.insert(0, sys.argv[1])
sys.path.insert(0, sys.argv[1] + "/tests")
from eletricabim.arquivos import ebim
from eletricabim.modelo import carimbo as mc, eletrodutos as ed, operacoes as op, pranchas as pr
from eletricabim.modelo.catalogo import Catalogo
from eletricabim.modelo.projeto import Projeto
from obra import Obra
p = Projeto.novo(); cat = Catalogo.carregar()[0]; o = Obra(p, cat)
o.sala(0, 0, 6, 4); o.quadro(0.2, 2.0)
luz = o.lancar("luz_teto", 3.0, 2.0, "C1"); chave = o.lancar("interruptor", 5.8, 2.0)
o.lancar("tomada", 3.0, 0.1, "C2"); o.comando(luz, chave); ed.lancar_automatico(p, cat)
op.nova_abertura(p, p.paredes[0].id, "porta", 1.5, 0.8, 2.1, 0.0)
outro = op.novo_pavimento(p, "Superior", 3.0)
a = pr.nova_prancha(p); b = pr.nova_prancha(p, "A1", False)
um = pr.nova_janela(p, a.id, o.pav, "eletrica", (15, 15, 200, 180))
pr.alterar_janela(p, um.id, norte=True, escala_grafica=True)
dois = pr.nova_janela(p, a.id, o.pav, "arquitetura", (230, 15, 150, 120))
pr.alterar_janela(p, dois.id, titulo="Detalhe", camadas={"Eixos": False}, contorno=True, escala=75, automatica=False,
                  cx=2.0, cy=1.0, detalhe="alto")
pr.nova_janela(p, b.id, o.pav, "eletrica", (20, 20, 300, 250))
tres = pr.nova_janela(p, b.id, outro.id, "tudo", (330, 20, 200, 200))
op.excluir_pavimento(p, outro.id)
mc.definir(p, "obra", "Casa de teste"); mc.acrescentar_revisao(p, a.id, "Emissão", "27/11/2026", "MV")
ebim.salvar(p, sys.argv[2])
'''


def rodar(programa, raiz, *argumentos):
    return subprocess.run([sys.executable, "-B", "-c", programa, str(raiz), *map(str, argumentos)], check=True,
                          capture_output=True, text=True, encoding="utf-8",
                          env=dict(os.environ, PYTHONIOENCODING="utf-8")).stdout


INSTALACAO = ("#c2410c", "#d97706")          # símbolos e eletrodutos: redesenhados pela ABNT na 0.2.0a18


def _fora_a_instalacao(itens) -> list:
    """Os itens soltos da folha, sem os da instalação e sem a legenda dos fios da versão antiga."""
    saida = []
    for tipo, d in itens:
        if "itens" in d:
            saida += _fora_a_instalacao(d["itens"])
        elif not {d.get("cor"), d.get("contorno")} & set(INSTALACAO) and not str(d.get("texto")).startswith("F fase"):
            saida.append([tipo, d])
    return saida


@pytest.mark.skipif(not ANTERIOR.is_dir(), reason="sem a cópia da 0.2.0a11")
def test_projeto_da_a11_mantem_o_desenho_das_pranchas(tmp_path):
    arquivo = tmp_path / "a11.ebim"
    rodar(CRIAR_NA_ANTERIOR, ANTERIOR, arquivo)
    antes = json.loads(rodar(PROGRAMA, ANTERIOR, arquivo))
    agora = json.loads(rodar(PROGRAMA, RAIZ, arquivo))
    assert len(antes) == 2 and any(a[1]["codigo"] == "pavimento-removido" for a in antes[1]["avisos"])
    for k, (x, y) in enumerate(zip(antes, agora)):
        velhos, novos = _fora_a_instalacao(x["itens"]), _fora_a_instalacao(y["itens"])
        assert len(velhos) > 20 and [i for i in novos if i in velhos] == velhos, f"itens da prancha {k + 1}"
        sobra = [d for _, d in novos if [_, d] not in velhos]                   # só a legenda nova dos fios
        assert {d["texto"] for d in sobra if "texto" in d} == {"fase", "neutro", "retorno", "terra (PE)",
                                                               planta.LEGENDA_OMITIDOS}
        assert all(len(d["pontos"]) <= 3 for d in sobra if "texto" not in d)
        assert x["so_tela"] == y["so_tela"] and x["avisos"] == y["avisos"], f"avisos da prancha {k + 1}"
    # salvar na versão nova e reabrir não muda nada
    lido = ebim.abrir(arquivo)
    ebim.salvar(lido, tmp_path / "novo.ebim")
    assert json.loads(rodar(PROGRAMA, RAIZ, tmp_path / "novo.ebim")) == agora


# -- a folha só com a vista (o que a aba da vista mostra) --
def test_folha_da_vista_tem_so_o_desenho_na_escala(obra):
    v = vistas.nova(obra.p, "planta", obra.pav, disciplina="arquitetura")
    f = fl.folha_da_vista(obra.p, obra.cat, v.id, medir)
    (g,) = grupos(f)
    x0, y0, x1, y1 = caixa(g.itens)
    assert x1 - x0 == pytest.approx(123.0, abs=0.5)                      # 6,15 m em 1:50
    assert x0 >= 4.9 and y0 >= 4.9 and x1 <= f.largura - 4.9 and y1 <= f.altura - 4.9
    assert f.so_tela == [] and f.avisos == [] and fl.AVISO_PREVIA not in textos(f.itens)
    maior = fl.folha_da_vista(obra.p, obra.cat, v.id, medir, escala=25)
    assert maior.largura > f.largura * 1.7


def test_folha_da_vista_vazia_ou_de_pavimento_excluido(projeto, catalogo):
    v = vistas.nova(projeto, "planta", projeto.pavimentos[0].id)
    f = fl.folha_da_vista(projeto, catalogo, v.id, medir)
    assert [a.codigo for a in f.avisos] == ["janela-vazia"] and f.largura > 50 and f.altura > 30
    assert any("nada para mostrar" in t for t in textos(f.itens))
    v.pav = "sumiu"
    f = fl.folha_da_vista(projeto, catalogo, v.id, medir)
    assert [a.codigo for a in f.avisos] == ["pavimento-removido"] and "Pavimento excluído" in textos(f.itens)
    with pytest.raises(pr.ErroPrancha):
        fl.folha_da_vista(projeto, catalogo, "nada", medir)
