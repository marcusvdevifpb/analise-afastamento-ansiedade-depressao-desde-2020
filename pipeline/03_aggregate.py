"""Etapa 7 — agrega data/clean/*.parquet → dashboard/public/data/*.json, com supressão n < 10.

Saídas (README §6.5): serie_mensal, perfil_sexo_idade, perfil_ramo, uf, eventos, meta.
(qualidade.json e validacao.json são gerados por 05_quality.py.)
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
from common import denominadores, ler_csv, parquets_competencia, salvar_json, suprimir  # noqa: E402


def conectar() -> duckdb.DuckDBPyConnection:
    arqs = parquets_competencia()
    if not arqs:
        raise SystemExit("Nenhum parquet em data/clean. Rode antes: python pipeline/02_harmonize.py")
    con = duckdb.connect()
    lista = "[" + ", ".join(f"'{p}'" for p in arqs) + "]"
    con.execute(f"""
        CREATE VIEW b AS
        SELECT *, year(competencia) AS ano, {C.GRUPO_SQL} AS grupo
        FROM read_parquet({lista})
        WHERE competencia BETWEEN DATE '{C.PERIODO_MIN}-01' AND DATE '{C.PERIODO_MAX}-01'
    """)
    return con


def grupos_values() -> str:
    """"('Ansiedade', 0), ('Depressão', 1), ..." para uma cláusula VALUES."""
    return ", ".join(f"('{g}', {i})" for i, g in enumerate(C.GRUPOS))


def serie_mensal(con) -> list[dict]:
    # Grade completa (competência existente × grupo × espécie): zero verdadeiro aparece como 0.
    linhas = con.execute(f"""
        WITH comps AS (SELECT DISTINCT competencia FROM b),
             g AS (SELECT * FROM (VALUES {grupos_values()}) t(grupo, ordem)),
             e AS (SELECT unnest({list(C.ESPECIES_ANALISE)}) AS especie),
             cont AS (SELECT competencia, grupo, especie_cod AS especie, count(*) AS n FROM b GROUP BY ALL)
        SELECT strftime(c.competencia, '%Y-%m-%d') AS competencia, g.grupo, e.especie, COALESCE(cont.n, 0) AS n
        FROM comps c CROSS JOIN g CROSS JOIN e
        LEFT JOIN cont ON cont.competencia = c.competencia AND cont.grupo = g.grupo AND cont.especie = e.especie
        ORDER BY c.competencia, g.ordem, e.especie
    """).fetchall()
    return [{"competencia": c, "grupo": g, "especie": e, "n": suprimir(n)} for c, g, e, n in linhas]


def perfil_sexo_idade(con) -> list[dict]:
    linhas = con.execute("""
        SELECT ano, grupo, sexo, COALESCE(faixa_idade, 'Ignorada') AS faixa_idade, count(*) AS n
        FROM b GROUP BY ALL ORDER BY ALL
    """).fetchall()
    return [{"ano": a, "grupo": g, "sexo": s, "faixa_idade": f, "n": suprimir(n)} for a, g, s, f, n in linhas]


def perfil_ramo(con) -> list[dict]:
    linhas = con.execute("SELECT ano, grupo, ramo, count(*) AS n FROM b GROUP BY ALL ORDER BY ALL").fetchall()
    return [{"ano": a, "grupo": g, "ramo": r, "n": suprimir(n)} for a, g, r, n in linhas]


def por_uf(con) -> list[dict]:
    den = denominadores()
    if not den:
        print("  ⚠ data/reference/denominadores.csv vazio: taxa_100mil = null")
    linhas = con.execute("""
        SELECT ano, grupo, uf, any_value(regiao) AS regiao, count(*) AS n
        FROM b WHERE uf IS NOT NULL GROUP BY ano, grupo, uf ORDER BY ALL
    """).fetchall()
    out, sem_den = [], set()
    for a, g, uf, reg, n in linhas:
        ns = suprimir(n)
        d = den.get((a, uf))
        if d is None:
            sem_den.add(a)
        taxa = round(ns / d * 1e5, 2) if (ns is not None and d) else None
        out.append({"ano": a, "grupo": g, "uf": uf, "regiao": reg, "n": ns, "taxa_100mil": taxa})
    if den and sem_den:
        print(f"  ⚠ anos sem denominador para alguma UF: {sorted(sem_den)}")
    return out


def main() -> None:
    print("Agregando para", C.OUT.relative_to(C.ROOT))
    con = conectar()
    salvar_json("serie_mensal.json", serie_mensal(con))
    salvar_json("perfil_sexo_idade.json", perfil_sexo_idade(con))
    salvar_json("perfil_ramo.json", perfil_ramo(con))
    salvar_json("uf.json", por_uf(con))
    eventos = [{"data": f"{e['data']}-01", "evento": e["evento"], "efeito_esperado": e["efeito_esperado"],
                "confirmado": e.get("confirmado", "").strip().lower() == "sim"}
               for e in ler_csv(C.EVENTOS_CSV)]
    salvar_json("eventos.json", eventos)
    pmin, pmax = con.execute("SELECT min(competencia), max(competencia) FROM b").fetchone()
    salvar_json("meta.json", {
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "periodo_min": str(pmin), "periodo_max": str(pmax),
        "versao_pipeline": C.VERSAO_PIPELINE,
        "regra_supressao": f"células com 1 ≤ n < {C.SUPRESSAO_MIN_N} publicadas como null",
        "base_indice": list(C.BASE_INDICE), "base_indice_rotulo": C.BASE_INDICE_ROTULO,
        "periodo_pre": list(C.PERIODO_PRE), "periodo_pos": list(C.PERIODO_POS),
        "grupos": C.GRUPOS, "sintetico": False,
    })


if __name__ == "__main__":
    main()
