"""Baixa a malha de UFs do IBGE e grava dashboard/public/data/br_uf.geojson.

O GeoJSON do IBGE identifica cada UF pelo código numérico (propriedade `codarea`).
Este script acrescenta `properties.uf` (sigla) usando data/reference/uf_regiao.csv,
para o front registrar o mapa pela sigla.
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402


def main() -> None:
    with open(C.UF_REGIAO_CSV, encoding="utf-8") as fh:
        cod_para_uf = {r["cod_ibge"]: r["uf"] for r in csv.DictReader(fh)}
    req = urllib.request.Request(C.IBGE_MALHA_URL, headers={"User-Agent": "pos-dashboard/0.1"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        geo = json.load(resp)
    faltando = []
    for feat in geo["features"]:
        cod = str(feat["properties"].get("codarea", ""))
        uf = cod_para_uf.get(cod)
        if uf is None:
            faltando.append(cod)
        feat["properties"]["uf"] = uf
    if faltando or len(geo["features"]) != 27:
        raise SystemExit(f"Malha inesperada: {len(geo['features'])} feições, sem sigla: {faltando}")
    C.OUT.mkdir(parents=True, exist_ok=True)
    destino = C.OUT / "br_uf.geojson"
    destino.write_text(json.dumps(geo, ensure_ascii=False), encoding="utf-8")
    print(f"OK: {destino} (27 UFs)")


if __name__ == "__main__":
    main()
