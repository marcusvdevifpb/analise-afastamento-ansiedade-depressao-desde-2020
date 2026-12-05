import duckdb
import pytest

import config as C
import normaliza as N


@pytest.fixture
def con():
    return duckdb.connect()


@pytest.mark.parametrize("texto,esperado", [
    ("15/03/1990", "1990-03-15"), ("1990-03-15", "1990-03-15"), ("19900315", "1990-03-15"),
    ("15-03-1990", "1990-03-15"), ("1990-03-15 00:00:00", "1990-03-15"), ("", None), ("lixo", None),
])
def test_sql_data(con, texto, esperado):
    r = con.execute(f"SELECT {N.sql_data('x')} FROM (SELECT ?::VARCHAR AS x)", [texto]).fetchone()[0]
    assert (str(r) if r else None) == esperado


@pytest.mark.parametrize("nasc,ref,esperado", [
    ("2000-12-31", "2025-12-30", 24),   # ainda não fez 25: anos completos, não fronteiras
    ("2000-12-31", "2025-12-31", 25),
    ("2015-01-01", "2025-06-01", None),  # 10 anos: fora de 14–100
    ("1900-01-01", "2025-01-01", None),  # 125 anos
    (None, "2025-01-01", None),
])
def test_sql_idade(con, nasc, ref, esperado):
    r = con.execute(f"SELECT {N.sql_idade('n', 'r')} FROM (SELECT ?::DATE AS n, ?::DATE AS r)", [nasc, ref]).fetchone()[0]
    assert r == esperado


@pytest.mark.parametrize("idade", [None, 14, 24, 25, 34, 35, 44, 45, 54, 55, 100])
def test_sql_faixa_igual_python(con, idade):
    r = con.execute(f"SELECT {N.sql_faixa('i')} FROM (SELECT ?::INTEGER AS i)", [idade]).fetchone()[0]
    assert r == N.faixa_idade(idade)


@pytest.mark.parametrize("cid3,grupo", [
    ("F41", "Ansiedade"), ("F32", "Depressão"), ("F33", "Depressão"), ("F43", "Outros F"),
    ("F10", "Outros F"), ("M54", "Musculoesq. (M)"), ("S82", "Lesões (S/T)"), ("T14", "Lesões (S/T)"),
    (None, "CID ignorado"), ("J18", "Outras causas"), ("Z00", "Outras causas"),
])
def test_grupo_sql(con, cid3, grupo):
    assert con.execute(f"SELECT {C.GRUPO_SQL} FROM (SELECT ?::VARCHAR AS cid3)", [cid3]).fetchone()[0] == grupo


@pytest.mark.parametrize("texto,esperado", [
    ("27953", "1976-07-12"), ("45047", "2023-05-01"), ("00/00/0000", None),
])
def test_sql_data_serial_excel(con, texto, esperado):
    r = con.execute(f"SELECT {N.sql_data('x')} FROM (SELECT ?::VARCHAR AS x)", [texto]).fetchone()[0]
    assert (str(r) if r else None) == esperado
