"""Gera JSONs FICTÍCIOS no mesmo esquema das saídas reais (README §6.5/§6.6).

Serve para desenvolver o dashboard antes de o download real terminar.
Usa apenas a biblioteca padrão e é determinístico (semente fixa).

Calibração (só para dar escala realista aos gráficos):
- 2021–2025: totais anuais (espécies 31+91) próximos aos do Informe de Previdência
  Social de jul/2025, que traz F41, F32, F33, capítulo F, capítulo M e total.
- 2013–2020: valores INVENTADOS, com tendência suave.
- Lacuna real reproduzida: dez/2018 a fev/2019 não existem.
Nada aqui deve ser lido como resultado.
"""
from __future__ import annotations

import csv
import json
import math
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402

rng = random.Random(20261204)

ANOS = list(range(2013, 2026))
FALTANTES = {"2018-12", "2019-01", "2019-02"}


def meses():
    for a in ANOS:
        for m in range(1, 13):
            yield f"{a}-{m:02d}"


MESES = list(meses())

# Totais anuais (31+91) por grupo em MILHARES (12 meses "cheios").
# 2021–2025 ≈ Informe jul/2025 descontadas as espécies 32/92 (~2–3% no cap. F).
ALVO = {
    #      2013  14   15   16   17   18   19   20   21   22   23    24    25
    "Ansiedade":       [24, 25, 26, 27, 28, 30, 32, 31, 46, 53, 79, 140, 165],
    "Depressão":       [46, 47, 48, 49, 50, 52, 55, 50, 68, 73, 100, 165, 187],
    "Outros F":        [60, 60, 61, 62, 62, 63, 65, 58, 70, 78, 104, 165, 196],
    "Musculoesq. (M)": [380, 385, 390, 390, 395, 398, 400, 320, 340, 390, 545, 885, 1070],
    "Lesões (S/T)":    [610, 605, 600, 600, 598, 596, 595, 520, 560, 590, 660, 760, 820],
}
TOTAL = [2250, 2230, 2150, 2180, 2200, 2210, 2230, 1900, 2060, 2150, 2690, 3680, 4300]
PCT_CID_IGN = [.03, .03, .03, .03, .03, .03, .03, .16, .06, .035, .03, .03, .03]
PCT_91 = {"Ansiedade": .03, "Depressão": .03, "Outros F": .04, "Musculoesq. (M)": .06,
          "Lesões (S/T)": .18, "CID ignorado": .05, "Outras causas": .04}
SAZONAL = [0.88, 0.95, 1.06, 1.02, 1.04, 1.01, 1.03, 1.06, 1.02, 1.03, 0.98, 0.92]


def anuais_por_grupo() -> dict[str, list[float]]:
    g = {k: [v * 1000 for v in vals] for k, vals in ALVO.items()}
    g["CID ignorado"] = [TOTAL[i] * 1000 * PCT_CID_IGN[i] for i in range(len(ANOS))]
    soma = [sum(g[k][i] for k in g) for i in range(len(ANOS))]
    g["Outras causas"] = [TOTAL[i] * 1000 - soma[i] for i in range(len(ANOS))]
    return g


def serie_mensal_bruta() -> dict[tuple[str, str], int]:
    """(competencia, grupo) -> n (31+91), sem supressão; meses faltantes ausentes."""
    out = {}
    anual = anuais_por_grupo()
    for grupo, vals in anual.items():
        medias = [v / 12 for v in vals]
        for idx, comp in enumerate(MESES):
            if comp in FALTANTES:
                continue
            ano_i, mes = divmod(idx, 12)
            # interpolação geométrica entre médias anuais centradas no meio do ano
            pos = ano_i + (mes + 0.5) / 12 - 0.5
            i0 = max(0, min(len(ANOS) - 2, math.floor(pos)))
            f = min(1.0, max(0.0, pos - i0))
            base = medias[i0] ** (1 - f) * medias[i0 + 1] ** f
            # 2020: queda abril–maio (atendimento presencial suspenso)
            choque = 0.7 if comp in ("2020-04", "2020-05") else 1.0
            # CID ignorado concentrado em abr–dez/2020 (antecipação com atestado)
            if grupo == "CID ignorado" and "2020-04" <= comp <= "2020-12":
                choque *= 1.8
            ruido = rng.gauss(1, 0.03)
            out[(comp, grupo)] = max(0, round(base * SAZONAL[mes] * choque * ruido))
    return out


def suprimir(n):
    if n is None:
        return None
    return None if 0 < n < C.SUPRESSAO_MIN_N else int(n)


def salvar(nome: str, obj) -> None:
    C.OUT.mkdir(parents=True, exist_ok=True)
    with open(C.OUT / nome, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"  {nome}")


def ler_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------------------
# OLS mínimo (biblioteca padrão) para o ITS sintético
# ---------------------------------------------------------------------------
def ols(X: list[list[float]], y: list[float]):
    k = len(X[0])
    XtX = [[sum(r[i] * r[j] for r in X) for j in range(k)] for i in range(k)]
    Xty = [sum(r[i] * yy for r, yy in zip(X, y)) for i in range(k)]
    # Gauss-Jordan para inverter XtX
    A = [row[:] + [1.0 if i == j else 0.0 for j in range(k)] for i, row in enumerate(XtX)]
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(A[r][c]))
        A[c], A[p] = A[p], A[c]
        piv = A[c][c]
        A[c] = [v / piv for v in A[c]]
        for r in range(k):
            if r != c:
                fct = A[r][c]
                A[r] = [a - fct * b for a, b in zip(A[r], A[c])]
    inv = [row[k:] for row in A]
    beta = [sum(inv[i][j] * Xty[j] for j in range(k)) for i in range(k)]
    res = [yy - sum(b * v for b, v in zip(beta, r)) for r, yy in zip(X, y)]
    s2 = sum(e * e for e in res) / (len(y) - k)
    se = [math.sqrt(max(inv[i][i] * s2, 0)) for i in range(k)]
    return beta, se


def main() -> None:
    print("Gerando dados SINTÉTICOS em", C.OUT)
    bruta = serie_mensal_bruta()
    grupos = C.GRUPOS
    disp = [m for m in MESES if m not in FALTANTES]

    # --- serie_mensal.json -------------------------------------------------
    serie = []
    for comp in disp:
        for g in grupos:
            n = bruta[(comp, g)]
            n91 = round(n * PCT_91[g] * rng.gauss(1, 0.08))
            for esp, val in (("31", n - n91), ("91", n91)):
                serie.append({"competencia": f"{comp}-01", "grupo": g, "especie": esp,
                              "n": suprimir(val)})
    salvar("serie_mensal.json", serie)

    total_mes = {c: sum(bruta[(c, g)] for g in grupos) for c in disp}
    anual = defaultdict(int)
    meses_ano = defaultdict(int)
    for c in disp:
        meses_ano[int(c[:4])] += 1
        for g in grupos:
            anual[(int(c[:4]), g)] += bruta[(c, g)]

    # --- perfil_sexo_idade.json -------------------------------------------
    sexo_fem = {"Ansiedade": .66, "Depressão": .68, "Outros F": .52, "Musculoesq. (M)": .50,
                "Lesões (S/T)": .30, "CID ignorado": .48, "Outras causas": .47}
    idade_pre = [.14, .27, .27, .20, .12]
    idade_pos_f = [.20, .31, .26, .15, .08]  # rejuvenescimento fictício nos grupos F
    perfil = []
    for ano in ANOS:
        for g in grupos:
            tot = anual[(ano, g)]
            fem = sexo_fem[g] + (0.03 if ano >= 2021 and g in C.GRUPOS_F else 0)
            sx = {"Feminino": fem * 0.998, "Masculino": (1 - fem) * 0.998, "Ignorado": 0.002}
            t = min(1, max(0, (ano - 2019) / 5)) if g in C.GRUPOS_F else 0
            fx = [a * (1 - t) + b * t for a, b in zip(idade_pre, idade_pos_f)]
            for s, ps in sx.items():
                for faixa, pf in zip(C.FAIXAS_IDADE, fx):
                    n = round(tot * ps * pf * rng.gauss(1, 0.02))
                    perfil.append({"ano": ano, "grupo": g, "sexo": s, "faixa_idade": faixa,
                                   "n": suprimir(n)})
    salvar("perfil_sexo_idade.json", perfil)

    # --- perfil_ramo.json --------------------------------------------------
    # Categorias ilustrativas; as reais saem do campo "ramo de atividade" da fonte.
    ramos = {"Comerciário": .30, "Industriário": .22, "Rural": .07, "Transportes e Carga": .05,
             "Servidor Público": .03, "Autônomo": .08, "Empregado Doméstico": .03,
             "Ignorado": .22}
    ramo_f_pos = {"Comerciário": 1.25, "Servidor Público": 1.4, "Rural": 0.7}
    ramo_out = []
    pct_ramo_ign = {}
    for ano in ANOS:
        for g in grupos:
            tot = anual[(ano, g)]
            pesos = dict(ramos)
            if g in C.GRUPOS_F and ano >= 2021:
                for r, f in ramo_f_pos.items():
                    pesos[r] *= f
            s = sum(pesos.values())
            for r, p in pesos.items():
                n = round(tot * p / s * rng.gauss(1, 0.03))
                ramo_out.append({"ano": ano, "grupo": g, "ramo": r, "n": suprimir(n)})
        pct_ramo_ign[ano] = ramos["Ignorado"] * (1.3 if ano == 2020 else 1)
    salvar("perfil_ramo.json", ramo_out)

    # --- uf.json -------------------------------------------------------------
    ufs = ler_csv(C.UF_REGIAO_CSV)
    # População aproximada (milhões, Censo 2022) só para gerar denominadores fictícios.
    pop = {"SP": 44.4, "MG": 20.5, "RJ": 16.1, "BA": 14.1, "PR": 11.4, "RS": 10.9, "PE": 9.1,
           "CE": 8.8, "PA": 8.1, "SC": 7.6, "GO": 7.1, "MA": 6.8, "AM": 3.9, "ES": 3.8,
           "PB": 4.0, "MT": 3.7, "RN": 3.3, "PI": 3.3, "AL": 3.1, "DF": 2.8, "MS": 2.8,
           "SE": 2.2, "RO": 1.6, "TO": 1.5, "AC": 0.8, "AP": 0.7, "RR": 0.6}
    formal = {"Sul": .42, "Sudeste": .40, "Centro-Oeste": .36, "Norte": .24, "Nordeste": .25}
    fator_uf = {u["uf"]: rng.uniform(0.75, 1.3) for u in ufs}
    denom = {}
    for u in ufs:
        for ano in ANOS:
            denom[(ano, u["uf"])] = pop[u["uf"]] * 1e6 * formal[u["regiao"]] * (1 + 0.01 * (ano - 2019))
    peso_uf = {u["uf"]: pop[u["uf"]] * formal[u["regiao"]] * fator_uf[u["uf"]] for u in ufs}
    soma_peso = sum(peso_uf.values())
    uf_out = []
    for ano in ANOS:
        for g in grupos:
            tot = anual[(ano, g)]
            for u in ufs:
                extra = 1 + (0.25 * (ano - 2020) / 5 if g in C.GRUPOS_F and ano > 2020
                             and u["regiao"] in ("Sul", "Centro-Oeste") else 0)
                n = suprimir(round(tot * peso_uf[u["uf"]] / soma_peso * extra * rng.gauss(1, 0.04)))
                taxa = None if n is None else round(n / denom[(ano, u["uf"])] * 1e5, 2)
                uf_out.append({"ano": ano, "grupo": g, "uf": u["uf"], "regiao": u["regiao"],
                               "n": n, "taxa_100mil": taxa})
    salvar("uf.json", uf_out)

    # --- qualidade.json ------------------------------------------------------
    qual = []
    for comp in MESES:
        ano = int(comp[:4])
        fonte = ("concedidos_2012_2018" if comp <= "2018-11" else
                 "concedidos_2019_2023" if comp < "2023-06" else "concedidos_pda_2023")
        if comp in FALTANTES:
            qual.append({"competencia": f"{comp}-01", "total": None, "pct_cid_ignorado": None,
                         "pct_ramo_ignorado": None, "fonte_conjunto": None, "faltante": True})
            continue
        tot = total_mes[comp]
        qual.append({"competencia": f"{comp}-01", "total": tot,
                     "pct_cid_ignorado": round(100 * bruta[(comp, "CID ignorado")] / tot, 2),
                     "pct_ramo_ignorado": round(100 * pct_ramo_ign[ano] * rng.gauss(1, 0.03), 2),
                     "fonte_conjunto": fonte, "faltante": False})
    salvar("qualidade.json", qual)

    # --- eventos.json --------------------------------------------------------
    eventos = [{"data": f"{e['data']}-01", "evento": e["evento"],
                "efeito_esperado": e["efeito_esperado"], "confirmado": e["confirmado"] == "sim"}
               for e in ler_csv(C.EVENTOS_CSV)]
    salvar("eventos.json", eventos)

    # --- indices.json --------------------------------------------------------
    b0, b1 = C.BASE_INDICE
    base = {g: sum(bruta[(c, g)] for c in disp if b0 <= c <= b1) for g in grupos}
    indices = []
    for ano in ANOS:
        for g in grupos:
            k = meses_ano[ano]
            anualizado = anual[(ano, g)] * 12 / k
            indices.append({"frequencia": "anual", "periodo": str(ano), "grupo": g,
                            "indice": round(100 * anualizado / base[g], 1), "meses": k})
    for i, comp in enumerate(MESES):
        if i < 11:
            continue
        janela = MESES[i - 11:i + 1]
        completo = not any(c in FALTANTES for c in janela)
        for g in grupos:
            v = (round(100 * sum(bruta[(c, g)] for c in janela) / base[g], 1)
                 if completo else None)
            indices.append({"frequencia": "mensal_mm12", "periodo": f"{comp}-01", "grupo": g,
                            "indice": v, "meses": 12})
    salvar("indices.json", indices)

    # --- participacao.json ---------------------------------------------------
    part = []
    for comp in disp:
        t = total_mes[comp]
        f_tot = sum(bruta[(comp, g)] for g in C.GRUPOS_F)
        for nome, v in (("Ansiedade", bruta[(comp, "Ansiedade")]),
                        ("Depressão", bruta[(comp, "Depressão")]), ("Capítulo F", f_tot)):
            part.append({"competencia": f"{comp}-01", "grupo": nome, "pct": round(100 * v / t, 3)})
    salvar("participacao.json", part)

    # --- its.json ------------------------------------------------------------
    t_p = MESES.index(C.ITS_INTERVENCOES["pandemia"])
    t_a = MESES.index(C.ITS_INTERVENCOES["atestmed"])

    def desenho(t: int, zerar: set[str]) -> list[float]:
        m = t % 12
        dp = 0.0 if "pandemia" in zerar else float(t >= t_p)
        da = 0.0 if "atestmed" in zerar else float(t >= t_a)
        return [1.0, t, dp, (t - t_p) * dp, da, (t - t_a) * da,
                math.sin(2 * math.pi * m / 12), math.cos(2 * math.pi * m / 12),
                math.sin(4 * math.pi * m / 12), math.cos(4 * math.pi * m / 12)]

    termos = [("intercepto", "Intercepto"), ("tendencia", "Tendência pré (por mês)"),
              ("nivel_pandemia", "Mudança de nível — pandemia"),
              ("inclinacao_pandemia", "Mudança de tendência — pandemia"),
              ("nivel_atestmed", "Mudança de nível — Atestmed"),
              ("inclinacao_atestmed", "Mudança de tendência — Atestmed")]

    def serie_modelo(nome: str):
        if nome == "razao":
            return {c: math.log(sum(bruta[(c, g)] for g in C.ITS_NUMERADOR) /
                                sum(bruta[(c, g)] for g in C.ITS_DENOMINADOR)) for c in disp}
        return {c: float(bruta[(c, nome)]) for c in disp}

    modelos = []
    specs = [("Ansiedade", "Ansiedade (F41)", "nivel"), ("Depressão", "Depressão (F32/F33)", "nivel"),
             ("Musculoesq. (M)", "Musculoesq. (M) — controle", "nivel"),
             ("Lesões (S/T)", "Lesões (S/T) — controle", "nivel"),
             ("razao", "log(F41+F32/F33 ÷ M+S/T)", "log_razao")]
    for nome, rotulo, escala in specs:
        y_map = serie_modelo(nome)
        ts = [MESES.index(c) for c in disp]
        X = [desenho(t, set()) for t in ts]
        y = [y_map[c] for c in disp]
        beta, se = ols(X, y)
        coef = [{"termo": tk, "rotulo": tr, "estimativa": round(beta[i], 4),
                 "ic95_inf": round(beta[i] - 1.96 * se[i], 4),
                 "ic95_sup": round(beta[i] + 1.96 * se[i], 4)} for i, (tk, tr) in enumerate(termos)]
        pts = []
        for t, c in enumerate(MESES):
            pred = lambda z: sum(b * v for b, v in zip(beta, desenho(t, z)))  # noqa: E731
            pts.append({"competencia": f"{c}-01",
                        "observado": round(y_map[c], 4) if c in y_map else None,
                        "ajustado": round(pred(set()), 4),
                        "contrafactual": round(pred({"pandemia", "atestmed"}), 4) if t >= t_p else None,
                        "contrafactual_atestmed": round(pred({"atestmed"}), 4) if t >= t_a else None})
        modelos.append({"id": nome, "rotulo": rotulo, "escala": escala, "coeficientes": coef,
                        "pontos": pts})
    salvar("its.json", {"intervencoes": C.ITS_INTERVENCOES,
                        "metodo": "SINTÉTICO: OLS com sazonalidade de Fourier e erros não-HAC",
                        "modelos": modelos})

    # --- stl.json (aproximação: MM 2x12 + média sazonal) --------------------
    stl = []
    for g in grupos:
        obs = [bruta.get((c, g)) for c in MESES]
        tend = [None] * len(MESES)
        for i in range(6, len(MESES) - 6):
            jan = obs[i - 6:i + 7]
            if None in jan:
                continue
            tend[i] = (0.5 * jan[0] + sum(jan[1:12]) + 0.5 * jan[12]) / 12
        por_mes = defaultdict(list)
        for i, (o, tr) in enumerate(zip(obs, tend)):
            if o is not None and tr is not None:
                por_mes[i % 12].append(o - tr)
        saz = {m: sum(v) / len(v) for m, v in por_mes.items()}
        media = sum(saz.values()) / 12
        for i, c in enumerate(MESES):
            s = saz[i % 12] - media
            o, tr = obs[i], tend[i]
            stl.append({"competencia": f"{c}-01", "grupo": g, "observado": o,
                        "tendencia": None if tr is None else round(tr, 1),
                        "sazonal": round(s, 1),
                        "residuo": None if (o is None or tr is None) else round(o - tr - s, 1)})
    salvar("stl.json", stl)

    # --- perfil_variacao.json ------------------------------------------------
    pre = range(int(C.PERIODO_PRE[0][:4]), int(C.PERIODO_PRE[1][:4]) + 1)
    pos = range(int(C.PERIODO_POS[0][:4]), int(C.PERIODO_POS[1][:4]) + 1)
    m_pre = sum(meses_ano[a] for a in pre)
    m_pos = sum(meses_ano[a] for a in pos)

    def variacao(dim, chave_fn, linhas, extra_fn=lambda k: {}, taxa_fn=None):
        acc = defaultdict(lambda: [0, 0, False])
        for r in linhas:
            k = (chave_fn(r), r["grupo"])
            per = 0 if r["ano"] in pre else 1 if r["ano"] in pos else None
            if per is None:
                continue
            if r["n"] is None:
                acc[k][2] = True
            else:
                acc[k][per] += r["n"]
        out = []
        for (cat, g), (npre, npos, sup) in acc.items():
            a_pre = npre * 12 / m_pre
            a_pos = npos * 12 / m_pos
            ok = not sup and min(npre, npos, round(a_pre), round(a_pos)) >= C.SUPRESSAO_MIN_N
            rec = {"dimensao": dim, "categoria": cat, "grupo": g,
                   "n_pre": round(a_pre) if ok else None, "n_pos": round(a_pos) if ok else None,
                   "var_pct": round(100 * (a_pos / a_pre - 1), 1) if ok and a_pre else None,
                   "taxa_pre": None, "taxa_pos": None, **extra_fn(cat)}
            if taxa_fn and ok:
                rec["taxa_pre"], rec["taxa_pos"] = taxa_fn(cat, a_pre, a_pos)
            out.append(rec)
        return out

    regiao = {u["uf"]: u["regiao"] for u in ufs}

    def taxa_uf(uf, a_pre, a_pos):
        d_pre = sum(denom[(a, uf)] for a in pre) / len(pre)
        d_pos = sum(denom[(a, uf)] for a in pos) / len(pos)
        return round(a_pre / d_pre * 1e5, 2), round(a_pos / d_pos * 1e5, 2)

    pv = (variacao("sexo_idade", lambda r: f"{r['sexo']} · {r['faixa_idade']}", perfil,
                   lambda k: {"sexo": k.split(" · ")[0], "faixa_idade": k.split(" · ")[1]})
          + variacao("ramo", lambda r: r["ramo"], ramo_out)
          + variacao("uf", lambda r: r["uf"], uf_out, lambda k: {"regiao": regiao[k]}, taxa_uf))
    salvar("perfil_variacao.json", pv)

    # --- validacao.json (cap. F, espécies 31+91, contra o Informe) ----------
    ref = defaultdict(int)
    for r in ler_csv(C.VALIDACAO_CSV):
        if r["recorte"] == "Capitulo F" and r["especie"] in C.ESPECIES_ANALISE:
            ref[int(r["ano"])] += int(r["n"])
    val = []
    for ano in sorted(ref):
        n = sum(anual[(ano, g)] for g in C.GRUPOS_F)
        val.append({"ano": ano, "recorte": "Capítulo F (31+91)", "n_pipeline": n,
                    "n_referencia": ref[ano], "dif_pct": round(100 * (n / ref[ano] - 1), 1),
                    "fonte_referencia": "Informe de Previdência Social jul/2025"})
    salvar("validacao.json", val)

    # --- meta.json -----------------------------------------------------------
    salvar("meta.json", {
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "periodo_min": f"{C.PERIODO_MIN}-01", "periodo_max": f"{C.PERIODO_MAX}-01",
        "versao_pipeline": C.VERSAO_PIPELINE,
        "regra_supressao": f"células com 1 ≤ n < {C.SUPRESSAO_MIN_N} publicadas como null",
        "base_indice": list(C.BASE_INDICE), "base_indice_rotulo": C.BASE_INDICE_ROTULO,
        "periodo_pre": list(C.PERIODO_PRE), "periodo_pos": list(C.PERIODO_POS),
        "grupos": C.GRUPOS, "sintetico": True,
    })
    print("Pronto. ATENÇÃO: dados fictícios (meta.sintetico = true).")


if __name__ == "__main__":
    main()
