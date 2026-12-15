# SPDX-License-Identifier: GPL-3.0-or-later
"""Cálculo elétrico, sem Qt. Critérios: seções 6, 7 e 7A do documento de projeto."""
from .circuitos import Aviso, Circuito, Config, ResultadoCircuito, dimensionar_circuito  # noqa: F401
from .quadros import Quadro, ResultadoProjeto, TabelaDemanda, calcular  # noqa: F401
