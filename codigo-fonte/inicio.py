# SPDX-License-Identifier: GPL-3.0-or-later
"""Ponto de entrada do executável empacotado."""
import sys

from eletricabim.interface.app import main

sys.exit(main())
