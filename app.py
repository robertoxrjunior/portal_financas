import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import time
import json

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="Portal Finanças | Conta Conjunta",
    page_icon="💖",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- ESTILO DARK + ROSA FORTE + BARRA INFERIOR ESTILO APP ---
st.markdown("""
<style>
    /* Esconde barra lateral e padding inferior para caber a nav bar fixa */
    [data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none !important; }
    .stApp { background-color: #0D0B12; color: #FAFAFA; }
    .block-container { padding-top: 1.5rem; padding-bottom: 6.5rem; max-width: 1200px; }

    /* Banner Topo */
    .hero-banner {
        background: linear-gradient(135deg, #FF1E8A 0%, #9D174D 100%);
        border-radius: 16px;
        padding: 18px 22px;
        margin-bottom: 18px;
        box-shadow: 0 8px 24px rgba(255, 30, 138, 0.25);
    }
    .hero-title { font-size: 22px; font-weight: 800; color: #FFFFFF; margin: 0; }
    .hero-sub { font-size: 13px; color: #FCE7F3; margin-top: 2px; }

    /* Cards de Métricas */
    .metric-card {
        background-color: #171320;
        border: 1px solid #2E243D;
        border-radius: 14px;
        padding: 16px;
        text-align: center;
        margin-bottom: 10px;
    }
    .metric-card-pink {
        background: linear-gradient(180deg, #251326 0%, #171320 100%);
        border: 1.5px solid #FF2E93;
        border-radius: 14px;
        padding: 16px;
        text-align: center;
        margin-bottom: 10px;
        box-shadow: 0 4px 16px rgba(255, 46, 147, 0.15);
    }
    .metric-title { font-size: 12px; text-transform: uppercase; letter-spacing: 0.6px; color: #A89BB5; margin-bottom: 6px; }
    .metric-value { font-size: 24px; font-weight: 800; color: #FFFFFF; }

    /* Cards de Contas Fixas (estilo Portal Estruturados) */
    .conta-card {
        background-color: #171320;
        border-left: 5px solid #FF2E93;
        border-top: 1px solid #2E243D;
        border-right: 1px solid #2E243D;
        border-bottom: 1px solid #2E243D;
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 8px;
    }
    .conta-paga { border-left-color: #10B981; opacity: 0.72; }
    .conta-alerta { border-left-color: #F59E0B; }

    .meta-card {
        background-color: #171320;
        border: 1px solid #2E243D;
        border-radius: 12px;
        padding: 14px 16px;
        margin-bottom: 10px;
    }
    .tag-resp {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 700;
        background-color: rgba(255, 46, 147, 0.18);
        color: #FF7AC3;
        border: 1px solid rgba(255, 46, 147, 0.45);
    }

    /* Botões Primários em Rosa Forte */
    div.stButton > button[kind="primary"] {
        background: linear-gradient(90deg, #FF1E8A 0%, #D61F69 100%) !important;
        border: none !important;
        color: #FFFFFF !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        box-shadow: 0 4px 12px rgba(255, 30, 138, 0.25);
    }
    div.stButton > button[kind="secondary"] {
        background-color: #1E192B !important;
        border: 1px solid #3B2F4D !important;
        color: #E2D9EC !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
    }

    /* Barra de Navegação Inferior Fixa Estilo App */
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-anchor) {
        position: fixed;
        bottom: 0;
        left: 0;
        right: 0;
        z-index: 9999;
        background-color: #14101D;
        border-top: 1px solid #FF2E93;
        padding: 10px 16px 14px 16px;
        box-shadow: 0 -6px 24px rgba(0, 0, 0, 0.65);
    }
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-anchor) button {
        width: 100%;
        padding: 8px 4px !important;
        font-size: 13px !important;
    }
</style>
""", unsafe_allow_html=True)

# --- CONEXÃO GOOGLE SHEETS ---
@st.cache_resource
def conectar_planilha():
    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
    creds_dict = json.loads(st.secrets["google_json"])
    creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
    client = gspread.authorize(creds)
    return client.open("Base_Financas_Pessoais")

sheet = conectar_planilha()
ws_lanc = sheet.worksheet("Lancamentos")
ws_contas = sheet.worksheet("Contas_Fixas")
ws_metas = sheet.worksheet("Metas_Cartoes")
ws_orc = sheet.worksheet("Orcamentos")

# --- CONVERSOR NUMÉRICO SEGURO ---
def limpar_valor(val):
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).replace("R$", "").strip()
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0

# --- CONTROLE DE NAVEGAÇÃO INFERIOR E DUPLO CLIQUE ---
if "pagina_atual" not in st.session_state:
    st.session_state.pagina_atual = "inicio"
if "confirmar_id" not in st.session_state:
    st.session_state.confirmar_id = None
if "confirmar_ts" not in st.session_state:
    st.session_state.confirmar_ts = 0.0

def checar_duplo_clique(item_id):
    agora = time.time()
    if st.session_state.confirmar_id == item_id and (agora - st.session_state.confirmar_ts) <= 4.0:
        st.session_state.confirmar_id = None
        return True
    st.session_state.confirmar_id = item_id
    st.session_state.confirmar_ts = agora
    return False

# --- CARREGAR DADOS & RESET MENSAL ---
hoje = datetime.now()
mes_atual = hoje.strftime("%Y-%m")

df_lanc = pd.DataFrame(ws_lanc.get_all_records())
df_contas = pd.DataFrame(ws_contas.get_all_records())
df_metas = pd.DataFrame(ws_metas.get_all_records())
df_orc = pd.DataFrame(ws_orc.get_all_records())

if not df_lanc.empty and "Valor" in df_lanc.columns:
    df_lanc["Valor"] = df_lanc["Valor"].apply(limpar_valor)
if not df_contas.empty and "Valor_Previsto" in df_contas.columns:
    df_contas["Valor_Previsto"] = df_contas["Valor_Previsto"].apply(limpar_valor)
if not df_metas.empty:
    if "Limite_ou_Meta" in df_metas.columns:
        df_metas["Limite_ou_Meta"] = df_metas["Limite_ou_Meta"].apply(limpar_valor)
    if "Valor_Atual" in df_metas.columns:
        df_metas["Valor_Atual"] = df_metas["Valor_Atual"].apply(limpar_valor)
if not df_orc.empty and "Orcamento_Mensal" in df_orc.columns:
    df_orc["Orcamento_Mensal"] = df_orc["Orcamento_Mensal"].apply(limpar_valor)

# Reset mensal automático das contas fixas
if not df_contas.empty and "Mes_Atualizado" in df_contas.columns:
    precisa_reset = False
    for idx, row in df_contas.iterrows():
        if str(row["Mes_Atualizado"]) != mes_atual:
            ws_contas.update_cell(idx + 2, 7, "Pendente")
            ws_contas.update_cell(idx + 2, 8, mes_atual)
            precisa_reset = True
    if precisa_reset:
        st.rerun()

# --- CABEÇALHO & FILTROS GLOBAIS ---
st.markdown("""
<div class="hero-banner">
    <div class="hero-title">💖 Portal Finanças — Roberto & Nathalia</div>
    <div class="hero-sub">Controle inteligente da conta conjunta, orçamentos e vencimentos</div>
</div>
""", unsafe_allow_html=True)

f1, f2 = st.columns(2)
with f1:
    meses_disp = sorted(list(set(df_lanc["Mes_Referencia"].astype(str).tolist() + [mes_atual])), reverse=True) if not df_lanc.empty else [mes_atual]
    filtro_mes = st.selectbox("📅 Mês de Referência", meses_disp, index=0)
with f2:
    filtro_resp = st.selectbox("👤 Filtrar Responsável", ["Todos", "Roberto", "Nathalia", "Ambos"])

# Filtra dados pelo mês e responsável
df_l_filt = df_lanc[df_lanc["Mes_Referencia"].astype(str) == filtro_mes].copy() if not df_lanc.empty else pd.DataFrame()
if not df_l_filt.empty and filtro_resp != "Todos":
    df_l_filt = df_l_filt[df_l_filt["Responsavel"] == filtro_resp]

df_c_filt = df_contas.copy()
if not df_c_filt.empty and filtro_resp != "Todos":
    df_c_filt = df_c_filt[df_c_filt["Responsavel"] == filtro_resp]

df_o_filt = df_orc.copy()
if not df_o_filt.empty and filtro_resp != "Todos":
    df_o_filt = df_o_filt[df_o_filt["Responsavel"].isin([filtro_resp, "Ambos"])]

# Cálculos Principais
receitas = float(df_l_filt[df_l_filt["Tipo"] == "Receita"]["Valor"].sum()) if not df_l_filt.empty else 0.0
despesas = float(df_l_filt[df_l_filt["Tipo"] == "Despesa"]["Valor"].sum()) if not df_l_filt.empty else 0.0
orcamento_total = float(df_o_filt["Orcamento_Mensal"].sum()) if not df_o_filt.empty else 0.0
liberado_gastar = orcamento_total - despesas
pendentes_val = float(df_c_filt[df_c_filt["Status_Mes"] == "Pendente"]["Valor_Previsto"].sum()) if not df_c_filt.empty else 0.0
qtd_pendentes = int((df_c_filt["Status_Mes"] == "Pendente").sum()) if not df_c_filt.empty else 0

# =========================================================
# TELA 1: INÍCIO (DASHBOARD DE ORÇAMENTO & CONTAS)
# =========================================================
if st.session_state.pagina_atual == "inicio":
    c1, c2, c3, c4 = st.columns(4)
    cor_lib = "#10B981" if liberado_gastar >= 0 else "#EF4444"
    c1.markdown(f'<div class="metric-card-pink"><div class="metric-title">✨ Liberado p/ Gastar</div><div class="metric-value" style="color:{cor_lib};">R$ {liberado_gastar:,.2f}</div></div>', unsafe_allow_html=True)
    c2.markdown(f'<div class="metric-card"><div class="metric-title">🎯 Orçamento do Mês</div><div class="metric-value">R$ {orcamento_total:,.2f}</div></div>', unsafe_allow_html=True)
    c3.markdown(f'<div class="metric-card"><div class="metric-title">💸 Já Gasto ({filtro_mes})</div><div class="metric-value" style="color:#FF4D9E;">R$ {despesas:,.2f}</div></div>', unsafe_allow_html=True)
    c4.markdown(f'<div class="metric-card"><div class="metric-title">📌 Contas Pendentes ({qtd_pendentes})</div><div class="metric-value" style="color:#F59E0B;">R$ {pendentes_val:,.2f}</div></div>', unsafe_allow_html=True)

    st.write("")
    col_dash
