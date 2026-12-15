# SPDX-License-Identifier: GPL-3.0-or-later
"""Excel e CSV: a lista de materiais para fora e o cadastro de peças de ida e volta.

A importação é tudo ou nada: qualquer linha com problema recusa o arquivo inteiro, dizendo a linha, e ela nunca
exclui peça. Textos que começam com «=» são gravados como texto, para a planilha não os executar."""
from __future__ import annotations

import datetime
import math
import os
import re
import unicodedata
from pathlib import Path

import openpyxl
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font

from ..calculo import demanda_light
from ..calculo import quadro_cargas as qc
from ..materiais.cadastro import ErroCadastro, Peca, _conferir_peca, ler_preco

CABECALHO_LISTA = ["Grupo", "Peça", "Código", "Quantidade", "Unidade", "Origem", "Preço unitário", "Preço total",
                   "Observação"]
COLUNAS_PECAS = [("identificador", "id"), ("grupo", "grupo"), ("descrição", "descricao"), ("unidade", "unidade"),
                 ("código", "codigo"), ("preço", "preco")]


class ErroPlanilha(ValueError):
    """Problema ao ler ou gravar uma planilha; a mensagem é mostrada ao usuário."""


# -- lista de materiais --
def dinheiro(v) -> str:
    return f"{v:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def rodape(lista) -> str:
    return (f"Soma das linhas com preço (parcial, não é orçamento): R$ {dinheiro(lista.total_com_preco)} · "
            f"{lista.sem_preco} linha(s) sem preço")


def _valores(item) -> list:
    return [item.grupo, item.descricao, item.codigo, item.quantidade, item.unidade, item.origem, item.preco,
            item.total, item.observacao]


def _notas(lista, p) -> list:
    return ([f"Projeto: {p.nome}", f"Data: {datetime.date.today():%d/%m/%Y}", "", "Premissas"] + lista.premissas
            + ["", "Avisos"] + lista.avisos + ["", rodape(lista),
                                               "Projeto elétrico incompleto: não usar para obra."])


def _escrever(aba, linha: int, valores) -> list:
    celulas = []
    for coluna, v in enumerate(valores, 1):
        if isinstance(v, str):
            v = ILLEGAL_CHARACTERS_RE.sub("", v)
        c = aba.cell(linha, coluna, v if v != "" else None)
        if isinstance(v, str) and v:
            c.data_type = "s"                                  # nunca fórmula
        celulas.append(c)
    return celulas


def _salvar(wb, caminho) -> None:
    caminho = Path(caminho)
    tmp = caminho.with_name(caminho.name + ".tmp")
    try:
        wb.save(tmp)
        os.replace(tmp, caminho)
    except OSError as e:
        raise ErroPlanilha(f"Não foi possível gravar «{caminho}» (o arquivo está aberto em outro programa?): {e}") from e
    finally:
        if tmp.exists():
            tmp.unlink()


def _tabela(aba, cabecalho, larguras) -> None:
    for c in _escrever(aba, 1, cabecalho):
        c.font = Font(bold=True)
    for k, largura in enumerate(larguras):
        aba.column_dimensions[openpyxl.utils.get_column_letter(k + 1)].width = largura
    aba.freeze_panes = "A2"


def exportar_lista(lista, p, caminho) -> None:
    wb = openpyxl.Workbook()
    aba = wb.active
    aba.title = "Materiais"
    _tabela(aba, CABECALHO_LISTA, (18, 70, 16, 12, 9, 24, 14, 14, 60))
    for n, item in enumerate(lista.itens, 2):
        celulas = _escrever(aba, n, _valores(item))
        celulas[2].number_format = "@"
        for k in (6, 7):
            celulas[k].number_format = "#,##0.00"
    notas = wb.create_sheet("Premissas e avisos")
    notas.column_dimensions["A"].width = 120
    for n, texto in enumerate(_notas(lista, p), 1):
        for c in _escrever(notas, n, [texto]):
            c.alignment = Alignment(wrap_text=True, vertical="top")
    _salvar(wb, caminho)


def _campo_csv(v) -> str:
    if v is None:
        return ""
    if isinstance(v, str):
        v = v.replace(";", ",").replace("\r", " ").replace("\n", " ")
        return "'" + v if v[:1] in ("=", "+", "-", "@", "\t") else v        # o Excel executaria
    return str(v)


def csv_lista(lista, p) -> str:
    saida = [";".join(CABECALHO_LISTA)]
    for item in lista.itens:
        v = _valores(item)
        if v[3] is not None:
            v[3] = f"{v[3]:g}".replace(".", ",")
        for k in (6, 7):
            if v[k] is not None:
                v[k] = f"{v[k]:.2f}".replace(".", ",")
        saida.append(";".join(_campo_csv(x) for x in v))
    saida += [""] + [_campo_csv(x) for x in _notas(lista, p)]
    return "\n".join(saida) + "\n"


# -- quadro de cargas --
def exportar_cargas(doc, caminho) -> None:
    """Uma aba por quadro, mais as notas (com a demanda da entrada e todos os avisos)."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    usados = set()
    for q in doc.quadros:
        base = re.sub(r"[\\/*?:\[\]]", "-", q.nome).strip("' ")[:28] or "Quadro"
        nome, k = base, 2
        while nome.lower() in usados:
            nome, k = f"{base[:25]} {k}", k + 1
        usados.add(nome.lower())
        aba = wb.create_sheet(nome)
        _tabela(aba, qc.CABECALHO, (11, 30, 12, 10, 10, 8, 11, 11, 11, 11, 9, 11, 11, 12, 10, 11, 9, 18, 11))
        for n, linha in enumerate(q.linhas, 2):
            for c in _escrever(aba, n, qc.valores(linha)):
                if not linha.valido:
                    c.font = Font(color="B91C1C")
        fim = len(q.linhas) + 2
        for c in _escrever(aba, fim, qc.total(q)):
            c.font = Font(bold=True)
        for n, texto in enumerate(qc.resumo(q), fim + 2):
            _escrever(aba, n, [texto])
    notas = wb.create_sheet("Notas e avisos" if "notas e avisos" not in usados else "Notas e avisos do projeto")
    notas.column_dimensions["A"].width = 120
    for n, texto in enumerate(_notas_cargas(doc), 1):
        for c in _escrever(notas, n, [texto]):
            c.alignment = Alignment(wrap_text=True, vertical="top")
    _salvar(wb, caminho)


def _notas_cargas(doc) -> list:
    demanda = ["", "Demanda da entrada", *demanda_light.texto(doc.demanda)] if doc.demanda else []
    return ([f"Projeto: {doc.projeto}", f"Data: {datetime.date.today():%d/%m/%Y}",
             f"Sistema {doc.sistema} V · aterramento {doc.esquema}", "", "Notas", *doc.notas, *demanda, "", "Avisos"]
            + [f"[{a.gravidade}] {a.local}: {a.texto}" for a in doc.avisos]
            + ["", "Projeto elétrico incompleto: não usar para obra."])


def csv_cargas(doc) -> str:
    def campo(v):
        return _campo_csv(v) if isinstance(v, str) or v is None else f"{v:.10g}".replace(".", ",")
    saida = []
    for q in doc.quadros:
        saida += [_campo_csv(f"Quadro {q.nome}"), ";".join(qc.CABECALHO)]
        saida += [";".join(campo(v) for v in x) for x in [*map(qc.valores, q.linhas), qc.total(q)]]
        saida += [_campo_csv(x) for x in qc.resumo(q)] + [""]
    return "\n".join(saida + [_campo_csv(x) for x in _notas_cargas(doc)]) + "\n"


# -- cadastro de peças --
def exportar_pecas(cad, caminho, extras=()) -> None:
    """``extras``: peças que o projeto usa e ainda não estão no cadastro, para receberem código e preço."""
    wb = openpyxl.Workbook()
    aba = wb.active
    aba.title = "Peças"
    _tabela(aba, [nome for nome, _ in COLUNAS_PECAS], (30, 18, 70, 9, 20, 12))
    todas = cad.pecas() + [x for x in extras if cad.peca(x.id) is None]
    for n, peca in enumerate(todas, 2):
        celulas = _escrever(aba, n, [getattr(peca, campo) for _, campo in COLUNAS_PECAS])
        celulas[4].number_format = "@"                     # código continua texto quando editado no Excel
        celulas[5].number_format = "#,##0.00"
    _salvar(wb, caminho)


def _chave(texto) -> str:
    sem = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return sem.strip().lower()


def _vazia(celula) -> bool:
    return celula is None or celula.value is None or str(celula.value).strip() == ""


def _texto(celula) -> str:
    if _vazia(celula):
        return ""
    v = celula.value
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _preco(celula):
    if _vazia(celula):
        return None
    v = celula.value
    if isinstance(v, str):
        return ler_preco(v)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
        raise ErroCadastro(f"Preço inválido: «{v}».")
    return float(v)


def ler_pecas(caminho) -> list:
    try:
        wb = openpyxl.load_workbook(caminho)                  # com as fórmulas, para poder recusá-las
        aba = wb["Peças"] if "Peças" in wb.sheetnames else wb.worksheets[0]
        linhas = [list(r) for r in aba.iter_rows()]
    except Exception as e:                                    # arquivo ausente, corrompido ou que não é XLSX
        raise ErroPlanilha(f"Não foi possível ler «{caminho}» como planilha .xlsx: {e}") from e
    primeira = next((k for k, r in enumerate(linhas) if not all(_vazia(c) for c in r)), None)
    if primeira is None:
        raise ErroPlanilha("A planilha está vazia.")
    nomes = {_chave(c.value): k for k, c in enumerate(linhas[primeira]) if not _vazia(c)}
    faltam = [nome for nome, _ in COLUNAS_PECAS if _chave(nome) not in nomes]
    if faltam:
        raise ErroPlanilha("Falta a coluna «" + "», «".join(faltam) + "» no cabeçalho da planilha.")
    pecas, vistos = [], {}
    for r in linhas[primeira + 1:]:
        celulas = {campo: (r[nomes[_chave(nome)]] if nomes[_chave(nome)] < len(r) else None)
                   for nome, campo in COLUNAS_PECAS}
        if all(_vazia(c) for c in celulas.values()):
            continue
        numero = next(c.row for c in celulas.values() if not _vazia(c))
        for c in celulas.values():
            if c is not None and c.data_type == "f":
                raise ErroPlanilha(f"Planilha, linha {numero}: há uma fórmula; cole apenas o valor.")
        try:
            peca = _conferir_peca(Peca(_texto(celulas["id"]), _texto(celulas["grupo"]),
                                       _texto(celulas["descricao"]), _texto(celulas["unidade"]),
                                       _texto(celulas["codigo"]), _preco(celulas["preco"])))
        except ErroCadastro as e:
            raise ErroPlanilha(f"Planilha, linha {numero}: {e}") from e
        if peca.id in vistos:
            raise ErroPlanilha(f"Planilha, linha {numero}: identificador «{peca.id}» repetido (já está na linha "
                               f"{vistos[peca.id]}).")
        vistos[peca.id] = numero
        pecas.append(peca)
    if not pecas:
        raise ErroPlanilha("A planilha não tem nenhuma peça.")
    return pecas


def _alteradas(cad, pecas, extras) -> list:
    """O que a planilha realmente muda: uma peça do projeto que voltou sem nada preenchido não é cadastrada."""
    return [p for p in pecas if cad.peca(p.id) != p and p not in extras]


def previa(cad, pecas, extras=()):
    """(ids que mudam, ids novos)."""
    alteradas = _alteradas(cad, pecas, list(extras))
    return ([p.id for p in alteradas if cad.peca(p.id) is not None],
            [p.id for p in alteradas if cad.peca(p.id) is None])


def aplicar(cad, pecas, extras=()) -> None:
    for peca in _alteradas(cad, pecas, list(extras)):
        cad.salvar_peca(peca)
