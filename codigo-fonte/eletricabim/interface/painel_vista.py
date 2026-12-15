# SPDX-License-Identifier: GPL-3.0-or-later
"""Propriedades da vista aberta."""
from __future__ import annotations

import copy

from ..modelo import pranchas as pr
from ..modelo import vistas
from .formulario import Formulario, ler_numero, numero

_OUTRO = "outro"
_PAREDES = (("Cortadas", "cortadas"), ("Inteiras", "inteiras"), ("Transparentes", "transparentes"))
_OCULTAS = (("Tracejada", "tracejada"), ("Escondida", "escondida"), ("Igual à visível", "igual"))


def canto_da_vista(v):
    """O canto de onde se olha, ou «outro»: o isométrico inclinado à mão não é mais o de um canto."""
    from ..desenho import isometrica
    if v.tipo == "isometrica" and not isometrica.na_inclinacao(v):
        return _OUTRO
    return next((x for x in vistas.CANTOS.values() if x == vistas.opcao(v, "giro")), _OUTRO)


def opcoes_do_canto(v, giro) -> dict:
    """Escolher um canto no isométrico também devolve a inclinação dele."""
    return {"giro": giro, **({"inclinacao": vistas.INCLINACAO_ISOMETRICA} if v.tipo == "isometrica" else {})}


def escolhas_de_pavimento(p, v) -> list:
    saida = [(n.nome, n.id) for n in p.pavimentos]
    if v.tipo in vistas.EM_3D:
        saida.insert(0, ("Todos", ""))
    if vistas.motivo_sem_base(p, v) == "Pavimento excluído":
        saida.append(("(pavimento excluído)", v.pav))
    return saida


def _parede_mostrada(p, v) -> str:
    face = vistas.face_da_vista(p, v)
    if face is None:
        return vistas.motivo_sem_base(p, v)
    if face.letra:
        return f"Parede: {face.ambiente or 'Ambiente'} – {face.letra}"
    return "Parede: face fora de ambiente"


class PainelVista(Formulario):
    def _mudar(self, ident, **campos):
        self.janela.aplicar("Mudar vista", lambda p: vistas.alterar(p, ident, **campos))

    def _opcao(self, ident, nome, valor):
        self._mudar(ident, opcoes={nome: valor})

    def _numero(self, ident, nome, texto):
        valor = ler_numero(texto)
        if numero(valor) != numero(vistas.opcao(vistas.vista(self.janela.doc.projeto, ident), nome)):
            self._opcao(ident, nome, valor)

    def _preencher(self):
        j = self.janela
        p = j.doc.projeto
        v = next((x for x in p.vistas if x.id == j.vista_aberta), None)
        if v is None:
            return None
        self._titulo(f"{vistas.TIPOS[v.tipo]} (vista)")
        self._linha("nome", "Nome", v.nome, lambda t: self._mudar(v.id, nome=t))
        self._linha("titulo", "Título", v.titulo, lambda t: self._mudar(v.id, titulo=t), vistas.titulo_sugerido(p, v))
        if v.tipo == "elevacao":                     # o pavimento e a face são os da parede escolhida na planta
            self._titulo(_parede_mostrada(p, v))
        elif v.tipo not in vistas.DO_EDIFICIO:
            self._escolha("pav", "Pavimento", escolhas_de_pavimento(p, v), v.pav,
                          lambda x: self._mudar(v.id, pav=x))
        self._escolha("disciplina", "Disciplina", [(d[0], k) for k, d in pr.DISCIPLINAS.items()], v.disciplina,
                      lambda x: self._mudar(v.id, disciplina=x, camadas={}))
        self._escolha("detalhe", "Detalhe", [(d, d) for d in pr.DETALHES], v.detalhe,
                      lambda x: self._mudar(v.id, detalhe=x))
        if v.tipo in vistas.EM_3D:
            self._em_3d(v)
        elif v.tipo == "fachada":
            self._da_fachada(v)
        elif v.tipo == "corte":
            self._do_corte(v)
        elif v.tipo == "elevacao":
            for nome, rotulo in (("descidas", "Descidas dos eletrodutos"), ("cotas", "Cotas dos pontos")):
                self._marca(nome, rotulo, vistas.opcao(v, nome), lambda x, n=nome: self._opcao(v.id, n, bool(x)))
        else:
            self._marca("fundo", "Mostrar o fundo importado", v.fundo, lambda x: self._mudar(v.id, fundo=bool(x)))
        self._titulo("Camadas desta vista")
        ligadas = vistas.camadas(p, v)
        for camada in p.camadas:
            if "Fundo" in (camada.nome, camada.origem):
                continue
            self._marca(f"camada:{camada.nome}", camada.nome, camada.nome in ligadas,
                        lambda x, n=camada.nome: self._camada(v.id, n, bool(x)))
        em = vistas.usos(p, v.id)
        self._titulo("Nas pranchas: " + (", ".join(em) if em else "nenhuma"))
        self._botao("colocar", "Colocar na prancha…", lambda: j.vistas.colocar())
        self._botao("duplicar", "Duplicar vista", lambda: j.vistas.duplicar())
        self._botao("excluir", "Excluir vista", lambda: j.vistas.excluir())
        folha = j.vista_desenho.folha()
        return list(folha.avisos) + self._escala(v) + self._escondidos(folha) if folha is not None else []

    @staticmethod
    def _escala(v) -> list:
        from ..desenho import isometrica
        from ..desenho.primitivas import Aviso
        texto = isometrica.aviso_da_escala(v)
        return [Aviso("escala-parcial", texto)] if texto else []

    @staticmethod
    def _escondidos(folha) -> list:
        from ..desenho.primitivas import Aviso
        quantos = getattr(folha, "escondidos", 0)
        return [Aviso("pontos-escondidos", f"{quantos} ponto(s) atrás de paredes não aparecem.")] if quantos else []

    def _da_fachada(self, v):
        giro = vistas.opcao(v, "giro")

        def escolher(x):
            if x != _OUTRO:
                self._opcao(v.id, "giro", x)
        self._escolha("lado_olhado", "Fachada", [*vistas.DIRECOES.items(), ("Outro ângulo", _OUTRO)],
                      giro if giro in vistas.DIRECOES.values() else _OUTRO, escolher)
        self._linha("giro", "Olha de (graus)", numero(giro), lambda t: self._numero(v.id, "giro", t))

    def _do_corte(self, v):
        self._titulo(f"Linha {vistas.opcao(v, 'letra')} na planta. Mostra todos os pavimentos.")
        self._linha("alcance", "Vê até (m)", numero(vistas.opcao(v, "alcance")),
                    lambda t: self._numero(v.id, "alcance", t))
        self._botao("inverter", "Olhar para o outro lado",
                    lambda: self._opcao(v.id, "olha", -vistas.opcao(vistas.vista(self.janela.doc.projeto, v.id),
                                                                    "olha")))
        self._botao("retracar", "Traçar a linha de novo na planta", lambda: self.janela.vistas.apontar_corte(v.id))

    def _em_3d(self, v):
        giro = vistas.opcao(v, "giro")
        canto = canto_da_vista(v)

        def escolher_canto(x):
            if x != _OUTRO:
                self._mudar(v.id, opcoes=opcoes_do_canto(v, x))
        self._escolha("canto", "Olhando do", [*vistas.CANTOS.items(), ("Outro ângulo", _OUTRO)], canto, escolher_canto)
        self._linha("giro", "Ângulo (graus)", numero(giro), lambda t: self._numero(v.id, "giro", t))
        self._linha("inclinacao", "Inclinação (graus)", numero(vistas.opcao(v, "inclinacao")),
                    lambda t: self._numero(v.id, "inclinacao", t))
        if v.tipo == "perspectiva":
            self._linha("abertura", "Campo de visão (graus)", numero(vistas.opcao(v, "abertura")),
                        lambda t: self._numero(v.id, "abertura", t))
        modo = vistas.opcao(v, "paredes")
        self._escolha("paredes", "Paredes", list(_PAREDES), modo, lambda x: self._opcao(v.id, "paredes", x))
        corte = self._linha("corte", "Altura do corte (m)", numero(vistas.opcao(v, "corte")),
                            lambda t: self._numero(v.id, "corte", t))
        corte.setEnabled(modo == "cortadas")
        ocultas = self._escolha("ocultas", "Instalação atrás das paredes", list(_OCULTAS), vistas.opcao(v, "ocultas"),
                                lambda x: self._opcao(v.id, "ocultas", x))
        ocultas.setEnabled(modo != "transparentes")
        self._marca("nomes", "Nomes dos ambientes", vistas.opcao(v, "nomes"),
                    lambda x: self._opcao(v.id, "nomes", bool(x)))
        self._marca("hastes", "Hastes dos pontos soltos", vistas.opcao(v, "hastes"),
                    lambda x: self._opcao(v.id, "hastes", bool(x)))

    def _camada(self, ident, nome, ligada):
        p = self.janela.doc.projeto
        v = vistas.vista(p, ident)
        padrao = copy.copy(v)
        padrao.camadas = {}
        ajustes = {k: x for k, x in v.camadas.items() if k != nome}
        if ligada != (nome in vistas.camadas(p, padrao)):
            ajustes[nome] = ligada
        self._mudar(ident, camadas=ajustes)
