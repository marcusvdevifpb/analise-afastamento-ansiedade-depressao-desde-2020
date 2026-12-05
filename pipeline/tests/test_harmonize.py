"""Teste de integração do 02_harmonize em um CSV fictício (latin-1, ';')."""
import duckdb

from conftest import importar_script

H = importar_script("02_harmonize.py")

CSV = (
    "Competência concessão;Espécie;CID;Despacho;Dt Nascimento;Sexo.;Clientela;UF;Ramo Atividade;Dt DIB\n"
    "202103;Auxílio Doença Previdenciário;F41.1;Concessao Normal;15/03/1990;Feminino;Urbano;São Paulo;Comerciário;10/03/2021\n"
    "202103;91 - Auxílio Doença por Acidente do Trabalho;F32;x;01/01/1980;Masculino;Urbano;RJ;Industriário;01/03/2021\n"
    "202103;Aposentadoria por Invalidez Previdenciária;F33;x;01/01/1970;Masculino;Rural;MG;Rural;01/03/2021\n"
    "202103;Pensão por Morte;;x;01/01/1950;Feminino;Urbano;BA;;01/03/2021\n"
    "202103;Auxílio Doença Previdenciário;{ñ class};x;01/01/2015;Feminino;Urbano;35;{ñ class};01/03/2021\n"
)


def preparar(tmp_path):
    p = tmp_path / "concedidos-2021-03.csv"
    p.write_bytes(CSV.encode("latin-1"))
    con = duckdb.connect()
    con.execute("""CREATE TABLE stg (competencia DATE, especie_cod VARCHAR, cid VARCHAR, cid3 VARCHAR,
        sexo VARCHAR, dt_nasc DATE, dib DATE, idade INTEGER, faixa_idade VARCHAR, uf VARCHAR, regiao VARCHAR,
        ramo VARCHAR, clientela VARCHAR, despacho VARCHAR, fonte_conjunto VARCHAR, prioridade INTEGER)""")
    con.execute("""CREATE TABLE stg_totais (competencia DATE, especie_cod VARCHAR, letra_cid VARCHAR,
        fonte_conjunto VARCHAR, prioridade INTEGER, n BIGINT)""")
    return con, p


def test_harmoniza_arquivo(tmp_path):
    con, p = preparar(tmp_path)
    r = H.harmonizar_arquivo(con, p, "teste", 1)
    assert r["encoding"] == "latin-1" and r["delim"] == ";"
    assert r["linhas"] == 5 and r["linhas_31_91"] == 3

    linhas = con.execute("""SELECT especie_cod, cid3, sexo, idade, faixa_idade, uf, regiao, ramo
                            FROM stg ORDER BY idade NULLS LAST""").fetchall()
    assert linhas == [
        ("31", "F41", "Feminino", 30, "25-34", "SP", "Sudeste", "Comerciário"),
        ("91", "F32", "Masculino", 41, "35-44", "RJ", "Sudeste", "Industriário"),
        ("31", None, "Feminino", None, None, "SP", "Sudeste", "Ignorado"),  # 6 anos: idade inválida
    ]
    # totais guardam todas as espécies (32 e pensão também)
    tot = dict(con.execute("SELECT especie_cod, sum(n) FROM stg_totais GROUP BY 1").fetchall())
    assert tot == {"31": 2, "91": 1, "32": 1, None: 1}
    assert con.execute("SELECT count(*) FROM stg_totais WHERE letra_cid = 'F'").fetchone()[0] == 3
