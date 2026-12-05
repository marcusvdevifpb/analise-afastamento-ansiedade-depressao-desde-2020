"""Configuração central do pipeline.

Itens marcados com TODO precisam ser preenchidos após a inspeção dos dados reais
(etapas 4 e 5 do roteiro do README).
"""
from __future__ import annotations

from pathlib import Path

VERSAO_PIPELINE = "0.1.0"

# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
CLEAN = DATA / "clean"
REFERENCE = DATA / "reference"
OUT = ROOT / "dashboard" / "public" / "data"  # única saída consumida pelo front

UF_REGIAO_CSV = REFERENCE / "uf_regiao.csv"
EVENTOS_CSV = REFERENCE / "eventos.csv"
DENOMINADORES_CSV = REFERENCE / "denominadores.csv"
VALIDACAO_CSV = REFERENCE / "validacao_informe_2025.csv"

# ---------------------------------------------------------------------------
# Fonte: Portal de Dados Abertos do INSS (CKAN)
# ---------------------------------------------------------------------------
CKAN_BASE = "https://dadosabertos.inss.gov.br"

# IDs conferidos via `01_download.py --buscar` em 2026-12-04.
# A ordem importa: em competências sobrepostas, o conjunto de MAIOR prioridade vence.
CONJUNTOS: dict[str, dict] = {
    "concedidos_2012_2018": {
        "id": "beneficios-concedidos-dez-2012-a-nov-2018-plano-de-dados-abertos-jun-2023-a-jun-2025",
        "prioridade": 1,
        "periodo": ("2012-12", "2018-11"),
    },
    "concedidos_2019_2023": {
        "id": "inss-beneficios-concedidos",
        "prioridade": 2,
        "periodo": ("2019-03", "2023-12"),
    },
    "concedidos_pda_2023": {
        "id": "beneficios-concedidos-plano-de-dados-abertos-jun-2023-a-dez-2027",
        "prioridade": 3,
        "periodo": ("2023-06", None),
    },
}

# ---------------------------------------------------------------------------
# Harmonização
# ---------------------------------------------------------------------------
# TODO(etapa 5): preencher após rodar DESCRIBE em um arquivo de cada período.
# Formato: {conjunto: {nome_original: nome_canonico}}
MAPA_COLUNAS: dict[str, dict[str, str]] = {
    "concedidos_2012_2018": {},
    "concedidos_2019_2023": {},
    "concedidos_pda_2023": {},
}

# Detecção automática de colunas (usada quando MAPA_COLUNAS não define a coluna).
# O cabeçalho é normalizado (minúsculas, sem acentos, só letras e números) e testado
# contra os padrões na ordem. Correspondência exata vence prefixo, que vence "contém".
PADROES_COLUNAS: dict[str, dict[str, list[str]]] = {
    "competencia": {"exato": ["competencia", "competenciaconcessao", "anomes"],
                    "prefixo": ["competencia", "compet"], "contem": ["competencia"]},
    "especie": {"exato": ["especie", "codespecie", "especiecod"],
                "prefixo": ["especie", "codespecie"], "contem": ["especie"]},
    "cid": {"exato": ["cid", "codcid", "cidcod", "cid10"],
            "prefixo": ["cid"], "contem": ["cid"]},
    # No conjunto 2023+, "Despacho" é código e "Despacho_1" é o texto: preferir o texto.
    "despacho": {"exato": ["despacho1", "despacho"], "prefixo": ["despacho"], "contem": ["despacho"]},
    # Usado só para extrair a UF de residência ("15116-PE-Recife" -> PE). O município não é publicado.
    "mun_resid": {"exato": ["munresid", "municipioresidencia"], "prefixo": ["munresid"], "contem": ["munresid"]},
    "dt_nasc": {"exato": ["dtnascimento", "datanascimento", "dtnasc"],
                "prefixo": ["dtnasc", "datanasc"], "contem": ["nasc"]},
    "sexo": {"exato": ["sexo"], "prefixo": ["sexo"], "contem": ["sexo"]},
    "clientela": {"exato": ["clientela"], "prefixo": ["clientela"], "contem": ["clientela"]},
    # Atenção: nos microdados, "UF" é a UF da APS (agência), não a de residência.
    "uf": {"exato": ["uf", "siglauf", "ufresidencia"], "prefixo": ["uf"], "contem": []},
    "ramo": {"exato": ["ramoatividade", "ramodeatividade", "ramo"],
             "prefixo": ["ramo"], "contem": ["ramo"]},
    "dib": {"exato": ["dib", "dtdib", "datadib", "datainiciobeneficio", "dtiniciobeneficio"],
            "prefixo": ["dib", "dtdib"], "contem": ["dib"]},
}
# Cabeçalhos que contêm estes trechos nunca são usados como código (ex.: "CID - Nome").
EXCLUIR_COLUNAS = {"cid": ["nome", "desc"], "especie": ["nome", "desc"]}

# Valores tratados como ausentes (após normalização: minúsculas, sem acentos).
VALORES_NULOS = {"", "{n class}", "n class", "{nclass}", "ignorado", "ignorada", "zerado",
                 "nan", "null", "none", "-", "--", "nao informado", "nao se aplica", "*"}

COLUNAS_CANONICAS = [
    "competencia", "especie_cod", "cid", "cid3", "sexo", "dt_nasc", "dib",
    "idade", "faixa_idade", "uf", "regiao", "ramo", "clientela", "despacho",
    "fonte_conjunto",
]

# Texto da espécie → código. Comparação feita em minúsculas e sem acentos.
# TODO(etapa 5): completar com as grafias encontradas nos arquivos.
ESPECIE_TEXTO_PARA_COD: dict[str, str] = {
    "auxilio doenca previdenciario": "31",
    "auxilio por incapacidade temporaria previdenciario": "31",
    "aposentadoria por invalidez previdenciaria": "32",
    "aposentadoria por incapacidade permanente previdenciaria": "32",
    "auxilio doenca por acidente do trabalho": "91",
    "auxilio por incapacidade temporaria acidentario": "91",
    "aposentadoria por invalidez por acidente do trabalho": "92",
    "aposentadoria por incapacidade permanente acidentaria": "92",
}
ESPECIES_ANALISE = ("31", "91")            # parquet de análise
ESPECIES_VALIDACAO = ("31", "32", "91", "92")  # comparação com o Informe jul/2025

IDADE_MIN, IDADE_MAX = 14, 100
FAIXAS_IDADE = ["<25", "25-34", "35-44", "45-54", "55+"]

# ---------------------------------------------------------------------------
# Grupos de CID (avaliados na ordem; o primeiro que casar define o grupo)
# ---------------------------------------------------------------------------
GRUPOS = [
    "Ansiedade", "Depressão", "Outros F", "Musculoesq. (M)", "Lesões (S/T)",
    "CID ignorado", "Outras causas",
]
GRUPOS_F = ("Ansiedade", "Depressão", "Outros F")
GRUPOS_CONTROLE = ("Musculoesq. (M)", "Lesões (S/T)")

GRUPO_SQL = """
CASE
    WHEN cid3 IS NULL                 THEN 'CID ignorado'
    WHEN cid3 = 'F41'                 THEN 'Ansiedade'
    WHEN cid3 IN ('F32', 'F33')       THEN 'Depressão'
    WHEN cid3 LIKE 'F%'               THEN 'Outros F'
    WHEN cid3 LIKE 'M%'               THEN 'Musculoesq. (M)'
    WHEN substr(cid3, 1, 1) IN ('S', 'T') THEN 'Lesões (S/T)'
    ELSE 'Outras causas'
END
"""
# Observação: o README avalia "CID ignorado" depois dos grupos por letra, mas como
# esses grupos exigem cid3 não nulo, testar NULL primeiro dá o mesmo resultado.

# ---------------------------------------------------------------------------
# Agregação e modelos
# ---------------------------------------------------------------------------
SUPRESSAO_MIN_N = 10  # células com 1 <= n < 10 viram null
PERIODO_MIN, PERIODO_MAX = "2013-01", "2025-12"

# Decisão (2026-12-04): a base do índice é mar/2019–fev/2020 (12 meses imediatamente pré-pandemia).
# Obs.: a premissa original (faltariam dez/2018–fev/2019) se mostrou falsa; o portal tem esses meses.
BASE_INDICE = ("2019-03", "2020-02")
BASE_INDICE_ROTULO = "mar/2019–fev/2020 = 100"

# Variação pré × pós: média mensal × 12 (os meses faltantes em 2018/2019 não viram zero).
PERIODO_PRE = ("2017-01", "2019-12")
PERIODO_POS = ("2023-01", "2025-12")

# Intervenções do ITS
ITS_INTERVENCOES = {"pandemia": "2020-03", "atestmed": "2023-07"}
# Razão F / controle do ITS: (Ansiedade + Depressão) / (Musculoesq. + Lesões)
ITS_NUMERADOR = ("Ansiedade", "Depressão")
ITS_DENOMINADOR = ("Musculoesq. (M)", "Lesões (S/T)")

STL_PERIODO = 12

# ---------------------------------------------------------------------------
# Malha do IBGE
# ---------------------------------------------------------------------------
IBGE_MALHA_URL = (
    "https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR"
    "?formato=application/vnd.geo+json&intrarregiao=UF&qualidade=minima"
)
