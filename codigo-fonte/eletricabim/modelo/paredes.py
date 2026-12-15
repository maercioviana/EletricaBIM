# SPDX-License-Identifier: GPL-3.0-or-later
"""Edição de paredes. Chamar dentro de ``Documento.executar``: uma recusa no meio não deixa nada mudado.

Nada é apagado: porta, janela ou ponto que ficaria sem parede recusa a operação, dizendo qual.
Esquerda é a do sentido (x1, y1) → (x2, y2) da parede; ``lado`` +1 é a esquerda."""
from __future__ import annotations

import copy
import math

from . import esquadrias
from . import geometria as geo
from . import juncoes
from . import linha_parede
from . import operacoes as op
from .operacoes import COMPRIMENTO_MINIMO, ErroOperacao
from .projeto import Abertura, Ambiente, Eixo, Elemento, Laje, Parede, Pilar, Sapata, Viga

PARALELAS = 1e-6           # seno do ângulo abaixo do qual duas linhas são paralelas


def _parede(p, ident) -> Parede:
    w = p.parede(ident)
    if w is None:
        raise ErroOperacao("Escolha uma parede.")
    return w


def _ponto_em(w, s):
    ux, uy, _ = geo.eixo(w)
    return w.x1 + ux * s, w.y1 + uy * s


def _ao_longo(w, ponto) -> float:
    ux, uy, _ = geo.eixo(w)
    return (ponto[0] - w.x1) * ux + (ponto[1] - w.y1) * uy


def _cruzamento(w, a, b):
    """Distância ao longo de ``w`` onde o eixo dela cruza a reta ``a``-``b``; None se paralelas."""
    ux, uy, _ = geo.eixo(w)
    vx, vy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(vx, vy)
    vx, vy = vx / n, vy / n
    den = ux * vy - uy * vx
    if abs(den) < PARALELAS:
        return None
    return ((a[0] - w.x1) * vy - (a[1] - w.y1) * vx) / den


def dividir(p, cat, parede_id, ponto):
    """(id do começo, que é o original; id do resto)."""
    w = _parede(p, parede_id)
    op._livre(p, w)
    s, comprimento = _ao_longo(w, ponto), geo.comprimento(w)
    if not COMPRIMENTO_MINIMO <= s <= comprimento - COMPRIMENTO_MINIMO:
        raise ErroOperacao("Clique a mais de 5 cm de cada ponta da parede.")
    aberturas = [o for o in p.aberturas if o.parede == w.id]
    for o in aberturas:
        if abs(o.centro - s) < o.largura / 2 - 1e-6:
            raise ErroOperacao(f"A divisão cairia no meio de {op.nome_do_item(o)}.")
    corte = _ponto_em(w, s)
    resto = Parede(p.novo_id("w"), w.pav, corte[0], corte[1], w.x2, w.y2, w.espessura, w.altura, w.camada, w.tipo)
    vao = [o for o in aberturas if o.centro > s]
    pontos = [e for e in p.elementos if e.parede == w.id and e.t > s]
    for item in vao + pontos:
        op._livre(p, item)
    w.x2, w.y2 = corte
    p.paredes.append(resto)
    for o in vao:
        o.parede, o.centro = resto.id, o.centro - s
    for e in pontos:
        e.parede, e.t = resto.id, e.t - s
    op.levar_elevacoes(p, w.id, lambda lado, t: (resto.id, lado, t - s) if t is not None and t > s
                       else (w.id, lado, t))
    return w.id, resto.id


def _mover_ate(p, w, s, clique) -> bool:
    """Leva uma ponta de ``w`` à distância ``s``. Dentro da parede, apara o lado que não foi clicado; fora,
    prolonga a ponta mais próxima. Devolve False se ela já termina ali."""
    comprimento = geo.comprimento(w)
    if abs(s) < 1e-6 or abs(s - comprimento) < 1e-6:
        return False
    if 0 < s < comprimento:
        indice = 1 if _ao_longo(w, clique) < s else 0
    else:
        indice = 1 if s > comprimento else 0
    sobra = s if indice == 1 else comprimento - s
    if sobra < COMPRIMENTO_MINIMO:
        raise ErroOperacao("A parede ficaria curta demais.")
    op.mover_ponta(p, w.id, indice, _ponto_em(w, s))
    return True


def aparar_estender(p, cat, referencia_id, parede_id, clique) -> None:
    """Apara ou prolonga a parede até o **eixo** da referência (parede ou eixo). ``clique``: o trecho que fica."""
    w = _parede(p, parede_id)
    ref = p.parede(referencia_id) or p.eixo(referencia_id)
    if ref is None or ref.id == w.id:
        raise ErroOperacao("Escolha como referência outra parede ou um eixo.")
    a, b = (ref.x1, ref.y1), (ref.x2, ref.y2)
    s = _cruzamento(w, a, b)
    if s is None:
        raise ErroOperacao("A parede e a referência são paralelas.")
    if not isinstance(ref, Eixo):                                # parede: o encontro tem de cair nela
        onde = _ao_longo(ref, _ponto_em(w, s))
        folga = ref.espessura / 2 + w.espessura / 2 + geo.FOLGA_ALINHADO
        if not -folga <= onde <= geo.comprimento(ref) + folga:
            raise ErroOperacao("A referência não alcança o ponto de encontro. Para fazer um canto, use «Unir cantos».")
    if not _mover_ate(p, w, s, clique):
        raise ErroOperacao("A parede já termina na referência.")


def _juntar_alinhadas(p, a, b) -> str:
    """Uma só parede (a primeira), com tudo o que havia nas duas no mesmo lugar da planta."""
    ux, uy, comprimento = geo.eixo(a)
    s = geo._na_reta(a, b)
    lo, hi = sorted(s)
    if lo > comprimento + geo.FOLGA_ALINHADO or hi < -geo.FOLGA_ALINHADO:
        raise ErroOperacao("As paredes alinhadas não se tocam. Estenda uma até a outra antes.")
    if abs(a.altura - b.altura) > 1e-6 or abs(a.espessura - b.espessura) > 1e-6:
        raise ErroOperacao("Paredes alinhadas só se unem com as mesmas medidas (espessura e altura).")
    inicio, fim = min(0.0, lo), max(comprimento, hi)
    invertida = s[1] < s[0]
    de_a = [o for o in p.aberturas if o.parede == a.id], [e for e in p.elementos if e.parede == a.id]
    de_b = [o for o in p.aberturas if o.parede == b.id], [e for e in p.elementos if e.parede == b.id]
    op._livre(p, a)
    op._livre(p, b)
    for item in de_b[0] + de_b[1]:
        op._livre(p, item)
    antes = op._cotas(p)

    def em_a(t):                                                 # distância em b → distância em a
        return s[0] + (-t if invertida else t)
    for o in de_a[0]:
        o.centro -= inicio
    for e in de_a[1]:
        e.t -= inicio
    for o in de_b[0]:
        o.parede, o.centro = a.id, em_a(o.centro) - inicio
        if invertida:
            o.lado, o.dobradica = -o.lado, "fim" if o.dobradica == "inicio" else "inicio"
    for e in de_b[1]:
        e.parede, e.t = a.id, em_a(e.t) - inicio
        if invertida:
            e.lado = -e.lado
    op.levar_elevacoes(p, a.id, lambda lado, t: (a.id, lado, None if t is None else t - inicio))
    op.levar_elevacoes(p, b.id, lambda lado, t: (a.id, -lado if invertida else lado,
                                                 None if t is None else em_a(t) - inicio))
    x, y = a.x1, a.y1
    a.x1, a.y1 = x + ux * inicio, y + uy * inicio
    a.x2, a.y2 = x + ux * fim, y + uy * fim
    if a.tipo != b.tipo:
        a.tipo = ""
    p.paredes = [w for w in p.paredes if w.id != b.id]
    for o in [o for o in p.aberturas if o.parede == a.id]:
        op._validar_abertura(p, o)
    op._reancorar(p, a)
    op._acompanhar_eletrodutos(p, antes)
    return a.id


def unir(p, cat, a_id, clique_a, b_id, clique_b):
    """Canto: apara ou prolonga as duas (devolve None). Alinhadas e encostadas: viram uma (devolve o id)."""
    a, b = _parede(p, a_id), _parede(p, b_id)
    if a.id == b.id or a.pav != b.pav:
        raise ErroOperacao("Escolha duas paredes diferentes do mesmo pavimento.")
    sa = _cruzamento(a, (b.x1, b.y1), (b.x2, b.y2))
    if sa is None:
        if geo._na_reta(a, b) is None:
            raise ErroOperacao("Paredes paralelas não se encontram.")
        return _juntar_alinhadas(p, a, b)
    sb = _cruzamento(b, (a.x1, a.y1), (a.x2, a.y2))
    _mover_ate(p, a, sa, clique_a)
    _mover_ate(p, b, sb, clique_b)
    return None


# -- deslocar mantendo as ligações ------------------------------------------------

MAXIMO = 200.0             # m: distâncias e comprimentos acima disto são engano de digitação


def _normal(w):
    ux, uy, _ = geo.eixo(w)
    return -uy, ux


def _paralela(w, v) -> bool:
    ux, uy, _ = geo.eixo(w)
    vx, vy, _ = geo.eixo(v)
    return abs(ux * vy - uy * vx) < 1e-3


def _pontas(w):
    return (w.x1, w.y1), (w.x2, w.y2)


def _no_corpo(ponto, w) -> bool:
    """A ponta de outra parede chega no meio de ``w`` (no eixo ou até a face, como nas junções)."""
    s, comprimento = _ao_longo(w, ponto), geo.comprimento(w)
    nx, ny = _normal(w)
    fora = abs((ponto[0] - w.x1) * nx + (ponto[1] - w.y1) * ny)
    return (fora <= w.espessura / 2 + juncoes.FOLGA_FACE
            and juncoes.MESMO_PONTO < s < comprimento - juncoes.MESMO_PONTO)


def _ligacoes(p, w):
    """(chegam, atravessadas): ``chegam`` = [(parede, índice da ponta dela, ponta de w ou None se no meio)];
    ``atravessadas`` = {ponta de w: [paredes em cujo meio ela chega]}."""
    chegam, atravessadas = [], {0: [], 1: []}
    for v in p.paredes_do(w.pav):
        if v.id == w.id:
            continue
        cantos = set()
        for j, q in enumerate(_pontas(v)):
            canto = next((i for i, e in enumerate(_pontas(w)) if math.dist(q, e) <= juncoes.MESMO_PONTO), None)
            if canto is not None:
                cantos.add(canto)
                chegam.append((v, j, canto))
            elif _no_corpo(q, w):
                chegam.append((v, j, None))
        for i, e in enumerate(_pontas(w)):
            if i not in cantos and _no_corpo(e, v):
                atravessadas[i].append(v)
    return chegam, atravessadas


def _ninguem_fica_solto(p, v, a, b, ignorar) -> None:
    """Recusa se, com as pontas novas ``a``-``b``, alguma parede apoiada no meio de ``v`` ficaria sem apoio."""
    comprimento = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / comprimento, (b[1] - a[1]) / comprimento
    for t in p.paredes_do(v.pav):
        if t.id in ignorar or t.id == v.id:
            continue
        for q in _pontas(t):
            if not _no_corpo(q, v):
                continue
            s = (q[0] - a[0]) * ux + (q[1] - a[1]) * uy
            if not -juncoes.MESMO_PONTO <= s <= comprimento + juncoes.MESMO_PONTO:
                raise ErroOperacao(f"A parede {t.id} encosta na parede {v.id} e ficaria solta, abrindo uma fresta. "
                                   "Mova-a ou apague-a antes.")


def _encontro(a, b, v):
    """Ponto em que a reta ``a``-``b`` cruza o eixo de ``v``."""
    s = _cruzamento(v, a, b)
    return None if s is None else _ponto_em(v, s)


def deslocar(p, cat, parede_id, distancia) -> None:
    """Desloca a parede de lado (positivo: para a esquerda). As que chegam nela esticam ou encolhem no próprio
    alinhamento; a ponta dela que chega no meio de outra desliza sobre essa outra. O que não puder ficar sem
    fresta recusa a operação."""
    w = _parede(p, parede_id)
    if not isinstance(distancia, (int, float)) or not 1e-6 < abs(distancia) <= MAXIMO:
        raise ErroOperacao("Distância inválida para deslocar a parede.")
    op._livre(p, w)
    ux, uy, _ = geo.eixo(w)
    nx, ny = _normal(w)
    dx, dy = nx * distancia, ny * distancia
    velha = _pontas(w)
    nova = [(x + dx, y + dy) for x, y in velha]
    chegam, atravessadas = _ligacoes(p, w)
    if any(_paralela(w, v) for v, _, _ in chegam):
        raise ErroOperacao("Há um trecho alinhado encostado nesta parede: deslocar só um abriria um degrau. "
                           "Use «Unir cantos» nos dois antes.")
    destinos: dict = {0: [], 1: []}
    esticar = []                                            # (vizinha, índice, ponto novo, ponta de w ou None)
    for v, j, canto in chegam:
        antes, depois = _encontro(*velha, v), _encontro(*nova, v)
        q = _pontas(v)[j]
        alvo = (q[0] + depois[0] - antes[0], q[1] + depois[1] - antes[1])     # mantém a folga até a face
        esticar.append((v, j, alvo, canto))
        if canto is not None:
            destinos[canto].append((velha[canto][0] + depois[0] - antes[0],
                                    velha[canto][1] + depois[1] - antes[1]))
    for i, outras in atravessadas.items():
        for h in outras:
            if _paralela(w, h):
                continue
            antes, depois = _encontro(*velha, h), _encontro(*nova, h)
            alvo = (velha[i][0] + depois[0] - antes[0], velha[i][1] + depois[1] - antes[1])
            folga = h.espessura / 2 + juncoes.FOLGA_FACE
            if not -folga <= _ao_longo(h, depois) <= geo.comprimento(h) + folga:
                raise ErroOperacao(f"A ponta passaria do fim da parede {h.id}, abrindo uma fresta.")
            destinos[i].append(alvo)
    finais = []
    for i in (0, 1):
        if not destinos[i]:
            finais.append(nova[i])
        elif any(math.dist(destinos[i][0], d) > juncoes.MESMO_PONTO for d in destinos[i][1:]):
            raise ErroOperacao("As paredes ligadas a uma das pontas deixariam de se encontrar.")
        else:
            finais.append(destinos[i][0])
    a, b = finais
    if math.dist(a, b) < COMPRIMENTO_MINIMO or (b[0] - a[0]) * ux + (b[1] - a[1]) * uy <= 0:
        raise ErroOperacao("A parede ficaria curta demais ou invertida.")
    for v, j, alvo, canto in esticar:
        outra = _pontas(v)[1 - j]
        vx, vy = _pontas(v)[j][0] - outra[0], _pontas(v)[j][1] - outra[1]
        if (math.dist(alvo, outra) < COMPRIMENTO_MINIMO
                or (alvo[0] - outra[0]) * vx + (alvo[1] - outra[1]) * vy <= 0):
            raise ErroOperacao(f"A parede ligada {v.id} ficaria curta demais ou invertida.")
    movidas = {w.id} | {v.id for v, _, _, _ in esticar}
    for v, j, alvo, _ in esticar:                          # ninguém que se apoia nela pode ficar pendurado
        pontas = list(_pontas(v))
        pontas[j] = alvo
        _ninguem_fica_solto(p, v, *pontas, movidas)
    for v, j, alvo, canto in esticar:                      # o encontro no meio precisa continuar dentro de w
        if canto is None:
            s = (alvo[0] - a[0]) * ux + (alvo[1] - a[1]) * uy
            if not -juncoes.MESMO_PONTO <= s <= math.dist(a, b) + juncoes.MESMO_PONTO:
                raise ErroOperacao(f"A parede {v.id} ficaria além do fim desta, abrindo uma fresta.")

    # o que está na parede vai junto: translação pura, sem escorregar quando a ponta dela anda no eixo
    antes_pontos = op._cotas(p)
    novo = math.dist(a, b)

    def nova_distancia(t):
        x, y = velha[0][0] + ux * t + dx, velha[0][1] + uy * t + dy
        return (x - a[0]) * ux + (y - a[1]) * uy
    aberturas = [o for o in p.aberturas if o.parede == w.id]
    pontos = [e for e in p.elementos if e.parede == w.id]
    fora = [o for o in aberturas if not o.largura / 2 - 1e-6 <= nova_distancia(o.centro) <= novo - o.largura / 2 + 1e-6]
    fora += [e for e in pontos if not -1e-6 <= nova_distancia(e.t) <= novo + 1e-6]
    if fora:
        raise ErroOperacao("A parede ficaria sem o trecho onde estão: "
                           + ", ".join(op.nome_do_item(i) for i in fora) + ".")
    for item in aberturas + pontos:
        op._livre(p, item)
    for o in aberturas:
        o.centro = nova_distancia(o.centro)
    for e in pontos:
        e.t = nova_distancia(e.t)
    op.levar_elevacoes(p, w.id, lambda lado, t: (w.id, lado,
                                                 None if t is None else min(max(nova_distancia(t), 0.0), novo)))
    (w.x1, w.y1), (w.x2, w.y2) = a, b
    for o in aberturas:
        op._validar_abertura(p, o)
    op._reancorar(p, w)
    op._acompanhar_eletrodutos(p, antes_pontos)
    for v, j, alvo, _ in esticar:
        op.mover_ponta(p, v.id, j, alvo)


def vaos_livres(p, parede_id) -> dict:
    """{+1 | -1: (distância face a face, id) | None}: a paralela mais próxima, de frente, de cada lado."""
    w = _parede(p, parede_id)
    nx, ny = _normal(w)
    comprimento = geo.comprimento(w)
    achados: dict = {1: None, -1: None}
    for v in p.paredes_do(w.pav):
        if v.id == w.id or not _paralela(w, v):
            continue
        s = sorted(_ao_longo(w, q) for q in _pontas(v))
        if min(comprimento, s[1]) - max(0.0, s[0]) <= juncoes.MESMO_PONTO:
            continue
        afastamento = (v.x1 - w.x1) * nx + (v.y1 - w.y1) * ny
        livre = abs(afastamento) - (w.espessura + v.espessura) / 2
        if livre < -1e-6 or abs(afastamento) <= juncoes.MESMO_PONTO:
            continue
        lado = 1 if afastamento > 0 else -1
        if achados[lado] is None or livre < achados[lado][0]:
            achados[lado] = (livre, v.id)
    return achados


def alinhar(p, cat, parede_id, ref_a, ref_b, clique_face) -> None:
    """Desloca a parede até a face (ou o eixo) clicado coincidir com a reta de referência."""
    w = _parede(p, parede_id)
    nx, ny = _normal(w)
    if math.dist(ref_a, ref_b) < 1e-6 or _cruzamento(w, ref_a, ref_b) is not None:
        raise ErroOperacao("Só é possível alinhar com uma linha paralela à parede.")

    def afastamento(q):
        return (q[0] - w.x1) * nx + (q[1] - w.y1) * ny
    clicado = min((-w.espessura / 2, 0.0, w.espessura / 2), key=lambda c: abs(afastamento(clique_face) - c))
    distancia = afastamento(ref_a) - clicado
    if abs(distancia) <= 1e-6:
        raise ErroOperacao("A parede já está alinhada com a referência.")
    deslocar(p, cat, parede_id, distancia)


def mudar_comprimento(p, cat, parede_id, comprimento, ponta: int = 1) -> None:
    """Move a ponta final (1) ou a inicial (0). Num canto, a parede vizinha acompanha."""
    w = _parede(p, parede_id)
    if not isinstance(comprimento, (int, float)) or not COMPRIMENTO_MINIMO <= comprimento <= MAXIMO:
        raise ErroOperacao("Comprimento inválido (de 5 cm a 200 m).")
    ux, uy, atual = geo.eixo(w)
    delta = comprimento - atual
    if abs(delta) <= 1e-6:
        return
    sinal = 1 if ponta == 1 else -1
    fim = _pontas(w)[ponta]
    alvo = (fim[0] + ux * delta * sinal, fim[1] + uy * delta * sinal)
    chegam, atravessadas = _ligacoes(p, w)
    cantos = [v for v, _, canto in chegam if canto == ponta]
    if atravessadas[ponta]:
        raise ErroOperacao("Essa ponta chega no meio de outra parede: para mudar o comprimento, desloque aquela.")
    if cantos:
        v = cantos[0]
        if _paralela(w, v):
            raise ErroOperacao("Há um trecho alinhado encostado nessa ponta. Use «Unir cantos» nos dois antes.")
        vx, vy = _normal(v)
        deslocar(p, cat, v.id, delta * sinal * (ux * vx + uy * vy))          # ela leva esta junto
        return
    for v, j, canto in chegam:                                # ninguém pode ficar sem onde encostar
        if canto is None:
            s = _ao_longo(w, _pontas(v)[j])
            if (ponta == 1 and s > comprimento) or (ponta == 0 and s < -delta):
                raise ErroOperacao(f"A parede {v.id} ficaria sem onde encostar.")
    op.mover_ponta(p, w.id, ponta, alvo)


# -- paralela e espelhar ----------------------------------------------------------

def paralela(p, parede_id, distancia, lado: int, medida: str = "livre") -> str:
    """Parede paralela do lado dado (+1 esquerda). ``livre``: a distância é o vão entre as faces; ``eixo``: entre
    os eixos. Não leva portas, janelas nem pontos."""
    w = _parede(p, parede_id)
    if medida not in ("livre", "eixo") or lado not in (1, -1):
        raise ErroOperacao("Escolha o lado e como medir a distância.")
    if not isinstance(distancia, (int, float)) or not 0 < distancia <= MAXIMO:
        raise ErroOperacao("Distância inválida para a parede paralela.")
    afastamento = distancia + (w.espessura if medida == "livre" else 0.0)
    if afastamento < COMPRIMENTO_MINIMO:
        raise ErroOperacao("Distância pequena demais: as paredes ficariam sobrepostas.")
    nx, ny = _normal(w)
    dx, dy = nx * afastamento * lado, ny * afastamento * lado
    nova = op.nova_parede(p, w.pav, (w.x1 + dx, w.y1 + dy), (w.x2 + dx, w.y2 + dy), w.espessura, w.altura, w.tipo)
    return nova.id


def _reflexao(a, b):
    """(função que reflete um ponto na reta a-b, ângulo da reta em graus)."""
    if math.dist(a, b) < COMPRIMENTO_MINIMO:
        raise ErroOperacao("Indique dois pontos diferentes para o eixo de espelhamento.")
    ux, uy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ux, uy)
    ux, uy = ux / n, uy / n

    def f(x, y):
        t = (x - a[0]) * ux + (y - a[1]) * uy
        return 2 * (a[0] + ux * t) - x, 2 * (a[1] + uy * t) - y
    return f, math.degrees(math.atan2(uy, ux))


_ESPELHAVEIS = (Parede, Elemento, Ambiente, Eixo, Pilar, Sapata, Viga, Laje)


def espelhar_no_lugar(p, cat, ids, eixo: str) -> None:
    """Espelha como se vê na planta. Só esquadrias: cada uma fica no mesmo vão. Com outros itens: tudo vai para o
    outro lado do centro da seleção, sem criar cópia; a esquadria de uma parede selecionada vai com ela."""
    if eixo not in esquadrias.EIXOS:
        raise ErroOperacao("Espelhar na horizontal ou na vertical.")
    itens = [i for i in (p.item(x) for x in dict.fromkeys(ids)) if i is not None]
    vaos = [i for i in itens if isinstance(i, Abertura)]
    outros = [i for i in itens if isinstance(i, _ESPELHAVEIS)]
    selecionadas = {i.id for i in outros if isinstance(i, Parede)}
    soltos = [o for o in vaos if o.parede not in selecionadas]
    if not outros:
        if not soltos:
            raise ErroOperacao("Selecione o que espelhar.")
        feitos = [(o.id, esquadrias.pode_espelhar(p, o, eixo)) for o in soltos]   # confere todas antes de mudar
        for o in soltos:
            op._livre(p, o)
        for ident, o_que in feitos:
            esquadrias.inverter(p, ident, o_que)
        return
    if soltos:
        raise ErroOperacao(f"{op.nome_do_item(soltos[0]).capitalize()} está numa parede fora da seleção: selecione "
                           "a parede também, ou espelhe só as esquadrias.")
    pontos = [q for i in outros for q in
              (((i.x1, i.y1), (i.x2, i.y2)) if isinstance(i, (Parede, Eixo, Viga))
               else i.pontos if isinstance(i, Laje) else ((i.x, i.y),))]
    k = 0 if eixo == "horizontal" else 1
    meio = (min(q[k] for q in pontos) + max(q[k] for q in pontos)) / 2
    reta = ((meio, 0.0), (meio, 1.0)) if k == 0 else ((0.0, meio), (1.0, meio))
    espelhar(p, cat, [i.id for i in outros], *reta, manter=False)


def espelhar(p, cat, ids, a, b, manter: bool = True) -> list:
    """Reflete os itens na reta a-b. Com ``manter``, cria cópias (as esquadrias vão com a parede; os pontos
    ficam sem circuito; eletrodutos e comandos não são copiados). Sem ``manter``, move os itens."""
    itens = [p.item(i) for i in dict.fromkeys(ids)]
    itens = [i for i in itens if isinstance(i, _ESPELHAVEIS)]
    if not itens:
        raise ErroOperacao("Selecione paredes, pontos, ambientes, eixos ou peças de estrutura para espelhar.")
    f, alfa = _reflexao(a, b)
    paredes_ids = {i.id for i in itens if isinstance(i, Parede)}

    def angulo(velho):                       # o +y do símbolo continua apontando para o lado refletido
        return (2 * alfa - velho + 180.0) % 360.0
    if not manter:
        for i in itens:
            op._livre(p, i)
        presos = [e for e in p.elementos if e.parede in paredes_ids]
        vaos = [o for o in p.aberturas if o.parede in paredes_ids]
        for item in presos + vaos:
            op._livre(p, item)
        levados = {e.id for e in presos} | {i.id for i in itens if isinstance(i, Elemento)}
        for item in presos + vaos:           # refletir troca esquerda e direita
            item.lado = -item.lado
        for ident in paredes_ids:
            op.levar_elevacoes(p, ident, lambda lado, t, w=ident: (w, -lado, t))
        for i in itens:
            if isinstance(i, Elemento) and i.parede not in paredes_ids:
                i.angulo = angulo(i.angulo)
            elif isinstance(i, (Pilar, Sapata)):    # a seção é simétrica: só o giro se reflete
                i.angulo = (2 * alfa - i.angulo) % 360.0
        for d in p.eletrodutos:
            if d.origem in levados and d.destino in levados and d.curva is not None:
                d.curva = [[t, -s] for t, s in d.curva]
        op._transformar(p, cat, [i.id for i in itens], f, 0.0)
        return [i.id for i in itens]

    novos: dict = {}
    paredes_novas: dict = {}
    for w in (i for i in itens if isinstance(i, Parede)):
        a2, b2 = f(w.x1, w.y1), f(w.x2, w.y2)
        if not linha_parede.trechos_que_faltam(p, w.pav, a2, b2, w.espessura):
            continue                        # o reflexo cai sobre parede que já existe (a do eixo): não duplica
        n = op.nova_parede(p, w.pav, a2, b2, w.espessura, w.altura, w.tipo)
        paredes_novas[w.id] = novos[w.id] = n.id
        for o in [o for o in p.aberturas if o.parede == w.id]:
            op.nova_abertura(p, n.id, o.tipo, o.centro, o.largura, o.altura, o.peitoril, -o.lado, o.dobradica,
                             o.modelo)
    for i in itens:
        if isinstance(i, Parede):
            continue
        if isinstance(i, Eixo):
            novos[i.id] = op.novo_eixo(p, f(i.x1, i.y1), f(i.x2, i.y2)).id
            continue
        if isinstance(i, (Pilar, Sapata)):
            novos[i.id] = op.copiar_peca(p, i, *f(i.x, i.y), 2 * alfa - i.angulo).id
            continue
        if isinstance(i, (Viga, Laje)):
            novos[i.id] = op.copiar_linear(p, i, f).id
            continue
        c = copy.deepcopy(i)
        c.id = p.novo_id("e" if isinstance(i, Elemento) else "m")
        c.camada = op._camada_nova(p, i.camada)
        c.x, c.y = f(i.x, i.y)
        if isinstance(c, Elemento):
            c.automatico = False                      # a cópia é da pessoa: o lançamento não a apaga
            for k in op.LIMPAR_NA_COPIA:
                if k in c.params:
                    c.params[k] = ""
            c.angulo = angulo(i.angulo)
            if i.parede in paredes_novas:
                c.parede, c.lado = paredes_novas[i.parede], -i.lado
                c.x, c.y, c.angulo = geo.pose_na_parede(p.parede(c.parede), c.t, c.lado)
            else:
                op._assentar(p, cat, c)
            p.elementos.append(c)
        else:
            p.ambientes.append(c)
        novos[i.id] = c.id
    return [novos[i.id] for i in itens if i.id in novos]
