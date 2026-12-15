# SPDX-License-Identifier: GPL-3.0-or-later
import io
import json
import zipfile

import ezdxf
import pytest
from PIL import Image

from eletricabim.arquivos import ebim, fundos
from eletricabim.interface import comandos
from eletricabim.modelo import operacoes as op


def exemplo(projeto, catalogo):
    pav = projeto.pavimentos[0].id
    w = op.nova_parede(projeto, pav, (0, 0), (4, 0))
    op.nova_abertura(projeto, w.id, "porta", 2.0, 0.9, 2.1, 0.0)
    op.novo_elemento(projeto, catalogo, "tomada", pav, 1.0, 0.2)
    projeto.recursos["r1"] = b"conteudo do fundo"
    from eletricabim.modelo.projeto import Fundo
    projeto.fundos.append(Fundo("f1", pav, "imagem", "planta", "r1"))
    return projeto


def test_salvar_e_abrir_sem_perda(tmp_path, projeto, catalogo):
    arq = tmp_path / "casa.ebim"
    ebim.salvar(exemplo(projeto, catalogo), arq)
    outro = ebim.abrir(arq)
    assert outro.para_dict() == projeto.para_dict() and outro.recursos == projeto.recursos


def test_so_os_recursos_usados_sao_gravados(tmp_path, projeto, catalogo):
    exemplo(projeto, catalogo).recursos["orfao"] = b"x"
    ebim.salvar(projeto, tmp_path / "a.ebim")
    assert list(ebim.abrir(tmp_path / "a.ebim").recursos) == ["r1"]


def test_bak_guarda_a_versao_anterior(tmp_path, projeto):
    arq = tmp_path / "casa.ebim"
    projeto.nome = "um"
    ebim.salvar(projeto, arq)
    projeto.nome = "dois"
    ebim.salvar(projeto, arq)
    assert ebim.abrir(arq).nome == "dois"
    assert ebim.abrir(tmp_path / "casa.ebim.bak").nome == "um"


def test_falha_no_meio_da_gravacao_mantem_o_original(tmp_path, projeto, catalogo, monkeypatch):
    arq = tmp_path / "casa.ebim"
    ebim.salvar(projeto, arq)
    original = arq.read_bytes()

    def disco_cheio(*a, **k):
        raise OSError("disco cheio")
    monkeypatch.setattr(zipfile.ZipFile, "writestr", disco_cheio)
    with pytest.raises(ebim.ErroArquivo):
        ebim.salvar(exemplo(projeto, catalogo), arq)
    assert arq.read_bytes() == original
    assert not list(tmp_path.glob("*.tmp"))


def _zip(caminho, **arquivos):
    with zipfile.ZipFile(caminho, "w") as z:
        for nome, conteudo in arquivos.items():
            z.writestr(nome.replace("_", "."), conteudo)


@pytest.mark.parametrize("caso", ["versao_nova", "truncado", "sem_json", "outro_formato", "json_incompleto",
                                  "nao_existe", "recurso_faltando"])
def test_arquivo_ruim_e_recusado(tmp_path, projeto, catalogo, caso):
    arq = tmp_path / "x.ebim"
    base = dict(formato="ebim", versao=1, projeto=exemplo(projeto, catalogo).para_dict(), recursos=["r1"])
    if caso == "versao_nova":
        _zip(arq, projeto_json=json.dumps(dict(base, versao=99)))
    elif caso == "truncado":
        ebim.salvar(projeto, arq)
        arq.write_bytes(arq.read_bytes()[:40])
    elif caso == "sem_json":
        _zip(arq, outro_txt="x")
    elif caso == "outro_formato":
        arq.write_bytes(b"isto nao e um zip")
    elif caso == "json_incompleto":
        _zip(arq, projeto_json=json.dumps({"formato": "ebim", "versao": 1, "projeto": {}, "recursos": []}))
    elif caso == "recurso_faltando":
        _zip(arq, projeto_json=json.dumps(base))
    with pytest.raises(ebim.ErroArquivo) as e:
        ebim.abrir(arq)
    assert str(e.value)
    if caso == "versao_nova":
        assert "mais nova" in str(e.value)


def test_recuperacao_so_oferece_o_que_ficou_de_uma_sessao_interrompida(tmp_path, projeto):
    viva = ebim.Recuperacao(tmp_path)
    viva.gravar(projeto, r"C:\obra\casa.ebim")
    nova = ebim.Recuperacao(tmp_path)
    assert nova.pendentes() == []
    viva.simular_queda()
    (item,) = nova.pendentes()
    assert item.origem == r"C:\obra\casa.ebim"
    assert ebim.abrir(item.arquivo).para_dict() == projeto.para_dict()
    nova.remover(item)
    assert nova.pendentes() == []
    nova.encerrar()


def test_encerramento_normal_nao_deixa_recuperacao(tmp_path, projeto):
    r = ebim.Recuperacao(tmp_path)
    r.gravar(projeto, None)
    r.encerrar()
    assert ebim.Recuperacao(tmp_path).pendentes() == []
    assert not list(tmp_path.glob("*.ebim"))


def test_novo_a_partir_de_modelo(tmp_path, projeto, catalogo):
    ebim.salvar_modelo(exemplo(projeto, catalogo), "Casa padrão", tmp_path)
    ((nome, caminho),) = ebim.listar_modelos(tmp_path)
    p = ebim.de_modelo(caminho)
    assert nome == "Casa padrão" and p.nome == "Sem título" and len(p.paredes) == 1
    with pytest.raises(ebim.ErroArquivo):
        ebim.salvar_modelo(projeto, "a/b", tmp_path)


# fundos -----------------------------------------------------------------------
def dxf_em_mm(tmp_path):
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    m = doc.modelspace()
    m.add_lwpolyline([(1000, 2000), (9000, 2000), (9000, 12000), (1000, 12000)], close=True)
    m.add_line((1000, 2000), (1900, 2000))
    arq = tmp_path / "planta.dxf"
    doc.saveas(arq)
    return arq


def test_dxf_em_milimetros_vira_metros(tmp_path, projeto):
    f = fundos.importar_dxf(projeto, dxf_em_mm(tmp_path), projeto.pavimentos[0].id)
    assert f.unidade == "mm" and f.escala == pytest.approx(0.001)
    segs = fundos.segmentos(projeto, f)
    xs = [q[0] for s in segs for q in s]
    ys = [q[1] for s in segs for q in s]
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((0, 8, 0, 10))


def test_calibrar_iguala_a_distancia_real_e_mantem_o_primeiro_ponto(tmp_path, projeto):
    f = fundos.importar_dxf(projeto, dxf_em_mm(tmp_path), projeto.pavimentos[0].id, "cm")
    antes = fundos.segmentos(projeto, f)
    a, b = antes[0]                       # 8000 un. lidas como cm = 80 m
    fundos.calibrar(projeto, f.id, a, b, 8.0)
    na, nb = fundos.segmentos(projeto, f)[0]
    assert na == pytest.approx(a) and nb[0] - na[0] == pytest.approx(8.0)


def test_fundo_travado_recusa_calibracao(tmp_path, projeto):
    f = fundos.importar_dxf(projeto, dxf_em_mm(tmp_path), projeto.pavimentos[0].id)
    f.travado = True
    with pytest.raises(op.ErroOperacao):
        fundos.calibrar(projeto, f.id, (0, 0), (1, 0), 2.0)


def test_imagem_com_largura_estimada(tmp_path, projeto):
    arq = tmp_path / "planta.png"
    Image.new("RGB", (800, 400), "white").save(arq)
    f = fundos.importar_imagem(projeto, arq, projeto.pavimentos[0].id, 16.0)
    assert (f.largura_px, f.altura_px) == (800, 400) and f.escala == pytest.approx(0.02)
    cantos = fundos.cantos(f)
    assert cantos[2] == pytest.approx((16.0, 8.0))


@pytest.mark.parametrize("nome,conteudo", [("a.dxf", b"lixo"), ("a.png", b"lixo"), ("a.pdf", b"%PDF-1.4")])
def test_fundo_ilegivel_nao_altera_o_projeto(tmp_path, projeto, nome, conteudo):
    arq = tmp_path / nome
    arq.write_bytes(conteudo)
    antes = projeto.para_dict()
    with pytest.raises(fundos.ErroFundo):
        fundos.importar(projeto, arq, projeto.pavimentos[0].id)
    assert projeto.para_dict() == antes and not projeto.recursos


def test_limite_de_segmentos(tmp_path, projeto, monkeypatch):
    monkeypatch.setattr(fundos, "MAX_SEGMENTOS", 3)
    with pytest.raises(fundos.ErroFundo, match="segmentos"):
        fundos.importar_dxf(projeto, dxf_em_mm(tmp_path), projeto.pavimentos[0].id)


# linha de comando --------------------------------------------------------------
@pytest.mark.parametrize("texto,anterior,esperado", [
    ("2,5;3", None, (2.5, 3.0)), ("2.5 ; -1", None, (2.5, -1.0)),
    ("@1;0", (2, 2), (3.0, 2.0)), ("@3<90", (1, 1), (1.0, 4.0)),
])
def test_coordenadas(texto, anterior, esperado):
    assert comandos.interpretar_ponto(texto, anterior) == pytest.approx(esperado)


@pytest.mark.parametrize("texto,anterior", [
    ("2,5;", None), ("abc", None), ("@1<", (0, 0)), ("@1;0", None), ("1;2;3", None), ("", None),
    ("nan;1", None), ("1e999;0", None),
])
def test_coordenadas_ruins(texto, anterior):
    with pytest.raises(comandos.ErroComando):
        comandos.interpretar_ponto(texto, anterior)


def test_nomes_e_atalhos():
    for texto, nome in [("parede", "parede"), ("PA", "parede"), (" porta ", "porta"), ("m", "mover"),
                        ("co", "copiar"), ("gi", "girar"), ("e", "apagar"), ("u", "desfazer"),
                        ("rf", "refazer"), ("ca", "calibrar"), ("z", "enquadrar")]:
        assert comandos.resolver(texto) == nome
    with pytest.raises(comandos.ErroComando):
        comandos.resolver("voar")


def test_formato_4_guarda_curva_e_circuito_e_abre_o_3(tmp_path, projeto):
    from eletricabim.modelo.projeto import Elemento, Eletroduto
    pav = projeto.pavimentos[0].id
    projeto.elementos += [Elemento(i, "luz_teto", pav, x, 1.0) for i, x in (("e1", 1.0), ("e2", 3.0))]
    projeto.eletrodutos.append(Eletroduto("d9", pav, "e1", "e2", circuito="C1", curva=[[0.3, 0.2], [0.7, 0.2]],
                                          via="parede", tipo="circuito"))
    arq = tmp_path / "a.ebim"
    ebim.salvar(projeto, arq)
    lido = ebim.abrir(arq)
    assert lido.eletrodutos[0] == projeto.eletrodutos[0] and ebim.VERSAO == 12 and lido.formato_origem == 12
    with zipfile.ZipFile(arq) as z:
        corpo = json.loads(z.read("projeto.json"))
    corpo["versao"] = 3
    for d in corpo["projeto"]["eletrodutos"]:
        for k in ("circuito", "curva", "via", "tipo"):
            del d[k]
    velho = tmp_path / "v3.ebim"
    with zipfile.ZipFile(velho, "w") as z:
        z.writestr("projeto.json", json.dumps(corpo))
    lido = ebim.abrir(velho)
    assert lido.eletrodutos[0].curva is None and lido.eletrodutos[0].circuito == "" and lido.formato_origem == 3
    assert "formato_origem" not in lido.para_dict()
