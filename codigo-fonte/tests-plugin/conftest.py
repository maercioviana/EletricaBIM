"""Carrega o plugin Elétrica fora do IngeTrazo, com Qt sem janela e um modelo mínimo."""
import os
import sys
import types

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PLUGIN = os.environ.get("PLUGIN_ELETRICA") or os.path.join(
    os.environ["APPDATA"], "IngeTrazo", "plugins", "eletrica")
sys.path.insert(0, PLUGIN)


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def montar(qapp):
    """montar([(carga, tensao), ...]) -> PainelCircuitos real sobre um modelo com um quadro e uma TUE por circuito."""
    def _montar(cargas, nf="Trifásico"):
        import catalogo
        import catalogo_extra
        import circ_ui

        def grupo(dados):
            malha = types.SimpleNamespace(faces=[], edges=[], vertices=[])
            return types.SimpleNamespace(d=dados, xform=None, mesh=malha, children=[])
        grupos = [grupo({"id": "quadro", "params": {"nome_qd": "QD-1", "fases": nf}})]
        for k, (carga, tensao) in enumerate(cargas, 1):
            grupos.append(grupo({"id": "tomada_alta", "params": {
                "potencia": carga, "tensao": str(tensao), "tipo_circuito": "TUE", "circuito": f"C{k}"}}))
        scene = types.SimpleNamespace(groups=grupos, plugin_data={}, selection=set())
        app = types.SimpleNamespace(viewport=types.SimpleNamespace(
            scene=scene, update=lambda: None, flash_status=lambda *a: None))
        ctx = types.SimpleNamespace(dados=lambda g: g.d, cat=catalogo, extra=catalogo_extra)
        return circ_ui.PainelCircuitos(ctx, app)
    return _montar


@pytest.fixture(autouse=True)
def _destruir_janelas():
    """Destrói janelas sem mãe enquanto o QApplication existe (evita violação de acesso no encerramento)."""
    yield
    from PySide6.QtWidgets import QApplication
    import shiboken6
    if QApplication.instance():
        for w in QApplication.topLevelWidgets():
            if shiboken6.isValid(w):
                shiboken6.delete(w)
