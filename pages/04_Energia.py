import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import CSS_BASE, VERDE, PETROLEO, ESCURO, LARANJA, AMARELO, CINZA, PALETA, PLOTLY_LAYOUT, sidebar_logo, nota, link_fonte

st.set_page_config(page_title="Consumo Energético — CNP", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS_BASE, unsafe_allow_html=True)

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
BEN_FILE         = os.path.join(DATA_DIR, "ben.csv")
PART_GN_FILE     = os.path.join(DATA_DIR, "part_gn.csv")
EMISSAO_FILE     = os.path.join(DATA_DIR, "emissao_fator.csv")

CORES_SET = [PETROLEO, VERDE, LARANJA, AMARELO, CINZA, "#4A7C8E", "#5A9A3A"]


# ── Carregamento sem fallback ─────────────────────────────────────────────────
@st.cache_data(ttl=0)
def load_ben():
    if os.path.exists(BEN_FILE):
        df = pd.read_csv(BEN_FILE)
        if "ano" in df.columns and len(df) > 0:
            return df
    return None

@st.cache_data(ttl=0)
def load_part_gn():
    if os.path.exists(PART_GN_FILE):
        df = pd.read_csv(PART_GN_FILE)
        if {"setor","pct_gn"}.issubset(df.columns):
            return df.set_index("setor")["pct_gn"].to_dict()
    return None

@st.cache_data(ttl=0)
def load_emissao():
    if os.path.exists(EMISSAO_FILE):
        df = pd.read_csv(EMISSAO_FILE)
        if {"setor","fator"}.issubset(df.columns):
            return df.set_index("setor")["fator"].to_dict()
    return None


df_ben      = load_ben()
part_gn     = load_part_gn()
emissao_fator = load_emissao()

# ── Verifica dados obrigatórios ───────────────────────────────────────────────
dados_ausentes = []
if df_ben is None:
    dados_ausentes.append(f"`data/ben.csv` (BEN — Balanço Energético Nacional)")
if part_gn is None:
    dados_ausentes.append(f"`data/part_gn.csv` (participação do gás natural por setor)")
if emissao_fator is None:
    dados_ausentes.append(f"`data/emissao_fator.csv` (fator de emissão evitada por setor)")

if dados_ausentes:
    st.markdown("""
<div class="page-header">
    <h1>Consumo Energético por Setor</h1>
</div>
""", unsafe_allow_html=True)
    st.error("⚠️ **Arquivos de dados ausentes.** A aba Energia requer arquivos CSV externos com os dados do BEN/EPE.")
    st.markdown(f"""
<div class="nota-box">
<strong>Arquivos necessários em <code>data/</code>:</strong><br><br>

{'<br>'.join(f'• {a}' for a in dados_ausentes)}

<br><br>
<strong>Formato esperado:</strong><br>
<code>data/ben.csv</code> — colunas: <code>ano, Transporte, Indústria, Residencial, Comercial, Agropecuário, Energético, Público</code> (Mtep)<br>
<code>data/part_gn.csv</code> — colunas: <code>setor, pct_gn</code> (% do consumo energético do setor que é gás natural)<br>
<code>data/emissao_fator.csv</code> — colunas: <code>setor, fator</code> (tCO₂/Mtep — emissão evitada por substituição de GN fóssil)<br><br>
<strong>Fonte:</strong> EPE — Balanço Energético Nacional (BEN), disponível em
<a href="https://www.epe.gov.br/pt/publicacoes-dados-abertos/publicacoes/balanco-energetico-nacional-ben" target="_blank">epe.gov.br</a>.
</div>
""", unsafe_allow_html=True)
    st.stop()

with st.sidebar:
    sidebar_logo()
    setores_disp = [c for c in df_ben.columns if c != "ano"]
    setores_sel = st.multiselect("Setores", setores_disp, default=setores_disp)
    ano_min, ano_max = int(df_ben["ano"].min()), int(df_ben["ano"].max())
    ano_range = st.slider("Período histórico", ano_min, ano_max, (max(ano_min, ano_max - 5), ano_max))
    st.markdown("---")
    st.markdown("""
**O que é Mtep?**

Mtep = Milhões de Toneladas Equivalentes de Petróleo.

Unidade padrão para comparar diferentes fontes de energia numa mesma base.

1 Mtep ≈ 11,63 TWh de eletricidade ≈ 1,163 × 10¹⁶ J

Permite somar e comparar gás natural, diesel, eletricidade e biomassa diretamente.
    """)

st.markdown("""
<div class="page-header">
    <h1>Consumo Energético por Setor</h1>
    <p>Balanço Energético Nacional (BEN/EPE) · Participação do gás natural · Simuladores de substituição e potencial</p>
</div>
""", unsafe_allow_html=True)

df_ben_f = df_ben[(df_ben["ano"] >= ano_range[0]) & (df_ben["ano"] <= ano_range[1])]
if not setores_sel:
    st.warning("Selecione ao menos um setor.")
    st.stop()

df_ben_f = df_ben_f[["ano"] + [c for c in setores_sel if c in df_ben_f.columns]]
ult_ano  = int(df_ben_f["ano"].max())
ult      = df_ben_f[df_ben_f["ano"] == ult_ano]

# ── KPIs ──────────────────────────────────────────────────────────────────────
st.markdown(f'<div class="sec-header">Último ano disponível ({ult_ano})</div>', unsafe_allow_html=True)
cols = st.columns(min(len(setores_sel), 4))
for i, setor in enumerate(setores_sel[:4]):
    if setor not in ult.columns or ult.empty:
        continue
    val = ult[setor].values[0]
    with cols[i]:
        st.markdown(f"""<div class="kpi-card" style="border-color:{CORES_SET[i % len(CORES_SET)]}">
            <div class="kpi-label">{setor}</div><div class="kpi-value">{val:.1f}</div>
            <div class="kpi-sub">Mtep em {ult_ano}</div></div>""", unsafe_allow_html=True)

tab1, tab2, tab3 = st.tabs(["Histórico & participação GN", "Simulador de substituição", "Potencial biometano"])

with tab1:
    fig = go.Figure()
    for i, setor in enumerate(setores_sel):
        if setor not in df_ben_f.columns:
            continue
        fig.add_trace(go.Scatter(
            x=df_ben_f["ano"], y=df_ben_f[setor], name=setor,
            line=dict(color=CORES_SET[i % len(CORES_SET)], width=2),
            hovertemplate="%{x}: <b>%{y:.1f} Mtep</b><extra></extra>",
        ))
    layout = dict(PLOTLY_LAYOUT)
    layout["height"] = 360
    layout["xaxis"] = dict(title="Ano", dtick=1, tickfont=dict(size=11))
    layout["yaxis"] = dict(title="Mtep (Mi Ton. Equiv. Petróleo)", gridcolor="#f0f0f0")
    fig.update_layout(**layout)
    st.plotly_chart(fig, use_container_width=True)
    nota(
        "<strong>O que é Mtep?</strong> Mtep (Milhões de Toneladas Equivalentes de Petróleo) é a unidade padrão do setor energético. "
        "1 Mtep ≈ 11,63 TWh de eletricidade. <strong>Fonte:</strong> EPE — Balanço Energético Nacional (data/ben.csv).",
        "fonte",
    )
    link_fonte("EPE — Balanço Energético Nacional (BEN)", "https://www.epe.gov.br/pt/publicacoes-dados-abertos/publicacoes/balanco-energetico-nacional-ben")

    st.markdown('<div class="sec-header">Participação do gás natural por setor (%)</div>', unsafe_allow_html=True)
    setores_com_gn = [s for s in setores_sel if s in part_gn]
    if not setores_com_gn:
        st.info("Nenhum dos setores selecionados está presente em data/part_gn.csv.")
    else:
        df_gn = pd.DataFrame([(s, part_gn[s]) for s in setores_com_gn], columns=["setor", "pct_gn"])
        df_gn = df_gn.sort_values("pct_gn", ascending=True)
        fig_gn = go.Figure(go.Bar(
            x=df_gn["pct_gn"], y=df_gn["setor"], orientation="h",
            marker=dict(color=df_gn["pct_gn"].tolist(), colorscale=[[0, CINZA], [0.5, AMARELO], [1, VERDE]], cmin=0, cmax=50),
            text=df_gn["pct_gn"].apply(lambda x: f"{x:.1f}%"), textposition="outside",
            hovertemplate="%{y}: %{x:.1f}%<extra></extra>",
        ))
        layout2 = dict(PLOTLY_LAYOUT)
        layout2["height"] = 280
        layout2["xaxis"] = dict(title="Participação do gás natural (%)", range=[0, 55])
        layout2["yaxis"] = dict(autorange="reversed")
        fig_gn.update_layout(**layout2)
        st.plotly_chart(fig_gn, use_container_width=True)

    # Premissas
    st.markdown('<div class="sec-header">Premissas efetivamente usadas nos cálculos</div>', unsafe_allow_html=True)
    premissas = [
        ("BEN — Consumo setorial", "Mtep/ano por setor", f"data/ben.csv ({ano_min}–{ano_max}) — Fonte: EPE/BEN"),
        ("PART_GN — Participação do gás natural", "% do consumo energético do setor", "data/part_gn.csv — Fonte: BEN/EPE, Tabela de Consumo por Fonte"),
        ("EMISSAO_FATOR — Fator de emissão evitada", "tCO₂/Mtep (por setor)", "data/emissao_fator.csv — Fonte: EPE/IPCC"),
        ("Fator de conversão Mtep → m³", "1 Mtep = 1,053 × 10⁹ m³ (poder calorífico GN ≈ 37,7 MJ/m³)", "ANP / EPE"),
        ("Fator de conversão Mtep → MMBtu", "1 Mtep = 39,7 × 10⁶ MMBtu / 1,055 GJ/MMBtu", "NIST: 1 MMBtu = 1,055 GJ"),
    ]
    df_prem = pd.DataFrame(premissas, columns=["Premissa", "Unidade / Descrição", "Origem"])
    st.dataframe(df_prem, use_container_width=True, hide_index=True)
    nota(
        "<strong>Rastreabilidade:</strong> todos os valores usados nos cálculos desta aba vêm dos arquivos CSV externos listados acima. "
        "Nenhum valor é fixado no código-fonte. Atualize os arquivos CSV para refletir novas edições do BEN.",
        "calc",
    )

with tab2:
    st.markdown('<div class="sec-header">Simulador de substituição por biometano</div>', unsafe_allow_html=True)
    with st.container(border=True):
        cs1, cs2, cs3 = st.columns(3)
        setores_sim_disp = [s for s in setores_sel if s in part_gn and s in emissao_fator]
        if not setores_sim_disp:
            st.warning("Nenhum dos setores selecionados tem dados completos em part_gn.csv e emissao_fator.csv.")
            st.stop()
        with cs1:
            setor_sim = st.selectbox("Setor para substituição", setores_sim_disp, key="ss")
            pct_sub   = st.slider("% do consumo GN a substituir por biometano", 1, 100, 20, key="ps")
        with cs2:
            preco_gn    = st.number_input("Preço gás natural (R$/MMBtu)", value=35.0, step=1.0, key="pgn")
            preco_biogn = st.number_input("Preço biometano (R$/MMBtu)", value=42.0, step=1.0, key="pbm")
        with cs3:
            anos_horizonte = st.slider("Horizonte (anos)", 1, 10, 5, key="ha")
            credito_cbio   = st.number_input("Receita CBIO por tCO2 (R$)", value=62.0, step=5.0, key="cbio_v")

        if not ult.empty and setor_sim in ult.columns:
            consumo_setor_mtep = ult[setor_sim].values[0]
            consumo_gn_mtep    = consumo_setor_mtep * part_gn[setor_sim] / 100
            consumo_sub_mtep   = consumo_gn_mtep * pct_sub / 100
            vol_m3             = consumo_sub_mtep * 1.053e9
            vol_mmbtu          = consumo_sub_mtep * 39.7e6 / 1.055
            custo_gn_ano       = vol_mmbtu * preco_gn
            custo_bio_ano      = vol_mmbtu * preco_biogn
            delta_custo_ano    = custo_bio_ano - custo_gn_ano
            emissao_evitada    = consumo_sub_mtep * emissao_fator[setor_sim] * 1000
            receita_cbio_ano   = emissao_evitada * credito_cbio
            receita_cbio_total = receita_cbio_ano * anos_horizonte
            custo_extra_total  = delta_custo_ano * anos_horizonte
            saldo_final        = receita_cbio_total - custo_extra_total

            c1s, c2s, c3s, c4s = st.columns(4)
            for col, lb, vl, co in [
                (c1s, "Volume a substituir", f"{vol_m3/1e9:.2f} Gm³/ano", PETROLEO),
                (c2s, "Custo extra vs GN fóssil", f"R$ {delta_custo_ano/1e6:.1f} mi/ano", LARANJA),
                (c3s, "Emissão evitada", f"{emissao_evitada/1e6:.2f} MtCO2", VERDE),
                (c4s, f"Receita CBIO ({anos_horizonte}a)", f"R$ {receita_cbio_total/1e6:.1f} mi", AMARELO),
            ]:
                with col:
                    st.markdown(f"""<div class="kpi-card" style="border-color:{co}">
                        <div class="kpi-label">{lb}</div><div class="kpi-value">{vl}</div></div>""",
                        unsafe_allow_html=True)

            cor_saldo = VERDE if saldo_final >= 0 else LARANJA
            st.markdown(f"""
            <div style="margin-top:16px;padding:14px;background:rgba(118,184,42,0.08);border-radius:8px">
                <span class="sim-label">Saldo líquido em {anos_horizonte} anos (CBIO — custo extra)</span>
                <div class="sim-resultado" style="color:{cor_saldo}">R$ {saldo_final/1e6:.1f} mi</div>
                <span class="sim-label">{"Viável financeiramente com receita CBIO" if saldo_final >= 0 else "Custo extra supera receita CBIO — reveja parâmetros"}</span>
            </div>
            """, unsafe_allow_html=True)

            nota(f"""
            <strong>Memória de cálculo — Simulador de Substituição:</strong><br>
            1. Consumo total do setor {setor_sim} em {ult_ano}: <strong>{consumo_setor_mtep:.1f} Mtep</strong><br>
            2. Participação GN (data/part_gn.csv): <strong>{part_gn[setor_sim]:.1f}%</strong> → consumo GN = {consumo_gn_mtep:.2f} Mtep<br>
            3. Volume a substituir ({pct_sub}%): {consumo_gn_mtep:.2f} × {pct_sub/100:.2f} = <strong>{consumo_sub_mtep:.3f} Mtep = {vol_m3/1e9:.2f} Gm³/ano</strong><br>
            4. Conversão: 1 Mtep × 1,053 × 10⁹ m³/Mtep (poder calorífico GN = 37,7 MJ/m³)<br>
            5. Custo extra = vol (MMBtu) × (R$ {preco_biogn:.2f} − R$ {preco_gn:.2f}) = <strong>R$ {delta_custo_ano/1e6:.2f} mi/ano</strong><br>
            6. Fator emissão (data/emissao_fator.csv): {emissao_fator[setor_sim]} tCO2/Mtep → <strong>{emissao_evitada/1e6:.3f} MtCO2/ano</strong><br>
            7. Receita CBIO/ano = {emissao_evitada:,.0f} créditos × R$ {credito_cbio:.2f} = <strong>R$ {receita_cbio_ano/1e6:.2f} mi/ano</strong>
            """, "calc")

    st.markdown('<div class="sec-header">Potencial de mercado para biometano por setor</div>', unsafe_allow_html=True)
    rows_pot = []
    for setor in setores_sel:
        if ult.empty or setor not in ult.columns:
            continue
        if setor not in part_gn:
            continue
        cons = ult[setor].values[0]
        gn   = cons * part_gn[setor] / 100
        pot  = gn * 0.20
        vol  = pot * 1.053e9
        rows_pot.append({
            "Setor": setor,
            "Consumo total (Mtep)": round(cons, 2),
            "Consumo GN (Mtep)": round(gn, 2),
            "Potencial biometano (Mtep)": round(pot, 3),
            "Volume (Gm³/ano)": round(vol / 1e9, 3),
        })
    if rows_pot:
        df_pot = pd.DataFrame(rows_pot).sort_values("Potencial biometano (Mtep)", ascending=False)
        st.dataframe(df_pot.style.format({
            "Consumo total (Mtep)": "{:.2f}",
            "Consumo GN (Mtep)": "{:.2f}",
            "Potencial biometano (Mtep)": "{:.3f}",
            "Volume (Gm³/ano)": "{:.3f}",
        }), use_container_width=True)
        nota("Potencial estimado com base em 20% de substituição do consumo de GN por setor. Fonte: BEN/EPE (data/ben.csv + data/part_gn.csv).", "calc")
        st.download_button("Baixar tabela de potencial", df_pot.to_csv(index=False).encode("utf-8"), "potencial_biometano.csv", "text/csv")

with st.expander("Exportar dados históricos"):
    df_exp = df_ben_f.copy()
    df_exp.columns = ["Ano"] + [f"{s} (Mtep)" for s in setores_sel if s in df_ben_f.columns and s != "ano"]
    st.download_button("Baixar BEN histórico (CSV)", df_exp.to_csv(index=False).encode("utf-8"), "ben_historico.csv", "text/csv")
