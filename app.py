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
import re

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
        '<svg width="200" height="200" viewBox="0 0 200 200" '
        'xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="100" cy="100" r="96" fill="#FFFFFF" '
        'stroke="#B88928" stroke-width="3"/>'
        '<circle cx="100" cy="100" r="90" fill="none" '
        'stroke="#B88928" stroke-width="1.5"/>'
        '<path d="M100 38 C95 30, 86 33, 91 42 L100 52 L109 42 '
        'C114 33, 105 30, 100 38 Z" fill="none" '
        'stroke="#B88928" stroke-width="2.5"/>'
        '<text x="64" y="114" font-family="Georgia, serif" '
        'font-size="54" fill="#B88928" text-anchor="middle">N</text>'
        '<line x1="100" y1="64" x2="100" y2="124" '
        'stroke="#B88928" stroke-width="2.5"/>'
        '<text x="136" y="114" font-family="Georgia, serif" '
        'font-size="54" fill="#B88928" text-anchor="middle">R</text>'
        '<text x="100" y="146" font-family="Georgia, serif" '
        'font-size="13" letter-spacing="3" fill="#B88928" '
        'text-anchor="middle">20 • 11 • 2026</text>'
        '<path d="M58 158 Q80 166 95 164 M142 158 Q120 166 105 164" '
        'fill="none" stroke="#B88928" stroke-width="1.8"/>'
        '<circle cx="100" cy="166" r="2.5" fill="#B88928"/>'
        '</svg>'
    )
    b64_svg = base64.b64encode(svg_str.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64_svg}"

# --- CENÁRIO DE FUNDO HOLAMBRA (MOINHO HOLANDÊS + CAMPOS DE TULIPAS) ---
def obter_fundo_holambra_uri():
    for nome_arq in ["fundo_holambra.jpg", "fundo_holambra.jpeg", "fundo_holambra.png"]:
        if os.path.exists(nome_arq):
            ext = "png" if nome_arq.endswith(".png") else "jpeg"
            with open(nome_arq, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            return f"data:image/{ext};base64,{b64}"

    svg_holambra = (
        '<svg width="1600" height="900" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice" '
        'xmlns="http://www.w3.org/2000/svg">'
        '<defs>'
        '<linearGradient id="skyGrad" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#1E3A5F"/>'
        '<stop offset="38%" stop-color="#4A7C9B"/>'
        '<stop offset="72%" stop-color="#F6C28B"/>'
        '<stop offset="100%" stop-color="#FDE68A"/>'
        '</linearGradient>'
        '<radialGradient id="sunGlow" cx="72%" cy="48%" r="42%">'
        '<stop offset="0%" stop-color="#FFFBEB" stop-opacity="0.95"/>'
        '<stop offset="45%" stop-color="#FCD34D" stop-opacity="0.45"/>'
        '<stop offset="100%" stop-color="#F59E0B" stop-opacity="0"/>'
        '</radialGradient>'
        '<linearGradient id="fieldBase" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#3F6212"/>'
        '<stop offset="100%" stop-color="#1A2E05"/>'
        '</linearGradient>'
        '</defs>'
        '<rect width="1600" height="900" fill="url(#skyGrad)"/>'
        '<rect width="1600" height="900" fill="url(#sunGlow)"/>'
        '<path d="M0,540 Q380,485 820,530 T1600,510 L1600,900 L0,900 Z" fill="#4D7C0F" opacity="0.65"/>'
        '<path d="M0,565 Q480,520 980,560 T1600,540 L1600,900 L0,900 Z" fill="url(#fieldBase)"/>'
        '<polygon points="0,630 1600,585 1600,625 0,685" fill="#E11D48" opacity="0.82"/>'
        '<polygon points="0,685 1600,625 1600,665 0,745" fill="#F59E0B" opacity="0.86"/>'
        '<polygon points="0,745 1600,665 1600,715 0,815" fill="#EC4899" opacity="0.82"/>'
        '<polygon points="0,815 1600,715 1600,780 0,900" fill="#7C3AED" opacity="0.78"/>'
        '<polygon points="180,900 1600,780 1600,900" fill="#DC2626" opacity="0.85"/>'
        '<g transform="translate(1150, 275)">'
        '<polygon points="75,90 125,90 148,275 52,275" fill="#292524"/>'
        '<polygon points="82,95 118,95 136,270 64,270" fill="#44403C"/>'
        '<path d="M72,92 Q100,58 128,92 Z" fill="#1C1917"/>'
        '<rect x="42" y="168" width="116" height="8" rx="3" fill="#D6D3D1"/>'
        '<rect x="88" y="218" width="24" height="57" rx="3" fill="#78350F"/>'
        '<rect x="92" y="122" width="16" height="22" rx="2" fill="#FDE68A"/>'
        '<g transform="translate(100, 96) rotate(-28)">'
        '<rect x="-4" y="-155" width="8" height="310" fill="#1C1917"/>'
        '<rect x="-155" y="-4" width="310" height="8" fill="#1C1917"/>'
        '<rect x="4" y="-148" width="24" height="115" fill="none" stroke="#FEF3C7" stroke-width="2" opacity="0.85"/>'
        '<rect x="-28" y="33" width="24" height="115" fill="none" stroke="#FEF3C7" stroke-width="2" opacity="0.85"/>'
        '<rect x="33" y="4" width="115" height="24" fill="none" stroke="#FEF3C7" stroke-width="2" opacity="0.85"/>'
        '<rect x="-148" y="-28" width="115" height="24" fill="none" stroke="#FEF3C7" stroke-width="2" opacity="0.85"/>'
        '</g>'
        '<circle cx="100" cy="96" r="9" fill="#B88928"/>'
        '</g>'
        '<g transform="translate(110, 740)">'
        '<path d="M25,160 Q22,95 28,45" stroke="#15803D" stroke-width="6" fill="none"/>'
        '<path d="M26,115 Q-5,95 4,68 Q22,82 26,115 Z" fill="#16A34A"/>'
        '<path d="M12,48 C12,18 44,18 44,48 C44,62 12,62 12,48 Z" fill="#E11D48"/>'
        '<polygon points="12,35 20,20 28,34 36,20 44,35" fill="#FB7185"/>'
        '</g>'
        '<g transform="translate(185, 765)">'
        '<path d="M22,135 Q25,85 20,40" stroke="#15803D" stroke-width="5" fill="none"/>'
        '<path d="M22,95 Q48,78 40,55 Q24,68 22,95 Z" fill="#22C55E"/>'
        '<path d="M8,42 C8,16 36,16 36,42 C36,54 8,54 8,42 Z" fill="#F59E0B"/>'
        '<polygon points="8,30 15,17 22,29 29,17 36,30" fill="#FDE047"/>'
        '</g>'
        '<g transform="translate(55, 780)">'
        '<path d="M20,120 Q18,78 22,36" stroke="#166534" stroke-width="5" fill="none"/>'
        '<path d="M7,38 C7,14 35,14 35,38 C35,50 7,50 7,38 Z" fill="#EC4899"/>'
        '</g>'
        '</svg>'
    )
    b64_hol = base64.b64encode(svg_holambra.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64_hol}"

logo_uri = obter_logo_data_uri()
holambra_uri = obter_fundo_holambra_uri()

# --- ESTADOS INICIAIS ---
if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None
if "modo_privacidade" not in st.session_state:
    st.session_state.modo_privacidade = False

def fmt_brl(valor):
    if st.session_state.modo_privacidade:
        return "R$ •••••"
    return f"R$ {float(valor):,.2f}"

# --- FUNÇÃO AUXILIAR PARA AVANÇAR/RECUAR MESES ---
def avancar_mes_data(data_base, meses_add):
    total_meses = data_base.year * 12 + (data_base.month - 1) + meses_add
    ano = total_meses // 12
    mes = total_meses % 12 + 1
    ultimo_dia = calendar.monthrange(ano, mes)[1]
    dia = min(data_base.day, ultimo_dia)
    return data_base.replace(year=ano, month=mes, day=dia)

def obter_mes_anterior_str(ano_str, mes_num_str):
    dt_ref = datetime(int(ano_str), int(mes_num_str), 1)
    dt_ant = avancar_mes_data(dt_ref, -1)
    return dt_ant.strftime("%Y-%m")

def icone_categoria(categoria, tipo):
    if str(tipo).strip() == "Receita":
        return "💰"
    mapa = {
        "Alimentação": "🛒",
        "Restaurante/Lazer": "🍽️",
        "Moradia": "🏠",
        "Transporte": "🚗",
        "Saúde": "💊",
        "Assinaturas": "📱",
        "Salário/Renda": "💰",
        "Outros": "💳"
    }
    return mapa.get(str(categoria).strip(), "💸")

def formatar_cabecalho_dia_extrato(data_str):
    dias_sem = ["SEGUNDA-FEIRA", "TERÇA-FEIRA", "QUARTA-FEIRA", "QUINTA-FEIRA", "SEXTA-FEIRA", "SÁBADO", "DOMINGO"]
    try:
        dt = datetime.strptime(str(data_str).strip()[:10], "%Y-%m-%d")
        return f"{dias_sem[dt.weekday()]}, {dt.strftime('%d/%m/%Y')}"
    except Exception:
        return str(data_str)

# --- DEFINIÇÃO DA PALETA DE CORES POR USUÁRIO ---
def obter_tema_usuario(usuario):
    if usuario == "Roberto":
        return {
            "bg_grad": "linear-gradient(180deg, #F4F6F9 0%, #E2E8F0 100%)",
            "kicker": "#0b3b60",
            "date_color": "#475569",
            "hero_dia": "linear-gradient(135deg, #164e80 0%, #0b3b60 100%)",
            "hero_mes": "linear-gradient(135deg, #0b3b60 0%, #071d36 100%)",
            "hero_shadow": "rgba(7, 29, 54, 0.24)",
            "water_border": "rgba(11, 59, 96, 0.18)",
            "water_shadow": "rgba(7, 29, 54, 0.08)",
            "water_grad": "linear-gradient(180deg, rgba(59, 130, 246, 0.65) 0%, rgba(11, 59, 96, 0.90) 100%)",
            "wave_color": "#60A5FA",
            "primaria": "#0b3b60",
            "escura": "#071d36",
            "tag_bg": "#E0E7FF",
            "tag_text": "#0b3b60",
            "btn_border": "#CBD5E1",
            "btn_hover_bg": "#E2E8F0",
            "nav_active": "rgba(11, 59, 96, 0.92)"
        }
    elif usuario == "Nathalia":
        return {
            "bg_grad": "linear-gradient(180deg, #F6F4FA 0%, #EDE9FE 100%)",
            "kicker": "#7C3AED",
            "date_color": "#7E6B9E",
            "hero_dia": "linear-gradient(135deg, #A78BFA 0%, #7C3AED 100%)",
            "hero_mes": "linear-gradient(135deg, #8B5CF6 0%, #5B21B6 100%)",
            "hero_shadow": "rgba(124, 58, 237, 0.22)",
            "water_border": "rgba(139, 92, 246, 0.18)",
            "water_shadow": "rgba(109, 40, 217, 0.08)",
            "water_grad": "linear-gradient(180deg, rgba(196, 181, 253, 0.78) 0%, rgba(124, 58, 237, 0.90) 100%)",
            "wave_color": "#C4B5FD",
            "primaria": "#7C3AED",
            "escura": "#5B21B6",
            "tag_bg": "#EDE9FE",
            "tag_text": "#6D28D9",
            "btn_border": "#DDD6FE",
            "btn_hover_bg": "#EDE9FE",
            "nav_active": "rgba(124, 58, 237, 0.90)"
        }
    else:
        return {
            "bg_grad": "linear-gradient(180deg, #F8F7F4 0%, #EFECE6 100%)",
            "kicker": "#9A7420",
            "date_color": "#78716C",
            "hero_dia": "linear-gradient(135deg, #C59B27 0%, #9A7420 100%)",
            "hero_mes": "linear-gradient(135deg, #9A7420 0%, #715314 100%)",
            "hero_shadow": "rgba(154, 116, 32, 0.22)",
            "water_border": "rgba(184, 137, 40, 0.18)",
            "water_shadow": "rgba(154, 116, 32, 0.08)",
            "water_grad": "linear-gradient(180deg, rgba(212, 175, 55, 0.72) 0%, rgba(154, 116, 32, 0.88) 100%)",
            "wave_color": "#E5C158",
            "primaria": "#9A7420",
            "escura": "#715314",
            "tag_bg": "#FEF3C7",
            "tag_text": "#92400E",
            "btn_border": "#E5D5B0",
            "btn_hover_bg": "#FEF3C7",
            "nav_active": "rgba(154, 116, 32, 0.90)"
        }

tema = obter_tema_usuario(st.session_state.usuario_logado)

# ==============================================================================
# TELA DE LOGIN (PADRÃO PORTAL ESTRUTURADOS + CENÁRIO HOLAMBRA)
# ==============================================================================
if st.session_state.usuario_logado is None:
    st.markdown(f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Playfair+Display:wght@600;700&display=swap');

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

    .stApp {{
        background-image:
            linear-gradient(180deg, rgba(15, 23, 42, 0.35) 0%, rgba(15, 23, 42, 0.58) 100%),
            url("{holambra_uri}") !important;
        background-size: cover !important;
        background-position: center center !important;
        background-repeat: no-repeat !important;
        background-attachment: fixed !important;
        font-family: 'Inter', sans-serif;
    }}

    .block-container {{
        padding-top: 6vh !important;
        padding-bottom: 2rem !important;
        max-width: 440px !important;
        margin: 0 auto !important;
    }}

    div[data-testid="stForm"] {{
        background: rgba(255, 255, 255, 0.86) !important;
        backdrop-filter: blur(20px) saturate(160%) !important;
        -webkit-backdrop-filter: blur(20px) saturate(160%) !important;
        border-radius: 26px !important;
        padding: 28px 24px 24px 24px !important;
        border: 1px solid rgba(255, 255, 255, 0.85) !important;
        box-shadow: 0 22px 50px rgba(15, 23, 42, 0.38) !important;
    }}

    div[data-testid="stForm"] label p {{
        color: #1E293B !important;
        font-weight: 600 !important;
        font-size: 13px !important;
    }}

    div[data-testid="stForm"] button[kind="primaryFormSubmit"],
    div[data-testid="stForm"] button {{
        width: 100% !important;
        border-radius: 14px !important;
        background: linear-gradient(135deg, #0b3b60 0%, #071d36 100%) !important;
        color: #FFFFFF !important;
        font-weight: 700 !important;
        font-size: 15px !important;
        height: 46px !important;
        border: none !important;
        box-shadow: 0 8px 20px rgba(7, 29, 54, 0.30) !important;
        margin-top: 6px !important;
    }}
    </style>
    """, unsafe_allow_html=True)

    with st.form("form_login"):
        html_cabecalho_login = (
            '<div style="text-align:center; margin-bottom: 18px;">'
            '<div style="display:flex; justify-content:center; margin-bottom: 12px;">'
            f'<img src="{logo_uri}" style="width:94px; height:94px; border-radius:50%; '
            'object-fit:cover; border:2px solid #C59B27; '
            'box-shadow:0 8px 22px rgba(180,134,43,0.32);" /></div>'
            '<div style="font-size: 10px; font-weight: 800; letter-spacing: 2px; '
            'text-transform: uppercase; color: #9A7420; margin-bottom: 4px;">'
            'ACESSO RESTRITO • N & R</div>'
            '<div style="font-family: \'Playfair Display\', serif; font-size: 28px; '
            'font-weight: 700; color: #0F172A; line-height: 1.15;">Portal Finanças</div>'
            '<div style="font-size: 12.5px; color: #475569; margin-top: 4px;">'
            'Gestão Patrimonial & Orçamento do Casal</div>'
            '</div>'
        )
        st.markdown(html_cabecalho_login, unsafe_allow_html=True)

        usuarios_validos = dict(
            st.secrets.get("usuarios", {"Roberto": "1234", "Nathalia": "1234"})
        )
        user_input = st.selectbox("Usuário", list(usuarios_validos.keys()))
        senha_input = st.text_input("Senha de acesso", type="password", placeholder="••••••••")
        entrar = st.form_submit_button("Entrar no Portal", type="primary")

        if entrar:
            if str(usuarios_validos.get(user_input)) == str(senha_input):
                st.session_state.usuario_logado = user_input
                st.session_state.pagina_atual = "Início"
                st.rerun()
            else:
                st.error("Senha incorreta. Tente novamente.")
    st.stop()

# ==============================================================================
# CSS DO PORTAL LOGADO (DINÂMICO CONFORME O USUÁRIO)
# ==============================================================================
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Playfair+Display:wght@600;700&display=swap');

* {{ box-sizing: border-box; }}

.stApp {{
    background: {tema["bg_grad"]};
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

/* --- CABEÇALHO COM PRIVACIDADE + MONOGRAMA N|R --- */
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) {{
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    justify-content: space-between !important;
    align-items: center !important;
    width: 100% !important;
    margin-bottom: 12px !important;
    padding: 4px 2px !important;
    gap: 8px !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(1) {{
    flex: 1 1 auto !important;
    min-width: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(2) {{
    flex: 0 0 44px !important;
    width: 44px !important;
    min-width: 44px !important;
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(3) {{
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
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(2) button {{
    width: 42px !important;
    min-width: 42px !important;
    max-width: 42px !important;
    height: 42px !important;
    min-height: 42px !important;
    border-radius: 50% !important;
    padding: 0 !important;
    background: rgba(255, 255, 255, 0.85) !important;
    border: 1px solid {tema["btn_border"]} !important;
    box-shadow: 0 4px 10px rgba(15, 23, 42, 0.06) !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(3) button {{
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
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(3) button:hover {{
    transform: scale(1.05) !important;
    border-color: {tema["primaria"]} !important;
}}

.top-date {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.1px;
    text-transform: uppercase;
    color: {tema["date_color"]};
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
    color: {tema["kicker"]};
    margin-top: 8px;
    margin-bottom: 2px;
}}
.section-title {{
    font-size: 17px;
    font-weight: 700;
    color: #1F1B24;
    margin-bottom: 12px;
}}

/* --- ESTILO EXTRATO BANCÁRIO --- */
.bank-day-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 10px 6px 6px 6px;
    margin-top: 6px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.6px;
    color: #64748B;
    text-transform: uppercase;
}}
.bank-ledger-card {{
    background-color: rgba(255, 255, 255, 0.97);
    border-radius: 20px;
    padding: 4px 16px;
    box-shadow: 0 8px 24px {tema["water_shadow"]};
    border: 1px solid {tema["water_border"]};
    margin-bottom: 10px;
}}
.bank-tx-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 13px 0;
    border-bottom: 1px solid #F1F5F9;
    gap: 10px;
}}
.bank-tx-row:last-child {{
    border-bottom: none;
}}
.bank-tx-icon {{
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background-color: {tema["tag_bg"]};
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 17px;
    flex-shrink: 0;
}}
.bank-tx-info {{
    flex: 1 1 auto;
    min-width: 0;
}}
.bank-tx-title {{
    font-size: 14px;
    font-weight: 700;
    color: #1E293B;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.bank-tx-sub {{
    font-size: 11.5px;
    color: #64748B;
    margin-top: 2px;
}}
.bank-tx-amount {{
    font-size: 14.5px;
    font-weight: 800;
    white-space: nowrap;
    text-align: right;
}}

/* --- CARIMBO DE ALERTA + SIRENES --- */
@keyframes sirenFlash {{
    0%, 100% {{ transform: scale(1) rotate(-8deg); opacity: 1; }}
    50% {{ transform: scale(1.22) rotate(8deg); opacity: 0.7; }}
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
    box-shadow: 0 6px 20px rgba(220, 38, 38, 0.22);
    transform: rotate(-2.5deg);
    animation: stampSlam 0.45s ease-out forwards;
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
    box-shadow: 0 10px 24px {tema["hero_shadow"]};
}}
.hero-dia {{ background: {tema["hero_dia"]}; }}
.hero-mes {{ background: {tema["hero_mes"]}; }}
.hero-estourado {{
    background: linear-gradient(135deg, #EF4444 0%, #B91C1C 100%) !important;
    box-shadow: 0 10px 24px rgba(220, 38, 38, 0.28) !important;
}}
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
    box-shadow: 0 10px 26px {tema["water_shadow"]};
    border: 1px solid {tema["water_border"]};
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
.water-numbers strong {{ font-size: 13px; color: {tema["primaria"]}; }}
.water-footer {{
    position: relative;
    z-index: 4;
    text-align: center;
    font-size: 11px;
    font-weight: 700;
    color: #374151;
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
    background: {tema["water_grad"]};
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
    background-color: rgba(255, 255, 255, 0.96);
    border-radius: 22px;
    padding: 16px 18px;
    box-shadow: 0 8px 24px {tema["water_shadow"]};
    border: 1px solid {tema["water_border"]};
    margin-bottom: 12px;
}}
.card-accent-theme {{ border-left: 5px solid {tema["primaria"]}; }}
.card-accent-green {{ border-left: 5px solid #10B981; opacity: 0.85; }}
.card-accent-amber {{ border-left: 5px solid #F59E0B; }}

.tag-theme {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 600;
    background-color: {tema["tag_bg"]};
    color: {tema["tag_text"]};
}}

.stProgress > div > div > div > div {{ background-color: {tema["primaria"]} !important; }}

div.stButton > button {{
    width: 100%;
    border-radius: 14px;
    font-weight: 600;
    border: 1px solid {tema["btn_border"]};
    background-color: #FFFFFF;
    color: {tema["primaria"]};
}}
div.stButton > button:hover {{
    background-color: {tema["btn_hover_bg"]};
    border-color: {tema["primaria"]};
}}
div.stButton > button[kind="primary"] {{
    background-color: {tema["primaria"]} !important;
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
    background: rgba(255, 255, 255, 0.72) !important;
    backdrop-filter: blur(18px) saturate(160%) !important;
    -webkit-backdrop-filter: blur(18px) saturate(160%) !important;
    border-radius: 999px !important;
    padding: 0 12px !important;
    box-shadow: 0 8px 28px rgba(15, 23, 42, 0.16) !important;
    border: 1px solid rgba(255, 255, 255, 0.8) !important;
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
    height: 58px !important;
    margin: 0 !important;
    padding: 0 !important;
    gap: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) > div:first-child div[data-testid="stVerticalBlock"] > div:first-child {{
    display: none !important;
}}
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) div[data-testid="element-container"],
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) div[data-testid="stElementContainer"],
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) div.stButton {{
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: auto !important;
    height: 58px !important;
    margin: 0 !important;
    padding: 0 !important;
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
    background-color: {tema["nav_active"]} !important;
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
    msg_erro_api = (
        "⚠️ O servidor do Google Sheets atingiu o limite temporário "
        "de consultas ou oscilou. Aguarde alguns segundos e clique abaixo."
    )
    st.warning(msg_erro_api)
    if st.button("🔄 Tentar novamente", type="primary"):
        st.cache_data.clear()
        st.cache_resource.clear()
        st.rerun()
    st.stop()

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

# --- FUNÇÃO DE INTEGRAÇÃO AUTOMÁTICA COM CARTÕES DE CRÉDITO ---
def atualizar_fatura_cartao(df_m, ws_m, responsavel, delta_valor):
    if df_m.empty or "Tipo" not in df_m.columns:
        return
    cartoes = df_m[df_m["Tipo"].astype(str).str.strip() == "Cartão de Crédito"]
    if cartoes.empty:
        return
    alvo_idx = None
    for idx_m, r_m in cartoes.iterrows():
        if str(r_m["Responsavel"]).strip() == str(responsavel).strip():
            alvo_idx = idx_m
            break
    if alvo_idx is None:
        for idx_m, r_m in cartoes.iterrows():
            if str(r_m["Responsavel"]).strip() == "Ambos":
                alvo_idx = idx_m
                break
    if alvo_idx is None:
        alvo_idx = cartoes.index[0]

    val_atual = float(df_m.loc[alvo_idx, "Valor_Atual"])
    novo_val = max(round(val_atual + float(delta_valor), 2), 0.0)
    ws_m.update_cell(int(alvo_idx) + 2, 4, novo_val)

# --- AUTO-SUGESTÃO INTELIGENTE BASEADA NO HISTÓRICO ---
def sugerir_categoria_pagamento(descricao_digitada, df_historico):
    if not descricao_digitada or len(descricao_digitada.strip()) < 3 or df_historico.empty:
        return None, None
    termo = descricao_digitada.strip().lower()
    correspondencias = df_historico[
        df_historico["Descricao"].astype(str).str.lower().str.contains(re.escape(termo), na=False)
    ]
    if correspondencias.empty:
        return None, None
    cat_sug = correspondencias["Categoria"].mode().iloc[0]
    pag_sug = correspondencias["Forma_Pagamento"].mode().iloc[0]
    return str(cat_sug).strip(), str(pag_sug).strip()

hoje = datetime.now()
mes_atual = hoje.strftime("%Y-%m")
ano_atual_str = hoje.strftime("%Y")
mes_num_atual_str = hoje.strftime("%m")

dias_semana = [
    "SEGUNDA-FEIRA", "TERÇA-FEIRA", "QUARTA-FEIRA",
    "QUINTA-FEIRA", "SEXTA-FEIRA", "SÁBADO", "DOMINGO"
]
meses_pt = [
    "JANEIRO", "FEVEREIRO", "MARÇO", "ABRIL", "MAIO", "JUNHO",
    "JULHO", "AGOSTO", "SETEMBRO", "OUTUBRO", "NOVEMBRO", "DEZEMBRO"
]
data_extenso = f"{dias_semana[hoje.weekday()]}, {hoje.day} DE {meses_pt[hoje.month - 1]}"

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
        if str(row["Mes_Atualizado"]).strip() != mes_atual:
            ws_contas.update_cell(idx + 2, 7, "Pendente")
            ws_contas.update_cell(idx + 2, 8, mes_atual)
            precisa_reset = True
    if precisa_reset:
        st.cache_data.clear()
        st.rerun()

# --- CABEÇALHO COM PRIVACIDADE + BOTÃO NATIVO NO MONOGRAMA ---
h_col1, h_col_priv, h_col2 = st.columns([4.4, 0.6, 1])
with h_col1:
    st.markdown('<span id="header-row-marker"></span>', unsafe_allow_html=True)
    html_topo = (
        f'<div><div class="top-date">{data_extenso}</div>'
        f'<div class="top-greeting">Olá, {usuario_atual}</div></div>'
    )
    st.markdown(html_topo, unsafe_allow_html=True)
with h_col_priv:
    icone_priv = "🙈" if st.session_state.modo_privacidade else "👁️"
    if st.button(icone_priv, key="btn_privacidade", help="Ocultar ou exibir valores"):
        st.session_state.modo_privacidade = not st.session_state.modo_privacidade
        st.rerun()
with h_col2:
    if st.button("", key="btn_logo_home", help="Voltar para a Tela Inicial"):
        st.session_state.pagina_atual = "Início"
        st.rerun()

# --- 4 FILTROS: DIA, MÊS, ANO, USUÁRIO ---
f_dia_col, f_mes_col, f_ano_col, f_user_col = st.columns(4)

with f_dia_col:
    st.markdown('<span id="top-filters-marker"></span>', unsafe_allow_html=True)
    opcoes_dias = ["Todos"] + [f"{d:02d}" for d in range(1, 32)]
    filtro_dia = st.selectbox("Dia", opcoes_dias, index=0)

with f_mes_col:
    opcoes_meses = [f"{m:02d}" for m in range(1, 13)]
    mes_padrao = st.session_state.get("mes_num_sel", mes_num_atual_str)
    idx_mes = opcoes_meses.index(mes_padrao) if mes_padrao in opcoes_meses else 0
    filtro_mes_num = st.selectbox("Mês", opcoes_meses, index=idx_mes)

with f_ano_col:
    anos_planilha = (
        df_lanc["Mes_Referencia"].astype(str).str[:4].tolist()
        if not df_lanc.empty and "Mes_Referencia" in df_lanc.columns
        else []
    )
    opcoes_anos = sorted(
        list(set([a for a in anos_planilha if a.isdigit()] + [ano_atual_str, str(hoje.year + 1)]))
    )
    ano_padrao = st.session_state.get("ano_sel", ano_atual_str)
    idx_ano = opcoes_anos.index(ano_padrao) if ano_padrao in opcoes_anos else 0
    filtro_ano = st.selectbox("Ano", opcoes_anos, index=idx_ano)

with f_user_col:
    filtro_resp = st.selectbox("Usuário", ["Todos", "Nathalia", "Roberto"], index=0)

filtro_mes = f"{filtro_ano}-{filtro_mes_num}"

# --- CÁLCULOS DO MÊS E DO DIA ---
df_l_mes = (
    df_lanc[df_lanc["Mes_Referencia"].astype(str).str.strip() == filtro_mes].copy()
    if not df_lanc.empty
    else pd.DataFrame()
)
if not df_l_mes.empty and filtro_resp != "Todos":
    df_l_mes = df_l_mes[df_l_mes["Responsavel"].astype(str).str.strip() == filtro_resp]

despesas_mes = (
    float(df_l_mes[df_l_mes["Tipo"].astype(str).str.strip() == "Despesa"]["Valor"].sum())
    if not df_l_mes.empty
    else 0.0
)

dia_ref_str = filtro_dia if filtro_dia != "Todos" else f"{hoje.day:02d}"
df_l_dia = (
    df_l_mes[df_l_mes["Data"].astype(str).str.strip().str.endswith(f"-{dia_ref_str}")].copy()
    if not df_l_mes.empty
    else pd.DataFrame()
)
despesas_dia = (
    float(df_l_dia[df_l_dia["Tipo"].astype(str).str.strip() == "Despesa"]["Valor"].sum())
    if not df_l_dia.empty
    else 0.0
)

df_l_filt = df_l_dia if filtro_dia != "Todos" else df_l_mes

df_c_filt = df_contas.copy()
if not df_c_filt.empty and filtro_dia != "Todos":
    df_c_filt = df_c_filt[
        pd.to_numeric(df_c_filt["Dia_Vencimento"], errors="coerce").fillna(0).astype(int) == int(filtro_dia)
    ]
if not df_c_filt.empty and filtro_resp != "Todos":
    df_c_filt = df_c_filt[df_c_filt["Responsavel"].astype(str).str.strip() == filtro_resp]

df_o_filt = df_orc.copy()
if not df_o_filt.empty and filtro_resp != "Todos":
    df_o_filt = df_o_filt[
        df_o_filt["Responsavel"].astype(str).str.strip().isin([filtro_resp, "Ambos"])
    ]

orcamento_total = float(df_o_filt["Orcamento_Mensal"].sum()) if not df_o_filt.empty else 0.0
liberado_mes = orcamento_total - despesas_mes

dias_no_mes = calendar.monthrange(int(filtro_ano), int(filtro_mes_num))[1]
if filtro_mes == mes_atual:
    dias_restantes = max(dias_no_mes - int(dia_ref_str) + 1, 1)
else:
    dias_restantes = dias_no_mes

saldo_antes_do_dia = orcamento_total - (despesas_mes - despesas_dia)
cota_diaria_total = max(saldo_antes_do_dia / dias_restantes, 0.0)
liberado_dia = cota_diaria_total - despesas_dia

pct_real_mes = (despesas_mes / orcamento_total) * 100 if orcamento_total > 0 else 0.0
pct_visual_mes = min(max(pct_real_mes, 10.0), 100.0) if despesas_mes > 0 else 0.0

pct_real_dia = (
    (despesas_dia / cota_diaria_total) * 100
    if cota_diaria_total > 0
    else (100.0 if despesas_dia > 0 else 0.0)
)
pct_visual_dia = min(max(pct_real_dia, 10.0), 100.0) if despesas_dia > 0 else 0.0

estourou_dia = (orcamento_total > 0) and (despesas_dia > cota_diaria_total)
estourou_mes = (orcamento_total > 0) and (despesas_mes > orcamento_total)

# ==============================================================================
# PÁGINA 1: INÍCIO
# ==============================================================================
if st.session_state.pagina_atual == "Início":
    lbl_dia_titulo = (
        f"DIA {dia_ref_str}/{filtro_mes_num}"
        if filtro_dia != "Todos"
        else f"HOJE ({dia_ref_str}/{filtro_mes_num})"
    )

    carimbo_html = ""
    if estourou_dia or estourou_mes:
        if estourou_dia and estourou_mes:
            motivo_estouro = "Cota diária e orçamento mensal excedidos"
        elif estourou_dia:
            motivo_estouro = f"Cota diária excedida em {fmt_brl(abs(liberado_dia))}"
        else:
            motivo_estouro = f"Orçamento mensal excedido em {fmt_brl(abs(liberado_mes))}"

        carimbo_html = (
            '<div class="stamp-alert-wrapper">'
            '<div class="stamp-alert-box">'
            '<div class="stamp-main-row">'
            '<span class="siren-icon">🚨</span>'
            '<span class="stamp-text">LIMITE ATINGIDO</span>'
            '<span class="siren-icon">🚨</span>'
            '</div>'
            f'<div class="stamp-sub">{motivo_estouro}</div>'
            '</div>'
            '</div>'
        )

    cor_onda_dia = "#FCA5A5" if estourou_dia else tema["wave_color"]
    cor_onda_mes = "#FCA5A5" if estourou_mes else tema["wave_color"]

    onda_svg_dia = (
        '<svg viewBox="0 0 1200 120" preserveAspectRatio="none" '
        'style="width:100%; height:100%; display:block;">'
        '<path d="M0,40 C150,90 350,0 600,40 C850,80 1050,10 1200,40 '
        f'L1200,120 L0,120 Z" fill="{cor_onda_dia}"></path></svg>'
    )
    onda_svg_mes = (
        '<svg viewBox="0 0 1200 120" preserveAspectRatio="none" '
        'style="width:100%; height:100%; display:block;">'
        '<path d="M0,40 C150,90 350,0 600,40 C850,80 1050,10 1200,40 '
        f'L1200,120 L0,120 Z" fill="{cor_onda_mes}"></path></svg>'
    )

    cls_hero_dia = "hero-card hero-dia hero-estourado" if estourou_dia else "hero-card hero-dia"
    cls_hero_mes = "hero-card hero-mes hero-estourado" if estourou_mes else "hero-card hero-mes"
    cls_fill_dia = "water-fill water-fill-red" if estourou_dia else "water-fill"
    cls_fill_mes = "water-fill water-fill-red" if estourou_mes else "water-fill"

    html_inicio = (
        f'{carimbo_html}'
        '<div class="grid-2">'
        f'<div class="{cls_hero_dia}">'
        f'<div class="hero-label">LIBERADO NO DIA ({lbl_dia_titulo})</div>'
        f'<div class="hero-value">{fmt_brl(liberado_dia)}</div>'
        f'<div class="hero-sub">Cota do dia: {fmt_brl(cota_diaria_total)}</div>'
        '</div>'
        f'<div class="{cls_hero_mes}">'
        f'<div class="hero-label">LIBERADO NO MÊS ({filtro_mes_num}/{filtro_ano})</div>'
        f'<div class="hero-value">{fmt_brl(liberado_mes)}</div>'
        f'<div class="hero-sub">Orçamento mês: {fmt_brl(orcamento_total)}</div>'
        '</div>'
        '</div>'
        '<div class="grid-2">'
        '<div class="water-card">'
        '<div class="water-header">'
        '<span class="water-title">Consumo do Dia</span>'
        f'<span class="water-numbers"><strong>{fmt_brl(despesas_dia)}</strong> / {fmt_brl(cota_diaria_total)}</span>'
        '</div>'
        f'<div class="{cls_fill_dia}" style="height: {pct_visual_dia:.1f}%;">'
        f'<div class="wave-svg-back">{onda_svg_dia}</div>'
        f'<div class="wave-svg-front">{onda_svg_dia}</div>'
        '</div>'
        f'<div class="water-footer">{pct_real_dia:.0f}% da cota do dia</div>'
        '</div>'
        '<div class="water-card">'
        '<div class="water-header">'
        '<span class="water-title">Consumo do Mês</span>'
        f'<span class="water-numbers"><strong>{fmt_brl(despesas_mes)}</strong> / {fmt_brl(orcamento_total)}</span>'
        '</div>'
        f'<div class="{cls_fill_mes}" style="height: {pct_visual_mes:.1f}%;">'
        f'<div class="wave-svg-back">{onda_svg_mes}</div>'
        f'<div class="wave-svg-front">{onda_svg_mes}</div>'
        '</div>'
        f'<div class="water-footer">{pct_real_mes:.1f}% do orçamento do mês</div>'
        '</div>'
        '</div>'
    )
    st.markdown(html_inicio, unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 2: CONTAS FIXAS (COM ABATE AUTOMÁTICO DE FATURA DE CARTÃO)
# ==============================================================================
elif st.session_state.pagina_atual == "Contas":
    st.markdown('<div class="section-kicker">PAINEL OPERACIONAL</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Contas Fixas (Duplo clique para baixar)</div>', unsafe_allow_html=True)

    c_add, c_edit = st.columns(2)
    with c_add:
        with st.expander("➕ Nova Conta Fixa"):
            with st.form("form_nova_conta", clear_on_submit=True):
                nc_nome = st.text_input("Nome da Conta", placeholder="Ex: Condomínio, Fatura Cartão...")
                nc_cat = st.selectbox(
                    "Categoria",
                    ["Moradia", "Assinaturas", "Saúde", "Transporte", "Alimentação", "Outros"]
                )
                nc_dia = st.number_input("Dia Vencimento", min_value=1, max_value=31, value=10)
                nc_val = st.number_input("Valor Previsto (R$)", min_value=0.01, step=10.0, format="%.2f")
                nc_resp = st.selectbox("Responsável", ["Ambos", "Nathalia", "Roberto"])
                if st.form_submit_button("Cadastrar Conta", type="primary"):
                    if nc_nome.strip():
                        novo_id = (
                            int(pd.to_numeric(df_contas["ID"], errors="coerce").max() + 1)
                            if not df_contas.empty
                            else 1
                        )
                        ws_contas.append_row(
                            [novo_id, nc_nome.strip(), nc_cat, int(nc_dia), float(nc_val), nc_resp, "Pendente", mes_atual],
                            value_input_option="USER_ENTERED"
                        )
                        st.cache_data.clear()
                        st.rerun()

    with c_edit:
        with st.expander("✏️ Editar / Excluir Conta"):
            if not df_contas.empty:
                opcoes_c = {
                    f"{r['Conta']} ({fmt_brl(r['Valor_Previsto'])})": idx
                    for idx, r in df_contas.iterrows()
                }
                sel_c = st.selectbox("Conta", list(opcoes_c.keys()))
                idx_s = opcoes_c[sel_c]
                row_s = df_contas.loc[idx_s]
                with st.form("form_ed_conta"):
                    ed_nome = st.text_input("Nome", value=str(row_s["Conta"]))
                    ed_dia = st.number_input(
                        "Dia",
                        min_value=1,
                        max_value=31,
                        value=int(pd.to_numeric(row_s["Dia_Vencimento"], errors="coerce") or 1)
                    )
                    ed_val = st.number_input(
                        "Valor (R$)",
                        min_value=0.01,
                        value=float(row_s["Valor_Previsto"]),
                        step=10.0,
                        format="%.2f"
                    )
                    b1, b2 = st.columns(2)
                    if b1.form_submit_button("Salvar", type="primary"):
                        linha = int(idx_s) + 2
                        ws_contas.update(
                            f"B{linha}:E{linha}",
                            [[ed_nome.strip(), row_s["Categoria"], int(ed_dia), float(ed_val)]],
                            value_input_option="USER_ENTERED"
                        )
                        st.cache_data.clear()
                        st.rerun()
                    if b2.form_submit_button("Excluir"):
                        ws_contas.delete_rows(int(idx_s) + 2)
                        st.cache_data.clear()
                        st.rerun()

    if not df_c_filt.empty:
        df_c_filt["Dia_Num"] = pd.to_numeric(df_c_filt["Dia_Vencimento"], errors="coerce").fillna(1).astype(int)
        df_c_ord = df_c_filt.sort_values(by=["Status_Mes", "Dia_Num"], ascending=[False, True])
        cols = st.columns(2)
        for i, (idx, row) in enumerate(df_c_ord.iterrows()):
            pago = str(row["Status_Mes"]).strip() == "Pago"
            dia_v = int(row["Dia_Num"])
            atrasado = (not pago) and (hoje.day > dia_v) and (filtro_mes == mes_atual)
            alerta = (not pago) and (0 <= dia_v - hoje.day <= 3) and (filtro_mes == mes_atual)

            card_cls = (
                "white-card card-accent-green"
                if pago
                else ("white-card card-accent-amber" if alerta else "white-card card-accent-theme")
            )
            sla_txt = (
                "✅ PAGO"
                if pago
                else ("🚨 VENCIDA" if atrasado else (f"⚠️ Vence dia {dia_v}" if alerta else f"📅 Dia {dia_v}"))
            )

            with cols[i % 2]:
                html_conta = (
                    f'<div class="{card_cls}" style="margin-bottom:8px;">'
                    '<div style="display:flex; justify-content:space-between; align-items:center;">'
                    f'<strong style="font-size:16px;">{row["Conta"]}</strong>'
                    f'<span class="tag-theme">{row["Responsavel"]}</span>'
                    '</div>'
                    f'<div style="font-size:20px; font-weight:700; color:{tema["primaria"]}; margin:6px 0;">{fmt_brl(row["Valor_Previsto"])}</div>'
                    f'<div style="font-size:12px; color:#7A6E7D;">{row["Categoria"]} • {sla_txt}</div>'
                    '</div>'
                )
                st.markdown(html_conta, unsafe_allow_html=True)

                aguardando = (st.session_state.confirmar_id == f"conta_{row['ID']}")
                lbl = (
                    ("⚠️ Confirmar Reversão" if aguardando else "↩️ Reverter")
                    if pago
                    else ("⚡ Clique novamente p/ Confirmar!" if aguardando else "💛 Marcar Pago (2x)")
                )
                if st.button(lbl, key=f"btn_c_{row['ID']}", type="primary" if not pago else "secondary"):
                    if checar_duplo_clique(f"conta_{row['ID']}"):
                        novo_st = "Pendente" if pago else "Pago"
                        linha = int(idx) + 2
                        ws_contas.update_cell(linha, 7, novo_st)
                        ws_contas.update_cell(linha, 8, mes_atual)
                        nome_conta_lower = str(row["Conta"]).lower()
                        eh_fatura_cartao = ("cartão" in nome_conta_lower) or ("cartao" in nome_conta_lower) or ("fatura" in nome_conta_lower)
                        if novo_st == "Pago":
                            novo_id = (
                                int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1)
                                if not df_lanc.empty
                                else 1
                            )
                            ws_lanc.append_row(
                                [
                                    novo_id,
                                    hoje.strftime("%Y-%m-%d"),
                                    mes_atual,
                                    "Despesa",
                                    row["Categoria"],
                                    f"Pgto: {row['Conta']}",
                                    float(row["Valor_Previsto"]),
                                    row["Responsavel"],
                                    "Conta Conjunta",
                                    "Realizado"
                                ],
                                value_input_option="USER_ENTERED"
                            )
                            if eh_fatura_cartao:
                                atualizar_fatura_cartao(
                                    df_metas, ws_metas, row["Responsavel"], -float(row["Valor_Previsto"])
                                )
                        else:
                            if eh_fatura_cartao:
                                atualizar_fatura_cartao(
                                    df_metas, ws_metas, row["Responsavel"], float(row["Valor_Previsto"])
                                )
                        st.cache_data.clear()
                        st.rerun()
                    else:
                        st.rerun()

# ==============================================================================
# PÁGINA 3: LANÇAR NOVO GASTO OU RECEITA (ATALHOS + AUTO-SUGESTÃO + PARCELAS)
# ==============================================================================
elif st.session_state.pagina_atual == "Lançar":
    st.markdown('<div class="section-kicker">REGISTRO RÁPIDO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Novo Lançamento</div>', unsafe_allow_html=True)

    if "atalho_desc" not in st.session_state:
        st.session_state.atalho_desc = ""
    if "atalho_cat" not in st.session_state:
        st.session_state.atalho_cat = "Alimentação"
    if "atalho_pag" not in st.session_state:
        st.session_state.atalho_pag = "Conta Conjunta"

    atalhos = [
        ("☕ Café", "Café / Padaria", "Alimentação", "Débito"),
        ("⛽ Posto", "Combustível", "Transporte", "Cartão Crédito"),
        ("🛒 Mercado", "Supermercado", "Alimentação", "Cartão Crédito"),
        ("🚗 Uber", "Uber / Estacionamento", "Transporte", "Cartão Crédito")
    ]
    st.markdown('<div style="font-size:11px; font-weight:700; color:#7A6E7D; margin-bottom:6px;">ATALHOS RÁPIDOS (PREENCHE AUTOMÁTICO)</div>', unsafe_allow_html=True)
    cols_at = st.columns(4)
    for col_a, (lbl_a, desc_a, cat_a, pag_a) in zip(cols_at, atalhos):
        with col_a:
            if st.button(lbl_a, key=f"at_{lbl_a}"):
                st.session_state.atalho_desc = desc_a
                st.session_state.atalho_cat = cat_a
                st.session_state.atalho_pag = pag_a
                st.rerun()

    st.markdown('<div class="white-card">', unsafe_allow_html=True)
    with st.form("form_lanc_mobile", clear_on_submit=True):
        f_tipo = st.radio("Tipo de Movimentação", ["Despesa", "Receita"], horizontal=True)
        f_desc = st.text_input(
            "O que foi?",
            value=st.session_state.atalho_desc,
            placeholder="Ex: Mercado, Jantar, Uber, Salário..."
        )
        c1, c2 = st.columns(2)
        f_valor = c1.number_input("Valor Total (R$)", min_value=0.01, step=10.0, format="%.2f")

        lista_cats_form = [
            "Alimentação", "Restaurante/Lazer", "Moradia", "Transporte",
            "Saúde", "Assinaturas", "Salário/Renda", "Outros"
        ]
        idx_cat_at = (
            lista_cats_form.index(st.session_state.atalho_cat)
            if st.session_state.atalho_cat in lista_cats_form
            else 0
        )
        f_cat = c2.selectbox("Categoria", lista_cats_form, index=idx_cat_at)

        c3, c4 = st.columns(2)
        opcoes_resp = ["Nathalia", "Roberto", "Ambos"]
        idx_resp_padrao = opcoes_resp.index(usuario_atual) if usuario_atual in opcoes_resp else 0
        f_resp = c3.selectbox("Quem fez o gasto?", opcoes_resp, index=idx_resp_padrao)

        lista_pags_form = ["Conta Conjunta", "Cartão Crédito", "Pix", "Débito"]
        idx_pag_at = (
            lista_pags_form.index(st.session_state.atalho_pag)
            if st.session_state.atalho_pag in lista_pags_form
            else 0
        )
        f_pag = c4.selectbox("Forma de Pagamento", lista_pags_form, index=idx_pag_at)

        c5, c6 = st.columns(2)
        f_data = c5.date_input("Data (1ª parcela)", value=hoje)
        f_parcelas = c6.number_input("Parcelas (1 = à vista)", min_value=1, max_value=36, value=1, step=1)

        st.caption("💡 Dica: se você não mudou a categoria/pagamento padrão, o sistema identifica automaticamente pelo histórico.")

        if st.form_submit_button("💛 Salvar Lançamento", type="primary"):
            if f_desc.strip():
                cat_final = f_cat
                pag_final = f_pag
                if not st.session_state.atalho_desc and f_cat == "Alimentação" and f_pag == "Conta Conjunta":
                    cat_hist, pag_hist = sugerir_categoria_pagamento(f_desc, df_lanc)
                    if cat_hist in lista_cats_form:
                        cat_final = cat_hist
                    if pag_hist in lista_pags_form:
                        pag_final = pag_hist

                base_id = (
                    int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1)
                    if not df_lanc.empty
                    else 1
                )
                qtd_p = int(f_parcelas)
                valor_total = round(float(f_valor), 2)
                valor_parc = round(valor_total / qtd_p, 2)
                novas_linhas = []
                valor_fatura_mes_atual = 0.0

                for p in range(qtd_p):
                    data_p = avancar_mes_data(f_data, p)
                    mes_p = data_p.strftime("%Y-%m")
                    desc_p = (
                        f"{f_desc.strip()} ({p + 1}/{qtd_p})"
                        if qtd_p > 1
                        else f_desc.strip()
                    )
                    if p == qtd_p - 1 and qtd_p > 1:
                        val_p = round(valor_total - valor_parc * (qtd_p - 1), 2)
                    else:
                        val_p = valor_parc

                    if mes_p == mes_atual:
                        valor_fatura_mes_atual += val_p

                    novas_linhas.append([
                        base_id + p,
                        data_p.strftime("%Y-%m-%d"),
                        mes_p,
                        f_tipo,
                        cat_final,
                        desc_p,
                        val_p,
                        f_resp,
                        pag_final,
                        "Realizado"
                    ])

                ws_lanc.append_rows(novas_linhas, value_input_option="USER_ENTERED")

                if f_tipo == "Despesa" and pag_final == "Cartão Crédito" and valor_fatura_mes_atual > 0:
                    atualizar_fatura_cartao(df_metas, ws_metas, f_resp, valor_fatura_mes_atual)

                st.session_state.atalho_desc = ""
                st.session_state.atalho_cat = "Alimentação"
                st.session_state.atalho_pag = "Conta Conjunta"
                st.cache_data.clear()
                st.session_state.mes_num_sel = f_data.strftime("%m")
                st.session_state.ano_sel = f_data.strftime("%Y")
                msg_ok = (
                    f"Lançamento salvo em {qtd_p} parcelas ({cat_final})!"
                    if qtd_p > 1
                    else f"Lançamento salvo em {cat_final}!"
                )
                st.success(msg_ok)
                time.sleep(0.6)
                st.session_state.pagina_atual = "Início"
                st.rerun()
            else:
                st.warning("Escreva uma descrição antes de salvar.")
    st.markdown('</div>', unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 4: EXTRATO BANCÁRIO, BALANÇO REAL & EDIÇÃO/EXCLUSÃO
# ==============================================================================
elif st.session_state.pagina_atual == "Extrato":
    st.markdown('<div class="section-kicker">EXTRATO DA CONTA</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Balanço Real e Movimentações</div>', unsafe_allow_html=True)

    # --- VISÃO DE FECHAMENTO & BALANÇO REAL DO MÊS + COMPARATIVO MÊS ANTERIOR ---
    receitas_mes_total = (
        float(df_l_mes[df_l_mes["Tipo"].astype(str).str.strip() == "Receita"]["Valor"].sum())
        if not df_l_mes.empty
        else 0.0
    )
    saldo_liquido_mes = receitas_mes_total - despesas_mes
    taxa_poupanca = (
        (saldo_liquido_mes / receitas_mes_total) * 100
        if receitas_mes_total > 0
        else 0.0
    )

    mes_ant_str = obter_mes_anterior_str(filtro_ano, filtro_mes_num)
    df_l_ant = (
        df_lanc[df_lanc["Mes_Referencia"].astype(str).str.strip() == mes_ant_str].copy()
        if not df_lanc.empty
        else pd.DataFrame()
    )
    if not df_l_ant.empty and filtro_resp != "Todos":
        df_l_ant = df_l_ant[df_l_ant["Responsavel"].astype(str).str.strip() == filtro_resp]
    despesas_mes_ant = (
        float(df_l_ant[df_l_ant["Tipo"].astype(str).str.strip() == "Despesa"]["Valor"].sum())
        if not df_l_ant.empty
        else 0.0
    )

    if despesas_mes_ant > 0:
        var_pct = ((despesas_mes - despesas_mes_ant) / despesas_mes_ant) * 100
        sinal_var = "+" if var_pct > 0 else ""
        cor_var = "#DC2626" if var_pct > 0 else "#10B981"
        txt_comp = f'<span style="color:{cor_var}; font-weight:700;">{sinal_var}{var_pct:.1f}% vs. mês anterior</span>'
    else:
        txt_comp = '<span style="color:#7A6E7D;">Sem histórico no mês anterior</span>'

    cor_saldo_liq = "#10B981" if saldo_liquido_mes >= 0 else "#DC2626"
    html_balanco = (
        '<div class="white-card" style="padding:16px 18px;">'
        '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">'
        f'<span style="font-size:11px; font-weight:700; color:{tema["kicker"]}; letter-spacing:0.8px;">BALANÇO REAL ({filtro_mes_num}/{filtro_ano})</span>'
        f'<span style="font-size:11px;">{txt_comp}</span>'
        '</div>'
        '<div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:8px; text-align:center;">'
        '<div><span style="font-size:10px; color:#7A6E7D; font-weight:700;">ENTRADAS</span><br>'
        f'<strong style="color:#10B981; font-size:15px;">{fmt_brl(receitas_mes_total)}</strong></div>'
        '<div><span style="font-size:10px; color:#7A6E7D; font-weight:700;">SAÍDAS</span><br>'
        f'<strong style="color:{tema["primaria"]}; font-size:15px;">{fmt_brl(despesas_mes)}</strong></div>'
        '<div><span style="font-size:10px; color:#7A6E7D; font-weight:700;">SALDO LÍQUIDO</span><br>'
        f'<strong style="color:{cor_saldo_liq}; font-size:15px;">{fmt_brl(saldo_liquido_mes)}</strong></div>'
        '</div>'
        '<div style="margin-top:10px; padding-top:8px; border-top:1px solid #F1F5F9; '
        'display:flex; justify-content:space-between; font-size:11px; color:#64748B;">'
        f'<span>Taxa de poupança: <strong>{taxa_poupanca:.1f}%</strong></span>'
        f'<span>Mês anterior: <strong>{fmt_brl(despesas_mes_ant)}</strong></span>'
        '</div>'
        '</div>'
    )
    st.markdown(html_balanco, unsafe_allow_html=True)

    # --- BUSCA POR TEXTO E FILTROS DE CATEGORIA / PAGAMENTO ---
    df_l_exibir = df_l_filt.copy()
    if not df_l_exibir.empty:
        b_col1, b_col2, b_col3 = st.columns([2, 1.3, 1.3])
        busca_txt = b_col1.text_input("🔎 Buscar", placeholder="Ex: Mercado, Uber, Pix...")
        cats_disp = ["Todas"] + sorted(df_l_exibir["Categoria"].astype(str).unique().tolist())
        cat_ext_sel = b_col2.selectbox("Categoria", cats_disp)
        pags_disp = ["Todas"] + sorted(df_l_exibir["Forma_Pagamento"].astype(str).unique().tolist())
        pag_ext_sel = b_col3.selectbox("Pagamento", pags_disp)

        if busca_txt.strip():
            df_l_exibir = df_l_exibir[
                df_l_exibir["Descricao"].astype(str).str.contains(busca_txt.strip(), case=False, na=False)
            ]
        if cat_ext_sel != "Todas":
            df_l_exibir = df_l_exibir[df_l_exibir["Categoria"].astype(str) == cat_ext_sel]
        if pag_ext_sel != "Todas":
            df_l_exibir = df_l_exibir[df_l_exibir["Forma_Pagamento"].astype(str) == pag_ext_sel]

    # --- PAINEL DE EDIÇÃO E EXCLUSÃO (INDIVIDUAL OU PARCELAS RESTANTES) ---
    if not df_l_exibir.empty:
        with st.expander("✏️ Editar ou Excluir Lançamento"):
            df_l_ord_edit = df_l_exibir.sort_values(by="Data", ascending=False)
            opcoes_l = {}
            for idx_l, r_l in df_l_ord_edit.iterrows():
                sinal_l = "+" if str(r_l["Tipo"]).strip() == "Receita" else "-"
                rotulo_l = (
                    f"{r_l['Data']} | {r_l['Descricao']} "
                    f"({sinal_l} {fmt_brl(r_l['Valor'])}) [ID {r_l['ID']}]"
                )
                opcoes_l[rotulo_l] = idx_l

            sel_l = st.selectbox("Selecione o lançamento", list(opcoes_l.keys()))
            idx_sel_l = opcoes_l[sel_l]
            row_sel_l = df_lanc.loc[idx_sel_l]

            with st.form("form_editar_lancamento"):
                ed_l_desc = st.text_input("Descrição", value=str(row_sel_l["Descricao"]))
                ce1, ce2 = st.columns(2)
                ed_l_val = ce1.number_input(
                    "Valor (R$)",
                    min_value=0.01,
                    value=max(float(row_sel_l["Valor"]), 0.01),
                    step=10.0,
                    format="%.2f"
                )
                cats_l = [
                    "Alimentação", "Restaurante/Lazer", "Moradia", "Transporte",
                    "Saúde", "Assinaturas", "Salário/Renda", "Outros"
                ]
                cat_atual_l = str(row_sel_l["Categoria"]).strip()
                if cat_atual_l not in cats_l:
                    cats_l.append(cat_atual_l)
                ed_l_cat = ce2.selectbox("Categoria", cats_l, index=cats_l.index(cat_atual_l))

                ce3, ce4 = st.columns(2)
                resps_l = ["Nathalia", "Roberto", "Ambos"]
                resp_atual_l = str(row_sel_l["Responsavel"]).strip()
                if resp_atual_l not in resps_l:
                    resps_l.append(resp_atual_l)
                ed_l_resp = ce3.selectbox("Responsável", resps_l, index=resps_l.index(resp_atual_l))

                pags_l = ["Conta Conjunta", "Cartão Crédito", "Pix", "Débito"]
                pag_atual_l = str(row_sel_l["Forma_Pagamento"]).strip()
                if pag_atual_l not in pags_l:
                    pags_l.append(pag_atual_l)
                ed_l_pag = ce4.selectbox("Pagamento", pags_l, index=pags_l.index(pag_atual_l))

                try:
                    dt_padrao_l = datetime.strptime(str(row_sel_l["Data"]).strip()[:10], "%Y-%m-%d").date()
                except Exception:
                    dt_padrao_l = hoje.date()
                ed_l_data = st.date_input("Data", value=dt_padrao_l)

                btn_salvar_l = st.form_submit_button("💾 Salvar Alterações", type="primary")
                if btn_salvar_l:
                    if ed_l_desc.strip():
                        linha_plan = int(idx_sel_l) + 2
                        ws_lanc.update(
                            f"B{linha_plan}:I{linha_plan}",
                            [[
                                ed_l_data.strftime("%Y-%m-%d"),
                                ed_l_data.strftime("%Y-%m"),
                                str(row_sel_l["Tipo"]).strip(),
                                ed_l_cat,
                                ed_l_desc.strip(),
                                round(float(ed_l_val), 2),
                                ed_l_resp,
                                ed_l_pag
                            ]],
                            value_input_option="USER_ENTERED"
                        )
                        st.cache_data.clear()
                        st.success("Lançamento atualizado!")
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.warning("A descrição não pode ficar vazia.")

            aguardando_del = (st.session_state.confirmar_id == f"del_lanc_{idx_sel_l}")
            lbl_del = (
                "⚡ Clique novamente para CONFIRMAR EXCLUSÃO!"
                if aguardando_del
                else "🗑️ Excluir Apenas Este Lançamento (2x)"
            )
            if st.button(lbl_del, key=f"btn_del_lanc_{idx_sel_l}"):
                if checar_duplo_clique(f"del_lanc_{idx_sel_l}"):
                    if (
                        str(row_sel_l["Tipo"]).strip() == "Despesa"
                        and str(row_sel_l["Forma_Pagamento"]).strip() == "Cartão Crédito"
                        and str(row_sel_l["Mes_Referencia"]).strip() == mes_atual
                    ):
                        atualizar_fatura_cartao(
                            df_metas, ws_metas, row_sel_l["Responsavel"], -float(row_sel_l["Valor"])
                        )
                    ws_lanc.delete_rows(int(idx_sel_l) + 2)
                    st.cache_data.clear()
                    st.success("Lançamento excluído com sucesso!")
                    time.sleep(0.5)
                    st.rerun()
                else:
                    st.rerun()

            desc_str_sel = str(row_sel_l["Descricao"]).strip()
            match_parc = re.match(r"^(.*)\s+\((\d+)/(\d+)\)$", desc_str_sel)
            if match_parc:
                prefixo_parc = match_parc.group(1).strip()
                num_parc_atual = int(match_parc.group(2))
                total_parcs = int(match_parc.group(3))

                indices_restantes = []
                for idx_all, r_all in df_lanc.iterrows():
                    m_all = re.match(r"^(.*)\s+\((\d+)/(\d+)\)$", str(r_all["Descricao"]).strip())
                    if (
                        m_all
                        and m_all.group(1).strip() == prefixo_parc
                        and int(m_all.group(3)) == total_parcs
                        and int(m_all.group(2)) >= num_parc_atual
                        and str(r_all["Responsavel"]).strip() == str(row_sel_l["Responsavel"]).strip()
                    ):
                        indices_restantes.append(int(idx_all))

                if len(indices_restantes) > 1:
                    aguardando_lote = (st.session_state.confirmar_id == f"del_lote_{idx_sel_l}")
                    lbl_lote = (
                        f"⚡ CONFIRMAR EXCLUSÃO DE {len(indices_restantes)} PARCELAS!"
                        if aguardando_lote
                        else f"🗑️ Excluir Todas as {len(indices_restantes)} Parcelas Restantes (2x)"
                    )
                    if st.button(lbl_lote, key=f"btn_del_lote_{idx_sel_l}"):
                        if checar_duplo_clique(f"del_lote_{idx_sel_l}"):
                            for idx_del in sorted(indices_restantes, reverse=True):
                                r_del = df_lanc.loc[idx_del]
                                if (
                                    str(r_del["Tipo"]).strip() == "Despesa"
                                    and str(r_del["Forma_Pagamento"]).strip() == "Cartão Crédito"
                                    and str(r_del["Mes_Referencia"]).strip() == mes_atual
                                ):
                                    atualizar_fatura_cartao(
                                        df_metas, ws_metas, r_del["Responsavel"], -float(r_del["Valor"])
                                    )
                                ws_lanc.delete_rows(idx_del + 2)
                            st.cache_data.clear()
                            st.success("Todas as parcelas restantes foram excluídas!")
                            time.sleep(0.5)
                            st.rerun()
                        else:
                            st.rerun()

    # --- EXTRATO BANCÁRIO AGRUPADO POR DIA (SEM GRÁFICO) ---
    if df_l_exibir.empty:
        st.markdown('<div class="white-card">Nenhuma movimentação encontrada para este filtro.</div>', unsafe_allow_html=True)
    else:
        df_l_exibir["Data_Limpa"] = df_l_exibir["Data"].astype(str).str.strip().str[:10]
        df_l_exibir["ID_Num"] = pd.to_numeric(df_l_exibir["ID"], errors="coerce").fillna(0)
        df_l_ord = df_l_exibir.sort_values(by=["Data_Limpa", "ID_Num"], ascending=[False, False])

        for data_dia, grupo_dia in df_l_ord.groupby("Data_Limpa", sort=False):
            rec_dia = float(grupo_dia[grupo_dia["Tipo"].astype(str).str.strip() == "Receita"]["Valor"].sum())
            desp_dia = float(grupo_dia[grupo_dia["Tipo"].astype(str).str.strip() == "Despesa"]["Valor"].sum())
            saldo_dia_mov = rec_dia - desp_dia
            sinal_dia = "+" if saldo_dia_mov > 0 else ("-" if saldo_dia_mov < 0 else "")
            cor_saldo_dia = "#10B981" if saldo_dia_mov > 0 else ("#64748B" if saldo_dia_mov == 0 else "#DC2626")

            html_dia_bloco = (
                '<div class="bank-day-header">'
                f'<span>{formatar_cabecalho_dia_extrato(data_dia)}</span>'
                f'<span style="color:{cor_saldo_dia};">Saldo do dia: {sinal_dia} {fmt_brl(abs(saldo_dia_mov))}</span>'
                '</div>'
                '<div class="bank-ledger-card">'
            )

            for _, r_l in grupo_dia.iterrows():
                eh_rec = str(r_l["Tipo"]).strip() == "Receita"
                cor_v = "#10B981" if eh_rec else "#1E293B"
                sinal = "+" if eh_rec else "-"
                ico_cat = icone_categoria(r_l["Categoria"], r_l["Tipo"])
                html_dia_bloco += (
                    '<div class="bank-tx-row">'
                    f'<div class="bank-tx-icon">{ico_cat}</div>'
                    '<div class="bank-tx-info">'
                    f'<div class="bank-tx-title">{r_l["Descricao"]}</div>'
                    f'<div class="bank-tx-sub">{r_l["Categoria"]} • {r_l["Forma_Pagamento"]} • <span class="tag-theme">{r_l["Responsavel"]}</span></div>'
                    '</div>'
                    f'<div class="bank-tx-amount" style="color:{cor_v};">{sinal} {fmt_brl(r_l["Valor"])}</div>'
                    '</div>'
                )

            html_dia_bloco += '</div>'
            st.markdown(html_dia_bloco, unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 5: ORÇAMENTOS COM RITMO INTELIGENTE, CARTÕES, METAS & BACKUP CSV
# ==============================================================================
elif st.session_state.pagina_atual == "Metas":
    st.markdown('<div class="section-kicker">PLANEJAMENTO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Orçamentos, Cartões & Metas</div>', unsafe_allow_html=True)

    # --- RESUMO DE COMPROMETIMENTO FUTURO COM PARCELAS ---
    if not df_lanc.empty and "Mes_Referencia" in df_lanc.columns:
        df_futuro = df_lanc[
            (df_lanc["Mes_Referencia"].astype(str).str.strip() > mes_atual)
            & (df_lanc["Tipo"].astype(str).str.strip() == "Despesa")
        ].copy()
        if filtro_resp != "Todos" and not df_futuro.empty:
            df_futuro = df_futuro[df_futuro["Responsavel"].astype(str).str.strip() == filtro_resp]
        total_futuro = float(df_futuro["Valor"].sum()) if not df_futuro.empty else 0.0
        qtd_meses_fut = df_futuro["Mes_Referencia"].nunique() if not df_futuro.empty else 0

        if total_futuro > 0:
            html_futuro = (
                '<div class="white-card card-accent-amber" style="padding:14px 18px;">'
                '<div style="display:flex; justify-content:space-between; align-items:center;">'
                '<div>'
                '<div style="font-size:11px; font-weight:700; color:#B45309; letter-spacing:0.6px;">COMPROMETIMENTO FUTURO (PARCELAS)</div>'
                f'<div style="font-size:19px; font-weight:800; color:#1F1B24; margin-top:2px;">{fmt_brl(total_futuro)}</div>'
                f'<div style="font-size:12px; color:#7A6E7D;">Distribuído nos próximos {qtd_meses_fut} meses</div>'
                '</div>'
                '<div style="font-size:28px;">📅</div>'
                '</div>'
                '</div>'
            )
            st.markdown(html_futuro, unsafe_allow_html=True)

    with st.expander("⚙️ Ajustar Limite de Orçamento por Categoria"):
        if not df_orc.empty:
            cats_o = df_orc["Categoria"].tolist()
            cat_sel_o = st.selectbox("Categoria", cats_o)
            idx_o = df_orc[df_orc["Categoria"] == cat_sel_o].index[0]
            val_atual_o = float(df_orc.loc[idx_o, "Orcamento_Mensal"])
            novo_val_o = st.number_input("Novo Orçamento Mensal (R$)", min_value=0.0, value=val_atual_o, step=100.0, format="%.2f")
            if st.button("Salvar Orçamento", type="primary"):
                ws_orc.update_cell(int(idx_o) + 2, 2, float(novo_val_o))
                st.cache_data.clear()
                st.success("Orçamento atualizado!")
                st.rerun()

    with st.expander("➕ Novo Cartão ou Meta de Reserva"):
        with st.form("form_nova_meta", clear_on_submit=True):
            nm_item = st.text_input("Nome", placeholder="Ex: Cartão Nubank, Reserva Viagem...")
            nm_tipo = st.selectbox("Tipo", ["Cartão de Crédito", "Meta de Reserva"])
            nm_lim = st.number_input("Limite ou Meta Total (R$)", min_value=1.0, step=100.0, format="%.2f")
            nm_atu = st.number_input("Valor Atual / Fatura (R$)", min_value=0.0, step=50.0, format="%.2f")
            nm_resp = st.selectbox("Responsável", ["Ambos", "Nathalia", "Roberto"])
            nm_obs = st.text_input("Observação", placeholder="Ex: Fecha dia 15")
            if st.form_submit_button("Cadastrar", type="primary"):
                if nm_item.strip():
                    ws_metas.append_row(
                        [nm_item.strip(), nm_tipo, float(nm_lim), float(nm_atu), nm_resp, nm_obs.strip()],
                        value_input_option="USER_ENTERED"
                    )
                    st.cache_data.clear()
                    st.rerun()

    if not df_orc.empty:
        st.markdown('<div class="section-kicker">ORÇAMENTOS & RITMO DE GASTO</div>', unsafe_allow_html=True)
        gastos_por_cat = (
            df_l_mes[df_l_mes["Tipo"] == "Despesa"].groupby("Categoria")["Valor"].sum().to_dict()
            if not df_l_mes.empty
            else {}
        )
        pct_tempo_mes = (hoje.day / dias_no_mes) if filtro_mes == mes_atual else 1.0

        for _, r_orc in df_orc.iterrows():
            cat_nome = r_orc["Categoria"]
            lim_cat = float(r_orc["Orcamento_Mensal"])
            gasto_cat = float(gastos_por_cat.get(cat_nome, 0.0))
            livre_cat = lim_cat - gasto_cat
            pct_cat = min(gasto_cat / lim_cat, 1.0) if lim_cat > 0 else 0.0
            cor_livre = "#10B981" if livre_cat >= 0 else "#DC2626"

            selo_ritmo = ""
            if lim_cat > 0 and gasto_cat > 0 and filtro_mes == mes_atual:
                if (gasto_cat / lim_cat) > 1.0:
                    selo_ritmo = '<span style="font-size:10px; font-weight:700; color:#DC2626;">🚨 Estourado</span>'
                elif (gasto_cat / lim_cat) > (pct_tempo_mes + 0.15):
                    selo_ritmo = '<span style="font-size:10px; font-weight:700; color:#D97706;">⚡ Ritmo acelerado</span>'
                else:
                    selo_ritmo = '<span style="font-size:10px; font-weight:700; color:#059669;">✅ Ritmo saudável</span>'

            html_orc = (
                '<div class="white-card" style="padding:14px 18px; margin-bottom:8px;">'
                '<div style="display:flex; justify-content:space-between; align-items:center;">'
                f'<div><strong>{cat_nome}</strong>  {selo_ritmo}</div>'
                f'<span style="font-size:13px; font-weight:700; color:{cor_livre};">Livre: {fmt_brl(livre_cat)}</span>'
                '</div>'
                f'<div style="font-size:12px; color:#7A6E7D;">Gasto {fmt_brl(gasto_cat)} de {fmt_brl(lim_cat)}</div>'
                '</div>'
            )
            st.markdown(html_orc, unsafe_allow_html=True)
            st.progress(pct_cat)

    if not df_metas.empty:
        st.markdown('<div class="section-kicker">CARTÕES & METAS</div>', unsafe_allow_html=True)
        for idx_m, row in df_metas.iterrows():
            limite = float(row["Limite_ou_Meta"])
            atual = float(row["Valor_Atual"])
            pct = min(atual / limite, 1.0) if limite > 0 else 0.0
            tipo_item = str(row["Tipo"]).strip()
            obs_item = str(row.get("Observacao", "")).strip()
            obs_html = f'<div style="font-size:11px; color:#7A6E7D; margin-top:2px;">{obs_item}</div>' if obs_item else ""

            html_meta = (
                '<div class="white-card" style="margin-bottom:8px;">'
                '<div style="display:flex; justify-content:space-between; align-items:center;">'
                f'<strong style="font-size:16px;">{row["Item"]}</strong>'
                f'<span class="tag-theme">{row["Responsavel"]}</span>'
                '</div>'
                '<div style="font-size:14px; margin-top:6px;">'
                f'<strong style="color:{tema["primaria"]};">{fmt_brl(atual)}</strong> de {fmt_brl(limite)} ({pct*100:.0f}%)'
                '</div>'
                f'{obs_html}'
                '</div>'
            )
            st.markdown(html_meta, unsafe_allow_html=True)
            st.progress(pct)

            if tipo_item == "Meta de Reserva":
                aguardando_ap = (st.session_state.confirmar_id == f"aporte_{idx_m}")
                lbl_ap = (
                    "⚡ Confirmar Aporte de R$ 200,00!"
                    if aguardando_ap
                    else "💰 + R$ 200 na Reserva (2x)"
                )
                if st.button(lbl_ap, key=f"btn_ap_{idx_m}"):
                    if checar_duplo_clique(f"aporte_{idx_m}"):
                        novo_atual_m = round(atual + 200.0, 2)
                        ws_metas.update_cell(int(idx_m) + 2, 4, novo_atual_m)
                        novo_id = (
                            int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1)
                            if not df_lanc.empty
                            else 1
                        )
                        ws_lanc.append_row(
                            [
                                novo_id,
                                hoje.strftime("%Y-%m-%d"),
                                mes_atual,
                                "Despesa",
                                "Outros",
                                f"Aporte Reserva: {row['Item']}",
                                200.0,
                                usuario_atual,
                                "Pix",
                                "Realizado"
                            ],
                            value_input_option="USER_ENTERED"
                        )
                        st.cache_data.clear()
                        st.success(f"Aporte de R$ 200,00 registrado em {row['Item']}!")
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.rerun()

    st.write("")
    if not df_l_mes.empty:
        csv_bytes = df_l_mes.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label=f"📥 Baixar Extrato {filtro_mes_num}/{filtro_ano} (CSV / Excel)",
            data=csv_bytes,
            file_name=f"extrato_financas_{filtro_mes}.csv",
            mime="text/csv"
        )

    if st.button("🔒 Sair do Portal", key="btn_logout_metas"):
        st.session_state.usuario_logado = None
        st.rerun()

# ==============================================================================
# BARRA DE NAVEGAÇÃO INFERIOR TRANSLÚCIDA (GRID 5 COLUNAS SIMÉTRICAS)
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
    st.markdown('<span id="bottom-nav-marker"></span>', unsafe_allow_html=True)

for col_n, (chave, icone) in zip(nav_cols, abas_nav):
    with col_n:
        ativo = (st.session_state.pagina_atual == chave)
        if st.button(icone, key=f"nav_{chave}", type="primary" if ativo else "secondary"):
            st.session_state.pagina_atual = chave
            st.rerun()
