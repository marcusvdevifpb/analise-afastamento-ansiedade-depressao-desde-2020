"""Etapa 8 — relatório de qualidade e validação contra o Informe de Previdência Social de jul/2025.

Gera dashboard/public/data/qualidade.json e validacao.json, e imprime no terminal:
  - meses faltantes no intervalo;
  - % de CID nulo por mês e por conjunto (mudança brusca = artefato);
  - % de ramo "Ignorado";
  - total anual do capítulo F por espécie comparado ao Informe (alerta se |dif| > 5%).

Observação: o Informe usa o SINTESE. A data de referência dele (DDB/DIB/competência) pode diferir
da competência dos microdados abertos, então diferenças pequenas são esperadas.
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
from common import ler_csv, meses, parquets_competencia, salvar_json  # noqa: E402

LIMIAR_DIF = 5.0


def main() -> None:
    arqs = parquets_competencia()
    totais = C.CLEAN / "totais_especie.parquet"
    if not arqs or not totais.exists():
        raise SystemExit("Faltam saídas de 02_harmonize.py em data/clean.")
    con = duckdb.connect()
    lista = "[" + ", ".join(f"'{p}'" for p in arqs) + "]"
    con.execute(f"CREATE VIEW b AS SELECT * FROM read_parquet({lista})")

    por_mes = {
        r[0]: r[1:]
        for r in con.execute("""
            SELECT strftime(competencia, '%Y-%m'), count(*),
                   100.0 * count(*) FILTER (WHERE cid3 IS NULL) / count(*),
                   100.0 * count(*) FILTER (WHERE ramo = 'Ignorado') / count(*),
                   100.0 * count(*) FILTER (WHERE uf IS NULL) / count(*),
                   100.0 * count(*) FILTER (WHERE idade IS NULL) / count(*),
                   any_value(fonte_conjunto)
            FROM b GROUP BY 1
        """).fetchall()
    }

    # --- qualidade.json -------------------------------------------------------
    qual, faltantes = [], []
    for comp in meses(C.PERIODO_MIN, C.PERIODO_MAX):
        if comp not in por_mes:
            faltantes.append(comp)
            qual.append({"competencia": f"{comp}-01", "total": None, "pct_cid_ignorado": None,
                         "pct_ramo_ignorado": None, "fonte_conjunto": None, "faltante": True})
            continue
        tot, cid, ramo, _uf, _idade, fonte = por_mes[comp]
        qual.append({"competencia": f"{comp}-01", "total": tot, "pct_cid_ignorado": round(cid, 2),
                     "pct_ramo_ignorado": round(ramo, 2), "fonte_conjunto": fonte, "faltante": False})
    salvar_json("qualidade.json", qual)

    print(f"\n== Meses faltantes ({len(faltantes)}) ==")
    print("  " + (", ".join(faltantes) or "nenhum"))

    print("\n== % CID nulo, ramo Ignorado, UF nula e idade inválida por conjunto ==")
    for r in con.execute("""
        SELECT fonte_conjunto, min(competencia), max(competencia), count(*),
               round(100.0 * count(*) FILTER (WHERE cid3 IS NULL) / count(*), 2),
               round(100.0 * count(*) FILTER (WHERE ramo = 'Ignorado') / count(*), 2),
               round(100.0 * count(*) FILTER (WHERE uf IS NULL) / count(*), 2),
               round(100.0 * count(*) FILTER (WHERE idade IS NULL) / count(*), 2)
        FROM b GROUP BY 1 ORDER BY 2
    """).fetchall():
        print(f"  {r[0]:<24} {r[1]}→{r[2]}  n={r[3]:>10,}  CID nulo={r[4]}%  ramo ign.={r[5]}%  UF nula={r[6]}%  idade inv.={r[7]}%")

    print("\n== Saltos bruscos no % de CID nulo (> 5 p.p. contra o mês anterior) ==")
    anterior = None
    saltos = 0
    for comp in sorted(por_mes):
        atual = por_mes[comp][1]
        if anterior is not None and abs(atual - anterior[1]) > 5:
            print(f"  {anterior[0]} {anterior[1]:.1f}% → {comp} {atual:.1f}%")
            saltos += 1
        anterior = (comp, atual)
    if not saltos:
        print("  nenhum")

    # --- validação ------------------------------------------------------------
    ref_esp: dict[tuple[int, str], int] = {}
    for r in ler_csv(C.VALIDACAO_CSV):
        if r["recorte"] == "Capitulo F":
            ref_esp[(int(r["ano"]), r["especie"])] = int(r["n"])
    pipe_esp = {
        (a, e): n
        for a, e, n in con.execute(f"""
            SELECT year(competencia), especie_cod, sum(n)::BIGINT
            FROM read_parquet('{totais}') WHERE letra_cid = 'F' AND especie_cod IN {tuple(C.ESPECIES_VALIDACAO)}
            GROUP BY ALL
        """).fetchall()
    }
    anos = sorted({a for a, _ in ref_esp})
    recortes = {"Capítulo F (31+32+91+92)": C.ESPECIES_VALIDACAO, "Capítulo F (31+91)": C.ESPECIES_ANALISE}
    val = []
    print(f"\n== Validação contra o Informe jul/2025 (alerta se |dif| > {LIMIAR_DIF}%) ==")
    for nome, esps in recortes.items():
        for a in anos:
            r_ = sum(ref_esp.get((a, e), 0) for e in esps)
            p_ = sum(pipe_esp.get((a, e), 0) for e in esps)
            meses_ano = sum(1 for c in por_mes if c.startswith(str(a)))
            dif = round((p_ / r_ - 1) * 100, 1) if r_ else None
            alerta = dif is None or abs(dif) > LIMIAR_DIF
            print(f"  {a} {nome:<26} pipeline={p_:>9,} informe={r_:>9,} dif={dif}%"
                  f"{'  ⚠ INVESTIGAR' if alerta else ''}{f'  ({meses_ano} meses)' if meses_ano < 12 else ''}")
            val.append({"ano": a, "recorte": nome, "n_pipeline": p_, "n_referencia": r_, "dif_pct": dif,
                        "meses_pipeline": meses_ano, "fonte_referencia": "Informe de Previdência Social jul/2025"})
    salvar_json("validacao.json", val)


if __name__ == "__main__":
    main()
