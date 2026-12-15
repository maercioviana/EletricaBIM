# SPDX-License-Identifier: GPL-3.0-or-later
"""Dados do carimbo (sem Qt). Os campos do projeto ficam em ``Projeto.carimbo`` e valem para todas as pranchas;
conteúdo e revisões são de cada prancha; escala, formato, revisão e número saem sozinhos."""
from __future__ import annotations

import hashlib
import zlib
import math
import struct

from . import pranchas as pr
from . import vistas

CAMPOS_DO_PROJETO = (("obra", "Obra"), ("cliente", "Cliente"), ("endereco", "Endereço"),
                     ("disciplina", "Disciplina"), ("responsavel", "Responsável técnico"), ("crea", "CREA/CAU"),
                     ("art", "ART/RRT"), ("desenho", "Desenho"), ("verificacao", "Verificação"),
                     ("aprovacao", "Aprovação"), ("data", "Data"))
CAMPOS_DA_PRANCHA = (("conteudo", "Conteúdo"), ("escala", "Escala"), ("formato", "Formato"),
                     ("revisao", "Revisão"), ("prancha", "Prancha"))
INICIAIS = {"disciplina": "Instalações elétricas"}
LOGO_MAXIMO = 2 * 1024 * 1024
MAXIMO_EXTRAS = 12


def _dict(p, chave) -> dict:
    v = p.carimbo.get(chave)
    return v if isinstance(v, dict) else {}


def _lista(p, chave) -> list:
    v = p.carimbo.get(chave)
    return v if isinstance(v, list) else []


def extras(p) -> list:
    """[(chave, rótulo)] dos campos acrescentados."""
    return [(x[0], x[1]) for x in _lista(p, "extras") if isinstance(x, (list, tuple)) and len(x) == 2]


def _conhecidas(p) -> dict:
    return {**dict(CAMPOS_DO_PROJETO), **dict(CAMPOS_DA_PRANCHA), **dict(extras(p))}


def _exigir(p, chave) -> None:
    if chave not in _conhecidas(p):
        raise pr.ErroPrancha(f"Campo desconhecido no carimbo: {chave}.")


def _texto(valor) -> str:
    if not isinstance(valor, str):
        raise pr.ErroPrancha("O carimbo só aceita texto.")
    return valor


def rotulo(p, chave) -> str:
    return str(_dict(p, "rotulos").get(chave) or _conhecidas(p).get(chave, chave))


def renomear(p, chave, novo) -> None:
    _exigir(p, chave)
    nomes = dict(_dict(p, "rotulos"))
    if _texto(novo).strip() and novo.strip() != _conhecidas(p)[chave]:
        nomes[chave] = novo.strip()
    else:
        nomes.pop(chave, None)
    p.carimbo["rotulos"] = nomes


def oculto(p, chave) -> bool:
    return chave in _lista(p, "ocultos")


def ocultar(p, chave, sim: bool) -> None:
    _exigir(p, chave)
    atuais = [c for c in _lista(p, "ocultos") if c != chave]
    p.carimbo["ocultos"] = atuais + [chave] if sim else atuais


def valor(p, chave) -> str:
    campos = _dict(p, "campos")
    return str(campos[chave]) if chave in campos else INICIAIS.get(chave, "")


def definir(p, chave, novo) -> None:
    """Preenche um campo que vale para o projeto todo (dos de fábrica ou dos acrescentados)."""
    if chave not in dict(CAMPOS_DO_PROJETO) and chave not in dict(extras(p)):
        raise pr.ErroPrancha(f"Esse campo do carimbo não é preenchido à mão: {chave}.")
    p.carimbo["campos"] = {**_dict(p, "campos"), chave: _texto(novo)}


def acrescentar_campo(p, nome) -> str:
    nome = _texto(nome).strip()
    if not nome:
        raise pr.ErroPrancha("Dê um nome ao campo.")
    atuais = extras(p)
    if len(atuais) >= MAXIMO_EXTRAS:
        raise pr.ErroPrancha(f"O carimbo aceita até {MAXIMO_EXTRAS} campos acrescentados.")
    k = 1
    while any(c == f"extra:{k}" for c, _ in atuais):
        k += 1
    p.carimbo["extras"] = [list(x) for x in atuais] + [[f"extra:{k}", nome]]
    return f"extra:{k}"


def remover_campo(p, chave) -> None:
    if chave not in dict(extras(p)):
        raise pr.ErroPrancha("Só os campos acrescentados podem ser removidos; os de fábrica podem ser ocultados.")
    p.carimbo["extras"] = [list(x) for x in extras(p) if x[0] != chave]
    for parte in ("campos", "rotulos"):
        p.carimbo[parte] = {k: v for k, v in _dict(p, parte).items() if k != chave}
    p.carimbo["ocultos"] = [c for c in _lista(p, "ocultos") if c != chave]


def dimensoes_imagem(dados: bytes):
    """(largura, altura) em pixels de um PNG ou JPEG; None se não for nem um nem outro, ou estiver incompleto."""
    if dados[:8] == b"\x89PNG\r\n\x1a\n":
        if len(dados) < 45 or dados[12:16] != b"IHDR" or b"IEND" not in dados[-16:]:
            return None
        w, h = struct.unpack(">II", dados[16:24])
    elif dados[:2] == b"\xff\xd8":
        i, w, h = 2, 0, 0
        while i + 9 < len(dados) and dados[i] == 0xFF:
            marca = dados[i + 1]
            if 0xC0 <= marca <= 0xCF and marca not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", dados[i + 5:i + 9])
                break
            i += 2 + struct.unpack(">H", dados[i + 2:i + 4])[0]
    else:
        return None
    return (w, h) if 0 < w <= 20000 and 0 < h <= 20000 else None


def _png_inteiro(dados: bytes) -> bool:
    """Todos os blocos com a soma certa e a imagem descompactando por inteiro: um cabeçalho bom não basta."""
    i, imagem, fim = 8, b"", False
    while i + 12 <= len(dados) and not fim:
        n = int.from_bytes(dados[i:i + 4], "big")
        bloco = dados[i + 4:i + 8 + n]
        if len(bloco) != n + 4 or zlib.crc32(bloco) != int.from_bytes(dados[i + 8 + n:i + 12 + n], "big"):
            return False
        if bloco[:4] == b"IDAT":
            imagem += bloco[4:]
        fim = bloco[:4] == b"IEND"
        i += 12 + n
    if not fim or not imagem:
        return False
    largura, altura = int.from_bytes(dados[16:20], "big"), int.from_bytes(dados[20:24], "big")
    try:
        solta = zlib.decompressobj()
        bruto = solta.decompress(imagem, 200_000_000)       # teto: imagem que se expande sem fim
    except zlib.error:
        return False
    # cada linha tem ao menos um byte de filtro e um bit por ponto
    return solta.eof and len(bruto) >= altura * (1 + (largura + 7) // 8)


def definir_logo(p, dados) -> None:
    """Guarda o logotipo dentro do projeto; None retira."""
    if dados is None:
        p.carimbo.pop("logo", None)
        return
    if len(dados) > LOGO_MAXIMO:
        raise pr.ErroPrancha("O logotipo passa de 2 MB: reduza a imagem.")
    if (dados[:8] == b"\x89PNG\r\n\x1a\n" and not _png_inteiro(dados)):
        raise pr.ErroPrancha("O logotipo precisa ser uma imagem PNG ou JPG inteira.")
    if dimensoes_imagem(dados) is None:
        raise pr.ErroPrancha("O logotipo precisa ser uma imagem PNG ou JPG inteira.")
    ext = "png" if dados[:8] == b"\x89PNG\r\n\x1a\n" else "jpg"
    chave = f"logo-{hashlib.sha1(dados).hexdigest()}.{ext}"
    p.recursos[chave] = bytes(dados)
    p.carimbo["logo"] = chave


def norte(p) -> float:
    v = p.carimbo.get("norte", 0.0)
    return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else 0.0


def definir_norte(p, graus) -> None:
    """Ângulo do norte, em graus no sentido horário; 0 aponta para o alto da folha."""
    if isinstance(graus, bool) or not isinstance(graus, (int, float)) or not math.isfinite(graus):
        raise pr.ErroPrancha("Ângulo do norte inválido.")
    p.carimbo["norte"] = float(graus) % 360.0


def iniciar(p, hoje: str) -> None:
    """Na primeira prancha do projeto: grava a data. Depois, só o usuário muda."""
    if "data" not in _dict(p, "campos"):
        p.carimbo["campos"] = {**_dict(p, "campos"), "data": hoje}


# -- revisões (de cada prancha) -------------------------------------------------
def _numero_da_revisao(r) -> int:
    digitos = "".join(c for c in str(r.get("codigo", "")) if c.isdigit())
    return int(digitos) if digitos else -1


def acrescentar_revisao(p, prancha, descricao, data, por, todas: bool = False) -> None:
    pr.prancha(p, prancha)
    textos = {"descricao": _texto(descricao), "data": _texto(data), "por": _texto(por)}
    for alvo in (p.pranchas if todas else [pr.prancha(p, prancha)]):
        n = max((_numero_da_revisao(r) for r in alvo.revisoes), default=-1) + 1
        alvo.revisoes = alvo.revisoes + [{"codigo": f"R{n:02d}", **textos}]


def remover_revisao(p, prancha, indice: int) -> None:
    alvo = pr.prancha(p, prancha)
    if not 0 <= indice < len(alvo.revisoes):
        raise pr.ErroPrancha("Essa revisão não existe.")
    alvo.revisoes = alvo.revisoes[:indice] + alvo.revisoes[indice + 1:]


def valores(p, prancha, escalas) -> dict:
    """Texto de cada campo numa prancha. ``escalas``: as das janelas de planta dela."""
    alvo = pr.prancha(p, prancha)
    saida = {chave: valor(p, chave) for chave, _ in (*CAMPOS_DO_PROJETO, *extras(p))}
    diferentes = sorted(set(escalas))
    saida["escala"] = ("sem escala" if not diferentes else
                       f"1:{diferentes[0]}" if len(diferentes) == 1 else "indicada")
    if alvo.formato == pr.PERSONALIZADO:
        w, h = pr.tamanho(alvo)
        saida["formato"] = f"{w:g} × {h:g} mm"
    else:
        saida["formato"] = alvo.formato
    saida["revisao"] = str(alvo.revisoes[-1].get("codigo", "")) if alvo.revisoes else ""
    saida["prancha"] = f"{p.pranchas.index(alvo) + 1:02d}/{len(p.pranchas):02d}"
    titulos = []
    for j in pr.janelas_de(p, prancha):
        v = vistas.da_janela(p, j)
        if j.tabela:
            titulos.append(pr.titulo_da_tabela(j.tabela))
        elif v is not None:
            titulos.append(v.titulo.strip() or vistas.titulo_sugerido(p, v))
    saida["conteudo"] = alvo.conteudo.strip() or "; ".join(dict.fromkeys(titulos))
    return saida
