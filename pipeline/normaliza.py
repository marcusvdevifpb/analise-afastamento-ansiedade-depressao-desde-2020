"""Funções puras de normalização (testáveis sem DuckDB).

Os campos com poucos valores distintos por arquivo (competência, espécie, CID, sexo,
UF, ramo, clientela) são normalizados em Python sobre os valores DISTINTOS e depois
aplicados ao arquivo inteiro por join no DuckDB. Assim o código fica testável e rápido.
Datas e idade, que têm muitos valores distintos, ficam em SQL (ver SQL_* abaixo).
"""
from __future__ import annotations

import csv
import re

import config as C
from common import eh_nulo, norm_texto

MESES_PT = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
            "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}


def _ok(a: int, m: int) -> str | None:
    if 2000 <= a <= 2100 and 1 <= m <= 12:
        return f"{a}-{m:02d}-01"
    return None


def competencia(valor: str | None) -> str | None:
    """Normaliza para 'AAAA-MM-01'. Aceita AAAAMM, AAAA-MM, MM/AAAA, mmm/AAAA, dd/mm/AAAA etc."""
    if valor is None or eh_nulo(valor):
        return None
    t = norm_texto(valor)
    if m := re.fullmatch(r"(\d{4})(\d{2})", t):
        return _ok(int(m[1]), int(m[2]))
    if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})(?:[-/.]\d{1,2})?(?:[ t].*)?", t):
        return _ok(int(m[1]), int(m[2]))
    if m := re.fullmatch(r"(?:\d{1,2}[-/.])?(\d{1,2})[-/.](\d{4})", t):
        return _ok(int(m[2]), int(m[1]))
    if m := re.fullmatch(r"([a-z]{3})[a-z]*[-/. ]+(?:de )?(\d{2}|\d{4})", t):
        mes = MESES_PT.get(m[1])
        ano = int(m[2]) + (2000 if len(m[2]) == 2 else 0)
        return _ok(ano, mes) if mes else None
    return None


def competencia_do_nome(nome_arquivo: str) -> str | None:
    """Tenta extrair a competência do nome do arquivo (ex.: 'concedidos-2021-03.csv', '202103')."""
    t = norm_texto(nome_arquivo)
    if m := re.search(r"(20\d{2})[-_.]?(0[1-9]|1[0-2])(?!\d)", t):
        return _ok(int(m[1]), int(m[2]))
    if m := re.search(r"(?<!\d)(0[1-9]|1[0-2])[-_.]?(20\d{2})", t):
        return _ok(int(m[2]), int(m[1]))
    if m := re.search(r"(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)[a-z]*[-_. ]?(20\d{2}|\d{2})(?!\d)", t):
        ano = int(m[2]) + (2000 if len(m[2]) == 2 else 0)
        return _ok(ano, MESES_PT[m[1]])
    return None


def especie(valor: str | None) -> str | None:
    """Código da espécie como texto ('31', '91', ...). Texto é mapeado por config."""
    if valor is None or eh_nulo(valor):
        return None
    t = norm_texto(valor)
    if m := re.match(r"^0*(\d{1,3})(?:\D|$)", t):
        return m[1]
    t = re.sub(r"[^a-z ]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if t in C.ESPECIE_TEXTO_PARA_COD:
        return C.ESPECIE_TEXTO_PARA_COD[t]
    acid = "acident" in t
    if "auxilio" in t and ("doenca" in t or "incapacidade temporaria" in t):
        return "91" if acid else "31"
    if "aposent" in t and ("invalidez" in t or "incapacidade permanente" in t):
        return "92" if acid else "32"
    return None


def cid3(valor: str | None) -> str | None:
    """Regra do README: só letras/dígitos, 3 primeiros caracteres em maiúsculas; vazio → None."""
    if valor is None or eh_nulo(valor):
        return None
    limpo = re.sub(r"[^A-Za-z0-9]", "", str(valor))
    if not limpo or re.fullmatch(r"0+", limpo):
        return None
    c = limpo[:3].upper()
    # Um CID-10 válido começa com letra seguida de 2 dígitos.
    return c if re.fullmatch(r"[A-Z]\d{2}", c) else None


def sexo(valor: str | None) -> str:
    t = norm_texto(valor)
    if t in ("f", "fem", "feminino", "mulher"):
        return "Feminino"
    if t in ("m", "masc", "masculino", "homem"):
        return "Masculino"
    return "Ignorado"


def _carregar_ufs():
    with open(C.UF_REGIAO_CSV, encoding="utf-8") as fh:
        linhas = list(csv.DictReader(fh))
    siglas = {r["uf"] for r in linhas}
    por_cod = {r["cod_ibge"]: r["uf"] for r in linhas}
    por_nome = {norm_texto(r["nome"]): r["uf"] for r in linhas}
    regiao = {r["uf"]: r["regiao"] for r in linhas}
    return siglas, por_cod, por_nome, regiao


SIGLAS, UF_POR_COD, UF_POR_NOME, REGIAO_POR_UF = _carregar_ufs()


def uf(valor: str | None) -> str | None:
    if valor is None or eh_nulo(valor):
        return None
    t = str(valor).strip().upper()
    if t in SIGLAS:
        return t
    if t in UF_POR_COD:
        return UF_POR_COD[t]
    n = norm_texto(valor)
    if n in UF_POR_NOME:
        return UF_POR_NOME[n]
    # "SP - São Paulo" ou "São Paulo (SP)"
    if m := re.search(r"\b([A-Z]{2})\b", t):
        if m[1] in SIGLAS:
            return m[1]
    return None


def uf_de_municipio(valor: str | None) -> str | None:
    """'15116-PE-Recife' -> 'PE'. Só a sigla sai daqui; o município é descartado."""
    if valor is None or eh_nulo(valor):
        return None
    m = re.search(r"-([A-Za-z]{2})-", str(valor))
    if m and m[1].upper() in SIGLAS:
        return m[1].upper()
    return None


def ramo(valor: str | None) -> str:
    if valor is None or eh_nulo(valor):
        return "Ignorado"
    return re.sub(r"\s+", " ", str(valor)).strip()


def texto_ou_nulo(valor: str | None) -> str | None:
    if valor is None or eh_nulo(valor):
        return None
    return re.sub(r"\s+", " ", str(valor)).strip()


def faixa_idade(idade: int | None) -> str | None:
    if idade is None:
        return None
    if idade < 25:
        return "<25"
    if idade < 35:
        return "25-34"
    if idade < 45:
        return "35-44"
    if idade < 55:
        return "45-54"
    return "55+"


def detectar_colunas(cabecalhos: list[str], explicito: dict[str, str] | None = None) -> dict[str, str | None]:
    """Mapeia campo canônico -> nome original da coluna (ou None se não encontrada)."""
    explicito = explicito or {}
    norm = {h: re.sub(r"[^a-z0-9]", "", norm_texto(h)) for h in cabecalhos}
    usados: set[str] = set()
    out: dict[str, str | None] = {}
    # Explícitos primeiro (MAPA_COLUNAS: nome_original -> canônico)
    for orig, canon in explicito.items():
        if orig in cabecalhos:
            out[canon] = orig
            usados.add(orig)
    for canon, pads in C.PADROES_COLUNAS.items():
        if canon in out:
            continue
        excl = C.EXCLUIR_COLUNAS.get(canon, [])
        candidatos = [h for h in cabecalhos if h not in usados and not any(e in norm[h] for e in excl)]
        achado = None
        for tipo in ("exato", "prefixo", "contem"):
            for p in pads.get(tipo, []):
                for h in candidatos:
                    n = norm[h]
                    if (tipo == "exato" and n == p) or (tipo == "prefixo" and n.startswith(p)) or (
                        tipo == "contem" and p in n
                    ):
                        achado = h
                        break
                if achado:
                    break
            if achado:
                break
        out[canon] = achado
        if achado:
            usados.add(achado)
    return out


# ---------------------------------------------------------------------------
# Expressões SQL (DuckDB)
# ---------------------------------------------------------------------------
def sql_data(col: str) -> str:
    """Converte texto em DATE aceitando dd/mm/aaaa, aaaa-mm-dd e aaaammdd."""
    c = f"trim({col})"
    # Número serial do Excel (dias desde 1899-12-30), como nos XLSX do conjunto 2023+.
    serial = (f"CASE WHEN regexp_full_match({c}, '\\d{{4,5}}') "
              f"THEN (DATE '1899-12-30' + CAST({c} AS INTEGER))::TIMESTAMP END")
    return (
        f"COALESCE({serial}, try_strptime({c}, '%d/%m/%Y'), try_strptime({c}, '%Y-%m-%d'),"
        f" try_strptime({c}, '%Y%m%d'), try_strptime({c}, '%d-%m-%Y'),"
        f" try_strptime({c}, '%d/%m/%y'), try_strptime(substr({c}, 1, 10), '%Y-%m-%d'))::DATE"
    )


def sql_idade(dt_nasc: str, ref: str) -> str:
    """Anos completos (date_sub), não fronteiras de ano (date_diff). Fora de 14–100 → NULL."""
    i = f"date_sub('year', {dt_nasc}, {ref})"
    return f"CASE WHEN {i} BETWEEN {C.IDADE_MIN} AND {C.IDADE_MAX} THEN {i}::INTEGER END"


def sql_faixa(idade: str) -> str:
    return (
        f"CASE WHEN {idade} IS NULL THEN NULL WHEN {idade} < 25 THEN '<25' "
        f"WHEN {idade} < 35 THEN '25-34' WHEN {idade} < 45 THEN '35-44' "
        f"WHEN {idade} < 55 THEN '45-54' ELSE '55+' END"
    )
