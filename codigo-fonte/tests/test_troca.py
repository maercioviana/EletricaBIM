# SPDX-License-Identifier: GPL-3.0-or-later
"""Importar/Exportar, conversa com a suíte e assistente."""
import json
import shutil
import socketserver
import threading
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from test_interface import janela                                               # noqa: F401

from eletricabim.arquivos import dwg, ebim, formatos, modelo3d, receber, suite
from eletricabim.interface import assistente
from eletricabim.modelo.projeto import Projeto

EXEMPLO = Path(__file__).parents[1] / "exemplo" / "casa-exemplo.ebim"


@pytest.fixture
def j(janela, tmp_path, monkeypatch):                                          # noqa: F811
    copia = tmp_path / "casa.ebim"
    shutil.copyfile(EXEMPLO, copia)
    assert janela.abrir_arquivo(copia)
    janela.erros = []
    monkeypatch.setattr(janela, "mostrar_erro", janela.erros.append)
    monkeypatch.setattr(janela, "perguntar_unidade", lambda: "")
    monkeypatch.setattr(janela, "perguntar_numero", lambda _t, _r, padrao, casas=2: padrao)
    monkeypatch.setattr(janela, "perguntar_confirmacao", lambda *_: True)
    return janela


ASSINATURA = {".pdf": b"%PDF", ".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".glb": b"glTF", ".ifc": b"ISO-10303-21",
              ".xlsx": b"PK", ".ebim": b"PK", ".svg": b"<?xml", ".json": b"{"}


@pytest.mark.parametrize("ext", sorted({f.extensoes[0] for f in formatos.TODOS if f.exportar} - {".dwg"}))
def test_exporta_cada_formato(j, tmp_path, ext):
    antes = j.doc.projeto.para_dict()
    destino = tmp_path / f"saída{ext}"
    assert j.troca.exportar(destino), j.erros
    assert destino.stat().st_size > 100
    assert destino.read_bytes().startswith(ASSINATURA.get(ext, b""))
    assert j.doc.projeto.para_dict() == antes                                  # exportar não muda o projeto


def test_exporta_a_folha_que_esta_na_tela(j, tmp_path):
    j.vistas.nova_perspectiva()
    assert formatos.folha_da_tela(j).largura > 0
    assert j.troca.exportar(tmp_path / "vista.pdf"), j.erros


@pytest.mark.parametrize("ext", [".ifc", ".igz"])
def test_ida_e_volta_do_modelo(j, tmp_path, ext):
    arquivo, paredes = tmp_path / f"m{ext}", len(j.doc.projeto.paredes)
    assert j.troca.exportar(arquivo)
    j._trocar_documento(Projeto.novo(), None, modificado=False)
    assert j.troca.importar(arquivo), j.erros
    p = j.doc.projeto
    assert (len(p.paredes) == paredes) if ext == ".ifc" else (p.paredes or p.fundos)
    j.a_desfazer.trigger()
    assert not j.doc.projeto.paredes and not j.doc.projeto.fundos


@pytest.mark.parametrize("ext", [".dxf", ".pdf", ".svg", ".png", ".jpg"])
def test_o_desenho_exportado_volta_como_fundo(j, tmp_path, ext):
    n = len(j.doc.projeto.fundos)
    assert j.troca.exportar(tmp_path / f"d{ext}") and j.troca.importar(tmp_path / f"d{ext}"), j.erros
    assert len(j.doc.projeto.fundos) == n + 1


@pytest.mark.parametrize("ext", [".tif", ".webp", ".gif", ".bmp"])
def test_outras_imagens_entram_como_fundo(j, tmp_path, ext):
    Image.new("RGB", (60, 40), "white").save(tmp_path / f"i{ext}")
    assert j.troca.importar(tmp_path / f"i{ext}"), j.erros


def test_pdf_entra_na_escala(j, tmp_path):
    """Página de L mm a 1:50 vale L/1000 x 50 metros."""
    largura = formatos.folha_da_tela(j).largura
    j.troca.exportar(tmp_path / "d.pdf")
    j.troca.importar(tmp_path / "d.pdf")
    f = j.doc.projeto.fundos[-1]
    pixels = Image.open(__import__("io").BytesIO(j.doc.projeto.recursos[f.recurso])).width
    assert pixels * f.escala == pytest.approx(largura / 1000 * 50, rel=0.01)


def test_json_volta_inteiro_e_json_estranho_e_recusado(j, tmp_path):
    antes = {**j.doc.projeto.para_dict(), "fundos": []}
    j.troca.exportar(tmp_path / "p.json")
    assert j.troca.importar(tmp_path / "p.json"), j.erros
    assert {**j.doc.projeto.para_dict(), "fundos": []} == antes
    (tmp_path / "x.json").write_text('{"a": 1}')
    assert not j.troca.importar(tmp_path / "x.json") and j.erros


@pytest.mark.parametrize("ext", sorted({e for f in formatos.TODOS if f.importar for e in f.extensoes}))
def test_arquivo_estragado_avisa_e_nao_muda_nada(j, tmp_path, ext):
    antes = j.doc.projeto.para_dict()
    (tmp_path / f"ruim{ext}").write_bytes(b"isto nao e um arquivo valido")
    assert not j.troca.importar(tmp_path / f"ruim{ext}")
    assert j.erros and j.doc.projeto.para_dict() == antes


@pytest.mark.skipif(not dwg.grava(), reason="sem conversor de DWG")
def test_dwg_ida_e_volta(j, tmp_path):
    assert j.troca.exportar(tmp_path / "p.dwg"), j.erros
    assert (tmp_path / "p.dwg").read_bytes().startswith(b"AC10")
    n = len(j.doc.projeto.fundos)
    assert j.troca.importar(tmp_path / "p.dwg"), j.erros
    assert len(j.doc.projeto.fundos) == n + 1


# -- suíte --

@pytest.fixture
def ponte(tmp_path):
    """Faz o papel do ArchBIM com a ponte ligada: o mesmo protocolo, sem o programa."""
    pedidos = []

    class Pedido(socketserver.StreamRequestHandler):
        def handle(self):
            r = json.loads(self.rfile.readline())
            pedidos.append(r)
            if r["tool"] == "list_documents":
                saida = {"documents": [{"document_id": "d1", "instance_id": "i1", "name": "Casa.igz"}]}
            else:
                assert (r["instance_id"], r["document_id"]) == ("i1", "d1")
                compile(r["args"]["code"], "ponte", "exec")
                saida = {"stdout": "", "stderr": "", "error": None, "changed": True}
            self.wfile.write((json.dumps({"id": r["id"], "ok": True, "result": saida}) + "\n").encode())

    servidor = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Pedido)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    registro = tmp_path / "ponte"
    registro.mkdir()
    dados = {"protocol": 2, "instance_id": "i1", "host": "127.0.0.1", "port": servidor.server_address[1]}
    (registro / "1.json").write_text(json.dumps(dados))
    (registro / "2.json").write_text(json.dumps({**dados, "host": "10.0.0.9"}))      # só vale este computador
    (registro / "3.json").write_text("{quebrado")
    yield registro, pedidos
    servidor.shutdown()
    servidor.server_close()


def test_conversa_direta(j, tmp_path, ponte):
    registro, pedidos = ponte
    docs = suite.documentos("ArchBIM", registro)
    assert [d.nome for d in docs] == ["Casa.igz"]
    arquivo = suite.enviar_ao_vivo(j.doc.projeto, j.catalogo, docs[0], tmp_path)
    assert arquivo.is_file() and repr(str(arquivo)) in pedidos[-1]["args"]["code"]
    with pytest.raises(suite.ErroSuite, match="não gravou"):                         # o dublê não grava o modelo
        suite.receber_ao_vivo(docs[0], tmp_path)


def test_pasta_de_troca_separa_o_que_e_de_outro(tmp_path):
    for nome in ("casa-EletricaBIM.dxf", "casa-TubulacaoBIM.dxf", "casa-eletrica-ArchBIM.igz", "obra.ecalc", "nota.txt"):
        (tmp_path / nome).write_text("x")
    assert {f.name for f in suite.recebidos(tmp_path)} == {"casa-EletricaBIM.dxf", "obra.ecalc"}


def test_avisa_quando_chega_arquivo(j, tmp_path):
    pasta = tmp_path / "troca"
    pasta.mkdir()
    j.troca.acompanhar(True, pasta)
    (pasta / "casa.igz").write_text("x")
    j.troca._chegou(pasta)
    assert "(1)" in j.acoes["receber_troca"].text() and "casa.igz" in j.mensagem.text()
    j.troca.acompanhar(False)


def test_choques_do_clashbim_levam_ao_item(j, tmp_path):
    import ifcopenshell.guid
    d = j.doc.projeto.elementos[0]
    meu = ifcopenshell.guid.compress(modelo3d.guid(d.id).hex)
    clash = {"b_id": "viga", "point": [1, 2, 2.5], "depth": -0.04, "kind": "hard", "status": "new", "comment": ""}
    with zipfile.ZipFile(tmp_path / "c.clashbim", "w") as z:
        z.writestr("project.json", json.dumps({"results": {"T1": [{**clash, "a_id": meu}, {**clash, "a_id": "outro"}]}}))
    assert j.troca.importar(tmp_path / "c.clashbim"), j.erros
    assert len(j.choques.choques) == 1 and j.choques.tabela.item(0, 2).text() == "40"
    j.choques.ir_para(0)
    assert j.vista.selecao == {d.id} or list(j.vista.selecao) == [d.id]


@pytest.mark.parametrize("programa", list(suite.PROGRAMAS))
def test_menu_e_envio_de_cada_programa(j, tmp_path, programa):
    menu = j.troca.menu_do(programa)
    assert len(menu.actions()) >= 3
    menu.deleteLater()
    assert suite.gravar_envio(j.doc.projeto, j.catalogo, programa, tmp_path).stat().st_size > 100


# -- assistente --

def test_passos_em_ordem_e_com_comando_que_existe(j):
    vistos = set()
    for x in assistente.PASSOS:
        assert set(x.antes) <= vistos, x.id                                        # o antecessor vem sempre antes
        vistos.add(x.id)
        assert x.aba in j.faixa.abas()
        assert all(x.id in assistente.POR_ID[s].antes for s in assistente.depois_de(x.id))


def test_assistente_acompanha_o_projeto(j, qapp):
    a = j.assistente
    j._trocar_documento(Projeto.novo(), None, modificado=False)
    a.atualizar()
    assert a.atual == "arquivo" and not a.feitos
    j.abrir_arquivo(EXEMPLO)
    a.atualizar()
    assert {"arquivo", "paredes", "quadro", "luzes", "tomadas"} <= a.feitos
    a.ir_para("circuitos")
    assert "Posicionar o quadro" in a.antes.text() and "eletrodutos" in a.depois.text()
    a.ir_para("paredes")
    a.executar()
    assert type(j.vista.ferramenta).__name__ == "DesenharParede"


def test_assistente_liga_e_desliga(j, qapp):
    acao = j.doca_assistente.toggleViewAction()
    assert not j.doca_assistente.isVisible() and acao.text() == "Assistente"
    acao.trigger()
    qapp.processEvents()
    assert j.doca_assistente.isVisible() and j.doca_assistente.isFloating()
    acao.trigger()
    assert j.doca_assistente.isHidden()
