"""Etapa 4 — baixa os arquivos mensais de benefícios concedidos via API CKAN do INSS.

Uso:
    python pipeline/01_download.py                 # tudo
    python pipeline/01_download.py --limit 1       # 1 arquivo por conjunto (teste)
    python pipeline/01_download.py --listar        # só lista os recursos, sem baixar
    python pipeline/01_download.py --buscar "beneficios concedidos"   # acha IDs de conjuntos

Idempotente: pula arquivos já baixados e ZIPs já extraídos.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as C  # noqa: E402
from common import norm_texto  # noqa: E402

TIMEOUT = (30, 600)  # conexão, leitura
TENTATIVAS = 3
FORMATOS = {"csv", "zip", "xlsx"}
MANIFEST = C.RAW / "manifest.csv"
CAMPOS_MANIFEST = ["conjunto", "recurso", "url", "arquivo", "bytes", "baixado_em"]

sessao = requests.Session()
sessao.headers["User-Agent"] = "pos-afastamentos-pipeline/0.1"


def api(acao: str, **params) -> dict:
    url = f"{C.CKAN_BASE}/api/3/action/{acao}"
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = sessao.get(url, params=params, timeout=TIMEOUT)
            r.raise_for_status()
            corpo = r.json()
            if not corpo.get("success"):
                raise RuntimeError(corpo.get("error"))
            return corpo["result"]
        except (requests.RequestException, ValueError, RuntimeError) as e:
            if tentativa == TENTATIVAS:
                raise
            print(f"    falha ({e}); nova tentativa em {5 * tentativa}s")
            time.sleep(5 * tentativa)
    raise AssertionError("inalcançável")


def formato(rec: dict) -> str:
    f = (rec.get("format") or "").strip().lower()
    if f in FORMATOS:
        return f
    ext = Path(rec.get("url", "").split("?")[0]).suffix.lower().lstrip(".")
    return ext if ext in FORMATOS else ""


def nome_normalizado(rec: dict) -> str:
    base = rec.get("name") or Path(rec.get("url", "")).stem or rec["id"]
    base = re.sub(r"\.(csv|zip|xlsx)$", "", norm_texto(base))
    return re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:120] or rec["id"]


def escolher_recursos(recursos: list[dict]) -> list[dict]:
    """Mantém CSV/ZIP/XLSX; quando o mesmo nome existe em CSV e XLSX, fica com o CSV."""
    por_nome: dict[str, dict] = {}
    pref = {"csv": 0, "zip": 1, "xlsx": 2}
    for r in recursos:
        f = formato(r)
        if not f:
            continue
        n = nome_normalizado(r)
        atual = por_nome.get(n)
        if atual is None or pref[f] < pref[formato(atual)]:
            por_nome[n] = r
    return list(por_nome.values())


def baixar(url: str, destino: Path) -> int:
    tmp = destino.with_suffix(destino.suffix + ".part")
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            with sessao.get(url, stream=True, timeout=TIMEOUT) as r:
                r.raise_for_status()
                with open(tmp, "wb") as fh:
                    for bloco in r.iter_content(chunk_size=1 << 20):
                        fh.write(bloco)
            tmp.rename(destino)
            return destino.stat().st_size
        except requests.RequestException as e:
            tmp.unlink(missing_ok=True)
            if tentativa == TENTATIVAS:
                raise
            print(f"    falha ({e}); nova tentativa em {10 * tentativa}s")
            time.sleep(10 * tentativa)
    raise AssertionError("inalcançável")


def extrair(zip_path: Path) -> None:
    pasta = zip_path.with_suffix("")
    marcador = pasta / ".extraido"
    if marcador.exists():
        return
    pasta.mkdir(exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            # evita caminhos fora da pasta (zip slip)
            alvo = (pasta / Path(info.filename).name).resolve()
            if pasta.resolve() not in alvo.parents:
                continue
            with z.open(info) as src, open(alvo, "wb") as dst:
                while bloco := src.read(1 << 20):
                    dst.write(bloco)
    marcador.touch()
    print(f"    extraído em {pasta.relative_to(C.ROOT)}")


def ler_manifest() -> dict[str, dict]:
    if not MANIFEST.exists():
        return {}
    with open(MANIFEST, encoding="utf-8") as fh:
        return {r["arquivo"]: r for r in csv.DictReader(fh)}


def gravar_manifest(linhas: dict[str, dict]) -> None:
    with open(MANIFEST, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS_MANIFEST)
        w.writeheader()
        for k in sorted(linhas):
            w.writerow(linhas[k])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=None, help="máximo de arquivos por conjunto")
    ap.add_argument("--conjunto", choices=list(C.CONJUNTOS), help="baixar só este conjunto")
    ap.add_argument("--listar", action="store_true", help="lista os recursos sem baixar")
    ap.add_argument("--buscar", metavar="TERMO", help="procura conjuntos no portal e mostra os IDs")
    args = ap.parse_args()

    if args.buscar:
        res = api("package_search", q=args.buscar, rows=50)
        for p in res["results"]:
            print(f"{p['name']:<80} {p.get('title', '')}  ({len(p.get('resources', []))} recursos)")
        return

    C.RAW.mkdir(parents=True, exist_ok=True)
    manifest = ler_manifest()
    for nome, cfg in C.CONJUNTOS.items():
        if args.conjunto and nome != args.conjunto:
            continue
        if cfg["id"].startswith("TODO"):
            print(f"[{nome}] ID não configurado em config.CONJUNTOS — use --buscar para encontrá-lo. Pulando.")
            continue
        print(f"[{nome}] consultando {cfg['id']}")
        try:
            pacote = api("package_show", id=cfg["id"])
        except Exception as e:  # noqa: BLE001
            print(f"  ERRO ao consultar o conjunto: {e}")
            continue
        recursos = escolher_recursos(pacote.get("resources", []))
        print(f"  {len(recursos)} recursos de dados (de {len(pacote.get('resources', []))})")
        if args.limit:
            recursos = recursos[: args.limit]
        pasta = C.RAW / nome
        pasta.mkdir(exist_ok=True)
        for rec in recursos:
            ext = formato(rec)
            destino = pasta / f"{nome_normalizado(rec)}.{ext}"
            rel = str(destino.relative_to(C.ROOT))
            if args.listar:
                print(f"  {rec.get('name')} [{ext}] -> {rel}")
                continue
            if destino.exists():
                print(f"  já existe: {rel}")
            else:
                print(f"  baixando {rec.get('name')} -> {rel}")
                try:
                    tam = baixar(rec["url"], destino)
                except requests.RequestException as e:
                    print(f"    ERRO definitivo: {e}")
                    continue
                manifest[rel] = {
                    "conjunto": nome, "recurso": rec.get("name", ""), "url": rec["url"], "arquivo": rel,
                    "bytes": tam, "baixado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                }
                gravar_manifest(manifest)
            if ext == "zip":
                try:
                    extrair(destino)
                except zipfile.BadZipFile:
                    print(f"    ERRO: ZIP corrompido, apague {rel} e rode de novo")
    if not args.listar:
        gravar_manifest(manifest)
        print(f"Manifesto: {MANIFEST.relative_to(C.ROOT)}")


if __name__ == "__main__":
    main()
