# Afastamentos do trabalho por ansiedade e depressão no Brasil: o que mudou depois de 2020?

**Live demo:** https://unrivaled-medovik-0197d5.netlify.app/

Estudo de ciência de dados com dashboard web sobre os **benefícios por incapacidade temporária** (antigo auxílio-doença, espécies 31 e 91) concedidos pelo INSS entre **2013 e 2025**. O foco são os transtornos mentais (CID-10, capítulo F), em especial **ansiedade (F41)** e **depressão (F32/F33)**, comparados a grupos de controle: doenças musculoesqueléticas (M) e lesões (S/T).

São cerca de 38 milhões de concessões, todas obtidas dos microdados públicos do Portal de Dados Abertos do INSS. O dashboard é um site estático: lê apenas agregados anonimizados e não depende de servidor.

---

## 1. Perguntas que os dados respondem

1. **Os afastamentos por ansiedade e depressão cresceram mais que os de outras causas depois de 2020?**
   O dashboard mostra índices com base pré-pandemia (mar/2019–fev/2020 = 100), a participação do capítulo F no total de concessões e uma série temporal interrompida (ITS) da razão F/controle.
2. **Quem foi mais afetado?**
   Compara pré (2017–2019) e pós (2023–2025) por sexo × faixa etária, ramo de atividade e UF de residência, com mapa e ranking.
3. **Quanto do crescimento vem de mudanças administrativas?**
   As séries marcam a pandemia (mar/2020), a antecipação sem perícia (abr/2020), a concessão por análise documental (set/2022) e o Atestmed (jul/2023). Como esses eventos afetam todas as causas, a razão F/controle ajuda a separar o efeito administrativo da mudança no perfil de adoecimento.

**Primeiros resultados (exploratórios, não causais):**
- Em 2025, as concessões por ansiedade chegaram a **3,6 vezes** o nível pré-pandemia (índice 359). Para comparação, depressão ficou em 214, musculoesquelético em 259 e lesões em 154.
- A participação do capítulo F no total de concessões subiu de cerca de 9% para cerca de 13%.
- O ITS da razão F/controle mostra saltos de nível na pandemia e no Atestmed, além de aceleração da tendência depois do Atestmed.

## 2. Como rodar localmente

### 2.1 Pré-requisitos

| Ferramenta | Versão | Para quê |
|---|---|---|
| Python | 3.11+ | pipeline de dados |
| Node.js | 20+ (testado com 22) | dashboard |
| `make` | qualquer | atalhos (opcional) |
| Disco livre | **~30 GB** | só para reprocessar os microdados |

### 2.2 Instalação

```bash
git clone <url-do-repositorio> && cd POS
make setup
```

O `make setup` equivale a:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r pipeline/requirements.txt
cd dashboard && npm install
```

### 2.3 Só ver o dashboard (sem baixar nada)

Os agregados já gerados estão versionados em `dashboard/public/data/`, então dá para abrir o dashboard direto:

```bash
make dev            # http://localhost:5173
```

### 2.4 Baixar os dados e reprocessar do zero

Os microdados do INSS **não ficam no repositório**: são cerca de 25 GB, e o `.gitignore` deixa `data/raw/` e `data/clean/` de fora. Para reproduzir tudo:

```bash
# 1. (opcional) Teste rápido: baixa 1 arquivo de cada conjunto para conferir acesso e colunas
make download-teste
make inspecionar          # DESCRIBE de um arquivo por conjunto + colunas detectadas

# 2. Download completo dos microdados (~100 arquivos, ~25 GB após extração)
make download             # = python pipeline/01_download.py

# 3. Malha das UFs do IBGE (já versionada; só se quiser baixar de novo)
make geo

# 4. Pipeline: harmonização → agregados → modelos → qualidade (~40 min)
make pipeline

# 5. Testes (normalização, SQL, integração e varredura de supressão n<10)
make test

# 6. Dashboard
make dev                  # desenvolvimento
make build                # versão estática em dashboard/dist/
```

**Sobre o download:**
- O `01_download.py` consulta a API CKAN do INSS, baixa os arquivos em streaming para `data/raw/<conjunto>/`, extrai os ZIPs e grava `data/raw/manifest.csv`.
- **Arquivos que já existem são pulados.** Se a conexão cair, basta rodar `make download` de novo.
- Os arquivos vêm de um bucket S3 que às vezes limita a velocidade, então o download completo pode levar horas.
- Para baixar um conjunto específico: `python pipeline/01_download.py --conjunto concedidos_2012_2018`.
- Para ver os recursos sem baixar: `--listar`. Para procurar conjuntos no portal: `--buscar "beneficios concedidos"`.

**Sem os microdados**, `make synthetic` gera JSONs fictícios no mesmo formato, para desenvolver o frontend. Nesse caso o dashboard mostra a faixa "DADOS SINTÉTICOS". Rode `make pipeline` para voltar aos dados reais.

### 2.5 Atualizar com meses novos

```bash
make download && make pipeline && make test
```

O período analisado está fixado em `PERIODO_MIN`/`PERIODO_MAX` em `pipeline/config.py` (2013-01 a 2025-12). A partir de **set/2026**, o INSS mudou o layout dos arquivos: as colunas têm nomes novos e o município de residência não traz mais a UF. Estender o período exige ajustar o `02_harmonize.py`.

### 2.6 Deploy (Netlify)

O site é 100% estático. O `netlify.toml` na raiz configura:

- pasta base `dashboard`;
- comando de build `npm ci && npm run build`;
- pasta de publicação `dist`;
- redirect de SPA.

O Netlify **não roda o pipeline Python**. Ele publica os JSONs que estão em `dashboard/public/data/`. Para atualizar o site, rode `make pipeline` localmente, faça commit dos JSONs e dê push. Sem git, outra opção é arrastar `dashboard/dist/` para o Netlify Drop.

## 3. Bases de dados utilizadas

### 3.1 Microdados de benefícios concedidos (fonte principal)

Vêm do [Portal de Dados Abertos do INSS](https://dadosabertos.inss.gov.br) (CKAN), com **um registro por benefício concedido**.

| Conjunto (`config.CONJUNTOS`) | ID no portal | Período | Formato |
|---|---|---|---|
| `concedidos_2012_2018` | `beneficios-concedidos-dez-2012-a-nov-2018-plano-de-dados-abertos-jun-2023-a-jun-2025` | dez/2012 – nov/2018 | 1 ZIP por ano com um `.txt` de ~1,2 GB (latin-1, `;`) |
| `concedidos_2019_2023` | `inss-beneficios-concedidos` | dez/2018 – mai/2023 | CSV por mês até abr/2021, depois ZIP com CSV |
| `concedidos_pda_2023` | `beneficios-concedidos-plano-de-dados-abertos-jun-2023-a-dez-2027` | jun/2023 em diante | XLSX por mês, com uma linha de título antes do cabeçalho e datas como número serial do Excel |

Peculiaridades tratadas pelo pipeline:
- O arquivo "CSV" de fev/2025 é, na verdade, um XLSX. O pipeline identifica o formato pelos bytes iniciais do arquivo.
- A coluna `UF` é a UF da **agência** (APS). A UF de **residência** vem do prefixo de "Mun Resid" (`15116-PE-Recife` → `PE`), e a UF da agência só é usada quando esse campo falta.
- Os arquivos de 2019–2023 não têm "Ramo Atividade" nem "Dt DIB".
- Nas competências que aparecem em mais de um conjunto, vence o de maior prioridade (o mais recente).
- **Não falta nenhum mês de 2013 a 2025.**

### 3.2 Fontes complementares

| Fonte | Uso | Arquivo |
|---|---|---|
| [Informe de Previdência Social, jul/2025](https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/informes-de-previdencia-social/2025/informe-julho-2025.pdf) | validação dos totais anuais do capítulo F (espécies 31, 32, 91 e 92) em 2021–2025 | `data/reference/validacao_informe_2025.csv` |
| [API de malhas do IBGE](https://servicodados.ibge.gov.br/api/docs/malhas) | mapa coroplético por UF | `dashboard/public/data/br_uf.geojson` |
| Linha do tempo administrativa (leis e portarias) | marcações nas séries e intervenções do ITS | `data/reference/eventos.csv` |
| UF → região (IBGE) | agregação regional | `data/reference/uf_regiao.csv` |
| Contribuintes por UF (AEPS/RAIS), **ainda não preenchido** | taxa por 100 mil no mapa | `data/reference/denominadores.csv` (`ano,uf,populacao_referencia,fonte`) |

### 3.3 Validação contra o Informe jul/2025

Total do capítulo F, espécies 31, 32, 91 e 92:

| Ano | Pipeline | Informe | Diferença |
|---|---|---|---|
| 2021 | 200.228 | 188.138 | +6,4% |
| 2022 | 209.124 | 209.137 | 0,0% |
| 2023 | 288.902 | 288.952 | 0,0% |
| 2024 | 478.444 | 478.443 | 0,0% |
| 2025 | 564.373 | 559.983 | +0,8% |

O excesso de 2021 se concentra em mar–abr/2021. A hipótese, ainda não confirmada, é a antecipação sem perícia renovada pela Lei 14.131/2021.

## 4. Como foi construído

### 4.1 Arquitetura

```
 Portal INSS (CKAN) ──01_download──▶ data/raw/        (~25 GB, fora do git)
                                        │
                         02_harmonize   ▼  DuckDB
                                     data/clean/AAAA-MM.parquet   (esquema canônico, só 31/91)
                                     data/clean/totais_especie.parquet (todas as espécies × letra CID)
                                        │
        03_aggregate · 04_models · 05_quality  (supressão n<10)
                                        ▼
                              dashboard/public/data/*.json  (~1,2 MB, versionado)
                                        │
                                        ▼
                    Vite + React + TypeScript + ECharts  ──build──▶ site estático (Netlify)
```

| Camada | Tecnologia |
|---|---|
| Coleta e processamento | Python 3.11+, DuckDB, pandas, pyarrow, requests, openpyxl |
| Modelagem | statsmodels (OLS com erros HAC para o ITS, STL) |
| Frontend | Vite, React 18, TypeScript, ECharts 5 (`echarts-for-react`) |
| Testes | pytest, incluindo uma varredura que garante que nenhum JSON publica `n` entre 1 e 9 |

### 4.2 Etapas do pipeline (`pipeline/`)

| Script | O que faz |
|---|---|
| `config.py` | caminhos, IDs dos conjuntos, padrões de colunas, grupos de CID, período, base do índice, intervenções |
| `01_download.py` | download via API CKAN, retomável, com extração dos ZIPs e manifesto |
| `02_harmonize.py` | detecta encoding, delimitador e colunas de cada arquivo, normaliza os campos, deduplica entre conjuntos e grava um parquet por competência |
| `03_aggregate.py` | série mensal, perfis por sexo × idade e por ramo, UF e eventos |
| `04_models.py` | índices, participação, ITS, STL e variação pré × pós |
| `05_quality.py` | meses faltantes, % de CID e ramo ignorados, validação contra o Informe |
| `make_synthetic.py` / `download_geo.py` | dados fictícios para desenvolver o front / malha do IBGE |
| `normaliza.py`, `common.py` | funções de normalização (testadas) e utilitários (supressão, JSON) |

**Detalhes da harmonização:**
- Os nomes das colunas variam entre períodos. O pipeline as reconhece por padrões (`config.PADROES_COLUNAS`) e registra o que detectou em `data/clean/mapeamento_colunas.csv`, para revisão.
- Campos categóricos (espécie, CID, sexo, UF, ramo) são normalizados em Python sobre os **valores distintos** e depois aplicados com join no DuckDB. Assim a harmonização de cerca de 38 milhões de linhas leva uns 40 minutos.

### 4.3 Esquema de dados

**Parquet harmonizado (`data/clean/AAAA-MM.parquet`, só espécies 31 e 91):**

| coluna | tipo | regra |
|---|---|---|
| `competencia` | DATE | 1º dia do mês de concessão |
| `especie_cod` | VARCHAR | `31` (previdenciário) ou `91` (acidentário); o texto da espécie é mapeado para o código |
| `cid` / `cid3` | VARCHAR | `cid` é o valor original; `cid3` são os 3 primeiros caracteres alfanuméricos no formato letra+2 dígitos, ou NULL |
| `sexo` | VARCHAR | `Feminino`, `Masculino` ou `Ignorado` |
| `dt_nasc`, `dib` | DATE | usadas só para calcular a idade, **nunca publicadas** |
| `idade` / `faixa_idade` | INTEGER / VARCHAR | anos completos na DIB (ou na competência), válida entre 14 e 100; faixas `<25`, `25-34`, `35-44`, `45-54` e `55+` |
| `uf` / `regiao` | VARCHAR | UF de residência (a da agência só quando a de residência falta) e a região correspondente |
| `ramo` / `clientela` | VARCHAR | como vêm na fonte; vazio vira `Ignorado` |
| `despacho` | VARCHAR | tipo de concessão (ex.: análise documental) |
| `fonte_conjunto` | VARCHAR | conjunto de origem do registro |

**Grupos de CID**, avaliados na ordem, valendo o primeiro que casar:

| Grupo | Regra | Papel |
|---|---|---|
| CID ignorado | `cid3 IS NULL` | qualidade |
| Ansiedade | `F41` | foco |
| Depressão | `F32`, `F33` | foco |
| Outros F | demais `F*` | capítulo F |
| Musculoesq. (M) | `M*` | controle |
| Lesões (S/T) | `S*`, `T*` | controle |
| Outras causas | resto | — |

**JSONs publicados (`dashboard/public/data/`), a única interface entre o pipeline e o frontend:**

| arquivo | conteúdo |
|---|---|
| `serie_mensal.json` | `competencia, grupo, especie, n` |
| `perfil_sexo_idade.json` | `ano, grupo, sexo, faixa_idade, n` |
| `perfil_ramo.json` | `ano, grupo, ramo, n` |
| `uf.json` | `ano, grupo, uf, regiao, n, taxa_100mil` |
| `indices.json` | índice anual e mensal (média móvel de 12 meses), base mar/2019–fev/2020 = 100 |
| `participacao.json` | participação de F41, F32/F33 e do capítulo F no total, por mês |
| `its.json` | coeficientes (IC 95%, p), ajuste e contrafactual do ITS |
| `stl.json` | tendência, sazonalidade e resíduo por grupo |
| `perfil_variacao.json` | variação pré (2017–19) × pós (2023–25) por sexo × idade, ramo e UF |
| `qualidade.json` / `validacao.json` | qualidade por mês e comparação com o Informe |
| `eventos.json` / `meta.json` | linha do tempo; data de geração, período, regras e flag `sintetico` |

**Modelo ITS**, regressão segmentada OLS com dummies de mês e erros HAC (12 defasagens):

`y_t = β0 + β1·t + β2·D_pandemia + β3·(t−t_pandemia)·D_pandemia + β4·D_atestmed + β5·(t−t_atestmed)·D_atestmed + sazonalidade + ε`

O modelo é ajustado para cada grupo e para o **log da razão (Ansiedade + Depressão) / (M + S/T)**, numa abordagem do tipo diferença-em-diferenças.

### 4.4 Privacidade (LGPD)

- Os microdados ficam só na máquina local (`data/raw`, `data/clean`), fora do git.
- O frontend lê **apenas agregados**. Toda célula com `1 ≤ n < 10` é publicada como `null` e aparece como "< 10", nunca como zero.
- Data de nascimento, município e combinações finas de atributos **nunca são publicados**. A suíte `make test` verifica isso em todos os JSONs.

### 4.5 Dashboard (`dashboard/`)

O dashboard tem cinco abas: **Visão geral**, **Comparação de causas**, **Quem foi afetado**, **Território** e **Notas metodológicas**.

- Os filtros globais (período, espécie, grupos e métrica) ficam sincronizados na URL, então uma vista pode ser compartilhada pelo link.
- Cada grupo tem sempre a mesma cor, e todo gráfico tem uma opção "ver tabela".
- Os eventos administrativos aparecem como linhas tracejadas nas séries.

## 5. Estrutura de pastas

```
POS/
├── Makefile                 # setup, download, pipeline, test, dev, build...
├── netlify.toml             # deploy estático
├── pipeline/                # scripts numerados + config + testes (pytest)
├── data/
│   ├── raw/                 # microdados do INSS (gitignore)
│   ├── clean/               # parquets harmonizados (gitignore)
│   └── reference/           # eventos, UF→região, validação, denominadores
└── dashboard/
    ├── public/data/         # JSONs agregados (saída do pipeline, versionada)
    └── src/                 # data/ (tipos, hooks, paleta), components/, pages/
```

## 6. Limitações

- **Concessões ≠ pessoas:** a mesma pessoa pode receber mais de um benefício no período.
- **CID ignorado:** a proporção varia no tempo, com pico de cerca de 17% em abr/2020 durante a antecipação sem perícia, e pode criar tendências artificiais.
- **Ramo de atividade:** na prática equivale à clientela (cerca de 97% "Comerciário", ou seja, urbano). A coluna não existe nos arquivos de 2019–2023.
- **Mudanças administrativas** alteram o volume e o registro de todas as causas. Por isso as razões F/controle importam mais que os valores absolutos.
- **Datas dos eventos** ainda não foram conferidas no texto legal (`confirmado=nao` em `eventos.csv`).
- **Taxa por 100 mil** ainda não está disponível, porque `denominadores.csv` está vazio. Por isso o mapa mostra valores absolutos.
- **Números da imprensa** (ex.: cerca de 472 mil afastamentos por transtornos mentais em 2024) vêm de extrações sob demanda do Ministério, com critérios possivelmente diferentes.
- Os modelos são **descritivos e exploratórios**, não causais.

## 7. Referências

- Portal de Dados Abertos do INSS: https://dadosabertos.inss.gov.br
- Portal Brasileiro de Dados Abertos (INSS): https://dados.gov.br/dados/organizacoes/visualizar/instituto-nacional-do-seguro-social
- Informe de Previdência Social, julho/2025: https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/informes-de-previdencia-social/2025/informe-julho-2025.pdf
- BEPS e AEPS: https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/Dados-estatisticos-previdencia-social-e-inss
- API de malhas do IBGE: https://servicodados.ibge.gov.br/api/docs/malhas
- Lei 13.982/2020, Lei 14.131/2021, Lei 14.441/2022 e Portaria Conjunta MPS/INSS nº 38/2023 (Diário Oficial da União)
