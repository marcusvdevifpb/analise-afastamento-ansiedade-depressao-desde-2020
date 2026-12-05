"""Etapa 6 — padroniza colunas e tipos dos arquivos brutos → data/clean/*.parquet.

Saídas:
  data/clean/AAAA-MM.parquet          espécies 31 e 91, esquema canônico (README §6.3)
  data/clean/totais_especie.parquet   contagem por competência × espécie × letra do CID (todas as espécies)
  data/clean/mapeamento_colunas.csv   coluna original usada para cada campo, por arquivo (REVISAR!)
  data/clean/arquivos_processados.csv diagnóstico por arquivo

Uso:
  python pipeline/02_harmonize.py              # processa tudo
  python pipeline/02_harmonize.py --inspecionar # só faz DESCRIBE de 1 arquivo por conjunto (etapa 5)
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
import normaliza as N  # noqa: E402

DELIMS = [";", ",", "\t", "|"]
TMP = C.CLEAN / "_tmp"
STAGING = C.CLEAN / "staging.duckdb"

# campo canônico -> função Python aplicada aos valores distintos
CATEGORICOS = {
    "competencia": N.competencia,
    "especie": N.especie,
    "cid": N.cid3,
    "sexo": N.sexo,
    "uf": N.uf,
    "mun_resid": N.uf_de_municipio,
    "ramo": N.ramo,
    "clientela": N.texto_ou_nulo,
}


# ---------------------------------------------------------------------------
# Leitura
# ---------------------------------------------------------------------------
def detectar_encoding(path: Path) -> str:
    with open(path, "rb") as fh:
        amostra = fh.read(2 << 20)
    if amostra.startswith(b"\xef\xbb\xbf"):
        return "utf-8"
    try:
        amostra.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError as e:
        # corte no meio de um caractere multibyte no fim da amostra não conta
        if e.start >= len(amostra) - 3:
            return "utf-8"
        return "latin-1"


def detectar_delim(path: Path, encoding: str) -> str:
    with open(path, encoding=encoding, errors="replace") as fh:
        cab = fh.readline()
    contagem = {d: cab.count(d) for d in DELIMS}
    return max(contagem, key=contagem.get)


def transcodificar(path: Path) -> Path:
    """Fallback: converte latin-1 → utf-8 em data/clean/_tmp (para DuckDB sem suporte a latin-1)."""
    TMP.mkdir(parents=True, exist_ok=True)
    destino = TMP / (path.stem + ".utf8.csv")
    with open(path, encoding="cp1252", errors="replace") as src, open(destino, "w", encoding="utf-8") as dst:
        while bloco := src.read(1 << 22):
            dst.write(bloco)
    return destino


def lit(s: str) -> str:
    """Literal SQL de texto."""
    return "'" + s.replace("'", "''") + "'"


def linha_cabecalho_xlsx(con, path: Path) -> int:
    """Os XLSX do INSS têm linhas de título antes do cabeçalho: acha a linha com 'Espécie'/'CID'."""
    for i in range(1, 21):
        valores = con.execute(
            f"SELECT * FROM read_xlsx({lit(str(path))}, range='A{i}:BZ{i}', header=false, all_varchar=true)"
        ).fetchone() or ()
        normalizados = {N.norm_texto(v) for v in valores if v}
        if {"especie", "cid"} <= normalizados:
            return i
    return 1


def carregar_bruto(con: duckdb.DuckDBPyConnection, path: Path) -> dict:
    """Cria a view `bruto` (tudo VARCHAR). Devolve metadados de leitura."""
    con.execute("DROP VIEW IF EXISTS bruto")
    con.execute("DROP TABLE IF EXISTS bruto_xlsx")
    with open(path, "rb") as fh:
        eh_zip = fh.read(2) == b"PK"
    if eh_zip and path.suffix.lower() != ".xlsx":
        # O portal publica alguns XLSX com extensão .csv (ex.: fev/2025): decide pelo conteúdo.
        TMP.mkdir(parents=True, exist_ok=True)
        link = TMP / (path.stem + ".xlsx")
        link.unlink(missing_ok=True)
        link.symlink_to(path.resolve())
        path = link
    if path.suffix.lower() == ".xlsx":
        # 1ª opção: extensão excel do DuckDB (bem mais rápida que openpyxl)
        try:
            con.execute("INSTALL excel; LOAD excel;")
            linha = linha_cabecalho_xlsx(con, path)
            con.execute(
                f"""CREATE TEMP TABLE bruto_xlsx AS SELECT * FROM read_xlsx({lit(str(path))},
                    range='A{linha}:BZ1048576', header=true, all_varchar=true, stop_at_empty=true)"""
            )
            con.execute("CREATE TEMP VIEW bruto AS SELECT * FROM bruto_xlsx")
            return {"encoding": "xlsx", "delim": "", "ignorou_erros": False}
        except duckdb.Error as e:
            print(f"    read_xlsx falhou ({str(e)[:100]}); usando pandas/openpyxl")
            con.execute("DROP TABLE IF EXISTS bruto_xlsx")
        import pandas as pd

        df = pd.read_excel(path, dtype=str)
        con.register("bruto_df", df)
        con.execute("CREATE TEMP TABLE bruto_xlsx AS SELECT * FROM bruto_df")
        con.unregister("bruto_df")
        con.execute("CREATE TEMP VIEW bruto AS SELECT * FROM bruto_xlsx")
        return {"encoding": "xlsx", "delim": "", "ignorou_erros": False}

    enc = detectar_encoding(path)
    delim = detectar_delim(path, enc)
    alvo, enc_duck = path, enc
    meta = {"encoding": enc, "delim": delim, "ignorou_erros": False}

    def ler(p: Path, e: str, ignorar: bool) -> None:
        con.execute("DROP VIEW IF EXISTS bruto")
        # CREATE VIEW não aceita parâmetros preparados: literais com aspas escapadas.
        con.execute(
            f"""CREATE TEMP VIEW bruto AS SELECT * FROM read_csv({lit(str(p))}, delim={lit(delim)},
                encoding={lit(e)}, header=true, all_varchar=true, quote='"',
                ignore_errors={str(ignorar).lower()}, sample_size=-1)"""
        )
        con.execute("SELECT count(*) FROM bruto").fetchone()  # força a leitura para validar

    try:
        ler(alvo, enc_duck, False)
    except duckdb.Error as e1:
        msg = str(e1).lower()
        if "encoding" in msg and enc != "utf-8":
            alvo = transcodificar(path)
            meta["encoding"] = f"{enc}→utf-8"
            try:
                ler(alvo, "utf-8", False)
                return meta
            except duckdb.Error:
                pass
        print(f"    leitura estrita falhou ({str(e1)[:120]}...); repetindo com ignore_errors")
        ler(alvo, "utf-8" if alvo != path else enc_duck, True)
        meta["ignorou_erros"] = True
    return meta


# ---------------------------------------------------------------------------
# Harmonização de um arquivo
# ---------------------------------------------------------------------------
def q(col: str) -> str:
    return '"' + col.replace('"', '""') + '"'


def tabela_mapeamento(con, nome: str, coluna: str, func) -> None:
    distintos = [r[0] for r in con.execute(f"SELECT DISTINCT {q(coluna)} FROM bruto").fetchall()]
    linhas = [(v, func(v)) for v in distintos]
    con.execute(f"CREATE OR REPLACE TEMP TABLE m_{nome} (orig VARCHAR, val VARCHAR)")
    if linhas:
        con.executemany(f"INSERT INTO m_{nome} VALUES (?, ?)", linhas)


def harmonizar_arquivo(con, path: Path, conjunto: str, prioridade: int) -> dict:
    meta = carregar_bruto(con, path)
    cabecalhos = [r[0] for r in con.execute("DESCRIBE bruto").fetchall()]
    mapa = N.detectar_colunas(cabecalhos, C.MAPA_COLUNAS.get(conjunto, {}))
    comp_arquivo = N.competencia_do_nome(path.name)

    joins, sel = [], {}
    for campo, func in CATEGORICOS.items():
        col = mapa.get(campo)
        if col is None:
            sel[campo] = "NULL"
            continue
        tabela_mapeamento(con, campo, col, func)
        joins.append(f"LEFT JOIN m_{campo} ON b.{q(col)} IS NOT DISTINCT FROM m_{campo}.orig")
        sel[campo] = f"m_{campo}.val"

    def bruto(campo: str) -> str:
        return f"trim(b.{q(mapa[campo])})" if mapa.get(campo) else "NULL"

    def data(campo: str) -> str:
        return N.sql_data(f"b.{q(mapa[campo])}") if mapa.get(campo) else "NULL::DATE"

    comp_fallback = f"DATE '{comp_arquivo}'" if comp_arquivo else "NULL::DATE"
    uf_regiao = " ".join(f"WHEN '{u}' THEN '{r}'" for u, r in N.REGIAO_POR_UF.items())

    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE h AS
        WITH base AS (
            SELECT
                COALESCE(TRY_CAST({sel['competencia']} AS DATE), {comp_fallback}) AS competencia,
                {sel['especie']} AS especie_cod,
                {bruto('cid')} AS cid,
                {sel['cid']} AS cid3,
                COALESCE({sel['sexo']}, 'Ignorado') AS sexo,
                {data('dt_nasc')} AS dt_nasc,
                {data('dib')} AS dib,
                -- UF de residência (de "Mun Resid"); se ausente, a UF da APS
                COALESCE({sel['mun_resid']}, {sel['uf']}) AS uf,
                COALESCE({sel['ramo']}, 'Ignorado') AS ramo,
                {sel['clientela']} AS clientela,
                {bruto('despacho')} AS despacho
            FROM bruto b {' '.join(joins)}
        ),
        idade AS (
            SELECT *, {N.sql_idade('dt_nasc', 'COALESCE(dib, competencia)')} AS idade FROM base
        )
        SELECT competencia, especie_cod, cid, cid3, sexo, dt_nasc, dib, idade,
               {N.sql_faixa('idade')} AS faixa_idade, uf,
               CASE uf {uf_regiao} END AS regiao,
               ramo, clientela, despacho,
               '{conjunto}' AS fonte_conjunto, {prioridade} AS prioridade
        FROM idade
    """)

    con.execute("""
        INSERT INTO stg_totais
        SELECT competencia, especie_cod, substr(cid3, 1, 1) AS letra_cid, fonte_conjunto, prioridade,
               count(*) AS n
        FROM h WHERE competencia IS NOT NULL GROUP BY ALL
    """)
    cols = ", ".join(C.COLUNAS_CANONICAS)
    con.execute(f"""
        INSERT INTO stg SELECT {cols}, prioridade FROM h
        WHERE competencia IS NOT NULL AND especie_cod IN {tuple(C.ESPECIES_ANALISE)}
    """)
    est = con.execute("""
        SELECT count(*), count(*) FILTER (WHERE competencia IS NULL),
               count(*) FILTER (WHERE especie_cod IS NULL),
               count(*) FILTER (WHERE especie_cod IN ('31', '91')),
               string_agg(DISTINCT strftime(competencia, '%Y-%m'), ' ' ORDER BY strftime(competencia, '%Y-%m'))
        FROM h
    """).fetchone()
    return {
        "mapa": mapa,
        "linhas": est[0], "sem_competencia": est[1], "sem_especie": est[2], "linhas_31_91": est[3],
        "competencias": est[4] or "", **meta,
    }


# ---------------------------------------------------------------------------
def arquivos_de(conjunto: str) -> list[Path]:
    pasta = C.RAW / conjunto
    if not pasta.exists():
        return []
    return sorted(p for p in pasta.rglob("*") if p.suffix.lower() in (".csv", ".txt", ".xlsx") and p.is_file())


def inspecionar() -> None:
    con = duckdb.connect()
    for conjunto in C.CONJUNTOS:
        arqs = arquivos_de(conjunto)
        if not arqs:
            print(f"[{conjunto}] nenhum arquivo em data/raw/{conjunto}")
            continue
        p = arqs[0]
        meta = carregar_bruto(con, p)
        print(f"\n[{conjunto}] {p.relative_to(C.ROOT)}  encoding={meta['encoding']} delim={meta['delim']!r}")
        cab = []
        for nome, tipo, *_ in con.execute("DESCRIBE bruto").fetchall():
            cab.append(nome)
            ex = con.execute(f"SELECT {q(nome)} FROM bruto WHERE {q(nome)} IS NOT NULL LIMIT 3").fetchall()
            print(f"  {nome!r:<45} {tipo:<8} ex.: {[e[0] for e in ex]}")
        print("  Detecção automática:")
        for campo, col in N.detectar_colunas(cab, C.MAPA_COLUNAS.get(conjunto, {})).items():
            print(f"    {campo:<12} <- {col!r}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inspecionar", action="store_true", help="DESCRIBE de 1 arquivo por conjunto")
    args = ap.parse_args()
    if args.inspecionar:
        inspecionar()
        return

    C.CLEAN.mkdir(parents=True, exist_ok=True)
    STAGING.unlink(missing_ok=True)
    con = duckdb.connect(str(STAGING))
    con.execute(f"SET temp_directory='{TMP}'")
    con.execute("""CREATE TABLE stg (competencia DATE, especie_cod VARCHAR, cid VARCHAR, cid3 VARCHAR,
        sexo VARCHAR, dt_nasc DATE, dib DATE, idade INTEGER, faixa_idade VARCHAR, uf VARCHAR, regiao VARCHAR,
        ramo VARCHAR, clientela VARCHAR, despacho VARCHAR, fonte_conjunto VARCHAR, prioridade INTEGER)""")
    con.execute("""CREATE TABLE stg_totais (competencia DATE, especie_cod VARCHAR, letra_cid VARCHAR,
        fonte_conjunto VARCHAR, prioridade INTEGER, n BIGINT)""")

    diag, mapeamentos = [], []
    total_arqs = 0
    for conjunto, cfg in C.CONJUNTOS.items():
        arqs = arquivos_de(conjunto)
        print(f"[{conjunto}] {len(arqs)} arquivos")
        for p in arqs:
            total_arqs += 1
            rel = str(p.relative_to(C.ROOT))
            print(f"  {rel}")
            try:
                r = harmonizar_arquivo(con, p, conjunto, cfg["prioridade"])
            except Exception as e:  # noqa: BLE001 — registra e segue
                print(f"    ERRO: {e}")
                diag.append({"arquivo": rel, "conjunto": conjunto, "erro": str(e)[:300]})
                continue
            faltando = [k for k, v in r["mapa"].items() if v is None]
            if faltando:
                print(f"    ⚠ colunas não encontradas: {faltando}")
            if r["sem_competencia"]:
                print(f"    ⚠ {r['sem_competencia']} linhas sem competência (descartadas)")
            for campo, col in r["mapa"].items():
                mapeamentos.append({"conjunto": conjunto, "arquivo": rel, "campo": campo, "coluna_original": col or ""})
            diag.append({
                "arquivo": rel, "conjunto": conjunto, "encoding": r["encoding"], "delim": r["delim"],
                "ignorou_erros": r["ignorou_erros"], "linhas": r["linhas"], "linhas_31_91": r["linhas_31_91"],
                "sem_competencia": r["sem_competencia"], "sem_especie": r["sem_especie"],
                "competencias": r["competencias"], "colunas_faltando": " ".join(faltando), "erro": "",
            })

    if total_arqs == 0:
        raise SystemExit("Nenhum arquivo em data/raw. Rode antes: python pipeline/01_download.py")

    # Deduplicação entre conjuntos: em cada competência, fica só o conjunto de maior prioridade.
    con.execute("""
        CREATE TABLE escolhido AS
        SELECT competencia, max(prioridade) AS prioridade FROM stg_totais GROUP BY competencia
    """)
    sobrepostas = con.execute("""
        SELECT strftime(competencia, '%Y-%m'), string_agg(DISTINCT fonte_conjunto, ', ')
        FROM stg_totais GROUP BY competencia HAVING count(DISTINCT fonte_conjunto) > 1 ORDER BY 1
    """).fetchall()
    for comp, fontes in sobrepostas:
        print(f"  competência {comp} em vários conjuntos ({fontes}): mantido o de maior prioridade")

    for p in C.CLEAN.glob("*.parquet"):
        p.unlink()
    comps = [r[0] for r in con.execute("SELECT competencia FROM escolhido ORDER BY 1").fetchall()]
    cols = ", ".join(f"s.{c}" for c in C.COLUNAS_CANONICAS)
    for comp in comps:
        destino = C.CLEAN / f"{comp:%Y-%m}.parquet"
        con.execute(f"""
            COPY (SELECT {cols} FROM stg s JOIN escolhido e USING (competencia, prioridade)
                  WHERE s.competencia = DATE '{comp}')
            TO '{destino}' (FORMAT parquet, COMPRESSION zstd)
        """)
    con.execute(f"""
        COPY (SELECT t.competencia, t.especie_cod, t.letra_cid, t.fonte_conjunto, sum(t.n) AS n
              FROM stg_totais t JOIN escolhido e USING (competencia, prioridade)
              GROUP BY ALL ORDER BY ALL)
        TO '{C.CLEAN / "totais_especie.parquet"}' (FORMAT parquet)
    """)

    def gravar(nome: str, linhas: list[dict]) -> None:
        if not linhas:
            return
        campos = list(dict.fromkeys(k for l in linhas for k in l))
        with open(C.CLEAN / nome, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=campos)
            w.writeheader()
            w.writerows(linhas)

    gravar("mapeamento_colunas.csv", mapeamentos)
    gravar("arquivos_processados.csv", diag)
    con.close()
    STAGING.unlink(missing_ok=True)
    for p in TMP.glob("*"):
        p.unlink()
    print(f"OK: {len(comps)} competências em data/clean/. Revise data/clean/mapeamento_colunas.csv.")


if __name__ == "__main__":
    main()
