import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime
import calendar
import time
import json
import base64
import os

# --- CONFIGURAÇÃO DA PÁGINA ---
st.set_page_config(
    page_title="Portal Finanças",
    page_icon="💛",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- CARREGAMENTO DO MONOGRAMA N|R ---
def obter_logo_data_uri():
    for nome_arq in ["logo_nr.png", "logo_nr.jpg", "logo_nr.jpeg"]:
        if os.path.exists(nome_arq):
            ext = "png" if nome_arq.endswith(".png") else "jpeg"
            with open(nome_arq, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            return f"data:image/{ext};base64,{b64}"

    svg_str = (
        '<svg width="200" height="200" viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="100" cy="100" r="96" fill="#FFFFFF" stroke="#B88928" stroke-width="3"/>'
        '<circle cx="100" cy="100" r="90" fill="none" stroke="#B88928" stroke-width="1.5"/>'
        '<path d="M100 38 C95 30, 86 33, 91 42 L100 52 L109 42 C114 33, 105 30, 100 38 Z" fill="none" stroke="#B88928" stroke-width="2.5"/>'
        '<text x="64" y="114" font-family="Georgia, serif" font-size="54" fill="#B88928" text-anchor="middle">N</text>'
        '<line x1="100" y1="64" x2="100" y2="124" stroke="#B88928" stroke-width="2.5"/>'
        '<text x="136" y="114" font-family="Georgia, serif" font-size="54" fill="#B88928" text-anchor="middle">R</text>'
        '<text x="100" y="146" font-family="Georgia, serif" font-size="13" letter-spacing="3" fill="#B88928" text-anchor="middle">20 • 11 • 2026</text>'
        '<path d="M58 158 Q80 166 95 164 M142 158 Q120 166 105 164" fill="none" stroke="#B88928" stroke-width="1.8"/>'
        '<circle cx="100" cy="166" r="2.5" fill="#B88928"/>'
        '</svg>'
    )
    b64_svg = base64.b64encode(svg_str.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64_svg}"

logo_uri = obter_logo_data_uri()

# --- ESTILO CLARO + ROSA + CARIMBO DE ALERTA + BARRA TRANSLÚCIDA ---
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Playfair+Display:wght@600;700&display=swap');

* {{ box-sizing: border-box; }}

.stApp {{
    background: linear-gradient(180deg, #F8F4F7 0%, #EFE7EE 100%);
    color: #1F1B24;
    font-family: 'Inter', sans-serif;
}}

[data-testid="stSidebar"],
[data-testid="collapsedControl"],
[data-testid="manage-app-button"],
.stAppDeployButton,
div[class*="viewerBadge"],
#MainMenu,
footer,
header {{
    display: none !important;
    visibility: hidden !important;
}}

.block-container {{
    padding-top: 1.1rem !important;
    padding-bottom: 8.5rem !important;
    padding-left: 1rem !important;
    padding-right: 1rem !important;
    max-width: 720px !important;
    margin: 0 auto !important;
}}

/* --- CABEÇALHO COM BOTÃO NATIVO DO MONOGRAMA --- */
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) {{
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    justify-content: space-between !important;
    align-items: center !important;
    width: 100% !important;
    margin-bottom: 12px !important;
    padding: 4px 2px !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:first-child {{
    flex: 1 1 auto !important;
    min-width: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:last-child {{
    flex: 0 0 64px !important;
    width: 64px !important;
    min-width: 64px !important;
    display: flex !important;
    justify-content: flex-end !important;
    align-items: center !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) div[data-testid="element-container"]:has(#header-row-marker) {{
    display: none !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) button {{
    width: 62px !important;
    min-width: 62px !important;
    max-width: 62px !important;
    height: 62px !important;
    min-height: 62px !important;
    border-radius: 50% !important;
    padding: 0 !important;
    border: 1.5px solid #C59B27 !important;
    box-shadow: 0 4px 12px rgba(180, 134, 43, 0.22) !important;
    background-color: #FFFFFF !important;
    background-image: url("{logo_uri}") !important;
    background-size: cover !important;
    background-position: center !important;
    background-repeat: no-repeat !important;
    cursor: pointer !important;
    transition: transform 0.15s ease !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) button:hover {{
    transform: scale(1.05) !important;
    border-color: #E91E63 !important;
}}

.top-date {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.1px;
    text-transform: uppercase;
    color: #9E6B84;
    margin-bottom: 2px;
}}
.top-greeting {{
    font-family: 'Playfair Display', serif;
    font-size: 27px;
    font-weight: 700;
    color: #1F1B24;
    line-height: 1.15;
}}

.section-kicker {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: #C2185B;
    margin-top: 8px;
    margin-bottom: 2px;
}}
.section-title {{
    font-size: 17px;
    font-weight: 700;
    color: #1F1B24;
    margin-bottom: 12px;
}}

/* --- CARIMBO DE ALERTA + SIRENES --- */
@keyframes sirenFlash {{
    0%, 100% {{ transform: scale(1) rotate(-8deg); opacity: 1; filter: drop-shadow(0 0 6px rgba(220, 38, 38, 0.8)); }}
    50% {{ transform: scale(1.22) rotate(8deg); opacity: 0.7; filter: drop-shadow(0 0 14px rgba(239, 68, 68, 1)); }}
}}
@keyframes stampSlam {{
    0% {{ transform: scale(1.25) rotate(-5deg); opacity: 0; }}
    70% {{ transform: scale(0.97) rotate(-2deg); opacity: 1; }}
    100% {{ transform: scale(1) rotate(-2.5deg); opacity: 1; }}
}}

.stamp-alert-wrapper {{
    display: flex;
    justify-content: center;
    align-items: center;
    margin: 6px 0 16px 0;
    width: 100%;
}}
.stamp-alert-box {{
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 10px 20px;
    border: 4px double #DC2626;
    border-radius: 14px;
    background: rgba(254, 226, 226, 0.92);
    box-shadow: 0 6px 20px rgba(220, 38, 38, 0.22), inset 0 0 0 2px rgba(220, 38, 38, 0.18);
    transform: rotate(-2.5deg);
    animation: stampSlam 0.45s cubic-bezier(0.22, 1, 0.36, 1) forwards;
    text-align: center;
    max-width: 96%;
}}
.stamp-main-row {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
}}
.siren-icon {{
    font-size: 24px;
    line-height: 1;
    display: inline-block;
    animation: sirenFlash 0.9s infinite ease-in-out;
}}
.stamp-text {{
    font-family: 'Inter', sans-serif;
    font-size: 20px;
    font-weight: 900;
    letter-spacing: 2px;
    text-transform: uppercase;
    color: #DC2626;
    text-shadow: 1px 1px 0px rgba(255, 255, 255, 0.8);
    line-height: 1.1;
}}
.stamp-sub {{
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: #991B1B;
    margin-top: 4px;
}}

.grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    width: 100%;
    margin-bottom: 12px;
}}

.hero-card {{
    border-radius: 22px;
    padding: 18px 12px;
    color: #FFFFFF;
    text-align: center;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    min-height: 112px;
    box-shadow: 0 10px 24px rgba(233, 30, 99, 0.20);
}}
.hero-dia {{ background: linear-gradient(135deg, #F06292 0%, #D81B60 100%); }}
.hero-mes {{ background: linear-gradient(135deg, #E91E63 0%, #AD1457 100%); }}
.hero-estourado {{ background: linear-gradient(135deg, #EF4444 0%, #B91C1C 100%) !important; box-shadow: 0 10px 24px rgba(220, 38, 38, 0.28) !important; }}
.hero-label {{
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.7px;
    text-transform: uppercase;
    opacity: 0.92;
}}
.hero-value {{
    font-size: 22px;
    font-weight: 700;
    margin: 6px 0 4px 0;
    line-height: 1.1;
}}
.hero-sub {{ font-size: 11px; opacity: 0.9; }}

@keyframes waveMove1 {{
    0% {{ transform: translateX(0); }}
    100% {{ transform: translateX(-50%); }}
}}
@keyframes waveMove2 {{
    0% {{ transform: translateX(-50%); }}
    100% {{ transform: translateX(0); }}
}}

.water-card {{
    position: relative;
    background-color: #FFFFFF;
    border-radius: 24px;
    height: 225px;
    padding: 16px 12px;
    box-shadow: 0 10px 26px rgba(194, 24, 91, 0.08);
    border: 1px solid rgba(233, 30, 99, 0.14);
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
}}
.water-header {{
    position: relative;
    z-index: 4;
    text-align: center;
    width: 100%;
}}
.water-title {{
    font-size: 14px;
    font-weight: 700;
    color: #1F1B24;
    display: block;
}}
.water-numbers {{
    font-size: 11px;
    color: #7A6E7D;
    display: block;
    margin-top: 3px;
}}
.water-numbers strong {{ font-size: 13px; color: #C2185B; }}
.water-footer {{
    position: relative;
    z-index: 4;
    text-align: center;
    font-size: 11px;
    font-weight: 700;
    color: #4A3B47;
    background: rgba(255, 255, 255, 0.88);
    backdrop-filter: blur(6px);
    padding: 5px 10px;
    border-radius: 999px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.05);
}}
.water-fill {{
    position: absolute;
    bottom: 0;
    left: 0;
    width: 100%;
    background: linear-gradient(180deg, rgba(244, 143, 177, 0.72) 0%, rgba(233, 30, 99, 0.88) 100%);
    transition: height 1s ease-in-out;
    z-index: 1;
}}
.water-fill-red {{
    background: linear-gradient(180deg, rgba(252, 165, 165, 0.80) 0%, rgba(220, 38, 38, 0.92) 100%) !important;
}}
.wave-svg-back {{
    position: absolute;
    top: -20px;
    left: 0;
    width: 200%;
    height: 22px;
    animation: waveMove2 7s linear infinite;
    opacity: 0.45;
    z-index: 1;
}}
.wave-svg-front {{
    position: absolute;
    top: -16px;
    left: 0;
    width: 200%;
    height: 18px;
    animation: waveMove1 4.5s linear infinite;
    z-index: 2;
}}

.white-card {{
    background-color: #FFFFFF;
    border-radius: 22px;
    padding: 16px 18px;
    box-shadow: 0 8px 24px rgba(194, 24, 91, 0.06);
    border: 1px solid rgba(233, 30, 99, 0.08);
    margin-bottom: 12px;
}}
.card-accent-pink {{ border-left: 5px solid #E91E63; }}
.card-accent-green {{ border-left: 5px solid #10B981; opacity: 0.85; }}
.card-accent-amber {{ border-left: 5px solid #F59E0B; }}

.tag-pink {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    background-color: #FCE4EC;
    color: #C2185B;
}}

.stProgress > div > div > div > div {{ background-color: #E91E63 !important; }}

div.stButton > button {{
    width: 100%;
    border-radius: 14px;
    font-weight: 600;
    border: 1px solid #F8BBD0;
    background-color: #FFFFFF;
    color: #C2185B;
}}
div.stButton > button:hover {{
    background-color: #FCE4EC;
    border-color: #E91E63;
}}
div.stButton > button[kind="primary"] {{
    background-color: #E91E63 !important;
    color: #FFFFFF !important;
    border: none !important;
}}

/* --- 4 FILTROS ALINHADOS NA MESMA LINHA --- */
div[data-testid="stHorizontalBlock"]:has(#top-filters-marker) {{
    display: grid !important;
    grid-template-columns: repeat(4, 1fr) !important;
    gap: 8px !important;
    width: 100% !important;
    align-items: end !important;
    margin-bottom: 10px !important;
}}
@media (max-width: 520px) {{
    div[data-testid="stHorizontalBlock"]:has(#top-filters-marker) {{
        grid-template-columns: repeat(2, 1fr) !important;
    }}
}}
div[data-testid="stHorizontalBlock"]:has(#top-filters-marker) > div {{
    width: 100% !important;
    min-width: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#top-filters-marker) div[data-testid="element-container"]:has(#top-filters-marker) {{
    display: none !important;
}}

/* --- BARRA INFERIOR TRANSLÚCIDA ACIMA DO RODAPÉ --- */
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) {{
    position: fixed !important;
    bottom: 56px !important;
    left: 50% !important;
    transform: translateX(-50%) !important;
    width: 92% !important;
    max-width: 360px !important;
    height: 58px !important;
    background: rgba(255, 255, 255, 0.65) !important;
    backdrop-filter: blur(18px) saturate(160%) !important;
    -webkit-backdrop-filter: blur(18px) saturate(160%) !important;
    border-radius: 999px !important;
    padding: 0 12px !important;
    box-shadow: 0 8px 28px rgba(31, 27, 36, 0.16) !important;
    border: 1px solid rgba(255, 255, 255, 0.75) !important;
    z-index: 9999 !important;
    display: grid !important;
    grid-template-columns: repeat(5, 1fr) !important;
    align-items: center !important;
    justify-items: center !important;
    gap: 0px !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) > div {{
    width: 100% !important;
    height: 58px !important;
    min-width: 0 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 !important;
    margin: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) > div > div[data-testid="stVerticalBlock"] {{
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    justify-content: center !important;
    width: 100% !important;
    height: 100% !important;
    gap: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) div[data-testid="element-container"] {{
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    margin: 0 !important;
    padding: 0 !important;
    width: auto !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) div[data-testid="element-container"]:has(#bottom-nav-marker) {{
    display: none !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) button {{
    border-radius: 50% !important;
    padding: 0 !important;
    width: 42px !important;
    min-width: 42px !important;
    max-width: 42px !important;
    height: 42px !important;
    min-height: 42px !important;
    border: none !important;
    box-shadow: none !important;
    background-color: transparent !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    margin: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) button[kind="primary"] {{
    background-color: rgba(233, 30, 99, 0.88) !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) button p {{
    font-size: 19px !important;
    line-height: 1 !important;
    margin: 0 !important;
    padding: 0 !important;
}}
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
        st.markdown(
            '<div class="white-card" style="text-align:center; padding: 28px 24px;">'
            f'<div style="display:flex; justify-content:center; margin-bottom: 10px;"><img src="{logo_uri}" style="width:96px; height:96px; border-radius:50%; object-fit:cover; border:1.5px solid #C59B27; box-shadow:0 4px 12px rgba(180,134,43,0.22);" /></div>'
            '<div style="font-family: \'Playfair Display\', serif; font-size: 26px; font-weight: 700; color: #1F1B24;">Portal Finanças</div>'
            '<div style="font-size: 13px; color: #7A6E7D; margin-top: 4px;">Acesso restrito</div>'
            '</div>',
            unsafe_allow_html=True
        )

        with st.form("form_login"):
            usuarios_validos = dict(st.secrets.get("usuarios", {"Roberto": "1234", "Nathalia": "1234"}))
            user_input = st.selectbox("Quem está acessando?", list(usuarios_validos.keys()))
            senha_input = st.text_input("Senha", type="password", placeholder="Digite sua senha")
            entrar = st.form_submit_button("Entrar", type="primary")

            if entrar:
                if str(usuarios_validos.get(user_input)) == str(senha_input):
                    st.session_state.usuario_logado = user_input
                    st.session_state.pagina_atual = "Início"
                    st.rerun()
                else:
                    st.error("Senha incorreta. Tente novamente.")
    st.stop()

# ==============================================================================
# PORTAL LOGADO & CONEXÃO COM CACHE
# ==============================================================================
if "pagina_atual" not in st.session_state:
    st.session_state.pagina_atual = "Início"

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

def aba_para_df(ws):
    valores = ws.get_all_values()
    if not valores or len(valores) < 2:
        return pd.DataFrame(columns=valores[0] if valores else [])
    cabecalho = [c.strip() if c.strip() else f"Col_{i}" for i, c in enumerate(valores[0])]
    return pd.DataFrame(valores[1:], columns=cabecalho)

@st.cache_data(ttl=60, show_spinner=False)
def carregar_todas_abas():
    sh = conectar_planilha()
    df_l = aba_para_df(sh.worksheet("Lancamentos"))
    df_c = aba_para_df(sh.worksheet("Contas_Fixas"))
    df_m = aba_para_df(sh.worksheet("Metas_Cartoes"))
    df_o = aba_para_df(sh.worksheet("Orcamentos"))
    return df_l, df_c, df_m, df_o

try:
    sheet = conectar_planilha()
    ws_lanc = sheet.worksheet("Lancamentos")
    ws_contas = sheet.worksheet("Contas_Fixas")
    ws_metas = sheet.worksheet("Metas_Cartoes")
    ws_orc = sheet.worksheet("Orcamentos")
    df_lanc, df_contas, df_metas, df_orc = carregar_todas_abas()
except Exception:
    st.warning("⚠️ O servidor do Google Sheets atingiu o limite temporário de consultas ou oscilou. Aguarde alguns segundos
