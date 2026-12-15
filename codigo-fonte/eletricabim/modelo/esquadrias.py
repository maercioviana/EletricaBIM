# SPDX-License-Identifier: GPL-3.0-or-later
"""Portas e janelas: modelos, desenhos em planta, distâncias livres e correções.

Os desenhos são próprios e não foram conferidos com norma de representação; as medidas dos modelos são apenas
iniciais e editáveis. Convenções: ``lado`` +1 é a esquerda do sentido da parede; ``dobradica`` "inicio" | "fim" é
a ombreira da dobradiça (na porta de correr, o lado para onde a folha corre)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from . import geometria as geo
from . import juncoes


@dataclass(frozen=True)
class Modelo:
    id: str
    tipo: str                  # "porta" | "janela"
    rotulo: str
    largura: float
    altura: float
    peitoril: float
    usa_lado: bool
    usa_dobradica: bool
    lancavel: bool = True


MODELOS = (
    Modelo("1_folha", "porta", "1 folha", 0.90, 2.10, 0.0, True, True),
    Modelo("2_folhas", "porta", "2 folhas", 1.60, 2.10, 0.0, True, False),
    Modelo("correr", "porta", "De correr", 2.00, 2.10, 0.0, True, True),
    Modelo("vao", "porta", "Vão livre", 1.00, 2.10, 0.0, False, False),
    Modelo("correr", "janela", "De correr", 1.20, 1.00, 1.10, False, False),
    Modelo("basculante", "janela", "Basculante", 0.60, 0.60, 1.60, True, False),
    Modelo("maxim_ar", "janela", "Maxim-ar", 0.80, 0.60, 1.50, True, False),
    # a janela das versões anteriores: continua sendo desenhada como antes, mas não se lança de novo
    Modelo("simples", "janela", "Simples", 1.20, 1.00, 1.10, False, False, False),
)
PADRAO = {"porta": "1_folha", "janela": "simples"}      # o que vale para esquadrias sem modelo gravado


def modelo(tipo: str, ident: str):
    return next((m for m in MODELOS if m.tipo == tipo and m.id == ident), None)


def lancaveis(tipo: str) -> list:
    return [m for m in MODELOS if m.tipo == tipo and m.lancavel]


def modelo_de(ab) -> Modelo:
    return modelo(ab.tipo, ab.modelo) or modelo(ab.tipo, PADRAO[ab.tipo])


# -- desenho em planta -------------------------------------------------------------

def desenho(w, ab) -> list:
    """[(linha, tracejada)] do símbolo da esquadria, em coordenadas do mundo."""
    ux, uy, _ = geo.eixo(w)
    nx, ny = -uy, ux
    e, largura = w.espessura / 2, ab.largura
    comeco, termino = ab.centro - largura / 2, ab.centro + largura / 2

    def q(s, fora):                                    # (ao longo da parede, de lado)
        return w.x1 + ux * s + nx * fora, w.y1 + uy * s + ny * fora

    def folha_de_abrir(pivo_s, sentido, raio):
        """Folha aberta a 90 graus e o arco, da ombreira oposta até ela."""
        base = e * ab.lado
        pivo = q(pivo_s, base)
        arco = []
        for i in range(13):
            c, s = math.cos(math.pi / 2 * i / 12), math.sin(math.pi / 2 * i / 12)
            arco.append(q(pivo_s + raio * c * sentido, base + raio * s * ab.lado))
        return [([pivo, q(pivo_s, base + raio * ab.lado)], False), (arco, False)]

    def linha(fora, de=comeco, ate=termino, tracejada=False):
        return [q(de, fora), q(ate, fora)], tracejada
    nome = modelo_de(ab).id
    # face da folha que começa no início do vão: segue o espelhamento e não muda se a parede inverter de sentido
    face_da_folha = ab.lado * (1 if ab.dobradica == "inicio" else -1)
    if ab.tipo == "porta":
        if nome == "2_folhas":
            return folha_de_abrir(comeco, 1, largura / 2) + folha_de_abrir(termino, -1, largura / 2)
        if nome == "vao":
            return [linha(-e, tracejada=True), linha(e, tracejada=True)]
        if nome == "correr":
            trecho, desvio = largura * 0.55, w.espessura * 0.2 * face_da_folha
            sentido = -1 if ab.dobradica == "inicio" else 1
            fora = (e + 0.08) * ab.lado
            meio, alcance, bico = ab.centro, largura * 0.2, min(0.08, largura * 0.08)
            ponta = meio + sentido * alcance
            return [linha(desvio, comeco, comeco + trecho), linha(-desvio, termino - trecho, termino),
                    ([q(meio - sentido * alcance, fora), q(ponta, fora)], False),
                    ([q(ponta - sentido * bico, fora + bico / 2), q(ponta, fora),
                      q(ponta - sentido * bico, fora - bico / 2)], False)]
        return folha_de_abrir(comeco if ab.dobradica == "inicio" else termino,
                              1 if ab.dobradica == "inicio" else -1, largura)
    if nome == "simples":
        return [linha(-e), linha(0.0), linha(e)]
    if nome == "correr":
        trecho, desvio = largura * 0.55, w.espessura / 6 * face_da_folha
        return [linha(-e), linha(e), linha(-desvio, comeco, comeco + trecho), linha(desvio, termino - trecho, termino)]
    bico = (e + min(0.25, largura / 3)) * ab.lado
    face = e * ab.lado
    return [linha(-e), linha(e), ([q(comeco, face), q(ab.centro, bico), q(termino, face)], nome == "maxim_ar")]


# -- distâncias livres e correções ---------------------------------------------------

MAXIMO = 200.0


def _op():
    from . import operacoes                      # operacoes importa este módulo
    return operacoes


def _parede(p, ident):
    w = p.parede(ident)
    if w is None:
        raise _op().ErroOperacao("Escolha uma parede.")
    return w


DOBRA = math.radians(45)           # até este desvio, na ponta, a outra parede é continuação e não canto
QUASE_PARALELA = 0.087             # seno de 5 graus: no meio da parede, abaixo disto não há o que medir


def _dobra(w, v, ux, uy, extremos):
    """Se ``v`` continua a parede numa das pontas dela (com pouco desvio), a faixa que a emenda ocupa."""
    perto = max(w.espessura, v.espessura) / 2 + juncoes.MESMO_PONTO
    pontas = ((v.x1, v.y1), (v.x2, v.y2))
    for s, sentido in ((extremos[0], 1), (extremos[1], -1)):        # sentido: da ponta para dentro da parede
        x, y = w.x1 + ux * s, w.y1 + uy * s
        for i, (a, b) in enumerate(pontas):
            if math.hypot(a - x, b - y) > perto:
                continue
            outra = pontas[1 - i]
            c = math.hypot(outra[0] - a, outra[1] - b)
            cosseno = -sentido * (ux * (outra[0] - a) + uy * (outra[1] - b)) / c
            desvio = math.acos(min(max(cosseno, -1.0), 1.0))        # 0: segue reto
            if desvio < DOBRA:
                meia = v.espessura / 2 * math.tan(desvio / 2)
                return s - meia, s + meia
    return None


def ocupados(p, parede_id, ignorar=None) -> list:
    """Faixas, na coordenada desta parede, que não servem de vão: além das pontas, as faces das paredes que chegam
    ou cruzam e as outras esquadrias. Trechos alinhados e encostados contam como a mesma parede. Em encontro
    inclinado, vale onde a face da outra corta o eixo; uma continuação com pouco desvio quase não ocupa nada."""
    w = _parede(p, parede_id)
    ux, uy, _ = geo.eixo(w)
    trechos = geo.trechos_da_parede(p.paredes, w)
    ini = min(min(s0, s1) for _, s0, s1 in trechos.values())
    fim = max(max(s0, s1) for _, s0, s1 in trechos.values())
    faixas = [(-math.inf, ini), (fim, math.inf)]
    for v in p.paredes_do(w.pav):
        if v.id in trechos:
            continue
        emenda = _dobra(w, v, ux, uy, (ini, fim))
        if emenda is not None:
            faixas.append(emenda)
            continue
        vx, vy, outro = geo.eixo(v)
        den = ux * vy - uy * vx                  # seno do ângulo entre as duas
        if abs(den) < QUASE_PARALELA:
            continue
        dx, dy = v.x1 - w.x1, v.y1 - w.y1
        s = (dx * vy - dy * vx) / den            # onde os eixos se cruzam: ao longo desta...
        t = (dx * uy - dy * ux) / den            # ... e ao longo da outra
        alcance = (w.espessura / 2 + juncoes.FOLGA_FACE) / max(abs(den), 0.5)
        meia = v.espessura / 2 / abs(den)
        if -alcance <= t <= outro + alcance and ini - meia - alcance <= s <= fim + meia + alcance:
            faixas.append((s - meia, s + meia))
    for o in p.aberturas:
        if o.parede in trechos and o.id != ignorar:
            _, s0, s1 = trechos[o.parede]
            centro = s0 + (o.centro if s1 >= s0 else -o.centro)
            faixas.append((centro - o.largura / 2, centro + o.largura / 2))
    return faixas


def na_peca(p, parede_id, centro, largura):
    """(trecho, centro nele, invertido) onde o vão cabe inteiro, para um ``centro`` na coordenada da parede dada;
    None se ele cairia na emenda entre dois trechos ou fora deles."""
    w = _parede(p, parede_id)
    trechos = geo.trechos_da_parede(p.paredes, w)
    for ident, (_, s0, s1) in sorted(trechos.items(), key=lambda x: x[0] != w.id):
        if min(s0, s1) - 1e-6 <= centro - largura / 2 and centro + largura / 2 <= max(s0, s1) + 1e-6:
            return ident, (centro - s0 if s1 >= s0 else s0 - centro), s1 < s0
    return None


def _vizinhas(faixas, s):
    """(fim do obstáculo antes de ``s``, começo do obstáculo depois de ``s``)."""
    antes = max(hi for lo, hi in faixas if lo + hi < 2 * s)
    depois = min(lo for lo, hi in faixas if lo + hi >= 2 * s)
    return antes, depois


def distancias(p, parede_id, centro, largura, ignorar=None):
    """(livre antes, livre depois) do vão, face a face. Negativo: o vão invade o obstáculo."""
    antes, depois = _vizinhas(ocupados(p, parede_id, ignorar), centro)
    return centro - largura / 2 - antes, depois - centro - largura / 2


def cabe(p, parede_id, centro, largura, ignorar=None) -> bool:
    return min(distancias(p, parede_id, centro, largura, ignorar)) >= -1e-6


def _conferir_distancia(valor):
    if not isinstance(valor, (int, float)) or not 0 < valor <= MAXIMO:
        raise _op().ErroOperacao("A distância vai de pouco mais que zero a 200 m.")


def _na_distancia(antes, depois, do_comeco: bool, largura, valor) -> float:
    _conferir_distancia(valor)
    if valor + largura > depois - antes + 1e-6:
        raise _op().ErroOperacao(f"O vão não cabe a essa distância: há {depois - antes:.2f} m livres."
                                 .replace(".", ",", 1))
    return antes + valor + largura / 2 if do_comeco else depois - valor - largura / 2


def centro_a_distancia(p, parede_id, s_cursor, largura, valor, ignorar=None) -> float:
    """Centro do vão a ``valor`` livre do obstáculo mais próximo do cursor."""
    antes, depois = _vizinhas(ocupados(p, parede_id, ignorar), s_cursor)
    return _na_distancia(antes, depois, s_cursor - antes <= depois - s_cursor, largura, valor)


def mudar_distancia(p, abertura_id, qual: str, valor) -> None:
    """``qual``: "antes" | "depois". A esquadria desliza; a largura não muda."""
    ab = p.abertura(abertura_id)
    antes, depois = _vizinhas(ocupados(p, ab.parede, ab.id), ab.centro)
    centro = _na_distancia(antes, depois, qual == "antes", ab.largura, valor)
    peca = na_peca(p, ab.parede, centro, ab.largura)
    if peca is None:
        raise _op().ErroOperacao("O vão cairia na emenda entre dois trechos: junte-os antes com «Unir cantos».")
    destino, local, invertido = peca
    deslizar(p, abertura_id, destino, local)
    if invertido:                                         # o outro trecho corre ao contrário: o desenho fica igual
        ab.lado, ab.dobradica = -ab.lado, "fim" if ab.dobradica == "inicio" else "inicio"


def deslizar(p, abertura_id, parede_id, centro, lado=None) -> None:
    """Move a esquadria ao longo da parede ou para outra do mesmo pavimento (aí vale o ``lado`` pedido)."""
    ops = _op()
    ab = p.abertura(abertura_id)
    ops._livre(p, ab)
    destino = _parede(p, parede_id)
    if destino.pav != p.parede(ab.parede).pav:
        raise ops.ErroOperacao("A esquadria só passa para uma parede do mesmo pavimento.")
    if destino.id != ab.parede and lado in (1, -1):
        ab.lado, mudou_lado = lado, ab.lado
    else:
        mudou_lado = None
    antiga, velho = ab.parede, ab.centro
    ab.parede, ab.centro = destino.id, float(centro)
    try:
        ops._validar_abertura(p, ab)
        if not cabe(p, destino.id, ab.centro, ab.largura, ab.id):
            raise ops.ErroOperacao("A esquadria não cabe ali: invadiria uma parede ou outra esquadria.")
    except ops.ErroOperacao:
        ab.parede, ab.centro = antiga, velho              # sem o Desfazer por fora, também não muda nada
        if mudou_lado is not None:
            ab.lado = mudou_lado
        raise


EIXOS = ("horizontal", "vertical")   # «horizontal»: troca esquerda e direita da planta; «vertical»: cima e baixo


def o_que_inverte(w, eixo: str) -> str:
    """O que muda na esquadria para a imagem dela sair espelhada naquele sentido da planta. Numa parede inclinada
    vale o sentido mais próximo (a 45 graus, como a horizontal)."""
    ux, uy, _ = geo.eixo(w)
    deitada = abs(ux) >= abs(uy) - 1e-9
    return "dobradica" if deitada == (eixo == "horizontal") else "lado"


def pode_espelhar(p, ab, eixo: str) -> str:
    """O que inverter; recusa se o modelo for igual dos dois lados naquele sentido."""
    m, o_que = modelo_de(ab), o_que_inverte(p.parede(ab.parede), eixo)
    if not (m.usa_dobradica if o_que == "dobradica" else m.usa_lado):
        raise _op().ErroOperacao(f"«{m.rotulo}» ({ab.id}) é igual dos dois lados nesse sentido: não há o que "
                                 "espelhar.")
    return o_que


def inverter(p, abertura_id, o_que: str) -> None:
    ab = p.abertura(abertura_id)
    _op()._livre(p, ab)
    if o_que == "lado":
        ab.lado = -ab.lado
    elif o_que == "dobradica":
        ab.dobradica = "fim" if ab.dobradica == "inicio" else "inicio"
    else:
        raise _op().ErroOperacao("Só se inverte o lado ou a dobradiça.")


# -- interruptor atrás da folha (critério de projeto do programa, não é regra de norma) ---

def interruptores_atras(p) -> list:
    """[(interruptor, porta)]: na face para onde a porta abre, além da ombreira da dobradiça, a até uma largura
    de folha dela, na mesma parede ou em trecho alinhado. Parede que faz canto não é verificada."""
    saida = []
    interruptores = [e for e in p.elementos if e.tipo in ("interruptor", "interruptor_tomada") and e.parede]
    if not interruptores:
        return saida
    for ab in p.aberturas:
        if ab.tipo != "porta":
            continue
        nome = modelo_de(ab).id
        if nome not in ("1_folha", "2_folhas"):
            continue
        w = p.parede(ab.parede)
        ini, fim = ab.centro - ab.largura / 2, ab.centro + ab.largura / 2
        folha = ab.largura / 2 if nome == "2_folhas" else ab.largura
        faixas = ocupados(p, w.id, ab.id)                  # a folha não passa de uma divisória ou de outro vão
        zonas = []
        if nome == "2_folhas" or ab.dobradica == "inicio":
            barreira = max((alto for _, alto in faixas if alto <= ini + 1e-6), default=-math.inf)
            zonas.append((max(ini - folha, barreira), ini))
        if nome == "2_folhas" or ab.dobradica == "fim":
            barreira = min((baixo for baixo, _ in faixas if baixo >= fim - 1e-6), default=math.inf)
            zonas.append((fim, min(fim + folha, barreira)))
        trechos = None
        for e in interruptores:
            if e.parede == w.id:
                onde, face = e.t, e.lado
            else:
                trechos = geo.trechos_da_parede(p.paredes, w) if trechos is None else trechos
                if e.parede not in trechos:
                    continue
                _, s0, s1 = trechos[e.parede]
                sentido = 1 if s1 >= s0 else -1
                onde, face = s0 + sentido * e.t, e.lado * sentido
            if face == ab.lado and any(de - 1e-6 <= onde <= ate + 1e-6 for de, ate in zonas):
                saida.append((e.id, ab.id))
    return saida
