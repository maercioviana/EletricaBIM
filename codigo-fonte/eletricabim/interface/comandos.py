# SPDX-License-Identifier: GPL-3.0-or-later
"""Interpretação da linha de comando (sem Qt). X e Y separados por «;»; vírgula ou ponto como decimal."""
from __future__ import annotations

import math

# nome -> (atalhos, descrição)
COMANDOS = {
    "selecionar": (("se", "esc"), "Selecionar"),
    "parede": (("pa",), "Parede"),
    "retangulo": (("rec",), "Retângulo de paredes"),
    "eixo": (("ex",), "Eixo de referência"),
    "aparar": (("tr",), "Aparar ou estender"),
    "unir": (("un",), "Unir cantos"),
    "alinhar": (("al",), "Alinhar parede"),
    "paralela": (("pr",), "Parede paralela"),
    "dividir": (("dv",), "Dividir parede"),
    "dividircaixa": (("dc",), "Dividir caixa cheia"),
    "pilar": (("pi",), "Lançar pilar"),
    "sapata": (("sp",), "Lançar sapata"),
    "viga": (("vg",), "Lançar viga"),
    "laje": (("lj",), "Desenhar laje pelo contorno"),
    "lajecomodo": (("lc",), "Laje no cômodo, com um clique"),
    "espelhar": (("es",), "Espelhar"),
    "espelharh": (("eh",), "Espelhar ↔ (esquerda e direita)"),
    "espelharv": (("ev",), "Espelhar ↕ (cima e baixo)"),
    "medir": (("md",), "Medir"),
    "filtrar": (("fi",), "Filtrar seleção"),
    "porta": (("po",), "Porta"),
    "janela": (("ja",), "Janela"),
    "ambiente": (("am",), "Nomear ambiente"),
    "mover": (("m",), "Mover"),
    "copiar": (("co", "cp"), "Copiar"),
    "girar": (("gi", "ro"), "Girar"),
    "apagar": (("e", "ap", "excluir"), "Apagar"),
    "calibrar": (("ca",), "Calibrar fundo"),
    "desfazer": (("u", "desf"), "Desfazer"),
    "refazer": (("rf",), "Refazer"),
    "orbitar": (("ob",), "Orbitar no isométrico ou na perspectiva"),
    "enquadrar": (("z",), "Enquadrar tudo"),
    "salvar": (("sv",), "Salvar"),
    "orto": (("or",), "Ligar ou desligar ortogonal"),
    "grade": (("gr",), "Ligar ou desligar snap de grade"),
    "snap": (("sn",), "Ligar ou desligar snaps"),
    "eletroduto": (("el",), "Eletroduto manual"),
    "lancareletrodutos": (("la",), "Lançar eletrodutos automaticamente"),
    "apagarautomaticos": ((), "Apagar eletrodutos automáticos"),
    "ligarinterruptor": (("li",), "Ligar interruptor aos pontos de luz"),
    "verificarcaminho": (("vc",), "Verificar caminho até o quadro"),
    "comando": (("cm",), "Ligar interruptores às luzes selecionadas"),
    "descomandar": ((), "Desfazer o comando dos itens selecionados"),
}
_ATALHOS = {a: n for n, (atalhos, _) in COMANDOS.items() for a in (n, *atalhos)}


class ErroComando(ValueError):
    pass


def resolver(texto: str) -> str:
    nome = _ATALHOS.get(texto.strip().lower())
    if nome is None:
        raise ErroComando(f"Comando desconhecido: «{texto.strip()}».")
    return nome


def numero(texto: str) -> float:
    try:
        v = float(texto.strip().replace(",", "."))
    except ValueError as e:
        raise ErroComando(f"Número inválido: «{texto.strip()}».") from e
    if not math.isfinite(v) or abs(v) > 1e6:
        raise ErroComando(f"Número fora do limite: «{texto.strip()}».")
    return v


def parece_ponto(texto: str) -> bool:
    t = texto.strip()
    return bool(t) and (t[0] == "@" or ";" in t)


def interpretar_ponto(texto: str, anterior=None) -> tuple:
    """``x;y`` absoluto, ``@dx;dy`` relativo ou ``@distância<ângulo`` polar."""
    t = texto.strip()
    relativo = t.startswith("@")
    if relativo:
        if anterior is None:
            raise ErroComando("Coordenada relativa precisa de um ponto anterior.")
        t = t[1:]
    if relativo and "<" in t:
        partes = t.split("<")
        if len(partes) != 2:
            raise ErroComando("Use @distância<ângulo.")
        d, a = numero(partes[0]), math.radians(numero(partes[1]))
        return anterior[0] + d * math.cos(a), anterior[1] + d * math.sin(a)
    partes = t.split(";")
    if len(partes) != 2:
        raise ErroComando("Use X;Y, @dX;dY ou @distância<ângulo.")
    x, y = numero(partes[0]), numero(partes[1])
    return (anterior[0] + x, anterior[1] + y) if relativo else (x, y)
