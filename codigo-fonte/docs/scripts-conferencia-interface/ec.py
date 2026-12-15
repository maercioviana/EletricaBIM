import sys; from dataclasses import asdict
sys.path.insert(0, "C:/temp/EstrutCALC")
from estrutcalc.core import pavimento as pv, modelo_estrutural as mo
from estrutcalc.core.viga import Viga, Apoio
from estrutcalc.io import projeto as pj
v = Viga(5.0, 1e7, [Apoio(0.0, "pino"), Apoio(5.0, "rolete")], [], [])
base = ("P", v, {"b": .2, "h": .5, "d": .45}, 25.0, "CA-50", 1000.0, 500.0)
ed = pv.gerar_grade([5.0, 4.0], [4.0, 3.0], n_pavimentos=2)
pj.salvar(pj.Projeto(*base, edificio=asdict(ed)), sys.argv[1] + "/ed.ecalc")
m = mo.Modelo(); m.pavimentos[0].pilares = ed.pilares; m.pavimentos[0].vigas = ed.vigas; m.pavimentos[0].lajes = ed.lajes
pj.salvar(pj.Projeto(*base, modelo=mo.para_dict(m)), sys.argv[1] + "/mo.ecalc")
