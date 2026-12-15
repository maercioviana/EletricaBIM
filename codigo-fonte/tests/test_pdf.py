# SPDX-License-Identifier: GPL-3.0-or-later
"""PDF das pranchas: medida da página, texto legível, linhas na medida, contornos e falhas de gravação."""
import msvcrt

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtPdf import QPdfDocument

from eletricabim.arquivos import pdf
from eletricabim.desenho import folha as fl
from eletricabim.desenho import pintor_qt
from eletricabim.desenho.primitivas import Area, Figura, Folha, Grupo, Linha, Texto
from eletricabim.modelo import carimbo as mc
from eletricabim.modelo import pranchas as pr
from obra import Obra
from test_carimbo import png

PX_MM = 4.0


def abrir(caminho):
    doc = QPdfDocument(None)
    doc.load(str(caminho))
    assert doc.pageCount() > 0, "PDF ilegível"
    return doc


def imagem(doc, pagina, largura_mm, altura_mm):
    bruta = doc.render(pagina, QSize(round(largura_mm * PX_MM), round(altura_mm * PX_MM)))
    img = QImage(bruta.size(), QImage.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.drawImage(0, 0, bruta)
    p.end()
    return img


def escuro(img, x_mm, y_mm):
    return QColor(img.pixel(int(x_mm * PX_MM), int(y_mm * PX_MM))).lightness() < 160


def escuros_na_linha(img, y_mm):
    y = int(y_mm * PX_MM)
    return [x / PX_MM for x in range(img.width()) if QColor(img.pixel(x, y)).lightness() < 160]


@pytest.mark.parametrize("formato, paisagem, extra", [
    ("A0", True, {}), ("A4", False, {}), ("A4", True, {}), (pr.PERSONALIZADO, True, {"largura": 700.0, "altura": 500.0}),
])
def test_pagina_na_medida_exata(qapp, projeto, catalogo, tmp_path, formato, paisagem, extra):
    prancha = pr.nova_prancha(projeto)
    pr.alterar(projeto, prancha.id, formato=formato, paisagem=paisagem, **extra)
    folha = fl.compor(projeto, catalogo, prancha.id, pintor_qt.medir)
    pdf.exportar([folha], projeto.recursos, tmp_path / "a.pdf")
    tam = abrir(tmp_path / "a.pdf").pagePointSize(0)
    w, h = pr.tamanho(prancha)
    assert tam.width() == pytest.approx(w * 72 / 25.4, abs=0.5)
    assert tam.height() == pytest.approx(h * 72 / 25.4, abs=0.5)


def test_varias_folhas_de_tamanhos_diferentes_e_texto_legivel(qapp, projeto, catalogo, tmp_path):
    mc.definir(projeto, "obra", "Construção da praça São João é aqui")
    ids = [pr.nova_prancha(projeto, f, o).id for f, o in (("A3", True), ("A4", False), ("A1", True))]
    folhas = [fl.compor(projeto, catalogo, i, pintor_qt.medir) for i in ids]
    pdf.exportar(folhas, projeto.recursos, tmp_path / "a.pdf")
    doc = abrir(tmp_path / "a.pdf")
    assert doc.pageCount() == 3
    for k, (w, h) in enumerate(((420, 297), (210, 297), (841, 594))):
        assert doc.pagePointSize(k).width() == pytest.approx(w * 72 / 25.4, abs=0.5), k
        assert doc.pagePointSize(k).height() == pytest.approx(h * 72 / 25.4, abs=0.5), k
        texto = doc.getAllText(k).text()
        assert fl.AVISO_PREVIA in texto and "ENDEREÇO" in texto and "Construção da praça São João é aqui" in texto
        assert f"0{k + 1}/03" in texto


def test_parede_de_3_m_em_1_50_mede_60_mm_no_pdf(qapp, projeto, catalogo, tmp_path):
    Obra(projeto, catalogo).paredes(((0, 0), (3, 0)))
    prancha = pr.nova_prancha(projeto)
    pr.alterar(projeto, prancha.id, com_carimbo=False, moldura=False)
    pr.janela_de_planta(projeto, prancha.id, projeto.pavimentos[0].id, "arquitetura", (50, 50, 120, 60))
    pr.alterar_janela(projeto, projeto.janelas[0].id, escala=50, automatica=False, mostrar_titulo=False)
    pdf.exportar([fl.compor(projeto, catalogo, prancha.id, pintor_qt.medir)], projeto.recursos, tmp_path / "a.pdf")
    img = imagem(abrir(tmp_path / "a.pdf"), 0, 420, 297)
    # a linha do meio da parede passa por dentro do preenchimento; as faces ficam a 1,5 mm do eixo
    xs = escuros_na_linha(img, 80 - 1.5)
    assert max(xs) - min(xs) == pytest.approx(60.0, abs=0.6) and min(xs) == pytest.approx(80.0, abs=0.6)


def test_contorno_da_janela_nao_sai_salvo_se_pedido(qapp, projeto, catalogo, tmp_path):
    Obra(projeto, catalogo).paredes(((0, 0), (1, 0)))
    prancha = pr.nova_prancha(projeto)
    j = pr.janela_de_planta(projeto, prancha.id, projeto.pavimentos[0].id, "arquitetura", (50, 50, 120, 60))
    pr.alterar_janela(projeto, j.id, mostrar_titulo=False)
    for contorno in (False, True):
        pr.alterar_janela(projeto, j.id, contorno=contorno)
        pdf.exportar([fl.compor(projeto, catalogo, prancha.id, pintor_qt.medir)], projeto.recursos, tmp_path / "a.pdf")
        img = imagem(abrir(tmp_path / "a.pdf"), 0, 420, 297)
        bordas = [(100, 50), (100, 110), (50, 80), (170, 80)]
        achados = [any(escuro(img, x + dx, y + dy) for dx in (-0.25, 0, 0.25) for dy in (-0.25, 0, 0.25))
                   for x, y in bordas]
        assert achados == [contorno] * 4


def test_recorte_texto_na_medida_e_imagem(qapp, tmp_path):
    folha = Folha(100, 100, [
        Grupo((10, 10, 30, 20), [Linha([(0, 20), (100, 20)], 1.0)]),
        Texto(10, 40, 80, 14, "MMMMMMMMMM", 10.0),
        Figura("f.png", (0.25, 0, 0, 0.25, 20, 60), 80, 40),
    ])
    folha.so_tela.append(Linha([(0, 90), (100, 90)], 1.0))
    pdf.exportar([folha], {"f.png": png(80, 40)}, tmp_path / "a.pdf")
    img = imagem(abrir(tmp_path / "a.pdf"), 0, 100, 100)
    xs = escuros_na_linha(img, 20)
    assert min(xs) == pytest.approx(10, abs=0.4) and max(xs) == pytest.approx(40, abs=0.4)     # recortada
    assert escuros_na_linha(img, 90) == []                                                    # só de tela
    linhas = [y / PX_MM for y in range(int(38 * PX_MM), int(57 * PX_MM))
              if any(escuro(img, x / PX_MM, y / PX_MM) for x in range(int(10 * PX_MM), int(90 * PX_MM)))]
    assert 6.0 <= max(linhas) - min(linhas) <= 9.0                  # altura das maiúsculas de uma letra de 10 mm
    preto = escuros_na_linha(img, 65)
    assert min(preto) == pytest.approx(20, abs=0.4) and max(preto) == pytest.approx(40, abs=0.4)  # 80 px × 0,25


def test_medir_cresce_com_o_texto_e_a_altura(qapp):
    a, b = pintor_qt.medir("abc", 3.0, False), pintor_qt.medir("abcabc", 3.0, False)
    assert 0 < a < b and pintor_qt.medir("abc", 6.0, False) == pytest.approx(2 * a)
    assert pintor_qt.medir("abc", 3.0, True) >= a


def test_pintar_na_tela_inclui_os_contornos(qapp):
    folha = Folha(100, 100)
    folha.so_tela.append(Linha([(10, 50), (90, 50)], 1.0, tracejada=True))
    img = QImage(400, 400, QImage.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.scale(PX_MM, PX_MM)
    pintor_qt.pintar(p, folha, {}, tela=True)
    p.end()
    assert escuros_na_linha(img, 50)


def test_falhas_de_gravacao_nao_deixam_arquivo_pela_metade(qapp, tmp_path):
    folha = Folha(100, 100, [Linha([(0, 0), (50, 50)])])
    with pytest.raises(pdf.ErroPdf):
        pdf.exportar([], {}, tmp_path / "vazio.pdf")
    with pytest.raises(pdf.ErroPdf):
        pdf.exportar([folha], {}, tmp_path / "nao-existe" / "a.pdf")
    destino = tmp_path / "aberto.pdf"
    destino.write_bytes(b"antigo")
    with open(destino, "r+b") as f:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 6)
        try:
            with pytest.raises(pdf.ErroPdf):
                pdf.exportar([folha], {}, destino)
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 6)
    assert destino.read_bytes() == b"antigo" and sorted(x.name for x in tmp_path.iterdir()) == ["aberto.pdf"]


def test_recurso_ausente_ou_estragado_nao_derruba_a_exportacao(qapp, tmp_path):
    folha = Folha(100, 100, [Figura("nada.png", (1, 0, 0, 1, 0, 0), 10, 10), Figura("ruim.png", (1, 0, 0, 1, 0, 0), 10, 10)])
    with pytest.raises(pdf.ErroPdf, match="imagem"):
        pdf.exportar([folha], {"ruim.png": b"lixo"}, tmp_path / "a.pdf")
    assert not (tmp_path / "a.pdf").exists()
