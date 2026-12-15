import sys, inspect; sys.path.insert(0, "C:/temp/ClashBIM"); d = sys.argv[1]
from clashbim.io.ifc import load_ifc
from clashbim.clash.engine import ClashTest, run_test, Selector
from clashbim.clash.rules import Rule
from clashbim.project import save_project
a, b = load_ifc(d + "/casa.ifc"), load_ifc(d + "/viga.ifc")
t = ClashTest("Elétrica x Estrutura", Rule(), Rule())
r = run_test(t, a.elements + b.elements); print(len(r))
save_project(d + "/r.clashbim", [a, b], [t], {t.name: r}, [])
