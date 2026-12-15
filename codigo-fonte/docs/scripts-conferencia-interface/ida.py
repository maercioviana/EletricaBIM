import sys,time,json; from pathlib import Path
S=Path(sys.argv[1]); S.mkdir(exist_ok=True)
from eletricabim.arquivos import ebim,modelo3d as m,receber as r; from eletricabim.modelo.catalogo import Catalogo; from eletricabim.modelo.projeto import Projeto
cat=Catalogo.carregar()[0]; p=ebim.abrir("exemplo/casa-exemplo.ebim"); L=m.pecas(p,cat); print(len(L),m.resumo(L))
for e,f in (("obj",m.salvar_obj),("stl",m.salvar_stl),("glb",m.salvar_glb),("igz",m.salvar_igz)):
    f(L,S/f"a.{e}"); print(e,(S/f"a.{e}").stat().st_size)
m.salvar_ifc(p,L,S/"a.ifc"); m.salvar_dxf(p,cat,S/"a.dxf")
import ifcopenshell,ifcopenshell.validate as V; lg=V.json_logger(); V.validate(ifcopenshell.open(str(S/"a.ifc")),lg); print("ifc erros",len(lg.statements),[x.get("message","")[:200] for x in lg.statements[:3]])
from ezdxf import recover; print("dxf",len(recover.readfile(S/"a.dxf")[1].errors))
for f,fn in (("a.ifc",r.ler_ifc),("a.igz",r.ler_igz)):
    q=Projeto.novo(); print(f,r.lancar(q,fn(S/f),"x")); print(len(p.paredes),len(p.aberturas),"->",len(q.paredes),len(q.aberturas))
    print("de novo",r.lancar(q,fn(S/f),"x"), len(q.fundos))
print(sorted((round(w.x1,2),round(w.y1,2),round(w.x2,2),round(w.y2,2)) for w in p.paredes)[:6]); q=Projeto.novo(); r.lancar(q,r.ler_ifc(S/"a.ifc"),"x"); print(sorted((round(w.x1,2),round(w.y1,2),round(w.x2,2),round(w.y2,2)) for w in q.paredes)[:6]); print(q.aberturas[:2],p.aberturas[:2])
for f in ("000 a1.igz","teste 01 estrutcalc.igz"):
    q=Projeto.novo(); print(f, r.lancar(q,r.ler_igz("C:/Users/MAERCIO/Documents/"+f),"x"),[ (v.nome,v.cota) for v in q.pavimentos])
