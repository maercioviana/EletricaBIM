# SPDX-License-Identifier: GPL-3.0-or-later
"""Cadastro de peças e composições: o de fábrica mais o arquivo do usuário, que guarda só o que ele mudou.

Assim uma atualização traz peças novas sem apagar preços, códigos ou composições do usuário. Um arquivo com erro é
recusado: usa-se o de fábrica e nada é gravado por cima dele."""
from __future__ import annotations

import copy
import json
import math
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

FABRICA = Path(__file__).resolve().parent.parent / "dados" / "pecas.json"
GRUPOS = ("Caixas", "Acabamentos", "Módulos", "Iluminação", "Cabos", "Eletrodutos", "Acessórios",
          "Quadro e proteção", "Entrada", "Aterramento", "Dados", "Solar")
UNIDADES = ("un", "m", "cj", "polo")
CAMPOS = ("grupo", "descricao", "unidade", "codigo", "preco")


class ErroCadastro(ValueError):
    """Problema no cadastro; a mensagem é mostrada ao usuário."""


@dataclass(frozen=True)
class Peca:
    id: str
    grupo: str
    descricao: str
    unidade: str
    codigo: str = ""
    preco: float | None = None


def ler_preco(texto):
    """"" → sem preço; aceita vírgula decimal, ponto de milhar e «R$». Escrita que pode ser lida de dois jeitos é
    recusada: um preço mil vezes errado passaria sem ninguém notar."""
    t = str(texto).replace("R$", "").replace(" ", "").strip()
    if not t:
        return None
    if "," in t:
        valido = t != "," and re.fullmatch(r"(?:\d+|\d{1,3}(?:\.\d{3})+)?,\d*", t)
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3}){2,}", t):
        valido, t = True, t.replace(".", "")
    elif re.fullmatch(r"[1-9]\d{0,2}\.\d{3}", t):
        raise ErroCadastro(f"Preço ambíguo: «{texto}». Use vírgula para os centavos: escreva "
                           f"{t.replace('.', '')} (milhar) ou {t.replace('.', ',')} (decimal).")
    else:
        valido = re.fullmatch(r"\d+(?:\.\d*)?|\.\d+", t)
    v = float(t) if valido else math.nan
    if not math.isfinite(v):
        raise ErroCadastro(f"Preço inválido: «{texto}».")
    return v


def _conferir_peca(p: Peca) -> Peca:
    if not isinstance(p.id, str) or not p.id.strip():
        raise ErroCadastro("A peça precisa de um identificador.")
    if p.grupo not in GRUPOS:
        raise ErroCadastro(f"Peça «{p.id}»: grupo desconhecido «{p.grupo}».")
    if p.unidade not in UNIDADES:
        raise ErroCadastro(f"Peça «{p.id}»: unidade deve ser uma de {', '.join(UNIDADES)}.")
    if not isinstance(p.descricao, str) or not p.descricao.strip():
        raise ErroCadastro(f"Peça «{p.id}»: falta a descrição.")
    if not isinstance(p.codigo, str):
        raise ErroCadastro(f"Peça «{p.id}»: o código deve ser um texto.")
    if p.preco is not None and (isinstance(p.preco, bool) or not isinstance(p.preco, (int, float))
                                or not math.isfinite(p.preco) or p.preco < 0):
        raise ErroCadastro(f"Peça «{p.id}»: o preço não pode ser negativo.")
    return p


def conferir_composicao(linhas, onde="composição") -> list:
    if not isinstance(linhas, list):
        raise ErroCadastro(f"{onde}: deveria ser uma lista de linhas.")
    for n, x in enumerate(linhas, 1):
        aqui = f"{onde}, linha {n}"
        if not isinstance(x, dict) or not isinstance(x.get("peca"), str) or not x["peca"].strip():
            raise ErroCadastro(f"{aqui}: falta a peça.")
        q = x.get("qtd")
        if isinstance(q, dict):
            opcao = q.get("opcao")
            nomes = [opcao] if isinstance(opcao, str) else opcao
            fator = q.get("fator", 1)
            if (not isinstance(nomes, list) or not nomes or not all(isinstance(i, str) and i for i in nomes)
                    or isinstance(fator, bool) or not isinstance(fator, (int, float)) or not fator > 0):
                raise ErroCadastro(f"{aqui}: quantidade por opção mal escrita.")
        elif isinstance(q, bool) or not isinstance(q, (int, float)) or not math.isfinite(q) or not q > 0:
            raise ErroCadastro(f"{aqui}: a quantidade deve ser maior que zero.")
        if any(not isinstance(x.get(k, ""), str) for k in ("descricao", "grupo", "unidade")):
            raise ErroCadastro(f"{aqui}: descrição, grupo e unidade devem ser textos.")
        quando = x.get("quando", {})
        if not isinstance(quando, dict) or not all(isinstance(k, str) for k in quando):
            raise ErroCadastro(f"{aqui}: condição mal escrita.")
    return linhas


def _de_peca_que_saiu(ident, mudanca, cad) -> bool:
    """Só o que não pode ser outra coisa: identificador no formato dos de fábrica («grupo:peça»), mudança apenas em
    descrição, código ou preço, com valores que seriam aceitos. O resto continua sendo erro do arquivo."""
    if ident in cad._fabrica or ":" not in ident or not mudanca or set(mudanca) - {"descricao", "codigo", "preco"}:
        return False
    try:
        _conferir_peca(Peca(ident, GRUPOS[0], mudanca.get("descricao", "peça"), UNIDADES[0],
                            mudanca.get("codigo", ""), mudanca.get("preco")))
    except ErroCadastro:
        return False
    return True


class Cadastro:
    def __init__(self, fabrica: dict, usuario: dict | None = None, arquivo=None, recusado: bool = False):
        self._fabrica = {x["id"]: _conferir_peca(Peca(**x)) for x in fabrica["pecas"]}
        self._comp_fabrica = fabrica["composicoes"]
        usuario = usuario or {"pecas": {}, "composicoes": {}}
        self._mudancas: dict = usuario["pecas"]
        self._comp_usuario: dict = usuario["composicoes"]
        self.arquivo = Path(arquivo) if arquivo else None
        self._recusado = recusado
        self._orfas: dict = {}          # mudanças em peças de fábrica que não existem mais: guardadas, sem uso

    # -- carga e gravação --
    @classmethod
    def carregar(cls, arquivo_usuario=None):
        """(cadastro, avisos)."""
        fabrica = json.loads(FABRICA.read_text(encoding="utf-8"))
        if arquivo_usuario is None or not Path(arquivo_usuario).exists():
            return cls(fabrica, arquivo=arquivo_usuario), []
        try:
            dados = json.loads(Path(arquivo_usuario).read_text(encoding="utf-8-sig"))
            if not isinstance(dados, dict):
                raise ErroCadastro("o conteúdo não é um cadastro.")
            usuario = {"pecas": dados.get("pecas", {}), "composicoes": dados.get("composicoes", {})}
            if not all(isinstance(v, dict) for v in usuario.values()):
                raise ErroCadastro("«pecas» e «composicoes» deveriam ser objetos.")
            cad = cls(fabrica, usuario, arquivo_usuario)
            for ident, mudanca in list(usuario["pecas"].items()):
                if not isinstance(mudanca, dict) or set(mudanca) - set(CAMPOS):
                    raise ErroCadastro(f"peça «{ident}»: campos desconhecidos.")
                if _de_peca_que_saiu(ident, mudanca, cad):
                    cad._orfas[ident] = cad._mudancas.pop(ident)     # era mudança numa peça que saiu
                    continue
                if cad.peca(ident) is None:
                    raise ErroCadastro(f"peça «{ident}»: peça nova precisa de grupo, descrição e unidade.")
                _conferir_peca(cad.peca(ident))
            for tipo, linhas in usuario["composicoes"].items():
                conferir_composicao(linhas, f"composição de «{tipo}»")
        except (OSError, UnicodeDecodeError, json.JSONDecodeError, ErroCadastro, TypeError) as e:
            return (cls(fabrica, arquivo=arquivo_usuario, recusado=True),
                    [f"O seu cadastro de peças ({arquivo_usuario}) foi recusado: {e} Usando o de fábrica; o arquivo "
                     "não será alterado até ser corrigido ou apagado."])
        if cad._orfas:
            return cad, [f"O seu cadastro tem mudanças em peças que não existem mais no programa "
                         f"({', '.join(sorted(cad._orfas))}). Elas ficam guardadas no arquivo, sem uso."]
        return cad, []

    def recarregar(self) -> None:
        """Relê o arquivo antes de uma mudança: outra janela do programa pode ter gravado nele. Se ele passou a ter
        erro, o que está na memória fica e nada é gravado por cima."""
        if self.arquivo is None:
            return
        if not self.arquivo.exists():
            self._recusado = False
            return
        outro = type(self).carregar(self.arquivo)[0]
        self._recusado = outro._recusado
        if not outro._recusado:
            self._mudancas, self._comp_usuario, self._orfas = outro._mudancas, outro._comp_usuario, outro._orfas

    def gravar(self) -> None:
        if self._recusado or self.arquivo is None:
            raise ErroCadastro("O cadastro não foi gravado: o seu arquivo de peças tem um erro (corrija ou apague o "
                               "arquivo e reabra o programa)." if self._recusado else
                               "O cadastro não foi gravado: não há arquivo definido.")
        tmp = self.arquivo.with_name(self.arquivo.name + ".tmp")
        try:
            self.arquivo.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps({"pecas": {**self._orfas, **self._mudancas}, "composicoes": self._comp_usuario},
                                      ensure_ascii=False, indent=1, allow_nan=False), encoding="utf-8")
            os.replace(tmp, self.arquivo)
        except OSError as e:
            raise ErroCadastro(f"O cadastro não foi gravado: {e}") from e
        finally:
            if tmp.exists():
                tmp.unlink()

    # -- peças --
    def peca(self, ident):
        base, mudanca = self._fabrica.get(ident), self._mudancas.get(ident)
        if mudanca is None:
            return base
        campos = asdict(base) if base else {"codigo": "", "preco": None}
        campos.update(mudanca, id=ident)
        try:
            return Peca(**campos)
        except TypeError:
            return None

    def pecas(self) -> list:
        ids = list(self._fabrica) + [i for i in self._mudancas if i not in self._fabrica]
        return sorted((self.peca(i) for i in ids), key=lambda p: GRUPOS.index(p.grupo))

    def de_fabrica(self, ident) -> bool:
        return ident in self._fabrica

    def mudada(self, ident) -> bool:
        return ident in self._mudancas

    def salvar_peca(self, peca: Peca) -> None:
        _conferir_peca(peca)
        base = self._fabrica.get(peca.id)
        campos = {k: getattr(peca, k) for k in CAMPOS}
        if base is not None:
            campos = {k: v for k, v in campos.items() if v != getattr(base, k)}
        if campos:
            self._mudancas[peca.id] = campos
        else:
            self._mudancas.pop(peca.id, None)

    def restaurar_peca(self, ident) -> None:
        if ident in self._fabrica:
            self._mudancas.pop(ident, None)

    def excluir_peca(self, ident, extras_em_uso=frozenset()) -> None:
        if ident in self._fabrica:
            raise ErroCadastro("Peça de fábrica não pode ser excluída (use «Restaurar»).")
        usadas = {x["peca"] for comp in (*self._comp_fabrica.values(), *self._comp_usuario.values()) for x in comp}
        if ident in usadas or ident in extras_em_uso:
            raise ErroCadastro("A peça está em uso numa composição ou numa regra do projeto.")
        self._mudancas.pop(ident, None)

    # -- volta atrás, para a tela não mostrar como salvo o que não foi gravado --
    def estado(self):
        return copy.deepcopy((self._mudancas, self._comp_usuario))

    def voltar(self, estado) -> None:
        self._mudancas, self._comp_usuario = copy.deepcopy(estado)

    # -- composições --
    def composicao(self, tipo):
        linhas = self._comp_usuario.get(tipo, self._comp_fabrica.get(tipo))
        return None if linhas is None else copy.deepcopy(linhas)

    def composicao_fabrica(self, tipo) -> list:
        return copy.deepcopy(self._comp_fabrica.get(tipo, []))

    def composicao_mudada(self, tipo) -> bool:
        return tipo in self._comp_usuario

    def definir_composicao(self, tipo, linhas) -> None:
        conferir_composicao(linhas, f"composição de «{tipo}»")
        if linhas == self._comp_fabrica.get(tipo):
            self._comp_usuario.pop(tipo, None)
        else:
            self._comp_usuario[tipo] = copy.deepcopy(linhas)

    def restaurar_composicao(self, tipo) -> None:
        self._comp_usuario.pop(tipo, None)
