# SPDX-License-Identifier: GPL-3.0-or-later
"""Catálogo de elementos, lido de um JSON editável pelo usuário e validado."""
from __future__ import annotations

import json
import math
from pathlib import Path

FABRICA = Path(__file__).resolve().parent.parent / "dados" / "catalogo.json"
MONTAGENS = ("parede", "teto", "piso")
TIPOS = ("float", "int", "escolha", "texto")


class ErroCatalogo(ValueError):
    pass


def _exigir(d, chaves, onde):
    if not isinstance(d, dict):
        raise ErroCatalogo(f"{onde}: deveria ser um objeto.")
    for k in chaves:
        if k not in d:
            raise ErroCatalogo(f"{onde}: falta «{k}».")


def _validar(dados) -> list:
    _exigir(dados, ["elementos"], "catálogo")
    if not isinstance(dados["elementos"], list) or not dados["elementos"]:
        raise ErroCatalogo("catálogo: «elementos» deve ser uma lista não vazia.")
    vistos = set()
    for n, e in enumerate(dados["elementos"], 1):
        _exigir(e, ["id", "nome", "categoria", "montagem", "simbolo", "params"], f"elemento nº {n}")
        onde = f"elemento «{e['id']}»"
        if e["id"] in vistos:
            raise ErroCatalogo(f"{onde}: id repetido.")
        vistos.add(e["id"])
        if e["montagem"] not in MONTAGENS:
            raise ErroCatalogo(f"{onde}: montagem deve ser uma de {', '.join(MONTAGENS)}.")
        for q in e["params"]:
            _exigir(q, ["key", "rotulo", "tipo", "padrao"], f"{onde}, parâmetro")
            aqui = f"{onde}, parâmetro «{q['key']}»"
            if q["tipo"] not in TIPOS:
                raise ErroCatalogo(f"{aqui}: tipo desconhecido «{q['tipo']}».")
            if q["tipo"] in ("float", "int"):
                _exigir(q, ["min", "max"], aqui)
                if not all(isinstance(q[k], (int, float)) for k in ("min", "max", "padrao")):
                    raise ErroCatalogo(f"{aqui}: min, max e padrao devem ser números.")
                if not q["min"] <= q["padrao"] <= q["max"]:
                    raise ErroCatalogo(f"{aqui}: padrao fora de min e max.")
            if q["tipo"] == "escolha":
                _exigir(q, ["opcoes"], aqui)
                if q["padrao"] not in q["opcoes"]:
                    raise ErroCatalogo(f"{aqui}: padrao não está em opcoes.")
    return dados["elementos"]


def _somar(dele: dict, de_fabrica: dict | None) -> dict:
    """A opção do arquivo do usuário vale; escolhas e faixas que a fábrica tem a mais continuam disponíveis."""
    if de_fabrica is None or dele["tipo"] != de_fabrica["tipo"]:
        return dele
    if dele["tipo"] == "escolha":
        extras = [o for o in de_fabrica["opcoes"] if o not in dele["opcoes"]]
        return {**dele, "opcoes": list(dele["opcoes"]) + extras, "de_fabrica": list(de_fabrica["opcoes"])}
    if dele["tipo"] in ("float", "int"):
        return {**dele, "min": min(dele["min"], de_fabrica["min"]), "max": max(dele["max"], de_fabrica["max"])}
    return dele


def _combinar(fabrica: list, usuario: list) -> list:
    """O que está no arquivo do usuário vale; itens e opções de fábrica que faltam nele continuam aparecendo.
    Assim uma cópia feita por uma versão anterior não esconde o que a atualização trouxe."""
    dele = {e["id"]: e for e in usuario}
    saida = []
    for base in fabrica:
        e = dele.pop(base["id"], None)
        if e is None:
            saida.append(base)
            continue
        tem = {q["key"] for q in e["params"]}
        de_fabrica = {q["key"]: q for q in base["params"]}
        dele_ = [_somar(q, de_fabrica.get(q["key"])) for q in e["params"]]
        # o que a cópia antiga não tinha (opções novas e marcas de comportamento) vem do de fábrica
        saida.append({**base, **e, "params": dele_ + [q for q in base["params"] if q["key"] not in tem]})
    return saida + list(dele.values())


def _ler(caminho) -> list:
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise ErroCatalogo(f"JSON inválido na linha {e.lineno}, coluna {e.colno}: {e.msg}.") from e
    except (OSError, UnicodeDecodeError) as e:
        raise ErroCatalogo(f"não foi possível ler o arquivo: {e}.") from e
    return _validar(dados)


class Catalogo:
    def __init__(self, elementos):
        self.elementos = elementos
        self._por_id = {e["id"]: e for e in elementos}

    @classmethod
    def carregar(cls, caminho_usuario=None):
        """(catálogo, avisos). Arquivo do usuário com erro: avisa o motivo e usa o de fábrica."""
        if caminho_usuario is not None and Path(caminho_usuario).exists():
            try:
                return cls(_combinar(_ler(FABRICA), _ler(caminho_usuario))), []
            except ErroCatalogo as e:
                return cls(_ler(FABRICA)), [f"O catálogo {caminho_usuario} foi recusado: {e} "
                                            "Usando o catálogo de fábrica."]
        return cls(_ler(FABRICA)), []

    def __contains__(self, i):
        return i in self._por_id

    def __getitem__(self, i):
        return self._por_id[i]

    @property
    def categorias(self) -> list:
        return list(dict.fromkeys(e["categoria"] for e in self.elementos))

    def padroes(self, i) -> dict:
        return {q["key"]: q["padrao"] for q in self[i]["params"]}

    def normalizar(self, i, params) -> dict:
        """Completa e limita os parâmetros segundo a ficha."""
        out = {}
        for q in self[i]["params"]:
            v = (params or {}).get(q["key"], q["padrao"])
            try:
                if q["tipo"] == "float":
                    v = float(v)
                    if not math.isfinite(v):
                        raise ValueError(v)
                    v = min(max(v, q["min"]), q["max"])
                elif q["tipo"] == "int":
                    v = min(max(int(v), q["min"]), q["max"])
                elif q["tipo"] == "escolha":
                    v = v if v in q["opcoes"] else q["padrao"]
                else:
                    v = str(v)
            except (TypeError, ValueError, OverflowError):
                v = q["padrao"]
            out[q["key"]] = v
        return out
