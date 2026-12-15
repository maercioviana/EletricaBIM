# SPDX-License-Identifier: GPL-3.0-or-later
"""Vistas: desenhos com nome tirados do projeto (sem Qt). A vista guarda o que mostrar; a janela da prancha
guarda onde e em que escala. Uma vista não tem cópia dos dados: muda quando o projeto muda."""
from __future__ import annotations

import copy
import math

from . import faces
from . import pranchas as pr
from .projeto import Vista

TIPOS = {"planta": "Planta", "isometrica": "Isométrico", "perspectiva": "Perspectiva", "elevacao": "Elevação", "fachada": "Fachada",
         "corte": "Corte"}
DO_EDIFICIO = ("fachada", "corte")               # mostram todos os pavimentos
EM_3D = ("isometrica", "perspectiva")            # dá para orbitar
DIRECOES = {"Frente": 270.0, "Fundos": 90.0, "Esquerda": 180.0, "Direita": 0.0}     # de onde se olha a fachada
CORTE_MINIMO = 0.2                               # m: comprimento da linha de corte
CANTOS = {"Sudoeste": 225.0, "Sudeste": 315.0, "Nordeste": 45.0, "Noroeste": 135.0}   # de onde se olha
PAREDES = ("cortadas", "inteiras", "transparentes")
OCULTAS = ("tracejada", "escondida", "igual")
CORTE = (0.1, 20.0)
INCLINACAO_ISOMETRICA = math.degrees(math.atan(1.0 / math.sqrt(2.0)))       # 35,26°: os três eixos na mesma escala
INCLINACAO = (10.0, 90.0)                        # graus acima do horizonte; 90 é de cima
ABERTURA = (20.0, 90.0)                          # graus do campo de visão da perspectiva
OPCOES_ISOMETRICA = {"giro": 225.0, "paredes": "cortadas", "corte": 1.2, "ocultas": "tracejada", "nomes": False,
                     "hastes": True, "inclinacao": INCLINACAO_ISOMETRICA}
OPCOES_PERSPECTIVA = {**OPCOES_ISOMETRICA, "inclinacao": 35.0, "abertura": 50.0}
OPCOES_ELEVACAO = {"parede": "", "lado": 1, "t": None, "descidas": True, "cotas": True, "nome_auto": False}
OPCOES_FACHADA = {"giro": 270.0, "nome_auto": False}
OPCOES_CORTE = {"x1": 0.0, "y1": 0.0, "x2": 0.0, "y2": 0.0, "olha": 1, "alcance": 10.0, "letra": ""}
_POR_TIPO = {"perspectiva": OPCOES_PERSPECTIVA, "elevacao": OPCOES_ELEVACAO, "fachada": OPCOES_FACHADA, "corte": OPCOES_CORTE}


def vista(p, ident) -> Vista:
    achada = next((v for v in p.vistas if v.id == ident), None)
    if achada is None:
        raise pr.ErroPrancha("Essa vista não existe mais.")
    return achada


def da_janela(p, j):
    """A vista de uma janela; None se não existir."""
    return next((v for v in p.vistas if v.id == j.vista), None)


def motivo_sem_base(p, v) -> str:
    """Por que a vista não tem o que desenhar; vazio se tiver (a isométrica de todos os pavimentos não tem um só)."""
    if v is None:
        return "Vista excluída"
    if (v.pav and p.pavimento(v.pav) is None) or (not v.pav and v.tipo not in (*EM_3D, *DO_EDIFICIO)):
        return "Pavimento excluído"
    if v.tipo == "elevacao":
        parede = p.parede(opcao(v, "parede"))
        if parede is None or parede.pav != v.pav:
            return "Parede excluída"
    return ""


def face_da_vista(p, v):
    """A face que a elevação mostra; None se a parede não existir mais."""
    if motivo_sem_base(p, v):
        return None
    return faces.face(p, opcao(v, "parede"), opcao(v, "lado"), opcao(v, "t"))


def _padroes(tipo) -> dict:
    return _POR_TIPO.get(tipo, OPCOES_ISOMETRICA)


def opcao(v, nome):
    if nome in v.opcoes:
        return v.opcoes[nome]
    return {**OPCOES_PERSPECTIVA, **OPCOES_ELEVACAO, **OPCOES_CORTE, **_padroes(v.tipo)}[nome]


def _opcoes(tipo, atuais: dict, novas) -> dict:
    if not isinstance(novas, dict):
        raise pr.ErroPrancha("Opções inválidas.")
    saida = dict(atuais)
    for nome, valor in novas.items():
        if nome not in _padroes(tipo):
            raise pr.ErroPrancha(f"A vista não tem a opção «{nome}».")
        if nome == "giro":
            valor = pr._numero(valor, "Ângulo de giro", -3600.0, 3600.0) % 360.0
        elif nome == "inclinacao":
            valor = pr._numero(valor, "Inclinação (graus)", *INCLINACAO)
        elif nome == "abertura":
            valor = pr._numero(valor, "Campo de visão (graus)", *ABERTURA)
        elif nome == "corte":
            valor = pr._numero(valor, "Altura do corte (m)", *CORTE)
        elif nome == "paredes":
            if valor not in PAREDES:
                raise pr.ErroPrancha(f"Modo de paredes desconhecido: {valor}.")
        elif nome == "ocultas":
            if valor not in OCULTAS:
                raise pr.ErroPrancha(f"Opção desconhecida para a instalação escondida: {valor}.")
        elif nome == "parede":
            valor = pr._texto(valor, "Parede")
        elif nome == "lado":
            if isinstance(valor, bool) or valor not in (1, -1):
                raise pr.ErroPrancha("Lado da parede inválido.")
        elif nome == "t":
            if valor is not None:
                valor = pr._numero(valor, "Posição na parede (m)", -1000.0, 1000.0)
        elif nome in ("x1", "y1", "x2", "y2"):
            valor = pr._numero(valor, "Posição da linha de corte (m)", -100000.0, 100000.0)
        elif nome == "olha":
            if isinstance(valor, bool) or valor not in (1, -1):
                raise pr.ErroPrancha("Lado olhado inválido.")
        elif nome == "alcance":
            valor = pr._numero(valor, "Alcance do corte (m)", 0.05, 1000.0)
        elif nome == "letra":
            valor = pr._texto(valor, "Letra do corte").strip()
            if not 1 <= len(valor) <= 3:
                raise pr.ErroPrancha("A letra do corte tem de 1 a 3 caracteres.")
        else:                                                   # nomes, hastes, descidas, cotas
            pr._logico(valor, nome)
        saida[nome] = valor
    return saida


def _conferir(v) -> None:
    v.nome = pr._texto(v.nome, "Nome").strip()
    if not v.nome:
        raise pr.ErroPrancha("Dê um nome à vista.")
    if v.disciplina not in pr.DISCIPLINAS:
        raise pr.ErroPrancha(f"Disciplina desconhecida: {v.disciplina}.")
    if v.detalhe not in pr.DETALHES:
        raise pr.ErroPrancha(f"Nível de detalhe desconhecido: {v.detalhe}.")
    if not isinstance(v.camadas, dict) or not all(isinstance(k, str) and isinstance(x, bool)
                                                  for k, x in v.camadas.items()):
        raise pr.ErroPrancha("Lista de camadas inválida.")
    v.titulo = pr._texto(v.titulo, "Título")
    pr._logico(v.fundo, "fundo")
    if v.tipo == "corte":
        _conferir_linha(v)


def _conferir_linha(v) -> None:
    if math.dist((opcao(v, "x1"), opcao(v, "y1")), (opcao(v, "x2"), opcao(v, "y2"))) < CORTE_MINIMO:
        raise pr.ErroPrancha("A linha de corte precisa de ao menos 20 cm.")


def conferir_lidas(p) -> None:
    """Para o arquivo lido: opções estragadas de isométrico, perspectiva, fachada ou corte derrubariam o desenho."""
    for v in p.vistas:
        if v.tipo not in (*EM_3D, *DO_EDIFICIO):
            continue
        v.opcoes = _opcoes(v.tipo, {}, v.opcoes)
        if v.tipo == "corte":
            _conferir_linha(v)
            if "letra" not in v.opcoes:
                raise pr.ErroPrancha("Há um corte sem letra.")


def _conferir_pavimento(p, v) -> None:
    if v.pav == "" and v.tipo in (*EM_3D, *DO_EDIFICIO):
        return                                                  # todos os pavimentos
    if v.tipo in DO_EDIFICIO:
        raise pr.ErroPrancha("Fachadas e cortes mostram todos os pavimentos.")
    if p.pavimento(v.pav) is None:
        raise pr.ErroPrancha("Esse pavimento não existe.")


def _conferir_nome_livre(p, v) -> None:
    if any(x.nome == v.nome and x.id != v.id for x in p.vistas):
        raise pr.ErroPrancha(f"Já há uma vista chamada «{v.nome}»: escolha outro nome.")


def _conferir_parede(p, v) -> None:
    parede = p.parede(opcao(v, "parede"))
    if parede is None or parede.pav != v.pav:
        raise pr.ErroPrancha("Escolha uma parede deste pavimento.")


def nome_livre(usados, base) -> str:
    nome, k = base, 2
    while nome in usados:
        nome, k = f"{base} ({k})", k + 1
    return nome


_DA_VISTA = ("nome", "pav", "disciplina", "camadas", "detalhe", "titulo", "fundo", "opcoes")


def _aplicar(v, campos) -> None:
    for chave, valor in campos.items():
        if chave not in _DA_VISTA:
            raise pr.ErroPrancha(f"A vista não tem o campo «{chave}».")
        if chave == "opcoes":
            v.opcoes = _opcoes(v.tipo, v.opcoes, valor)
        else:
            setattr(v, chave, copy.deepcopy(valor))


def nova(p, tipo, pav, nome="", **campos) -> Vista:
    if tipo not in TIPOS:
        raise pr.ErroPrancha(f"Tipo de vista desconhecido: {tipo}.")
    nivel = p.pavimento(pav)
    v = Vista("", nome.strip() or TIPOS[tipo], tipo, pav)
    _aplicar(v, campos)
    if tipo == "corte" and "letra" not in v.opcoes:
        v.opcoes = {**v.opcoes, "letra": _letra_livre(p)}
    _conferir(v)
    if nome.strip():
        _conferir_nome_livre(p, v)
    _conferir_pavimento(p, v)
    if tipo == "elevacao":
        _conferir_parede(p, v)
    if not nome.strip() and tipo in DO_EDIFICIO:
        base = _nome_de_fabrica(p, v)
        v.nome = nome_livre({x.nome for x in p.vistas}, base)
        if tipo == "fachada":
            v.opcoes = {**v.opcoes, "nome_auto": True}      # acompanha o lado até a pessoa dar um nome
    elif not nome.strip():
        resto = nivel.nome if nivel else "Geral"
        if tipo == "elevacao":
            face = face_da_vista(p, v)
            resto = f"{face.ambiente or 'Ambiente'} – {face.letra}" if face.letra else f"Parede – {resto}"
        v.nome = nome_livre({x.nome for x in p.vistas}, f"{TIPOS[tipo]} – {resto}")
        if tipo == "elevacao":
            v.opcoes = {**v.opcoes, "nome_auto": True}      # acompanha o ambiente até a pessoa dar um nome
    v.id = p.novo_id("v")
    p.vistas.append(v)
    return v


def _letra_livre(p) -> str:
    usadas = {opcao(x, "letra") for x in p.vistas if x.tipo == "corte"}
    letras = [chr(65 + i) for i in range(26)]
    return next(x for x in letras + [a + b for a in letras for b in letras] if x not in usadas)


def lado_da_fachada(v) -> str:
    """«Frente», «Fundos»… ou o ângulo digitado."""
    giro = opcao(v, "giro")
    return next((n for n, g in DIRECOES.items() if g == giro), f"{giro:g}°".replace(".", ","))


def _nome_de_fabrica(p, v) -> str:
    if v.tipo == "corte":
        return f"{TIPOS[v.tipo]} {opcao(v, 'letra')}"
    if v.tipo == "fachada":
        return f"{TIPOS[v.tipo]} – {lado_da_fachada(v)}"
    face = face_da_vista(p, v)
    if face is None:
        return ""
    nivel = p.pavimento(v.pav)
    resto = (f"{face.ambiente or 'Ambiente'} – {face.letra}" if face.letra
             else f"Parede – {nivel.nome if nivel else ''}")
    return f"{TIPOS[v.tipo]} – {resto}"


def fachadas(p) -> list:
    """As quatro fachadas, na ordem frente, fundos, esquerda e direita."""
    return [nova(p, "fachada", "", opcoes={"giro": giro}).id for giro in DIRECOES.values()]


def novo_corte(p, a, b, lado_ponto) -> Vista:
    """O corte pelos três cliques: as pontas da linha e um ponto do lado olhado, que também diz até onde se vê."""
    return nova(p, "corte", "", opcoes=linha_de_corte(a, b, lado_ponto))


def linha_de_corte(a, b, lado_ponto) -> dict:
    """As opções de um corte tiradas dos três cliques."""
    comprimento = math.dist(a, b)
    if comprimento < CORTE_MINIMO:
        raise pr.ErroPrancha("A linha de corte precisa de ao menos 20 cm.")
    afastado = ((lado_ponto[0] - a[0]) * -(b[1] - a[1]) + (lado_ponto[1] - a[1]) * (b[0] - a[0])) / comprimento
    if abs(afastado) < 0.05:
        raise pr.ErroPrancha("Clique afastado da linha, do lado que se quer olhar.")
    return {"x1": a[0], "y1": a[1], "x2": b[0], "y2": b[1], "olha": 1 if afastado > 0 else -1,
            "alcance": round(abs(afastado), 2)}


def alterar(p, ident, **campos) -> None:
    atual = vista(p, ident)
    nova_ = copy.deepcopy(atual)
    _aplicar(nova_, campos)
    _conferir(nova_)
    if nova_.tipo == "corte" and opcao(nova_, "letra") != opcao(atual, "letra"):
        if any(x.tipo == "corte" and x.id != ident and opcao(x, "letra") == opcao(nova_, "letra") for x in p.vistas):
            raise pr.ErroPrancha(f"Já há um corte com a letra {opcao(nova_, 'letra')}.")
        if "nome" not in campos and atual.nome == _nome_de_fabrica(p, atual):
            nova_.nome = nome_livre({x.nome for x in p.vistas if x.id != ident}, _nome_de_fabrica(p, nova_))
    if nova_.nome != atual.nome:                    # um arquivo antigo com nomes repetidos continua editável
        _conferir_nome_livre(p, nova_)
        if nova_.opcoes.get("nome_auto"):
            nova_.opcoes = {**nova_.opcoes, "nome_auto": False}
    if "pav" in campos:
        _conferir_pavimento(p, nova_)
    if nova_.tipo == "elevacao" and ("pav" in campos or "parede" in campos.get("opcoes", {})):
        _conferir_parede(p, nova_)
    atual.__dict__.update(nova_.__dict__)


def atualizar_nomes(p) -> None:
    """Uma elevação ou fachada com o nome que o programa deu acompanha o ambiente e a face, ou o lado olhado."""
    for v in p.vistas:
        if v.tipo not in ("elevacao", "fachada") or not v.opcoes.get("nome_auto"):
            continue
        base = _nome_de_fabrica(p, v)
        if not base:
            continue
        if v.nome != base and not (v.nome.startswith(base + " (") and v.nome.endswith(")")):
            v.nome = nome_livre({x.nome for x in p.vistas if x.id != v.id}, base)


def duplicar(p, ident) -> Vista:
    copia = copy.deepcopy(vista(p, ident))
    if copia.opcoes.get("nome_auto"):
        copia.opcoes = {**copia.opcoes, "nome_auto": False}
    base = f"{copia.nome} (cópia)"
    if copia.tipo == "corte":                     # duas linhas com a mesma letra não se distinguem na planta
        copia.opcoes = {**copia.opcoes, "letra": _letra_livre(p)}
        base = _nome_de_fabrica(p, copia)
    copia.nome = nome_livre({x.nome for x in p.vistas}, base)
    copia.id = p.novo_id("v")
    p.vistas.insert(p.vistas.index(vista(p, ident)) + 1, copia)
    return copia


def usos(p, ident) -> list:
    """Nomes das pranchas em que a vista está, na ordem delas."""
    em = {j.prancha for j in p.janelas if j.vista == ident}
    return [x.nome for x in p.pranchas if x.id in em]


def excluir(p, ident) -> None:
    p.vistas.remove(vista(p, ident))
    p.janelas = [j for j in p.janelas if j.vista != ident]


def camadas(p, v) -> set:
    """As camadas que a vista mostra: o conjunto da disciplina e os ajustes dela. A tela de desenho não influi."""
    preset = pr.DISCIPLINAS.get(v.disciplina, pr.DISCIPLINAS["tudo"])[2]
    base = set({c.nome for c in p.camadas} if preset is None else preset)
    if preset is not None:
        base |= {c.nome for c in p.camadas if c.origem in preset}       # de fábrica, renomeada
    def de_origem(nome):
        return {nome} | {c.nome for c in p.camadas if c.origem == nome}
    if v.tipo in DO_EDIFICIO and preset is not None and "Paredes" in preset:
        base |= de_origem("Lajes") | de_origem("Fundações")      # no edifício inteiro, toda a estrutura aparece
    if v.tipo != "planta" and preset is not None and "Paredes" in preset:
        base |= de_origem("Vigas")                  # no isométrico e na elevação a viga faz parte do que se vê
    if v.tipo in EM_3D:
        base -= de_origem("Lajes")                  # começa desligada para não tapar a instalação
    fundo = de_origem("Fundo")
    base -= fundo
    for nome, ligada in v.camadas.items():
        base.add(nome) if ligada else base.discard(nome)
    if v.fundo:
        base |= fundo
    return base


def titulo_sugerido(p, v) -> str:
    nivel = p.pavimento(v.pav)
    if v.tipo == "corte":
        return f"CORTE {opcao(v, 'letra')}–{opcao(v, 'letra')}"
    if v.tipo == "fachada":
        return f"FACHADA – {lado_da_fachada(v).upper()}"
    if v.tipo == "elevacao":
        face = face_da_vista(p, v)
        if face is not None and face.letra:
            return f"ELEVAÇÃO – {(face.ambiente or 'Ambiente').upper()} – {face.letra}"
        base, nome = "ELEVAÇÃO – PAREDE", nivel.nome.upper() if nivel else ""
    elif v.tipo in EM_3D:
        base, nome = TIPOS[v.tipo].upper(), nivel.nome.upper() if nivel else ("GERAL" if not v.pav else "")
    else:
        base = pr.DISCIPLINAS.get(v.disciplina, pr.DISCIPLINAS["tudo"])[1]
        nome = nivel.nome.upper() if nivel else ""
    return f"{base} – {nome}" if nome else base
