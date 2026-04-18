# data/ — Arquivos de dados do CNP Dashboard

Todos os dados exibidos no dashboard vêm desta pasta. **Nenhum valor está fixo no código-fonte.**

## Arquivos gerados automaticamente (fetch_data.py)

| Arquivo | Conteúdo | Fonte |
|---|---|---|
| `prices.csv` | Preços semanais: Brent, Henry Hub, Diesel (EIA), Dólar, GLP P13, GNV, GLP Campos | Yahoo Finance + ANP |
| `ibge_mercado.csv` | PIB e população municipais | IBGE API |
| `cbio.csv` | Histórico de preços CBIO (B3) | Yahoo Finance |
| `dutos.geojson` | Malha dutoviária de GN: distribuição, transporte e escoamento (GeoJSON com geometrias) | EPE — Webmap Infraestrutura GN |
| `last_update.txt` | Data da última atualização | — |

**Para atualizar:** execute `python fetch_data.py` ou aguarde o GitHub Actions (toda segunda-feira).

---

## Arquivos para atualização manual

### `ben.csv` — Balanço Energético Nacional (BEN/EPE)
- **Colunas:** `ano, Transporte, Indústria, Residencial, Comercial, Agropecuário, Energético, Público` (valores em Mtep)
- **Fonte:** [EPE — BEN](https://www.epe.gov.br/pt/publicacoes-dados-abertos/publicacoes/balanco-energetico-nacional-ben)
- **Atualizar:** quando a EPE publicar nova edição do BEN (anual)

### `part_gn.csv` — Participação do gás natural por setor
- **Colunas:** `setor, pct_gn` (% do consumo energético do setor que é gás natural)
- **Fonte:** BEN/EPE — Tabela de Consumo por Fonte
- **Atualizar:** junto com o BEN

### `emissao_fator.csv` — Fator de emissão evitada por setor
- **Colunas:** `setor, fator` (tCO₂/Mtep — emissão evitada por substituição de GN fóssil por biometano)
- **Fonte:** EPE/IPCC
- **Atualizar:** quando houver revisão metodológica

### `seeg.csv` — Emissões GEE por setor (SEEG)
- **Colunas:** `setor, emissoes_mtco2e, ano_ref`
- **Fonte:** [SEEG / Instituto Clima e Sociedade](https://seeg.eco.br/)
- **Atualizar:** anualmente após publicação do SEEG

### `metas_renovabio.csv` — Metas anuais do RenovaBio
- **Colunas:** `ano, meta_milhoes_cbios`
- **Fonte:** [ANP — RenovaBio](https://www.gov.br/anp/pt-br/assuntos/renovabio)
- **Atualizar:** quando a ANP publicar metas do próximo ano

### `perfil_estados.csv` — Parâmetros de mercado por estado
- **Colunas:** `uf, industria_pct, transporte_pct, comercio_pct, agro_pct, outros_pct, consumo_gas_m3_ano, empresas_alvo_est, distancia_media_km`
- **Fonte:** BEN/EPE + CNPJ Receita Federal (estimativas internas CNP)
- **Atualizar:** quando houver revisão das estimativas de mercado

---

## Arquivos colocados manualmente em data/raw/

| Arquivo | Descrição |
|---|---|
| `anp_glp_YYYY.csv` | ANP GLP P13 varejo por ano |
| `anp_gnv_YYYY.csv` | ANP GNV varejo por ano |
| `anp_glp_campos_YYYY.xlsx` | Preços de gás por campo de produção |
| `ibge_pib_bruto.csv` | PIB municipal bruto do IBGE |
| `cbio_bruto.csv` | Histórico CBIO exportado da B3 |

O arquivo `data/empresas.csv` é gerado pelo script `build_receita_sp_ms.py` e colocado diretamente em `data/`.
