# SPDX-License-Identifier: GPL-3.0-or-later
"""Curva Bézier cúbica em planta. A forma é guardada relativa à corda A→B, [[t1, s1], [t2, s2]]:
controle = A + t·(B−A) + s·perp(B−A). Assim a curva acompanha as caixas quando elas se movem."""
from __future__ import annotations

import math

# Gauss-Legendre de 5 pontos no intervalo [-1, 1]
_GAUSS = ((0.0, 0.5688888888888889), (-0.5384693101056831, 0.4786286704993665),
          (0.5384693101056831, 0.4786286704993665), (-0.906179845938664, 0.2369268850561891),
          (0.906179845938664, 0.2369268850561891))
_PARTES = 16


def controles(a, b, curva):
    vx, vy = b[0] - a[0], b[1] - a[1]
    return tuple((a[0] + t * vx - s * vy, a[1] + t * vy + s * vx) for t, s in curva)


def relativa(a, b, c1, c2) -> list:
    """Inversa de :func:`controles`. Com as pontas coincidentes não há forma."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    l2 = vx * vx + vy * vy
    if l2 < 1e-12:
        return [[0.0, 0.0], [0.0, 0.0]]
    out = []
    for c in (c1, c2):
        wx, wy = c[0] - a[0], c[1] - a[1]
        out.append([(wx * vx + wy * vy) / l2, (wy * vx - wx * vy) / l2])
    return out


def ponto(a, c1, c2, b, t: float):
    u = 1 - t
    k = (u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t)
    return tuple(k[0] * a[i] + k[1] * c1[i] + k[2] * c2[i] + k[3] * b[i] for i in (0, 1))


def amostrar(a, c1, c2, b, n: int = 48) -> list:
    return [ponto(a, c1, c2, b, i / n) for i in range(n + 1)]


def comprimento(a, c1, c2, b) -> float:
    def velocidade(t):
        u = 1 - t
        d = [3 * u * u * (c1[i] - a[i]) + 6 * u * t * (c2[i] - c1[i]) + 3 * t * t * (b[i] - c2[i]) for i in (0, 1)]
        return math.hypot(*d)
    meia = 0.5 / _PARTES
    total = 0.0
    for k in range(_PARTES):
        centro = (2 * k + 1) * meia
        total += sum(w * velocidade(centro + meia * x) for x, w in _GAUSS) * meia
    return total


def dividir(a, c1, c2, b, t: float):
    """De Casteljau: as duas curvas que, juntas, são a original."""
    def entre(p, q):
        return tuple(p[i] + (q[i] - p[i]) * t for i in (0, 1))
    ab, bc, cd = entre(a, c1), entre(c1, c2), entre(c2, b)
    abc, bcd = entre(ab, bc), entre(bc, cd)
    m = entre(abc, bcd)
    return (tuple(a), ab, abc, m), (m, bcd, cd, tuple(b))
