import json

import pytest

import config as C
from common import suprimir


@pytest.mark.parametrize("n,esperado", [(0, 0), (1, None), (9, None), (10, 10), (12345, 12345), (None, None)])
def test_suprimir(n, esperado):
    assert suprimir(n) == esperado


CAMPOS_CONTAGEM = {"n", "n_pre", "n_pos", "total", "observado"}
PROIBIDOS = {"dt_nasc", "data_nascimento", "municipio", "mun_resid", "cid", "despacho"}


def _percorrer(obj, caminho="$"):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield caminho, k, v
            yield from _percorrer(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _percorrer(v, f"{caminho}[{i}]")


def test_nenhum_n_entre_1_e_9_nos_jsons():
    arquivos = sorted(C.OUT.glob("*.json"))
    if not arquivos:
        pytest.skip("dashboard/public/data vazio: rode make_synthetic.py ou o pipeline")
    problemas = []
    for arq in arquivos:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        for caminho, k, v in _percorrer(dados):
            if k in CAMPOS_CONTAGEM and isinstance(v, (int, float)) and not isinstance(v, bool):
                # 'observado' em escala log (its razão) não é contagem
                if k == "observado" and not float(v).is_integer():
                    continue
                if 1 <= v < C.SUPRESSAO_MIN_N:
                    problemas.append(f"{arq.name} {caminho}.{k}={v}")
            if k in PROIBIDOS:
                problemas.append(f"{arq.name} {caminho}: campo proibido '{k}'")
    assert not problemas, "\n".join(problemas[:20])
