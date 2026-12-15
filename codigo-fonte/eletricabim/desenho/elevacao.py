# SPDX-License-Identifier: GPL-3.0-or-later
"""A elevação de uma parede vista de dentro (sem Qt), no plano (u, z) em metros: u ao longo da face, a partir do
canto esquerdo de quem olha, e z acima do piso. A face é plana: não há linhas escondidas a calcular."""
from __future__ import annotations

import copy
import math

from ..calculo.circuitos import ErroCalculo
from ..calculo.fiacao import calcular_fiacao
from ..modelo import eletrodutos as ed
from ..modelo import estrutura
from ..modelo import geometria as geo
from ..modelo import vistas
from ..modelo.projeto import Viga
from . import planta, simbolos

PISO_MM = 0.5                      # linha do piso, mais grossa que as outras
FINA_MM = 0.13
_NA_FACE = 0.01                    # m: o que um ponto pode estar fora do plano ou além dos cantos


def _no_plano(face, x, y) -> tuple:
    """(u, distância ao plano da face) de um ponto da planta."""
    dx, dy = x - face.origem[0], y - face.origem[1]
    return (dx * face.direita[0] + dy * face.direita[1], dx * face.normal[0] + dy * face.normal[1])


def pontos_da_face(p, face) -> list:
    """[(elemento, u, z)]: os pontos presos naquela face, pela ordem de u."""
    pavimentos = {p.parede(w).pav for w in face.paredes}
    saida = []
    for e in p.elementos:
        if e.pav not in pavimentos or e.parede is None or p.parede(e.parede) is None:
            continue
        ux, uy, _ = geo.eixo(p.parede(e.parede))
        if -uy * e.lado * face.normal[0] + ux * e.lado * face.normal[1] < 0.999:
            continue
        u, fora = _no_plano(face, e.x, e.y)
        if abs(fora) <= _NA_FACE and -_NA_FACE <= u <= face.largura + _NA_FACE:
            saida.append((e, u, float(e.params.get("altura", 0.0))))
    return sorted(saida, key=lambda x: (x[1], x[2]))


def _face_guardada(p, v, cache):
    if cache is None:
        return vistas.face_da_vista(p, v)
    if ("face", v.id) not in cache:
        cache[("face", v.id)] = vistas.face_da_vista(p, v)
    return cache[("face", v.id)]


def _vaos(p, face, camadas) -> list:
    out = []
    for ab in p.aberturas:
        if ab.parede not in face.paredes or ab.camada not in camadas:
            continue
        w = p.parede(ab.parede)
        ux, uy, _ = geo.eixo(w)
        u, _ = _no_plano(face, w.x1 + ux * ab.centro, w.y1 + uy * ab.centro)
        u0, u1 = max(u - ab.largura / 2, 0.0), min(u + ab.largura / 2, face.largura)
        if u1 - u0 <= _NA_FACE:
            continue
        z0, z1 = ab.peitoril, ab.peitoril + ab.altura
        out.append(planta.Traco("poligono", [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], ab.camada, ab.id,
                                fechado=True))
    return out


def _pilares(p, v, face, camadas, teto, texto) -> list:
    """Os pilares que passam do plano da face para dentro do ambiente e as vigas rentes ou salientes nela, com a
    largura e a altura deles."""
    out = []
    for x in [*p.pilares, *p.vigas]:
        if x.pav != v.pav or x.camada not in camadas:
            continue
        us, fora = zip(*(_no_plano(face, *q) for q in estrutura.contorno(x)))
        # pilar embutido não aparece; a viga rente à face aparece. Solto no cômodo ou do outro lado, nenhum dos dois
        chega = max(fora) >= -_NA_FACE if isinstance(x, Viga) else max(fora) > _NA_FACE
        if not (min(fora) <= _NA_FACE and chega):
            continue
        u0, u1 = max(min(us), 0.0), min(max(us), face.largura)
        z0, z1 = estrutura.faixa_vertical(p, x)
        z0, z1 = max(z0, 0.0), min(z1, teto)
        if u1 - u0 <= _NA_FACE or z1 - z0 <= _NA_FACE:
            continue
        out.append(planta.Traco("poligono", [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], x.camada, x.id, "parede",
                                fechado=True))
        meio, meia = (u0 + u1) / 2, len(x.nome) * texto * 0.3
        if u1 - u0 < 2 * meia + texto * 0.4:        # estreito demais: o nome vai ao lado, para dentro da face
            meio = u1 + meia + texto * 0.3 if u0 <= _NA_FACE else u0 - meia - texto * 0.3
        out.append(planta.Traco("texto", [(meio, z1 - texto * 1.2)], x.camada, x.id, texto=x.nome, altura=texto))
    return out


def _percursos(p, face, d, na_face, cota) -> list:
    """O que do eletroduto se vê na face, cada trecho como [(u, z)]: inteiro, se vai pela própria parede entre dois
    pontos dela; senão, o trecho vertical junto de cada ponto."""
    percurso = ed.pontos(p, d)

    def plano(q):
        return _no_plano(face, q[0], q[1])[0], q[2] - cota
    if d.origem in na_face and d.destino in na_face:
        antigo_rente = d.curva is None and all(abs(_no_plano(face, q[0], q[1])[1]) <= 0.3 for q in percurso)
        if (d.curva is not None and d.via == "parede") or antigo_rente:
            return [[plano(q) for q in percurso]]
    saida = []
    for ident, ponta, vizinho in ((d.origem, percurso[0], percurso[1:2]), (d.destino, percurso[-1], percurso[-2:-1])):
        if ident not in na_face:
            continue
        u = na_face[ident]
        if d.curva is not None:
            z = ed.cota_do_trecho(p, d)
        elif vizinho and math.dist(vizinho[0][:2], ponta[:2]) < 0.01:
            z = vizinho[0][2]
        else:
            continue
        if abs(z - ponta[2]) > 0.01:
            saida.append([(u, ponta[2] - cota), (u, z - cota)])
    return saida


def _meio(linha) -> tuple:
    total = sum(math.dist(a, b) for a, b in zip(linha, linha[1:]))
    anda = total / 2
    for a, b in zip(linha, linha[1:]):
        d = math.dist(a, b)
        if d >= anda and d > 0:
            return a[0] + (b[0] - a[0]) * anda / d, a[1] + (b[1] - a[1]) * anda / d
        anda -= d
    return linha[0]


def _lugar_do_rotulo(linha, meia, altura, afasta, bordas, deitadas, postos, teto, juntas) -> tuple:
    """Trecho deitado: acima dele. Trecho em pé: à esquerda ou à direita das subidas juntas (``juntas``: (menor u,
    maior u)), no primeiro lugar que não cruze um canto, o contorno de um vão (``bordas``: [(u, z0, z1)] em pé;
    ``deitadas``: [(z, u0, u1)]) nem outra anotação (``postos``), subindo ou descendo se preciso."""
    u, z = _meio(linha)
    us, zs = [q[0] for q in linha], [q[1] for q in linha]
    em_pe = max(us) - min(us) <= max(zs) - min(zs)
    centros = (juntas[0] - meia - afasta, juntas[1] + meia + afasta) if em_pe else (u,)
    if not em_pe:
        z += afasta + altura * 0.5                       # livre dos traços dos condutores
    meia_alta = altura * 0.55

    def cruza(centro, alto):
        return (any(centro - meia < x < centro + meia and z0 <= alto + meia_alta and alto - meia_alta <= z1
                    for x, z0, z1 in bordas)
                or any(z0 == -math.inf and (x - u) * (x - centro) < 0 for x, z0, _ in bordas)      # além do canto
                or any(abs(alto - zh) < meia_alta and u0 < centro + meia and centro - meia < u1
                       for zh, u0, u1 in deitadas)
                or any(abs(centro - c) < meia + m - 1e-6 and abs(alto - h) < altura for c, h, m in postos))
    de, ate = sorted((linha[0][1], linha[-1][1]))
    for k in range(80):
        alto = z + (k + 1) // 2 * altura * 1.25 * (1 if k % 2 else -1)
        if k and em_pe and not max(de, 0.0) <= alto <= min(ate, teto):    # sem sair da altura do próprio trecho
            continue
        for centro in centros:
            if not cruza(centro, alto):
                return centro, alto
    return centros[0], z


SEPARACAO = 0.04            # m entre as descidas que sobem da mesma caixa (no desenho; na obra, é a caixa que decide)


def _lado_a_lado(percursos) -> list:
    """Descidas no mesmo lugar são afastadas umas das outras, para cada uma se ver."""
    grupos: dict = {}
    for _, linhas in percursos:
        for linha in linhas:
            if len(linha) == 2 and abs(linha[0][0] - linha[1][0]) < 1e-6:
                grupos.setdefault(round(linha[0][0], 3), []).append(linha)
    for juntas in grupos.values():
        for k, linha in enumerate(juntas):
            desvio = (k - (len(juntas) - 1) / 2) * SEPARACAO
            linha[:] = [(u + desvio, z) for u, z in linha]
    return percursos


def _eletrodutos(p, cat, v, face, achados, camadas, detalhe, tam, texto, cota, bordas, deitadas, teto) -> list:
    na_face = {e.id: u for e, u, _ in achados if e.camada in camadas}
    desta = [d for d in p.eletrodutos if d.camada in camadas and (d.origem in na_face or d.destino in na_face)
             and p.elemento(d.origem) and p.elemento(d.destino)]
    if not desta:
        return []
    fiacao = None
    if detalhe != "baixo":
        try:
            fiacao = calcular_fiacao(p, cat)
        except ErroCalculo:
            fiacao = None
    out, postos = [], []
    percursos = _lado_a_lado([(d, _percursos(p, face, d, na_face, cota)) for d in desta])
    subidas = [(linha[0][0], *sorted((linha[0][1], linha[-1][1]))) for _, linhas in percursos for linha in linhas
               if len(linha) == 2 and abs(linha[0][0] - linha[1][0]) < 1e-6]
    bordas = bordas + subidas                       # uma anotação não pode riscar a subida vizinha
    for d, linhas in percursos:
        for linha in linhas:
            out.append(planta.Traco("linha", linha, d.camada, d.id))
        if fiacao is None or not linhas:
            continue
        rotulo = "  ".join(x for x in planta.texto_do_duto(fiacao, d.id, detalhe) if x)
        if not rotulo:
            continue
        altura = texto * 0.85
        for linha in linhas:
            meu = _meio(linha)[0]
            vizinhas = [x for x, _, _ in subidas if abs(x - meu) <= 0.2] or [meu]
            onde_vao = _meio(linha)
            if len(linha) == 2 and meu in vizinhas:             # descidas juntas: os traços de cada uma numa altura
                fracao = (sorted(vizinhas).index(meu) + 1) / (len(vizinhas) + 1)
                onde_vao = (meu, linha[0][1] + (linha[1][1] - linha[0][1]) * fracao)
            out += planta.condutores(fiacao, d, onde_vao, planta.direcao_em([linha], onde_vao), tam)
            meia = len(rotulo) * altura * 0.3
            onde = _lugar_do_rotulo(linha, meia, altura, tam * 0.4, bordas, deitadas, postos, teto,
                                    (min(vizinhas), max(vizinhas)))
            postos.append((onde[0], onde[1], meia))
            out.append(planta.Traco("texto", [onde], d.camada, d.id, texto=rotulo, altura=altura,
                                    extra={"fiacao": True}))
    return out


def _simbolo(cat, e, u, z, tam, ff) -> tuple:
    """(traços do símbolo, caixa que ele ocupa)."""
    if e.tipo == "quadro":                     # a caixa na medida dela, não o símbolo da planta
        meia_l = float(e.params.get("largura", 0.4)) / 2
        meia_a = float(e.params.get("altura_q", 0.5)) / 2
        pontos = [(u - meia_l, z - meia_a), (u + meia_l, z - meia_a), (u + meia_l, z + meia_a),
                  (u - meia_l, z + meia_a)]
        tracos = [planta.Traco("poligono", pontos, e.camada, e.id, fechado=True)]
    else:
        de_pe = copy.copy(e)
        de_pe.x, de_pe.y, de_pe.angulo, de_pe.parede = u, z, 0.0, None
        tracos = [planta.Traco(tipo, pontos, e.camada, e.id, "camada" if cheio else None, fechado=tipo == "poligono")
                  for tipo, pontos, cheio in planta.primitivas_elemento(cat, de_pe, tam, ff)]
    xs = [x for tr in tracos for x, _ in tr.pontos]
    ys = [y for tr in tracos for _, y in tr.pontos]
    return tracos, (min(xs), min(ys), max(xs), max(ys))


def _cobre(a, b) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > 1e-4 and min(a[3], b[3]) - max(a[1], b[1]) > 1e-4


def _lugar_do_bloco(caixa, largura, alto, folga, ocupado) -> tuple:
    """(x0, y0, à direita?) do bloco de rótulos junto ao símbolo: à direita, à esquerda, acima, abaixo e, se tudo
    estiver tomado, subindo e descendo dos lados. O primeiro lugar livre."""
    x0, y0, x1, y1 = caixa
    meio = (y0 + y1) / 2
    candidatos = [(x1 + folga, meio - alto / 2, True), (x0 - folga - largura, meio - alto / 2, False),
                  ((x0 + x1) / 2 - largura / 2, y1 + folga, True), ((x0 + x1) / 2 - largura / 2, y0 - folga - alto, True)]
    for k in range(1, 8):
        for sinal in (1, -1):
            base = meio - alto / 2 + sinal * k * (alto + folga)
            candidatos += [(x1 + folga, base, True), (x0 - folga - largura, base, False)]
    for cx, cy, direita in candidatos:
        if not any(_cobre((cx, cy, cx + largura, cy + alto), outra) for outra in ocupado):
            return cx, cy, direita
    return candidatos[0]


def _pontos(p, cat, v, achados, camadas, detalhe, tam, texto) -> list:
    cotas = vistas.opcao(v, "cotas")
    out, blocos = [], []
    desenhados = []
    letras, ff = planta.letras_de_comando(p), planta.fase_fase(p)
    for e, u, z in achados:
        if e.camada not in camadas:
            continue
        tracos, caixa = _simbolo(cat, e, u, z, tam, ff)
        out += tracos
        desenhados.append((e, z, caixa))
    ocupado = [caixa for _, _, caixa in desenhados]
    for e, z, caixa in desenhados:
        nome = str(e.params.get("nome_qd") or "") if e.tipo == "quadro" else ""
        rotulo = f"{nome} {planta.rotulo_do_ponto(cat, e, detalhe, letras, z)}".strip()
        linhas = [x for x in (rotulo, planta._num(z) if cotas else "") if x]
        if not linhas:
            continue
        largura = max(len(x) for x in linhas) * texto * 0.6
        alto = texto * 1.3 * len(linhas)
        bx, by, direita = _lugar_do_bloco(caixa, largura, alto, texto * 0.15, ocupado)
        ocupado.append((bx, by, bx + largura, by + alto))
        for k, escrito in enumerate(linhas):
            meia = len(escrito) * texto * 0.3
            x = bx + meia if direita else bx + largura - meia      # encostado no símbolo, dos dois lados
            onde = (x, by + alto - texto * 1.3 * k - texto * 0.65)
            blocos.append(planta.Traco("texto", [onde], e.camada, e.id, texto=escrito, altura=texto))
    return out + blocos


def _distancias(v, achados, camadas, texto) -> list:
    """Cotas sob o piso: a distância de cada ponto ao canto esquerdo; textos que se cobririam descem uma linha."""
    if not vistas.opcao(v, "cotas"):
        return []
    us = sorted({round(max(u, 0.0), 2) for e, u, _ in achados if e.camada in camadas})
    if not us:
        return []
    estilo = {"clara": True, "largura": FINA_MM}
    out = [planta.Traco("linha", [(0.0, -texto), (us[-1], -texto)], "Paredes", None, extra=dict(estilo))]
    for u in sorted({0.0, *us}):
        out.append(planta.Traco("linha", [(u, 0.0), (u, -texto * 1.4)], "Paredes", None, extra=dict(estilo)))
    ocupado: list = []                                   # até onde vai cada linha de textos
    for u in us:
        escrito = planta._num(u)
        meia = len(escrito) * texto * 0.3
        k = next((i for i, fim in enumerate(ocupado) if fim <= u - meia - texto * 0.3), len(ocupado))
        ocupado[k:k + 1] = [u + meia]
        out.append(planta.Traco("texto", [(u, -texto * (2.2 + 1.4 * k))], "Paredes", None, texto=escrito,
                                altura=texto, extra={"cota": True}))
    return out


def cena(p, cat, v, escala: int, detalhe: str, cache: dict | None = None) -> list:
    """Traços no plano da elevação; vazio se a parede não existir mais."""
    face = _face_guardada(p, v, cache)
    if face is None:
        return []
    camadas = vistas.camadas(p, v)
    nivel = p.pavimento(v.pav)
    tam = planta.tamanho_simbolo(escala)
    texto = 2.2 * escala / 1000.0
    largura, teto = face.largura, nivel.pe_direito
    out = [planta.Traco("linha", [(0.0, 0.0), (largura, 0.0)], "Paredes", None,
                        extra={"piso": True, "largura": PISO_MM}),
           planta.Traco("linha", [(0.0, teto), (largura, teto)], "Paredes", None),
           planta.Traco("linha", [(0.0, 0.0), (0.0, teto)], "Paredes", None),
           planta.Traco("linha", [(largura, 0.0), (largura, teto)], "Paredes", None)]
    out += _pilares(p, v, face, camadas, teto, texto)              # antes dos pontos: eles continuam à vista
    vaos = _vaos(p, face, camadas)
    out += vaos
    achados = pontos_da_face(p, face)
    if vistas.opcao(v, "descidas"):
        bordas = [(0.0, -math.inf, math.inf), (largura, -math.inf, math.inf)]
        deitadas = []
        for t in vaos:
            (u0, z0), (u1, _), (_, z1) = t.pontos[:3]
            bordas += [(u0, z0, z1), (u1, z0, z1)]
            deitadas += [(z0, u0, u1), (z1, u0, u1)]
        out += _eletrodutos(p, cat, v, face, achados, camadas, detalhe, tam, texto, nivel.cota, bordas, deitadas, teto)
    out += _pontos(p, cat, v, achados, camadas, detalhe, tam, texto)
    return out + _distancias(v, achados, camadas, texto)
