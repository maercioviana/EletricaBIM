import sys,time,os; os.environ["QT_QPA_PLATFORM"]="offscreen"; os.environ["QT_QPA_FONTDIR"]="C:/Windows/Fonts"
from pathlib import Path
from PySide6.QtWidgets import QApplication; a=QApplication([])
from eletricabim.arquivos import ebim; from eletricabim.modelo.catalogo import Catalogo
from eletricabim.interface.janela import JanelaPrincipal
S=Path(sys.argv[1])
j=JanelaPrincipal(pasta_dados=S/"jd",pasta_local=S/"jl"); j.resize(1366,690); j.show()
j.abrir_arquivo("exemplo/casa-exemplo.ebim"); a.processEvents()
for nome,f in (("iso",j.vistas.nova_isometrica),("persp",j.vistas.nova_perspectiva)):
    f(); a.processEvents(); a.processEvents()
    v=j.vista_desenho
    r=[]
    for g in (10,20,30):
        v._previa={"giro":225.0+g}; i=time.perf_counter(); v.atualizar(); v.grab(); r.append(round(time.perf_counter()-i,3))
    v._previa={}; v.atualizar(); a.processEvents()
    print(nome,r); j.grab().save(str(S/f"{nome}.png"))
for t in ("Editar","Importar/Exportar","Propriedades","Início"):
    j.faixa.setCurrentIndex(j.faixa.abas().index(t)); a.processEvents(); j.grab().save(str(S/f"aba_{t.replace(chr(47),chr(45))}.png"))
j.assistente.atualizar(); j.doca_assistente.show(); a.processEvents(); j.doca_assistente.grab().save(str(S/"assistente.png")); d=j.troca.tabela_de_formatos(); d.show(); a.processEvents(); d.grab().save(str(S/"formatos.png"))
j.confirmar_descarte=lambda:True; j.close()
