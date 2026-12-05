"""Utilitários compartilhados pelos scripts do pipeline."""
from __future__ import annotations

import csv
import json
import math
import re
import unicodedata
from pathlib import Path

import config as C


def sem_acentos(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def norm_texto(s: str | None) -> str:
    """Minúsculas, sem acentos, espaços colapsados."""
    if s is None:
        return ""
    return re.sub(r"\s+", " ", sem_acentos(str(s)).lower()).strip()


def eh_nulo(s: str | None) -> bool:
    t = norm_texto(s)
    return t in C.VALORES_NULOS or t.replace("ñ", "n") in C.VALORES_NULOS or bool(re.fullmatch(r"0+", t))


def meses(inicio: str, fim: str) -> list[str]:
    """['2013-01', ..., '2025-12'] inclusivo."""
    a, m = map(int, inicio.split("-"))
    a2, m2 = map(int, fim.split("-"))
    out = []
    while (a, m) <= (a2, m2):
        out.append(f"{a}-{m:02d}")
        m += 1
        if m == 13:
            a, m = a + 1, 1
    return out


def ler_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def suprimir(n):
    """1 <= n < limiar vira None. Zero verdadeiro é mantido."""
    if n is None or (isinstance(n, float) and math.isnan(n)):
        return None
    n = int(n)
    return None if 0 < n < C.SUPRESSAO_MIN_N else n


def _limpar(obj):
    """Converte NaN/numpy para tipos JSON nativos."""
    if isinstance(obj, dict):
        return {k: _limpar(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_limpar(v) for v in obj]
    if hasattr(obj, "item") and not isinstance(obj, (str, bytes)):
        obj = obj.item()
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def salvar_json(nome: str, obj) -> Path:
    C.OUT.mkdir(parents=True, exist_ok=True)
    destino = C.OUT / nome
    with open(destino, "w", encoding="utf-8") as fh:
        json.dump(_limpar(obj), fh, ensure_ascii=False, separators=(",", ":"))
    print(f"  -> {destino.relative_to(C.ROOT)}")
    return destino


def parquets_competencia() -> list[Path]:
    """Arquivos data/clean/AAAA-MM.parquet em ordem."""
    return sorted(p for p in C.CLEAN.glob("*.parquet") if re.fullmatch(r"\d{4}-\d{2}\.parquet", p.name))


def denominadores() -> dict[tuple[int, str], float]:
    out = {}
    if C.DENOMINADORES_CSV.exists():
        for r in ler_csv(C.DENOMINADORES_CSV):
            try:
                out[(int(r["ano"]), r["uf"].strip().upper())] = float(r["populacao_referencia"])
            except (KeyError, ValueError):
                continue
    return out
