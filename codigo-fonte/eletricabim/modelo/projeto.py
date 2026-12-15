# SPDX-License-Identifier: GPL-3.0-or-later
"""Dados do projeto. Metros, Z para cima, ângulos em graus (anti-horário)."""
from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field, fields

USOS = ["seco", "cozinha/serviço", "banheiro", "externo"]
# medidas iniciais editáveis; não são valores de norma
TIPOS_DE_FABRICA = (("tp15", "Parede 15 cm", 0.15, 2.80), ("tp25", "Parede 25 cm", 0.25, 2.80),
                    ("tp10", "Divisória 10 cm", 0.10, 2.80))
CAMADAS_PADRAO = [("Paredes", "#374151"), ("Eixos", "#7c3aed"), ("Esquadrias", "#2563eb"), ("Ambientes", "#6b7280"),
                  ("Elétrica", "#c2410c"), ("Eletrodutos", "#d97706"), ("Dados", "#1d4ed8"), ("Solar", "#b91c1c"),
                  ("Aterramento", "#15803d"), ("Pilares", "#475569"), ("Fundações", "#92400e"), ("Vigas", "#0f766e"), ("Lajes", "#64748b"),
                  ("Fundo", "#9ca3af")]


@dataclass
class Pavimento:
    id: str
    nome: str
    cota: float = 0.0
    pe_direito: float = 2.80


@dataclass
class Camada:
    nome: str
    cor: str = "#374151"
    visivel: bool = True
    travada: bool = False
    origem: str = ""          # nome de fábrica de uma camada renomeada: as pranchas a reconhecem por ele


@dataclass
class Parede:
    id: str
    pav: str
    x1: float
    y1: float
    x2: float
    y2: float
    espessura: float = 0.15
    altura: float = 2.80
    camada: str = "Paredes"
    tipo: str = ""            # id do tipo de parede; vazio: personalizada


@dataclass
class TipoParede:
    id: str
    nome: str
    espessura: float
    altura: float


@dataclass
class Eixo:
    """Linha de referência, vista em todos os pavimentos."""
    id: str
    nome: str
    x1: float
    y1: float
    x2: float
    y2: float
    camada: str = "Eixos"


@dataclass
class Abertura:
    id: str
    parede: str
    tipo: str                 # "porta" | "janela"
    centro: float             # distância do início da parede ao eixo da abertura
    largura: float
    altura: float
    peitoril: float = 0.0
    camada: str = "Esquadrias"
    lado: int = 1             # porta: face para onde abre (+1 esquerda, -1 direita)
    dobradica: str = "inicio" # porta: ombreira da dobradiça, "inicio" | "fim" (no sentido da parede)
    modelo: str = ""          # ver modelo.esquadrias; vazio: porta de 1 folha ou janela «simples»


@dataclass
class Elemento:
    id: str
    tipo: str                 # id no catálogo
    pav: str
    x: float
    y: float
    angulo: float = 0.0
    params: dict = field(default_factory=dict)
    camada: str = "Elétrica"
    parede: str | None = None  # ancoragem: parede, distância ao longo dela e face (+1 esquerda, -1 direita)
    t: float = 0.0
    lado: int = 1
    automatico: bool = False   # caixa criada pelo lançamento automático de eletrodutos


@dataclass
class Ambiente:
    """Marca que dá nome e uso ao ambiente que a contém."""
    id: str
    pav: str
    x: float
    y: float
    nome: str = ""
    uso: str = "seco"
    camada: str = "Ambientes"


@dataclass
class Fundo:
    id: str
    pav: str
    tipo: str                 # "dxf" | "imagem"
    nome: str
    recurso: str              # chave em Projeto.recursos
    x: float = 0.0
    y: float = 0.0
    escala: float = 1.0       # metros por unidade do arquivo (DXF) ou por pixel (imagem)
    rotacao: float = 0.0
    travado: bool = False
    opacidade: float = 0.5
    largura_px: int = 0
    altura_px: int = 0
    unidade: str = ""
    camada: str = "Fundo"


@dataclass
class DadosQuadro:
    nome: str
    fases: int = 3
    pai: str = ""              # quadro que o alimenta
    comprimento: float = 0.0   # do alimentador (sem pai: do ponto de entrega)
    idr_geral: bool = False
    secao_manual: float = 0.0


@dataclass
class DadosCircuito:
    nome: str
    quadro: str = "QD-1"
    tipo: str = "TUG"
    ligacao: str = "F-N"
    fases: str = "A"
    comprimento: float = 0.0   # 0: estimado
    uso_declarado: str = ""
    dr: str = "auto"           # "auto" | "sim" | "não"
    grupo_dr: str = ""
    disjuntor_manual: int = 0
    secao_manual: float = 0.0
    classe_carga: str = ""     # para a demanda da entrada: ver calculo.demanda_light.OPCOES


@dataclass
class Eletroduto:
    id: str
    pav: str
    origem: str                # id do elemento (caixa) em cada ponta
    destino: str
    vertices: list = field(default_factory=list)   # intermediários [x, y, z], z absoluto
    diametro: int = 0          # mm; 0: pela ocupação
    fios: list | None = None   # [[circuito, função]] corrigidos à mão; None: automático
    automatico: bool = False
    camada: str = "Eletrodutos"
    circuito: str = ""         # um circuito por eletroduto; vazio: trecho antigo misto, alimentador ou outro
    curva: list | None = None  # [[t1, s1], [t2, s2]] relativa à corda; None: trecho antigo, em segmentos
    via: str = "laje"          # "laje" | "parede"
    tipo: str = "circuito"     # "circuito" | "alimentador" | "outro" (dados, solar e aterramento)


@dataclass
class Comando:
    """Interruptores que comandam um conjunto de luzes."""
    id: str
    luzes: list = field(default_factory=list)
    interruptores: list = field(default_factory=list)


@dataclass
class Prancha:
    """Folha de impressão. A ordem na lista do projeto é a numeração. Medidas em mm."""
    id: str
    nome: str
    formato: str = "A3"        # ver modelo.pranchas.FORMATOS; «Personalizado» usa largura × altura
    paisagem: bool = True
    largura: float = 0.0
    altura: float = 0.0
    margem_esq: float = 10.0
    margem_dir: float = 10.0
    margem_sup: float = 10.0
    margem_inf: float = 10.0
    moldura: bool = True
    com_carimbo: bool = True
    conteudo: str = ""         # do carimbo; vazio: os títulos das janelas
    revisoes: list = field(default_factory=list)   # {"codigo", "descricao", "data", "por"}


@dataclass
class Vista:
    """Desenho com nome tirado do projeto: o que mostrar. Pode estar em várias janelas de várias pranchas."""
    id: str
    nome: str
    tipo: str = "planta"       # ver modelo.vistas.TIPOS
    pav: str = ""              # vazio: todos os pavimentos (só em 3D, fachada e corte)
    disciplina: str = "eletrica"
    camadas: dict = field(default_factory=dict)    # ajustes sobre o conjunto da disciplina: {camada: ligada}
    detalhe: str = "médio"
    titulo: str = ""           # vazio: o sugerido
    fundo: bool = False
    opcoes: dict = field(default_factory=dict)     # as do tipo que diferem das iniciais


@dataclass
class JanelaPrancha:
    """Janela virtual numa prancha: o contorno não sai impresso, salvo se pedido."""
    id: str
    prancha: str
    x: float                   # mm de papel, origem no canto superior esquerdo, y para baixo
    y: float
    w: float
    h: float
    vista: str = ""            # id da vista que a janela mostra
    escala: int = 50           # 1:N
    automatica: bool = True
    cx: float | None = None    # centro no plano da vista, em metros; None: o centro do que há
    cy: float | None = None
    mostrar_titulo: bool = True
    contorno: bool = False
    norte: bool = False
    escala_grafica: bool = False
    tabela: str = ""           # em vez de uma vista: qual tabela mostra (ver modelo.pranchas.TABELAS)
    continua: str = ""         # id da janela anterior da mesma tabela: esta começa onde aquela parou


@dataclass
class Pilar:
    """Peça de estrutura lançada à mão: só desenho. Circular: ``largura`` é o diâmetro."""
    id: str
    pav: str
    x: float                   # centro da seção
    y: float
    angulo: float = 0.0
    forma: str = "retangular"  # "retangular" | "circular"
    largura: float = 0.15
    comprimento: float = 0.30
    base: float = 0.0          # a partir do piso do pavimento
    altura: float | None = None    # None: até o pé-direito
    nome: str = ""
    camada: str = "Pilares"


@dataclass
class Sapata:
    """Bloco prismático de fundação, lançado à mão: só desenho."""
    id: str
    pav: str
    x: float
    y: float
    angulo: float = 0.0
    largura: float = 0.80
    comprimento: float = 0.80
    altura: float = 0.30
    topo: float = -1.00        # a partir do piso do pavimento; negativo: abaixo dele
    nome: str = ""
    camada: str = "Fundações"


@dataclass
class Viga:
    """Viga reta, lançada à mão: só desenho. As coordenadas são do eixo."""
    id: str
    pav: str
    x1: float
    y1: float
    x2: float
    y2: float
    largura: float = 0.15
    altura: float = 0.40
    topo: float | None = None      # a partir do piso do pavimento; None: no pé-direito
    nome: str = ""
    camada: str = "Vigas"


@dataclass
class Laje:
    """Laje de contorno livre, sem aberturas, lançada à mão: só desenho."""
    id: str
    pav: str
    pontos: list = field(default_factory=list)      # [[x, y], ...]
    espessura: float = 0.12
    posicao: str = "teto"          # "teto" (face de baixo no pé-direito) | "piso" (topo no 0) | "nivel"
    nivel: float = 0.0             # topo da laje, quando a posição é "nivel"
    nome: str = ""
    camada: str = "Lajes"


# chaves que não existiam nos arquivos de versões anteriores
_NOVAS = {"pilares": [], "sapatas": [], "vigas": [], "lajes": [], "numeracao": {}, "quadros": [], "circuitos": [], "eletrica": {}, "demanda": {}, "eletrodutos": [], "comandos": [],
          "eixos": [], "vistas": [], "pranchas": [], "janelas": [], "carimbo": {},
          "tipos_parede": [dict(zip(("id", "nome", "espessura", "altura"), t)) for t in TIPOS_DE_FABRICA]}
_LISTAS = {"eletrodutos": Eletroduto, "comandos": Comando, "quadros": DadosQuadro, "circuitos": DadosCircuito,
           "tipos_parede": TipoParede, "eixos": Eixo,
           "pavimentos": Pavimento, "camadas": Camada, "paredes": Parede, "aberturas": Abertura,
           "elementos": Elemento, "ambientes": Ambiente, "fundos": Fundo,
           "vistas": Vista, "pranchas": Prancha, "janelas": JanelaPrancha, "pilares": Pilar, "sapatas": Sapata,
           "vigas": Viga, "lajes": Laje}


def _janelas_em_vistas(d: dict) -> None:
    """Até a versão 7, cada janela guardava o que mostrar. Aqui isso vira vista; só janelas com os mesmos ajustes
    dividem uma."""
    antigas = [j for j in d["janelas"] if "vista" not in j]
    if not antigas:
        return
    niveis = {v["id"]: v["nome"] for v in d["pavimentos"]}
    nomes = {v["nome"] for v in d["vistas"]}
    feitas: dict = {}
    for j in antigas:
        conteudo = {"pav": j.get("pav", ""), "disciplina": j.get("disciplina", "eletrica"),
                    "camadas": dict(j.get("camadas") or {}), "detalhe": j.get("detalhe", "médio"),
                    "titulo": j.get("titulo", ""), "fundo": bool(j.get("fundo", False))}
        chave = repr(sorted((k, sorted(v.items()) if isinstance(v, dict) else v) for k, v in conteudo.items()))
        if chave not in feitas:
            base = f"Planta – {niveis.get(conteudo['pav'], 'pavimento excluído')}"
            nome, k = base, 2
            while nome in nomes:
                nome, k = f"{base} ({k})", k + 1
            nomes.add(nome)
            feitas[chave] = f"v{d['proximo_id']}"
            d["proximo_id"] += 1
            d["vistas"].append({"id": feitas[chave], "nome": nome, "tipo": "planta", "opcoes": {}, **conteudo})
        j["vista"] = feitas[chave]


@dataclass
class Projeto:
    nome: str = "Sem título"
    pavimentos: list = field(default_factory=list)
    camadas: list = field(default_factory=list)
    paredes: list = field(default_factory=list)
    aberturas: list = field(default_factory=list)
    elementos: list = field(default_factory=list)
    ambientes: list = field(default_factory=list)
    fundos: list = field(default_factory=list)
    quadros: list = field(default_factory=list)      # dados elétricos; o desenho do quadro é um Elemento
    circuitos: list = field(default_factory=list)
    eletrodutos: list = field(default_factory=list)
    comandos: list = field(default_factory=list)
    tipos_parede: list = field(default_factory=list)
    eixos: list = field(default_factory=list)
    vistas: list = field(default_factory=list)
    pranchas: list = field(default_factory=list)     # na ordem da numeração
    janelas: list = field(default_factory=list)      # janelas das pranchas
    carimbo: dict = field(default_factory=dict)      # dados do carimbo que valem para todas as pranchas
    pilares: list = field(default_factory=list)
    sapatas: list = field(default_factory=list)
    vigas: list = field(default_factory=list)
    lajes: list = field(default_factory=list)
    numeracao: dict = field(default_factory=dict)    # último número de peça usado, por letra
    eletrica: dict = field(default_factory=dict)     # parâmetros de cálculo diferentes do padrão
    demanda: dict = field(default_factory=dict)
    pavimento_ativo: str = ""
    camada_ativa: str = ""    # vazio: cada item vai para a camada da sua disciplina
    proximo_id: int = 1
    recursos: dict = field(default_factory=dict)      # bytes dos fundos; fora do desfazer
    formato_origem: int = 5                           # versão do arquivo lido; fora do arquivo e do desfazer

    @classmethod
    def novo(cls) -> "Projeto":
        p = cls(camadas=[Camada(n, c) for n, c in CAMADAS_PADRAO],
                tipos_parede=[TipoParede(*t) for t in TIPOS_DE_FABRICA])
        terreo = Pavimento(p.novo_id("p"), "Térreo", 0.0)
        p.pavimentos.append(terreo)
        p.pavimento_ativo = terreo.id
        return p

    def novo_id(self, prefixo: str) -> str:
        n = self.proximo_id
        self.proximo_id += 1
        return f"{prefixo}{n}"

    # -- buscas --
    @staticmethod
    def _por(lista, chave, valor):
        return next((i for i in lista if getattr(i, chave) == valor), None)

    def pavimento(self, i):
        return self._por(self.pavimentos, "id", i)

    def camada(self, nome):
        return self._por(self.camadas, "nome", nome)

    def parede(self, i):
        return self._por(self.paredes, "id", i)

    def abertura(self, i):
        return self._por(self.aberturas, "id", i)

    def elemento(self, i):
        return self._por(self.elementos, "id", i)

    def eletroduto(self, i):
        return self._por(self.eletrodutos, "id", i)

    def ambiente(self, i):
        return self._por(self.ambientes, "id", i)

    def fundo(self, i):
        return self._por(self.fundos, "id", i)

    def tipo_parede(self, i):
        return self._por(self.tipos_parede, "id", i)

    def eixo(self, i):
        return self._por(self.eixos, "id", i)

    def pilar(self, i):
        return self._por(self.pilares, "id", i)

    def sapata(self, i):
        return self._por(self.sapatas, "id", i)

    def viga(self, i):
        return self._por(self.vigas, "id", i)

    def laje(self, i):
        return self._por(self.lajes, "id", i)

    def item(self, i):
        for achado in (self.parede(i), self.abertura(i), self.elemento(i), self.eletroduto(i), self.ambiente(i),
                       self.fundo(i), self.eixo(i), self.pilar(i), self.sapata(i),
                       self.viga(i), self.laje(i)):
            if achado is not None:
                return achado
        return None

    def paredes_do(self, pav):
        return [w for w in self.paredes if w.pav == pav]

    def pav_do_item(self, item) -> str:
        if isinstance(item, Abertura):
            return self.parede(item.parede).pav
        if isinstance(item, Eixo):
            return self.pavimento_ativo                  # o eixo aparece em todos
        return item.pav

    # -- serialização --
    def para_dict(self) -> dict:
        d = {k: [asdict(i) for i in getattr(self, k)] for k in _LISTAS}
        d.update(carimbo=copy.deepcopy(self.carimbo), numeracao=copy.deepcopy(self.numeracao))
        d.update(eletrica=copy.deepcopy(self.eletrica), demanda=copy.deepcopy(self.demanda), nome=self.nome, pavimento_ativo=self.pavimento_ativo, camada_ativa=self.camada_ativa,
                 proximo_id=self.proximo_id)
        return d

    def aplicar_dict(self, d: dict) -> None:
        """Substitui o conteúdo (mantém o mesmo objeto e os recursos)."""
        d = {**copy.deepcopy(_NOVAS), **copy.deepcopy(d)}
        _janelas_em_vistas(d)
        self.eletrica, self.demanda = copy.deepcopy(d["eletrica"]), copy.deepcopy(d["demanda"])
        self.carimbo = dict(copy.deepcopy(d["carimbo"]))
        self.numeracao = copy.deepcopy(d["numeracao"])
        for chave, classe in _LISTAS.items():
            nomes = {f.name for f in fields(classe)}
            setattr(self, chave, [classe(**{k: copy.deepcopy(v) for k, v in i.items() if k in nomes})
                                  for i in d[chave]])
        for chave in ("nome", "pavimento_ativo", "camada_ativa", "proximo_id"):
            setattr(self, chave, d[chave])

    @classmethod
    def de_dict(cls, d: dict, recursos: dict) -> "Projeto":
        p = cls(recursos=dict(recursos))
        p.aplicar_dict(d)
        return p
