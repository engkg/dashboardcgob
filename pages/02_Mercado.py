import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import CSS_BASE, VERDE, PETROLEO, ESCURO, LARANJA, AMARELO, CINZA, PLOTLY_LAYOUT, sidebar_logo, nota, link_fonte

st.set_page_config(page_title="Mercado & Território — CNP", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS_BASE, unsafe_allow_html=True)

DATA_DIR      = os.path.join(os.path.dirname(__file__), "..", "data")
DATA_IBGE     = os.path.join(DATA_DIR, "ibge_mercado.csv")
PERFIL_FILE   = os.path.join(DATA_DIR, "perfil_estados.csv")


@st.cache_data(ttl=3600)
def load_ibge():
    if os.path.exists(DATA_IBGE):
        df = pd.read_csv(DATA_IBGE)
        if len(df) > 0:
            return df
    return None


@st.cache_data(ttl=3600)
def load_perfil():
    if os.path.exists(PERFIL_FILE):
        df = pd.read_csv(PERFIL_FILE)
        if "uf" in df.columns:
            return df.set_index("uf").to_dict(orient="index")
    return None


df_all  = load_ibge()
perfis  = load_perfil()

# ── Verifica dados obrigatórios ───────────────────────────────────────────────
if df_all is None:
    st.markdown("""
<div class="page-header"><h1>Mercado & Território</h1></div>
""", unsafe_allow_html=True)
    st.error("⚠️ **Dados IBGE não carregados.** Execute `python fetch_data.py` para buscar PIB e população municipais.")
    st.stop()

if perfis is None:
    st.markdown("""
<div class="page-header"><h1>Mercado & Território</h1></div>
""", unsafe_allow_html=True)
    st.error("⚠️ **Arquivo `data/perfil_estados.csv` não encontrado.**")
    st.markdown("""
Crie `data/perfil_estados.csv` com as colunas:  
`uf, industria_pct, transporte_pct, comercio_pct, agro_pct, outros_pct, consumo_gas_m3_ano, empresas_alvo_est, distancia_media_km`

Este arquivo contém os parâmetros de mercado estimados para cada estado (SP, PR, MS, RJ) usados nos simuladores.  
Atualize sempre que houver novos dados de referência.
    """)
    st.stop()

# Estados com perfil disponível
estados_foco = [uf for uf in ["SP","PR","MS","RJ"] if uf in perfis]
if not estados_foco:
    st.error("Nenhum estado estratégico (SP, PR, MS, RJ) encontrado em `data/perfil_estados.csv`.")
    st.stop()

with st.sidebar:
    sidebar_logo()
    estado_sel = st.selectbox("Estado em foco", estados_foco, index=0)
    st.markdown("---")
    metrica = st.radio("Ordenar ranking por", ["PIB total","PIB per capita","População"])
    top_n   = st.slider("Municípios no ranking", 10, 30, 20)
    st.markdown("---")
    st.caption("Foco nos 4 estados estratégicos: SP, PR, MS e RJ.")

st.markdown(f"""
<div class="page-header">
    <h1>Mercado & Território — {estado_sel}</h1>
    <p>Inteligência de mercado focada em SP · PR · MS · RJ — com simuladores de potencial e tamanho de mercado</p>
</div>
""", unsafe_allow_html=True)

# ── Prepara dados do estado ───────────────────────────────────────────────────
# Garante pib_per_capita calculado quando populacao disponível
if "populacao" in df_all.columns and df_all["populacao"].notna().any():
    if "pib_per_capita" not in df_all.columns:
        df_all["pib_per_capita"] = None
    mask = df_all["pib_per_capita"].isna() & df_all["populacao"].notna() & (df_all["populacao"] > 0)
    if mask.any():
        df_all.loc[mask, "pib_per_capita"] = (
            df_all.loc[mask, "pib_total_mil"] * 1000 / df_all.loc[mask, "populacao"]
        ).round(0)
elif "pib_per_capita" not in df_all.columns:
    df_all["pib_per_capita"] = None

df     = df_all[df_all["uf"] == estado_sel].copy()
perfil = perfis[estado_sel]

if df.empty:
    st.warning(f"Nenhum município encontrado para {estado_sel} em `data/ibge_mercado.csv`.")
    st.stop()

col_sort = {"PIB total":"pib_total_mil","PIB per capita":"pib_per_capita","População":"populacao"}
sort_col = col_sort[metrica]
if sort_col not in df.columns or df[sort_col].isna().all():
    sort_col = "pib_total_mil"
df_top = df.sort_values(sort_col, ascending=False).head(top_n)

# KPIs
st.markdown(f'<div class="sec-header">Panorama — {estado_sel}</div>', unsafe_allow_html=True)
c1,c2,c3,c4 = st.columns(4)

pop_total = df["populacao"].sum() if "populacao" in df.columns and df["populacao"].notna().any() else None
pop_str   = f"{pop_total/1e6:.2f} mi" if pop_total and pop_total > 0 else "—"
pop_sub   = "habitantes" if pop_total else "execute fetch_data.py"
ppc_total = df["pib_total_mil"].sum() * 1000 / pop_total if pop_total and pop_total > 0 else None
ppc_str   = f"R$ {ppc_total:,.0f}" if ppc_total else "—"

for col,label,val,sub,cor in [
    (c1,"PIB total",f"R$ {df['pib_total_mil'].sum()/1e6:.1f} bi","municípios monitorados",PETROLEO),
    (c2,"População total",pop_str,pop_sub,VERDE),
    (c3,"Municípios",f"{len(df)}","no estado",LARANJA),
    (c4,"PIB per capita médio",ppc_str,"média ponderada" if ppc_total else "sem dado de população",AMARELO),
]:
    with col:
        st.markdown(f"""<div class="kpi-card" style="border-color:{cor}">
            <div class="kpi-label">{label}</div><div class="kpi-value">{val}</div>
            <div class="kpi-sub">{sub}</div></div>""", unsafe_allow_html=True)

tab1,tab2,tab3,tab4 = st.tabs(["Ranking & Estrutura","Mapa de calor","Simulador de mercado","Comparativo 4 estados"])

with tab1:
    st.markdown(f'<div class="sec-header">Top {top_n} municípios — {metrica}</div>', unsafe_allow_html=True)
    x_col = col_sort[metrica]
    if x_col not in df_top.columns or df_top[x_col].isna().all():
        st.info(f"Dados de '{metrica}' não disponíveis — execute `python fetch_data.py`.")
    else:
        df_top_plot = df_top[df_top[x_col].notna()]
        fig_rank = go.Figure(go.Bar(
            x=df_top_plot[x_col], y=df_top_plot["municipio"], orientation="h",
            marker_color=VERDE,
            hovertemplate="%{y}: <b>%{x:,.0f}</b><extra></extra>",
        ))
        layout = dict(PLOTLY_LAYOUT); layout["height"] = max(350, top_n * 22)
        layout["yaxis"] = dict(autorange="reversed", tickfont=dict(size=10))
        layout["xaxis"] = dict(title=metrica)
        fig_rank.update_layout(**layout)
        st.plotly_chart(fig_rank, use_container_width=True)

    # Estrutura econômica do estado
    st.markdown(f'<div class="sec-header">Estrutura econômica estimada — {estado_sel} (referência BEN/EPE)</div>', unsafe_allow_html=True)
    setores_e  = ["Indústria","Transporte","Comércio","Agronegócio","Outros"]
    chaves_pct = ["industria_pct","transporte_pct","comercio_pct","agro_pct","outros_pct"]
    vals_set   = [perfil.get(k, 0) for k in chaves_pct]
    if sum(vals_set) > 0:
        fig_pie = go.Figure(go.Pie(
            labels=setores_e, values=vals_set, hole=0.4,
            marker=dict(colors=[PETROLEO,VERDE,LARANJA,AMARELO,CINZA]),
            hovertemplate="%{label}: %{value}%<extra></extra>",
        ))
        fig_pie.update_layout(
            paper_bgcolor="white", plot_bgcolor="white",
            font=dict(family="Poppins", color=ESCURO),
            height=280, margin=dict(l=0,r=0,t=10,b=0),
            legend=dict(orientation="h", y=-0.1),
            annotations=[dict(text=estado_sel, x=0.5, y=0.5, showarrow=False,
                              font=dict(family="Poppins", size=20, color=ESCURO))],
        )
        st.plotly_chart(fig_pie, use_container_width=True)
        nota(
            f"<strong>Fonte:</strong> IBGE PIB dos Municípios (data/ibge_mercado.csv). "
            f"Estrutura econômica carregada de <code>data/perfil_estados.csv</code> — estimativas setoriais baseadas no BEN/EPE. "
            f"Atualize o arquivo quando houver nova publicação de referência.",
            "fonte",
        )
    link_fonte("IBGE — PIB dos Municípios","https://www.ibge.gov.br/estatisticas/economicas/contas-nacionais/9088-produto-interno-bruto-dos-municipios.html")

with tab2:
    st.markdown('<div class="sec-header">Ranking de municípios — PIB total</div>', unsafe_allow_html=True)
    df_top20 = df.nlargest(20, "pib_total_mil").copy()
    df_top20["label_pib"] = df_top20["pib_total_mil"].apply(lambda x: f"R$ {x/1e6:.1f} bi")
    fig_pib = go.Figure()
    fig_pib.add_trace(go.Bar(
        y=df_top20["municipio"], x=df_top20["pib_total_mil"]/1e6,
        orientation="h", name="PIB total (R$ bi)",
        marker_color=PETROLEO, opacity=0.85,
        text=df_top20["label_pib"], textposition="outside",
        hovertemplate="<b>%{y}</b><br>PIB total: %{text}<extra></extra>",
    ))
    layout_pib = dict(PLOTLY_LAYOUT)
    layout_pib["height"] = max(400, len(df_top20) * 24)
    layout_pib["yaxis"]  = dict(autorange="reversed", tickfont=dict(size=11), gridcolor="#f0f0f0")
    layout_pib["xaxis"]  = dict(title="PIB total (R$ bilhões)", gridcolor="#f0f0f0")
    layout_pib["margin"] = dict(l=0, r=80, t=10, b=30)
    fig_pib.update_layout(**layout_pib)
    st.plotly_chart(fig_pib, use_container_width=True)

    ppc_disponivel = (
        "pib_per_capita" in df.columns
        and df["pib_per_capita"].notna().any()
        and df["pib_per_capita"].sum() > 0
    )
    if ppc_disponivel:
        st.markdown('<div class="sec-header">PIB per capita — top 20 municípios</div>', unsafe_allow_html=True)
        df_ppc = df[df["pib_per_capita"].notna()].nlargest(20, "pib_per_capita").copy()
        fig_ppc = go.Figure()
        fig_ppc.add_trace(go.Bar(
            y=df_ppc["municipio"], x=df_ppc["pib_per_capita"],
            orientation="h", name="PIB per capita (R$)",
            marker_color=VERDE, opacity=0.85,
            text=df_ppc["pib_per_capita"].apply(lambda x: f"R$ {x:,.0f}"),
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>PIB per capita: %{text}<extra></extra>",
        ))
        layout_ppc = dict(PLOTLY_LAYOUT)
        layout_ppc["height"] = max(400, len(df_ppc) * 24)
        layout_ppc["yaxis"]  = dict(autorange="reversed", tickfont=dict(size=11), gridcolor="#f0f0f0")
        layout_ppc["xaxis"]  = dict(title="PIB per capita (R$)", gridcolor="#f0f0f0")
        layout_ppc["margin"] = dict(l=0, r=100, t=10, b=30)
        fig_ppc.update_layout(**layout_ppc)
        st.plotly_chart(fig_ppc, use_container_width=True)
        nota("PIB total = tamanho absoluto do mercado. PIB per capita = poder de compra. Fonte: IBGE PIB dos Municípios (data/ibge_mercado.csv).", "calc")
    else:
        st.info("ℹ️ PIB per capita indisponível — execute `python fetch_data.py` para buscar dados de população do IBGE.")

with tab3:
    st.markdown(f'<div class="sec-header">Simulador de potencial de mercado — {estado_sel}</div>', unsafe_allow_html=True)
    empresas_alvo_base = perfil.get("empresas_alvo_est")
    consumo_gas_base   = perfil.get("consumo_gas_m3_ano")

    if not empresas_alvo_base:
        st.warning(f"Parâmetro `empresas_alvo_est` ausente em `data/perfil_estados.csv` para {estado_sel}.")
        st.stop()

    with st.container(border=True):
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            pct_empresas  = st.slider("% das empresas-alvo convertíveis (%)", 1, 30, 5, key="pct_conv")
            consumo_medio = st.number_input("Consumo médio por cliente (m³/mês)", value=5000, step=500, key="cons_med")
            preco_m3      = st.number_input("Preço do biometano (R$/m³)", value=3.80, step=0.10, key="preco_bm")
        with col_s2:
            pct_mercado = st.slider("% de penetração de mercado (%)", 1, 50, 10, key="pct_merc")
            margem      = st.slider("Margem bruta estimada (%)", 5, 40, 18, key="margem")
            meses       = st.slider("Horizonte de análise (meses)", 6, 60, 24, key="horizonte")

        clientes_conv = int(empresas_alvo_base * pct_empresas / 100)
        clientes_merc = int(clientes_conv * pct_mercado / 100)
        vol_mensal    = clientes_merc * consumo_medio
        receita_mes   = vol_mensal * preco_m3
        receita_total = receita_mes * meses
        lucro_bruto   = receita_total * margem / 100

        c1s,c2s,c3s,c4s = st.columns(4)
        for col,label,val,cor in [
            (c1s,"Empresas-alvo estimadas",f"{empresas_alvo_base:,}",PETROLEO),
            (c2s,"Clientes convertíveis",f"{clientes_conv:,}",VERDE),
            (c3s,"Clientes com penetração",f"{clientes_merc:,}",LARANJA),
            (c4s,f"Receita em {meses} meses",f"R$ {receita_total/1e6:.1f} mi",AMARELO),
        ]:
            with col:
                st.markdown(f"""<div class="kpi-card" style="border-color:{cor}">
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value">{val}</div></div>""", unsafe_allow_html=True)

        st.markdown(f"""
    <div style="margin-top:16px;padding:14px;background:rgba(118,184,42,0.08);border-radius:8px">
        <span class="sim-label">Lucro bruto estimado em {meses} meses</span>
        <div class="sim-resultado">R$ {lucro_bruto/1e6:.2f} mi</div>
        <span class="sim-label">Volume mensal: {vol_mensal:,.0f} m³ &nbsp;|&nbsp; Receita mensal: R$ {receita_mes:,.0f}</span>
    </div>
    """, unsafe_allow_html=True)

    nota(f"""
    <strong>Memória de cálculo — Simulador de Mercado:</strong><br>
    Empresas-alvo: <strong>{empresas_alvo_base:,}</strong> (data/perfil_estados.csv — empresas_alvo_est para {estado_sel})<br>
    Clientes convertíveis = {empresas_alvo_base:,} × {pct_empresas}% = <strong>{clientes_conv:,}</strong><br>
    Clientes com penetração = {clientes_conv:,} × {pct_mercado}% = <strong>{clientes_merc:,}</strong><br>
    Receita mensal = {clientes_merc:,} × {consumo_medio:,} m³ × R$ {preco_m3:.2f} = <strong>R$ {receita_mes:,.0f}</strong><br>
    Receita total ({meses} meses) = <strong>R$ {receita_total/1e6:.2f} mi</strong><br>
    Lucro bruto = R$ {receita_total/1e6:.2f} mi × {margem}% = <strong>R$ {lucro_bruto/1e6:.2f} mi</strong>
    ""","calc")

    # Curva de crescimento
    st.markdown('<div class="sec-header">Curva de receita acumulada ao longo do tempo</div>', unsafe_allow_html=True)
    meses_arr = np.arange(1, meses+1)
    rampup    = clientes_merc * (1 - np.exp(-0.15*meses_arr)) / (1 - np.exp(-0.15*meses))
    receita_acum = np.cumsum(rampup * consumo_medio * preco_m3)
    fig_curva = go.Figure()
    fig_curva.add_trace(go.Scatter(
        x=meses_arr, y=receita_acum/1e6, fill="tozeroy",
        fillcolor="rgba(118,184,42,0.12)", line=dict(color=VERDE, width=2.5),
        name="Receita acumulada (R$ mi)",
        hovertemplate="Mês %{x}: R$ %{y:.2f} mi acumulado<extra></extra>",
    ))
    layout3 = dict(PLOTLY_LAYOUT); layout3["height"] = 280
    layout3["xaxis"] = dict(title="Mês", gridcolor="#f0f0f0")
    layout3["yaxis"] = dict(title="Receita acumulada (R$ milhões)", gridcolor="#f0f0f0")
    fig_curva.update_layout(**layout3)
    st.plotly_chart(fig_curva, use_container_width=True)
    nota("Curva de ramp-up com modelo logístico (λ = 0,15/mês). Parâmetros de mercado carregados de data/perfil_estados.csv.", "calc")

with tab4:
    st.markdown('<div class="sec-header">Comparativo dos 4 estados estratégicos</div>', unsafe_allow_html=True)
    ufs_comp   = [uf for uf in ["SP","PR","MS","RJ"] if uf in perfis]
    cores_comp = [PETROLEO, VERDE, LARANJA, AMARELO][:len(ufs_comp)]
    rows_comp  = []
    for uf in ufs_comp:
        df_uf = df_all[df_all["uf"] == uf]
        p = perfis[uf]
        pop_uf = df_uf["populacao"].sum() if "populacao" in df_uf.columns and df_uf["populacao"].notna().any() else None
        rows_comp.append({
            "Estado": uf,
            "PIB total (R$ bi)": round(df_uf["pib_total_mil"].sum()/1e6, 1),
            "População (mi)": round(pop_uf/1e6, 2) if pop_uf else None,
            "Municípios": len(df_uf),
            "Empresas-alvo est.": f"{p.get('empresas_alvo_est', '—'):,}",
            "Consumo gás (Gm³/ano)": round(p.get("consumo_gas_m3_ano", 0)/1e9, 1),
            "Distância média (km)": p.get("distancia_media_km","—"),
        })
    df_comp = pd.DataFrame(rows_comp)
    st.dataframe(df_comp.set_index("Estado"), use_container_width=True)

    # PIB total
    vals_pib = [df_all[df_all["uf"]==uf]["pib_total_mil"].sum()/1e6 for uf in ufs_comp]
    fig_pib_comp = go.Figure(go.Bar(
        x=ufs_comp, y=vals_pib, marker_color=cores_comp,
        text=[f"R$ {v:.1f} bi" for v in vals_pib], textposition="outside",
        hovertemplate="%{x}: R$ %{y:.1f} bi<extra></extra>",
    ))
    lp1 = dict(PLOTLY_LAYOUT); lp1["height"]=280; lp1["showlegend"]=False
    lp1["yaxis"]=dict(title="R$ bilhões",gridcolor="#f0f0f0"); lp1["xaxis"]=dict(tickfont=dict(size=14,weight=700))
    fig_pib_comp.update_layout(**lp1)
    st.plotly_chart(fig_pib_comp, use_container_width=True)

    # Empresas-alvo
    vals_emp = [perfis[uf].get("empresas_alvo_est",0)/1000 for uf in ufs_comp]
    fig_emp_comp = go.Figure(go.Bar(
        x=ufs_comp, y=vals_emp, marker_color=cores_comp,
        text=[f"{v:.1f}k" for v in vals_emp], textposition="outside",
        hovertemplate="%{x}: %{y:.1f}k empresas-alvo<extra></extra>",
    ))
    lp3 = dict(PLOTLY_LAYOUT); lp3["height"]=280; lp3["showlegend"]=False
    lp3["yaxis"]=dict(title="Empresas-alvo (mil)",gridcolor="#f0f0f0"); lp3["xaxis"]=dict(tickfont=dict(size=14,weight=700))
    fig_emp_comp.update_layout(**lp3)
    st.plotly_chart(fig_emp_comp, use_container_width=True)

    nota(
        "PIB por município: IBGE (data/ibge_mercado.csv). Empresas-alvo e consumo de gás: estimativas carregadas de data/perfil_estados.csv. "
        "Atualize o arquivo com novos dados de referência quando disponíveis.",
        "calc",
    )

with st.expander("Exportar dados"):
    st.dataframe(df_top, use_container_width=True)
    st.download_button("Baixar CSV do estado", df_top.to_csv(index=False).encode("utf-8"), f"mercado_{estado_sel}_cnp.csv","text/csv")
    st.download_button("Baixar comparativo 4 estados", df_comp.to_csv(index=False).encode("utf-8"), "comparativo_estados_cnp.csv","text/csv")
link_fonte("IBGE — Produto Interno Bruto dos Municípios","https://sidra.ibge.gov.br/tabela/5938")
link_fonte("IBGE — Estimativas de população","https://www.ibge.gov.br/estatisticas/sociais/populacao/9103-estimativas-de-populacao.html")
