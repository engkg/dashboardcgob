import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import CSS_BASE, VERDE, PETROLEO, ESCURO, LARANJA, AMARELO, CINZA, PLOTLY_LAYOUT, sidebar_logo, nota, link_fonte

st.set_page_config(page_title="Preços de Energia — CNP", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS_BASE, unsafe_allow_html=True)

DATA_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "prices.csv")

# ── Conversões de unidade (idênticas ao Excel AnalisePrecoConsolidado) ────────
# Henry Hub: USD/MMBtu → R$/m³
#   1 Mcf = 28,3168 m³ ; 1 Mcf = 1,038 MMBtu  → 1 MMBtu = 28,3168/1,038 = 27,2801 m³
HH_M3_POR_MMBTU = 28.3168 / 1.038

# Diesel: USD/galão → R$/L (1 galão = 3,785 L)
DIESEL_L_POR_GALON = 3.785

LABELS = {
    "brent":         "Brent",
    "henry_hub":     "Henry Hub",
    "diesel_us":     "Diesel (EIA)",
    "dolar":         "Dólar",
    "glp_p13_brl":   "GLP P13 (varejo)",
    "gnv_brl":       "GNV",
    "glp_campos_brl":"GLP Campos (prod.)",
    "henry_hub_brl": "Henry Hub (R$/m³)",
    "diesel_brl":    "Diesel (R$/L)",
    "brent_brl":     "Brent (R$/bbl)",
}
UNIDADES = {
    "brent":         "USD/bbl",
    "henry_hub":     "USD/MMBtu",
    "diesel_us":     "USD/galão",
    "dolar":         "BRL/USD",
    "glp_p13_brl":   "R$/m³",
    "gnv_brl":       "R$/m³",
    "glp_campos_brl":"R$/m³",
    "henry_hub_brl": "R$/m³",
    "diesel_brl":    "R$/L",
    "brent_brl":     "R$/bbl",
}
CORES = {
    "brent":         PETROLEO,
    "henry_hub":     VERDE,
    "diesel_us":     LARANJA,
    "dolar":         AMARELO,
    "glp_p13_brl":   CINZA,
    "gnv_brl":       "#4A7C8E",
    "glp_campos_brl":"#8E6A4A",
    "henry_hub_brl": VERDE,
    "diesel_brl":    LARANJA,
    "brent_brl":     PETROLEO,
}
FONTES_URL = {
    "brent":         "https://finance.yahoo.com/quote/BZ%3DF/",
    "henry_hub":     "https://finance.yahoo.com/quote/NG%3DF/",
    "diesel_us":     "https://finance.yahoo.com/quote/HO%3DF/",
    "dolar":         "https://finance.yahoo.com/quote/BRL%3DX/",
    "glp_p13_brl":   "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos",
    "gnv_brl":       "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos",
    "glp_campos_brl":"https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos",
}


@st.cache_data(ttl=0)
def load():
    if not os.path.exists(DATA_FILE):
        return None
    df = pd.read_csv(DATA_FILE, index_col="date", parse_dates=True)
    df = df[df.index.notna()]
    if len(df) < 2:
        return None
    return df.sort_index()


def build_monthly(df_raw):
    """Agrega para médias mensais e calcula séries derivadas em BRL."""
    df = df_raw.copy()
    df.index = pd.to_datetime(df.index)
    df_m = df.resample("MS").mean()

    if "henry_hub" in df_m.columns and "dolar" in df_m.columns:
        df_m["henry_hub_brl"] = df_m["henry_hub"] * df_m["dolar"] / HH_M3_POR_MMBTU

    if "diesel_us" in df_m.columns and "dolar" in df_m.columns:
        df_m["diesel_brl"] = df_m["diesel_us"] * df_m["dolar"] / DIESEL_L_POR_GALON

    if "brent" in df_m.columns and "dolar" in df_m.columns:
        df_m["brent_brl"] = df_m["brent"] * df_m["dolar"]

    return df_m


def build_indices(df_m, colunas):
    """Normaliza para índice base 100 no primeiro mês com dado válido de cada série."""
    out = pd.DataFrame(index=df_m.index)
    for c in colunas:
        if c not in df_m.columns:
            continue
        serie = df_m[c].dropna()
        if serie.empty:
            continue
        base = serie.iloc[0]
        if base == 0:
            continue
        out[c] = df_m[c] / base * 100
    return out


df_raw = load()

with st.sidebar:
    sidebar_logo()
    if df_raw is not None:
        df_m = build_monthly(df_raw)
        periodos = {"6 meses": 6, "1 ano": 12, "2 anos": 24, "3 anos": 36, "5 anos": 60, "Tudo": 9999}
        periodo_sel = st.radio("Período histórico", list(periodos.keys()), index=1)
        n_meses = periodos[periodo_sel]
        st.markdown("---")
        series_disp = [c for c in df_m.columns if c in LABELS]
        # Default: preferir séries BRL derivadas em vez das brutas USD
        series_default = []
        for c in series_disp:
            if c == "henry_hub" and "henry_hub_brl" in series_disp:
                continue
            if c == "diesel_us" and "diesel_brl" in series_disp:
                continue
            if c == "brent" and "brent_brl" in series_disp:
                continue
            series_default.append(c)

        series_sel = st.multiselect(
            "Séries exibidas",
            series_disp,
            default=series_default,
            format_func=lambda x: f"{LABELS.get(x, x)} ({UNIDADES.get(x, '')})",
        )
        st.markdown("---")
        modo = st.radio("Modo de exibição", ["Valor original", "Índice (base 100)"], index=0)
        if modo == "Índice (base 100)":
            st.caption("Todas as séries partem de 100 no primeiro mês disponível de cada série — idêntico ao Excel de análise.")

st.markdown("""
<div class="page-header">
    <h1>Comparativo de Preços de Energia</h1>
    <p>Brent · Henry Hub · GLP P13 · GLP Campos · GNV · Diesel · Dólar &nbsp;|&nbsp; Médias mensais · Atualização: toda segunda-feira via GitHub Actions</p>
</div>
""", unsafe_allow_html=True)

if df_raw is None:
    st.warning("⚠️ **Dados não carregados.** Execute `python fetch_data.py` localmente ou aguarde a execução automática do GitHub Actions toda segunda-feira.")
    st.stop()

if not series_sel:
    st.warning("Selecione ao menos uma série no menu lateral.")
    st.stop()

ultima = df_raw.index[-1].strftime("%d/%m/%Y")
st.caption(f"Última coleta: **{ultima}** — dados reais do Yahoo Finance e ANP. Gráficos exibem médias mensais.")

df_win = df_m.tail(n_meses) if n_meses < 9999 else df_m
df_win = df_win[[c for c in series_sel if c in df_win.columns]].dropna(how="all")

if modo == "Índice (base 100)":
    df_plot = build_indices(df_win, series_sel)
else:
    df_plot = df_win.copy()

# ── KPIs ──────────────────────────────────────────────────────────────────────
st.markdown('<div class="sec-header">Última média mensal disponível</div>', unsafe_allow_html=True)
cols = st.columns(len(series_sel))
for i, cn in enumerate(series_sel):
    if cn not in df_plot.columns:
        continue
    serie = df_plot[cn].dropna()
    if serie.empty:
        continue
    v = serie.iloc[-1]
    vp = serie.iloc[-2] if len(serie) > 1 else v
    delta = (v - vp) / vp * 100 if vp else 0
    un = "Índice" if modo == "Índice (base 100)" else UNIDADES.get(cn, "")
    mes_ref = serie.index[-1].strftime("%m/%Y")
    with cols[i]:
        cor = CORES.get(cn, CINZA)
        delta_cls = "up" if delta >= 0 else "down"
        delta_sign = "+" if delta >= 0 else ""
        st.markdown(f"""
        <div class="kpi-card" style="border-color:{cor}">
            <div class="kpi-label">{LABELS.get(cn, cn)}</div>
            <div class="kpi-value">{v:,.3f}</div>
            <div class="kpi-delta {delta_cls}">{delta_sign}{delta:.1f}% vs mês anterior</div>
            <div class="kpi-sub">{un} · {mes_ref}</div>
        </div>
        """, unsafe_allow_html=True)

# ── Gráfico histórico ─────────────────────────────────────────────────────────
st.markdown('<div class="sec-header">Histórico de preços (médias mensais)</div>', unsafe_allow_html=True)
fig = go.Figure()
for cn in series_sel:
    if cn not in df_plot.columns:
        continue
    serie = df_plot[cn].dropna()
    if serie.empty:
        continue
    cor = CORES.get(cn, CINZA)
    un = "Índice" if modo == "Índice (base 100)" else UNIDADES.get(cn, "")
    fig.add_trace(go.Scatter(
        x=serie.index, y=serie.values, name=f"{LABELS.get(cn, cn)} ({un})",
        line=dict(color=cor, width=2),
        hovertemplate="%{x|%m/%Y}<br><b>%{y:,.3f}</b><extra></extra>",
    ))

titulo_y = "Índice (base 100)" if modo == "Índice (base 100)" else "Valor"
layout = dict(PLOTLY_LAYOUT)
layout["height"] = 450
layout["yaxis"] = dict(PLOTLY_LAYOUT["yaxis"], title=titulo_y)
fig.update_layout(**layout)
st.plotly_chart(fig, use_container_width=True)

nota(
    "<strong>Médias mensais:</strong> cada ponto = média das cotações semanais do mês (Yahoo Finance) ou média das pesquisas ANP. "
    "<strong>Henry Hub em R$/m³</strong> = USD/MMBtu × câmbio ÷ 27,28 (1 MMBtu = 28,3168/1,038 m³). "
    "<strong>Diesel em R$/L</strong> = USD/galão × câmbio ÷ 3,785 (1 galão = 3,785 L). "
    "<strong>Fonte:</strong> Yahoo Finance (Brent BZ=F, Henry Hub NG=F, Diesel HO=F, Dólar BRL=X) e ANP (GLP, GNV).",
    "fonte",
)

# ── Correlação ────────────────────────────────────────────────────────────────
if len(series_sel) >= 2:
    st.markdown('<div class="sec-header">Correlação entre séries (período selecionado)</div>', unsafe_allow_html=True)
    df_corr = df_win[[c for c in series_sel if c in df_win.columns]].dropna(how="all")
    corr = df_corr.corr().round(2)
    corr.index   = [LABELS.get(c, c) for c in corr.index]
    corr.columns = [LABELS.get(c, c) for c in corr.columns]
    fig_c = go.Figure(go.Heatmap(
        z=corr.values, x=corr.columns.tolist(), y=corr.index.tolist(),
        colorscale=[[0, "#b83232"], [0.5, "#f5f5f5"], [1, VERDE]],
        zmid=0, zmin=-1, zmax=1, text=corr.values, texttemplate="%{text}",
        hovertemplate="%{y} × %{x}: %{z:.2f}<extra></extra>",
    ))
    fig_c.update_layout(
        paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family="Poppins", color=ESCURO),
        height=260, margin=dict(l=0, r=0, t=10, b=0),
    )
    st.plotly_chart(fig_c, use_container_width=True)
    nota(
        "<strong>Correlação de Pearson:</strong> calculada sobre as médias mensais. "
        "+1 = movem-se juntas, 0 = sem relação linear, −1 = sentidos opostos.",
        "calc",
    )

# ── Fontes ────────────────────────────────────────────────────────────────────
st.markdown('<div class="sec-header">Fontes primárias dos dados</div>', unsafe_allow_html=True)
fontes_usadas = set()
for cn in series_sel:
    orig = cn
    for brl, raw in [("henry_hub_brl","henry_hub"),("diesel_brl","diesel_us"),("brent_brl","brent")]:
        if cn == brl:
            orig = raw
    if orig in FONTES_URL and orig not in fontes_usadas:
        st.markdown(f"[{LABELS.get(cn, cn)} — {UNIDADES.get(cn, '')}]({FONTES_URL[orig]})")
        fontes_usadas.add(orig)

with st.expander("Memória de cálculo — conversões de unidade"):
    st.markdown("""
| Série | Dado bruto (Yahoo Finance) | Conversão aplicada | Resultado exibido |
|---|---|---|---|
| Henry Hub | USD/MMBtu | × câmbio (R$/USD) ÷ 27,28 m³/MMBtu | **R$/m³** |
| Diesel | USD/galão | × câmbio (R$/USD) ÷ 3,785 L/galão | **R$/L** |
| Brent | USD/bbl | × câmbio (R$/USD) | **R$/bbl** |
| GLP P13 / GNV / GLP Campos | R$/m³ | — (ANP já em BRL) | **R$/m³** |
| Dólar | BRL/USD | — | **BRL/USD** |

**Fator Henry Hub:** 1 Mcf = 28,3168 m³ ; 1 Mcf = 1,038 MMBtu → **1 MMBtu = 27,28 m³**  
**Fator Diesel:** 1 galão = **3,785 L**  
Idêntico às fórmulas da planilha Excel AnalisePrecoConsolidado (aba "Tratamento de Dados").
    """)

with st.expander("Exportar dados"):
    df_exp = df_plot[[c for c in series_sel if c in df_plot.columns]].copy()
    df_exp.columns = [f"{LABELS.get(c, c)} ({UNIDADES.get(c, '')})" for c in df_exp.columns]
    df_exp.index = df_exp.index.strftime("%m/%Y")
    st.dataframe(df_exp.style.format("{:.4f}", na_rep="—"), use_container_width=True)
    st.download_button("Baixar CSV", df_exp.to_csv().encode("utf-8"), "precos_energia_cnp.csv", "text/csv")
