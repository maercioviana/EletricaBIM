# SPDX-License-Identifier: GPL-3.0-or-later
"""Caderno do projeto de teste: planta, isométrico, tabelas, materiais e avisos.

NÃO é recurso do EletricaBIM 0.2.0a4. É um script à parte, que lê o arquivo salvo pelo programa e usa os módulos
de cálculo dele. Uso, a partir da pasta do EletricaBIM:
    .venv\\Scripts\\python.exe -B projetos-teste\\casa-3-ambientes\\gerar_caderno.py
"""
import json
import math
import sys
import zipfile
from collections import Counter, OrderedDict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1]))

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

from eletricabim.arquivos import ebim
from eletricabim.calculo import cabos, fiacao
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.desenho import planta
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import juncoes, tracado
from eletricabim.modelo.catalogo import Catalogo

pdfmetrics.registerFont(TTFont("Arial", r"C:\Windows\Fonts\arial.ttf"))
pdfmetrics.registerFont(TTFont("Arial-N", r"C:\Windows\Fonts\arialbd.ttf"))

ARQUIVO = AQUI / "casa-3-ambientes.ebim"
cat, _ = Catalogo.carregar()
P = ebim.abrir(ARQUIVO)
R = calcular_projeto(P, cat)
F = fiacao.calcular_fiacao(P, cat, R.circuitos)
CABOS = cabos.relacao(P, cat)
PAV = P.pavimentos[0]
CFG = el.config(P)
QD = R.quadros["QD-1"]
CIRC = OrderedDict((n, R.circuitos[n]) for n in sorted(R.circuitos, key=el.ordem))
DADOS = {c.nome: c for c in P.circuitos}
COR = {"C1": colors.HexColor("#d97706"), "C2": colors.HexColor("#2563eb"), "C3": colors.HexColor("#dc2626"),
       "C4": colors.HexColor("#7c3aed"), "": colors.HexColor("#111827")}
USO = {"C1": "Iluminação (3 ambientes)", "C2": "Tomadas sala e quarto", "C3": "Tomadas cozinha",
       "C4": "Ar-condicionado (quarto)"}
ENTRADA = next(e for e in P.elementos if e.tipo == "padrao_entrada")


def n(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


def nome_do(ident):
    e = P.elemento(ident)
    if e.automatico:
        return f"Caixa automática ({e.id})"
    return f"{cat[e.tipo]['nome']} ({e.id})"


# --------------------------------------------------------------- conferência independente
def comprimento_independente(d, bruto):
    """Refaz o comprimento a partir do JSON do arquivo, sem usar as funções de geometria do programa."""
    elementos = {e["id"]: e for e in bruto["elementos"]}
    a, b = elementos[d["origem"]], elementos[d["destino"]]
    (t1, s1), (t2, s2) = d["curva"]
    ax, ay, bx, by = a["x"], a["y"], b["x"], b["y"]
    vx, vy = bx - ax, by - ay
    c1 = (ax + t1 * vx - s1 * vy, ay + t1 * vy + s1 * vx)
    c2 = (ax + t2 * vx - s2 * vy, ay + t2 * vy + s2 * vx)

    def ponto(u):
        w = 1 - u
        return (w ** 3 * ax + 3 * w * w * u * c1[0] + 3 * w * u * u * c2[0] + u ** 3 * bx,
                w ** 3 * ay + 3 * w * w * u * c1[1] + 3 * w * u * u * c2[1] + u ** 3 * by)
    pts = [ponto(k / 4000) for k in range(4001)]
    plano = sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))

    def cota(e):
        z = float(e["params"].get("altura", 0.0))
        return z + (float(e["params"].get("altura_q", 0.5)) / 2 if e["tipo"] == "quadro" else 0.0)
    corre = min(cota(a), cota(b)) if d["via"] == "parede" else bruto["pavimentos"][0]["pe_direito"]
    return plano + abs(corre - cota(a)) + abs(corre - cota(b))


with zipfile.ZipFile(ARQUIVO) as z:
    BRUTO = json.loads(z.read("projeto.json"))["projeto"]
DIF = max(abs(comprimento_independente(d, BRUTO) - ed.comprimento(P, P.eletroduto(d["id"])))
          for d in BRUTO["eletrodutos"])
CARGA = {nome: sum(float(e.params.get("potencia", 0)) for e in el.pontos_de(P, cat, nome)) for nome in CIRC}
FASE = {"A": 0.0, "B": 0.0}
CONF_IB = {}
for nome, r in CIRC.items():
    CONF_IB[nome] = CARGA[nome] / (127 if DADOS[nome].ligacao == "F-N" else 220)
    for fase in DADOS[nome].fases:
        FASE[fase] += CONF_IB[nome]
assert all(abs(CONF_IB[k] - CIRC[k].ib) < 1e-6 for k in CIRC), "corrente de projeto não confere"
assert all(abs(FASE[k] - QD.corrente_fase[k]) < 1e-6 for k in FASE), "corrente por fase não confere"
assert DIF < 0.01, f"comprimento não confere: {DIF}"


# --------------------------------------------------------------- tabelas
def t_cargas():
    linhas = [["Circ.", "Uso", "Pontos", "Lig.", "Tensão (V)", "Fase", "Carga (VA)", "Ib (A)", "Disj. (A)",
               "Fase/N (mm²)", "PE (mm²)", "Iz corr. (A)", "ΔV (%)", "DR", "Situação"]]
    for nome, r in CIRC.items():
        dr = f"{r.dr.corrente} A/{r.dr.sensibilidade} mA/{r.dr.polos}P" if r.dr else f"sem ({r.dr_exigencia})"
        linhas.append([nome, USO[nome], len(el.pontos_de(P, cat, nome)), DADOS[nome].ligacao, r.tensao,
                       DADOS[nome].fases, n(CARGA[nome], 0), n(r.ib), r.disjuntor,
                       f"{r.secao:g}".replace(".", ","), f"{r.pe:g}".replace(".", ","), n(r.iz, 1), n(r.dv), dr,
                       "atende" if r.valido else "INVÁLIDO"])
    linhas.append(["Total", "", "", "", "", "", n(sum(CARGA.values()), 0), "", "", "", "", "", "", "", ""])
    return linhas


def t_quadro():
    return [["Item", "Valor"],
            ["Rede", f"{CFG.sistema} V, esquema {CFG.esquema}, quadro bifásico"],
            ["Carga instalada", f"{n(sum(CARGA.values()), 0)} VA"],
            ["Corrente de demanda, fase A", f"{n(QD.corrente_fase['A'])} A"],
            ["Corrente de demanda, fase B", f"{n(QD.corrente_fase['B'])} A"],
            ["Desequilíbrio (maior − média) ÷ média", f"{n(QD.desequilibrio, 1)} %"],
            ["Disjuntor geral do QD-1", f"{QD.geral} A"],
            ["Fatores de demanda", "não definidos: 1,00 em todos"]]


def t_memoria():
    linhas = [["Circ.", "Conta de Ib (conferência à parte)", "Ib (A)", "Condição Ib ≤ In ≤ Iz", "Comprimento (m)"]]
    comp = fiacao.comprimentos_tracados(P, cat)
    for nome, r in CIRC.items():
        v = 127 if DADOS[nome].ligacao == "F-N" else 220
        linhas.append([nome, f"{n(CARGA[nome], 0)} VA ÷ {v} V", n(CONF_IB[nome]),
                       f"{n(r.ib)} ≤ {r.disjuntor} ≤ {n(r.iz, 1)}", n(comp.get(nome, 0.0))])
    return linhas


def t_eletrodutos():
    linhas = [["Trecho", "Circ.", "De", "Até", "Passagem", "Comp. (m)", "ø (mm)", "Condutores", "Ocupação (%)"]]
    for d in P.eletrodutos:
        if d.tipo != "circuito":
            continue
        fios = F.por_duto[d.id]
        area = sum(math.pi * (fiacao.D_CABO.get(fiacao.secao_do(c, R.circuitos), 4.0) / 2) ** 2 for c in fios)
        dn = F.diametro[d.id]
        ocup = 100 * area / (math.pi * (fiacao.D_UTIL[dn] / 2) ** 2)
        linhas.append([d.id, d.circuito, nome_do(d.origem), nome_do(d.destino), d.via,
                       n(ed.comprimento(P, d)), dn, planta.notacao(fios), n(ocup, 1)])
    return linhas


def t_cabos():
    linhas = [["Função", "Seção (mm²)", "Tipo", "Líquido (m)", "Com 15 % de sobra (m)"]]
    for t in CABOS.totais:
        linhas.append([t.funcao, f"{t.secao:g}".replace(".", ","), t.tipo, n(t.liquido), n(t.compra)])
    return linhas


def t_materiais():
    itens = []

    def item(grupo, descricao, quantidade, unidade, origem):
        itens.append([grupo, descricao, quantidade, unidade, origem])
    for t in CABOS.totais:
        item("Cabos", f"Cabo {t.tipo}, {f'{t.secao:g}'.replace('.', ',')} mm², {t.funcao} "
             f"({cabos.CORES.get(t.funcao, 'fase: vermelho (A) / preto (B)')})", math.ceil(t.compra), "m",
             "programa (+15 %)")
    por_dn = Counter()
    for d in P.eletrodutos:
        if d.tipo == "circuito":
            por_dn[F.diametro[d.id]] += ed.comprimento(P, d)
    for dn, metros in sorted(por_dn.items()):
        item("Eletrodutos", f"Eletroduto flexível ø{dn} mm (circuitos terminais)", math.ceil(metros * 1.10), "m",
             "traçado do programa; +10 % é premissa minha")
    caixas = Counter()
    for e in P.elementos:
        if e.tipo.startswith("tomada") or e.tipo == "interruptor":
            caixas[f"Caixa de embutir {e.params.get('caixa', '4x2')} em parede"] += 1
        elif e.tipo == "luz_teto":
            caixas["Caixa octogonal de teto 4x4 para ponto de luz"] += 1
        elif e.tipo == "caixa_passagem":
            caixas[f"Caixa de passagem {e.params.get('modelo')}"] += 1
    for descricao, q in sorted(caixas.items()):
        item("Caixas", descricao, q, "un", "pontos lançados")
    tom = [e for e in P.elementos if e.tipo.startswith("tomada")]
    postos = Counter((e.tipo, int(e.params.get("postos", 1))) for e in tom)
    for (tipo, q), quantos in sorted(postos.items()):
        item("Acabamentos", f"Conjunto {cat[tipo]['nome'].lower()} 2P+T com {q} posto(s), com placa", quantos, "cj",
             "pontos lançados")
    item("Acabamentos", "Conjunto interruptor simples, 1 tecla, com placa",
         sum(e.tipo == "interruptor" for e in P.elementos), "cj", "pontos lançados")
    item("Iluminação", "Luminária de teto (carga de projeto 100 VA por ponto; modelo a especificar)",
         sum(e.tipo == "luz_teto" for e in P.elementos), "un", "pontos lançados")
    qd = next(e for e in P.elementos if e.tipo == "quadro")
    item("Quadro e proteção", f"Quadro de distribuição QD-1, {qd.params.get('disjuntores')} posições, com "
         "barramentos de neutro e PE", 1, "un", "catálogo")
    mono = Counter(r.disjuntor for k, r in CIRC.items() if DADOS[k].ligacao == "F-N")
    bi = Counter(r.disjuntor for k, r in CIRC.items() if DADOS[k].ligacao == "F-F")
    for a, q in sorted(mono.items()):
        item("Quadro e proteção", f"Disjuntor 1P {a} A (curva e poder de interrupção a definir)", q, "un", "cálculo")
    for a, q in sorted(bi.items()):
        item("Quadro e proteção", f"Disjuntor 2P {a} A (curva e poder de interrupção a definir)", q, "un", "cálculo")
    item("Quadro e proteção", f"Disjuntor geral 2P {QD.geral} A", 1, "un", "cálculo")
    drs = Counter((r.dr.corrente, r.dr.sensibilidade, r.dr.polos) for r in CIRC.values() if r.dr)
    for (a, ma, polos), q in sorted(drs.items()):
        item("Quadro e proteção", f"Interruptor diferencial residual {a} A, {ma} mA, {polos}P (tipo a definir)", q,
             "un", "cálculo")
    dps = next(e for e in P.elementos if e.tipo == "dps")
    item("Quadro e proteção", f"DPS classe {dps.params['classe']}, Uc {dps.params['uc']} V, "
         f"{dps.params['in_ka']:g} kA", int(dps.params["polos"]), "polo",
         "padrão do catálogo: conferir polos para a rede bifásica")
    med = next(e for e in P.elementos if e.tipo == "medidor")
    item("Entrada", f"Caixa de medição ({med.params['concessionaria']}, conforme padrão da concessionária)", 1, "un",
         "catálogo")
    item("Entrada", f"Padrão de entrada em {ENTRADA.params['tipo'].lower()}, {n(ENTRADA.params['altura_poste'], 1)} m",
         1, "un", "catálogo")
    item("Entrada", f"Condutor do ramal {ENTRADA.params['condutor']:g} mm², eletroduto ø{ENTRADA.params['eletroduto']:g}"
         f" mm, geral {ENTRADA.params['disjuntor_geral']:g} A — QUANTIDADE E BITOLA NÃO CALCULADAS", "-", "-",
         "valores padrão do catálogo")
    haste = next(e for e in P.elementos if e.tipo == "haste_terra")
    item("Aterramento", f"Haste de aterramento {n(haste.params['comprimento'], 1)} m com caixa de inspeção", 1, "cj",
         "catálogo; quantidade a confirmar por medição")
    item("Aterramento", "Barramento de equipotencialização (BEP)", 1, "un", "catálogo")
    item("Aterramento", "Condutor de aterramento haste–BEP e de proteção BEP–QD — NÃO LEVANTADO", "-", "m",
         "o programa não traça este cabo")
    return [["Grupo", "Descrição", "Qtd.", "Un.", "Origem da quantidade"]] + itens


# --------------------------------------------------------------- desenhos
class Planta(Flowable):
    ESC = 20 * mm                      # 1:50 -> 1 m = 20 mm

    def __init__(self):
        super().__init__()
        self.x0, self.y0, self.x1, self.y1 = -1.55, -0.65, 9.75, 3.75
        self.width, self.height = (self.x1 - self.x0) * self.ESC, (self.y1 - self.y0) * self.ESC

    def xy(self, p):
        return (p[0] - self.x0) * self.ESC, (p[1] - self.y0) * self.ESC

    def _poli(self, c, pts, fechar):
        cam = c.beginPath()
        cam.moveTo(*self.xy(pts[0]))
        for q in pts[1:]:
            cam.lineTo(*self.xy(q))
        if fechar:
            cam.close()
        return cam

    def draw(self):
        c = self.canv
        for t in planta.cena(P, cat, PAV.id, 50, "médio"):
            item = P.item(t.item) if t.item else None
            duto = item if hasattr(item, "curva") else None
            if t.extra.get("so_selecao"):
                continue
            if t.tipo == "texto":
                if t.extra.get("fiacao"):
                    continue                          # a fiação vai na tabela de trechos e nos rótulos abaixo
                c.setFont("Arial", max(5.2, t.altura * self.ESC * 0.85))
                c.setFillColor(colors.HexColor("#374151"))
                c.drawString(*self.xy(t.pontos[0]), t.texto)
                continue
            if t.preencher == "parede":
                cam = self._poli(c, t.pontos, True)
                for furo in t.extra.get("furos", []):
                    cam.moveTo(*self.xy(furo[0]))
                    for q in furo[1:]:
                        cam.lineTo(*self.xy(q))
                    cam.close()
                c.setFillColor(colors.HexColor("#d1d5db"))
                c.setStrokeColor(colors.HexColor("#4b5563"))
                c.setLineWidth(0.5)
                c.drawPath(cam, stroke=1, fill=1, fillMode=0)
                continue
            if t.preencher == "ambiente":
                continue
            cor = COR[duto.circuito] if duto else colors.HexColor("#111827")
            c.setStrokeColor(cor)
            c.setFillColor(cor)
            c.setLineWidth(0.9 if duto else 0.6)
            if duto and duto.tipo == "alimentador":
                c.setDash(4, 2)
            elif duto and duto.via == "parede":
                c.setDash(2, 1.5)
            c.drawPath(self._poli(c, t.pontos, t.tipo == "poligono" or t.fechado),
                       stroke=1, fill=1 if t.preencher == "camada" else 0)
            c.setDash()
        for d in P.eletrodutos:                       # número do trecho no meio da curva
            if d.tipo != "circuito":
                continue
            pts = ed.pontos_em_planta(P, d)
            x, y = self.xy(pts[int(len(pts) * 0.52)])
            c.setFont("Arial", 4.6)
            c.setFillColor(colors.white)
            c.rect(x - 5, y - 2.2, 10, 5.2, stroke=0, fill=1)
            c.setFillColor(COR[d.circuito])
            c.drawCentredString(x, y - 1.3, d.id)
        c.setFont("Arial-N", 6.5)
        c.setFillColor(colors.black)
        qd = next(e for e in P.elementos if e.tipo == "quadro")
        for rotulo, e, dx, dy in (("QD-1", qd, 0.07, -0.22),):
            c.drawString(*self.xy((e.x + dx, e.y + dy)), rotulo)
        c.setFont("Arial", 5.6)
        for tipo, rotulo, dy in (("medidor", "medidor", -0.25), ("padrao_entrada", "poste de entrada", -0.28),
                                 ("haste_terra", "haste", 0.17)):
            e = next(x for x in P.elementos if x.tipo == tipo)
            c.drawCentredString(*self.xy((e.x - (0.12 if tipo == "medidor" else 0), e.y + dy)), rotulo)
        c.setStrokeColor(colors.black)               # cotas: internas de cada ambiente e total
        c.setLineWidth(0.4)

        def cota(a, b, y, texto):
            c.line(*self.xy((a, y)), *self.xy((b, y)))
            for x in (a, b):
                c.line(*self.xy((x, y - 0.06)), *self.xy((x, y + 0.06)))
            c.setFont("Arial", 6.5)
            c.drawCentredString(*self.xy(((a + b) / 2, y + 0.05)), texto)
        for a in (0.075, 3.225, 6.375):
            cota(a, a + 3.0, 3.42, "3,00")
        cota(-0.075, 9.525, -0.42, "9,60 (externo) — largura externa 3,30 m")


class Isometrico(Flowable):
    ESC = 25.5 * mm
    CA, SA = math.cos(math.radians(30)), math.sin(math.radians(30))

    def __init__(self):
        super().__init__()
        cantos = [(x, y, z) for x in (-1.3, 9.55) for y in (-0.1, 3.25) for z in (0.0, 2.8)]
        us, vs = zip(*(self.iso(p) for p in cantos))
        self.u0, self.v0 = min(us), min(vs)
        self.width, self.height = (max(us) - self.u0) * self.ESC, (max(vs) - self.v0) * self.ESC
        if self.width > 265 * mm or self.height > 150 * mm:
            f = min(265 * mm / self.width, 150 * mm / self.height)
            self.ESC, self.width, self.height = self.ESC * f, self.width * f, self.height * f

    def iso(self, p):
        x, y, z = p
        return (x + y) * self.CA, (y - x) * self.SA + z

    def xy(self, p):
        u, v = self.iso(p)
        return (u - self.u0) * self.ESC, (v - self.v0) * self.ESC

    def linha(self, c, pts):
        cam = c.beginPath()
        cam.moveTo(*self.xy(pts[0]))
        for q in pts[1:]:
            cam.lineTo(*self.xy(q))
        c.drawPath(cam)

    def draw(self):
        c = self.canv
        formas = juncoes.unir(juncoes.poligonos(P.paredes).values())
        c.setLineWidth(0.35)
        for parte in getattr(formas, "geoms", [formas]):
            for anel in [parte.exterior, *parte.interiors]:
                pts = list(anel.coords)
                c.setStrokeColor(colors.HexColor("#9ca3af"))
                self.linha(c, [(x, y, 0.0) for x, y in pts])
                c.setStrokeColor(colors.HexColor("#c7ccd4"))
                self.linha(c, [(x, y, 2.8) for x, y in pts])
                for x, y in pts[:-1]:
                    self.linha(c, [(x, y, 0.0), (x, y, 2.8)])
        c.setStrokeColor(colors.HexColor("#60a5fa"))
        for ab in P.aberturas:
            w = P.parede(ab.parede)
            L = math.dist((w.x1, w.y1), (w.x2, w.y2))
            ux, uy = (w.x2 - w.x1) / L, (w.y2 - w.y1) / L
            a, b = ab.centro - ab.largura / 2, ab.centro + ab.largura / 2
            quina = lambda t, z: (w.x1 + ux * t, w.y1 + uy * t, z)   # noqa: E731
            self.linha(c, [quina(a, ab.peitoril), quina(b, ab.peitoril), quina(b, ab.peitoril + ab.altura),
                           quina(a, ab.peitoril + ab.altura), quina(a, ab.peitoril)])
        for d in P.eletrodutos:
            c.setStrokeColor(COR[d.circuito])
            c.setLineWidth(0.9)
            if d.tipo == "alimentador":
                c.setDash(4, 2)
            self.linha(c, ed.pontos(P, d))
            c.setDash()
        rotulos = {"luz_teto": "L", "interruptor": "S", "tomada": "T", "tomada_media": "TM", "tomada_alta": "TA",
                   "quadro": "QD-1", "medidor": "MED", "padrao_entrada": "ENTRADA", "haste_terra": "HASTE",
                   "bep": "BEP", "dps": "DPS"}
        for e in P.elementos:
            pos = (e.x, e.y, ed.z_do_ponto(P, e) - (0.25 if e.tipo == "quadro" else 0.0))
            x, y = self.xy(pos)
            circ = e.params.get("circuito", "")
            c.setFillColor(COR.get(circ, COR[""]))
            if e.tipo == "quadro":
                c.rect(x - 3, y - 6, 6, 12, stroke=0, fill=1)
            else:
                c.circle(x, y, 1.7, stroke=0, fill=1)
            c.setFont("Arial", 5.4)
            c.setFillColor(colors.black)
            texto = (f"{rotulos.get(e.tipo, e.tipo)}{' ' + circ if circ else ''} "
                     f"h={n(float(e.params.get('altura', 0)))}")
            # rótulos que se sobrepõem no canto do quadro vão para a esquerda ou para baixo
            if e.tipo in ("medidor", "dps", "haste_terra", "padrao_entrada"):
                c.drawRightString(x - 4, y + 1.5, texto)
            elif e.tipo == "quadro":
                c.drawString(x + 5, y - 8, texto)
            else:
                c.drawString(x + 3, y + 1.5, texto)
        for s in (("Sala", 1.575), ("Quarto", 4.725), ("Cozinha", 7.875)):
            c.setFont("Arial-N", 8)
            c.setFillColor(colors.HexColor("#374151"))
            c.drawCentredString(*self.xy((s[1] - 0.45, 2.05, 0.0)), s[0])


# --------------------------------------------------------------- PDF
estilos = getSampleStyleSheet()
H = ParagraphStyle("h", parent=estilos["Heading2"], fontName="Arial-N", fontSize=12, spaceAfter=5)
T = ParagraphStyle("t", parent=estilos["BodyText"], fontName="Arial", fontSize=8.2, leading=10.6)
CEL = ParagraphStyle("c", parent=T, fontSize=7, leading=8.4)


def tabela(linhas, larguras, destaque=None):
    corpo = [[Paragraph(str(x), CEL) for x in linha] for linha in linhas]
    t = Table(corpo, colWidths=[w * mm for w in larguras], repeatRows=1)
    estilo = [("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#9ca3af")),
              ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e5e7eb")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]
    t.setStyle(TableStyle(estilo))
    return t


def moldura(c, doc):
    c.saveState()
    w, h = landscape(A4)
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.8)
    c.rect(8 * mm, 8 * mm, w - 16 * mm, h - 16 * mm)
    c.line(8 * mm, 20 * mm, w - 8 * mm, 20 * mm)
    c.setFont("Arial-N", 8)
    c.drawString(11 * mm, 15.2 * mm, "PROJETO DE TESTE — Casa com 3 ambientes de 9,00 m² — instalação elétrica")
    c.setFont("Arial", 7)
    c.drawString(11 * mm, 11 * mm, "EletricaBIM 0.2.0a4 (prévia) + script de documentação à parte · 27/11/2026 · "
                                   "Responsável técnico: __________________  ART: ______________")
    c.setFillColor(colors.HexColor("#b91c1c"))
    c.setFont("Arial-N", 8)
    c.drawRightString(w - 11 * mm, 15.2 * mm, "NÃO USAR PARA OBRA NEM APROVAÇÃO")
    c.setFillColor(colors.black)
    c.drawRightString(w - 11 * mm, 11 * mm, f"folha {doc.page}")
    c.restoreState()


def pdf():
    destino = AQUI / "caderno-casa-3-ambientes.pdf"
    doc = BaseDocTemplate(str(destino), pagesize=landscape(A4), title="Projeto de teste - casa com 3 ambientes")
    w, h = landscape(A4)
    quadro = Frame(11 * mm, 22 * mm, w - 22 * mm, h - 32 * mm, id="q", leftPadding=0, rightPadding=0,
                   topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="p", frames=[quadro], onPage=moldura)])
    legenda = [["Cor", "Circuito", "Uso"]] + [[f'<font color="{COR[k].hexval().replace("0x", "#")}">■■■</font>', k,
                                              USO[k]] for k in CIRC]
    legenda.append(["- - -", "Alimentador", "entrada, medidor e quadro (sem cálculo)"])
    historia = [Paragraph("Folha 1 — Planta baixa com a instalação (escala 1:50, imprimir em A4 sem ajuste)", H),
                Planta(), Spacer(1, 4 * mm), tabela(legenda, [14, 24, 80]), Spacer(1, 3 * mm),
                Paragraph("Número sobre a curva = trecho na tabela de eletrodutos (folha 4), com os condutores. "
                          "Linha pontilhada = trecho pela parede. Alturas das caixas no isométrico.", T), PageBreak(),
                Paragraph("Folha 2 — Isométrico da instalação (paredes em arame; sem escala para medição)", H),
                Isometrico(), Spacer(1, 3 * mm),
                Paragraph("L = ponto de luz · S = interruptor · T = tomada baixa · TM = tomada média · TA = tomada "
                          "alta · h = altura da caixa em metros. O trecho de entrada aparece como o programa o "
                          "calcula, subindo à cota da laje; o ramal real (aéreo ou subterrâneo) deve seguir o padrão "
                          "da concessionária.", T), PageBreak(),
                Paragraph("Folha 3 — Quadro de cargas e memória de cálculo", H),
                tabela(t_cargas(), [11, 36, 12, 10, 13, 10, 15, 12, 12, 17, 12, 15, 12, 30, 15]), Spacer(1, 4 * mm),
                tabela(t_quadro(), [70, 90]), Spacer(1, 4 * mm), tabela(t_memoria(), [14, 70, 18, 50, 32]),
                Spacer(1, 3 * mm),
                Paragraph(f"Premissas: cobre, {CFG.isolacao}, método {CFG.metodo}, {CFG.temperatura:g} °C, "
                          f"{CFG.agrupados} circuitos agrupados, fator de potência {n(CFG.fp)}, queda máxima no "
                          f"terminal {n(CFG.dv_terminal, 1)} %. <b>Tabelas de ampacidade e correção são de "
                          "REFERÊNCIA (plugin Elétrica), não conferidas com a NBR 5410.</b> Conferi à parte: Ib, "
                          "corrente por fase e o comprimento de todos os eletrodutos (refeito do arquivo, diferença "
                          f"máxima {n(DIF * 1000)} mm). Iz, queda de tensão, disjuntor e DR vêm do programa.", T),
                PageBreak(),
                Paragraph("Folha 4 — Eletrodutos por trecho, condutores e ocupação (limite de referência: 40 %)", H),
                tabela(t_eletrodutos(), [13, 11, 52, 52, 17, 17, 13, 45, 20]), Spacer(1, 2 * mm),
                Paragraph("F = fase, N = neutro, T = terra (PE), R = retorno.", T), PageBreak(),
                Paragraph("Folha 5 — Lista de materiais", H),
                tabela(t_materiais(), [28, 140, 15, 12, 72]), Spacer(1, 3 * mm),
                Paragraph("Não estão na lista: conectores, fita, anilhas, abraçadeiras, arruelas e buchas, "
                          "alvenaria e mão de obra.", T), PageBreak(),
                Paragraph("Folha 6 — Relação de cabos (totais do programa)", H),
                tabela(t_cabos(), [30, 25, 70, 30, 40]), Spacer(1, 5 * mm),
                Paragraph("Todos os avisos emitidos pelo programa", H)]
    historia.append(tabela([["Gravidade", "Local", "Aviso"]] + [[a.gravidade, a.local, a.texto] for a in R.avisos],
                           [20, 22, 220]))
    historia += [PageBreak(), Paragraph("Folha 7 — Resultado do teste e pendências antes de qualquer obra", H)]
    caixas = [a for a in R.avisos if a.codigo == "caixa-cheia"]
    pontos = [
        f"<b>Testes do programa:</b> {sum(r.valido for r in CIRC.values())} de {len(CIRC)} circuitos atendem os "
        f"critérios verificados, todos com continuidade até o quadro; {len(tracado.cruzamentos(P, PAV.id))} "
        "cruzamentos de eletrodutos. «Atende» não significa que o projeto atende a norma inteira.",
        "<b>Caixas de teto lotadas:</b> " + " ".join(a.texto for a in caixas) + " Não é executável numa caixa "
        "octogonal comum: é preciso redistribuir as saídas, usar caixas adicionais ou compartilhar eletrodutos.",
        "<b>Entrada de energia NÃO dimensionada:</b> ramal, condutor, eletroduto e o disjuntor de 63 A do padrão são "
        f"valores iniciais do catálogo. O geral calculado do QD-1 é {QD.geral} A, sem fatores de demanda. Falta "
        "aplicar o padrão da concessionária e escolhê-la (o catálogo veio com Enel).",
        "<b>Aterramento:</b> haste e BEP estão lançados, mas o programa não traça nem calcula os cabos de aterramento.",
        "<b>DR:</b> C3 (cozinha) e C1 (há luz na cozinha) com DR. C2 e C4 sem DR: o programa o marca como "
        "recomendado; avaliar. Tipo e coordenação do DR não são verificados.",
        "<b>Curto-circuito e poder de interrupção NÃO VERIFICADOS.</b>",
        "<b>Critérios de lançamento</b> (de memória da NBR 5410, não conferidos): 1 ponto de luz e comando por "
        "ambiente, 100 VA por ambiente de 9 m²; tomadas por perímetro; cozinha com circuito próprio e três tomadas "
        "de 600 VA.",
        "<b>Falhas do programa vistas neste teste:</b> (1) Auto-circuitar misturou tomadas da cozinha com as da "
        "sala e do quarto; corrigi à mão. (2) O texto da Relação de cabos ainda diz «segmentos retos (sem curvas)», "
        "mas os comprimentos incluem as curvas. (3) A janela Salvar abre na pasta de instalação do programa. "
        "(4) Os alimentadores sobem até a laje, mesmo entre medidor e quadro de costas um para o outro, e não entram "
        "na relação de cabos. (5) O catálogo traz 15 VA por ponto de luz; ajustei para 100 VA. (6) Não há pranchas, "
        "isométrico, memorial nem lista de materiais no programa."]
    for texto in pontos:
        historia += [Paragraph("• " + texto, T), Spacer(1, 2 * mm)]
    doc.build(historia)
    return destino


def xlsx():
    wb = Workbook()
    wb.remove(wb.active)
    for nome, linhas in (("Quadro de cargas", t_cargas()), ("Resumo do quadro", t_quadro()),
                         ("Memória", t_memoria()), ("Eletrodutos", t_eletrodutos()), ("Cabos", t_cabos()),
                         ("Materiais", t_materiais()),
                         ("Avisos", [["Gravidade", "Local", "Aviso"]] + [[a.gravidade, a.local, a.texto]
                                                                         for a in R.avisos])):
        ws = wb.create_sheet(nome)

        def valor(x):
            if isinstance(x, str):
                try:
                    return float(x.replace(",", ".")) if x.replace(",", "", 1).isdigit() else x
                except ValueError:
                    return x
            return x
        for linha in linhas:
            ws.append([valor(x) for x in linha])
        for celula in ws[1]:
            celula.font = Font(bold=True)
            celula.fill = PatternFill("solid", fgColor="E5E7EB")
        for col in ws.columns:
            largura = max(len(str(c.value or "")) for c in col)
            ws.column_dimensions[col[0].column_letter].width = min(70, largura + 2)
            for c in col:
                c.alignment = Alignment(vertical="top", wrap_text=True)
        ws.freeze_panes = "A2"
    destino = AQUI / "tabelas-casa-3-ambientes.xlsx"
    wb.save(destino)
    return destino


print(pdf())
print(xlsx())
print(f"conferência: comprimento (máx. diferença) {DIF * 1000:.3f} mm; Ib e fases conferem")
print("carga total", sum(CARGA.values()), "VA | fases", {k: round(v, 2) for k, v in FASE.items()})
