# SPDX-License-Identifier: GPL-3.0-or-later
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# sem tela o Qt não enxerga fonte nenhuma, e o texto do PDF sairia vazio
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))


@pytest.fixture(scope="session")
def catalogo():
    from eletricabim.modelo.catalogo import Catalogo
    cat, avisos = Catalogo.carregar()
    assert not avisos
    return cat


@pytest.fixture
def projeto():
    from eletricabim.modelo.projeto import Projeto
    return Projeto.novo()


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _destruir_janelas():
    """Destrói janelas enquanto o QApplication existe (evita violação de acesso no encerramento)."""
    yield
    import sys
    if "PySide6.QtWidgets" not in sys.modules:
        return
    import shiboken6
    from PySide6.QtWidgets import QApplication
    if QApplication.instance():
        for w in QApplication.topLevelWidgets():
            if shiboken6.isValid(w):
                shiboken6.delete(w)
