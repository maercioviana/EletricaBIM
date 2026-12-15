# SPDX-License-Identifier: GPL-3.0-or-later
"""O carimbo do EletricaBIM como primitivas. Desenho próprio; as medidas não foram conferidas com a ABNT."""
from __future__ import annotations

from ..modelo import carimbo as mc
from ..modelo import pranchas as pr
from .primitivas import Area, Aviso, Figura, Linha, Texto

LARGURA = 180.0
ALTURA_MINIMA = 1.2                 # menor letra a que um texto comprido pode chegar
COLUNA_LOGO = 40.0
LINHA_REVISAO = 5.0
_ROTULO, _VALOR = 1.6, 2.6
_GROSSA, _FINA = 0.5, 0.18
_IDENTIFICACAO = ("obra", "cliente", "endereco")
# (altura, [(campo, peso)]); as linhas dos campos acrescentados entram antes da última
_LINHAS = ((8.0, (("disciplina", 1),)),
           (11.0, (("conteudo", 1),)),
           (8.0, (("responsavel", 2), ("crea", 1), ("art", 1))),
           (8.0, (("desenho", 1), ("verificacao", 1), ("aprovacao", 1), ("data", 1))))
_RODAPE = (10.0, (("escala", 1.6), ("formato", 1), ("revisao", 1), ("prancha", 1.2)))
_COLUNAS_REVISAO = (("REV", "codigo", 14.0), ("DESCRIÇÃO", "descricao", 118.0), ("DATA", "data", 24.0),
                    ("POR", "por", 24.0))


def _retangulo(x, y, w, h, largura=_FINA):
    return Area([[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]], None, largura=largura)


class _Quadro:
    def __init__(self, medir):
        self.medir, self.itens, self.avisos = medir, [], []

    def texto(self, x, y, w, h, texto, altura, campo="", **kw):
        """Escreve na caixa; texto comprido diminui até o mínimo e, se ainda sobrar, vira aviso (não é cortado)."""
        texto = " ".join(str(texto).split())
        if not texto:
            return
        mede = self.medir(texto, altura, kw.get("negrito", False))
        if mede > w:
            altura = altura * w / mede
            if altura < ALTURA_MINIMA - 1e-9:
                altura = ALTURA_MINIMA
                self.avisos.append(Aviso("texto-nao-cabe", f"O texto de «{campo}» não cabe no carimbo: encurte-o."))
        self.itens.append(Texto(x, y, w, h, texto, altura, **kw))

    def celula(self, x, y, w, h, rotulo, valor, tamanho=_VALOR, negrito=False):
        self.itens.append(_retangulo(x, y, w, h))
        self.texto(x + 1, y + 0.4, w - 2, 2.4, rotulo, _ROTULO, rotulo, cor="#4b5563")
        self.texto(x + 1, y + 3.0, w - 2, h - 3.4, valor, tamanho, rotulo, negrito=negrito)

    def linha(self, p, x, y, w, h, campos, valores):
        visiveis = [(c, peso) for c, peso in campos if not mc.oculto(p, c)]
        if not visiveis:
            return 0.0
        total = sum(peso for _, peso in visiveis)
        for chave, peso in visiveis:
            largura = w * peso / total
            self.celula(x, y, largura, h, mc.rotulo(p, chave).upper(), valores.get(chave, ""),
                        4.0 if chave == "prancha" else _VALOR, chave in ("prancha", "obra"))
            x += largura
        return h


def _montar(p, prancha, valores, medir):
    """O carimbo em tamanho natural, com o canto superior esquerdo em (0, 0). (itens, altura, avisos)."""
    q = _Quadro(medir)
    revisoes = prancha.revisoes or [{}]
    y = 0.0
    for k, r in enumerate([None, *revisoes]):
        x = 0.0
        for titulo, chave, largura in _COLUNAS_REVISAO:
            q.itens.append(_retangulo(x, y, largura, LINHA_REVISAO))
            texto = titulo if r is None else r.get(chave, "")
            q.texto(x + 1, y + 0.8, largura - 2, LINHA_REVISAO - 1.4, texto, _ROTULO if r is None else 2.0,
                    f"revisão ({titulo.lower()})", negrito=r is None)
            x += largura
        y += LINHA_REVISAO

    logo = p.carimbo.get("logo")
    dimensoes = mc.dimensoes_imagem(p.recursos[logo]) if logo and logo in p.recursos else None
    identificacao = [c for c in _IDENTIFICACAO if not mc.oculto(p, c)]
    altura_bloco = max(8.0 * len(identificacao), 24.0 if dimensoes else 0.0)
    if altura_bloco:
        x0 = COLUNA_LOGO if dimensoes else 0.0
        if dimensoes:
            q.itens.append(_retangulo(0, y, COLUNA_LOGO, altura_bloco))
            pw, ph = dimensoes
            s = min((COLUNA_LOGO - 2) / pw, (altura_bloco - 2) / ph)
            q.itens.append(Figura(logo, (s, 0, 0, s, (COLUNA_LOGO - pw * s) / 2, y + (altura_bloco - ph * s) / 2),
                                  pw, ph))
        for i, chave in enumerate(identificacao):
            h = altura_bloco / len(identificacao)
            q.linha(p, x0, y + i * h, LARGURA - x0, h, ((chave, 1),), valores)
        y += altura_bloco

    novos = [(c, 1) for c, _ in mc.extras(p) if not mc.oculto(p, c)]
    linhas = [*_LINHAS, *((8.0, tuple(novos[i:i + 2])) for i in range(0, len(novos), 2)), _RODAPE]
    for altura, campos in linhas:
        y += q.linha(p, 0.0, y, LARGURA, altura, campos, valores)
    q.itens.append(_retangulo(0, 0, LARGURA, y, _GROSSA))
    return q.itens, y, q.avisos


def transformar(item, s, dx, dy):
    """A primitiva ampliada por ``s`` e deslocada."""
    def f(ponto):
        return dx + ponto[0] * s, dy + ponto[1] * s
    if isinstance(item, Texto):
        x, y = f((item.x, item.y))
        return Texto(x, y, item.w * s, item.h * s, item.texto, item.altura * s, item.alinhamento, item.negrito,
                     item.cor)
    if isinstance(item, Area):
        return Area([[f(q) for q in anel] for anel in item.aneis], item.preencher, item.contorno, item.largura * s)
    if isinstance(item, Linha):
        return Linha([f(q) for q in item.pontos], item.largura * s, item.cor, item.tracejada, item.fechada)
    a, b, c, d, e, g = item.matriz
    return Figura(item.recurso, (a * s, b * s, c * s, d * s, dx + e * s, dy + g * s), item.largura_px,
                  item.altura_px, item.opacidade)


def desenhar(p, prancha, escalas, medir):
    """(itens, retângulo (x, y, w, h) ou None, avisos). Canto inferior direito da área útil; em folha pequena o
    carimbo é reduzido por inteiro."""
    if not prancha.com_carimbo:
        return [], None, []
    itens, altura, avisos = _montar(p, prancha, mc.valores(p, prancha.id, escalas), medir)
    ax, ay, aw, ah = pr.area_util(prancha)
    s = min(1.0, aw / LARGURA, ah / altura)
    if s < 1.0 - 1e-9:
        avisos = [Aviso("carimbo-reduzido", "A folha é pequena para o carimbo: ele foi reduzido por inteiro "
                                            f"para {s * 100:.0f} %."), *avisos]
    w, h = LARGURA * s, altura * s
    x, y = ax + aw - w, ay + ah - h
    prontos = [transformar(i, s, x, y) for i in itens]
    if s < 1.0 - 1e-9 and any(isinstance(i, Texto) and i.texto and i.altura < ALTURA_MINIMA - 0.01 for i in prontos):
        avisos = [*avisos, Aviso("letra-pequena", f"No carimbo reduzido há letras com menos de {ALTURA_MINIMA:g} mm"
                                 .replace(".", ",") + ": use uma folha maior ou confira na impressão.")]
    return prontos, (x, y, w, h), avisos
