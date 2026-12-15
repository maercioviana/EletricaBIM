# SPDX-License-Identifier: GPL-3.0-or-later
"""As tabelas que podem ir para a prancha: cálculos, materiais, orçamento e simbologia (sem Qt).

Nada é guardado no projeto além de qual tabela cada janela mostra: o conteúdo é calculado toda vez que a folha é
montada, então a prancha nunca fica com número antigo."""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from functools import cached_property

from ..calculo import cabos, demanda_light
from ..calculo import quadro_cargas as qc
from ..calculo.circuitos import FASES, SISTEMAS, ErroCalculo
from ..calculo.do_projeto import calcular_projeto, entradas, salas_dos_pontos
from ..calculo.fiacao import D_CABO, D_UTIL, OCUPACAO, calcular_fiacao
from ..calculo.tabelas import TABELAS as DE_CABO
from ..materiais import lista as listagem
from ..materiais.cadastro import Cadastro
from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from ..modelo import pranchas as pr
from . import planta, simbolos


@dataclass
class Desenho:
    """Célula com símbolo: [(tipo, pontos, preenchido)] em unidades do símbolo (±0,5, y para cima)."""
    tracos: list
    cor: str


@dataclass
class Linha:
    celulas: list
    estilo: str = ""                 # "" | "total" | "erro" | "grupo" e "nota" (um texto só, na largura toda)


@dataclass
class Tabela:
    chave: str
    titulo: str
    colunas: list = field(default_factory=list)
    linhas: list = field(default_factory=list)
    vazia: str = ""                  # por que não há o que mostrar


def disponiveis(p) -> list:
    """[(chave, nome)] na ordem da lista; o quadro de cargas aparece uma vez por quadro."""
    out = []
    for chave, (nome, _) in pr.TABELAS.items():
        if chave == "cargas":
            out += [(f"cargas:{q.nome}", f"{nome}: {q.nome}") for q in el.quadros_do_projeto(p)]
        else:
            out.append((chave, nome))
    return out


class Fonte:
    """O projeto calculado uma vez só para todas as tabelas de uma folha."""

    def __init__(self, p, cat, cad=None):
        self.p, self.cat, self._cad = p, cat, cad
        self._feitas: dict = {}

    @cached_property
    def cad(self):
        return self._cad or Cadastro.carregar()[0]

    @cached_property
    def res(self):
        return calcular_projeto(self.p, self.cat)

    @cached_property
    def fiacao(self):
        return calcular_fiacao(self.p, self.cat, self.res.circuitos, self.res.quadros)

    @cached_property
    def documento(self):
        return qc.montar(self.p, self.cat, self.res)

    @cached_property
    def relacao(self):
        return cabos.relacao(self.p, self.cat, self.res, self.fiacao)

    @cached_property
    def lista(self):
        return listagem.levantar(self.p, self.cat, self.cad)

    def tabela(self, chave) -> Tabela:
        if chave not in self._feitas:
            base, _, resto = chave.partition(":")
            t = Tabela(chave, pr.titulo_da_tabela(chave))
            try:
                _MONTAR[base](self, t, resto)
            except (ErroCalculo, ValueError, TypeError, KeyError) as e:      # os mesmos que a lista de materiais trata
                t.linhas, t.vazia = [], f"Cálculo indisponível: {e}"
            if not t.linhas:
                t.vazia = t.vazia or "Sem dados no projeto para esta tabela."
            self._feitas[chave] = t
        return self._feitas[chave]


_num = qc.num


def _notas(t, textos):
    t.linhas += [Linha([x], "nota") for x in dict.fromkeys(textos) if x]


def _simples(v) -> str:
    return "" if v is None else v if isinstance(v, str) else f"{v:g}".replace(".", ",") if abs(v) < 1e5 else f"{v:.0f}"


# -- cálculos --
def _cargas(f, t, nome):
    q = next((x for x in f.documento.quadros if x.nome == nome), None)
    if q is None:
        t.vazia = f"O quadro {nome} não existe mais."
        return
    t.colunas = qc.CABECALHO
    for l in q.linhas:
        textos = ["—" if v is None else _simples(v) for v in qc.valores(l)]
        if l.estimado:
            textos[15] = "~" + textos[15]
        t.linhas.append(Linha(textos, "" if l.valido else "erro"))
    t.linhas.append(Linha([_simples(v) for v in qc.total(q)], "total"))
    _notas(t, [*qc.resumo(q), *f.documento.notas])


def _circuitos(f, t, _):
    t.colunas = ["Circuito", "Quadro", "Tipo", "Carga (VA)", "Tensão (V)", "Ib (A)", "In (A)", "Iz (A)",
                 "Ib ≤ In ≤ Iz", "Fase (mm²)", "Neutro (mm²)", "PE (mm²)", "Compr. (m)", "ΔV (%)", "DR", "Situação"]
    _, circuitos, cfg, *_resto = entradas(f.p, f.cat)
    for c in sorted(circuitos, key=lambda c: el.ordem(c.nome)):
        r = f.res.circuitos[c.nome]
        atende = r.disjuntor is not None and r.ib <= r.disjuntor + 1e-9 <= r.iz + 2e-9
        t.linhas.append(Linha([
            c.nome, c.quadro, c.tipo, f"{c.va:.0f}", str(r.tensao), _num(r.ib, 2), _simples(r.disjuntor) or "—",
            _num(r.iz, 1), "atende" if atende else "NÃO ATENDE", qc.secao(r.secao), qc.secao(r.neutro), qc.secao(r.pe),
            ("~" if c.comprimento_estimado else "") + _num(c.comprimento), _num(r.dv, 2), qc.dr(r.dr),
            "ok" if r.valido else "INVÁLIDO"], "" if r.valido else "erro"))
    if not t.linhas:
        return
    _notas(t, ["Ib = carga ÷ tensão (trifásico: ÷ √3 × tensão). Iz já com os fatores de temperatura e de agrupamento. "
               f"Queda de tensão admitida no circuito: {_simples(cfg.dv_terminal)} %.",
               "Comprimento com «~» é estimado." if any(c.comprimento_estimado for c in circuitos) else ""])


def _quadros(f, t, _):
    t.colunas = ["Quadro", "Alimentado por", "Fases", "I fase A (A)", "I fase B (A)", "I fase C (A)", "Deseq. (%)",
                 "Geral", "IDR geral", "Alimentador: proteção", "Iz (A)", "Fase e neutro (mm²)", "PE (mm²)",
                 "Compr. (m)", "ΔV (%)", "ΔV total (%)", "Posições", "Situação"]
    for q in f.documento.quadros:
        r, a = q.resultado, q.resultado.alimentador
        origem = q.pai or (r.entrada.nome if r.entrada else "ponto de entrega")
        do_alimentador = ["—"] * 7 if a is None else [
            qc.disjuntor(a.disjuntor, len(q.fases)), _num(a.iz), qc.secao(a.secao), qc.secao(a.pe),
            f"{_num(a.comprimento)} ({a.origem})", _num(a.dv, 2), _num(a.dv_acumulada, 2)]
        t.linhas.append(Linha([
            q.nome, origem, q.fases, *(_num(r.corrente_fase[x]) if x in r.corrente_fase else "—" for x in FASES),
            _num(r.desequilibrio), qc.disjuntor(r.geral, len(q.fases)), qc.dr(r.idr), *do_alimentador,
            f"{r.posicoes} de {r.cabe}" if r.cabe else "—", "ok" if r.valido else "INVÁLIDO"],
            "" if r.valido else "erro"))
    if t.linhas:
        _notas(t, ["Correntes de demanda. ΔV total: até o quadro mais o pior circuito abaixo dele."]
               + [x for q in f.documento.quadros for x in qc.resumo(q) if x.startswith("Entrada")]
               + f.documento.notas[:1])


def _demanda(f, t, _):
    if not f.p.demanda.get("light"):
        t.vazia = "A demanda da entrada ainda não foi preenchida (Circuitos › Quadro de cargas)."
        return
    r = demanda_light.do_projeto(f.p, f.cat)
    t.colunas = ["Parcela", "Cargas", "Quantidade", "Instalada (kVA)", "Fator", "Demanda (kVA)"]
    for g in r.grupos:
        fator = "Tabela 6.3" if g.parcela == 1 else "maior aparelho" if g.fator is None else f"{_num(g.fator * 100)} %"
        t.linhas.append(Linha([f"D{g.parcela}", demanda_light.NOMES[1] if g.parcela == 1 else g.classe,
                               "—" if g.parcela == 1 else str(g.quantidade), _num(g.instalada, 2), fator,
                               _num(g.demanda, 2)]))
    if r.sem_classe:
        t.linhas.append(Linha(["—", "Cargas sem classe", "—", _num(r.sem_classe, 2), "100 %", _num(r.sem_classe, 2)]))
    t.linhas.append(Linha(["TOTAL", "", "", _num(r.instalada, 2), "", _num(r.demanda, 2)], "total"))
    _notas(t, [f"Atividade: {r.atividade} · área útil {_num(r.area, 2)} m². Fonte: {demanda_light.FONTE}",
               *(f"Atenção: {a}" for a in r.avisos)])


def _nomes_dos_pontos(f) -> dict:
    """{id: «Tomada (Cozinha)»}."""
    p, cat = f.p, f.cat
    salas = salas_dos_pontos(p, p.elementos)
    out = {}
    for e in p.elementos:
        nome = str(e.params.get("nome_qd") or "") if e.tipo == "quadro" else ""
        sala = salas.get(e.id)
        out[e.id] = (nome or (cat[e.tipo]["nome"] if e.tipo in cat else e.tipo)) \
            + (f" ({sala.nome})" if sala is not None and sala.nome else "")
    return out


def _eletrodutos(f, t, _):
    t.colunas = ["Trecho", "Pavimento", "Circuitos", "Condutores", "Seções (mm²)", "Compr. (m)", "Diâmetro (mm)",
                 "Ocupação (%)"]
    p, fi, nomes = f.p, f.fiacao, _nomes_dos_pontos(f)
    for d in p.eletrodutos:
        grupos = planta._por_circuito(fi, d.id)
        secoes = [s for _, _, g in grupos for s in g]
        dn, nivel = fi.diametro.get(d.id) or 0, p.pavimento(d.pav)
        usado = sum(math.pi * (D_CABO.get(s, 4.0) / 2) ** 2 for s in secoes)
        ocupacao = 100 * usado / (math.pi * (D_UTIL[dn] / 2) ** 2) if dn in D_UTIL else None
        todas = [x for _, funcoes, _ in grupos for x in funcoes]
        contagem = [f"{todas.count(x)} {nome if todas.count(x) == 1 or x == 'PE' else nome + 's'}" for x, nome in
                    (("fase", "fase"), ("neutro", "neutro"), ("retorno", "retorno"), ("paralelo", "paralelo"), ("PE", "PE"))
                    if x in todas]
        cheio = ocupacao is None or ocupacao > OCUPACAO * 100 + 1e-6
        t.linhas.append(Linha([
            f"{nomes.get(d.origem, '?')} → {nomes.get(d.destino, '?')}", nivel.nome if nivel else "",
            ", ".join(nome for nome, _, _ in grupos) or "—",
            ", ".join(contagem) or "—",
            " / ".join(_simples(s) for s in sorted(set(secoes))) or "—", _num(ed.comprimento(p, d), 2),
            str(dn) if dn else "nenhum serve", "—" if ocupacao is None else _num(ocupacao)], "erro" if cheio else ""))
    if t.linhas:
        _notas(t, [f"Ocupação admitida: {OCUPACAO * 100:.0f} % da área útil do eletroduto."])


def _cabos(f, t, _):
    r = f.relacao
    t.colunas = ["Função", "Seção (mm²)", "Tipo", "Medido (m)", f"Compra, com {r.sobra * 100:.0f} % de sobra (m)"]
    t.linhas = [Linha([x.funcao, _simples(x.secao), x.tipo, _num(x.liquido), _num(x.compra)]) for x in r.totais]
    if r.estimados:
        _notas(t, ["Fora do total, por não terem caminho de eletrodutos: "
                   + ", ".join(dict.fromkeys(x.circuito for x in r.estimados)) + "."])


def _cabos_circuito(f, t, _):
    t.colunas = ["Circuito", "Quadro", "Função", "Seção (mm²)", "Cor (sugestão)", "Comprimento (m)", "Origem"]
    soma: dict = {}
    for x in [*f.relacao.trechos, *f.relacao.alimentadores, *f.relacao.estimados]:
        funcao = f"fase {x.fase}" if x.funcao == "fase" else x.funcao
        chave = (x.circuito, x.quadro, funcao, x.secao, x.cor, x.origem)
        soma[chave] = soma.get(chave, 0.0) + x.metros
    for (circ, quadro, funcao, secao, cor, origem), m in sorted(soma.items(), key=lambda i: (el.ordem(i[0][0]), i[0][2:])):
        t.linhas.append(Linha([circ, quadro, funcao, _simples(secao), cor, _num(m), origem]))


def _parametros(f, t, _):
    cfg = el.config(f.p)
    t.colunas = ["Parâmetro", "Valor adotado"]
    fn, ff = SISTEMAS[cfg.sistema]
    linhas = [("Tensões", f"{fn} V entre fase e neutro, {ff} V entre fases"), ("Esquema de aterramento", cfg.esquema),
              ("Isolação dos condutores", cfg.isolacao), ("Método de instalação", cfg.metodo),
              ("Temperatura ambiente", f"{_simples(cfg.temperatura)} °C, fator "
               + _num(DE_CABO.fator_temperatura(cfg.temperatura, cfg.isolacao), 2)),
              ("Circuitos agrupados", f"{cfg.agrupados}, fator {_num(DE_CABO.fator_agrupamento(cfg.agrupados), 2)}"),
              ("Fator de potência", _num(cfg.fp, 2)), ("Queda de tensão no circuito", f"até {_simples(cfg.dv_terminal)} %"),
              ("Queda de tensão total", f"até {_simples(cfg.dv_total)} %"),
              ("Desequilíbrio entre fases", f"até {_simples(cfg.limite_desequilibrio)} % (critério de projeto)"),
              ("Ocupação dos eletrodutos", f"até {OCUPACAO * 100:.0f} %"), ("Cabo", cabos.tipo_do_cabo(f.p))]
    t.linhas = [Linha(list(x)) for x in linhas]


def _avisos(f, t, _):
    t.colunas = ["Gravidade", "Local", "Aviso"]
    todos = {(a.gravidade, a.local, a.texto) for a in [*f.res.avisos, *f.fiacao.avisos]}
    ordem = {"erro": 0, "aviso": 1, "nota": 2}
    t.linhas = [Linha(list(a), "erro" if a[0] == "erro" else "")
                for a in sorted(todos, key=lambda a: (ordem.get(a[0], 3), el.ordem(a[1]), a[2]))]


# -- materiais --
def _quantidade(v) -> str:
    return "—" if v is None else f"{v:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _reais(v) -> str:
    return "—" if v is None else f"{v:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def _materiais(f, t, _):
    t.colunas = ["Peça", "Código", "Quantidade", "Unidade", "Origem"]
    grupo = None
    for i in f.lista.itens:
        if i.grupo != grupo:
            grupo = i.grupo
            t.linhas.append(Linha([grupo], "grupo"))
        t.linhas.append(Linha([i.descricao, i.codigo, _quantidade(i.quantidade), i.unidade, i.origem]))
    if t.linhas:
        _notas(t, f.lista.avisos)


def _orcamento(f, t, _):
    t.colunas = ["Peça", "Código", "Quantidade", "Unidade", "Preço unitário (R$)", "Total (R$)"]
    soma: dict = {}                              # a mesma peça vinda de origens diferentes é uma compra só
    for i in f.lista.itens:
        if i.origem in listagem.ORIGENS_COM_PRECO and i.quantidade is not None:
            chave = (i.grupo, i.descricao, i.codigo, i.unidade, i.preco)
            soma[chave] = soma.get(chave, 0) + i.quantidade
    if not soma:
        return
    por_grupo: dict = {}
    for chave, n in soma.items():
        por_grupo.setdefault(chave[0], []).append((*chave[1:], n))
    for grupo, itens in por_grupo.items():
        t.linhas.append(Linha([grupo], "grupo"))
        for descricao, codigo, unidade, preco, n in itens:
            t.linhas.append(Linha([descricao, codigo, _quantidade(n), unidade, _reais(preco),
                                   _reais(None if preco is None else preco * n)]))
        com_preco = [x[3] * x[4] for x in itens if x[3] is not None]
        parcial = sum(com_preco) if com_preco else None        # sem preço nenhum não é «zero reais»
        t.linhas.append(Linha([f"Subtotal: {grupo}", "", "", "", "", _reais(parcial)], "total"))
    sem = sum(1 for chave in soma if chave[4] is None)
    t.linhas.append(Linha(["TOTAL DOS MATERIAIS", "", "", "", "",
                           _reais(f.lista.total_com_preco if sem < len(soma) else None)], "total"))
    _notas(t, [f"Atenção: {sem} de {len(soma)} itens sem preço no cadastro de peças. O total é parcial." if sem else "",
               "Só materiais: mão de obra, impostos e BDI não estão incluídos. Preços do cadastro de peças.",
               *f.lista.avisos])


# -- simbologia --
_FORA_DA_NORMA = {"forca", "inteligente", "controle_ventilador", "ventilador", "painel", "rj45", "patch", "rack", "ap",
                  "cftv", "inversor", "bateria", "controlador", "stringbox", "dps", "terra", "bep", "captor", "fv",
                  "padrao"}
_MODELOS_FORA = {"Plafon", "Lustre", "Pendente", "Trilho", "Fita LED", "Balizador", "Luminária de piso",
                 "Arandela externa"}
_SECOES = {1: "de 1 seção", 2: "de 2 seções", 3: "de 3 seções"}


def descrever(cat, e, ff=()) -> tuple:
    """(descrição do símbolo como desenhado, está nas tabelas conferidas da NBR 5444)."""
    if e.tipo not in cat:
        return f"Ponto de tipo desconhecido ({e.tipo})", False
    ficha, q = cat[e.tipo], e.params
    simbolo, nome, extras = ficha["simbolo"], ficha["nome"], []
    norma = simbolo not in _FORA_DA_NORMA and q.get("modelo") not in _MODELOS_FORA
    if simbolo.startswith("tomada"):
        local = q.get("local")
        nome = "Tomada de piso" if local == "Piso" else \
            f"Tomada {simbolos.nivel_da_tomada(float(q.get('altura', 0.3)))} 2P+T"
        if local == "Externa com tampa":
            extras.append("externa, com tampa")
        if q.get("circuito") in ff:
            extras.append("fase/fase")
        if q.get("acessorio") == "USB":
            extras.append("com USB")
        norma = local != "Externa com tampa" and q.get("acessorio") != "USB"
    elif simbolo in ("interruptor", "interruptor_tomada"):
        funcao, n = q.get("funcao", "Simples"), int(q.get("teclas", 1))
        nome = f"Interruptor {funcao.lower()} " + _SECOES.get(n, f"de {n} seções") if funcao == "Simples" else \
            f"Interruptor {funcao.lower()}"
        norma = funcao != "Dimmer"
        if simbolo == "interruptor_tomada":
            nome += f" com tomada {simbolos.nivel_da_tomada(float(q.get('altura', 1.1)))}"
    elif simbolo == "forca":
        aparelho = q.get("aparelho", "")
        sigla = simbolos.SIGLAS_DE_APARELHO.get(aparelho)
        nome = f"Ponto de força: {aparelho.lower()}" + (f" ({sigla})" if sigla else "")
        norma = aparelho in ("Bomba", "Portão")
    elif e.tipo == "luz_teto":
        modelo = q.get("modelo", "Ponto de luz")
        nome = "Ponto de luz no teto" + ("" if modelo == "Ponto de luz" else f": {modelo}")
    elif e.tipo == "arandela":
        nome = f"Ponto de luz na parede: {q.get('modelo', 'arandela')}"
    elif simbolo == "painel":
        extras.append("de embutir" if q.get("instalacao") != "Sobrepor" else "de sobrepor")
    elif simbolo == "ventilador":
        extras.append(str(q.get("luz", "")).lower())
    return nome + "".join(f", {x}" for x in extras if x), norma


def _do_elemento(cat, e, cor, ff) -> Desenho:
    if e.tipo == "painel_fv":                                  # na planta sai em tamanho real
        prims = [("linha" if x[0] == "L" else "poligono", x[1], False) for x in simbolos.primitivas("fv")]
        return Desenho(prims, cor)
    solto = copy.copy(e)
    solto.x = solto.y = solto.angulo = 0.0
    solto.parede = None
    return Desenho(list(planta.primitivas_elemento(cat, solto, 1.0, ff)), cor)


def _simbologia(f, t, _):
    p, cat, ff = f.p, f.cat, planta.fase_fase(f.p)
    cores = {c.nome: c.cor for c in p.camadas}
    t.colunas = ["Símbolo", "Descrição", "Altura (m)", "Quantidade"]
    grupos: dict = {}
    for e in p.elementos:
        descricao, norma = descrever(cat, e, ff)
        g = grupos.setdefault(descricao, [e, norma, set(), 0])
        g[2].add(round(float(e.params.get("altura") or 0), 2))
        g[3] += 1
    ordem = {c: k for k, c in enumerate(cat.categorias)}
    fora = False
    for descricao, (e, norma, alturas, n) in sorted(grupos.items(), key=lambda i: (
            ordem.get(cat[i[1][0].tipo]["categoria"], 99) if i[1][0].tipo in cat else 100, i[0])):
        fora = fora or not norma
        hs = [_num(h, 2) for h in sorted(alturas)]
        t.linhas.append(Linha([_do_elemento(cat, e, cores.get(e.camada, "#374151"), ff),
                               descricao + ("" if norma else " *"),
                               "; ".join(hs) if len(hs) <= 3 else f"{hs[0]} a {hs[-1]}", str(n)]))
    for camada in dict.fromkeys(d.camada for d in p.eletrodutos):
        metros = sum(ed.comprimento(p, d) for d in p.eletrodutos if d.camada == camada)
        outra = "" if camada == "Eletrodutos" else f", camada {camada}"
        t.linhas.append(Linha([Desenho([("linha", [(-0.9, 0), (0.9, 0)], False)], cores.get(camada, "#374151")),
                               f"Eletroduto no teto ou na parede{outra}", "—", f"{_num(metros)} m"]))
    try:
        fi = f.fiacao if p.eletrodutos else None
    except (ErroCalculo, ValueError, TypeError, KeyError):
        fi = None                                              # sem cálculo, a planta também não mostra os fios
    if fi is not None:
        cor = cores.get("Eletrodutos", "#374151")
        usadas = {x for d in p.eletrodutos for _, funcoes, _ in planta._por_circuito(fi, d.id) for x in funcoes}
        nomes = {"fase": "Condutor fase", "neutro": "Condutor neutro", "PE": "Condutor de proteção (terra, PE)",
                 "retorno": "Condutor de retorno"}
        if "paralelo" in usadas:
            usadas.add("retorno")
            nomes["retorno"] += ", e paralelo entre interruptores"
        for funcao, nome in nomes.items():
            if funcao in usadas:
                linhas, _ = planta.tracos_dos_condutores([funcao], 0.3, 0.35)
                t.linhas.append(Linha([Desenho([("linha", [(-0.7, 0), (0.7, 0)], False)]
                                               + [("linha", x, False) for x in linhas], cor), nome, "—", "—"]))
        if usadas:
            t.linhas.append(Linha(["-1-", "Número do circuito, junto do ponto e sobre o eletroduto", "—", "—"]))
            t.linhas.append(Linha([f"2,5 ø25", "Seção dos condutores em mm² e diâmetro do eletroduto em mm. Sem indicação: "
                                   f"{_simples(planta.SECAO_SUBENTENDIDA)} mm² e ø{planta.DIAMETRO_SUBENTENDIDO} mm",
                                   "—", "—"]))
    if p.comandos:
        t.linhas.append(Linha(["a, b, c", "Comando: a mesma letra no interruptor e no ponto de luz que ele liga", "—", "—"]))
    if fora:
        _notas(t, ["* Símbolo adotado pelo programa, ou com acréscimo dele: não está nas tabelas da NBR 5444 conferidas."])


_MONTAR = {"cargas": _cargas, "circuitos": _circuitos, "quadros": _quadros, "demanda": _demanda,
           "eletrodutos": _eletrodutos, "cabos": _cabos, "cabos_circuito": _cabos_circuito,
           "parametros": _parametros, "avisos": _avisos, "materiais": _materiais, "orcamento": _orcamento,
           "simbologia": _simbologia}
