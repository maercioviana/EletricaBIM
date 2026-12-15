import sys; from pathlib import Path
from eletricabim.arquivos import modelo3d, suite, ebim
from eletricabim.modelo.projeto import Projeto; from eletricabim.modelo.catalogo import Catalogo
from eletricabim.modelo import estrutura
S = Path(sys.argv[2]); cat = Catalogo.carregar()[0]
casa = ebim.abrir("exemplo/casa-exemplo.ebim")
if sys.argv[1] == "grava":
    w = casa.paredes[0]; p = Projeto.novo(); pav = p.pavimentos[0].id
    import inspect
    a, b = (w.x1, w.y1), (w.x2, w.y2); m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    estrutura.nova_viga(p, pav, (m[0]-1, m[1]-1), (m[0]+1, m[1]+1))
    modelo3d.salvar_ifc(p, modelo3d.pecas(p, cat), S/"viga.ifc")
else:
    for c in suite.ler_choques(casa, S/"r.clashbim"): print(c)
