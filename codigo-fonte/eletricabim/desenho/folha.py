# SPDX-License-Identifier: GPL-3.0-or-later
"""Uma prancha inteira como primitivas em milímetros de papel (sem Qt): janelas de planta, carimbo, moldura e o
aviso de prévia. A tela e o PDF desenham o mesmo resultado."""
from __future__ import annotations

import math

from ..arquivos import fundos
from ..modelo import carimbo as mc
from ..modelo import pranchas as pr
from ..modelo import vistas
from ..modelo.projeto import JanelaPrancha
from . import carimbo as desenho_carimbo
from . import isometrica, ocultas, planta, tabela_folha
from . import vistas as desenho_vistas
from .primitivas import Area, Aviso, Figura, Folha, Grupo, Linha, Texto

AVISO_PREVIA = "PRÉVIA — parte elétrica incompleta. Não usar para obra."
# espessuras no papel, em mm (escolha do programa, não de norma)
FINA, MEDIA, GROSSA = 0.18, 0.25, 0.35
FOLGA_JANELA = 2.0                     # de cada lado, na escala automática
_CONTORNO_TELA = "#6b7280"
_CLARA = "#9ca3af"
_METROS_DA_BARRA = (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)


def para_papel(j, escala, centro, ponto) -> tuple:
    return (j.x + j.w / 2 + (ponto[0] - centro[0]) * 1000.0 / escala,
            j.y + j.h / 2 - (ponto[1] - centro[1]) * 1000.0 / escala)


def para_modelo(j, escala, centro, ponto) -> tuple:
    return (centro[0] + (ponto[0] - j.x - j.w / 2) * escala / 1000.0,
            centro[1] - (ponto[1] - j.y - j.h / 2) * escala / 1000.0)


# o aviso de cada motivo: (na janela de uma prancha, na aba da vista)
_SEM_BASE = {"Pavimento excluído": ("O pavimento da janela {} foi excluído.", "O pavimento desta vista foi excluído."),
             "Parede excluída": ("A parede da janela {} foi excluída.", "A parede desta vista foi excluída."),
             "Vista excluída": ("A vista da janela {} foi excluída.", "Esta vista foi excluída.")}


def extensao(p, cat, j, escala, interno=None):
    """(x0, y0, x1, y1) em metros do que a janela desenha, sem o fundo; None se não houver nada."""
    v = vistas.da_janela(p, j)
    if vistas.motivo_sem_base(p, v):
        return None
    # com detalhe «baixo» não se calcula a fiação; as paredes saem pelo eixo, então soma-se meia espessura
    tracos = desenho_vistas.cena_da_vista(p, cat, v, escala, "baixo", interno)
    xs, ys = [], []
    for t in tracos:
        if t.tipo == "texto":
            meia = len(t.texto) * t.altura * 0.3
            (x, y), = t.pontos
            xs += [x - meia, x + meia]
            ys += [y - t.altura / 2, y + t.altura / 2]
            continue
        xs += [x for x, _ in t.pontos]
        ys += [y for _, y in t.pontos]
        parede = p.parede(t.item) if t.extra.get("grossa") else None
        if parede:                                         # meia espessura para cada lado do eixo
            c = math.hypot(parede.x2 - parede.x1, parede.y2 - parede.y1) or 1.0
            nx = -(parede.y2 - parede.y1) / c * parede.espessura / 2
            ny = (parede.x2 - parede.x1) / c * parede.espessura / 2
            for x, y in t.pontos:
                xs += [x + nx, x - nx]
                ys += [y + ny, y - ny]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _cabe(j, escala, ext) -> bool:
    return ((ext[2] - ext[0]) * 1000.0 / escala <= j.w - 2 * FOLGA_JANELA + 1e-6
            and (ext[3] - ext[1]) * 1000.0 / escala <= j.h - 2 * FOLGA_JANELA + 1e-6)


def _medida(p, cat, j, escala, cache):
    """``extensao`` guardada por janela e escala: montar a planta é a parte cara."""
    if cache is None:
        return extensao(p, cat, j, escala)
    if (j.id, escala) not in cache:
        cache[(j.id, escala)] = extensao(p, cat, j, escala, cache)
    return cache[(j.id, escala)]


def escala_da_janela(p, cat, j, cache=None) -> int:
    """Automática: o menor denominador da lista em que o desenho inteiro cabe; se nenhum, o maior.

    Quanto maior o denominador, menor o desenho no papel (os símbolos têm tamanho fixo em mm), então a busca é
    por metades."""
    if not j.automatica:
        return j.escala
    baixo, alto = 0, len(pr.ESCALAS)
    while baixo < alto:
        meio = (baixo + alto) // 2
        ext = _medida(p, cat, j, pr.ESCALAS[meio], cache)
        if ext is None:
            return j.escala
        if _cabe(j, pr.ESCALAS[meio], ext):
            alto = meio
        else:
            baixo = meio + 1
    return pr.ESCALAS[min(baixo, len(pr.ESCALAS) - 1)]


def centro_da_janela(p, cat, j, escala, cache=None) -> tuple:
    if j.cx is not None:
        return j.cx, j.cy
    ext = _medida(p, cat, j, escala, cache)
    return ((ext[0] + ext[2]) / 2, (ext[1] + ext[3]) / 2) if ext else (0.0, 0.0)


def _ajustado(medir, texto, largura, altura, negrito=False) -> float:
    mede = medir(texto, altura, negrito)
    return altura if mede <= largura else max(altura * largura / mede, desenho_carimbo.ALTURA_MINIMA)


def _escrever(itens, avisos, medir, x, y, w, texto, altura, janela="", alinhamento="e", negrito=False):
    ajustada = _ajustado(medir, texto, w, altura, negrito)
    if medir(texto, ajustada, negrito) > w + 1e-6:
        avisos.append(Aviso("texto-nao-cabe", f"Não cabe na largura da janela: «{texto}».", janela))
    itens.append(Texto(x, y, w, altura * 1.4, texto, ajustada, alinhamento, negrito))


def _legenda_dos_condutores(folha, medir, j) -> None:
    """Uma linha sob o título: o traço de cada condutor, como na planta, e o que fica sem indicação."""
    x, meio = j.x + 1.5, j.y + j.h + 6.9
    for funcao, nome in planta.LEGENDA_TRACOS:
        linhas, _ = planta.tracos_dos_condutores([funcao], 1.0, 1.1)
        folha.itens += [Linha([(x - 1.5, meio), (x + 1.5, meio)], MEDIA)]
        folha.itens += [Linha([(x + a, meio - b) for a, b in linha], MEDIA) for linha in linhas]
        largura = medir(nome, 1.8, False) + 1.0
        folha.itens.append(Texto(x + 2.2, meio - 1.3, largura, 2.5, nome, 1.8))
        x += largura + 6.0
    _escrever(folha.itens, folha.avisos, medir, x - 1.0, meio - 1.3, max(j.x + j.w - x + 1.0, 30.0),
              planta.LEGENDA_OMITIDOS, 1.8, j.id)


def _fundos_da_janela(p, j, v, escala, centro, camadas) -> list:
    out = []
    for f in p.fundos:
        if f.pav != v.pav or f.camada not in camadas:
            continue

        def papel(ponto):
            return para_papel(j, escala, centro, ponto)
        if f.tipo == "imagem":
            o = papel(fundos.transformar(f, (0, f.altura_px)))             # canto de cima, à esquerda
            direita = papel(fundos.transformar(f, (f.largura_px, f.altura_px)))
            baixo = papel(fundos.transformar(f, (0, 0)))
            lp, ap = max(f.largura_px, 1), max(f.altura_px, 1)
            out.append(Figura(f.recurso, ((direita[0] - o[0]) / lp, (direita[1] - o[1]) / lp,
                                          (baixo[0] - o[0]) / ap, (baixo[1] - o[1]) / ap, o[0], o[1]),
                              f.largura_px, f.altura_px, f.opacidade))
        else:
            cor = p.camada(f.camada).cor if p.camada(f.camada) else "#9ca3af"
            out += [Linha([papel(a), papel(b)], FINA, cor) for a, b in fundos.segmentos(p, f)]
    return out


def _desenho(p, cat, j, v, escala, centro, medir, cache=None):
    """(itens do desenho, há notação de condutores)."""
    camadas = vistas.camadas(p, v)
    com_fundo = v.fundo and v.tipo == "planta"            # o fundo é um desenho em planta
    itens = _fundos_da_janela(p, j, v, escala, centro, camadas) if com_fundo else []
    cores = {c.nome: c.cor for c in p.camadas}
    notacao = False
    tracos = desenho_vistas.cena_da_vista(p, cat, v, escala, None, cache)
    for t in sorted(tracos, key=lambda t: t.tipo == "texto"):                 # textos por último
        if t.extra.get("so_selecao") or t.preencher == "ambiente":
            continue
        cor = _CLARA if t.extra.get("clara") else cores.get(t.camada, "#374151")
        espessura = t.extra.get("largura")
        qs = [para_papel(j, escala, centro, q) for q in t.pontos]
        if t.tipo == "texto":
            notacao = notacao or bool(t.extra.get("fiacao"))
            altura = t.altura * 1000.0 / escala
            largura = medir(t.texto, altura, False) + 1.0
            (x, y), = qs
            itens.append(Texto(x - largura / 2, y - altura * 0.7, largura, altura * 1.4, t.texto, altura, "c",
                               cor=cor))
        elif t.tipo == "linha":
            itens.append(Linha(qs, espessura or (GROSSA * 1.4 if t.extra.get("grossa") else MEDIA), cor,
                               bool(t.extra.get("tracejada"))))
        elif t.preencher == "tampa":
            furos = [[para_papel(j, escala, centro, q) for q in furo] for furo in t.extra.get("furos", [])]
            itens.append(Area([qs, *furos], "#d6d9de", None))
        elif t.preencher == "parede":
            furos = [[para_papel(j, escala, centro, q) for q in furo] for furo in t.extra.get("furos", [])]
            itens.append(Area([qs, *furos], "#d6d9de", cor, GROSSA))
        elif t.preencher == "camada":
            itens.append(Area([qs], cor, cor, MEDIA))
        else:
            itens.append(Linha(qs, espessura or MEDIA, cor, bool(t.extra.get("tracejada")), True))
    return itens, notacao


def _caixa_do_texto(t, medir) -> tuple:
    """Onde as letras caem (x0, y0, x1, y1), pela largura medida e o alinhamento."""
    largura = medir(t.texto, t.altura, t.negrito)
    x = t.x if t.alinhamento == "e" else t.x + t.w - largura if t.alinhamento == "d" else t.x + (t.w - largura) / 2
    return x, t.y, x + largura, t.y + t.h


def _rotulos_inteiros(j, itens, medir) -> tuple:
    """(o que se recorta no contorno, rótulos desenhados por fora do recorte). Um rótulo que o contorno cortaria sai
    inteiro se o centro dele está na janela; se não está, não sai."""
    recortados, soltos = [], []
    for item in itens:
        if not isinstance(item, Texto):
            recortados.append(item)
            continue
        x0, y0, x1, y1 = _caixa_do_texto(item, medir)
        if x0 >= j.x - 0.01 and y0 >= j.y - 0.01 and x1 <= j.x + j.w + 0.01 and y1 <= j.y + j.h + 0.01:
            recortados.append(item)
        elif j.x <= (x0 + x1) / 2 <= j.x + j.w and j.y <= (y0 + y1) / 2 <= j.y + j.h:
            soltos.append(item)
    return recortados, soltos


def _limites(itens, medir) -> tuple:
    xs, ys = [], []
    for i in itens:
        if isinstance(i, Texto):
            x0, y0, x1, y1 = _caixa_do_texto(i, medir)
            xs += [x0, x1]
            ys += [y0, y1]
        elif isinstance(i, (Linha, Area)):
            for x, y in (i.pontos if isinstance(i, Linha) else [q for anel in i.aneis for q in anel]):
                xs.append(x)
                ys.append(y)
        elif isinstance(i, Figura):
            a, b, c, d, e, f = i.matriz
            for px, py in ((0, 0), (i.largura_px, 0), (0, i.altura_px), (i.largura_px, i.altura_px)):
                xs.append(a * px + c * py + e)
                ys.append(b * px + d * py + f)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def _norte(j, graus) -> list:
    cx, cy = j.x + j.w - 13.0, j.y + 13.0
    a = math.radians(graus)
    dx, dy = math.sin(a), -math.cos(a)                   # 0 aponta para o alto; sentido horário

    def ponto(frente, lado):
        return cx + dx * frente - dy * lado, cy + dy * frente + dx * lado
    circulo = [(cx + 5 * math.cos(k * math.pi / 12), cy + 5 * math.sin(k * math.pi / 12)) for k in range(24)]
    nx, ny = ponto(8.5, 0)
    return [Linha(circulo, FINA, fechada=True),
            Area([[ponto(5, 0), ponto(-3, 2.5), ponto(-1.5, 0), ponto(-3, -2.5)]], "#111827", "#111827", FINA),
            Texto(nx - 2, ny - 2, 4, 4, "N", 3.0, "c", True)]


def _norte_no_piso(j, graus, v) -> list:
    """A mesma seta, deitada no plano do piso do isométrico ou da perspectiva."""
    camera = ocultas.Camera(vistas.opcao(v, "giro"), vistas.opcao(v, "inclinacao"))
    cx, cy = j.x + j.w - 14.0, j.y + 13.0
    a = math.radians(graus)
    norte = (math.sin(a), math.cos(a))                    # no projeto: 0 é o alto da planta, sentido horário
    lado = (norte[1], -norte[0])

    def papel(frente, para_o_lado):
        x = norte[0] * frente + lado[0] * para_o_lado
        y = norte[1] * frente + lado[1] * para_o_lado
        u, v, _ = camera.projetar((x, y, 0.0))
        return cx + u / ocultas.AMPLIACAO, cy - v / ocultas.AMPLIACAO        # raio maior da elipse = 5 mm
    circulo = [papel(5 * math.cos(k * math.pi / 12), 5 * math.sin(k * math.pi / 12)) for k in range(24)]
    nx, ny = papel(9.0, 0.0)
    return [Linha(circulo, FINA, fechada=True),
            Area([[papel(5, 0), papel(-3, 2.5), papel(-1.5, 0), papel(-3, -2.5)]], "#111827", "#111827", FINA),
            Texto(nx - 2, ny - 2, 4, 4, "N", 3.0, "c", True)]


def _escala_grafica(j, escala) -> list:
    maximo = j.w / 3
    metros = max((m for m in _METROS_DA_BARRA if m * 1000.0 / escala <= maximo), default=_METROS_DA_BARRA[0])
    total = metros * 1000.0 / escala
    x, y = j.x + 4.0, j.y + j.h - 6.0
    out = [Area([[(x - 2, y - 5), (x + total + 12, y - 5), (x + total + 12, y + 3.5), (x - 2, y + 3.5)]],
                "#ffffff", None)]
    for k in range(4):
        a, b = x + total * k / 4, x + total * (k + 1) / 4
        out.append(Area([[(a, y), (b, y), (b, y + 1.6), (a, y + 1.6)]], "#111827" if k % 2 == 0 else "#ffffff",
                        "#111827", FINA))
    final = f"{metros:g}".replace(".", ",") + " m"
    out += [Texto(x - 3, y - 4, 6, 3.4, "0", 2.2, "c"), Texto(x + total - 6, y - 4, 12, 3.4, final, 2.2, "c")]
    return out


def _contorno(j, **estilo) -> Linha:
    return Linha([(j.x, j.y), (j.x + j.w, j.y), (j.x + j.w, j.y + j.h), (j.x, j.y + j.h)], fechada=True, **estilo)


def _sobrepoe(a, b) -> bool:
    return (min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 0.5
            and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 0.5)


def _tabela(p, j, folha, planos) -> None:
    folha.so_tela.append(_contorno(j, largura=FINA, cor=_CONTORNO_TELA, tracejada=True))
    tabela = planos.fonte.tabela(j.tabela)
    if not tabela.linhas:
        folha.avisos.append(Aviso("janela-vazia", f"{tabela.titulo}: {tabela.vazia}", j.id))
        _escrever(folha.itens, folha.avisos, planos.medir, j.x, j.y, j.w, f"{tabela.titulo}: {tabela.vazia}", 2.5, j.id)
        return
    plano, inicio = planos.plano(j.tabela, j.w), planos.inicio(j)
    if inicio >= len(tabela.linhas):
        folha.avisos.append(Aviso("janela-vazia", f"{tabela.titulo}: a parte anterior já mostra tudo; esta janela pode "
                                                  "ser excluída.", j.id))
        return
    itens, fim, _ = tabela_folha.desenhar(plano, j.x, j.y, inicio, j.h, j.mostrar_titulo)
    folha.itens += itens
    if fim < len(tabela.linhas) and not any(x.continua == j.id and x.tabela == j.tabela for x in p.janelas):
        folha.avisos.append(Aviso("tabela-cortada", f"{tabela.titulo}: faltam {len(tabela.linhas) - fim} linha(s). Aumente "
                                                    "a janela ou use «Continuar em outra janela».", j.id))


def _janela(p, cat, prancha, j, numero, escala, ret_carimbo, medir, folha, cache, planos) -> None:
    v = vistas.da_janela(p, j)
    nome = (v.titulo.strip() or vistas.titulo_sugerido(p, v)) if v else "Vista excluída"
    titulo_embaixo = pr.espaco_do_titulo(j)
    ax, ay, aw, ah = pr.area_util(prancha)
    ocupa = (j.x, j.y, j.w, j.h + titulo_embaixo)
    if (j.x < ax - 0.01 or j.y < ay - 0.01 or j.x + j.w > ax + aw + 0.01 or ocupa[1] + ocupa[3] > ay + ah + 0.01
            or (ret_carimbo and _sobrepoe(ocupa, ret_carimbo))):
        qual = f"tabela {numero}" if j.tabela else f"janela {numero} (ou o título dela)"
        folha.avisos.append(Aviso("fora-da-margem", f"A {qual} passa da margem ou fica sobre o carimbo.", j.id))
    if j.tabela:
        _tabela(p, j, folha, planos)
        return
    notacao = False
    motivo = vistas.motivo_sem_base(p, v)
    if motivo:
        # um código só para pavimento, parede ou vista: todos pedem confirmação antes do PDF
        folha.avisos.append(Aviso("pavimento-removido", _SEM_BASE[motivo][0].format(numero), j.id))
        folha.itens.append(Texto(j.x, j.y + j.h / 2 - 3, j.w, 6, motivo, 4.0, "c"))
    else:
        centro = centro_da_janela(p, cat, j, escala, cache)
        itens, notacao = _desenho(p, cat, j, v, escala, centro, medir, cache)
        ext = _medida(p, cat, j, escala, cache)
        if ext is None:
            folha.avisos.append(Aviso("janela-vazia", f"A janela {numero} não tem nada para mostrar.", j.id))
        else:
            x0, y1 = para_papel(j, escala, centro, (ext[0], ext[1]))
            x1, y0 = para_papel(j, escala, centro, (ext[2], ext[3]))
            if x0 < j.x - 0.1 or y0 < j.y - 0.1 or x1 > j.x + j.w + 0.1 or y1 > j.y + j.h + 0.1:
                folha.avisos.append(Aviso("nao-cabe", f"Janela {numero}: o desenho não cabe nesta escala "
                                                      f"(1:{escala}) e sai cortado.", j.id))
        itens, soltos = _rotulos_inteiros(j, itens, medir)
        if itens:
            folha.itens.append(Grupo((j.x, j.y, j.w, j.h), itens))
        folha.itens += soltos
        if j.norte and v.tipo in ("planta", *vistas.EM_3D):    # vista de frente não tem norte
            folha.itens += (_norte_no_piso(j, mc.norte(p), v) if v.tipo in vistas.EM_3D
                            else _norte(j, mc.norte(p)))
        if isometrica.aviso_da_escala(v):
            folha.avisos.append(Aviso("escala-parcial", f"Janela {numero}: {isometrica.aviso_da_escala(v)}", j.id))
        if v.tipo in vistas.EM_3D and vistas.opcao(v, "ocultas") == "escondida":
            quantos = isometrica.escondidos(p, cat, v, cache)
            if quantos:
                folha.avisos.append(Aviso("pontos-escondidos", f"Janela {numero}: {quantos} ponto(s) atrás de "
                                                               "paredes não aparecem.", j.id))
        if j.escala_grafica and isometrica.texto_da_escala(v, escala) != "sem escala":
            folha.itens += _escala_grafica(j, escala)
    if j.mostrar_titulo:
        _escrever(folha.itens, folha.avisos, medir, j.x, j.y + j.h + 0.8, j.w,
                  f"{numero}  {nome}    {isometrica.texto_da_escala(v, escala)}",
                  3.0, j.id, negrito=True)
        if notacao:
            _legenda_dos_condutores(folha, medir, j)
    if j.contorno:
        folha.itens.append(_contorno(j, largura=MEDIA))
    folha.so_tela.append(_contorno(j, largura=FINA, cor=_CONTORNO_TELA, tracejada=True))


def _aviso_de_previa(prancha, ret_carimbo, medir) -> list:
    """Sempre presente e fora do carimbo: na margem de baixo; sem margem, dentro da moldura, ao lado ou acima do
    carimbo."""
    largura_folha, altura_folha = pr.tamanho(prancha)
    x = max(prancha.margem_esq, 1.0)
    w = largura_folha - x - max(prancha.margem_dir, 1.0)
    if prancha.margem_inf >= 5.0:
        y = altura_folha - prancha.margem_inf + 0.7
    else:                                          # dentro da moldura, sem cobrir as linhas dela
        x = prancha.margem_esq + 0.8
        w = largura_folha - x - prancha.margem_dir - 0.8
        y = altura_folha - prancha.margem_inf - 4.9
        if ret_carimbo:
            if ret_carimbo[0] - x - 1.0 >= 60.0:
                w = ret_carimbo[0] - x - 1.0
            else:
                y = ret_carimbo[1] - 4.4
    altura = _ajustado(medir, AVISO_PREVIA, w, 2.6, True)
    largura = min(medir(AVISO_PREVIA, altura, True) + 2.0, w)
    return [Area([[(x, y), (x + largura, y), (x + largura, y + 3.9), (x, y + 3.9)]], "#ffffff", None),
            Texto(x, y, largura, 3.9, AVISO_PREVIA, altura, "e", True, "#b91c1c")]


def folha_da_vista(p, cat, vista_id, medir, escala: int = 50) -> Folha:
    """Só o desenho de uma vista, num papel do tamanho dele: é o que a aba da vista mostra."""
    v = vistas.vista(p, vista_id)
    margem, vazia = 5.0, (160.0, 100.0)
    motivo = vistas.motivo_sem_base(p, v)
    if motivo:
        folha = Folha(*vazia, [Texto(0, 45, vazia[0], 6, motivo, 4.0, "c")])
        folha.avisos.append(Aviso("pavimento-removido", _SEM_BASE[motivo][1]))
        return folha
    cache: dict = {}
    j = JanelaPrancha("", "", 0.0, 0.0, 0.0, 0.0, vista=v.id, escala=escala, automatica=False)
    ext = _medida(p, cat, j, escala, cache)
    if ext is None:
        folha = Folha(*vazia, [Texto(0, 45, vazia[0], 6, "Esta vista não tem nada para mostrar.", 3.5, "c")])
        folha.avisos.append(Aviso("janela-vazia", "A vista não tem nada para mostrar."))
        return folha
    j.w = (ext[2] - ext[0]) * 1000.0 / escala + 2 * margem
    j.h = (ext[3] - ext[1]) * 1000.0 / escala + 2 * margem
    centro = ((ext[0] + ext[2]) / 2, (ext[1] + ext[3]) / 2)
    itens, _ = _desenho(p, cat, j, v, escala, centro, medir, cache)
    # a página é medida pelo que foi de fato desenhado, rótulos inclusive: nada fica cortado na borda
    x0, y0, x1, y1 = _limites(itens, medir) or (0.0, 0.0, j.w, j.h)
    largura, altura = x1 - x0 + 2 * margem, y1 - y0 + 2 * margem
    itens = [desenho_carimbo.transformar(i, 1.0, margem - x0, margem - y0) for i in itens]
    folha = Folha(largura, altura, [Grupo((0.0, 0.0, largura, altura), itens)])
    folha.escalas = {"": escala}
    if v.tipo in vistas.EM_3D:
        camera = isometrica.camera_da_vista(p, v)
        x, y = para_papel(j, escala, centro, camera.projetar(camera.alvo)[:2])
        folha.alvo = (x + margem - x0, y + margem - y0)
    if v.tipo in vistas.EM_3D and vistas.opcao(v, "ocultas") == "escondida":
        folha.escondidos = isometrica.escondidos(p, cat, v, cache)     # a mesma conta do desenho
    return folha


def pagina_da_vista(p, cat, vista_id, medir, escala: int) -> Folha:
    """A vista sozinha numa página do tamanho dela, com título, escala e o aviso de prévia."""
    desenho = folha_da_vista(p, cat, vista_id, medir, escala)
    v = vistas.vista(p, vista_id)
    nome = v.titulo.strip() or vistas.titulo_sugerido(p, v)
    titulo = f"{nome}    {isometrica.texto_da_escala(v, escala)}"
    largura = max(desenho.largura, medir(titulo, 3.0, True) + 12.0, medir(AVISO_PREVIA, 2.6, True) + 12.0)
    pagina = Folha(largura, desenho.altura + 16.0, list(desenho.itens), avisos=list(desenho.avisos))
    pagina.itens.append(Texto(5.0, desenho.altura + 1.0, largura - 10.0, 4.2, titulo, 3.0, "e", True))
    pagina.itens.append(Texto(5.0, desenho.altura + 8.0, largura - 10.0, 3.9, AVISO_PREVIA, 2.6, "e", True,
                              "#b91c1c"))
    return pagina


def compor(p, cat, prancha_id, medir, cad=None) -> Folha:
    """A folha pronta. ``medir(texto, altura_mm, negrito)`` dá a largura em mm. ``cad``: o cadastro de peças, para as
    tabelas de materiais e orçamento; sem ele vale o de fábrica."""
    prancha = pr.prancha(p, prancha_id)
    folha = Folha(*pr.tamanho(prancha))
    janelas = pr.janelas_de(p, prancha_id)
    cache: dict = {}
    escalas = {j.id: escala_da_janela(p, cat, j, cache) for j in janelas}
    folha.escalas = escalas
    plantas = [escalas[j.id] for j in janelas for v in [vistas.da_janela(p, j)]
               if not vistas.motivo_sem_base(p, v) and isometrica.texto_da_escala(v, 1) != "sem escala"]
    itens_carimbo, ret, avisos_carimbo = desenho_carimbo.desenhar(p, prancha, plantas, medir)
    planos = tabela_folha.Planos(p, cat, cad, medir)
    for j in janelas:
        _janela(p, cat, prancha, j, pr.numero(p, j), escalas[j.id], ret, medir, folha, cache, planos)
    folha.itens += itens_carimbo
    folha.avisos += avisos_carimbo
    if prancha.moldura:
        x, y, w, h = pr.area_util(prancha)
        folha.itens.append(Linha([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], 0.5, fechada=True))
    folha.itens += _aviso_de_previa(prancha, ret, medir)
    return folha
