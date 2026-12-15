# SPDX-License-Identifier: GPL-3.0-or-later
"""Os itens da paleta: um tipo de ponto com opções prontas.

Os de fábrica vêm de ``dados/paleta.json``. Favoritos, recentes e os itens do usuário ficam no arquivo dele; um
arquivo com erro é recusado, vale vazio e **não é sobrescrito**."""
from __future__ import annotations

import json
import os
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

FABRICA = Path(__file__).resolve().parent.parent / "dados" / "paleta.json"
MEUS = "Meus itens"
MAXIMO_RECENTES = 8
# o que identifica um ponto em particular não vai para um item reutilizável
SO_DO_PONTO = ("circuito", "comanda", "nome_qd", "quadro", "ponto", "nome_rack", "nome_uc")


class ErroPaleta(ValueError):
    """Problema na paleta; a mensagem é mostrada ao usuário."""


@dataclass(frozen=True)
class Item:
    id: str
    aba: str
    grupo: str
    nome: str
    tipo: str
    params: dict = field(default_factory=dict, hash=False)
    do_usuario: bool = False


def _simples(texto) -> str:
    sem = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return sem.lower()


def _conferir_usuario(dados) -> dict:
    if not isinstance(dados, dict):
        raise ErroPaleta("o conteúdo não é uma paleta.")
    saida = {"favoritos": dados.get("favoritos", []), "recentes": dados.get("recentes", []),
             "meus": dados.get("meus", [])}
    for chave in ("favoritos", "recentes"):
        if not isinstance(saida[chave], list) or not all(isinstance(x, str) for x in saida[chave]):
            raise ErroPaleta(f"«{chave}» deveria ser uma lista de textos.")
    if not isinstance(saida["meus"], list):
        raise ErroPaleta("«meus» deveria ser uma lista.")
    for m in saida["meus"]:
        if (not isinstance(m, dict) or not all(isinstance(m.get(k), str) and m.get(k) for k in ("id", "nome", "tipo"))
                or not isinstance(m.get("params"), dict)):
            raise ErroPaleta("há um item seu mal escrito.")
    proximo = dados.get("proximo", 1)
    saida["proximo"] = proximo if type(proximo) is int and 0 < proximo < 10**9 else 1
    return saida


class Paleta:
    def __init__(self, cat, usuario=None, arquivo=None, recusado: bool = False):
        self.cat = cat
        usuario = usuario or {"favoritos": [], "recentes": [], "meus": []}
        self._favoritos = list(dict.fromkeys(usuario["favoritos"]))
        self._recentes = list(dict.fromkeys(usuario["recentes"]))
        self._meus = list(usuario["meus"])              # guardados como estão, mesmo os que não aparecem
        self._proximo = usuario.get("proximo", 1)       # número de item removido não volta
        self.arquivo = Path(arquivo) if arquivo else None
        self._recusado = recusado
        fabrica = json.loads(FABRICA.read_text(encoding="utf-8"))["itens"]
        self._fabrica = [i for i in (self._montar(d, d["grupo"], False) for d in fabrica) if i is not None]
        com_item = {i.tipo for i in self._fabrica}      # tipo que o usuário pôs no catálogo dele também lança
        self._fabrica += [Item(f"tipo:{e['id']}", e["categoria"], "Outros", e["nome"], e["id"], {})
                          for e in cat.elementos if e["id"] not in com_item]

    def _montar(self, d, grupo, do_usuario):
        """O item, só com opções que o tipo tem e valores que ele aceita; None se o tipo não existe."""
        if d["tipo"] not in self.cat:
            return None
        cheios = self.cat.normalizar(d["tipo"], d["params"])
        conhecidas = {q["key"] for q in self.cat[d["tipo"]]["params"]}
        params = {k: cheios[k] for k in d["params"] if k in conhecidas and k not in SO_DO_PONTO}
        return Item(d["id"], self.cat[d["tipo"]]["categoria"], grupo, d["nome"], d["tipo"], params, do_usuario)

    @classmethod
    def carregar(cls, cat, arquivo_usuario=None):
        """(paleta, avisos)."""
        if arquivo_usuario is None or not Path(arquivo_usuario).exists():
            return cls(cat, arquivo=arquivo_usuario), []
        try:
            dados = _conferir_usuario(json.loads(Path(arquivo_usuario).read_text(encoding="utf-8-sig")))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ErroPaleta) as e:
            return (cls(cat, arquivo=arquivo_usuario, recusado=True),
                    [f"As suas preferências da paleta ({arquivo_usuario}) foram recusadas: {e} A paleta abre sem "
                     "favoritos e itens seus; o arquivo não será alterado até ser corrigido ou apagado."])
        return cls(cat, dados, arquivo_usuario), []

    def recarregar(self) -> None:
        """Relê o arquivo antes de uma mudança: outra janela do programa pode ter gravado nele. Se ele passou a
        ter erro, o que está na memória fica e nada é gravado por cima."""
        if self.arquivo is None:
            return
        if not self.arquivo.exists():
            self._recusado = False
            return
        try:
            dados = _conferir_usuario(json.loads(self.arquivo.read_text(encoding="utf-8-sig")))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ErroPaleta):
            self._recusado = True
            return
        self._recusado = False
        self.voltar((dict.fromkeys(dados["favoritos"]), dict.fromkeys(dados["recentes"]), dados["meus"],
                     dados["proximo"]))

    def gravar(self) -> None:
        if self._recusado or self.arquivo is None:
            raise ErroPaleta("A paleta não foi gravada: o seu arquivo tem um erro (corrija ou apague o arquivo e "
                             "reabra o programa)." if self._recusado else
                             "A paleta não foi gravada: não há arquivo definido.")
        tmp = self.arquivo.with_name(self.arquivo.name + ".tmp")
        try:
            self.arquivo.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps({"favoritos": self._favoritos, "recentes": self._recentes, "meus": self._meus,
                                       "proximo": self._proximo},
                                      ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
            os.replace(tmp, self.arquivo)
        except OSError as e:
            raise ErroPaleta(f"A paleta não foi gravada: {e}") from e
        finally:
            if tmp.exists():
                tmp.unlink()

    # -- consulta --
    def _meus_validos(self) -> list:
        return [i for i in (self._montar(m, MEUS, True) for m in self._meus) if i is not None]

    def _todos(self) -> list:
        return self._fabrica + self._meus_validos()

    def item(self, ident):
        return next((i for i in self._todos() if i.id == ident), None)

    def abas(self) -> list:
        com_itens = {i.aba for i in self._todos()}
        return [c for c in self.cat.categorias if c in com_itens]

    def grupos(self, aba: str) -> list:
        """[(grupo, itens)] na ordem do arquivo; «Meus itens» por último."""
        saida: dict = {}
        for i in sorted((i for i in self._todos() if i.aba == aba), key=lambda i: i.do_usuario):
            saida.setdefault(i.grupo, []).append(i)
        return list(saida.items())

    def buscar(self, texto: str) -> list:
        """Itens em que todas as palavras aparecem no nome, no grupo, na aba, no tipo de ponto ou nas opções que o
        item já traz escolhidas, sem ligar para acento ou maiúscula."""
        palavras = _simples(texto).split()
        if not palavras:
            return []
        return [i for i in self._todos() if all(w in self._texto_de_busca(i) for w in palavras)]

    def _texto_de_busca(self, item) -> str:
        opcoes = [v for v in item.params.values() if isinstance(v, str)]
        return _simples(" ".join([item.nome, item.grupo, item.aba, self.cat[item.tipo]["nome"], *opcoes]))

    def _pelos_ids(self, ids) -> list:
        indice = {i.id: i for i in self._todos()}
        return [indice[i] for i in ids if i in indice]

    def favoritos(self) -> list:
        return self._pelos_ids(self._favoritos)

    def recentes(self) -> list:
        return self._pelos_ids(self._recentes)[:MAXIMO_RECENTES]

    def e_favorito(self, ident) -> bool:
        return ident in self._favoritos

    # -- volta atrás, para a tela não mostrar como salvo o que não foi gravado --
    def estado(self):
        return list(self._favoritos), list(self._recentes), [dict(m) for m in self._meus], self._proximo

    def voltar(self, estado) -> None:
        self._favoritos, self._recentes, self._meus = list(estado[0]), list(estado[1]), [dict(m) for m in estado[2]]
        self._proximo = estado[3]

    # -- mudanças (chame gravar depois) --
    def alternar_favorito(self, ident) -> None:
        if ident in self._favoritos:
            self._favoritos.remove(ident)
        elif self.item(ident) is not None:
            self._favoritos.append(ident)

    def usar(self, ident) -> None:
        if self.item(ident) is not None:
            self._recentes = [ident] + [i for i in self._recentes if i != ident]
            del self._recentes[MAXIMO_RECENTES * 2:]

    def salvar_item(self, nome: str, tipo: str, params: dict) -> Item:
        nome = str(nome).strip()
        if not nome:
            raise ErroPaleta("Dê um nome ao item.")
        if tipo not in self.cat:
            raise ErroPaleta(f"Tipo de ponto desconhecido: {tipo}.")
        usados = {i.nome for i in self._todos()} | {m["nome"] for m in self._meus}
        final, k = nome, 2
        while final in usados:
            final, k = f"{nome} ({k})", k + 1
        usados_ = [int(m["id"][4:]) for m in self._meus if m["id"].startswith("meu:") and m["id"][4:].isdigit()]
        numero = max([self._proximo - 1, *usados_]) + 1
        self._proximo = numero + 1
        cheios = self.cat.normalizar(tipo, params)
        guardar = {k: v for k, v in cheios.items() if k not in SO_DO_PONTO}
        registro = {"id": f"meu:{numero}", "nome": final, "tipo": tipo, "params": guardar}
        self._meus.append(registro)
        return self._montar(registro, MEUS, True)

    def remover_item(self, ident) -> None:
        if not any(m["id"] == ident for m in self._meus):
            raise ErroPaleta("Só os seus itens podem ser removidos da paleta.")
        self._meus = [m for m in self._meus if m["id"] != ident]
        self._favoritos = [i for i in self._favoritos if i != ident]
        self._recentes = [i for i in self._recentes if i != ident]
