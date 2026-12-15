import os, subprocess, sys, tempfile, time
from pathlib import Path
from eletricabim.arquivos import ebim, suite, receber
from eletricabim.modelo.catalogo import Catalogo
t = Path(tempfile.mkdtemp(prefix="vivo"))
reg = t/"reg"; reg.mkdir()
env = dict(os.environ, INGETRAZO_AI_REGISTRY=str(reg), APPDATA=str(t), LOCALAPPDATA=str(t), PYTHONDONTWRITEBYTECODE="1", QT_QPA_PLATFORM="offscreen")
env.pop("PYTHONPATH", None)
sv = subprocess.Popen([r"C:/temp/ArchBIM/.venv/Scripts/python.exe", "main.py", "--server"], cwd=sys.argv[1], env=env, stdout=open(t/"log","w"), stderr=subprocess.STDOUT)
try:
    docs = []
    for _ in range(60):
        time.sleep(1); docs = suite.documentos(sys.argv[2], reg)
        if docs: break
    print(docs, [f.name for f in reg.iterdir()])
    if not docs: print((t/"log").read_text()[-1500:]); sys.exit(1)
    p = ebim.abrir("exemplo/casa-exemplo.ebim"); cat = Catalogo.carregar()[0]
    for k in (1, 2):                     # a segunda troca o grupo, não soma
        suite.enviar_ao_vivo(p, cat, docs[0], t)
        r = suite._pedir(docs[0].porta, "run_python", 60, instance_id=docs[0].instancia, document_id=docs[0].ident, args={"code": "print([(g.name, len(getattr(g,'children',[]) or [])) for g in groups])"})
        print(k, r["stdout"].strip()[:300], r["error"])
    f = suite.receber_ao_vivo(docs[0], t)
    o = receber.ler_igz(f); print(f.name, f.stat().st_size, {k: len(v) for k, v in vars(o).items() if isinstance(v, list)})
finally:
    sv.terminate(); sv.wait(20)
