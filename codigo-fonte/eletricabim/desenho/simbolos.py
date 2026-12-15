# SPDX-License-Identifier: GPL-3.0-or-later
"""Símbolos 2D da ABNT NBR 5444 (cancelada em 2014 sem substituta brasileira, e ainda a usada em projeto predial).

Conferidos contra as tabelas reproduzidas em material de aula da UFV, não contra o texto da norma. O que a norma não
tem (USB, Wi-Fi, solar, dimmer…) usa, quando dá, o símbolo dela com um acréscimo.

Primitivas: ("L", pontos) linha; ("P", pontos, preenchido) polígono; ("C", cx, cy, r, preenchido) círculo;
("A", cx, cy, r, a0, a1) arco em graus. Coordenadas relativas ao tamanho do símbolo (±0,5); +y para fora da parede,
que fica em y = -0,5. Uma linha com terceiro campo é traço de letra: ele diz o centro, e a letra não gira com a parede.
"""
import math


def _ret(w, h, cx=0.0, cy=0.0):
    return [(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)]


_TRACOS = {"P": [[(-1, -1), (-1, 1), (.5, 1), (1, .5), (.5, 0), (-1, 0)]],
           "M": [[(-1, -1), (-1, 1), (0, -.2), (1, 1), (1, -1)]],
           "I": [[(0, -1), (0, 1)]],
           "A": [[(-1, -1), (0, 1), (1, -1)], [(-.6, -.3), (.6, -.3)]],
           "E": [[(1, 1), (-1, 1), (-1, -1), (1, -1)], [(-1, 0), (.6, 0)]],
           "D": [[(-1, -1), (-1, 1), (.2, 1), (1, .3), (1, -.3), (.2, -1), (-1, -1)]]}


def _letras(texto, cx=0.0, cy=0.0, h=0.3):
    passo = h * 0.85
    x0 = cx - passo * (len(texto) - 1) / 2
    return [("L", [(x0 + k * passo + x * h * 0.3, cy + y * h / 2) for x, y in linha], (cx, cy))
            for k, letra in enumerate(texto) for linha in _TRACOS[letra]]


def _setor(cx, cy, r, a0, a1):
    """Meio círculo cheio, fechado pela corda."""
    return ("P", [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / 16)),
                   cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / 16))) for k in range(17)], True)


# -- tomadas: triângulo com a base para a parede; vazio, meio cheio ou cheio conforme a altura ------

def nivel_da_tomada(altura) -> str:
    """Baixa (0,30 m), média (1,30 m) ou alta (2,00 m): a mais próxima das alturas da norma."""
    return min((("baixa", 0.3), ("média", 1.3), ("alta", 2.0)), key=lambda x: abs(x[1] - altura))[0]


def _triangulo(nivel, cx=0.0, k=1.0):
    def q(x, y):
        return cx + x * k, y * k
    prims = [("L", [(cx, -0.5), q(0, -0.28)]), ("P", [q(-0.28, -0.28), q(0.28, -0.28), q(0, 0.36)], nivel == "alta")]
    if nivel == "média":
        prims.append(("P", [q(0, -0.28), q(0.28, -0.28), q(0, 0.36)], True))
    return prims


def _tomada(p=None, altura=0.3):
    p = p or {}
    prims = _triangulo(nivel_da_tomada(float(p.get("altura", altura))))
    if p.get("local") == "Piso":
        prims = [("P", _ret(0.9, 0.6), False), ("P", [(-0.3, -0.22), (-0.3, 0.22), (0.32, 0)], False)]
    elif p.get("local") == "Externa com tampa":
        prims.append(("A", 0, 0, 0.46, 20, 160))
    if p.get("fase_fase"):                                    # tomada fase/fase: dois traços
        prims += [("L", [(-0.32, y), (0.32, y)]) for y in (-0.1, 0.04)]
    if p.get("acessorio") == "USB":
        prims.append(("P", _ret(0.16, 0.1, 0.38, 0.2), True))
    return prims


# -- interruptores: círculo vazio (simples), cheio (paralelo) ou meio cheio (intermediário) ---------

def _interruptor(p=None, cx=0.0, r=0.24):
    p = p or {}
    funcao, n = p.get("funcao", "Simples"), int(p.get("teclas", 1))
    prims = [("C", cx, 0, r, funcao == "Paralelo")]
    if funcao == "Intermediário":
        return prims + [_setor(cx, 0, r, 90, 270)]
    if funcao == "Dimmer":
        return prims + [("L", [(cx - 0.34, -0.34), (cx + 0.34, 0.34)]),
                        ("L", [(cx + 0.16, 0.34), (cx + 0.34, 0.34), (cx + 0.34, 0.16)])]
    if funcao == "Simples" and n == 2:
        prims.append(("L", [(cx, -r), (cx, r)]))
    elif funcao == "Simples" and n > 2:
        prims += [("L", [(cx, 0), (cx + r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))])
                  for a in (90, 210, 330)]
    return prims


def _interruptor_tomada(p=None):
    nivel = nivel_da_tomada(float((p or {}).get("altura", 1.1)))
    return [*_interruptor(p, -0.24, 0.2), ("L", [(-0.24, -0.2), (-0.24, -0.42), (0.24, -0.42)]),
            *_triangulo(nivel, 0.24, 0.8)]


# -- pontos de força, comandos automáticos e especiais --------------------------------

def _circulo_com(*tracos, r=0.36):
    return [("C", 0, 0, r, False), *tracos]


def _forca(p=None):
    if (p or {}).get("aparelho") in ("Bomba", "Portão"):      # motor
        return [("P", _ret(0.64, 0.6), False), ("P", _ret(0.18, 0.86), False), *_letras("M", 0.44, 0.36, 0.24)]
    return [("P", _ret(0.7, 0.7), False), ("P", [(0.08, 0.3), (-0.18, -0.02), (0.0, -0.02), (-0.08, -0.3),
                                                 (0.18, 0.04), (0.0, 0.04)], True)]


# -- luminárias: círculo no teto, círculo com haste na parede; o modelo entra como acréscimo --------

def _refletor(r):
    """Círculo cheio com outro vazado dentro: um só polígono, com um corte sem largura ligando os dois."""
    def volta(cx, raio, sentido):
        return [(cx - raio * math.cos(k * math.pi / 12), sentido * raio * math.sin(k * math.pi / 12)) for k in range(25)]
    return [("P", volta(0, r, 1) + volta(-r * 0.4, r * 0.5, -1), True)]


_MODELOS_DE_TETO = {
    "Plafon": [("C", 0, 0, 0.4, False), ("C", 0, 0, 0.06, True)],
    "Lustre": [("C", 0, 0, 0.36, False), *[("C", x, y, 0.07, True) for x, y in
                                           ((0.36, 0), (-0.36, 0), (0, 0.36), (0, -0.36))]],
    "Pendente": [("C", 0, 0, 0.34, False), ("L", [(0, 0.34), (0, 0.5)])],
    "Tubular LED": [("P", _ret(0.96, 0.32), False), ("C", 0, 0, 0.1, False)],
    "Spot embutido": [("C", 0, 0, 0.4, False), ("C", 0, 0, 0.29, False)],
    "Trilho": [("L", [(-0.48, 0), (0.48, 0)]), *[("C", x, -0.12, 0.12, False) for x in (-0.3, 0.0, 0.3)]],
    "Fita LED": [("L", [(-0.48, 0), (0.48, 0)]), *[("C", x, 0, 0.05, True) for x in (-0.36, -0.12, 0.12, 0.36)]],
}


def _luz(p=None):
    return _MODELOS_DE_TETO.get((p or {}).get("modelo"), [("C", 0, 0, 0.4, False)])


def _arandela(p=None):
    haste, modelo = ("L", [(0, -0.5), (0, -0.3)]), (p or {}).get("modelo")
    if modelo == "Refletor":
        return [haste, *_refletor(0.3)]
    if modelo == "Poste de jardim":
        return [("C", 0, 0.2, 0.26, False), ("L", [(0, -0.06), (0, -0.46)]), ("L", [(-0.1, -0.36), (0.1, -0.16)]),
                ("L", [(-0.1, -0.16), (0.1, -0.36)])]
    extra = {
        "Arandela externa": [("A", 0, 0, 0.42, 30, 150)],
        "Balizador": [("P", _ret(0.28, 0.12), True)],
        "Luminária de piso": [("P", _ret(0.78, 0.78), False)],
        "Fita LED": [("C", x, 0, 0.05, True) for x in (-0.17, 0.0, 0.17)],
    }
    return [haste, ("C", 0, 0, 0.3, False), *extra.get(modelo, [])]


def _painel(p=None):
    prims = [("P", _ret(0.8, 0.8), False), ("C", 0, 0, 0.18, False)]
    return prims if (p or {}).get("instalacao") == "Sobrepor" else [*prims, ("C", 0, 0, 0.09, False)]


def _ventilador(p=None):
    prims = [("C", 0, 0, 0.42, False), ("C", 0, 0, 0.07, True)]
    for a in (90, 210, 330):
        prims.append(("P", [(0, 0), (0.34 * math.cos(math.radians(a - 16)), 0.34 * math.sin(math.radians(a - 16))),
                            (0.34 * math.cos(math.radians(a + 16)), 0.34 * math.sin(math.radians(a + 16)))], False))
    if (p or {}).get("luz") == "Sem luz":
        return prims
    return prims + [("C", 0, 0, 0.16, False)]


SIGLAS_DE_APARELHO = {"Chuveiro": "CH", "Torneira elétrica": "TE", "Cooktop": "CK", "Aquecedor": "AQ",
                      "Ar-condicionado": "AC", "Bomba": "BB", "Portão": "PT"}

SIMBOLOS = {
    "forca": _forca,
    "interruptor_tomada": _interruptor_tomada,
    "sensor": lambda p=None: [("P", _ret(0.94, 0.5), False), *_letras("IAP")],
    "fotocelula": lambda p=None: [("A", 0, 0.02, 0.32, 0, 180), ("P", _ret(0.64, 0.1, 0, -0.03), False),
                                  ("L", [(0, -0.08), (0, -0.4)]), ("L", [(-0.2, -0.4), (0.2, -0.4)])],
    "minuteria": lambda p=None: _circulo_com(*_letras("M", h=0.34)),
    "pulsador": lambda p=None: _circulo_com(("C", 0, 0, 0.07, True), ("L", [(0, -0.5), (0, -0.26)]), r=0.26),
    "campainha": lambda p=None: _circulo_com(("A", 0, 0.22, 0.16, 0, 180), ("L", [(0, -0.5), (0, -0.24)]), r=0.24),
    "inteligente": lambda p=None: [*_interruptor(r=0.2), ("A", 0, 0.1, 0.24, 45, 135), ("A", 0, 0.1, 0.36, 45, 135)],
    "controle_ventilador": lambda p=None: [("P", _ret(0.6, 0.6), False), ("L", [(-0.2, -0.2), (0.2, 0.2)]),
                                           ("C", 0, 0, 0.08, False)],
    "ventilador": _ventilador,
    "emergencia": lambda p=None: [("L", [(0, -0.5), (0, -0.34)]), ("C", 0, 0, 0.34, False),
                                  _setor(0, 0, 0.34, -45, 135)],
    "tomada": lambda p=None: _tomada(p, 0.3),
    "tomada_m": lambda p=None: _tomada(p, 1.3),
    "tomada_a": lambda p=None: _tomada(p, 2.0),
    "interruptor": _interruptor,
    "luz": _luz,
    "painel": _painel,
    "arandela": _arandela,
    "quadro": lambda p=None: [("P", _ret(1.0, 0.45), True)],
    "caixa": lambda p=None: _circulo_com(*_letras("P", h=0.36), r=0.34),
    "caixa_telefone": lambda p=None: [("P", _ret(1.0, 0.45), False)]
    + [("L", [(x - 0.2, -0.225), (x + 0.2, 0.225)]) for x in (-0.3, -0.1, 0.1, 0.3)],
    "rj45": lambda p=None: [("P", [(-0.38, -0.3), (0.38, -0.3), (0, 0.38)], True)],
    "patch": lambda p=None: [("P", _ret(1.0, 0.3), False)] + [("L", [(x, -0.15), (x, 0.15)]) for x in (-0.3, -0.1, 0.1, 0.3)],
    "rack": lambda p=None: [("P", _ret(0.7, 0.9), False)] + [("L", [(-0.3, y), (0.3, y)]) for y in (-0.25, 0.0, 0.25)],
    "ap": lambda p=None: [("C", 0, -0.2, 0.07, True), ("A", 0, -0.2, 0.28, 40, 140), ("A", 0, -0.2, 0.42, 40, 140),
                          ("A", 0, -0.2, 0.28, 220, 320), ("A", 0, -0.2, 0.42, 220, 320)],
    "cftv": lambda p=None: [("P", _ret(0.5, 0.4, -0.15, 0), False), ("P", [(0.1, 0), (0.42, 0.25), (0.42, -0.25)], True)],
    "medidor": lambda p=None: [("P", _ret(1.0, 0.5), False), *_letras("MED", h=0.28)],
    "padrao": lambda p=None: [("P", _ret(0.9, 0.65), False), ("C", 0, 0, 0.2, False)],
    "inversor": lambda p=None: [("P", _ret(0.95, 0.65), False), ("L", [(-0.475, -0.325), (0.475, 0.325)])],
    "bateria": lambda p=None: [("P", _ret(0.95, 0.5), False), ("P", _ret(0.12, 0.1, -0.25, 0.3), True), ("P", _ret(0.12, 0.1, 0.25, 0.3), False)],
    "controlador": lambda p=None: [("P", _ret(0.9, 0.55), False), ("L", [(-0.3, -0.15), (-0.15, 0.15), (0, -0.15), (0.15, 0.15), (0.3, -0.15)])],
    "stringbox": lambda p=None: [("P", _ret(0.7, 0.8), False), ("L", [(-0.2, -0.2), (0.2, -0.05)]), ("L", [(-0.2, 0.1), (0.2, 0.25)])],
    "dps": lambda p=None: [("P", _ret(0.6, 0.8), False), ("L", [(0.12, 0.28), (-0.12, 0.02), (0.12, -0.02), (-0.12, -0.28)])],
    "terra": lambda p=None: [("L", [(0, 0.45), (0, 0.0)]), ("L", [(-0.4, 0.0), (0.4, 0.0)]),
                             ("L", [(-0.27, -0.15), (0.27, -0.15)]), ("L", [(-0.13, -0.3), (0.13, -0.3)])],
    "bep": lambda p=None: [("P", _ret(0.9, 0.25), False)] + [("L", [(x, 0.125), (x, 0.3)]) for x in (-0.3, 0, 0.3)],
    "captor": lambda p=None: [("C", 0, 0, 0.3, False), ("L", [(-0.5, 0), (0.5, 0)]), ("L", [(0, -0.5), (0, 0.5)])],
    "duto": lambda p=None: [("L", [(-0.45, 0), (0.45, 0)])],
    "utp": lambda p=None: [("L", [(-0.45, 0), (0.45, 0)])],
    "cc": lambda p=None: [("L", [(-0.45, 0), (0.45, 0)])],
    "ramal": lambda p=None: [("L", [(-0.45, 0), (0.45, 0)])],
    "descida": lambda p=None: [("L", [(-0.45, 0), (0.45, 0)])],
    "anel": lambda p=None: [("L", [(-0.45, 0), (0.45, 0)])],
    "malha": lambda p=None: [("L", [(-0.45, 0), (0.45, 0)])],
    "fv": lambda p=None: [("P", _ret(0.9, 0.6), False), ("L", [(-0.3, -0.3), (-0.3, 0.3)]), ("L", [(0.0, -0.3), (0.0, 0.3)]),
                          ("L", [(0.3, -0.3), (0.3, 0.3)]), ("L", [(-0.45, 0), (0.45, 0)])],
}


def primitivas(nome: str, params=None):
    f = SIMBOLOS.get(nome)
    if f is None:
        return [("C", 0, 0, 0.35, False)]
    try:
        return f(params)
    except TypeError:
        return f()


def prims_solar(p: dict):
    """Pegada dos módulos (metros) de um arranjo fotovoltaico, centrada na origem do elemento."""
    lin, col = int(p["linhas"]), int(p["colunas"])
    w, h = float(p["larg_modulo"]), float(p["alt_modulo"])
    t = math.radians(float(p["inclinacao"]))
    hp, gap = h * math.cos(t), 0.02
    prims = []
    for r in range(lin):
        for k in range(col):
            x0 = (k - (col - 1) / 2) * (w + gap) - w / 2
            y0 = r * (hp + 0.35)
            prims.append(("P", [(x0, y0), (x0 + w, y0), (x0 + w, y0 + hp), (x0, y0 + hp)], False))
            prims.append(("L", [(x0, y0), (x0 + w, y0 + hp)]))
    return prims
