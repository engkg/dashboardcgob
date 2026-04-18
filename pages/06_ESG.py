import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import CSS_BASE, VERDE, PETROLEO, ESCURO, LARANJA, AMARELO, CINZA, PLOTLY_LAYOUT, sidebar_logo, nota, link_fonte

st.set_page_config(page_title="ESG & CBIO — CNP", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS_BASE, unsafe_allow_html=True)

DATA_DIR      = os.path.join(os.path.dirname(__file__), "..", "data")
CBIO_FILE     = os.path.join(DATA_DIR, "cbio.csv")
SEEG_FILE     = os.path.join(DATA_DIR, "seeg.csv")
RENOVABIO_FILE= os.path.join(DATA_DIR, "metas_renovabio.csv")


# ── Carregamento sem fallback ─────────────────────────────────────────────────
@st.cache_data(ttl=0)
def load_cbio():
    if os.path.exists(CBIO_FILE):
        df = pd.read_csv(CBIO_FILE, index_col="date", parse_dates=True)
        df = df[df["preco_cbio"].notna()]
        if len(df) >= 4:
            return df.sort_index()
    return None

@st.cache_data(ttl=3600)
def load_seeg():
    if os.path.exists(SEEG_FILE):
        df = pd.read_csv(SEEG_FILE)
        if {"setor","emissoes_mtco2e"}.issubset(df.columns):
            return df
    return None

@st.cache_data(ttl=3600)
def load_renovabio():
    if os.path.exists(RENOVABIO_FILE):
        df = pd.read_csv(RENOVABIO_FILE)
        if {"ano","meta_milhoes_cbios"}.issubset(df.columns):
            return df.sort_values("ano")
    return None


df_cbio_raw  = load_cbio()
df_seeg      = load_seeg()
df_renovabio = load_renovabio()

cbio_ok      = df_cbio_raw is not None
seeg_ok      = df_seeg is not None
renovabio_ok = df_renovabio is not None

with st.sidebar:
    sidebar_logo()
    if cbio_ok:
        volume_cbio = st.number_input("Volume CBIOs da CNP (unid.)", value=10000, step=1000)
        st.caption("Estime a receita potencial com base nos CBIOs gerados pela operação.")
    else:
        volume_cbio = 10000
    st.markdown("---")
    st.caption("""
**O que é CBIO?**
Crédito de Descarbonização (Lei RenovaBio 13.576/2017). Cada CBIO = descarbonização de 1 tCO2e. Produtores certificados emitem CBIOs, negociados na B3. Distribuidoras têm metas anuais obrigatórias.
    """)

st.markdown("""
<div class="page-header">
    <h1>ESG & CBIO</h1>
    <p>Emissões SEEG por setor · Preço CBIO · Metas RenovaBio · Simulador de receita</p>
</div>
""", unsafe_allow_html=True)

# ── Aviso de dados ausentes ───────────────────────────────────────────────────
dados_ausentes = []
if not seeg_ok:
    dados_ausentes.append("`data/seeg.csv` — colunas: `setor, emissoes_mtco2e, ano_ref`")
if not renovabio_ok:
    dados_ausentes.append("`data/metas_renovabio.csv` — colunas: `ano, meta_milhoes_cbios`")
if not cbio_ok:
    dados_ausentes.append("`data/cbio.csv` — gerado por `python fetch_data.py` (CBIO via Yahoo Finance)")

if dados_ausentes:
    st.warning("⚠️ **Alguns dados não foram encontrados:**")
    st.markdown("<br>".join(f"• {a}" for a in dados_ausentes), unsafe_allow_html=True)
    st.markdown("""
**Fonte SEEG:** [seeg.eco.br](https://seeg.eco.br/) — publicação anual, atualizar `data/seeg.csv` a cada edição.  
**Fonte RenovaBio:** [ANP — RenovaBio](https://www.gov.br/anp/pt-br/assuntos/renovabio) — metas publicadas anualmente pela ANP.  
**Fonte CBIO:** execute `python fetch_data.py` — busca cotação via Yahoo Finance (CBIO3.SA / CBIO11.SA).
    """)
    if not cbio_ok and not seeg_ok and not renovabio_ok:
        st.stop()

# ── KPIs CBIO ─────────────────────────────────────────────────────────────────
if cbio_ok:
    df_cbio_raw["ano"] = df_cbio_raw.index.year
    df_hist = df_cbio_raw.groupby("ano")["preco_cbio"].mean().reset_index()
    df_hist.columns = ["ano","preco"]
    preco_atual = df_cbio_raw["preco_cbio"].iloc[-1]
    ultima_data = df_cbio_raw.index[-1].strftime("%d/%m/%Y")
    receita_est = preco_atual * volume_cbio

    st.markdown(f'<div class="sec-header">Painel CBIO — {df_hist["ano"].iloc[-1]} | Última cotação B3: {ultima_data}</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    for col, label, val, sub, cor in [
        (c1,"Preço CBIO",f"R$ {preco_atual:.2f}",f"por crédito em {ultima_data}",VERDE),
        (c2,"Receita estimada CNP",f"R$ {receita_est:,.0f}",f"{volume_cbio:,} CBIOs × R$ {preco_atual:.2f}",LARANJA),
    ]:
        with col:
            st.markdown(f"""<div class="kpi-card" style="border-color:{cor}">
                <div class="kpi-label">{label}</div><div class="kpi-value">{val}</div>
                <div class="kpi-sub">{sub}</div></div>""", unsafe_allow_html=True)

tab1, tab2, tab3 = st.tabs(["Histórico CBIO", "Emissões SEEG", "Simulador de receita"])

with tab1:
    if not cbio_ok:
        st.warning("⚠️ Dados CBIO não carregados. Execute `python fetch_data.py` para buscar preços da B3.")
    else:
        fig_cbio = go.Figure()
        fig_cbio.add_trace(go.Scatter(
            x=df_hist["ano"], y=df_hist["preco"], name="Preço médio anual CBIO (R$)",
            line=dict(color=PETROLEO, width=2.5), marker=dict(size=7),
            hovertemplate="%{x}: R$ %{y:.2f}<extra></extra>",
        ))
        fig_cbio.add_trace(go.Scatter(
            x=df_cbio_raw.index, y=df_cbio_raw["preco_cbio"],
            name="Cotação semanal B3", line=dict(color=VERDE, width=1, dash="dot"),
            opacity=0.55, hovertemplate="%{x|%d/%m/%Y}: R$ %{y:.2f}<extra></extra>",
        ))

        if renovabio_ok:
            # Sobrepõe metas RenovaBio no eixo secundário
            fig_cbio.add_trace(go.Bar(
                x=df_renovabio["ano"], y=df_renovabio["meta_milhoes_cbios"],
                name="Meta RenovaBio (mi CBIOs)", marker_color=AMARELO, opacity=0.45,
                yaxis="y2", hovertemplate="%{x}: %{y:.1f} mi CBIOs (meta)<extra></extra>",
            ))

        layout_c = dict(PLOTLY_LAYOUT)
        layout_c["height"] = 360
        layout_c["yaxis"]  = dict(title="R$/CBIO", gridcolor="#f0f0f0")
        if renovabio_ok:
            layout_c["yaxis2"] = dict(title="Mi CBIOs (meta)", overlaying="y", side="right", showgrid=False)
        layout_c["hovermode"] = "x unified"
        fig_cbio.update_layout(**layout_c)
        st.plotly_chart(fig_cbio, use_container_width=True)

        nota(f"""
        Cotações semanais reais da B3 carregadas de <code>data/cbio.csv</code> via Yahoo Finance.
        Última cotação disponível: <strong>R$ {preco_atual:.2f}</strong> em {ultima_data}.
        {'Metas RenovaBio carregadas de <code>data/metas_renovabio.csv</code>.' if renovabio_ok else ''}
        <strong>O que é CBIO?</strong> Crédito de Descarbonização (RenovaBio, Lei 13.576/2017). 1 CBIO = 1 tCO2e evitada.
        ""","fonte")
        link_fonte("ANP — RenovaBio", "https://www.gov.br/anp/pt-br/assuntos/renovabio")
        link_fonte("B3 — CBIO3.SA", "https://www.b3.com.br/")

with tab2:
    if not seeg_ok:
        st.warning("⚠️ Dados SEEG não carregados. Crie `data/seeg.csv` com colunas `setor, emissoes_mtco2e, ano_ref`.")
        st.markdown("""
**Fonte:** [SEEG / Instituto Clima e Sociedade](https://seeg.eco.br/) — publicação anual.  
Baixe os dados do SEEG e salve em `data/seeg.csv` com as colunas: `setor`, `emissoes_mtco2e`, `ano_ref`.
        """)
    else:
        ano_ref = df_seeg["ano_ref"].iloc[0] if "ano_ref" in df_seeg.columns else "—"
        df_seeg_s = df_seeg.sort_values("emissoes_mtco2e", ascending=True)
        cl, cr = st.columns(2)
        with cl:
            fig_s = go.Figure(go.Bar(
                x=df_seeg_s["emissoes_mtco2e"], y=df_seeg_s["setor"], orientation="h",
                marker=dict(color=df_seeg_s["emissoes_mtco2e"].tolist(),
                            colorscale=[[0,VERDE],[0.5,AMARELO],[1,LARANJA]],
                            cmin=0, cmax=df_seeg_s["emissoes_mtco2e"].max()*1.1),
                text=df_seeg_s["emissoes_mtco2e"].apply(lambda x: f"{x:.0f} Mt"), textposition="outside",
                hovertemplate="%{y}: %{x:.1f} MtCO2e<extra></extra>",
            ))
            layout_s = dict(PLOTLY_LAYOUT); layout_s["height"] = 300
            layout_s["xaxis"] = dict(title="MtCO2e", range=[0, df_seeg_s["emissoes_mtco2e"].max()*1.3])
            layout_s["yaxis"] = dict(autorange="reversed", tickfont=dict(size=11))
            fig_s.update_layout(**layout_s)
            st.plotly_chart(fig_s, use_container_width=True)
        with cr:
            total = df_seeg["emissoes_mtco2e"].sum()
            fig_p = go.Figure(go.Pie(
                labels=df_seeg["setor"].tolist(), values=df_seeg["emissoes_mtco2e"].tolist(), hole=0.42,
                marker=dict(colors=[PETROLEO,VERDE,LARANJA,AMARELO,CINZA,"#4A7C8E"]),
                hovertemplate="%{label}: %{value:.1f} Mt (%{percent})<extra></extra>",
            ))
            fig_p.update_layout(
                paper_bgcolor="white", plot_bgcolor="white",
                font=dict(family="Poppins", color=ESCURO, size=11),
                height=300, margin=dict(l=0,r=0,t=10,b=0),
                legend=dict(font=dict(size=10)),
                annotations=[dict(text=f"{total:.0f} Mt", x=0.5, y=0.5, showarrow=False,
                                  font=dict(family="Poppins", size=16, color=ESCURO))],
            )
            st.plotly_chart(fig_p, use_container_width=True)
        nota(f"""
        Emissões em MtCO2e (Megatoneladas de CO2 equivalente) — ano de referência: {ano_ref}.
        <strong>Fonte:</strong> SEEG / Instituto Clima e Sociedade (<code>data/seeg.csv</code>).
        Dados atualizados a cada edição anual do SEEG.
        ""","fonte")
        link_fonte("SEEG — Sistema de Estimativas de Emissões", "https://seeg.eco.br/")

with tab3:
    st.markdown('<div class="sec-header">Simulador interativo de receita CBIO</div>', unsafe_allow_html=True)

    if not cbio_ok:
        preco_ref = None
        data_ref  = "—"
        st.info("ℹ️ Dados CBIO não carregados — ajuste o preço manualmente abaixo.")
    else:
        preco_ref = float(preco_atual)
        data_ref  = ultima_data

    with st.container(border=True):
        cs1, cs2 = st.columns(2)
        with cs1:
            vol_sim    = st.slider("Volume de CBIOs gerados (unid.)", 1000, 500000, volume_cbio, step=1000, key="vs")
            preco_sim_default = int(preco_ref) if preco_ref is not None else 40
            preco_sim  = st.slider("Preço CBIO (R$/crédito)", 20, 150, preco_sim_default, key="ps")
        with cs2:
            anos_sim   = st.slider("Horizonte (anos)", 1, 10, 5, key="as_")
            crescimento= st.slider("Crescimento anual do volume (%)", 0, 30, 10, key="cs_")

        receitas_anos = []
        vol_acum = vol_sim
        for a in range(1, anos_sim+1):
            receitas_anos.append(vol_acum * preco_sim)
            vol_acum *= (1 + crescimento/100)
        receita_total_sim = sum(receitas_anos)

        c1s, c2s, c3s = st.columns(3)
        for col, lb, vl, co in [
            (c1s,"Receita no ano 1",f"R$ {receitas_anos[0]:,.0f}",VERDE),
            (c2s,f"Receita no ano {anos_sim}",f"R$ {receitas_anos[-1]:,.0f}",PETROLEO),
            (c3s,"Total acumulado",f"R$ {receita_total_sim/1e6:.2f} mi",LARANJA),
        ]:
            with col:
                st.markdown(f"""<div class="kpi-card" style="border-color:{co}">
                    <div class="kpi-label">{lb}</div><div class="kpi-value">{vl}</div></div>""",
                    unsafe_allow_html=True)

        fig_sim = go.Figure()
        fig_sim.add_trace(go.Bar(
            x=list(range(1, anos_sim+1)),
            y=[r/1e6 for r in receitas_anos],
            marker_color=[VERDE if i < anos_sim//2 else PETROLEO for i in range(anos_sim)],
            name="Receita por ano (R$ mi)",
            hovertemplate="Ano %{x}: R$ %{y:.3f} mi<extra></extra>",
        ))
        fig_sim.add_trace(go.Scatter(
            x=list(range(1, anos_sim+1)),
            y=np.cumsum([r/1e6 for r in receitas_anos]).tolist(),
            name="Acumulado (R$ mi)",
            line=dict(color=AMARELO, width=2.5), yaxis="y2",
            hovertemplate="Ano %{x}: R$ %{y:.3f} mi acum.<extra></extra>",
        ))
        layout_sim = dict(PLOTLY_LAYOUT); layout_sim["height"] = 300
        layout_sim["xaxis"]  = dict(title="Ano", dtick=1)
        layout_sim["yaxis"]  = dict(title="Receita anual (R$ mi)", gridcolor="#f0f0f0")
        layout_sim["yaxis2"] = dict(title="Acumulado (R$ mi)", overlaying="y", side="right")
        fig_sim.update_layout(**layout_sim)
        st.plotly_chart(fig_sim, use_container_width=True)

        fonte_preco = f"cotação B3 de {data_ref}" if cbio_ok else "ajuste manual"
        nota(f"""
        <strong>Memória de cálculo — Simulador CBIO:</strong><br>
        Receita do ano n = Volume_inicial × (1 + taxa_crescimento)^(n−1) × Preço_CBIO<br>
        Volume_inicial = {vol_sim:,} CBIOs · taxa = {crescimento/100:.2f} a.a. · Preço = R$ {preco_sim:.2f}/CBIO ({fonte_preco})<br>
        Ano 1: {vol_sim:,} × 1 × R$ {preco_sim:.2f} = <strong>R$ {receitas_anos[0]:,.0f}</strong><br>
        Ano {anos_sim}: {vol_sim:,} × (1 + {crescimento/100:.2f})^{anos_sim-1} × R$ {preco_sim:.2f} = <strong>R$ {receitas_anos[-1]:,.0f}</strong><br>
        Total acumulado = <strong>R$ {receita_total_sim/1e6:.3f} mi</strong>
        ""","calc")

with st.expander("Exportar dados"):
    if cbio_ok:
        df_exp1 = df_hist.copy()
        df_exp1.columns = ["Ano","Preço CBIO médio (R$)"]
        st.markdown("**Histórico CBIO:**")
        st.dataframe(df_exp1, use_container_width=True)
        st.download_button("Baixar CBIO", df_exp1.to_csv(index=False).encode("utf-8"), "cbio.csv","text/csv")
    if seeg_ok:
        df_seeg_exp = df_seeg.copy()
        st.markdown("**Emissões SEEG:**")
        st.dataframe(df_seeg_exp, use_container_width=True)
        st.download_button("Baixar SEEG", df_seeg_exp.to_csv(index=False).encode("utf-8"), "seeg.csv","text/csv")
    df_exp3 = pd.DataFrame({
        "Ano": range(1, anos_sim+1),
        "Receita (R$)": receitas_anos,
        "Acumulado (R$)": np.cumsum(receitas_anos).tolist(),
    })
    st.markdown("**Projeção de receita:**")
    st.dataframe(df_exp3, use_container_width=True)
    st.download_button("Baixar projeção", df_exp3.to_csv(index=False).encode("utf-8"), "projecao_cbio.csv","text/csv")
