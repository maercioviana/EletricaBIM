# SPDX-License-Identifier: GPL-3.0-or-later
"""Pilares, sapatas, vigas e lajes, lançados à mão (sem Qt). Só desenho: nada aqui calcula ou dimensiona estrutura, e as
medidas iniciais não são valores de norma."""
from __future__ import annotations

import copy
import math
import re

from shapely.geometry import Point, Polygon
from shapely.geometry.polygon import orient

from . import geometria as geo
from . import operacoes as op
from .projeto import Laje, Pilar, Sapata, Viga

FORMAS = ("retangular", "circular")
# ponto de inserção -> (x, y) em meias medidas, no referencial da peça antes de girar
INSERCOES = {"centro": (0, 0), "meio_esquerda": (-1, 0), "meio_direita": (1, 0), "meio_baixo": (0, -1),
             "meio_cima": (0, 1), "canto_baixo_esquerda": (-1, -1), "canto_baixo_direita": (1, -1),
             "canto_cima_esquerda": (-1, 1), "canto_cima_direita": (1, 1)}
LINHAS_DE_VIGA = ("eixo", "esquerda", "direita")      # o que a linha clicada representa
POSICOES_DE_LAJE = ("teto", "piso", "nivel")
_LETRA = {Pilar: "P", Sapata: "S", Viga: "V", Laje: "L"}
_CAMADA = {Pilar: "Pilares", Sapata: "Fundações", Viga: "Vigas", Laje: "Lajes"}
_LISTA = {Pilar: "pilares", Sapata: "sapatas", Viga: "vigas", Laje: "lajes"}
_PREFIXO = {Pilar: "pil", Sapata: "sap", Viga: "vig", Laje: "laj"}
AREA_MINIMA = 0.01              # m²
CAMPOS = {Pilar: ("forma", "largura", "comprimento", "base", "altura", "angulo", "nome"),
          Sapata: ("largura", "comprimento", "altura", "topo", "angulo", "nome"),
          Viga: ("largura", "altura", "topo", "nome"),
          Laje: ("espessura", "posicao", "nivel", "nome")}
_RONDA = 32                     # lados do contorno de um pilar circular


def _numero(valor, o_que, menor, maior) -> float:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor) \
            or not menor <= valor <= maior:
        raise op.ErroOperacao(f"{o_que}: use um número entre {menor:g} e {maior:g}.".replace(".", ",", 2)
                              .rstrip(",") + ".")
    return float(valor)


def _contorno_de_laje(pontos) -> list:
    """Os vértices de um contorno que fecha uma área sem se cruzar, sem pontos repetidos."""
    if not isinstance(pontos, (list, tuple)) or len(pontos) > 2000:
        raise op.ErroOperacao("Contorno da laje inválido.")
    saida: list = []
    for q in pontos:
        if not isinstance(q, (list, tuple)) or len(q) != 2:
            raise op.ErroOperacao("Contorno da laje inválido.")
        q = [_numero(q[0], "Posição X", -100000.0, 100000.0), _numero(q[1], "Posição Y", -100000.0, 100000.0)]
        if not saida or math.dist(saida[-1], q) > 0.001:
            saida.append(q)
    if len(saida) > 1 and math.dist(saida[0], saida[-1]) <= 0.001:
        del saida[-1]                                           # o fechamento clicado no primeiro ponto
    if len(saida) < 3:
        raise op.ErroOperacao("A laje precisa de ao menos três cantos diferentes.")
    forma = Polygon(saida)
    if not forma.is_valid or forma.area < AREA_MINIMA:
        raise op.ErroOperacao("O contorno da laje se cruza, encosta nele mesmo ou não fecha uma área.")
    return saida


def conferir(peca) -> None:
    """Tipos e medidas de uma peça; normaliza os números. Serve ao lançar, ao editar e ao abrir o arquivo."""
    if not isinstance(peca.nome, str) or not peca.nome.strip():
        raise op.ErroOperacao("Dê um nome à peça.")
    peca.nome = peca.nome.strip()
    if not isinstance(peca.pav, str) or not isinstance(peca.camada, str):
        raise op.ErroOperacao("Pavimento ou camada inválidos.")
    if isinstance(peca, Laje):
        peca.pontos = _contorno_de_laje(peca.pontos)
        peca.espessura = _numero(peca.espessura, "Espessura (m)", 0.01, 5.0)
        if peca.posicao not in POSICOES_DE_LAJE:
            raise op.ErroOperacao("A laje fica no teto, no piso ou num nível digitado.")
        peca.nivel = _numero(peca.nivel, "Nível do topo (m)", -50.0, 100.0)
        return
    if isinstance(peca, Viga):
        for campo, eixo in (("x1", "X"), ("y1", "Y"), ("x2", "X"), ("y2", "Y")):
            setattr(peca, campo, _numero(getattr(peca, campo), f"Posição {eixo}", -100000.0, 100000.0))
        peca.largura = _numero(peca.largura, "Largura (m)", 0.01, 5.0)
        peca.altura = _numero(peca.altura, "Altura (m)", 0.01, 10.0)
        if peca.topo is not None:
            peca.topo = _numero(peca.topo, "Nível do topo (m)", -50.0, 100.0)
        if math.dist((peca.x1, peca.y1), (peca.x2, peca.y2)) < op.COMPRIMENTO_MINIMO:
            raise op.ErroOperacao("Viga curta demais.")
        return
    peca.x = _numero(peca.x, "Posição X", -100000.0, 100000.0)
    peca.y = _numero(peca.y, "Posição Y", -100000.0, 100000.0)
    peca.angulo = _numero(peca.angulo, "Rotação (graus)", -3600.0, 3600.0) % 360.0
    peca.largura = _numero(peca.largura, "Largura (m)", 0.01, 50.0)
    peca.comprimento = _numero(peca.comprimento, "Comprimento (m)", 0.01, 50.0)
    if isinstance(peca, Pilar):
        if peca.forma not in FORMAS:
            raise op.ErroOperacao("A seção do pilar é retangular ou circular.")
        peca.base = _numero(peca.base, "Base (m)", -50.0, 50.0)
        if peca.altura is not None:
            peca.altura = _numero(peca.altura, "Altura (m)", 0.01, 100.0)
    else:
        peca.altura = _numero(peca.altura, "Altura (m)", 0.01, 50.0)
        peca.topo = _numero(peca.topo, "Nível do topo (m)", -50.0, 50.0)


def todas(p) -> list:
    return [*p.pilares, *p.sapatas, *p.vigas, *p.lajes]


def _conferir_altura_livre(p, peca) -> None:
    """Só ao lançar ou editar: um pé-direito baixado depois não pode impedir o arquivo de abrir."""
    nivel = p.pavimento(peca.pav)
    if isinstance(peca, Pilar) and peca.altura is None and nivel and peca.base >= nivel.pe_direito - 0.01:
        raise op.ErroOperacao("A base fica no pé-direito ou acima dele: digite a altura do pilar.")


def conferir_projeto(p) -> None:
    """Para o arquivo lido: dado estragado é recusado com mensagem, não derruba o programa depois."""
    if not isinstance(p.numeracao, dict) or not all(isinstance(k, str) and type(v) is int
                                                    for k, v in p.numeracao.items()):
        raise op.ErroOperacao("Numeração das peças inválida.")
    for peca in todas(p):
        conferir(peca)
    _conferir_integridade(p)
    from . import vistas                                    # importação tardia: só a leitura do arquivo precisa
    vistas.conferir_lidas(p)


def _conferir_integridade(p) -> None:
    """Identificadores únicos, pavimentos que existem e vistas com opções no formato certo."""
    vistos: set = set()
    pavimentos = {v.id for v in p.pavimentos}
    for lista in (p.paredes, p.aberturas, p.elementos, p.eletrodutos, p.ambientes, p.fundos, p.eixos, p.pilares,
                  p.sapatas, p.vigas, p.lajes):
        for item in lista:
            if not isinstance(item.id, str) or not item.id:
                raise op.ErroOperacao(f"Item sem identificador válido: {item.id!r}.")
            if item.id in vistos:
                raise op.ErroOperacao(f"Identificador repetido: {item.id}.")
            vistos.add(item.id)
    for lista in (p.paredes, p.elementos, p.ambientes, p.fundos, p.pilares, p.sapatas, p.vigas, p.lajes):
        for item in lista:
            if item.pav not in pavimentos:
                raise op.ErroOperacao(f"O item {item.id} está num pavimento que não existe.")
    paredes = {w.id for w in p.paredes}
    for ab in p.aberturas:
        if ab.parede not in paredes:
            raise op.ErroOperacao(f"A porta ou janela {ab.id} está numa parede que não existe.")
    pontos = {e.id for e in p.elementos}
    for d in p.eletrodutos:
        if d.pav not in pavimentos or d.origem not in pontos or d.destino not in pontos:
            raise op.ErroOperacao(f"O eletroduto {d.id} está ligado a um ponto ou pavimento que não existe.")
    for vista in p.vistas:
        if not isinstance(vista.opcoes, dict) or not isinstance(vista.camadas, dict):
            raise op.ErroOperacao(f"A vista {vista.id} tem opções ou camadas em formato errado.")


def proximo_nome(p, classe) -> str:
    """P1, S1, V1, L1…: um número já usado não volta, mesmo depois de apagada a peça."""
    letra = _LETRA[classe]
    usados = [int(m.group(1)) for x in getattr(p, _LISTA[classe])
              if (m := re.fullmatch(letra + r"(\d{1,6})", x.nome))]
    n = max([p.numeracao.get(letra, 0), *usados]) + 1
    p.numeracao[letra] = n
    return f"{letra}{n}"


def _anotar_nome(p, peca) -> None:
    letra = _LETRA[type(peca)]
    m = re.fullmatch(letra + r"(\d{1,6})", peca.nome)
    if m:
        p.numeracao[letra] = max(p.numeracao.get(letra, 0), int(m.group(1)))


def _aplicar(peca, campos: dict) -> None:
    for chave, valor in campos.items():
        if chave not in CAMPOS[type(peca)]:
            raise op.ErroOperacao(f"{type(peca).__name__} não tem o campo «{chave}».")
        setattr(peca, chave, valor)


def centro_pela_insercao(peca, ponto, insercao: str) -> tuple:
    """O ponto clicado é o de inserção: o centro fica do outro lado dele, com a peça já girada."""
    mx, my = INSERCOES[insercao]
    comprimento = peca.largura if getattr(peca, "forma", "") == "circular" else peca.comprimento
    lx, ly = mx * peca.largura / 2, my * comprimento / 2
    t = math.radians(peca.angulo)
    return (float(ponto[0]) - (lx * math.cos(t) - ly * math.sin(t)),
            float(ponto[1]) - (lx * math.sin(t) + ly * math.cos(t)))


def provisoria(p, tipo, pav, ponto, insercao, campos):
    """A peça como ficaria, sem entrar no projeto (para a prévia na tela)."""
    classe = Pilar if tipo == "pilar" else Sapata
    peca = classe("", pav, 0.0, 0.0, nome="?")
    _aplicar(peca, dict(campos))
    conferir(peca)
    peca.x, peca.y = centro_pela_insercao(peca, ponto, insercao)
    return peca


def _conferir_lancamento(p, classe, pav) -> str:
    """A camada da peça nova. A camada ativa não vale aqui: é pela camada que as plantas de estrutura e de
    fundações acham a peça."""
    if p.pavimento(pav) is None:
        raise op.ErroOperacao("Esse pavimento não existe.")
    return op._camada_nova(p, _CAMADA[classe], ativa=False)


def _guardar(p, peca, nome):
    """Dá o identificador e o nome (``nome`` None: o próximo número) e põe a peça no projeto."""
    classe = type(peca)
    peca.id = p.novo_id(_PREFIXO[classe])
    if nome is None:
        peca.nome = proximo_nome(p, classe)
    else:
        _anotar_nome(p, peca)
    getattr(p, _LISTA[classe]).append(peca)
    return peca


def _nova(p, classe, pav, ponto, insercao, campos):
    camada = _conferir_lancamento(p, classe, pav)
    if insercao not in INSERCOES:
        raise op.ErroOperacao("Ponto de inserção desconhecido.")
    peca = classe("", pav, 0.0, 0.0, camada=camada)
    nome = campos.pop("nome", None)
    peca.nome = "?" if nome is None else nome
    _aplicar(peca, campos)
    conferir(peca)
    _conferir_altura_livre(p, peca)
    peca.x, peca.y = centro_pela_insercao(peca, ponto, insercao)
    conferir(peca)
    return _guardar(p, peca, nome)


def novo_pilar(p, pav, ponto, insercao: str = "centro", **campos) -> Pilar:
    return _nova(p, Pilar, pav, ponto, insercao, campos)


def nova_sapata(p, pav, ponto, **campos) -> Sapata:
    return _nova(p, Sapata, pav, ponto, "centro", campos)


def eixo_da_viga(a, b, linha: str, largura: float) -> tuple:
    """As pontas do eixo, dadas as clicadas e o que a linha clicada representa."""
    if linha not in LINHAS_DE_VIGA:
        raise op.ErroOperacao("A linha de desenho é o eixo, a face esquerda ou a face direita.")
    (x1, y1), (x2, y2) = ((float(q[0]), float(q[1])) for q in (a, b))
    c = math.dist((x1, y1), (x2, y2))
    if linha == "eixo" or c < 1e-9:
        return (x1, y1), (x2, y2)
    k = (-1 if linha == "esquerda" else 1) * largura / 2 / c        # face esquerda: o eixo fica à direita dela
    dx, dy = -(y2 - y1) * k, (x2 - x1) * k
    return (x1 + dx, y1 + dy), (x2 + dx, y2 + dy)


def _viga_pronta(p, pav, a, b, linha, campos, camada) -> tuple:
    peca = Viga("", pav, 0.0, 0.0, 1.0, 0.0, camada=camada)
    nome = campos.pop("nome", None)
    peca.nome = "?" if nome is None else nome
    _aplicar(peca, campos)
    peca.x2 = peca.x1 + 1.0
    conferir(peca)                                              # a largura vale antes de deslocar o eixo
    (peca.x1, peca.y1), (peca.x2, peca.y2) = eixo_da_viga(a, b, linha, peca.largura)
    conferir(peca)
    return peca, nome


def nova_viga(p, pav, a, b, linha: str = "eixo", **campos) -> Viga:
    return _guardar(p, *_viga_pronta(p, pav, a, b, linha, campos, _conferir_lancamento(p, Viga, pav)))


def viga_provisoria(pav, a, b, linha, campos) -> Viga:
    """A viga como ficaria, sem entrar no projeto (para a prévia na tela)."""
    return _viga_pronta(None, pav, a, b, linha, dict(campos), "Vigas")[0]


def nova_laje(p, pav, pontos, **campos) -> Laje:
    camada = _conferir_lancamento(p, Laje, pav)
    peca = Laje("", pav, [list(q) for q in pontos], camada=camada)
    nome = campos.pop("nome", None)
    peca.nome = "?" if nome is None else nome
    _aplicar(peca, campos)
    conferir(peca)
    return _guardar(p, peca, nome)


def laje_no_ambiente(p, pav, ponto, **campos) -> Laje:
    """Copia o contorno interno do cômodo clicado; depois ele não acompanha as paredes."""
    marcas = [m for m in p.ambientes if m.pav == pav]
    dentro = [s for s in geo.ambientes(p.paredes_do(pav), marcas) if Polygon(s.contorno).contains(Point(ponto))]
    if not dentro:
        raise op.ErroOperacao("Clique dentro de um cômodo fechado por paredes, ou desenhe o contorno.")
    sala = min(dentro, key=lambda s: s.area)
    return nova_laje(p, pav, [list(q) for q in orient(Polygon(sala.contorno).simplify(0.001), 1.0)
                              .exterior.coords][:-1], **campos)


def mover_ponta_viga(p, ident, indice, ponto) -> None:
    v = p.viga(ident)
    if v is None or indice not in (0, 1):
        raise op.ErroOperacao("Essa viga não existe mais.")
    op._livre(p, v)
    nova = copy.copy(v)
    if indice == 0:
        nova.x1, nova.y1 = float(ponto[0]), float(ponto[1])
    else:
        nova.x2, nova.y2 = float(ponto[0]), float(ponto[1])
    conferir(nova)
    v.__dict__.update(nova.__dict__)


def mover_vertice(p, ident, indice, ponto) -> None:
    peca = p.laje(ident)
    if peca is None or not 0 <= indice < len(peca.pontos):
        raise op.ErroOperacao("Esse canto da laje não existe mais.")
    op._livre(p, peca)
    nova = copy.deepcopy(peca)
    nova.pontos[indice] = [float(ponto[0]), float(ponto[1])]
    conferir(nova)
    if len(nova.pontos) != len(peca.pontos):
        raise op.ErroOperacao("O canto cairia em cima do vizinho.")
    peca.pontos = nova.pontos


def area(peca) -> float:
    return Polygon(contorno(peca)).area


def alterar(p, ids, **campos) -> None:
    """As mesmas medidas em várias peças do mesmo tipo; ou todas aceitam, ou nenhuma muda."""
    pecas = [p.pilar(i) or p.sapata(i) or p.viga(i) or p.laje(i) for i in dict.fromkeys(ids)]
    if not pecas or any(x is None for x in pecas) or len({type(x) for x in pecas}) != 1:
        raise op.ErroOperacao("Escolha pilares, sapatas, vigas ou lajes (um tipo de cada vez).")
    if "nome" in campos and len(pecas) > 1:
        raise op.ErroOperacao("O nome muda numa peça de cada vez.")
    novas = []
    for peca in pecas:
        op._livre(p, peca)
        nova = copy.copy(peca)
        _aplicar(nova, campos)
        conferir(nova)
        if {"base", "altura"} & set(campos):          # um pé-direito baixado depois não trava o resto da edição
            _conferir_altura_livre(p, nova)
        novas.append(nova)
    for peca, nova in zip(pecas, novas):
        peca.__dict__.update(nova.__dict__)
        _anotar_nome(p, peca)


def sem_altura(p) -> list:
    """Pilares «até o pé-direito» cuja base ficou nele ou acima: não aparecem em volume até terem uma altura."""
    return [x for x in p.pilares if x.altura is None and p.pavimento(x.pav) is not None
            and x.base >= p.pavimento(x.pav).pe_direito - 0.01]


def contorno(peca, lados: int = _RONDA) -> list:
    """Os pontos da peça em planta, no sentido anti-horário. ``lados``: em quantos se divide uma seção circular."""
    if isinstance(peca, Laje):
        pontos = [(x, y) for x, y in peca.pontos]
        return pontos if Polygon(pontos).exterior.is_ccw else pontos[::-1]
    if isinstance(peca, Viga):
        c = math.dist((peca.x1, peca.y1), (peca.x2, peca.y2))
        dx, dy = -(peca.y2 - peca.y1) / c * peca.largura / 2, (peca.x2 - peca.x1) / c * peca.largura / 2
        return [(peca.x1 - dx, peca.y1 - dy), (peca.x2 - dx, peca.y2 - dy), (peca.x2 + dx, peca.y2 + dy),
                (peca.x1 + dx, peca.y1 + dy)]
    if getattr(peca, "forma", "") == "circular":
        r = peca.largura / 2
        return [(peca.x + r * math.cos(2 * math.pi * k / lados), peca.y + r * math.sin(2 * math.pi * k / lados))
                for k in range(lados)]
    t = math.radians(peca.angulo)
    c, s = math.cos(t), math.sin(t)
    w, h = peca.largura / 2, peca.comprimento / 2
    return [(peca.x + x * c - y * s, peca.y + x * s + y * c) for x, y in ((-w, -h), (w, -h), (w, h), (-w, h))]


def faixa_vertical(p, peca) -> tuple:
    """(de, até) em metros a partir do piso do pavimento da peça."""
    if isinstance(peca, Sapata):
        return peca.topo - peca.altura, peca.topo
    if isinstance(peca, Viga):
        topo = p.pavimento(peca.pav).pe_direito if peca.topo is None else peca.topo
        return topo - peca.altura, topo
    if isinstance(peca, Laje):
        if peca.posicao == "teto":
            pe = p.pavimento(peca.pav).pe_direito
            return pe, pe + peca.espessura
        topo = 0.0 if peca.posicao == "piso" else peca.nivel
        return topo - peca.espessura, topo
    if peca.altura is not None:
        return peca.base, peca.base + peca.altura
    return peca.base, max(p.pavimento(peca.pav).pe_direito, peca.base)
