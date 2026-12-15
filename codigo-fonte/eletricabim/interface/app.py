# SPDX-License-Identifier: GPL-3.0-or-later
"""Entrada do programa. ``--autoteste <saida>`` exercita o pacote instalado e grava o resultado."""
from __future__ import annotations

import sys
import tempfile
import traceback
from pathlib import Path


def autoteste(app, saida: Path) -> int:
    """Cria, desenha, importa DXF, salva, reabre, pinta a janela e confere. Código 0 só se tudo passar."""
    linhas, janela = [], None
    try:
        import ezdxf
        from PIL import Image

        from .janela import JanelaPrincipal
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            janela = JanelaPrincipal(pasta_dados=tmp / "dados", pasta_local=tmp / "local")
            janela.confirmar_descarte = lambda: True
            from .. import __version__
            linhas.append(f"versão: {__version__}")
            linhas.append("abas: " + ", ".join(janela.faixa.abas()))
            janela.resize(1300, 800)
            janela.show()
            app.processEvents()
            for texto in ("parede", "0;0", "@8;0", "@0;10", "@-8;0", "0;0", "esc"):
                janela.linha.setText(texto)
                janela.linha.returnPressed.emit()
            janela.lancar("interruptor")
            janela.vista.ferramenta.ponto((1.0, 0.3))
            janela.executar_comando("selecionar")
            p = janela.doc.projeto
            assert len(p.paredes) == 4 and p.elementos[0].parede, "desenho"
            linhas.append(f"catálogo: {len(janela.catalogo.elementos)} elementos")
            dxf = ezdxf.new("R2010")
            dxf.header["$INSUNITS"] = 4
            dxf.modelspace().add_line((0, 0), (8000, 0))
            dxf.saveas(tmp / "p.dxf")
            Image.new("RGB", (80, 60), "white").save(tmp / "p.png")
            assert janela.importar_fundo(tmp / "p.dxf") and janela.importar_fundo(tmp / "p.png", largura_m=8.0)
            linhas.append("DXF e imagem: ok")
            for tipo, ponto in (("luz_teto", (2.0, 5.0)), ("tomada", (5.0, 9.8)), ("quadro", (0.2, 7.0))):
                janela.lancar(tipo)
                janela.vista.ferramenta.ponto(ponto)
            janela.executar_comando("selecionar")
            janela.mostrar_circuitos()
            janela.circuitos.auto()
            janela.circuitos.testar_todos()
            app.processEvents()
            texto = janela.circuitos.saida.toPlainText()
            assert janela.circuitos.isVisible() and janela.circuitos.tabela.rowCount() == 2, "painel de circuitos"
            assert "NÃO VERIFICADA" in texto and janela.circuitos.resultado.quadros, "teste de circuitos"
            pj = janela.doc.projeto
            luz = next(e for e in pj.elementos if e.tipo == "luz_teto")
            chave = next(e for e in pj.elementos if e.tipo == "interruptor")
            janela.vista.selecionar([luz.id, chave.id])
            janela.executar_comando("comando")
            janela.executar_comando("lancareletrodutos")
            dutos = len(janela.doc.projeto.eletrodutos)
            assert dutos >= 3 and len(janela.doc.projeto.comandos) == 1, "eletrodutos"
            assert all(d.curva and d.circuito for d in janela.doc.projeto.eletrodutos), "curva e circuito"
            saidas = [d.circuito for d in janela.doc.projeto.eletrodutos
                      for x in janela.doc.projeto.elementos if x.tipo == "quadro" and x.id in (d.origem, d.destino)]
            assert len(saidas) == len(set(saidas)) == 2, "uma saída do quadro por circuito"
            janela.circuitos.testar_todos()
            texto = janela.circuitos.saida.toPlainText()
            assert texto.count("continuidade ok") == 2, "continuidade: " + texto
            janela.mostrar_cabos()
            janela.mostrar_avisos()
            app.processEvents()
            funcoes = {l.funcao for l in janela.cabos.relacao.trechos}
            assert {"fase", "neutro", "PE", "retorno"} <= funcoes, "relação de cabos"
            assert janela.avisos.lista.count() == len(janela.avisos.avisos) > 0, "avisos"
            janela.perguntar_arquivo_csv = lambda: str(tmp / "cabos.csv")
            janela.cabos.exportar()
            assert "TOTAIS" in (tmp / "cabos.csv").read_text(encoding="utf-8-sig"), "csv"
            linhas.append(f"eletrodutos: {dutos} lançados; continuidade, fiação, avisos e CSV de cabos: ok")
            janela.mostrar_materiais()
            app.processEvents()
            pecas = {i.peca for i in janela.materiais.lista.itens}
            assert {"caixa:octogonal", "eletroduto:20"} <= pecas, "lista de materiais"
            assert any(i.startswith("disjuntor:") for i in pecas) and any(i.startswith("cabo:") for i in pecas)
            janela.perguntar_salvar = lambda *a: str(tmp / "materiais.xlsx")
            janela.materiais.exportar("xlsx")
            import openpyxl
            assert openpyxl.load_workbook(tmp / "materiais.xlsx").sheetnames[0] == "Materiais", "xlsx"
            linhas.append(f"materiais: {len(janela.materiais.lista.itens)} linhas e XLSX: ok")
            from ..modelo import geometria as geo
            from ..modelo import vistas
            from ..modelo import paredes as ed_paredes
            pj = janela.doc.projeto
            primeira, antes = pj.paredes[0], len(pj.paredes)
            area = sum(s.area for s in geo.ambientes(pj.paredes_do(pj.pavimento_ativo), []))
            meio = ((primeira.x1 + primeira.x2) / 2, (primeira.y1 + primeira.y2) / 2)
            partes = []
            janela.doc.executar("dividir", lambda x: partes.extend(
                ed_paredes.dividir(x, janela.catalogo, primeira.id, meio)))
            assert len(janela.doc.projeto.paredes) == antes + 1, "dividir"
            agora = sum(s.area for s in geo.ambientes(janela.doc.projeto.paredes_do(pj.pavimento_ativo), []))
            assert abs(agora - area) < 0.01, "área depois de dividir"
            janela.doc.executar("unir", lambda x: ed_paredes.unir(
                x, janela.catalogo, partes[0], meio, partes[1], meio))
            assert len(janela.doc.projeto.paredes) == antes, "unir"
            janela.vista.selecionar([primeira.id])
            app.processEvents()
            assert janela.vista.cotas(), "cotas temporárias"
            janela.vista.selecionar([])
            linhas.append("arquitetura: dividir, unir, área e cotas: ok")
            from ..modelo import esquadrias
            from ..modelo import operacoes as ops
            feita = []
            janela.doc.executar("porta", lambda x: feita.append(ops.nova_abertura(
                x, primeira.id, "porta", 5.0, 1.6, 2.1, 0.0, modelo="2_folhas").id))
            janela.vista.selecionar(feita)
            app.processEvents()
            assert [n for n, _ in janela.vista.setas()] == ["lado"], "setas"
            qual = next(i for i, c in enumerate(janela.vista.cotas()) if c.tipo == "antes")
            assert janela.vista.editar_cota(qual, "3,50"), "cota da porta"
            janela.vista.inverter("lado")
            porta = janela.doc.projeto.abertura(feita[0])
            assert porta.lado == -1 and esquadrias.modelo_de(porta).id == "2_folhas", "porta"
            janela.vista.selecionar([])
            linhas.append("esquadrias: modelo, distância e inversão: ok")
            janela.paletas.busca.setText("chuveiro")
            app.processEvents()
            achados = janela.paletas.itens_visiveis()
            assert len(achados) == 1, "busca na paleta"
            janela.paletas.clicar(achados[0])
            janela.vista.ferramenta.ponto((7.8, 5.0))
            janela.executar_comando("selecionar")
            ultimo = janela.doc.projeto.elementos[-1]
            assert ultimo.tipo == "ponto_forca" and ultimo.params["potencia"] == 5500, "item da paleta"
            janela.doc.desfazer()
            janela.paletas.busca.clear()
            linhas.append(f"paleta: busca e item pronto: ok ({len(janela.paleta.grupos('Tomadas'))} grupos)")
            janela.pranchas.nova()
            janela.pranchas.nova_janela()
            app.processEvents()
            assert not janela.vista_prancha.grab().isNull(), "prancha na tela"
            janela.perguntar_salvar = lambda *a: str(tmp / "prancha.pdf")
            janela.perguntar_confirmacao = lambda *a: True
            assert janela.pranchas.exportar("atual"), "exportar PDF"
            conteudo = (tmp / "prancha.pdf").read_bytes()
            assert conteudo[:4] == b"%PDF" and len(conteudo) > 1000, "arquivo PDF"
            janela.pranchas.voltar_a_planta()
            linhas.append("pranchas: janela em escala e PDF: ok")
            iso = janela.vistas.nova_isometrica()
            app.processEvents()
            assert janela.tela == "vista" and not janela.vista_desenho.grab().isNull(), "isométrico na tela"
            assert janela.vistas.colocar("nova", iso), "colocar na prancha"
            janela.perguntar_salvar = lambda *a: str(tmp / "iso.pdf")
            assert janela.pranchas.exportar("atual"), "exportar o isométrico"
            conteudo = (tmp / "iso.pdf").read_bytes()
            assert conteudo[:4] == b"%PDF" and len(conteudo) > 1000, "PDF do isométrico"
            janela.pranchas.voltar_a_planta()
            linhas.append("vistas: isométrico em prancha e PDF: ok")
            janela.vistas.nova_perspectiva()
            app.processEvents()
            assert janela.tela == "vista" and not janela.vista_desenho.grab().isNull(), "perspectiva na tela"
            janela.pranchas.voltar_a_planta()
            janela.perguntar_unidade, janela.perguntar_numero = lambda: "", lambda _t, _r, padrao, casas=2: padrao
            falhas, mostrar = [], janela.mostrar_erro
            janela.mostrar_erro = falhas.append
            original = janela.doc.projeto.para_dict()
            for ext in ("ifc", "igz", "pdf", "svg", "dxf"):             # o leitor de cada um tem de estar no pacote
                assert janela.troca.exportar(tmp / f"troca.{ext}"), f"exportar {ext}: {falhas}"
                assert janela.troca.importar(tmp / f"troca.{ext}"), f"importar {ext}: {falhas}"
                janela.a_desfazer.trigger()
            assert janela.doc.projeto.para_dict() == original, "desfazer a importação"
            janela.a_desfazer.trigger()                                  # a perspectiva
            janela.mostrar_erro = mostrar
            janela.assistente.atualizar()
            assert "paredes" in janela.assistente.feitos, "assistente"
            linhas.append("perspectiva, importação, exportação e assistente: ok")
            do_pavimento = janela.doc.projeto.paredes_do(janela.doc.projeto.pavimento_ativo)
            maior = max(geo.ambientes(do_pavimento, []), key=lambda s: s.area)
            feitas = janela.vistas.elevacoes_do_ambiente(maior.centro)
            app.processEvents()
            assert len(feitas) >= 4 and janela.tela == "vista" and not janela.vista_desenho.grab().isNull(), "elevações"
            assert janela.vistas.colocar("nova", feitas[0]), "elevação na prancha"
            janela.perguntar_salvar = lambda *a: str(tmp / "elevacao.pdf")
            assert janela.pranchas.exportar("atual"), "exportar a elevação"
            conteudo = (tmp / "elevacao.pdf").read_bytes()
            assert conteudo[:4] == b"%PDF" and len(conteudo) > 1000, "PDF da elevação"
            janela.pranchas.voltar_a_planta()
            linhas.append("elevações: ambiente, prancha e PDF: ok")
            for comando_ in ("pilar", "sapata"):
                janela.executar_comando(comando_)
                janela.vista.ferramenta.ponto((1.0, 1.0))
                janela.executar_comando("selecionar")
            pj = janela.doc.projeto
            janela.executar_comando("viga")
            for ponto in ((1.0, 1.0), (3.0, 1.0)):
                janela.vista.ferramenta.ponto(ponto)
            janela.executar_comando("lajecomodo")
            janela.vista.ferramenta.ponto(maior.centro)
            janela.executar_comando("selecionar")
            assert [x.nome for x in (*pj.pilares, *pj.sapatas, *pj.vigas, *pj.lajes)] == ["P1", "S1", "V1", "L1"],                 "pilar, sapata, viga e laje"
            de_fundacoes = janela.vistas.nova_planta()
            assert janela.aplicar("fundações", lambda x: vistas.alterar(x, de_fundacoes, disciplina="fundacoes"))
            assert janela.vistas.colocar("nova", de_fundacoes), "fundações na prancha"
            janela.perguntar_salvar = lambda *a: str(tmp / "fundacoes.pdf")
            assert janela.pranchas.exportar("atual"), "exportar as fundações"
            conteudo = (tmp / "fundacoes.pdf").read_bytes()
            assert conteudo[:4] == b"%PDF" and len(conteudo) > 1000, "PDF das fundações"
            janela.pranchas.voltar_a_planta()
            linhas.append("estrutura: pilar, sapata, viga, laje, prancha de fundações e PDF: ok")
            de_fora = janela.vistas.fachadas()
            janela.pranchas.voltar_a_planta()
            xs, ys = zip(*(q for w in do_pavimento for q in ((w.x1, w.y1), (w.x2, w.y2))))
            do_corte = janela.vistas.corte((maior.centro[0], min(ys) - 1.0), (maior.centro[0], max(ys) + 1.0),
                                           (min(xs) - 1.0, maior.centro[1]))
            assert len(de_fora) == 4 and do_corte, "fachadas e corte"
            for ident in (de_fora[0], do_corte):
                janela.vistas.abrir(ident)
                app.processEvents()
                assert janela.tela == "vista" and not janela.vista_desenho.grab().isNull(), "fachada ou corte na tela"
                assert janela.vistas.colocar("nova", ident), "fachada ou corte na prancha"
                janela.perguntar_salvar = lambda *a: str(tmp / f"{ident}.pdf")
                assert janela.pranchas.exportar("atual"), "exportar fachada ou corte"
                assert (tmp / f"{ident}.pdf").read_bytes()[:4] == b"%PDF", "PDF de fachada ou corte"
                janela.pranchas.voltar_a_planta()
            linhas.append("fachadas e corte: prancha e PDF: ok")
            arq = tmp / "casa.ebim"
            assert janela.salvar_em(arq) and janela.abrir_arquivo(arq), "salvar e reabrir"
            assert len(janela.doc.projeto.paredes) == 4 and len(janela.doc.projeto.fundos) == 2
            pj = janela.doc.projeto
            assert (len(pj.pilares), len(pj.sapatas), len(pj.vigas), len(pj.lajes)) == (1, 1, 1, 1), "estrutura reaberta"
            assert (len(pj.pranchas), len(pj.janelas), len(pj.vistas)) == (6, 6, 8 + len(feitas)), \
                "pranchas e vistas reabertas"
            linhas.append("salvar e reabrir: ok")
            assert len(janela.doc.projeto.circuitos) == 2 and janela.circuitos.tabela.rowCount() == 2
            assert len(janela.doc.projeto.eletrodutos) == dutos and janela.doc.projeto.comandos, "dutos reabertos"
            linhas.append("circuitos: 2 criados, calculados, testados e reabertos")
            app.processEvents()
            img = janela.grab()
            assert not img.isNull() and img.width() > 600, "pintura"
            linhas.append(f"janela: {img.width()}x{img.height()}")
            janela.fechar_sessao()
        linhas.append("OK")
        codigo = 0
    except BaseException:                                     # noqa: BLE001 - o relatório precisa de tudo
        linhas.append(traceback.format_exc())
        codigo = 1
    saida.write_text("\n".join(linhas), encoding="utf-8")
    if janela is not None:
        import shiboken6
        shiboken6.delete(janela)                              # destrói antes de o Qt encerrar
    return codigo


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    from PySide6.QtWidgets import QApplication
    app = QApplication(argv[:1])
    app.setApplicationName("EletricaBIM")
    app.setStyle("Fusion")
    if len(argv) > 2 and argv[1] == "--autoteste":
        return autoteste(app, Path(argv[2]))

    QLocale.setDefault(QLocale(QLocale.Portuguese, QLocale.Brazil))
    tradutor = QTranslator(app)                               # botões padrão do Qt em português
    if tradutor.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(tradutor)

    from .janela import JanelaPrincipal
    janela = JanelaPrincipal()

    def excecao(tipo, valor, tb):                             # erro inesperado: avisa e guarda cópia
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        try:
            (janela.pasta_local / "erros.log").open("a", encoding="utf-8").write(texto + "\n")
            janela.salvar_recuperacao()
        finally:
            janela.mostrar_erro(f"Erro inesperado: {valor}\n\nO detalhe foi gravado em "
                                f"{janela.pasta_local / 'erros.log'}")
    sys.excepthook = excecao

    janela.show()
    app.processEvents()
    janela.vista.enquadrar()
    for aviso in janela.avisos_iniciais:
        janela.mostrar_erro(aviso)
    abrir = next((a for a in argv[1:] if Path(a).is_file()), None)
    if abrir:
        janela.troca.importar(abrir)                          # .ebim ou qualquer formato que se importe
    else:
        janela.oferecer_recuperacao()
    janela.doca_assistente.setVisible(janela.config.value("assistente", "1") != "0")
    janela.troca.acompanhar(True)
    codigo = app.exec()
    import shiboken6
    shiboken6.delete(janela)
    return codigo
