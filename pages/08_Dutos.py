"""
Aba Dutos — Infraestrutura Dutoviária de Gás Natural (EPE)
==========================================================
Dados: EPE - Empresa de Pesquisa Energética
       Webmap de Infraestrutura de Gás Natural (MapServer público)
       Camadas 4 (escoamento), 5 (transporte), 6 (distribuição)

Atualização: os dados são baixados/atualizados via fetch_data.py (GitHub Actions).
             O arquivo data/dutos.geojson é gerado automaticamente.
             Nesta página, o usuário pode:
               - Visualizar o mapa interativo de dutos por tipo
               - Filtrar por UF e status (existente / em estudo)
               - Simular "Conectividade Dutoviária" de um ponto de interesse
               - Ver o score de atratividade dutoviária calculado
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import numpy as np
import json
import os
import sys
import math

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from theme import (
    CSS_BASE, VERDE, PETROLEO, ESCURO, LARANJA, AMARELO, CINZA,
    PLOTLY_LAYOUT, sidebar_logo, nota, link_fonte,
)

st.set_page_config(page_title="Dutos — CNP", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS_BASE, unsafe_allow_html=True)

# ── Caminhos de dados ──────────────────────────────────────────────────────────
DATA_DIR   = os.path.join(os.path.dirname(__file__), "..", "data")
DUTOS_FILE = os.path.join(DATA_DIR, "dutos.geojson")

# ── Paleta por tipo de duto ────────────────────────────────────────────────────
COR_TIPO = {
    "Distribuição":  VERDE,
    "Transporte":    PETROLEO,
    "Escoamento":    LARANJA,
}

PESO_TIPO = {
    "Distribuição": 1.0,   # máximo: mais aderente à comercialização local
    "Transporte":   0.65,  # estratégico, mas requer análise regulatória
    "Escoamento":   0.40,  # upstream, menor aderência imediata
}

PESO_STATUS = {
    "Existente":     1.0,
    "Em construção": 0.70,
    "Em estudo":     0.30,
    "Em avaliação":  0.30,
    "Planejado":     0.40,
    "Desativado":    0.05,
    "Outros":        0.20,
}

# ── Carrega dutos ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=3600 * 12)
def load_dutos():
    if not os.path.exists(DUTOS_FILE):
        return None
    with open(DUTOS_FILE, encoding="utf-8") as f:
        gj = json.load(f)
    rows = []
    for feat in gj.get("features", []):
        p   = feat.get("properties", {}) or {}
        geo = feat.get("geometry",   {}) or {}
        # pega primeiro ponto da geometria (para cálculo de distância pontual)
        coords = []
        gt = geo.get("type", "")
        raw_coords = geo.get("coordinates", [])
        if gt == "LineString":
            coords = raw_coords
        elif gt == "MultiLineString":
            for seg in raw_coords:
                coords.extend(seg)
        # centróide aproximado
        if coords:
            lons = [c[0] for c in coords]
            lats = [c[1] for c in coords]
            cx = sum(lons) / len(lons)
            cy = sum(lats) / len(lats)
        else:
            cx = cy = None
        rows.append({
            "tipo":       p.get("tipo_duto", "Outros"),
            "nome":       p.get("nome", p.get("DUTO_ID", p.get("Nome_Dut_1", p.get("Distrib", "—")))),
            "status":     p.get("status", p.get("Categoria", "Outros")),
            "uf":         p.get("uf", p.get("ESTADO", p.get("UF", "—"))),
            "ext_km":     _safe_float(p.get("ext_km", p.get("EXTENS_KM", p.get("COMPRIM_KM", None)))),
            "diametro":   _safe_float(p.get("diametro", p.get("DIAM_POL",  p.get("Diam_Pol_x", None)))),
            "fonte":      p.get("fonte",  p.get("Fonte", p.get("Fontes", "EPE"))),
            "lon":        cx,
            "lat":        cy,
            "geom_type":  gt,
            "coords":     coords,
        })
    return pd.DataFrame(rows)

def _safe_float(v):
    try:
        return float(v) if v not in (None, "", "nan") else None
    except Exception:
        return None

def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    dφ = math.radians(lat2 - lat1)
    dλ = math.radians(lon2 - lon1)
    a = math.sin(dφ/2)**2 + math.cos(φ1)*math.cos(φ2)*math.sin(dλ/2)**2
    return R * 2 * math.asin(math.sqrt(a))

def dist_ponto_a_trecho(lat_pt, lon_pt, coords):
    """Distância mínima (km) de um ponto a uma lista de segmentos de linha."""
    min_d = float("inf")
    for c in coords:
        try:
            d = haversine_km(lat_pt, lon_pt, c[1], c[0])
            if d < min_d:
                min_d = d
        except Exception:
            pass
    return min_d if min_d < float("inf") else None

def score_atratividade(dist_km, tipo, status):
    """
    Score 0–100 de atratividade dutoviária para um ativo a dist_km do duto.
    Lógica:
      - Distância: decaimento exponencial (ref: 0 km = 100%, 50 km = 50%, 200 km = ~10%)
      - Tipo: peso diferenciado (distribuição > transporte > escoamento)
      - Status: existente > construção > planejado > estudo/avaliação > desativado
    """
    if dist_km is None:
        return 0
    dist_score = 100 * math.exp(-dist_km / 72.0)  # τ ≈ 72 km → half-life ~50 km
    w_tipo   = PESO_TIPO.get(tipo, 0.20)
    w_status = PESO_STATUS.get(status, 0.20)
    return round(dist_score * w_tipo * w_status, 1)

def classificar_atratividade(score):
    if score >= 70:  return "Alta",     VERDE
    if score >= 40:  return "Média",    AMARELO
    if score >= 15:  return "Baixa",    LARANJA
    return "Muito baixa", CINZA

# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    sidebar_logo()
    st.markdown("**Filtros**")

df = load_dutos()

if df is None or df.empty:
    st.warning(
        "⚠️ **Dados de dutos não carregados.**\n\n"
        "Execute `python fetch_data.py` localmente ou aguarde o GitHub Actions.\n\n"
        "Os dados são baixados automaticamente da EPE (Infraestrutura de Gás Natural)."
    )
    # Mostra painel informativo mesmo sem dados
    st.markdown("""
    <div class="page-header">
        <h1>Infraestrutura Dutoviária</h1>
        <p>Gasodutos de Distribuição · Transporte · Escoamento &nbsp;|&nbsp; Fonte: EPE — Empresa de Pesquisa Energética</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sec-header">Sobre as camadas EPE</div>', unsafe_allow_html=True)
    info_data = [
        ("Distribuição (Layer 6)", "Gasodutos de distribuição estadual — da citygate ao consumidor final.",
         "Mais aderente ao ranking comercial de biometano e GN distribuído.", VERDE),
        ("Transporte (Layer 5)", "Gasoduto troncal entre instalações de processamento, estocagem e pontos de entrega.",
         "Camada estratégica; exige análise regulatória/técnica mais aprofundada.", PETROLEO),
        ("Escoamento (Layer 4)", "Dutos de escoamento do upstream — da produção ao processamento.",
         "Menos relevante para comercialização local; útil para contexto de malha.", LARANJA),
    ]
    for nome, desc, uso, cor in info_data:
        st.markdown(f"""
        <div class="kpi-card" style="border-color:{cor}">
            <div class="kpi-label">{nome}</div>
            <div class="kpi-sub">{desc}</div>
            <div style="margin-top:6px;font-size:12px;color:{cor};font-weight:600">{uso}</div>
        </div>
        """, unsafe_allow_html=True)
    st.stop()

# Filtros no sidebar
with st.sidebar:
    ufs_disp = sorted(df["uf"].dropna().unique().tolist())
    ufs_sel  = st.multiselect("Estado (UF)", ufs_disp, default=ufs_disp[:5] if len(ufs_disp) > 5 else ufs_disp)
    tipos_disp = sorted(df["tipo"].dropna().unique().tolist())
    tipos_sel  = st.multiselect("Tipo de duto", tipos_disp, default=tipos_disp)
    status_disp = sorted(df["status"].dropna().unique().tolist())
    status_sel  = st.multiselect("Status", status_disp, default=status_disp)
    st.markdown("---")
    st.markdown("**Simulação de Conectividade**")
    sim_lat = st.number_input("Latitude do ativo", value=-22.90, format="%.4f")
    sim_lon = st.number_input("Longitude do ativo", value=-43.17, format="%.4f")
    st.caption("Use coordenadas do município/ativo de interesse.")

# Aplica filtros
mask = pd.Series(True, index=df.index)
if ufs_sel:   mask &= df["uf"].isin(ufs_sel)
if tipos_sel: mask &= df["tipo"].isin(tipos_sel)
if status_sel: mask &= df["status"].isin(status_sel)
df_f = df[mask].copy()

# ══════════════════════════════════════════════════════════════════════════════
# HEADER
# ══════════════════════════════════════════════════════════════════════════════
st.markdown("""
<div class="page-header">
    <h1>Infraestrutura Dutoviária</h1>
    <p>Gasodutos de Distribuição · Transporte · Escoamento &nbsp;|&nbsp; Fonte: EPE — Empresa de Pesquisa Energética</p>
</div>
""", unsafe_allow_html=True)

# ── KPIs de resumo ─────────────────────────────────────────────────────────────
st.markdown('<div class="sec-header">Resumo da malha filtrada</div>', unsafe_allow_html=True)
total = len(df_f)
ext_total = df_f["ext_km"].sum()
n_distr  = len(df_f[df_f["tipo"] == "Distribuição"])
n_transp = len(df_f[df_f["tipo"] == "Transporte"])
n_escoa  = len(df_f[df_f["tipo"] == "Escoamento"])
n_existente = len(df_f[df_f["status"].isin(["Existente"])])

c1, c2, c3, c4, c5 = st.columns(5)
kpis = [
    (c1, "Trechos totais",          f"{total:,}",            f"{len(ufs_sel)} UF(s) selecionadas",    PETROLEO),
    (c2, "Extensão total (km)",     f"{ext_total:,.0f}" if ext_total > 0 else "N/D", "soma dos trechos", VERDE),
    (c3, "Distribuição",            f"{n_distr:,}",          "trechos de distribuição",               VERDE),
    (c4, "Transporte",              f"{n_transp:,}",         "gasodutos de transporte",               PETROLEO),
    (c5, "Existentes",              f"{n_existente:,}",      f"{n_existente/max(total,1)*100:.0f}% dos trechos", AMARELO),
]
for col, label, val, sub, cor in kpis:
    with col:
        st.markdown(f"""<div class="kpi-card" style="border-color:{cor}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{val}</div>
            <div class="kpi-sub">{sub}</div></div>""", unsafe_allow_html=True)

# ── Tabs principais ────────────────────────────────────────────────────────────
tab_mapa, tab_conect, tab_tabela = st.tabs([
    "🗺️ Mapa da Malha",
    "📡 Conectividade Dutoviária",
    "📋 Tabela de Trechos",
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — MAPA
# ══════════════════════════════════════════════════════════════════════════════
with tab_mapa:
    st.markdown('<div class="sec-header">Malha dutoviária filtrada</div>', unsafe_allow_html=True)

    fig_map = go.Figure()

    for tipo in tipos_sel:
        subset = df_f[df_f["tipo"] == tipo]
        cor    = COR_TIPO.get(tipo, CINZA)
        for _, row in subset.iterrows():
            coords = row.get("coords", [])
            if not coords:
                continue
            lons = [c[0] for c in coords]
            lats = [c[1] for c in coords]
            status_lbl = row.get("status", "—")
            nome_lbl   = row.get("nome", "—")
            ext_lbl    = f"{row['ext_km']:.1f} km" if row.get("ext_km") else "—"
            # Alpha menor para em-estudo
            opacity = 0.9 if status_lbl == "Existente" else 0.45
            fig_map.add_trace(go.Scattergeo(
                lon=lons, lat=lats, mode="lines",
                line=dict(width=1.5, color=cor),
                opacity=opacity,
                name=tipo,
                legendgroup=tipo,
                showlegend=False,
                hovertemplate=(
                    f"<b>{nome_lbl}</b><br>"
                    f"Tipo: {tipo}<br>Status: {status_lbl}<br>Extensão: {ext_lbl}"
                    "<extra></extra>"
                ),
            ))

    # Legenda manual (traces fantasma)
    for tipo, cor in COR_TIPO.items():
        if tipo in tipos_sel:
            fig_map.add_trace(go.Scattergeo(
                lon=[None], lat=[None], mode="lines",
                line=dict(width=3, color=cor),
                name=tipo, legendgroup=tipo, showlegend=True,
            ))

    # Ponto do ativo simulado
    fig_map.add_trace(go.Scattergeo(
        lon=[sim_lon], lat=[sim_lat], mode="markers",
        marker=dict(size=12, color=LARANJA, symbol="star"),
        name="Ativo simulado",
        hovertemplate=f"<b>Ativo simulado</b><br>Lat: {sim_lat}<br>Lon: {sim_lon}<extra></extra>",
    ))

    fig_map.update_geos(
        scope="south america",
        fitbounds="locations",
        showland=True, landcolor="#F4F6F4",
        showocean=True, oceancolor="#E8EEF0",
        showcoastlines=True, coastlinecolor="#C0C8CC",
        showborders=True, bordercolor="#C0C8CC",
        showcountries=True, countrycolor="#C0C8CC",
    )
    fig_map.update_layout(
        height=580,
        paper_bgcolor="white",
        font=dict(family="Poppins", color=ESCURO),
        margin=dict(l=0, r=0, t=0, b=0),
        legend=dict(
            orientation="h", yanchor="bottom", y=0.02, xanchor="left", x=0.01,
            bgcolor="rgba(255,255,255,0.85)", bordercolor=CINZA, borderwidth=1,
        ),
    )
    st.plotly_chart(fig_map, use_container_width=True)

    nota(
        "<strong>Fonte:</strong> EPE — Empresa de Pesquisa Energética | "
        "Webmap de Infraestrutura de Gás Natural. "
        "<strong>Linhas sólidas</strong> = existentes. <strong>Linhas semitransparentes</strong> = em estudo/planejamento. "
        "Estrela laranja = ativo simulado (ajustável no menu lateral).",
        "fonte",
    )

    # Distribuição por status
    st.markdown('<div class="sec-header">Status dos trechos por tipo</div>', unsafe_allow_html=True)
    df_status = df_f.groupby(["tipo", "status"]).size().reset_index(name="n")
    if not df_status.empty:
        fig_st = px.bar(
            df_status, x="tipo", y="n", color="status", barmode="stack",
            color_discrete_sequence=[VERDE, PETROLEO, AMARELO, LARANJA, CINZA, "#4A7C8E"],
            labels={"tipo": "Tipo de duto", "n": "Nº de trechos", "status": "Status"},
        )
        fig_st.update_layout(
            height=280, paper_bgcolor="white", plot_bgcolor="white",
            font=dict(family="Poppins", color=ESCURO),
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig_st, use_container_width=True)

# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — CONECTIVIDADE DUTOVIÁRIA
# ══════════════════════════════════════════════════════════════════════════════
with tab_conect:
    st.markdown("""
    <div style="padding:14px 0 6px 0">
        <h3 style="color:#30515F;margin:0">Conectividade Dutoviária do Ativo</h3>
        <p style="font-size:13px;color:#888;margin:4px 0 0 0">
            Distância ao duto mais próximo, score de atratividade e recomendação comercial — 
            ajuste as coordenadas no menu lateral.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Calcula distância de cada trecho ao ponto simulado
    df_calc = df[df["tipo"].isin(tipos_sel) & df["status"].isin(status_sel)].copy()

    results = []
    for _, row in df_calc.iterrows():
        coords = row.get("coords", [])
        if not coords:
            continue
        d = dist_ponto_a_trecho(sim_lat, sim_lon, coords)
        if d is None:
            continue
        sc = score_atratividade(d, row["tipo"], row["status"])
        results.append({
            "tipo":   row["tipo"],
            "nome":   row["nome"],
            "status": row["status"],
            "uf":     row["uf"],
            "dist_km": round(d, 1),
            "score":  sc,
        })

    if not results:
        st.info("Sem trechos com geometria disponível para calcular distâncias. Verifique os filtros.")
        st.stop()

    df_res = pd.DataFrame(results).sort_values("dist_km")

    # Melhor de cada tipo
    best = {}
    for tipo in ["Distribuição", "Transporte", "Escoamento"]:
        sub = df_res[df_res["tipo"] == tipo]
        if not sub.empty:
            best[tipo] = sub.iloc[0]

    # ── KPIs de conectividade ────────────────────────────────────────────────
    st.markdown('<div class="sec-header">Resumo de conectividade</div>', unsafe_allow_html=True)

    # Score consolidado: máximo ponderado entre todos os trechos
    score_max = df_res["score"].max() if not df_res.empty else 0
    atr_label, atr_cor = classificar_atratividade(score_max)

    # Melhor trecho geral
    melhor_row = df_res.iloc[0]

    cols_kpi = st.columns(4)
    with cols_kpi[0]:
        st.markdown(f"""<div class="kpi-card" style="border-color:{LARANJA}">
            <div class="kpi-label">Duto mais próximo</div>
            <div class="kpi-value">{melhor_row['dist_km']:.1f} km</div>
            <div class="kpi-sub">{melhor_row['nome'][:30]} · {melhor_row['tipo']}</div></div>""",
            unsafe_allow_html=True)

    # Melhor distribuição
    if "Distribuição" in best:
        r = best["Distribuição"]
        with cols_kpi[1]:
            st.markdown(f"""<div class="kpi-card" style="border-color:{VERDE}">
                <div class="kpi-label">Dist. ao gasoduto de distribuição</div>
                <div class="kpi-value">{r['dist_km']:.1f} km</div>
                <div class="kpi-sub">{r['nome'][:28]} · {r['status']}</div></div>""",
                unsafe_allow_html=True)
    else:
        with cols_kpi[1]:
            st.markdown(f"""<div class="kpi-card" style="border-color:{CINZA}">
                <div class="kpi-label">Dist. ao gasoduto de distribuição</div>
                <div class="kpi-value">N/D</div>
                <div class="kpi-sub">Sem dados filtrados</div></div>""",
                unsafe_allow_html=True)

    # Melhor transporte
    if "Transporte" in best:
        r = best["Transporte"]
        with cols_kpi[2]:
            st.markdown(f"""<div class="kpi-card" style="border-color:{PETROLEO}">
                <div class="kpi-label">Dist. ao gasoduto de transporte</div>
                <div class="kpi-value">{r['dist_km']:.1f} km</div>
                <div class="kpi-sub">{r['nome'][:28]} · {r['status']}</div></div>""",
                unsafe_allow_html=True)
    else:
        with cols_kpi[2]:
            st.markdown(f"""<div class="kpi-card" style="border-color:{CINZA}">
                <div class="kpi-label">Dist. ao gasoduto de transporte</div>
                <div class="kpi-value">N/D</div>
                <div class="kpi-sub">Sem dados filtrados</div></div>""",
                unsafe_allow_html=True)

    with cols_kpi[3]:
        st.markdown(f"""<div class="kpi-card" style="border-color:{atr_cor}">
            <div class="kpi-label">Score de atratividade dutoviária</div>
            <div class="kpi-value" style="color:{atr_cor}">{score_max:.0f} / 100</div>
            <div class="kpi-sub" style="color:{atr_cor};font-weight:600">{atr_label}</div></div>""",
            unsafe_allow_html=True)

    # ── Gauge / Interpretação ────────────────────────────────────────────────
    st.markdown('<div class="sec-header">Interpretação do score</div>', unsafe_allow_html=True)

    c_gauge, c_interp = st.columns([1, 2])

    with c_gauge:
        fig_g = go.Figure(go.Indicator(
            mode="gauge+number",
            value=score_max,
            number={"font": {"size": 32, "family": "Poppins"}, "suffix": " pts"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": atr_cor},
                "steps": [
                    {"range": [0,  15], "color": "#F5E6E6"},
                    {"range": [15, 40], "color": "#FFF3E0"},
                    {"range": [40, 70], "color": "#FFFDE7"},
                    {"range": [70,100], "color": "#E8F5E9"},
                ],
                "threshold": {"line": {"color": ESCURO, "width": 2}, "thickness": 0.75, "value": score_max},
            },
            title={"text": "Atratividade Dutoviária", "font": {"size": 13}},
        ))
        fig_g.update_layout(
            height=240, paper_bgcolor="white",
            font=dict(family="Poppins", color=ESCURO),
            margin=dict(l=10, r=10, t=30, b=10),
        )
        st.plotly_chart(fig_g, use_container_width=True)

    with c_interp:
        # Texto de recomendação dinâmico
        if "Distribuição" in best:
            r = best["Distribuição"]
            d_distr = r["dist_km"]
            s_distr = r["status"]
        else:
            d_distr, s_distr = None, None

        if "Transporte" in best:
            r = best["Transporte"]
            d_trans = r["dist_km"]
            s_trans = r["status"]
        else:
            d_trans, s_trans = None, None

        recomendacoes = []

        if d_distr is not None:
            if d_distr <= 10 and s_distr == "Existente":
                recomendacoes.append(("✅", VERDE, "Conexão ao gasoduto de distribuição",
                    f"A apenas <strong>{d_distr:.1f} km</strong> de uma rede de distribuição <em>existente</em>. "
                    "Potencial de injeção ou fornecimento direto ao mercado local. "
                    "Ponto de entrega (citygate) provavelmente acessível. Score comercial de curto prazo: alto."))
            elif d_distr <= 30 and s_distr == "Existente":
                recomendacoes.append(("🟡", AMARELO, "Distribuição acessível com investimento logístico",
                    f"Rede de distribuição existente a <strong>{d_distr:.1f} km</strong>. "
                    "Viável com ramal de conexão; avaliar custo de extensão vs. volume contratado."))
            elif s_distr in ("Em estudo", "Em avaliação"):
                recomendacoes.append(("🔵", PETROLEO, "Distribuição em estudo na região",
                    f"Trecho de distribuição em planejamento a <strong>{d_distr:.1f} km</strong>. "
                    "Não contabilizar como garantia de suprimento: acompanhar EPE/ANP para atualização de status."))
            elif d_distr > 50:
                recomendacoes.append(("🔴", LARANJA, "Distribuição distante",
                    f"Rede de distribuição mais próxima a <strong>{d_distr:.1f} km</strong>. "
                    "Custo de extensão elevado; avaliar alternativas como GNL/GNC ou biometano comprimido."))

        if d_trans is not None:
            if d_trans <= 20 and s_trans == "Existente":
                recomendacoes.append(("📡", PETROLEO, "Proximidade estratégica à malha de transporte",
                    f"Gasoduto de transporte a <strong>{d_trans:.1f} km</strong>. "
                    "Posição estratégica para volumes maiores. Requer análise regulatória (ANP/CADE) e "
                    "negociação de acesso com o transportador."))
            elif d_trans <= 50 and s_trans == "Existente":
                recomendacoes.append(("🟡", AMARELO, "Malha de transporte na região",
                    f"Gasoduto de transporte a <strong>{d_trans:.1f} km</strong>. "
                    "Conexão viável para volumes industriais; acesso via tarifa regulada."))

        if not recomendacoes:
            recomendacoes.append(("ℹ️", CINZA, "Conectividade limitada na região filtrada",
                "Nenhuma rede de distribuição ou transporte próxima nos filtros selecionados. "
                "Considere ampliar o raio de busca ou verificar filtros de status/UF."))

        for icon, cor, titulo, texto in recomendacoes:
            st.markdown(f"""
            <div style="border-left:4px solid {cor};padding:10px 14px;margin-bottom:10px;
                        background:rgba(0,0,0,0.02);border-radius:4px">
                <span style="font-weight:700;color:{ESCURO}">{icon} {titulo}</span><br>
                <span style="font-size:13px;color:#555">{texto}</span>
            </div>
            """, unsafe_allow_html=True)

    # ── Top 10 dutos mais próximos ───────────────────────────────────────────
    st.markdown('<div class="sec-header">Top 10 trechos mais próximos ao ativo</div>', unsafe_allow_html=True)

    df_top = df_res.head(10).copy()
    df_top["Atratividade"] = df_top["score"].apply(lambda s: classificar_atratividade(s)[0])
    df_top = df_top.rename(columns={
        "tipo": "Tipo", "nome": "Nome / ID", "status": "Status",
        "uf": "UF", "dist_km": "Distância (km)", "score": "Score",
    })

    def _style_atr(v):
        colors = {"Alta": VERDE, "Média": AMARELO, "Baixa": LARANJA, "Muito baixa": CINZA}
        c = colors.get(v, CINZA)
        return f"color:{c};font-weight:600"

    try:
        styled = df_top[["Tipo","Nome / ID","Status","UF","Distância (km)","Score","Atratividade"]].style\
            .map(_style_atr, subset=["Atratividade"])\
            .format({"Distância (km)": "{:.1f}", "Score": "{:.1f}"})
    except Exception:
        styled = df_top[["Tipo","Nome / ID","Status","UF","Distância (km)","Score","Atratividade"]]

    st.dataframe(styled, use_container_width=True)

    # ── Gráfico de curva de score por distância ──────────────────────────────
    st.markdown('<div class="sec-header">Curva de score por distância — comparativo por tipo</div>',
                unsafe_allow_html=True)

    dists_plot = np.arange(0, 201, 2)
    fig_sc = go.Figure()
    for tipo, cor in COR_TIPO.items():
        if tipo not in tipos_sel:
            continue
        # Score com status "Existente" (linha sólida) e "Em estudo" (pontilhada)
        for status_ex, dash, label_sfx in [("Existente", "solid", ""), ("Em estudo", "dot", " (em estudo)")]:
            sc_vals = [score_atratividade(d, tipo, status_ex) for d in dists_plot]
            fig_sc.add_trace(go.Scatter(
                x=dists_plot, y=sc_vals,
                mode="lines", name=f"{tipo}{label_sfx}",
                line=dict(color=cor, width=2 if status_ex == "Existente" else 1.2, dash=dash),
                hovertemplate="%{x} km → Score %{y:.1f}<extra></extra>",
            ))
    # Linha vertical na menor distância real
    dist_min_real = df_res["dist_km"].min() if not df_res.empty else None
    if dist_min_real is not None:
        fig_sc.add_vline(x=dist_min_real, line_dash="dot", line_color=LARANJA,
                         annotation_text=f"Duto mais próximo: {dist_min_real:.1f} km",
                         annotation_font_color=LARANJA, annotation_position="top right")

    layout_sc = dict(PLOTLY_LAYOUT)
    layout_sc["height"] = 300
    layout_sc["xaxis"] = dict(title="Distância ao duto (km)")
    layout_sc["yaxis"] = dict(title="Score de atratividade (0–100)")
    fig_sc.update_layout(**layout_sc)
    st.plotly_chart(fig_sc, use_container_width=True)

    nota(
        "<strong>Metodologia do score:</strong> Decaimento exponencial com meia-vida ≈ 50 km × "
        "peso do tipo (Distribuição=1,0 · Transporte=0,65 · Escoamento=0,40) × "
        "peso do status (Existente=1,0 · Construção=0,70 · Planejado=0,40 · Estudo/Avaliação=0,30). "
        "Lógica baseada nas diretrizes do PDE/EPE: infraestrutura existente de distribuição = maior aderência "
        "comercial imediata; transporte = oportunidade estratégica regulatória; 'em estudo' não deve receber "
        "mesmo peso de ativo existente.",
        "calc",
    )

# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — TABELA
# ══════════════════════════════════════════════════════════════════════════════
with tab_tabela:
    st.markdown('<div class="sec-header">Trechos carregados da EPE</div>', unsafe_allow_html=True)

    df_show = df_f[["tipo","nome","status","uf","ext_km","diametro","fonte"]].copy()
    df_show.columns = ["Tipo","Nome / ID","Status","UF","Extensão (km)","Diâm. (pol)","Fonte"]

    st.dataframe(
        df_show.style.format({"Extensão (km)": lambda v: f"{v:.1f}" if pd.notna(v) else "—",
                               "Diâm. (pol)":  lambda v: f"{v:.0f}" if pd.notna(v) else "—"}),
        use_container_width=True, height=500,
    )
    st.download_button(
        "Baixar tabela (CSV)",
        df_show.to_csv(index=False).encode("utf-8"),
        "dutos_epe_cnp.csv", "text/csv",
    )

    nota(
        "<strong>Fonte:</strong> EPE — Empresa de Pesquisa Energética. "
        "Webmap de Infraestrutura de Gás Natural (MapServer público). "
        "Camadas: 4 (Escoamento), 5 (Transporte), 6 (Distribuição). "
        "Atualização via <code>fetch_data.py</code> (GitHub Actions).",
        "fonte",
    )
