# SPDX-License-Identifier: GPL-3.0-or-later
"""Vistas na janela principal: criar, abrir, fechar, duplicar, excluir e colocar nas pranchas."""
from __future__ import annotations

import datetime
from pathlib import Path

from PySide6.QtWidgets import QInputDialog

from ..arquivos import pdf
from ..arquivos.ebim import PROIBIDOS
from ..desenho import folha as desenho_folha
from ..desenho import pintor_qt
from ..modelo import carimbo as mc
from ..modelo import faces
from ..modelo import pranchas as pr
from ..modelo import vistas
from . import ferramentas
from .pranchas_ui import lugar_para_janela

AJUDA = ("Vista: arraste para deslocar e use a roda para aproximar. O que ela mostra se ajusta na barra e no painel; "
         "para desenhar, volte à planta.")
AJUDA_3D = ("Vista: arraste para deslocar e use a roda para aproximar. Para girar o modelo, ligue «Orbitar» ou arraste com "
            "Shift e o botão do meio.")
NOVA = "nova"                     # destino «prancha nova»


class ControleVistas:
    def __init__(self, janela):
        self.janela = janela

    @property
    def projeto(self):
        return self.janela.doc.projeto

    def _existe(self, ident) -> bool:
        return any(v.id == ident for v in self.projeto.vistas)

    def _alvo(self, ident):
        """A vista pedida ou a aberta; None (com aviso) se não houver."""
        self.janela.guardar_digitado()
        ident = ident or self.janela.vista_aberta
        if ident and self._existe(ident):
            return ident
        self.janela.mensagem.setText("Abra uma vista antes (aba Vistas ou navegador).")
        return None

    def _executar(self, descricao, fn):
        saida = []
        ok = self.janela.aplicar(descricao, lambda p: saida.append(fn(p)))
        return ok, saida[0] if ok else None

    # -- abas (não entram no desfazer) --
    def abrir(self, ident):
        j = self.janela
        j.guardar_digitado()
        if not self._existe(ident):
            return
        if j.vista_aberta != ident:
            j.vista.selecionar_ferramenta()
            j.vista.selecao = []
            if ident not in j.vistas_abertas:
                j.vistas_abertas.append(ident)
            j.prancha_ativa = None
            j.vista_aberta = ident
            j.vista_desenho.preparar()
        j.atualizar_tudo()
        em_3d = vistas.vista(self.projeto, ident).tipo in vistas.EM_3D
        j.mensagem.setText(AJUDA_3D if em_3d else AJUDA)

    def fechar(self, ident=None):
        j = self.janela
        j.guardar_digitado()
        ident = ident or j.vista_aberta
        if ident not in j.vistas_abertas:
            return
        j.vistas_abertas.remove(ident)
        if j.vista_aberta == ident:
            j.pranchas.voltar_a_planta()
        else:
            j.atualizar_tudo()

    # -- mudanças --
    def _nova(self, tipo):
        self.janela.guardar_digitado()
        ok, ident = self._executar(f"Nova vista ({vistas.TIPOS[tipo]})",
                                   lambda p: vistas.nova(p, tipo, p.pavimento_ativo).id)
        if ok:
            self.abrir(ident)
        return ident

    def nova_isometrica(self):
        return self._nova("isometrica")

    def nova_perspectiva(self):
        return self._nova("perspectiva")

    def nova_planta(self):
        return self._nova("planta")

    # -- elevações: o clique na planta escolhe a face --
    def _apontar(self, ferramenta):
        j = self.janela
        j.guardar_digitado()
        j.pranchas.voltar_a_planta()
        j.vista.usar(ferramenta(j.vista))

    def apontar_parede(self):
        self._apontar(ferramentas.ElevacaoDeParede)

    def apontar_ambiente(self):
        self._apontar(ferramentas.ElevacoesDoAmbiente)

    # -- o edifício: fachadas e cortes --
    def fachadas(self) -> list:
        """Frente, fundos, esquerda e direita num só passo de desfazer; abre a da frente."""
        self.janela.guardar_digitado()
        ok, novas = self._executar("Fachadas", vistas.fachadas)
        if not ok:
            return []
        self.abrir(novas[0])
        return novas

    def apontar_corte(self, ident=None):
        """Três cliques na planta; com ``ident``, traça de novo a linha daquele corte."""
        self._apontar(lambda v: ferramentas.CortePorCliques(v, ident or None))

    def corte(self, a, b, lado_ponto, ident=None):
        """Cria o corte (ou muda a linha dele) e abre a aba. Devolve o id, ou None."""
        self.janela.guardar_digitado()

        def fn(p):
            if ident:
                vistas.alterar(p, ident, opcoes=vistas.linha_de_corte(a, b, lado_ponto))
                return ident
            return vistas.novo_corte(p, a, b, lado_ponto).id
        ok, feito = self._executar("Traçar corte" if ident else "Nova vista (Corte)", fn)
        if ok:
            self.abrir(feito)
        return feito

    def elevacao(self, parede_id, lado, t=None):
        """A elevação de uma face; abre a aba. Devolve o id da vista, ou None."""
        self.janela.guardar_digitado()
        ok, ident = self._executar("Nova vista (Elevação)", lambda p: vistas.nova(
            p, "elevacao", p.pavimento_ativo, opcoes={"parede": parede_id, "lado": lado, "t": t}).id)
        if ok:
            self.abrir(ident)
        return ident

    def elevacoes_do_ambiente(self, ponto) -> list:
        """Uma elevação por face do ambiente que contém o ponto, num só passo de desfazer; abre a primeira."""
        self.janela.guardar_digitado()
        achadas = faces.faces_do_ambiente(self.projeto, self.projeto.pavimento_ativo, ponto)
        if not achadas:
            self.janela.mensagem.setText("Não há ambiente fechado por paredes nesse ponto.")
            return []

        def fn(p):
            return [vistas.nova(p, "elevacao", p.pavimento_ativo,
                                opcoes={"parede": w, "lado": lado, "t": t}).id for w, lado, t in achadas]
        ok, novas = self._executar("Elevações do ambiente", fn)
        if not ok:
            return []
        self.abrir(novas[0])
        return novas

    def duplicar(self, ident=None):
        ident = self._alvo(ident)
        if not ident:
            return None
        ok, nova = self._executar("Duplicar vista", lambda p: vistas.duplicar(p, ident).id)
        if ok:
            self.abrir(nova)
        return nova

    def renomear(self, nome=None, ident=None) -> bool:
        ident = self._alvo(ident)
        if not ident:
            return False
        if nome is None:
            nome, ok = QInputDialog.getText(self.janela, "Renomear vista", "Nome:",
                                            text=vistas.vista(self.projeto, ident).nome)
            if not ok:
                return False
        return self._executar("Renomear vista", lambda p: vistas.alterar(p, ident, nome=nome))[0]

    def excluir(self, ident=None):
        ident = self._alvo(ident)
        if not ident:
            return
        alvo = vistas.vista(self.projeto, ident)
        em = vistas.usos(self.projeto, ident)
        texto = f"Excluir a vista «{alvo.nome}»?"
        if em:
            texto += (" Ela está nas pranchas " + ", ".join(f"«{x}»" for x in em)
                      + ", e as janelas que a mostram serão retiradas.")
        if self.janela.perguntar_confirmacao("Excluir vista", texto + " (Dá para desfazer.)"):
            self._executar("Excluir vista", lambda p: vistas.excluir(p, ident))

    def exportar_pdf(self, ident=None) -> bool:
        """PDF só com o desenho da vista, numa escala escolhida."""
        ident = self._alvo(ident)
        if not ident:
            return False
        j = self.janela
        escala = j.perguntar_escala(50)
        if escala is None:
            return False
        pagina = desenho_folha.pagina_da_vista(self.projeto, j.catalogo, ident, pintor_qt.medir, escala)
        if pagina.avisos:
            j.mensagem.setText("O PDF não foi gerado: " + " ".join(a.texto for a in pagina.avisos))
            return False
        base = "".join("-" if c in PROIBIDOS else c for c in vistas.vista(self.projeto, ident).nome).strip()
        caminho = j.perguntar_salvar("PDF da vista", f"{base or 'vista'}.pdf", "PDF (*.pdf)")
        if not caminho:
            return False
        if Path(caminho).suffix.lower() != ".pdf":
            caminho = f"{caminho}.pdf"
        try:
            pdf.exportar([pagina], self.projeto.recursos, caminho)
        except pdf.ErroPdf as e:
            j.mostrar_erro(str(e))
            return False
        j.mensagem.setText(f"PDF gravado: {caminho}. Para a escala valer, imprima em 100 % (sem ajustar à página).")
        return True

    # -- pranchas --
    def colocar(self, prancha_id=None, vista_id=None):
        """Põe a vista numa prancha («nova»: cria uma). Sem destino, pergunta. Devolve o id da janela."""
        vista_id = self._alvo(vista_id)
        if not vista_id:
            return None
        if prancha_id is None:
            prancha_id = self.janela.perguntar_prancha_destino()
            if prancha_id is None:
                return None
        j = self.janela
        base = self.projeto.pranchas[-1] if self.projeto.pranchas else None

        def fn(p):
            destino = prancha_id
            if destino == NOVA:
                mc.iniciar(p, datetime.date.today().strftime("%d/%m/%Y"))
                destino = j.pranchas.criar_como(p, base)
            retangulo, reserva = lugar_para_janela(p, pr.prancha(p, destino))
            return destino, pr.nova_janela(p, destino, vista_id, retangulo, reserva).id
        ok, saida = self._executar("Colocar vista na prancha", fn)
        if not ok:
            return None
        destino, janela_id = saida
        j.pranchas.ativar(destino)
        j.vista_prancha.selecionar(janela_id)
        return janela_id

    def inserir(self, vista_id=None):
        """Na prancha aberta: escolhe uma vista e a coloca."""
        j = self.janela
        j.guardar_digitado()
        aberta = j.prancha_ativa
        if not aberta:
            j.mensagem.setText("Abra a prancha que vai receber a vista.")
            return None
        if not self.projeto.vistas:
            j.mensagem.setText("Ainda não há vista: crie uma na aba Vistas.")
            return None
        if vista_id is None:
            vista_id = j.perguntar_vista()
            if vista_id is None:
                return None
        return self.colocar(aberta, vista_id)
