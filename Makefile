PY ?= .venv/bin/python
NPM ?= npm

.PHONY: setup download download-teste inspecionar pipeline synthetic geo dev build test

setup:
	python3 -m venv .venv
	$(PY) -m pip install -r pipeline/requirements.txt
	cd dashboard && $(NPM) install

download:
	$(PY) pipeline/01_download.py

# 1 arquivo por conjunto, para conferir IDs e colunas antes do download completo
download-teste:
	$(PY) pipeline/01_download.py --limit 1

# DESCRIBE de 1 arquivo por conjunto + colunas detectadas (para revisar MAPA_COLUNAS)
inspecionar:
	$(PY) pipeline/02_harmonize.py --inspecionar

pipeline:
	$(PY) pipeline/02_harmonize.py
	$(PY) pipeline/03_aggregate.py
	$(PY) pipeline/04_models.py
	$(PY) pipeline/05_quality.py

# Só usa a biblioteca padrão: roda mesmo sem o venv.
synthetic:
	python3 pipeline/make_synthetic.py

# Baixa a malha de UFs do IBGE para dashboard/public/data/br_uf.geojson
geo:
	python3 pipeline/download_geo.py

dev:
	cd dashboard && $(NPM) run dev

build:
	cd dashboard && $(NPM) run build

test:
	$(PY) -m pytest pipeline/tests
