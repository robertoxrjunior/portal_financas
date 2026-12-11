import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import time
import json

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="Portal Finanças",
    page_icon="☀️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- VETOR SVG DO SOL DE ENROLADOS (CORONA SUN) ---
SOL_ENROLADOS_SVG = """
<svg width="46" height="46" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="sunGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F59E0B"/>
      <stop offset="50%" stop-color="#E91E63"/>
      <stop offset="100%" stop-color="#AD1457"/>
    </linearGradient>
  </defs>
  <path d="M50 4 L55 24 L50 28 L45 24 Z" fill="url(#sunGrad)"/>
  <path d="M50 96 L55 76 L50 72 L45 76 Z" fill="url(#sunGrad)"/>
  <path d="M4 50 L24 45 L28 50 L24 55 Z" fill="url(#sunGrad)"/>
  <path d="M96 50 L76 45 L72 50 L76 55 Z" fill="url(#sunGrad)"/>
  <path d="M17.5 17.5 L34 29 L33 34 L28 34 Z" fill="url(#sunGrad)"/>
  <path d="M82.5 82.5 L66 71 L67 66 L72 66 Z" fill="url(#sunGrad)"/>
  <path d="M82.5 17.5 L71 34 L66 33 L66 28 Z" fill="url(#sunGrad)"/>
  <path d="M17.5 82.5 L29 66 L34 67 L34 72 Z" fill="url(#sunGrad)"/>
  <path d="M33 9 L39 26 L35 28 Z" fill="#F59E0B"/>
  <path d="M67 9 L61 26 L65 28 Z" fill="#F59E0B"/>
  <path d="M33 91 L39 74 L35 72 Z" fill="#F59E0B"/>
  <path d="M67 91 L61 74 L65 72 Z" fill="#F59E0B"/>
  <path d="M9 33 L26 39 L28 35 Z" fill="#F59E0B"/>
  <path d="M9 67 L26 61 L28 65 Z" fill="#F59E0B"/>
  <path d="M91 33 L74 39 L72 35 Z" fill="#F59E0B"/>
  <path d="M91 67 L74 61 L72 65 Z" fill="#F59E0B"/>
  <circle cx="50" cy="50" r="19" fill="url(#sunGrad)"/>
  <circle cx="50" cy="50" r="13" fill="#FFF8E7" fill-opacity="0.25"/>
  <circle cx="50" cy="50" r="9" stroke="#FFFFFF" stroke-width="2" stroke-opacity="0.85"/>
</svg>
"""

# --- ESTILO CLARO + ROSA + ÁGUA EM MOVIMENTO ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');

    .stApp {
        background: linear-gradient(180deg, #F8F4F7 0%, #EFE7EE 100%);
        color: #1F1B24;
        font-family: 'Inter', sans-serif;
    }

    [data-testid="stSidebar"], [data-testid="collapsedControl"], #MainMenu, footer, header {
        display: none !important;
    }

    .block-container {
        padding-top: 1.4rem !important;
        padding-bottom: 6.5rem !important;
        max-width: 780px !important;
    }

    .top-date {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1.2px;
        text-transform: uppercase;
        color: #9E6B84;
        margin-bottom: 2px;
    }
    .top-greeting {
        font-family: 'Playfair Display', serif;
        font-size: 30px;
        font-weight: 700;
        color: #1F1B24;
        line-height: 1.15;
    }
    .section-kicker {
        font-size: 11px;
        font-weight: 700;
        letter-spacing: 1px;
        text-transform: uppercase;
        color: #C2185B;
        margin-top: 10px;
        margin-bottom: 2px;
    }
    .section-title {
        font-size: 17px;
        font-weight: 700;
        color: #1F1B24;
        margin-bottom: 12px;
    }

    .white-card {
        background-color: #FFFFFF;
        border-radius: 24px;
        padding: 18px 20px;
        box-shadow: 0 8px 24px rgba(194, 24, 91, 0.06);
        border: 1px solid rgba(233, 30, 99, 0.08);
        margin-bottom: 14px;
    }
    .card-accent-pink { border-left: 5px solid #E91E63; }
    .card-accent-green { border-left: 5px solid #10B981; opacity: 0.85; }
    .card-accent-amber { border-left: 5px solid #F59E0B; }

    .hero-budget {
        background: linear-gradient(135deg, #E91E63 0%, #AD1457 100%);
        color: #FFFFFF;
        border-radius: 26px;
        padding: 24px 24px;
        box-shadow: 0 12px 28px rgba(233, 30, 99, 0.25);
        margin-bottom: 18px;
        text-align: center;
    }
    .hero-label {
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 1px;
        text-transform: uppercase;
        opacity: 0.92;
    }
    .hero-value {
        font-size: 38px;
        font-weight: 700;
        margin: 6px 0 4px 0;
    }
    .hero-sub {
        font-size: 13px;
        opacity: 0.9;
    }

    /* --- ANIMAÇÃO DE ONDAS DA ÁGUA EM MOVIMENTO --- */
    @keyframes waveMove1 {
        0% { transform: translateX(0); }
        100% { transform: translateX(-50%); }
    }
    @keyframes waveMove2 {
        0% { transform: translateX(-50%); }
        100% { transform: translateX(0); }
    }

    .water-card {
        position: relative;
        background-color: #FFFFFF;
        border-radius: 26px;
        height: 260px;
        padding: 22px 24px;
        box-shadow: 0 10px 28px rgba(194, 24, 91, 0.08);
        border: 1px solid rgba(233, 30, 99, 0.14);
        overflow: hidden;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        margin-bottom: 16px;
    }
    .water-header {
        position: relative;
        z-index: 4;
        display: flex;
        justify-content: space-between;
        align-items: baseline;
    }
    .water-title {
        font-size: 17px;
        font-weight: 700;
        color: #1F1B24;
    }
    .water-numbers {
        font-size: 15px;
        color: #7A6E7D;
    }
    .water-numbers strong {
        font-size: 18px;
        color: #C2185B;
    }
    .water-footer {
        position: relative;
        z-index: 4;
        text-align: center;
        font-size: 13px;
        font-weight: 600;
        color: #4A3B47;
        background: rgba(255, 255, 255, 0.85);
        backdrop-filter: blur(6px);
        padding: 7px 16px;
        border-radius: 999px;
        align-self: center;
        box-shadow: 0 2px 10px rgba(0,0,0,0.05);
    }
    .water-fill {
        position: absolute;
        bottom: 0;
        left: 0;
        width: 100%;
        background: linear-gradient(180deg, rgba(244, 143, 177, 0.72) 0%, rgba(233, 30, 99, 0.88) 100%);
        transition: height 1s ease-in-out;
        z-index: 1;
    }
    .wave-svg-back {
        position: absolute;
        top: -22px;
        left: 0;
        width: 200%;
        height: 24px;
        animation: waveMove2 7s linear infinite;
        opacity: 0.45;
        z-index: 1;
    }
    .wave-svg-front {
        position: absolute;
        top: -18px;
        left: 0;
        width: 200%;
        height: 20px;
        animation: waveMove1 4.5s linear infinite;
        z-index: 2;
    }

    .tag-pink {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 11px;
        font-weight: 600;
        background-color: #FCE4EC;
        color: #C2185B;
    }

    .stProgress > div > div > div > div {
        background-color: #E91E63 !important;
    }

    div.stButton > button {
        width: 100%;
        border-radius: 14px;
        font-weight: 600;
        border: 1px solid #F8BBD0;
        background-color: #FFFFFF;
        color: #C2185B;
    }
    div.stButton > button:hover {
        background-color: #FCE4EC;
        border-color: #E91E63;
    }
    div.stButton > button[kind="primary"] {
        background-color: #E91E63 !important;
        color: #FFFFFF !important;
        border: none !important;
    }

    /* Barra inferior fixa somente ícones */
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) {
        position: fixed !important;
        bottom: 14px !important;
        left: 50% !important;
        transform: translateX(-50%) !important;
        width: 92% !important;
        max-width: 420px !important;
        background: rgba(255, 255, 255, 0.96) !important;
        backdrop-filter: blur(14px);
        border-radius: 999px !important;
        padding: 6px 10px !important;
        box-shadow: 0 10px 30px rgba(31, 27, 36, 0.16) !important;
        border: 1px solid rgba(233, 30, 99, 0.18) !important;
        z-index: 9999 !important;
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: center !important;
        justify-content: space-around !important;
        gap: 4px !important;
    }
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) > div {
        flex: 1 1 20% !important;
        width: 20% !important;
        min-width: 0 !important;
        max-width: 20% !important;
    }
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) button {
        border-radius: 999px !important;
        padding: 8px 0 !important;
        min-height: 44px !important;
        height: 44px !important;
        border: none !important;
        box-shadow: none !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
    }
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) button p {
        font-size: 20px !important;
        line-height: 1 !important;
        margin: 0 !important;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# TELA DE LOGIN
# ==============================================================================
if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None

if st.session_state.usuario_logado is None:
    st.write("")
    st.write("")
    _, col_login, _ = st.columns([1, 2, 1])
    with col_login:
        st.markdown(f"""
        <div class="white-card" style="text-align:center; padding: 28px 24px;">
            <div style="display:flex; justify-content:center; margin-bottom: 8px;">{SOL_ENROLADOS_SVG}</div>
            <div style="font-family: 'Playfair Display', serif; font-size: 26px; font-weight: 700; color: #1F1B24;">Portal Finanças</div>
            <div style="font-size: 13px; color: #7A6E7D; margin-top: 4px;">Acesso restrito</div>
        </div>
        """, unsafe_allow_html=True)

        with st.form("form_login"):
            usuarios_validos = dict(st.secrets.get("usuarios", {"Roberto": "1234", "Nathalia": "1234"}))
            user_input = st.selectbox("Quem está acessando?", list(usuarios_validos.keys()))
            senha_input = st.text_input("Senha", type="password", placeholder="Digite sua senha")
            entrar = st.form_submit_button("Entrar", type="primary")

            if entrar:
                if str(usuarios_validos.get(user_input)) == str(senha_input):
                    st.session_state.usuario_logado = user_input
                    st.rerun()
                else:
                    st.error("Senha incorreta. Tente novamente.")
    st.stop()

# ==============================================================================
# PORTAL LOGADO
# ==============================================================================
usuario_atual = st.session_state.usuario_logado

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

if "pagina_atual" not in st.session_state:
    st.session_state.pagina_atual = "Início"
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

hoje = datetime.now()
mes_atual = hoje.strftime("%Y-%m")

dias_semana = ["SEGUNDA-FEIRA", "TERÇA-FEIRA", "QUARTA-FEIRA", "QUINTA-FEIRA", "SEXTA-FEIRA", "SÁBADO", "DOMINGO"]
meses_pt = ["JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO", "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO"]
data_extenso = f"{dias_semana[hoje.weekday()]}, {hoje.day} DE {meses_pt[hoje.month - 1]}"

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

if not df_contas.empty and "Mes_Atualizado" in df_contas.columns:
    precisa_reset = False
    for idx, row in df_contas.iterrows():
        if str(row["Mes_Atualizado"]) != mes_atual:
            ws_contas.update_cell(idx + 2, 7, "Pendente")
            ws_contas.update_cell(idx + 2, 8, mes_atual)
            precisa_reset = True
    if precisa_reset:
        st.rerun()

# --- CABEÇALHO ---
st.markdown(f"""
<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
    <div>
        <div class="top-date">{data_extenso}</div>
        <div class="top-greeting">Olá, {usuario_atual}</div>
    </div>
    <div>{SOL_ENROLADOS_SVG}</div>
</div>
""", unsafe_allow_html=True)

f1, f2, f3 = st.columns([2, 2, 1])
with f1:
    meses_disp = sorted(list(set(df_lanc["Mes_Referencia"].astype(str).str.strip().tolist() + [mes_atual])), reverse=True) if not df_lanc.empty else [mes_atual]
    default_idx = meses_disp.index(st.session_state.get("mes_selecionado", mes_atual)) if st.session_state.get("mes_selecionado", mes_atual) in meses_disp else 0
    filtro_mes = st.selectbox("Período", meses_disp, index=default_idx, label_visibility="collapsed")
with f2:
    filtro_resp = st.selectbox("Pessoa", ["Todos", "Roberto", "Nathalia", "Ambos"], label_visibility="collapsed")
with f3:
    if st.button("🔒", key="btn_logout", help="Sair"):
        st.session_state.usuario_logado = None
        st.rerun()

df_l_filt = df_lanc[df_lanc["Mes_Referencia"].astype(str).str.strip() == filtro_mes].copy() if not df_lanc.empty else pd.DataFrame()
if not df_l_filt.empty and filtro_resp != "Todos":
    df_l_filt = df_l_filt[df_l_filt["Responsavel"].astype(str).str.strip() == filtro_resp]

despesas = float(df_l_filt[df_l_filt["Tipo"].astype(str).str.strip() == "Despesa"]["Valor"].sum()) if not df_l_filt.empty else 0.0

df_c_filt = df_contas.copy()
if not df_c_filt.empty and filtro_resp != "Todos":
    df_c_filt = df_c_filt[df_c_filt["Responsavel"].astype(str).str.strip() == filtro_resp]

df_o_filt = df_orc.copy()
if not df_o_filt.empty and filtro_resp != "Todos":
    df_o_filt = df_o_filt[df_o_filt["Responsavel"].astype(str).str.strip().isin([filtro_resp, "Ambos"])]

orcamento_total = float(df_o_filt["Orcamento_Mensal"].sum()) if not df_o_filt.empty else 0.0
liberado_gastar = orcamento_total - despesas

pct_real = (despesas / orcamento_total) * 100 if orcamento_total > 0 else 0.0
# Garante altura mínima visível de 10% quando houver qualquer gasto > 0
pct_visual = min(max(pct_real, 10.0), 100.0) if despesas > 0 else 0.0

# ==============================================================================
# PÁGINA 1: INÍCIO (CLEAN: QUANTO PODEMOS GASTAR + ÁGUA EM MOVIMENTO)
# ==============================================================================
if st.session_state.pagina_atual == "Início":
    st.write("")
    st.markdown(f"""
    <div class="hero-budget">
        <div class="hero-label">DISPONÍVEL PARA GASTAR ({filtro_mes})</div>
        <div class="hero-value">R$ {liberado_gastar:,.2f}</div>
        <div class="hero-sub">Orçamento total previsto: R$ {orcamento_total:,.2f}</div>
    </div>
    """, unsafe_allow_html=True)

    # SVG das ondas animadas no topo da água
    onda_svg = """
    <svg viewBox="0 0 1200 120" preserveAspectRatio="none" style="width:100%; height:100%; display:block;">
        <path d="M0,40 C150,90 350,0 600,40 C850,80 1050,10 1200,40 L1200,120 L0,120 Z" fill="#F48FB1"></path>
    </svg>
    """

    st.markdown(f"""
    <div class="water-card">
        <div class="water-header">
            <span class="water-title">Consumo do Orçamento</span>
            <span class="water-numbers"><strong>R$ {despesas:,.2f}</strong> / R$ {orcamento_total:,.2f}</span>
        </div>
        <div class="water-fill" style="height: {pct_visual:.1f}%;">
            <div class="wave-svg-back">{onda_svg}</div>
            <div class="wave-svg-front">{onda_svg}</div>
        </div>
        <div class="water-footer">
            {pct_real:.1f}% do orçamento utilizado neste mês
        </div>
    </div>
    """, unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 2: CONTAS FIXAS
# ==============================================================================
elif st.session_state.pagina_atual == "Contas":
    st.markdown('<div class="section-kicker">PAINEL OPERACIONAL</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Contas Fixas (Duplo clique para baixar)</div>', unsafe_allow_html=True)

    c_add, c_edit = st.columns(2)
    with c_add:
        with st.expander("➕ Nova Conta Fixa"):
            with st.form("form_nova_conta", clear_on_submit=True):
                nc_nome = st.text_input("Nome da Conta", placeholder="Ex: Condomínio, Energia...")
                nc_cat = st.selectbox("Categoria", ["Moradia", "Assinaturas", "Saúde", "Transporte", "Alimentação", "Outros"])
                nc_dia = st.number_input("Dia Vencimento", min_value=1, max_value=31, value=10)
                nc_val = st.number_input("Valor Previsto (R$)", min_value=0.01, step=10.0, format="%.2f")
                nc_resp = st.selectbox("Responsável", ["Ambos", "Roberto", "Nathalia"])
                if st.form_submit_button("Cadastrar Conta", type="primary"):
                    if nc_nome.strip():
                        novo_id = int(pd.to_numeric(df_contas["ID"], errors="coerce").max() + 1) if not df_contas.empty else 1
                        ws_contas.append_row([novo_id, nc_nome.strip(), nc_cat, int(nc_dia), float(nc_val), nc_resp, "Pendente", mes_atual], value_input_option="USER_ENTERED")
                        st.rerun()

    with c_edit:
        with st.expander("✏️ Editar / Excluir Conta"):
            if not df_contas.empty:
                opcoes_c = {f"{r['Conta']} (R$ {float(r['Valor_Previsto']):,.2f})": idx for idx, r in df_contas.iterrows()}
                sel_c = st.selectbox("Conta", list(opcoes_c.keys()))
                idx_s = opcoes_c[sel_c]
                row_s = df_contas.loc[idx_s]
                with st.form("form_ed_conta"):
                    ed_nome = st.text_input("Nome", value=str(row_s["Conta"]))
                    ed_dia = st.number_input("Dia", min_value=1, max_value=31, value=int(row_s["Dia_Vencimento"]))
                    ed_val = st.number_input("Valor (R$)", min_value=0.01, value=float(row_s["Valor_Previsto"]), step=10.0, format="%.2f")
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("Salvar", type="primary"):
                        linha = int(idx_s) + 2
                        ws_contas.update(f"B{linha}:E{linha}", [[ed_nome.strip(), row_s["Categoria"], int(ed_dia), float(ed_val)]], value_input_option="USER_ENTERED")
                        st.rerun()
                    if b2.form_submit_button("Excluir"):
                        ws_contas.delete_rows(int(idx_s) + 2)
                        st.rerun()

    if not df_c_filt.empty:
        df_c_ord = df_c_filt.sort_values(by=["Status_Mes", "Dia_Vencimento"], ascending=[False, True])
        cols = st.columns(2)
        for i, (idx, row) in enumerate(df_c_ord.iterrows()):
            pago = row["Status_Mes"] == "Pago"
            dia_v = int(row["Dia_Vencimento"])
            atrasado = (not pago) and (hoje.day > dia_v) and (filtro_mes == mes_atual)
            alerta = (not pago) and (0 <= dia_v - hoje.day <= 3) and (filtro_mes == mes_atual)

            card_cls = "white-card card-accent-green" if pago else ("white-card card-accent-amber" if alerta else "white-card card-accent-pink")
            sla_txt = "✅ PAGO" if pago else ("🚨 VENCIDA" if atrasado else (f"⚠️ Vence dia {dia_v}" if alerta else f"📅 Dia {dia_v}"))

            with cols[i % 2]:
                st.markdown(f"""
                <div class="{card_cls}" style="margin-bottom:8px;">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <strong style="font-size:16px;">{row['Conta']}</strong>
                        <span class="tag-pink">{row['Responsavel']}</span>
                    </div>
                    <div style="font-size:20px; font-weight:700; color:#C2185B; margin:6px 0;">R$ {float(row['Valor_Previsto']):,.2f}</div>
                    <div style="font-size:12px; color:#7A6E7D;">{row['Categoria']} • {sla_txt}</div>
                </div>
                """, unsafe_allow_html=True)

                aguardando = (st.session_state.confirmar_id == f"conta_{row['ID']}")
                lbl = ("⚠️ Confirmar Reversão" if aguardando else "↩️ Reverter") if pago else ("⚡ Clique novamente p/ Confirmar!" if aguardando else "☀️ Marcar Pago (2x)")
                if st.button(lbl, key=f"btn_c_{row['ID']}", type="primary" if not pago else "secondary"):
                    if checar_duplo_clique(f"conta_{row['ID']}"):
                        novo_st = "Pendente" if pago else "Pago"
                        linha = int(idx) + 2
                        ws_contas.update_cell(linha, 7, novo_st)
                        ws_contas.update_cell(linha, 8, mes_atual)
                        if novo_st == "Pago":
                            novo_id = int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1) if not df_lanc.empty else 1
                            ws_lanc.append_row([novo_id, hoje.strftime("%Y-%m-%d"), mes_atual, "Despesa", row["Categoria"], f"Pgto: {row['Conta']}", float(row["Valor_Previsto"]), row["Responsavel"], "Conta Conjunta", "Realizado"], value_input_option="USER_ENTERED")
                        st.rerun()
                    else:
                        st.rerun()

# ==============================================================================
# PÁGINA 3: LANÇAR NOVO GASTO OU RECEITA
# ==============================================================================
elif st.session_state.pagina_atual == "Lançar":
    st.markdown('<div class="section-kicker">REGISTRO RÁPIDO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Novo Lançamento</div>', unsafe_allow_html=True)

    st.markdown('<div class="white-card">', unsafe_allow_html=True)
    with st.form("form_lanc_mobile", clear_on_submit=True):
        f_tipo = st.radio("Tipo de Movimentação", ["Despesa", "Receita"], horizontal=True)
        f_desc = st.text_input("O que foi?", placeholder="Ex: Mercado, Jantar, Uber, Salário...")
        c1, c2 = st.columns(2)
        f_valor = c1.number_input("Valor (R$)", min_value=0.01, step=10.0, format="%.2f")
        f_cat = c2.selectbox("Categoria", ["Alimentação", "Restaurante/Lazer", "Moradia", "Transporte", "Saúde", "Assinaturas", "Salário/Renda", "Outros"])
        c3, c4 = st.columns(2)
        opcoes_resp = ["Roberto", "Nathalia", "Ambos"]
        idx_resp_padrao = opcoes_resp.index(usuario_atual) if usuario_atual in opcoes_resp else 0
        f_resp = c3.selectbox("Quem fez o gasto?", opcoes_resp, index=idx_resp_padrao)
        f_pag = c4.selectbox("Forma de Pagamento", ["Conta Conjunta", "Cartão Crédito", "Pix", "Débito"])
        f_data = st.date_input("Data", value=hoje)

        if st.form_submit_button("☀️ Salvar Lançamento", type="primary"):
            if f_desc.strip():
                novo_id = int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1) if not df_lanc.empty else 1
                mes_lanc = f_data.strftime("%Y-%m")
                ws_lanc.append_row([
                    novo_id,
                    f_data.strftime("%Y-%m-%d"),
                    mes_lanc,
                    f_tipo,
                    f_cat,
                    f_desc.strip(),
                    round(float(f_valor), 2),
                    f_resp,
                    f_pag,
                    "Realizado"
                ], value_input_option="USER_ENTERED")
                st.session_state.mes_selecionado = mes_lanc
                st.success("Lançamento salvo com sucesso!")
                time.sleep(0.6)
                st.session_state.pagina_atual = "Início"
                st.rerun()
            else:
                st.warning("Escreva uma descrição antes de salvar.")
    st.markdown('</div>', unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 4: EXTRATO DETALHADO & GRÁFICOS
# ==============================================================================
elif st.session_state.pagina_atual == "Extrato":
    st.markdown('<div class="section-kicker">HISTÓRICO COMPLETO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Gastos Detalhados e Análise</div>', unsafe_allow_html=True)

    receitas_mes = float(df_l_filt[df_l_filt["Tipo"] == "Receita"]["Valor"].sum()) if not df_l_filt.empty else 0.0
    st.markdown(f"""
    <div class="white-card" style="display:flex; justify-content:space-around; text-align:center;">
        <div><span style="font-size:11px; color:#7A6E7D;">ENTRADAS</span><br><strong style="color:#10B981; font-size:17px;">R$ {receitas_mes:,.2f}</strong></div>
        <div><span style="font-size:11px; color:#7A6E7D;">SAÍDAS</span><br><strong style="color:#C2185B; font-size:17px;">R$ {despesas:,.2f}</strong></div>
    </div>
    """, unsafe_allow_html=True)

    if df_l_filt.empty:
        st.markdown('<div class="white-card">Nenhum lançamento encontrado para este período.</div>', unsafe_allow_html=True)
    else:
        gastos_cat = df_l_filt[df_l_filt["Tipo"] == "Despesa"].groupby("Categoria")["Valor"].sum()
        if not gastos_cat.empty:
            st.markdown('<div class="white-card"><strong>Distribuição de Saídas por Categoria</strong></div>', unsafe_allow_html=True)
            st.bar_chart(gastos_cat, color="#E91E63")

        for _, r_l in df_l_filt.sort_values(by="Data", ascending=False).iterrows():
            eh_rec = r_l["Tipo"] == "Receita"
            cor_v = "#10B981" if eh_rec else "#C2185B"
            sinal = "+" if eh_rec else "-"
            st.markdown(f"""
            <div class="white-card" style="padding:14px 18px; margin-bottom:10px;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <strong>{r_l['Descricao']}</strong> <span class="tag-pink">{r_l['Responsavel']}</span>
                        <div style="font-size:12px; color:#7A6E7D;">{r_l['Data']} • {r_l['Categoria']} • {r_l['Forma_Pagamento']}</div>
                    </div>
                    <div style="font-size:16px; font-weight:700; color:{cor_v};">{sinal} R$ {float(r_l['Valor']):,.2f}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 5: ORÇAMENTOS POR CATEGORIA, CARTÕES & METAS
# ==============================================================================
elif st.session_state.pagina_atual == "Metas":
    st.markdown('<div class="section-kicker">PLANEJAMENTO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Orçamentos, Cartões & Metas</div>', unsafe_allow_html=True)

    with st.expander("⚙️ Ajustar Limite de Orçamento por Categoria"):
        if not df_orc.empty:
            cats_o = df_orc["Categoria"].tolist()
            cat_sel_o = st.selectbox("Categoria", cats_o)
            idx_o = df_orc[df_orc["Categoria"] == cat_sel_o].index[0]
            val_atual_o = float(df_orc.loc[idx_o, "Orcamento_Mensal"])
            novo_val_o = st.number_input("Novo Orçamento Mensal (R$)", min_value=0.0, value=val_atual_o, step=100.0, format="%.2f")
            if st.button("Salvar Orçamento", type="primary"):
                ws_orc.update_cell(int(idx_o) + 2, 2, float(novo_val_o))
                st.success("Orçamento atualizado!")
                st.rerun()

    with st.expander("➕ Novo Cartão ou Meta de Reserva"):
        with st.form("form_nova_meta", clear_on_submit=True):
            nm_item = st.text_input("Nome", placeholder="Ex: Cartão Nubank, Reserva Viagem...")
            nm_tipo = st.selectbox("Tipo", ["Cartão de Crédito", "Meta de Reserva"])
            nm_lim = st.number_input("Limite ou Meta Total (R$)", min_value=1.0, step=100.0, format="%.2f")
            nm_atu = st.number_input("Valor Atual / Fatura (R$)", min_value=0.0, step=50.0, format="%.2f")
            nm_resp = st.selectbox("Responsável", ["Ambos", "Roberto", "Nathalia"])
            nm_obs = st.text_input("Observação", placeholder="Ex: Fecha dia 15")
            if st.form_submit_button("Cadastrar", type="primary"):
                if nm_item.strip():
                    ws_metas.append_row([nm_item.strip(), nm_tipo, float(nm_lim), float(nm_atu), nm_resp, nm_obs.strip()], value_input_option="USER_ENTERED")
                    st.rerun()

    if not df_orc.empty:
        st.markdown('<div class="section-kicker">ORÇAMENTOS POR CATEGORIA</div>', unsafe_allow_html=True)
        gastos_por_cat = df_l_filt[df_l_filt["Tipo"] == "Despesa"].groupby("Categoria")["Valor"].sum().to_dict() if not df_l_filt.empty else {}
        for _, r_orc in df_orc.iterrows():
            cat_nome = r_orc["Categoria"]
            lim_cat = float(r_orc["Orcamento_Mensal"])
            gasto_cat = float(gastos_por_cat.get(cat_nome, 0.0))
            livre_cat = lim_cat - gasto_cat
            pct_cat = min(gasto_cat / lim_cat, 1.0) if lim_cat > 0 else 0.0
            cor_livre = "#10B981" if livre_cat >= 0 else "#DC2626"
            st.markdown(f"""
            <div class="white-card" style="padding:14px 18px; margin-bottom:8px;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong>{cat_nome}</strong>
                    <span style="font-size:13px; font-weight:700; color:{cor_livre};">Livre: R$ {livre_cat:,.2f}</span>
                </div>
                <div style="font-size:12px; color:#7A6E7D;">Gasto R$ {gasto_cat:,.2f} de R$ {lim_cat:,.2f}</div>
            </div>
            """, unsafe_allow_html=True)
            st.progress(pct_cat)

    if not df_metas.empty:
        st.markdown('<div class="section-kicker">CARTÕES & METAS</div>', unsafe_allow_html=True)
        for idx_m, row in df_metas.iterrows():
            limite = float(row["Limite_ou_Meta"])
            atual = float(row["Valor_Atual"])
            pct = min(atual / limite, 1.0) if limite > 0 else 0.0
            st.markdown(f"""
            <div class="white-card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong style="font-size:16px;">{row['Item']}</strong>
                    <span class="tag-pink">{row['Responsavel']}</span>
                </div>
                <div style="font-size:14px; margin-top:6px;">
                    <strong style="color:#C2185B;">R$ {atual:,.2f}</strong> de R$ {limite:,.2f} ({pct*100:.0f}%)
                </div>
            </div>
            """, unsafe_allow_html=True)
            st.progress(pct)

# ==============================================================================
# BARRA DE NAVEGAÇÃO INFERIOR FIXA (SOMENTE ÍCONES)
# ==============================================================================
nav_cols = st.columns(5)
abas_nav = [
    ("Início", "🏠"),
    ("Contas", "📌"),
    ("Lançar", "➕"),
    ("Extrato", "📊"),
    ("Metas", "🎯")
]

with nav_cols[0]:
    st.markdown('<div id="bottom-nav-marker"></div>', unsafe_allow_html=True)

for col_n, (chave, icone) in zip(nav_cols, abas_nav):
    with col_n:
        ativo = (st.session_state.pagina_atual == chave)
        if st.button(icone, key=f"nav_{chave}", type="primary" if ativo else "secondary"):
            st.session_state.pagina_atual = chave
            st.rerun()
