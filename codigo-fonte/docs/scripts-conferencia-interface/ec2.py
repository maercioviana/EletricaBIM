import sys; from pathlib import Path
from eletricabim.arquivos import receber, modelo3d, ebim
from eletricabim.modelo.projeto import Projeto; from eletricabim.modelo.catalogo import Catalogo
S = Path(sys.argv[1])
for n in ("ed", "mo"):
    p = Projeto.novo(); print(n, receber.lancar(p, receber.ler_ecalc(S/f"{n}.ecalc"), n), len(p.pilares), len(p.vigas), len(p.lajes), len(p.pavimentos))
p = ebim.abrir("exemplo/casa-exemplo.ebim"); modelo3d.salvar_ifc(p, modelo3d.pecas(p, Catalogo.carregar()[0]), S/"casa.ifc")
