import pytest

import normaliza as N


@pytest.mark.parametrize("entrada,esperado", [
    ("F41.1", "F41"), ("f41", "F41"), ("F32-0", "F32"), (" F33.9 ", "F33"),
    ("F41.1 - Transtorno de ansiedade", "F41"), ("M54.5", "M54"), ("S82", "S82"),
    ("", None), (None, None), ("0000", None), ("000", None), ("{ñ class}", None),
    ("Zerado", None), ("Ignorado", None), ("41", None),
])
def test_cid3(entrada, esperado):
    assert N.cid3(entrada) == esperado


@pytest.mark.parametrize("entrada,esperado", [
    ("202103", "2021-03-01"), ("2021-03", "2021-03-01"), ("2021/3", "2021-03-01"),
    ("03/2021", "2021-03-01"), ("3/2021", "2021-03-01"), ("15/03/2021", "2021-03-01"),
    ("2021-03-15", "2021-03-01"), ("2021-03-15 00:00:00", "2021-03-01"),
    ("mar/2021", "2021-03-01"), ("Mar/21", "2021-03-01"), ("março/2021", "2021-03-01"),
    ("Janeiro de 2019", "2019-01-01"), ("dez-2018", "2018-12-01"),
    ("202113", None), ("", None), (None, None), ("abc", None),
])
def test_competencia(entrada, esperado):
    assert N.competencia(entrada) == esperado


@pytest.mark.parametrize("nome,esperado", [
    ("beneficios-concedidos-2021-03.csv", "2021-03-01"), ("concedidos_202103.csv", "2021-03-01"),
    ("concedidos-03-2021.csv", "2021-03-01"), ("concedidos-mar-2021.csv", "2021-03-01"),
    ("dicionario.csv", None),
])
def test_competencia_do_nome(nome, esperado):
    assert N.competencia_do_nome(nome) == esperado


@pytest.mark.parametrize("entrada,esperado", [
    ("31", "31"), ("031", "31"), ("91", "91"), ("31 - Auxílio Doença Previdenciário", "31"),
    ("Auxílio Doença Previdenciário", "31"), ("Auxílio por Incapacidade Temporária Previdenciário", "31"),
    ("Auxílio Doença por Acidente do Trabalho", "91"), ("Auxílio por Incapacidade Temporária Acidentário", "91"),
    ("Aposentadoria por Invalidez Previdenciária", "32"),
    ("Aposentadoria por Incapacidade Permanente Acidentária", "92"),
    ("AUXILIO DOENCA PREVIDENCIARIO", "31"), ("Pensão por Morte", None), ("", None),
])
def test_especie(entrada, esperado):
    assert N.especie(entrada) == esperado


@pytest.mark.parametrize("entrada,esperado", [
    ("Feminino", "Feminino"), ("F", "Feminino"), ("masculino", "Masculino"), ("M", "Masculino"),
    ("", "Ignorado"), (None, "Ignorado"), ("{ñ class}", "Ignorado"), ("Ignorado", "Ignorado"),
])
def test_sexo(entrada, esperado):
    assert N.sexo(entrada) == esperado


@pytest.mark.parametrize("entrada,esperado", [
    ("SP", "SP"), ("sp", "SP"), ("35", "SP"), ("São Paulo", "SP"), ("SAO PAULO", "SP"),
    ("Distrito Federal", "DF"), ("RJ - Rio de Janeiro", "RJ"), ("", None), ("XX", None), ("{ñ class}", None),
])
def test_uf(entrada, esperado):
    assert N.uf(entrada) == esperado
    if esperado:
        assert N.REGIAO_POR_UF[esperado]


def test_ramo():
    assert N.ramo("  Comerciário ") == "Comerciário"
    assert N.ramo("") == "Ignorado"
    assert N.ramo(None) == "Ignorado"
    assert N.ramo("{ñ class}") == "Ignorado"


@pytest.mark.parametrize("idade,faixa", [
    (14, "<25"), (24, "<25"), (25, "25-34"), (34, "25-34"), (35, "35-44"),
    (44, "35-44"), (45, "45-54"), (54, "45-54"), (55, "55+"), (100, "55+"), (None, None),
])
def test_faixa_idade(idade, faixa):
    assert N.faixa_idade(idade) == faixa


def test_detectar_colunas_nomes_tipicos():
    cab = ["Competência concessão", "Espécie", "CID", "CID.1", "Despacho", "Dt Nascimento", "Sexo.",
           "Clientela", "Mun Resid", "Forma Filiação", "UF", "Qt SM RMI", "Ramo Atividade", "Dt DDB", "Dt DIB"]
    m = N.detectar_colunas(cab)
    assert m["competencia"] == "Competência concessão"
    assert m["especie"] == "Espécie"
    assert m["cid"] == "CID"
    assert m["dt_nasc"] == "Dt Nascimento"
    assert m["sexo"] == "Sexo."
    assert m["uf"] == "UF"
    assert m["ramo"] == "Ramo Atividade"
    assert m["dib"] == "Dt DIB"
    assert m["despacho"] == "Despacho"
    assert m["clientela"] == "Clientela"


def test_detectar_colunas_exclui_nome_do_cid_e_respeita_explicito():
    m = N.detectar_colunas(["Nome CID", "Cod CID", "Competencia"])
    assert m["cid"] == "Cod CID"
    m = N.detectar_colunas(["X1", "X2"], {"X1": "cid"})
    assert m["cid"] == "X1"
    assert m["sexo"] is None


@pytest.mark.parametrize("entrada,esperado", [
    ("15116-PE-Recife", "PE"), ("02003-AL-Arapiraca", "AL"), ("03038-AM-São Paulo de Olivença", "AM"),
    ("{ñ class}", None), ("", None), ("99999-XX-Lugar", None),
])
def test_uf_de_municipio(entrada, esperado):
    assert N.uf_de_municipio(entrada) == esperado


def test_detectar_colunas_conjunto_2023():
    cab = ["APS", "APS_1", "Competência concessão", "Espécie", "Espécie_1", "CID", "CID_1", "Despacho",
           "Despacho_1", "Dt Nascimento", "Sexo.", "Clientela", "Mun Resid", "UF", "Ramo Atividade", "Dt DIB"]
    m = N.detectar_colunas(cab)
    assert m["especie"] == "Espécie" and m["cid"] == "CID"
    assert m["despacho"] == "Despacho_1"  # texto, não o código
    assert m["mun_resid"] == "Mun Resid" and m["uf"] == "UF"


@pytest.mark.parametrize("entrada,esperado", [
    ("Auxílio Doenca Previdenciário", "31"), ("Auxílio Doenca por Acidente do Trabalho", "91"),
    ("Aposentadoria Invalidez Previdenciária", "32"), ("Aposent. Invalidez Acidente Trabalho", "92"),
    ("Auxílio Acidente", None), ("Auxílio Salario Maternidade", None),
    ("Renda Mensal Vitalícia por Incapacidade", None),
])
def test_especie_grafias_reais_2012(entrada, esperado):
    assert N.especie(entrada) == esperado
