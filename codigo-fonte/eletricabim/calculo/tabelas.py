# SPDX-License-Identifier: GPL-3.0-or-later
"""Tabelas de cálculo lidas de arquivo, com origem e situação ("referência" ou "conferida")."""
from __future__ import annotations

import json
import math
from pathlib import Path

ARQUIVO = Path(__file__).resolve().parent.parent / "dados" / "tabelas.json"


class Tabelas:
    def __init__(self, d: dict):
        self.origem, self.edicao, self.situacao = d["origem"], d["edicao"], d["situacao"]
        self.secoes = d["secoes"]
        self.disjuntores = d["disjuntores"]
        self.dr_correntes = d["dr_correntes"]
        self._iz = d["ampacidade"]
        self._ft = d["fator_temperatura"]
        self._fa = d["fator_agrupamento"]
        self._r20 = d["resistencia_20c_ohm_km"]
        self.x_km = d["reatancia_ohm_km"]

    def serie(self, valores, minimo):
        """Menor valor da série maior ou igual a ``minimo``; None se a série não alcança."""
        return next((v for v in valores if v >= minimo - 1e-9), None)

    def disjuntor(self, corrente):
        return self.serie(self.disjuntores, corrente)

    def dr(self, corrente):
        return self.serie(self.dr_correntes, corrente)

    def ampacidade(self, metodo, isolacao, carregados, secao) -> float:
        chave = f"{metodo}|{isolacao}|{3 if carregados >= 3 else 2}"
        return float(self._iz[chave][self.secoes.index(secao)])

    def fator_temperatura(self, temp, isolacao) -> float:
        tab = self._ft[isolacao]
        if not tab[0][0] <= temp <= tab[-1][0]:
            raise ValueError(f"temperatura {temp} °C fora da tabela ({tab[0][0]} a {tab[-1][0]} °C)")
        for (t0, f0), (t1, f1) in zip(tab, tab[1:]):
            if t0 <= temp <= t1:
                return f0 + (f1 - f0) * (temp - t0) / (t1 - t0)
        return tab[-1][1]

    def fator_agrupamento(self, n) -> float:
        n = max(int(n), 1)
        return next((f for limite, f in self._fa if n <= limite), self._fa[-1][1])

    def secao_pe(self, fase) -> float:
        """Regra do condutor de proteção; metade não comercial sobe para a seção seguinte."""
        if fase <= 16:
            return fase
        if fase <= 35:
            return 16
        return self.serie(self.secoes, fase / 2)

    def queda_percentual(self, corrente, comprimento_m, secao, trifasico, tensao, fp, isolacao) -> float:
        k = math.sqrt(3) if trifasico else 2.0
        temp = 70 if isolacao == "PVC" else 90
        r = self._r20[self.secoes.index(secao)] * (1 + 0.00393 * (temp - 20))
        z = r * fp + self.x_km * math.sqrt(max(1 - fp * fp, 0.0))
        return k * corrente * (comprimento_m / 1000.0) * z / tensao * 100.0


TABELAS = Tabelas(json.loads(ARQUIVO.read_text(encoding="utf-8")))
