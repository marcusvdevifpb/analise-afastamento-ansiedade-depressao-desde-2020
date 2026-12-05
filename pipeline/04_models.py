"""Etapa 9 — índices, participação, ITS, STL e variação pré/pós → JSON (README §6.6).

Lê os parquets harmonizados (contagens sem supressão) e publica apenas derivados.
Contagens publicadas (observado, n_pre, n_pos) passam pela mesma supressão n < 10.
Todos os modelos são exploratórios: não estabelecem causalidade.
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.seasonal import STL

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
from common import denominadores, meses, parquets_competencia, salvar_json, suprimir  # noqa: E402

TODOS_MESES = meses(C.PERIODO_MIN, C.PERIODO_MAX)


def carregar(con) -> pd.DataFrame:
    """Matriz competência (AAAA-MM, todos os meses do intervalo) × grupo, espécies 31+91. NaN = mês faltante."""
    df = con.execute("SELECT strftime(competencia, '%Y-%m') AS comp, grupo, count(*) AS n FROM b GROUP BY ALL").df()
    m = df.pivot(index="comp", columns="grupo", values="n").reindex(index=TODOS_MESES, columns=C.GRUPOS)
    presentes = set(df["comp"])
    # Grupo sem registro num mês presente = zero verdadeiro
    for comp in presentes:
        m.loc[comp] = m.loc[comp].fillna(0)
    return m


# ---------------------------------------------------------------------------
def indices(m: pd.DataFrame) -> list[dict]:
    b0, b1 = C.BASE_INDICE
    janela_base = m.loc[b0:b1]
    if janela_base.isna().any().any():
        print("  ⚠ base do índice tem meses faltantes; índice pode estar distorcido")
    base = janela_base.sum()
    out = []
    anos = sorted({c[:4] for c in TODOS_MESES})
    for ano in anos:
        bloco = m.loc[f"{ano}-01":f"{ano}-12"]
        k = int(bloco.notna().all(axis=1).sum())
        for g in C.GRUPOS:
            v = bloco[g].sum() * 12 / k / base[g] * 100 if k and base[g] else None
            out.append({"frequencia": "anual", "periodo": ano, "grupo": g,
                        "indice": None if v is None else round(float(v), 1), "meses": k})
    rol = m.rolling(12, min_periods=12).sum()  # NaN se a janela contém mês faltante
    for comp in TODOS_MESES[11:]:
        for g in C.GRUPOS:
            v = rol.at[comp, g]
            out.append({"frequencia": "mensal_mm12", "periodo": f"{comp}-01", "grupo": g,
                        "indice": None if pd.isna(v) or not base[g] else round(float(v / base[g] * 100), 1),
                        "meses": 12})
    return out


def participacao(m: pd.DataFrame) -> list[dict]:
    total = m.sum(axis=1, min_count=1)
    defs = {"Ansiedade": m["Ansiedade"], "Depressão": m["Depressão"], "Capítulo F": m[list(C.GRUPOS_F)].sum(axis=1, min_count=1)}
    out = []
    for comp in TODOS_MESES:
        if pd.isna(total[comp]) or total[comp] == 0:
            continue
        for nome, s in defs.items():
            out.append({"competencia": f"{comp}-01", "grupo": nome, "pct": round(float(s[comp] / total[comp] * 100), 3)})
    return out


# ---------------------------------------------------------------------------
TERMOS = [("intercepto", "Intercepto"), ("tendencia", "Tendência pré (por mês)"),
          ("nivel_pandemia", "Mudança de nível — pandemia"),
          ("inclinacao_pandemia", "Mudança de tendência — pandemia"),
          ("nivel_atestmed", "Mudança de nível — Atestmed"),
          ("inclinacao_atestmed", "Mudança de tendência — Atestmed")]


def desenho(zerar: set[str]) -> pd.DataFrame:
    t = np.arange(len(TODOS_MESES))
    tp = TODOS_MESES.index(C.ITS_INTERVENCOES["pandemia"])
    ta = TODOS_MESES.index(C.ITS_INTERVENCOES["atestmed"])
    dp = (t >= tp).astype(float) * (0 if "pandemia" in zerar else 1)
    da = (t >= ta).astype(float) * (0 if "atestmed" in zerar else 1)
    X = pd.DataFrame({"intercepto": 1.0, "tendencia": t, "nivel_pandemia": dp, "inclinacao_pandemia": (t - tp) * dp,
                      "nivel_atestmed": da, "inclinacao_atestmed": (t - ta) * da}, index=TODOS_MESES)
    mes = np.array([int(c[5:]) for c in TODOS_MESES])
    for k in range(2, 13):  # dummies de mês (janeiro = referência)
        X[f"mes_{k:02d}"] = (mes == k).astype(float)
    return X


def its(m: pd.DataFrame) -> dict:
    tp = TODOS_MESES.index(C.ITS_INTERVENCOES["pandemia"])
    ta = TODOS_MESES.index(C.ITS_INTERVENCOES["atestmed"])
    num = m[list(C.ITS_NUMERADOR)].sum(axis=1, min_count=1)
    den = m[list(C.ITS_DENOMINADOR)].sum(axis=1, min_count=1)
    specs = [("Ansiedade", "Ansiedade (F41)", "nivel", m["Ansiedade"]),
             ("Depressão", "Depressão (F32/F33)", "nivel", m["Depressão"]),
             ("Musculoesq. (M)", "Musculoesq. (M) — controle", "nivel", m["Musculoesq. (M)"]),
             ("Lesões (S/T)", "Lesões (S/T) — controle", "nivel", m["Lesões (S/T)"]),
             ("razao", "log(F41+F32/F33 ÷ M+S/T)", "log_razao", np.log(num / den.replace(0, np.nan)))]
    X = desenho(set())
    Xcf = desenho({"pandemia", "atestmed"})
    Xcfa = desenho({"atestmed"})
    modelos = []
    for id_, rotulo, escala, y in specs:
        ok = y.notna() & np.isfinite(y)
        # Erros HAC (Newey-West, 12 defasagens). Meses faltantes são omitidos: aproximação.
        fit = sm.OLS(y[ok], X[ok]).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
        ic = fit.conf_int(alpha=0.05)
        coef = [{"termo": t, "rotulo": r, "estimativa": round(float(fit.params[t]), 4),
                 "ic95_inf": round(float(ic.loc[t, 0]), 4), "ic95_sup": round(float(ic.loc[t, 1]), 4),
                 "p": round(float(fit.pvalues[t]), 4)} for t, r in TERMOS]
        aj, cf, cfa = fit.predict(X), fit.predict(Xcf), fit.predict(Xcfa)
        pts = []
        for i, comp in enumerate(TODOS_MESES):
            obs = y[comp]
            if pd.isna(obs):
                obs_pub = None
            elif escala == "nivel":
                obs_pub = suprimir(obs)
            else:
                obs_pub = round(float(obs), 4)
            pts.append({"competencia": f"{comp}-01", "observado": obs_pub, "ajustado": round(float(aj[comp]), 4),
                        "contrafactual": round(float(cf[comp]), 4) if i >= tp else None,
                        "contrafactual_atestmed": round(float(cfa[comp]), 4) if i >= ta else None})
        modelos.append({"id": id_, "rotulo": rotulo, "escala": escala, "coeficientes": coef, "pontos": pts,
                        "n_obs": int(ok.sum()), "r2": round(float(fit.rsquared), 3)})
    return {"intervencoes": C.ITS_INTERVENCOES,
            "metodo": "OLS com dummies de mês e erros HAC (Newey-West, 12 defasagens); meses faltantes omitidos",
            "modelos": modelos}


def stl(m: pd.DataFrame) -> list[dict]:
    out = []
    for g in C.GRUPOS:
        s = m[g].astype(float)
        primeiro, ultimo = s.first_valid_index(), s.last_valid_index()
        if primeiro is None:
            continue
        trecho = s.loc[primeiro:ultimo]
        faltou = trecho.isna()
        # STL exige série sem lacunas: interpola linearmente os meses faltantes (marcados como observado=null).
        preenchido = trecho.interpolate(limit_direction="both")
        idx = pd.period_range(primeiro, ultimo, freq="M")
        res = STL(pd.Series(preenchido.values, index=idx), period=C.STL_PERIODO, robust=True).fit()
        for i, comp in enumerate(trecho.index):
            out.append({"competencia": f"{comp}-01", "grupo": g,
                        "observado": None if faltou.iloc[i] else suprimir(trecho.iloc[i]),
                        "tendencia": round(float(res.trend.iloc[i]), 1),
                        "sazonal": round(float(res.seasonal.iloc[i]), 1),
                        "residuo": None if faltou.iloc[i] else round(float(res.resid.iloc[i]), 1)})
    return out


# ---------------------------------------------------------------------------
def perfil_variacao(con) -> list[dict]:
    (p0, p1), (q0, q1) = C.PERIODO_PRE, C.PERIODO_POS
    n_meses = dict(con.execute(f"""
        SELECT CASE WHEN competencia BETWEEN DATE '{p0}-01' AND DATE '{p1}-01' THEN 'pre' ELSE 'pos' END,
               count(DISTINCT competencia)
        FROM b WHERE competencia BETWEEN DATE '{p0}-01' AND DATE '{p1}-01'
                  OR competencia BETWEEN DATE '{q0}-01' AND DATE '{q1}-01'
        GROUP BY 1
    """).fetchall())
    m_pre, m_pos = n_meses.get("pre", 0), n_meses.get("pos", 0)
    if not m_pre or not m_pos:
        print("  ⚠ período pré ou pós sem dados; perfil_variacao vazio")
        return []
    den = denominadores()
    anos_pre = range(int(p0[:4]), int(p1[:4]) + 1)
    anos_pos = range(int(q0[:4]), int(q1[:4]) + 1)

    def den_medio(uf: str, anos) -> float | None:
        vals = [den[(a, uf)] for a in anos if (a, uf) in den]
        return sum(vals) / len(vals) if vals else None

    dims = {
        "sexo_idade": "sexo || ' · ' || COALESCE(faixa_idade, 'Ignorada')",
        "ramo": "ramo",
        "uf": "uf",
    }
    out = []
    for dim, expr in dims.items():
        extra = ", any_value(regiao) AS regiao" if dim == "uf" else ", NULL AS regiao"
        filtro = "AND uf IS NOT NULL" if dim == "uf" else ""
        linhas = con.execute(f"""
            SELECT {expr} AS categoria, grupo,
                   count(*) FILTER (WHERE competencia BETWEEN DATE '{p0}-01' AND DATE '{p1}-01') AS npre,
                   count(*) FILTER (WHERE competencia BETWEEN DATE '{q0}-01' AND DATE '{q1}-01') AS npos
                   {extra}
            FROM b WHERE TRUE {filtro} GROUP BY 1, 2 ORDER BY 1, 2
        """).fetchall()
        for cat, g, npre, npos, reg in linhas:
            a_pre, a_pos = npre * 12 / m_pre, npos * 12 / m_pos
            # Suprime se a soma OU a média anual publicada ficar abaixo do limiar
            # (média 5/ano × 3 anos revelaria uma contagem pequena).
            ok = min(npre, npos, round(a_pre), round(a_pos)) >= C.SUPRESSAO_MIN_N
            rec = {"dimensao": dim, "categoria": cat, "grupo": g,
                   "n_pre": round(a_pre) if ok else None, "n_pos": round(a_pos) if ok else None,
                   "var_pct": round((a_pos / a_pre - 1) * 100, 1) if ok else None,
                   "taxa_pre": None, "taxa_pos": None}
            if dim == "sexo_idade":
                rec["sexo"], rec["faixa_idade"] = cat.split(" · ")
            if dim == "uf":
                rec["regiao"] = reg
                d0, d1 = den_medio(cat, anos_pre), den_medio(cat, anos_pos)
                if ok and d0 and d1:
                    rec["taxa_pre"], rec["taxa_pos"] = round(a_pre / d0 * 1e5, 2), round(a_pos / d1 * 1e5, 2)
            out.append(rec)
    return out


def main() -> None:
    arqs = parquets_competencia()
    if not arqs:
        raise SystemExit("Nenhum parquet em data/clean. Rode antes: python pipeline/02_harmonize.py")
    con = duckdb.connect()
    lista = "[" + ", ".join(f"'{p}'" for p in arqs) + "]"
    con.execute(f"""CREATE VIEW b AS SELECT *, {C.GRUPO_SQL} AS grupo FROM read_parquet({lista})
                    WHERE competencia BETWEEN DATE '{C.PERIODO_MIN}-01' AND DATE '{C.PERIODO_MAX}-01'""")
    m = carregar(con)
    faltantes = [c for c in TODOS_MESES if m.loc[c].isna().all()]
    print(f"Modelos sobre {len(TODOS_MESES) - len(faltantes)} meses ({len(faltantes)} faltantes)")
    salvar_json("indices.json", indices(m))
    salvar_json("participacao.json", participacao(m))
    salvar_json("its.json", its(m))
    salvar_json("stl.json", stl(m))
    salvar_json("perfil_variacao.json", perfil_variacao(con))


if __name__ == "__main__":
    main()
