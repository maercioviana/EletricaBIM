# SPDX-License-Identifier: GPL-3.0-or-later
"""Pranchas na janela principal: criar, ordenar, excluir e trocar entre a planta e a folha."""
from __future__ import annotations

import datetime
from pathlib import Path

from PySide6.QtWidgets import QInputDialog

from ..arquivos import pdf
from ..arquivos.ebim import PROIBIDOS
from ..desenho import carimbo as desenho_carimbo
from ..desenho import folha as desenho_folha
from ..desenho import pintor_qt
from ..modelo import carimbo as mc
from ..modelo import pranchas as pr

# comandos que valem na própria prancha; qualquer outro volta à planta antes
NA_PRANCHA = ("desfazer", "refazer", "salvar", "enquadrar", "orto", "grade", "snap", "selecionar", "apagar")
AJUDA = ("Prancha: clique numa janela e arraste para movê-la ou use as alças; duplo clique enquadra o desenho; "
         "Alt desliga o encaixe; Del apaga a janela.")
# avisos da folha que pedem confirmação antes de o PDF sair
CONFIRMAR = ("pavimento-removido", "texto-nao-cabe", "nao-cabe", "tabela-cortada")


def lugar_para_janela(p, folha) -> tuple:
    """(retângulo ou None, reserva) da próxima janela: a primeira ocupa a folha acima do carimbo; as seguintes
    entram menores, em escadinha."""
    _, ret, _ = desenho_carimbo.desenhar(p, folha, [], pintor_qt.medir)
    reserva = ret[3] + 2.0 if ret else 0.0
    quantas = len(pr.janelas_de(p, folha.id))
    if not quantas:
        return None, reserva
    ax, ay, aw, ah = pr.area_util(folha)
    w = max(aw / 2, pr.MINIMO_JANELA)
    h = max((ah - reserva) / 2 - pr.ESPACO_TITULO, pr.MINIMO_JANELA)
    desvio = 8.0 * quantas
    return (ax + min(desvio, aw - w), ay + min(desvio, max(ah - h, 0.0)), w, h), reserva


class ControlePranchas:
    def __init__(self, janela):
        self.janela = janela

    @property
    def projeto(self):
        return self.janela.doc.projeto

    def _guardar_digitado(self):
        self.janela.guardar_digitado()

    @staticmethod
    def criar_como(p, base, formato=None, paisagem=None) -> str:
        """Nova prancha no formato pedido, ou no de ``base``, ou A3 deitada."""
        escolhido = formato or (base.formato if base else "A3")
        deitada = paisagem if paisagem is not None else (base.paisagem if base else True)
        nova = pr.nova_prancha(p, "A3" if escolhido == pr.PERSONALIZADO else escolhido, deitada)
        if escolhido == pr.PERSONALIZADO:
            pr.alterar(p, nova.id, formato=escolhido, largura=base.largura, altura=base.altura)
        return nova.id

    def _alvo(self, ident):
        """A prancha pedida ou a aberta; None (com aviso) se não houver."""
        self._guardar_digitado()
        ident = ident or self.janela.prancha_ativa
        if ident and any(x.id == ident for x in self.projeto.pranchas):
            return ident
        self.janela.mensagem.setText("Abra uma prancha antes (aba Pranchas › Nova prancha).")
        return None

    # -- troca de vista (não entra no desfazer) --
    def ativar(self, ident):
        self._guardar_digitado()
        if not any(x.id == ident for x in self.projeto.pranchas):
            return
        j = self.janela
        if j.prancha_ativa != ident:
            j.vista.selecionar_ferramenta()           # a ferramenta em uso na planta é encerrada
            j.vista_aberta = None
            j.prancha_ativa = ident
            j.vista_prancha.preparar()
        j.atualizar_tudo()
        j.mensagem.setText(AJUDA)

    def voltar_a_planta(self):
        self._guardar_digitado()
        j = self.janela
        if j.tela != "planta":
            j.prancha_ativa = j.vista_aberta = None
            j.vista.selecionar_ferramenta()           # a linha de ajuda volta a ser a da planta
            j.atualizar_tudo()

    # -- mudanças --
    def _executar(self, descricao, fn):
        """(deu certo, resultado)."""
        saida = []
        ok = self.janela.aplicar(descricao, lambda p: saida.append(fn(p)))
        return ok, saida[0] if ok else None

    def nova(self, formato=None, paisagem=None):
        self._guardar_digitado()
        base = next((x for x in self.projeto.pranchas if x.id == self.janela.prancha_ativa),
                    self.projeto.pranchas[-1] if self.projeto.pranchas else None)

        def criar(p):
            mc.iniciar(p, datetime.date.today().strftime("%d/%m/%Y"))
            return self.criar_como(p, base, formato, paisagem)
        ok, ident = self._executar("Nova prancha", criar)
        if ok:
            self.ativar(ident)
        return ident

    def duplicar(self, ident=None):
        ident = self._alvo(ident)
        if not ident:
            return None
        ok, nova = self._executar("Duplicar prancha", lambda p: pr.duplicar(p, ident).id)
        if ok:
            self.ativar(nova)
        return nova

    def mover(self, delta, ident=None):
        ident = self._alvo(ident)
        if ident:
            self._executar("Reordenar pranchas", lambda p: pr.mover_ordem(p, ident, delta))

    def renomear(self, nome=None, ident=None) -> bool:
        ident = self._alvo(ident)
        if not ident:
            return False
        if nome is None:
            nome, ok = QInputDialog.getText(self.janela, "Renomear prancha", "Nome:",
                                            text=pr.prancha(self.projeto, ident).nome)
            if not ok:
                return False
        return self._executar("Renomear prancha", lambda p: pr.alterar(p, ident, nome=nome))[0]

    def excluir(self, ident=None):
        ident = self._alvo(ident)
        if not ident:
            return
        alvo = pr.prancha(self.projeto, ident)
        if not self.janela.perguntar_confirmacao("Excluir prancha",
                                                 f"Excluir «{alvo.nome}» e as janelas dela? (Dá para desfazer.)"):
            return
        i = self.projeto.pranchas.index(alvo)
        aberta = self.janela.prancha_ativa == ident
        if self._executar("Excluir prancha", lambda p: pr.excluir(p, ident))[0] and aberta:
            restantes = self.projeto.pranchas
            if restantes:
                self.ativar(restantes[min(i, len(restantes) - 1)].id)

    # -- janelas da prancha --
    def nova_janela(self):
        ident = self._alvo(None)
        if not ident:
            return None

        def criar(p):
            retangulo, reserva = lugar_para_janela(p, pr.prancha(p, ident))
            return pr.janela_de_planta(p, ident, p.pavimento_ativo, retangulo=retangulo,
                                       reserva_inferior=reserva).id
        ok, nova = self._executar("Nova janela", criar)
        if ok:
            self.janela.vista_prancha.selecionar(nova)
        return nova

    def _janela_marcada(self):
        self._guardar_digitado()
        marcada = self.janela.vista_prancha.selecionada if self.janela.prancha_ativa else ""
        if not marcada:
            self.janela.mensagem.setText("Selecione uma janela na prancha.")
        return marcada

    def duplicar_janela(self):
        marcada = self._janela_marcada()
        if not marcada:
            return None
        ok, nova = self._executar("Duplicar janela", lambda p: pr.duplicar_janela(p, marcada).id)
        if ok:
            self.janela.vista_prancha.selecionar(nova)
        return nova

    def excluir_janela(self):
        if self._janela_marcada():
            self.janela.vista_prancha.apagar_selecionada()

    def enquadrar_janela(self):
        """O mesmo que o duplo clique, por botão: liga e desliga o arrastar do desenho dentro da janela."""
        marcada = self._janela_marcada()
        if not marcada:
            return
        if pr.janela(self.projeto, marcada).tabela:
            self.janela.mensagem.setText("Tabela não se enquadra: mude a largura ou a altura da janela dela.")
            return
        v = self.janela.vista_prancha
        v.enquadrando = "" if v.enquadrando == marcada else marcada
        self.janela.mensagem.setText("Enquadrando: arraste o desenho dentro da janela. Clique de novo no botão "
                                     "ou aperte Esc para terminar." if v.enquadrando else AJUDA)
        v.update()

    def abrir_vista_da_janela(self):
        marcada = self._janela_marcada()
        if not marcada:
            return
        alvo = pr.janela(self.projeto, marcada)
        if alvo.tabela:
            self.janela.abrir_tabelas(alvo.tabela)
        else:
            self.janela.vistas.abrir(alvo.vista)

    # -- carimbo e PDF --
    def editar_carimbo(self):
        ident = self._alvo(None)
        if not ident:
            return
        from .painel_prancha import DialogoCarimbo
        dialogo = DialogoCarimbo(self.janela, ident)
        if self.janela.executar_dialogo(dialogo):
            self.janela.aplicar("Carimbo", dialogo.aplicar_em)
        dialogo.deleteLater()

    def exportar(self, quais="atual") -> bool:
        """``quais``: «atual», «todas» ou uma lista de ids; saem na ordem das pranchas."""
        self._guardar_digitado()
        j, p = self.janela, self.projeto
        pedidas = {j.prancha_ativa} if quais == "atual" else None if quais == "todas" else set(quais)
        folhas_do_projeto = [x for x in p.pranchas if pedidas is None or x.id in pedidas]
        if not folhas_do_projeto:
            j.mensagem.setText("Não há prancha para exportar: crie uma, ou abra a que quer exportar.")
            return False
        folhas = [desenho_folha.compor(p, j.catalogo, x.id, pintor_qt.medir, j.cadastro) for x in folhas_do_projeto]
        pendencias = [f"• {x.nome}: {a.texto}" for x, folha in zip(folhas_do_projeto, folhas)
                      for a in folha.avisos if a.codigo in CONFIRMAR]
        if pendencias and not j.perguntar_confirmacao(
                "Exportar PDF", "\n".join(pendencias) + "\n\nExportar mesmo assim?"):
            return False
        base = Path(j.doc.caminho).stem if j.doc.caminho else p.nome
        if len(folhas_do_projeto) == 1:
            base = f"{base} - {folhas_do_projeto[0].nome}"
        base = "".join("-" if c in PROIBIDOS else c for c in base).strip() or "pranchas"
        caminho = j.perguntar_salvar("Exportar PDF", f"{base}.pdf", "PDF (*.pdf)")
        if not caminho:
            return False
        if not str(caminho).lower().endswith(".pdf"):
            caminho = f"{caminho}.pdf"
        try:
            pdf.exportar(folhas, p.recursos, caminho)
        except pdf.ErroPdf as e:
            j.mostrar_erro(str(e))
            return False
        j.mensagem.setText(f"PDF gravado: {caminho}. Para a escala valer, imprima em 100 % (sem ajustar à página).")
        return True

    def exportar_algumas(self) -> bool:
        if not self.projeto.pranchas:
            return self.exportar("todas")                 # só para dar a mensagem
        escolhidas = self.janela.perguntar_pranchas()
        return bool(escolhidas) and self.exportar(escolhidas)
