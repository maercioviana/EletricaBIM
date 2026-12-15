# SPDX-License-Identifier: GPL-3.0-or-later
"""Operações sobre o projeto. Chamar dentro de ``Documento.executar`` para entrar no desfazer."""
from __future__ import annotations

import copy as _copy
import math

from . import esquadrias
from . import geometria as geo
from . import juncoes
from .projeto import (CAMADAS_PADRAO, Abertura, Ambiente, Camada, Eixo, Elemento, Fundo, Laje, Parede, Pavimento, Pilar,
                      Projeto, Sapata, TipoParede, Viga)

COMPRIMENTO_MINIMO = 0.05
COMPRIMENTO_MAXIMO = 200.0        # m: acima disto é engano de digitação (por exemplo, centímetros)
_CAMADA_DA_CATEGORIA = {"Dados": "Dados", "Solar": "Solar", "Aterramento": "Aterramento"}
LIMPAR_NA_COPIA = ("circuito",)


class ErroOperacao(ValueError):
    """Operação recusada; a mensagem é mostrada ao usuário."""


def _camada_nova(p: Projeto, padrao: str, ativa: bool = True) -> str:
    """A camada de um item novo: a ativa, se houver (``ativa=False``: sempre a dele, como na estrutura)."""
    nome = (p.camada_ativa if ativa else "") or padrao
    c = p.camada(nome)
    if c is None:
        c = Camada(nome, dict(CAMADAS_PADRAO).get(nome, "#374151"))
        p.camadas.append(c)
    if c.travada:
        raise ErroOperacao(f"A camada «{nome}» está travada.")
    return nome


def _livre(p: Projeto, item) -> None:
    """Recusa mexer em item de camada travada ou fundo travado."""
    c = p.camada(item.camada)
    if c is not None and c.travada:
        raise ErroOperacao(f"A camada «{item.camada}» está travada.")
    if isinstance(item, Fundo) and item.travado:
        raise ErroOperacao(f"O fundo «{item.nome}» está travado.")


def _itens(p: Projeto, ids):
    itens = [p.item(i) for i in dict.fromkeys(ids)]
    itens = [i for i in itens if i is not None]
    if not itens:
        raise ErroOperacao("Nada selecionado.")
    for i in itens:
        _livre(p, i)
    return itens


def _de_parede(cat, e: Elemento) -> bool:
    return e.tipo in cat and cat[e.tipo]["montagem"] == "parede"


def _prender(e: Elemento, w: Parede, ponto) -> None:
    e.parede = w.id
    e.t, e.lado = geo.ancorar(w, ponto)
    e.x, e.y, e.angulo = geo.pose_na_parede(w, e.t, e.lado)


def _assentar(p, cat, e: Elemento) -> None:
    """Depois de movido: elemento de parede gruda na parede mais próxima; sem parede por perto, fica solto.
    Caixa pedida no teto continua no teto, mesmo perto de uma parede."""
    if e.tipo in ("caixa_passagem", "caixa_passagem_maior") and e.params.get("local") == "teto":
        e.parede = None
        return
    w = geo.parede_proxima(p.paredes_do(e.pav), (e.x, e.y)) if _de_parede(cat, e) else None
    if w is None:
        e.parede = None
    else:
        _prender(e, w, (e.x, e.y))


def _validar_abertura(p: Projeto, ab: Abertura) -> None:
    w = p.parede(ab.parede)
    c = geo.comprimento(w)
    if ab.largura <= 0 or ab.altura <= 0:
        raise ErroOperacao("Largura e altura da abertura devem ser positivas.")
    if ab.centro - ab.largura / 2 < -1e-9 or ab.centro + ab.largura / 2 > c + 1e-9:
        raise ErroOperacao(f"A abertura de {ab.largura:.2f} m não cabe nessa posição da parede.")
    if ab.peitoril < 0 or ab.peitoril + ab.altura > w.altura + 1e-9:
        raise ErroOperacao("A abertura passa da altura da parede.")
    for o in p.aberturas:
        if o is not ab and o.parede == ab.parede and abs(o.centro - ab.centro) < (o.largura + ab.largura) / 2 - 1e-9:
            raise ErroOperacao("A abertura se sobrepõe a outra.")


def _reancorar(p: Projeto, w: Parede) -> None:
    c = geo.comprimento(w)
    for e in p.elementos:
        if e.parede == w.id:
            e.t = min(max(e.t, 0.0), c)
            e.x, e.y, e.angulo = geo.pose_na_parede(w, e.t, e.lado)


def _cotas(p) -> dict:
    """(x, y, altura) de cada elemento, para os eletrodutos acompanharem depois de uma mudança."""
    return {e.id: (e.x, e.y, _altura_da_caixa(e)) for e in p.elementos}


def _altura_da_caixa(e) -> float:
    """De onde saem os eletrodutos, a partir do piso: no quadro, o topo da caixa dele."""
    altura = float(e.params.get("altura", 0.0))
    return altura + float(e.params.get("altura_q", 0.5)) / 2 if e.tipo == "quadro" else altura


MESMA_ALTURA = 0.005                # m: abaixo disto duas alturas contam como iguais num trecho direto


def _arco_de_parede(p, d, antes: dict) -> None:
    """O arco padrão de um trecho pela parede é refeito quando uma ponta muda: senão ele vira para dentro da parede
    quando um ponto passa para o outro lado do vizinho. Arco ajustado à mão fica como está."""
    from . import eletrodutos as ed
    a, b = p.elemento(d.origem), p.elemento(d.destino)
    if d.via != "parede" or a is None or b is None or not all(
            abs(abs(s) - ed.ARCO_PAREDE) < 1e-9 for _, s in d.curva):
        return
    if any(i.id in antes and antes[i.id][:2] != (i.x, i.y) for i in (a, b)):
        d.curva = ed.curva_padrao(a, b, "parede")


def _acompanhar_eletrodutos(p, antes: dict, ignorar=frozenset()) -> None:
    """Leva junto os vértices presos à caixa que mudou: os seguidos que estavam sobre ela (XY) e o vizinho que
    estava na cota dela (Z). Vértices longe das caixas ficam onde o usuário os pôs."""
    from . import eletrodutos as ed                  # eletrodutos importa este módulo
    for d in p.eletrodutos:
        if d.id in ignorar:
            continue
        if d.curva is not None:                         # a curva é relativa às pontas: acompanha sozinha
            _arco_de_parede(p, d, antes)
            continue
        pontas = []
        for ident, ordem in ((d.origem, 1), (d.destino, -1)):
            e = p.elemento(ident)
            if e is None or ident not in antes:
                continue
            x, y, h = antes[ident]
            if (x, y, h) != (e.x, e.y, _altura_da_caixa(e)):
                pontas.append((e, ordem, x, y, h))
        if not pontas:
            continue
        # marca tudo antes de mover, para uma ponta não capturar o que a outra acabou de mudar
        mudancas = []
        for e, ordem, x, y, h in pontas:
            indices = range(len(d.vertices))[::ordem]
            cota = p.pavimento(e.pav).cota
            z_antes, z_novo = cota + h, cota + _altura_da_caixa(e)
            for i in indices:
                if math.dist(d.vertices[i][:2], (x, y)) > 1e-6:
                    break
                mudancas.append((i, 0, e.x))
                mudancas.append((i, 1, e.y))
            # só o vizinho que chega na horizontal; o que está sobre a própria caixa é o topo da descida
            if indices and abs(z_novo - z_antes) > 1e-9 and abs(d.vertices[indices[0]][2] - z_antes) <= 1e-6                     and math.dist(d.vertices[indices[0]][:2], (x, y)) > 1e-6:
                mudancas.append((indices[0], 2, z_novo))
        for i, eixo, valor in mudancas:
            d.vertices[i][eixo] = float(valor)
        a, b = p.elemento(d.origem), p.elemento(d.destino)
        if not d.vertices and a is not None and b is not None:
            pa, pb = ed.posicao(p, a), ed.posicao(p, b)
            # trecho direto que era horizontal e deixou de ser: refaz a descida em vez de deixar diagonal
            eram = [antes.get(i.id) for i in (a, b)]
            if all(eram) and abs(eram[0][2] - eram[1][2]) < MESMA_ALTURA <= abs(pa[2] - pb[2]) \
                    and "quadro" not in (a.tipo, b.tipo) and geo.mesma_face(p, a, b) is not None:
                d.vertices = [list(v) for v in ed.rota_padrao(p, None, a, b)]   # mesma parede: não usa o catálogo


# -- criação ------------------------------------------------------------------

def nova_parede(p, pav, a, b, espessura=0.15, altura=2.80, tipo="") -> Parede:
    if math.dist(a, b) < COMPRIMENTO_MINIMO:
        raise ErroOperacao("Parede curta demais.")
    if not math.dist(a, b) <= COMPRIMENTO_MAXIMO:
        raise ErroOperacao("Parede longa demais: o máximo é 200 m. Confira a unidade (as medidas são em metros).")
    if espessura <= 0 or altura <= 0:
        raise ErroOperacao("Espessura e altura devem ser positivas.")
    camada = _camada_nova(p, "Paredes")
    w = Parede(p.novo_id("w"), pav, float(a[0]), float(a[1]), float(b[0]), float(b[1]), espessura, altura, camada,
               tipo)
    p.paredes.append(w)
    return w


# -- tipos de parede -------------------------------------------------------------

def _medida(v, o_que) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
        raise ErroOperacao(f"{o_que} deve ser um número positivo.")
    return float(v)


def _nome_livre(lista, nome, proprio=None, o_que="tipo de parede") -> str:
    nome = str(nome).strip()
    if not nome or any(x.nome == nome and x.id != proprio for x in lista):
        raise ErroOperacao(f"Dê ao {o_que} um nome que ainda não exista.")
    return nome


def novo_tipo(p, nome, espessura, altura) -> TipoParede:
    t = TipoParede(p.novo_id("tpu"), _nome_livre(p.tipos_parede, nome), _medida(espessura, "A espessura"),
                   _medida(altura, "A altura"))
    p.tipos_parede.append(t)
    return t


def _aplicar_medidas(p, paredes, espessura, altura) -> None:
    """Muda espessura e altura das paredes dadas, conferindo as esquadrias e levando os pontos junto."""
    antes = _cotas(p)
    afinadas = []
    for w in paredes:
        _livre(p, w)
        antiga = w.espessura
        nova = espessura or antiga
        if abs(nova - antiga) > 1e-9:
            _pontos_livres(p, w)
        w.espessura, w.altura = nova, altura or w.altura
        for ab in [a for a in p.aberturas if a.parede == w.id]:
            try:
                _validar_abertura(p, ab)
            except ErroOperacao as e:
                raise ErroOperacao(f"{ab.tipo.capitalize()} {ab.id}: {e}") from e
        _reancorar(p, w)
        if nova < antiga - 1e-9:
            afinadas.append((w, antiga))
    _acompanhar_eletrodutos(p, antes)
    for w, antiga in afinadas:                            # depois de todas mudarem
        _religar_na_face(p, w, antiga)


def _pontos_livres(p, w) -> None:
    """A espessura move em planta o que está preso na face: camada travada recusa."""
    for e in p.elementos:
        if e.parede == w.id:
            _livre(p, e)


def _religar_na_face(p, w, antiga: float) -> None:
    """Parede que ficou mais fina: o que encostava na face dela acompanha a face, para não abrir fresta."""
    ux, uy, comprimento = geo.eixo(w)
    nx, ny = -uy, ux
    metade, folga = antiga / 2, juncoes.FOLGA_FACE
    for v in p.paredes_do(w.pav):
        if v.id == w.id:
            continue
        vx, vy, _ = geo.eixo(v)
        cruza = vx * nx + vy * ny
        if abs(cruza) < 1e-3:                             # paralela não encosta de ponta
            continue
        for indice in (0, 1):
            q = ((v.x1, v.y1), (v.x2, v.y2))[indice]
            fora = (q[0] - w.x1) * nx + (q[1] - w.y1) * ny
            ao_longo = (q[0] - w.x1) * ux + (q[1] - w.y1) * uy
            if not (w.espessura / 2 + 1e-6 < abs(fora) <= metade + folga
                    and -metade - folga <= ao_longo <= comprimento + metade + folga):
                continue
            alvo = math.copysign(max(abs(fora) - (antiga - w.espessura) / 2, 0.0), fora)
            k = (alvo - fora) / cruza
            mover_ponta(p, v.id, indice, (q[0] + vx * k, q[1] + vy * k))


def alterar_tipo(p, tipo_id, **campos) -> TipoParede:
    t = p.tipo_parede(tipo_id)
    if t is None or set(campos) - {"nome", "espessura", "altura"}:
        raise ErroOperacao("Tipo de parede ou campo desconhecido.")
    if "nome" in campos:
        t.nome = _nome_livre(p.tipos_parede, campos["nome"], t.id)
    novos = {k: _medida(campos[k], "A medida") for k in ("espessura", "altura") if k in campos}
    mudou = any(getattr(t, k) != v for k, v in novos.items())
    for k, v in novos.items():
        setattr(t, k, v)
    if mudou:
        _aplicar_medidas(p, [w for w in p.paredes if w.tipo == t.id], t.espessura, t.altura)
    return t


def excluir_tipo(p, tipo_id) -> None:
    for w in p.paredes:
        if w.tipo == tipo_id:
            w.tipo = ""
    p.tipos_parede = [t for t in p.tipos_parede if t.id != tipo_id]


def definir_tipo_parede(p, ids, tipo_id) -> None:
    t = p.tipo_parede(tipo_id) if tipo_id else None
    if tipo_id and t is None:
        raise ErroOperacao("Tipo de parede desconhecido.")
    paredes = [i for i in _itens(p, ids) if isinstance(i, Parede)]
    for w in paredes:
        w.tipo = tipo_id
    if t is not None:
        _aplicar_medidas(p, paredes, t.espessura, t.altura)


# -- eixos de referência ---------------------------------------------------------

def _proximo_nome(p, a, b) -> str:
    """Letras para os eixos mais próximos da vertical, números para os mais próximos da horizontal."""
    usados = {e.nome for e in p.eixos}
    if abs(b[1] - a[1]) >= abs(b[0] - a[0]):
        k = 0
        while True:
            nome, n = "", k
            while True:
                nome, n = chr(65 + n % 26) + nome, n // 26 - 1
                if n < 0:
                    break
            if nome not in usados:
                return nome
            k += 1
    k = 1
    while str(k) in usados:
        k += 1
    return str(k)


def novo_eixo(p, a, b, nome=None) -> Eixo:
    if math.dist(a, b) < COMPRIMENTO_MINIMO:
        raise ErroOperacao("Eixo curto demais.")
    nome = _nome_livre(p.eixos, nome if nome is not None else _proximo_nome(p, a, b), o_que="eixo")
    camada = _camada_nova(p, "Eixos") if not p.camada_ativa else "Eixos"
    if p.camada(camada) is None:
        p.camadas.append(Camada(camada, dict(CAMADAS_PADRAO)[camada]))
    e = Eixo(p.novo_id("x"), nome, float(a[0]), float(a[1]), float(b[0]), float(b[1]), camada)
    _livre(p, e)
    p.eixos.append(e)
    return e


def renomear_eixo(p, eixo_id, nome) -> None:
    e = p.eixo(eixo_id)
    _livre(p, e)
    e.nome = _nome_livre(p.eixos, nome, e.id, "eixo")


def _conferir_porta(lado, dobradica) -> None:
    if lado not in (1, -1) or dobradica not in ("inicio", "fim"):
        raise ErroOperacao("Lado ou dobradiça da porta desconhecido.")


def _conferir_modelo(tipo, ident, ja_era="") -> None:
    """``simples`` só existe nas janelas que já eram assim: copiar mantém, mas não se escolhe de novo."""
    if ident in ("", ja_era):
        return
    m = esquadrias.modelo(tipo, ident)
    if m is None or not m.lancavel:
        raise ErroOperacao(f"Modelo de {tipo} desconhecido: «{ident}».")


def trocar_modelo(p, abertura_id, ident) -> None:
    ab = p.abertura(abertura_id)
    _livre(p, ab)
    _conferir_modelo(ab.tipo, ident, ab.modelo)
    ab.modelo = ident


def nova_abertura(p, parede_id, tipo, centro, largura, altura, peitoril, lado=1, dobradica="inicio",
                  modelo="") -> Abertura:
    _conferir_porta(lado, dobradica)
    _conferir_modelo(tipo, modelo, "simples" if tipo == "janela" else "")
    if p.parede(parede_id) is None:
        raise ErroOperacao("Clique sobre uma parede.")
    camada = _camada_nova(p, "Esquadrias")
    ab = Abertura(p.novo_id("a"), parede_id, tipo, float(centro), float(largura), float(altura),
                  float(peitoril), camada, int(lado), dobradica, modelo)
    _validar_abertura(p, ab)
    p.aberturas.append(ab)
    return ab


def novo_elemento(p, cat, tipo, pav, x, y, params=None, angulo=0.0) -> Elemento:
    if tipo not in cat:
        raise ErroOperacao(f"Tipo desconhecido no catálogo: {tipo}.")
    camada = _camada_nova(p, _CAMADA_DA_CATEGORIA.get(cat[tipo]["categoria"], "Elétrica"))
    e = Elemento(p.novo_id("e"), tipo, pav, float(x), float(y), float(angulo),
                 cat.normalizar(tipo, params or {}), camada)
    _assentar(p, cat, e)
    if tipo in ("caixa_passagem", "caixa_passagem_maior") and e.parede is None:
        e.params["local"] = "teto"                       # posta longe de parede, nasce como caixa de teto
        padrao = cat.normalizar(tipo, {})
        if tipo == "caixa_passagem" and (params or {}).get("modelo") in (None, padrao.get("modelo")):
            e.params["modelo"] = "Octogonal 4x4"             # no teto, a caixa nasce octogonal
        # a tela manda todos os parâmetros: altura igual à do catálogo é «não escolhida»
        if (params or {}).get("altura") in (None, cat.normalizar(tipo, {}).get("altura")):
            e.params["altura"] = p.pavimento(pav).pe_direito
    p.elementos.append(e)
    return e


def novo_ambiente(p, pav, x, y, nome, uso) -> Ambiente:
    m = Ambiente(p.novo_id("m"), pav, float(x), float(y), nome, uso, _camada_nova(p, "Ambientes"))
    p.ambientes.append(m)
    return m


# -- edição -------------------------------------------------------------------

def _transformar(p, cat, ids, f, giro: float):
    """Aplica ``f(x, y) -> (x, y)`` (isometria em planta) aos itens."""
    itens = _itens(p, ids)
    movidos = {i.id for i in itens if isinstance(i, Elemento)}
    antes, inteiros = _cotas(p), set()
    for d in p.eletrodutos:                      # vértices acompanham quando as duas caixas vão junto
        if d.origem in movidos and d.destino in movidos:
            d.vertices = [[*f(v[0], v[1]), v[2]] for v in d.vertices]
            inteiros.add(d.id)
    levados = {i: (*f(x, y), h) if i in movidos else (x, y, h) for i, (x, y, h) in antes.items()}
    paredes = {i.id for i in itens if isinstance(i, Parede)}
    for w in (i for i in itens if isinstance(i, Parede)):
        w.x1, w.y1 = f(w.x1, w.y1)
        w.x2, w.y2 = f(w.x2, w.y2)
    for w in p.paredes:
        if w.id in paredes:
            _reancorar(p, w)                       # leva junto o que está preso nela
    for i in itens:
        if isinstance(i, Eixo):
            i.x1, i.y1 = f(i.x1, i.y1)
            i.x2, i.y2 = f(i.x2, i.y2)
        elif isinstance(i, Elemento) and i.parede not in paredes:
            i.x, i.y = f(i.x, i.y)
            i.angulo = (i.angulo + giro) % 360
            _assentar(p, cat, i)
        elif isinstance(i, Ambiente):
            i.x, i.y = f(i.x, i.y)
        elif isinstance(i, (Pilar, Sapata)):
            i.x, i.y = f(i.x, i.y)
            i.angulo = (i.angulo + giro) % 360
        elif isinstance(i, (Viga, Laje)):
            _levar_pecas(i, f)
        elif isinstance(i, Fundo):
            i.x, i.y = f(i.x, i.y)
            i.rotacao = (i.rotacao + giro) % 360
        elif isinstance(i, Abertura) and i.parede not in paredes:
            w = p.parede(i.parede)
            ux, uy, _ = geo.eixo(w)
            meio = (w.x1 + ux * i.centro, w.y1 + uy * i.centro)
            novo = f(*meio)                        # a abertura só desliza ao longo da própria parede
            i.centro += (novo[0] - meio[0]) * ux + (novo[1] - meio[1]) * uy
            _validar_abertura(p, i)
    _acompanhar_eletrodutos(p, antes, inteiros)
    _acompanhar_eletrodutos(p, levados, {d.id for d in p.eletrodutos} - inteiros)
    _tirar_da_parede(p, cat, movidos | {e.id for e in p.elementos if e.parede in paredes})


def _tirar_da_parede(p, cat, movidos: set) -> None:
    """Um trecho «pela parede» que deixou de ser possível passa para a laje, se uma ponta for de teto; senão fica
    como está, com o aviso."""
    from . import eletrodutos as ed
    from . import regras
    for d in p.eletrodutos:
        if d.via != "parede" or d.curva is None or d.tipo != "circuito" or not {d.origem, d.destino} & movidos:
            continue
        a, b = p.elemento(d.origem), p.elemento(d.destino)
        if regras.trecho_parede(p, cat, a, b) is not None:
            continue
        if any(regras.papel(p, cat, e) in ("passagem_teto", "teto_proprio") for e in (a, b)):
            d.via, d.curva = "laje", ed.curva_padrao(a, b, "laje")


def mover(p, cat, ids, dx, dy) -> None:
    _transformar(p, cat, ids, lambda x, y: (x + dx, y + dy), 0.0)


def girar(p, cat, ids, centro, graus) -> None:
    if ids and all(p.abertura(i) is not None for i in ids):
        raise ErroOperacao("A porta ou janela segue a parede e não gira sozinha: use «Espelhar ↔» ou «Espelhar ↕».")
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    cx, cy = centro

    def f(x, y):
        return cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c
    _transformar(p, cat, ids, f, graus)


def _levar_pecas(peca, f) -> None:
    if isinstance(peca, Viga):
        peca.x1, peca.y1 = f(peca.x1, peca.y1)
        peca.x2, peca.y2 = f(peca.x2, peca.y2)
    else:
        peca.pontos = [list(f(x, y)) for x, y in peca.pontos]


def copiar_linear(p, peca, f):
    """Cópia de uma viga ou laje, com número novo; ``f`` leva cada ponto da original ao lugar da cópia."""
    from . import estrutura
    c = _copy.deepcopy(peca)
    c.camada = _camada_nova(p, peca.camada, ativa=False)
    _levar_pecas(c, f)
    return estrutura._guardar(p, c, None)


def copiar_peca(p, peca, x, y, angulo):
    """Cópia de um pilar ou sapata, com número novo."""
    from . import estrutura                                   # importação tardia: a estrutura importa este módulo
    c = _copy.deepcopy(peca)
    c.id = p.novo_id("pil" if isinstance(peca, Pilar) else "sap")
    c.camada = _camada_nova(p, peca.camada, ativa=False)       # a cópia fica na camada do original
    c.x, c.y, c.angulo = x, y, angulo % 360
    c.nome = estrutura.proximo_nome(p, type(peca))
    (p.pilares if isinstance(peca, Pilar) else p.sapatas).append(c)
    return c


def _refletir(x, y, angulo) -> tuple:
    c, s = math.cos(2 * angulo), math.sin(2 * angulo)
    return x * c + y * s, x * s - y * c


def _eixo_do_espelho(w, alvo, de, ate) -> float:
    """Ângulo do espelho entre a original e a cópia. Paredes paralelas: o espelho fica entre as duas portas (ao longo
    das paredes se elas estão frente a frente; atravessado se estão em fila). Num canto: a bissetriz dele."""
    ux, uy, _ = geo.eixo(w)
    vx, vy, _ = geo.eixo(alvo)
    um, dois = math.atan2(uy, ux), math.atan2(vy, vx)
    cruz = ux * vy - uy * vx
    if abs(cruz) < 0.2:                                      # menos de uns 11 graus entre elas
        # outra parede ou a mesma linha: quanto se andou ao longo dela não muda a resposta
        afastada = abs((ate[0] - w.x1) * -uy + (ate[1] - w.y1) * ux) > (w.espessura + alvo.espessura) / 2
        return um if afastada else um + math.pi / 2
    k = ((alvo.x1 - w.x1) * vy - (alvo.y1 - w.y1) * vx) / cruz
    canto = (w.x1 + ux * k, w.y1 + uy * k)

    def erro(angulo):
        x, y = _refletir(de[0] - canto[0], de[1] - canto[1], angulo)
        return math.dist((canto[0] + x, canto[1] + y), ate)
    return min(((um + dois) / 2, (um + dois) / 2 + math.pi / 2), key=erro)


def _copiar_abertura(p, ab, dx, dy) -> str:
    """A cópia vai para a parede sob o destino como o reflexo da original num espelho, com modelo e medidas."""
    w = p.parede(ab.parede)
    ux, uy, _ = geo.eixo(w)
    origem = (w.x1 + ux * ab.centro, w.y1 + uy * ab.centro)
    destino = (origem[0] + dx, origem[1] + dy)
    alvo = geo.parede_proxima(p.paredes_do(w.pav), destino)
    if alvo is None:
        raise ErroOperacao("Aponte o destino da cópia sobre uma parede.")
    centro, _ = geo.ancorar(alvo, destino)
    if not esquadrias.cabe(p, alvo.id, centro, ab.largura):
        raise ErroOperacao("A cópia não cabe ali: invadiria uma parede ou outra esquadria.")
    vx, vy, _ = geo.eixo(alvo)
    angulo = _eixo_do_espelho(w, alvo, origem, (alvo.x1 + vx * centro, alvo.y1 + vy * centro))
    # para onde estão a dobradiça (ao longo da parede) e a folha (para o lado), refletidos
    sinal = -1 if ab.dobradica == "inicio" else 1
    dobradica = _refletir(ux * sinal, uy * sinal, angulo)
    folha = _refletir(-uy * ab.lado, ux * ab.lado, angulo)
    return nova_abertura(p, alvo.id, ab.tipo, centro, ab.largura, ab.altura, ab.peitoril,
                         1 if folha[0] * -vy + folha[1] * vx > 0 else -1,
                         "inicio" if dobradica[0] * vx + dobradica[1] * vy < 0 else "fim", ab.modelo).id


def copiar(p, cat, ids, dx, dy) -> list[str]:
    """Copia deslocado; devolve os ids novos na ordem dos pedidos. Elementos copiados ficam sem circuito."""
    originais = [p.item(i) for i in dict.fromkeys(ids)]
    originais = [i for i in originais if isinstance(i, (Parede, Elemento, Ambiente, Abertura, Pilar, Sapata, Viga, Laje))]
    levadas = {i.id for i in originais if isinstance(i, Parede)}    # as esquadrias delas já vão junto
    originais = [i for i in originais if not (isinstance(i, Abertura) and i.parede in levadas)]
    if not originais:
        raise ErroOperacao("Selecione paredes, pontos, ambientes, portas ou janelas para copiar.")
    paredes, novos = {}, {}
    for ab in (i for i in originais if isinstance(i, Abertura)):
        novos[ab.id] = _copiar_abertura(p, ab, dx, dy)
    for w in (i for i in originais if isinstance(i, Parede)):
        n = nova_parede(p, w.pav, (w.x1 + dx, w.y1 + dy), (w.x2 + dx, w.y2 + dy), w.espessura, w.altura)
        paredes[w.id] = novos[w.id] = n.id
        for ab in [a for a in p.aberturas if a.parede == w.id]:
            nova_abertura(p, n.id, ab.tipo, ab.centro, ab.largura, ab.altura, ab.peitoril, ab.lado, ab.dobradica,
                          ab.modelo)
        n.tipo = w.tipo
    for i in originais:
        if isinstance(i, (Parede, Abertura)):
            continue
        if isinstance(i, (Pilar, Sapata)):
            novos[i.id] = copiar_peca(p, i, i.x + dx, i.y + dy, i.angulo).id
            continue
        if isinstance(i, (Viga, Laje)):
            novos[i.id] = copiar_linear(p, i, lambda x, y: (x + dx, y + dy)).id
            continue
        c = _copy.deepcopy(i)
        c.id = p.novo_id("e" if isinstance(i, Elemento) else "m")
        c.camada = _camada_nova(p, i.camada)
        c.x, c.y = i.x + dx, i.y + dy
        if isinstance(c, Elemento):
            c.automatico = False                      # a cópia é da pessoa: o lançamento não a apaga
            for k in LIMPAR_NA_COPIA:
                if k in c.params:
                    c.params[k] = ""
            if i.parede in paredes:
                c.parede = paredes[i.parede]
                c.x, c.y, c.angulo = geo.pose_na_parede(p.parede(c.parede), c.t, c.lado)
            else:
                _assentar(p, cat, c)
            p.elementos.append(c)
        else:
            p.ambientes.append(c)
        novos[i.id] = c.id
    return [novos[i] for i in dict.fromkeys(ids) if i in novos]


def excluir(p, ids) -> None:
    itens = _itens(p, ids)
    alvo = {i.id for i in itens}
    paredes = {i.id for i in itens if isinstance(i, Parede)}
    for ab in p.aberturas:
        if ab.parede in paredes and ab.id not in alvo:
            _livre(p, ab)
            alvo.add(ab.id)
    for e in p.elementos:
        if e.parede in paredes:
            e.parede = None
    for d in p.eletrodutos:                      # eletroduto sem uma das caixas deixa de existir
        if d.origem in alvo or d.destino in alvo:
            _livre(p, d)
            alvo.add(d.id)
    for c in p.comandos:
        c.luzes = [i for i in c.luzes if i not in alvo]
        c.interruptores = [i for i in c.interruptores if i not in alvo]
    p.comandos = [c for c in p.comandos if c.luzes and c.interruptores]
    for lista in ("paredes", "aberturas", "elementos", "eletrodutos", "ambientes", "fundos", "eixos", "pilares",
                  "sapatas", "vigas", "lajes"):
        setattr(p, lista, [i for i in getattr(p, lista) if i.id not in alvo])


def nome_do_item(item) -> str:
    """Como a mensagem de recusa chama uma porta, janela ou ponto."""
    return f"{item.tipo} {item.id}" if isinstance(item, Abertura) else f"ponto «{item.tipo}» ({item.id})"


def redefinir_pontas(p, parede_id, a, b) -> None:
    """Novas pontas de uma parede sem tirar do lugar o que está nela.

    Na mesma reta, portas, janelas e pontos ficam onde estão na planta. Se a parede mudou de direção, mantêm a
    distância até a ponta que não se moveu (movidas as duas, a distância até o início). O que ficaria de fora
    recusa a operação inteira."""
    w = p.parede(parede_id)
    _livre(p, w)
    a, b = (float(a[0]), float(a[1])), (float(b[0]), float(b[1]))
    if math.dist(a, b) < COMPRIMENTO_MINIMO:
        raise ErroOperacao("Parede curta demais.")
    antes = _cotas(p)
    ux, uy, velho = geo.eixo(w)
    ini, fim = (w.x1, w.y1), (w.x2, w.y2)
    novo = math.dist(a, b)
    vx, vy = (b[0] - a[0]) / novo, (b[1] - a[1]) / novo
    mesma_reta = all(abs((q[0] - ini[0]) * uy - (q[1] - ini[1]) * ux) < 1e-6 for q in (a, b))
    invertida = mesma_reta and ux * vx + uy * vy < 0
    so_o_inicio = math.dist(a, ini) > 1e-9 and math.dist(b, fim) <= 1e-9

    def nova_distancia(t):
        if mesma_reta:                                    # mesmo lugar na planta
            x, y = ini[0] + ux * t, ini[1] + uy * t
            return (x - a[0]) * vx + (y - a[1]) * vy
        return novo - (velho - t) if so_o_inicio else t
    aberturas = [o for o in p.aberturas if o.parede == w.id]
    pontos = [e for e in p.elementos if e.parede == w.id]
    distancias = {i.id: nova_distancia(i.centro if isinstance(i, Abertura) else i.t) for i in aberturas + pontos}
    fora = [o for o in aberturas
            if distancias[o.id] - o.largura / 2 < -1e-6 or distancias[o.id] + o.largura / 2 > novo + 1e-6]
    fora += [e for e in pontos if not -1e-6 <= distancias[e.id] <= novo + 1e-6]
    if fora:
        raise ErroOperacao("A parede deixaria de ter o trecho onde estão: "
                           + ", ".join(nome_do_item(i) for i in fora) + ". Mova ou apague antes.")
    if not mesma_reta:                                    # o que gira junto precisa estar destravado
        for i in aberturas + pontos:
            _livre(p, i)
    w.x1, w.y1, w.x2, w.y2 = *a, *b
    for o in aberturas:
        o.centro = min(max(distancias[o.id], o.largura / 2), novo - o.largura / 2)
        if invertida:                                     # a folha continua abrindo para o mesmo lado
            o.lado, o.dobradica = -o.lado, "fim" if o.dobradica == "inicio" else "inicio"
    for e in pontos:
        e.t = distancias[e.id]
        if invertida:
            e.lado = -e.lado
    for o in aberturas:
        _validar_abertura(p, o)
    levar_elevacoes(p, w.id, lambda lado, t: (w.id, -lado if invertida else lado,
                                              None if t is None else min(max(nova_distancia(t), 0.0), novo)))
    _reancorar(p, w)
    _acompanhar_eletrodutos(p, antes)


def levar_elevacoes(p, parede_id, nova) -> None:
    """A elevação guarda parede, lado e posição, como um ponto preso nela: o que reajusta os pontos reajusta a
    vista. ``nova(lado, t) -> (parede_id, lado, t)``; ``t`` pode ser None."""
    for v in p.vistas:
        if v.tipo == "elevacao" and v.opcoes.get("parede") == parede_id:
            t = v.opcoes.get("t")
            destino, lado, t = nova(v.opcoes.get("lado", 1), t if isinstance(t, (int, float)) else None)
            v.opcoes = {**v.opcoes, "parede": destino, "lado": lado, "t": None if t is None else round(t, 3)}


def mover_ponta(p, parede_id, indice, ponto) -> None:
    w = p.parede(parede_id)
    pontas = [(w.x1, w.y1), (w.x2, w.y2)]
    pontas[indice] = ponto
    redefinir_pontas(p, parede_id, *pontas)


def alterar_parede(p, parede_id, espessura=None, altura=None) -> None:
    antes = _cotas(p)
    w = p.parede(parede_id)
    _livre(p, w)
    if (espessura is not None and espessura <= 0) or (altura is not None and altura <= 0):
        raise ErroOperacao("Espessura e altura devem ser positivas.")
    antiga = w.espessura
    novas = (w.espessura if espessura is None else float(espessura), w.altura if altura is None else float(altura))
    if novas != (w.espessura, w.altura):
        w.tipo = ""                                      # medida própria: deixa de seguir o tipo
    if abs(novas[0] - antiga) > 1e-9:
        _pontos_livres(p, w)
    w.espessura, w.altura = novas
    for ab in [a for a in p.aberturas if a.parede == w.id]:
        _validar_abertura(p, ab)
    _reancorar(p, w)
    _acompanhar_eletrodutos(p, antes)
    if w.espessura < antiga - 1e-9:
        _religar_na_face(p, w, antiga)


def alterar_abertura(p, abertura_id, **valores) -> None:
    ab = p.abertura(abertura_id)
    _livre(p, ab)
    _conferir_porta(valores.get("lado", ab.lado), valores.get("dobradica", ab.dobradica))
    for k, v in valores.items():
        setattr(ab, k, v if k in ("lado", "dobradica") else float(v))
    _validar_abertura(p, ab)


def alterar_params(p, cat, ids, valores: dict) -> None:
    """Mesmos valores em vários elementos (só os parâmetros que cada um tem)."""
    antes = _cotas(p)
    for e in _itens(p, ids):
        if isinstance(e, Elemento) and e.tipo in cat:
            velhos = e.params
            novos = dict(e.params, **{k: v for k, v in valores.items() if k in e.params})
            e.params = cat.normalizar(e.tipo, novos)
            if e.tipo == "quadro":
                from .eletrico import quadro_mudou_na_planta      # eletrico importa este módulo
                quadro_mudou_na_planta(p, e, velhos)
    _acompanhar_eletrodutos(p, antes)


def trocar_tipo(p, cat, ids, tipo) -> None:
    """Troca o tipo, mantendo posição e os parâmetros em comum que o usuário já tinha mudado."""
    antes = _cotas(p)
    for e in _itens(p, ids):
        if not isinstance(e, Elemento) or e.tipo == tipo:
            continue
        padrao = cat.normalizar(e.tipo, {}) if e.tipo in cat else {}
        mudados = {k: v for k, v in e.params.items() if v != padrao.get(k)}
        e.tipo = tipo
        e.params = cat.normalizar(tipo, mudados)
        _assentar(p, cat, e)
    _acompanhar_eletrodutos(p, antes)


def definir_camada(p, ids, nome) -> None:
    destino = p.camada(nome)
    if destino is None or destino.travada:
        raise ErroOperacao(f"A camada «{nome}» não existe ou está travada.")
    for i in _itens(p, ids):
        i.camada = nome


# -- pavimentos e camadas ------------------------------------------------------

def novo_pavimento(p, nome, cota, pe_direito=2.80) -> Pavimento:
    nome = nome.strip()
    if not nome or any(v.nome == nome for v in p.pavimentos):
        raise ErroOperacao("Dê ao pavimento um nome que ainda não exista.")
    v = Pavimento(p.novo_id("p"), nome, float(cota), float(pe_direito))
    p.pavimentos.append(v)
    p.pavimentos.sort(key=lambda i: i.cota)
    return v


def alterar_cota(p, pav, cota) -> None:
    """Muda a cota do piso, levando junto os percursos (os vértices têm Z absoluto)."""
    v = p.pavimento(pav)
    delta = float(cota) - v.cota
    v.cota = float(cota)
    no_pav = {e.id for e in p.elementos if e.pav == pav}
    for d in p.eletrodutos:
        if d.origem in no_pav and d.destino in no_pav:
            d.vertices = [[x, y, z + delta] for x, y, z in d.vertices]


def excluir_pavimento(p, pav) -> None:
    if len(p.pavimentos) <= 1:
        raise ErroOperacao("O projeto precisa de ao menos um pavimento.")
    paredes = {w.id for w in p.paredes if w.pav == pav}
    dele = [i for lista in (p.paredes, p.elementos, p.ambientes, p.fundos, p.pilares, p.sapatas, p.vigas, p.lajes)
            for i in lista if i.pav == pav]
    dele += [a for a in p.aberturas if a.parede in paredes]
    ids = {i.id for i in dele}
    dutos = [d for d in p.eletrodutos if d.origem in ids or d.destino in ids]
    dele += dutos
    for i in dele:
        _livre(p, i)
    p.aberturas = [a for a in p.aberturas if a.parede not in paredes]
    p.eletrodutos = [d for d in p.eletrodutos if d not in dutos]
    for c in p.comandos:
        c.luzes = [i for i in c.luzes if i not in ids]
        c.interruptores = [i for i in c.interruptores if i not in ids]
    p.comandos = [c for c in p.comandos if c.luzes and c.interruptores]
    for lista in ("paredes", "elementos", "ambientes", "fundos", "pilares", "sapatas", "vigas", "lajes"):
        setattr(p, lista, [i for i in getattr(p, lista) if i.pav != pav])
    p.pavimentos = [v for v in p.pavimentos if v.id != pav]
    if p.pavimento_ativo == pav:
        p.pavimento_ativo = p.pavimentos[0].id


def _usos(p, nome):
    return [i for lista in (p.paredes, p.aberturas, p.elementos, p.ambientes, p.fundos, p.eixos, p.pilares,
                            p.sapatas, p.vigas, p.lajes) for i in lista if i.camada == nome]


def nova_camada(p, nome, cor="#374151") -> Camada:
    nome = nome.strip()
    if not nome or p.camada(nome):
        raise ErroOperacao("Dê à camada um nome que ainda não exista.")
    c = Camada(nome, cor)
    p.camadas.append(c)
    return c


def renomear_camada(p, antigo, novo) -> None:
    novo = novo.strip()
    if not novo or p.camada(novo):
        raise ErroOperacao("Dê à camada um nome que ainda não exista.")
    for i in _usos(p, antigo):
        i.camada = novo
    camada = p.camada(antigo)
    if not camada.origem and antigo in dict(CAMADAS_PADRAO):
        camada.origem = antigo
    elif camada.origem == novo:
        camada.origem = ""
    camada.nome = novo
    for v in p.vistas:                                # o ajuste de camadas das vistas acompanha o nome
        if antigo in v.camadas:
            v.camadas = {(novo if k == antigo else k): x for k, x in v.camadas.items()}
    if p.camada_ativa == antigo:
        p.camada_ativa = novo


def excluir_camada(p, nome) -> None:
    if _usos(p, nome):
        raise ErroOperacao(f"A camada «{nome}» está em uso. Mova ou apague os itens antes.")
    p.camadas = [c for c in p.camadas if c.nome != nome]
    if p.camada_ativa == nome:
        p.camada_ativa = ""
