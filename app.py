import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime, timedelta
import calendar
import time
import json
import base64
import os
import re
import io
import math
import plotly.graph_objects as go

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
        '<svg width="512" height="512" viewBox="0 0 200 200" '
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

# --- CENÁRIO DE FUNDO GRAMADO - RS ---
def obter_fundo_gramado_uri():
    for nome_arq in ["fundo_gramado.jpg", "fundo_gramado.jpeg", "fundo_gramado.png"]:
        if os.path.exists(nome_arq):
            ext = "png" if nome_arq.endswith(".png") else "jpeg"
            with open(nome_arq, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            return f"data:image/{ext};base64,{b64}"

    svg_gramado = (
        '<svg width="1600" height="900" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice" '
        'xmlns="http://www.w3.org/2000/svg">'
        '<defs>'
        '<linearGradient id="serraSky" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#090D16"/>'
        '<stop offset="38%" stop-color="#1E3A5F"/>'
        '<stop offset="72%" stop-color="#334155"/>'
        '<stop offset="100%" stop-color="#D97706"/>'
        '</linearGradient>'
        '<radialGradient id="serraGlow" cx="68%" cy="46%" r="48%">'
        '<stop offset="0%" stop-color="#FEF3C7" stop-opacity="0.92"/>'
        '<stop offset="45%" stop-color="#F59E0B" stop-opacity="0.35"/>'
        '<stop offset="100%" stop-color="#0F172A" stop-opacity="0"/>'
        '</radialGradient>'
        '<linearGradient id="lakeGrad" x1="0%" y1="0%" x2="0%" y2="100%">'
        '<stop offset="0%" stop-color="#064E3B"/>'
        '<stop offset="50%" stop-color="#0F172A"/>'
        '<stop offset="100%" stop-color="#020617"/>'
        '</linearGradient>'
        '</defs>'
        '<rect width="1600" height="900" fill="url(#serraSky)"/>'
        '<rect width="1600" height="900" fill="url(#serraGlow)"/>'
        '<path d="M0,520 L260,360 L540,480 L860,330 L1180,460 L1460,350 L1600,420 L1600,900 L0,900 Z" fill="#1E293B" opacity="0.72"/>'
        '<path d="M0,560 Q420,470 840,540 T1600,500 L1600,900 L0,900 Z" fill="#14532D" opacity="0.88"/>'
        '<path d="M0,635 Q450,610 900,640 T1600,625 L1600,900 L0,900 Z" fill="url(#lakeGrad)"/>'
        '<ellipse cx="1080" cy="700" rx="190" ry="18" fill="#FDE68A" opacity="0.18"/>'
        '<ellipse cx="1050" cy="745" rx="130" ry="12" fill="#F59E0B" opacity="0.15"/>'
        '<g transform="translate(120, 340)">'
        '<rect x="56" y="80" width="12" height="240" fill="#1C1917"/>'
        '<ellipse cx="62" cy="75" rx="68" ry="18" fill="#064E3B"/>'
        '<ellipse cx="32" cy="110" rx="44" ry="12" fill="#065F46"/>'
        '<ellipse cx="92" cy="108" rx="44" ry="12" fill="#065F46"/>'
        '</g>'
        '<g transform="translate(240, 390)">'
        '<rect x="46" y="65" width="10" height="210" fill="#1C1917"/>'
        '<ellipse cx="51" cy="60" rx="56" ry="15" fill="#064E3B"/>'
        '<ellipse cx="26" cy="90" rx="36" ry="10" fill="#047857"/>'
        '<ellipse cx="76" cy="88" rx="36" ry="10" fill="#047857"/>'
        '</g>'
        '<g transform="translate(45, 420)">'
        '<polygon points="45,0 10,190 80,190" fill="#052E16"/>'
        '<polygon points="45,45 4,230 86,230" fill="#064E3B"/>'
        '</g>'
        '<g transform="translate(1130, 375)">'
        '<rect x="35" y="135" width="68" height="145" fill="#FEF3C7"/>'
        '<polygon points="22,135 69,62 116,135" fill="#78350F"/>'
        '<line x1="35" y1="175" x2="103" y2="175" stroke="#451A03" stroke-width="5"/>'
        '<line x1="35" y1="220" x2="103" y2="220" stroke="#451A03" stroke-width="5"/>'
        '<line x1="69" y1="135" x2="69" y2="280" stroke="#451A03" stroke-width="5"/>'
        '<rect x="215" y="135" width="68" height="145" fill="#FEF3C7"/>'
        '<polygon points="202,135 249,62 296,135" fill="#78350F"/>'
        '<line x1="215" y1="175" x2="283" y2="175" stroke="#451A03" stroke-width="5"/>'
        '<line x1="215" y1="220" x2="283" y2="220" stroke="#451A03" stroke-width="5"/>'
        '<line x1="249" y1="135" x2="249" y2="280" stroke="#451A03" stroke-width="5"/>'
        '<rect x="95" y="155" width="128" height="36" fill="#78350F"/>'
        '<polygon points="88,155 159,112 230,155" fill="#92400E"/>'
        '<rect x="132" y="162" width="54" height="22" rx="4" fill="#FDE68A"/>'
        '</g>'
        '</svg>'
    )
    b64_gram = base64.b64encode(svg_gramado.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64_gram}"

logo_uri = obter_logo_data_uri()
gramado_uri = obter_fundo_gramado_uri()

# --- INJEÇÃO PWA (TELA CHEIA APPLE / ANDROID + ÍCONE N|R PERSONALIZADO) ---
def injetar_pwa_fullscreen(icon_data_uri, theme_hex="#0b3b60"):
    manifest_obj = {
        "name": "Portal Finanças N & R",
        "short_name": "Finanças N&R",
        "start_url": ".",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": theme_hex,
        "theme_color": theme_hex,
        "icons": [
            {
                "src": icon_data_uri,
                "sizes": "512x512",
                "type": "image/svg+xml",
                "purpose": "any maskable"
            }
        ]
    }
    manifest_b64 = base64.b64encode(json.dumps(manifest_obj).encode("utf-8")).decode("utf-8")
    manifest_href = f"data:application/manifest+json;base64,{manifest_b64}"

    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document;
            const head = doc.head;
            if (!head) return;

            function setMeta(name, content) {{
                let tag = head.querySelector('meta[name="' + name + '"]');
                if (!tag) {{
                    tag = doc.createElement('meta');
                    tag.setAttribute('name', name);
                    head.appendChild(tag);
                }}
                tag.setAttribute('content', content);
            }}

            function setLink(rel, href, sizes) {{
                let link = head.querySelector('link[rel="' + rel + '"]');
                if (!link) {{
                    link = doc.createElement('link');
                    link.setAttribute('rel', rel);
                    head.appendChild(link);
                }}
                link.setAttribute('href', href);
                if (sizes) link.setAttribute('sizes', sizes);
            }}

            setMeta('apple-mobile-web-app-capable', 'yes');
            setMeta('mobile-web-app-capable', 'yes');
            setMeta('apple-mobile-web-app-status-bar-style', 'black-translucent');
            setMeta('apple-mobile-web-app-title', 'Finanças N&R');
            setMeta('application-name', 'Finanças N&R');
            setMeta('theme-color', '{theme_hex}');

            setLink('apple-touch-icon', '{icon_data_uri}', '512x512');
            setLink('icon', '{icon_data_uri}', '512x512');
            setLink('manifest', '{manifest_href}');
        }})();
        </script>
        """,
        height=0,
        width=0
    )

# --- SCRIPT DE EFEITO ODÔMETRO NOS VALORES PRINCIPAIS ---
def injetar_odometro_js(ativo=True):
    if not ativo:
        return
    components.html(
        """
        <script>
        (function() {
            const doc = window.parent.document;
            function formatBRL(val) {
                const neg = val < 0;
                const absVal = Math.abs(val);
                const parts = absVal.toFixed(2).split('.');
                parts[0] = parts[0].replace(/\\B(?=(\\d{3})+(?!\\d))/g, ',');
                return (neg ? 'R$ -' : 'R$ ') + parts.join('.');
            }
            setTimeout(() => {
                const els = doc.querySelectorAll('.hero-value[data-target]');
                els.forEach(el => {
                    const target = parseFloat(el.getAttribute('data-target'));
                    if (isNaN(target)) return;
                    const duration = 680;
                    const start = performance.now();
                    function step(now) {
                        const p = Math.min((now - start) / duration, 1);
                        const eased = 1 - Math.pow(1 - p, 3);
                        el.textContent = formatBRL(target * eased);
                        if (p < 1) {
                            requestAnimationFrame(step);
                        } else {
                            el.textContent = formatBRL(target);
                        }
                    }
                    requestAnimationFrame(step);
                });
            }, 60);
        })();
        </script>
        """,
        height=0,
        width=0
    )

# --- GERADOR DE PDF EXECUTIVO MENSAL ---
def gerar_pdf_fechamento_mensal(
    filtro_mes_num, filtro_ano, usuario_atual,
    receitas_tot, despesas_tot, saldo_liq, taxa_poup, orcamento_tot,
    df_l_mes, df_metas
):
    from fpdf import FPDF

    def txt_latin1(s):
        return str(s).encode("latin-1", "replace").decode("latin-1")

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Cabeçalho Executivo
    pdf.set_fill_color(11, 59, 96)
    pdf.rect(0, 0, 210, 38, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_xy(14, 10)
    pdf.cell(0, 8, txt_latin1(f"PORTAL FINANÇAS N & R  •  FECHAMENTO {filtro_mes_num}/{filtro_ano}"), ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(14)
    pdf.cell(
        0, 6,
        txt_latin1(f"Relatório Executivo Patrimonial | Gerado por {usuario_atual} em {datetime.now().strftime('%d/%m/%Y %H:%M')}"),
        ln=True
    )

    # Bloco KPIs Principais
    pdf.set_y(46)
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, txt_latin1("1. RESUMO EXECUTIVO DO PERÍODO"), ln=True)
    pdf.ln(1)

    kpis = [
        ("Entradas Totais", f"R$ {receitas_tot:,.2f}"),
        ("Saídas Totais", f"R$ {despesas_tot:,.2f}"),
        ("Saldo Líquido", f"R$ {saldo_liq:,.2f}"),
        ("Taxa de Poupança", f"{taxa_poup:.1f}%"),
        ("Teto Orçamentário", f"R$ {orcamento_tot:,.2f}"),
        ("Aderência ao Teto", f"{(despesas_tot/orcamento_tot*100):.1f}%" if orcamento_tot > 0 else "N/A")
    ]
    pdf.set_font("Helvetica", "", 10)
    for i in range(0, len(kpis), 2):
        k1, v1 = kpis[i]
        k2, v2 = kpis[i + 1]
        pdf.set_fill_color(241, 245, 249)
        pdf.cell(90, 9, txt_latin1(f"  {k1}:  {v1}"), border=0, fill=True)
        pdf.cell(6, 9, "", border=0)
        pdf.cell(90, 9, txt_latin1(f"  {k2}:  {v2}"), border=0, fill=True, ln=True)
        pdf.ln(2)

    # Ranking de Categorias
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, txt_latin1("2. RANKING DE DESPESAS POR CATEGORIA"), ln=True)
    pdf.ln(1)

    if not df_l_mes.empty:
        df_desp = df_l_mes[df_l_mes["Tipo"].astype(str).str.strip() == "Despesa"]
        if not df_desp.empty:
            rank_cat = df_desp.groupby("Categoria")["Valor"].sum().sort_values(ascending=False)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.set_fill_color(226, 232, 240)
            pdf.cell(95, 8, txt_latin1("  Categoria"), fill=True)
            pdf.cell(45, 8, txt_latin1("Valor Gasto"), align="R", fill=True)
            pdf.cell(46, 8, txt_latin1("% das Saídas  "), align="R", fill=True, ln=True)

            pdf.set_font("Helvetica", "", 9.5)
            for cat, val in rank_cat.items():
                pct_c = (float(val) / despesas_tot * 100) if despesas_tot > 0 else 0.0
                pdf.cell(95, 7.5, txt_latin1(f"  {cat}"), border="B")
                pdf.cell(45, 7.5, txt_latin1(f"R$ {float(val):,.2f}"), border="B", align="R")
                pdf.cell(46, 7.5, txt_latin1(f"{pct_c:.1f}%  "), border="B", align="R", ln=True)
        else:
            pdf.set_font("Helvetica", "I", 10)
            pdf.cell(0, 7, txt_latin1("Nenhuma despesa registrada neste período."), ln=True)

    # Status das Reservas & Metas
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, txt_latin1("3. POSIÇÃO DAS RESERVAS PATRIMONIAIS & CARTÕES"), ln=True)
    pdf.ln(1)
    if not df_metas.empty:
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_fill_color(226, 232, 240)
        pdf.cell(75, 8, txt_latin1("  Item / Titular"), fill=True)
        pdf.cell(40, 8, txt_latin1("Atual"), align="R", fill=True)
        pdf.cell(40, 8, txt_latin1("Meta / Limite"), align="R", fill=True)
        pdf.cell(31, 8, txt_latin1("Progresso  "), align="R", fill=True, ln=True)

        pdf.set_font("Helvetica", "", 9.5)
        for _, rm in df_metas.iterrows():
            atu = float(rm["Valor_Atual"])
            lim = float(rm["Limite_ou_Meta"])
            pct_m = (atu / lim * 100) if lim > 0 else 0.0
            pdf.cell(75, 7.5, txt_latin1(f"  {rm['Item']} ({rm['Responsavel']})"), border="B")
            pdf.cell(40, 7.5, txt_latin1(f"R$ {atu:,.2f}"), border="B", align="R")
            pdf.cell(40, 7.5, txt_latin1(f"R$ {lim:,.2f}"), border="B", align="R")
            pdf.cell(31, 7.5, txt_latin1(f"{pct_m:.0f}%  "), border="B", align="R", ln=True)

    out = pdf.output(dest="S")
    if isinstance(out, str):
        return out.encode("latin-1")
    return bytes(out)

# --- ESTADOS INICIAIS ---
if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None
if "modo_privacidade" not in st.session_state:
    st.session_state.modo_privacidade = False
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False

def fmt_brl(valor):
    if st.session_state.modo_privacidade:
        return "R$ •••••"
    return f"R$ {float(valor):,.2f}"

# --- FUNÇÕES AUXILIARES DE DATA E TEXTO ---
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

def saudacao_por_horario(hora):
    if 5 <= hora < 12:
        return "Bom dia"
    elif 12 <= hora < 18:
        return "Boa tarde"
    return "Boa noite"

def periodo_do_dia(hora):
    if 5 <= hora < 12:
        return "manha"
    elif 12 <= hora < 18:
        return "tarde"
    return "noite"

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

# --- GERADOR DE ANEL CIRCULAR ESTILO APPLE WATCH (SVG) ---
def gerar_anel_apple_watch_svg(pct_real, responsavel="Ambos", tamanho=76, espessura=8, texto_centro=None, modo_claro_sobre_hero=False):
    pct_clamped = max(0.0, min(float(pct_real), 100.0))
    raio = (tamanho - espessura) / 2.0
    circunferencia = 2.0 * math.pi * raio
    offset = circunferencia * (1.0 - (pct_clamped / 100.0))
    centro = tamanho / 2.0

    if modo_claro_sobre_hero:
        c1, c2 = "#FFFFFF", "#E0F2FE"
        trilha = "rgba(255, 255, 255, 0.24)"
        cor_txt = "#FFFFFF"
        if pct_real > 100.0:
            c1, c2 = "#FDE68A", "#FCA5A5"
    else:
        if responsavel == "Roberto":
            c1, c2, trilha = "#38BDF8", "#1D4ED8", "rgba(56, 189, 248, 0.18)"
        elif responsavel == "Nathalia":
            c1, c2, trilha = "#E879F9", "#7C3AED", "rgba(192, 132, 252, 0.18)"
        else:
            c1, c2, trilha = "#FBBF24", "#D97706", "rgba(251, 191, 36, 0.20)"
        if pct_real >= 100.0:
            c1, c2 = "#34D399", "#059669"
        cor_txt = c1

    grad_id = f"grad_{responsavel}_{int(pct_clamped*10)}_{tamanho}_{int(modo_claro_sobre_hero)}"
    lbl_centro = texto_centro if texto_centro is not None else f"{int(round(pct_real))}%"

    svg = (
        f'<svg width="{tamanho}" height="{tamanho}" viewBox="0 0 {tamanho} {tamanho}" '
        'xmlns="http://www.w3.org/2000/svg" style="display:block; flex-shrink:0;">'
        '<defs>'
        f'<linearGradient id="{grad_id}" x1="0%" y1="0%" x2="100%" y2="100%">'
        f'<stop offset="0%" stop-color="{c1}"/>'
        f'<stop offset="100%" stop-color="{c2}"/>'
        '</linearGradient>'
        '</defs>'
        f'<circle cx="{centro}" cy="{centro}" r="{raio}" fill="none" stroke="{trilha}" stroke-width="{espessura}"/>'
        f'<circle cx="{centro}" cy="{centro}" r="{raio}" fill="none" stroke="url(#{grad_id})" '
        f'stroke-width="{espessura}" stroke-linecap="round" '
        f'stroke-dasharray="{circunferencia:.2f}" stroke-dashoffset="{offset:.2f}" '
        f'transform="rotate(-90 {centro} {centro})"/>'
        f'<text x="{centro}" y="{centro + 4}" text-anchor="middle" '
        f'font-family="Inter, sans-serif" font-size="{int(tamanho*0.22)}px" font-weight="800" fill="{cor_txt}">'
        f'{lbl_centro}</text>'
        '</svg>'
    )
    return svg

# --- DETECTOR AUTOMÁTICO DE ASSINATURAS & GASTOS FANTASMAS ---
def detectar_assinaturas_fantasmas(df_lanc_all, df_contas_all, data_hoje):
    if df_lanc_all.empty or "Data" not in df_lanc_all.columns:
        return []

    limite_90d = (data_hoje - timedelta(days=95)).strftime("%Y-%m-%d")
    df_rec = df_lanc_all[
        (df_lanc_all["Data"].astype(str).str.strip() >= limite_90d)
        & (df_lanc_all["Tipo"].astype(str).str.strip() == "Despesa")
    ].copy()

    if df_rec.empty:
        return []

    df_rec = df_rec[
        ~df_rec["Descricao"].astype(str).str.contains(r"\(\d+/\d+\)", regex=True, na=False)
        & ~df_rec["Descricao"].astype(str).str.startswith("Pgto:", na=False)
    ]

    contas_cadastradas = []
    if not df_contas_all.empty and "Conta" in df_contas_all.columns:
        contas_cadastradas = [
            re.sub(r"[^a-z0-9]", "", str(c).lower())
            for c in df_contas_all["Conta"].tolist()
            if str(c).strip()
        ]

    def normalizar_estab(desc):
        s = re.sub(r"\d+", "", str(desc).lower())
        s = re.sub(r"[^a-zà-ú\s]", " ", s)
        s = re.sub(r"\s+", " ", s).strip()
        return s

    df_rec["Chave_Estab"] = df_rec["Descricao"].apply(normalizar_estab)
    df_rec = df_rec[df_rec["Chave_Estab"].str.len() >= 3]

    alertas = []
    for chave, grupo in df_rec.groupby("Chave_Estab"):
        meses_distintos = grupo["Mes_Referencia"].astype(str).str.strip().nunique()
        if meses_distintos < 2:
            continue

        chave_compacta = chave.replace(" ", "")
        ja_cadastrada = any(
            (c_cad in chave_compacta or chave_compacta in c_cad)
            for c_cad in contas_cadastradas
            if len(c_cad) >= 3
        )
        if ja_cadastrada:
            continue

        grupo_ord = grupo.sort_values(by="Data", ascending=True)
        valores = [float(v) for v in grupo_ord["Valor"].tolist()]
        val_ant = valores[-2]
        val_ult = valores[-1]
        nome_exib = str(grupo_ord["Descricao"].iloc[-1]).strip()
        resp_exib = str(grupo_ord["Responsavel"].iloc[-1]).strip()

        if abs(val_ult - val_ant) <= 1.50:
            motivo = f"Assinatura recorrente ({meses_distintos} meses seguidos) fora das Contas Fixas"
            tipo_alerta = "Assinatura Não Mapeada"
        elif val_ult > val_ant:
            diff = val_ult - val_ant
            motivo = f"Reajuste silencioso: subiu de {fmt_brl(val_ant)} para {fmt_brl(val_ult)} (+{fmt_brl(diff)})"
            tipo_alerta = "Reajuste Detectado"
        else:
            motivo = f"Cobrança recorrente em {meses_distintos} meses distintos"
            tipo_alerta = "Recorrência Detectada"

        alertas.append({
            "nome": nome_exib,
            "valor": val_ult,
            "meses": meses_distintos,
            "responsavel": resp_exib,
            "motivo": motivo,
            "tipo": tipo_alerta
        })

    return sorted(alertas, key=lambda x: x["valor"], reverse=True)

# --- PARSER DE FRASE NATURAL (SMART INPUT) ---
def interpretar_frase_natural(frase, df_historico):
    texto = str(frase).strip()
    if not texto:
        return None

    parcelas = 1
    m_parc = re.search(r"\b(\d{1,2})\s*x\b", texto, flags=re.IGNORECASE)
    if m_parc:
        parcelas = max(1, min(int(m_parc.group(1)), 36))
        texto = re.sub(r"\b\d{1,2}\s*x\b", " ", texto, flags=re.IGNORECASE)

    pagamento = "Conta Conjunta"
    t_low = texto.lower()
    if any(p in t_low for p in ["credito", "crédito", "cartao", "cartão"]):
        pagamento = "Cartão Crédito"
        texto = re.sub(r"\b(cr[eé]dito|cart[aã]o)\b", " ", texto, flags=re.IGNORECASE)
    elif "pix" in t_low:
        pagamento = "Pix"
        texto = re.sub(r"\bpix\b", " ", texto, flags=re.IGNORECASE)
    elif any(p in t_low for p in ["debito", "débito"]):
        pagamento = "Débito"
        texto = re.sub(r"\bd[eé]bito\b", " ", texto, flags=re.IGNORECASE)

    tipo = "Despesa"
    if any(p in t_low for p in ["receita", "salario", "salário", "ganhei", "reembolso", "rendimento"]):
        tipo = "Receita"

    valor = 0.0
    m_val = re.search(r"(?:r\$\s*)?(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})|\d+(?:[.,]\d{1,2})?)", texto, flags=re.IGNORECASE)
    if m_val:
        raw_v = m_val.group(1)
        if "," in raw_v and "." in raw_v:
            raw_v = raw_v.replace(".", "").replace(",", ".")
        elif "," in raw_v:
            raw_v = raw_v.replace(",", ".")
        try:
            valor = float(raw_v)
        except ValueError:
            valor = 0.0
        texto = texto[:m_val.start()] + " " + texto[m_val.end():]

    descricao = re.sub(r"\s+", " ", texto).strip(" -–—•,.")
    if not descricao:
        descricao = "Lançamento Rápido"
    else:
        descricao = descricao[0].upper() + descricao[1:]

    categoria = "Salário/Renda" if tipo == "Receita" else "Outros"
    if not df_historico.empty and len(descricao) >= 3:
        corresp = df_historico[
            df_historico["Descricao"].astype(str).str.lower().str.contains(re.escape(descricao.lower()), na=False)
        ]
        if not corresp.empty:
            categoria = str(corresp["Categoria"].mode().iloc[0]).strip()
            if pagamento == "Conta Conjunta":
                pagamento = str(corresp["Forma_Pagamento"].mode().iloc[0]).strip()

    if categoria == "Outros" and tipo == "Despesa":
        d_low = descricao.lower()
        if any(k in d_low for k in ["mercado", "supermercado", "padaria", "cafe", "café", "acougue", "açougue", "hortifruti"]):
            categoria = "Alimentação"
        elif any(k in d_low for k in ["almoco", "almoço", "jantar", "outback", "ifood", "restaurante", "pizza", "lanche", "cinema", "bar"]):
            categoria = "Restaurante/Lazer"
        elif any(k in d_low for k in ["uber", "posto", "combustivel", "combustível", "gasolina", "estacionamento", "pedagio", "pedágio"]):
            categoria = "Transporte"
        elif any(k in d_low for k in ["farmacia", "farmácia", "medico", "médico", "consulta", "exame", "dentista"]):
            categoria = "Saúde"
        elif any(k in d_low for k in ["condominio", "condomínio", "luz", "agua", "água", "internet", "aluguel", "energia"]):
            categoria = "Moradia"
        elif any(k in d_low for k in ["netflix", "spotify", "disney", "max", "assinatura", "canva", "chatgpt"]):
            categoria = "Assinaturas"

    return {
        "descricao": descricao,
        "valor": valor,
        "categoria": categoria,
        "pagamento": pagamento,
        "parcelas": parcelas,
        "tipo": tipo
    }

# --- EXTRATOR DE COMPROVANTE PIX / NOTA FISCAL (OCR) ---
def extrair_dados_comprovante(uploaded_file):
    resultado = {
        "descricao": "Comprovante Pix / Nota",
        "valor": 0.0,
        "data": datetime.now().date(),
        "pagamento": "Pix",
        "ocr_ativo": False
    }
    try:
        from PIL import Image
        import pytesseract
        img = Image.open(uploaded_file)
        texto_ocr = pytesseract.image_to_string(img, lang="por")
        resultado["ocr_ativo"] = True

        vals = re.findall(r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2})", texto_ocr)
        if vals:
            nums = [float(v.replace(".", "").replace(",", ".")) for v in vals]
            resultado["valor"] = max(nums)

        m_dt = re.search(r"(\d{2})/(\d{2})/(20\d{2})", texto_ocr)
        if m_dt:
            resultado["data"] = datetime(int(m_dt.group(3)), int(m_dt.group(2)), int(m_dt.group(1))).date()

        for linha in texto_ocr.splitlines():
            l_clean = linha.strip()
            if any(k in l_clean.lower() for k in ["para ", "recebedor", "favorecido", "estabelecimento", "nome"]):
                partes = l_clean.split(":")
                if len(partes) > 1 and len(partes[1].strip()) > 2:
                    resultado["descricao"] = partes[1].strip()[:45]
                    break
    except Exception:
        pass
    return resultado

# --- DEFINIÇÃO DA PALETA DE CORES ---
def obter_tema_usuario(usuario, dark=False, hora_atual=12):
    periodo = periodo_do_dia(hora_atual)

    if dark:
        if usuario == "Nathalia":
            prim = "#A78BFA"
            esc = "#7C3AED"
            h_dia = "linear-gradient(135deg, #8B5CF6 0%, #5B21B6 100%)"
            h_mes = "linear-gradient(135deg, #6D28D9 0%, #3B0764 100%)"
            w_grad = "linear-gradient(180deg, rgba(167, 139, 250, 0.72) 0%, rgba(109, 40, 217, 0.92) 100%)"
            wave = "#C4B5FD"
            tag_bg = "rgba(139, 92, 246, 0.22)"
            tag_txt = "#DDD6FE"
            nav_act = "rgba(139, 92, 246, 0.92)"
        else:
            prim = "#60A5FA"
            esc = "#1D4ED8"
            h_dia = "linear-gradient(135deg, #1E40AF 0%, #0b3b60 100%)"
            h_mes = "linear-gradient(135deg, #0b3b60 0%, #061326 100%)"
            w_grad = "linear-gradient(180deg, rgba(59, 130, 246, 0.72) 0%, rgba(11, 59, 96, 0.92) 100%)"
            wave = "#93C5FD"
            tag_bg = "rgba(59, 130, 246, 0.22)"
            tag_txt = "#BFDBFE"
            nav_act = "rgba(37, 99, 235, 0.92)"

        return {
            "bg_grad": "radial-gradient(circle at 15% 10%, #1E293B 0%, #090D16 55%, #050811 100%)",
            "text_main": "#F8FAFC",
            "text_muted": "#CBD5E1",
            "card_bg": "rgba(30, 41, 59, 0.78)",
            "card_border": "rgba(148, 163, 184, 0.26)",
            "row_border": "rgba(148, 163, 184, 0.14)",
            "kicker": prim,
            "date_color": "#CBD5E1",
            "hero_dia": h_dia,
            "hero_mes": h_mes,
            "hero_shadow": "rgba(0, 0, 0, 0.52)",
            "water_border": "rgba(148, 163, 184, 0.26)",
            "water_shadow": "rgba(0, 0, 0, 0.42)",
            "water_grad": w_grad,
            "wave_color": wave,
            "water_footer_bg": "rgba(15, 23, 42, 0.88)",
            "water_footer_text": "#F8FAFC",
            "primaria": prim,
            "escura": esc,
            "tag_bg": tag_bg,
            "tag_text": tag_txt,
            "btn_bg": "rgba(30, 41, 59, 0.88)",
            "btn_border": "rgba(148, 163, 184, 0.32)",
            "btn_hover_bg": "rgba(51, 65, 85, 0.96)",
            "nav_bg": "rgba(15, 23, 42, 0.82)",
            "nav_border": "rgba(148, 163, 184, 0.28)",
            "nav_active": nav_act,
            "theme_hex": "#090D16",
            "skel_base": "rgba(51, 65, 85, 0.55)",
            "skel_shine": "rgba(148, 163, 184, 0.22)"
        }

    if usuario == "Roberto":
        if periodo == "manha":
            bg_dyn = "radial-gradient(circle at 12% 0%, #E0F2FE 0%, #F4F7FB 50%, #E2E8F0 100%)"
            h_dia_dyn = "linear-gradient(135deg, #2563EB 0%, #0b3b60 100%)"
            h_mes_dyn = "linear-gradient(135deg, #0b3b60 0%, #0F172A 100%)"
        elif periodo == "tarde":
            bg_dyn = "radial-gradient(circle at 85% 5%, #DBEAFE 0%, #F1F5F9 52%, #E2E8F0 100%)"
            h_dia_dyn = "linear-gradient(135deg, #164e80 0%, #0b3b60 100%)"
            h_mes_dyn = "linear-gradient(135deg, #0b3b60 0%, #071d36 100%)"
        else:
            bg_dyn = "radial-gradient(circle at 50% 0%, #CBD5E1 0%, #E2E8F0 52%, #CBD5E1 100%)"
            h_dia_dyn = "linear-gradient(135deg, #0b3b60 0%, #071d36 100%)"
            h_mes_dyn = "linear-gradient(135deg, #071d36 0%, #030B17 100%)"

        return {
            "bg_grad": bg_dyn,
            "text_main": "#0F172A",
            "text_muted": "#475569",
            "card_bg": "rgba(255, 255, 255, 0.78)",
            "card_border": "rgba(255, 255, 255, 0.92)",
            "row_border": "rgba(203, 213, 225, 0.65)",
            "kicker": "#0b3b60",
            "date_color": "#334155",
            "hero_dia": h_dia_dyn,
            "hero_mes": h_mes_dyn,
            "hero_shadow": "rgba(7, 29, 54, 0.24)",
            "water_border": "rgba(255, 255, 255, 0.92)",
            "water_shadow": "rgba(7, 29, 54, 0.10)",
            "water_grad": "linear-gradient(180deg, rgba(59, 130, 246, 0.68) 0%, rgba(11, 59, 96, 0.92) 100%)",
            "wave_color": "#60A5FA",
            "water_footer_bg": "rgba(255, 255, 255, 0.90)",
            "water_footer_text": "#0F172A",
            "primaria": "#0b3b60",
            "escura": "#071d36",
            "tag_bg": "#E0E7FF",
            "tag_text": "#0b3b60",
            "btn_bg": "rgba(255, 255, 255, 0.88)",
            "btn_border": "#CBD5E1",
            "btn_hover_bg": "#E2E8F0",
            "nav_bg": "rgba(255, 255, 255, 0.78)",
            "nav_border": "rgba(11, 59, 96, 0.18)",
            "nav_active": "rgba(11, 59, 96, 0.94)",
            "theme_hex": "#0b3b60",
            "skel_base": "rgba(203, 213, 225, 0.65)",
            "skel_shine": "rgba(255, 255, 255, 0.75)"
        }
    elif usuario == "Nathalia":
        if periodo == "manha":
            bg_dyn = "radial-gradient(circle at 15% 0%, #FCE7F3 0%, #F8F5FF 50%, #EDE9FE 100%)"
            h_dia_dyn = "linear-gradient(135deg, #A855F7 0%, #7C3AED 100%)"
            h_mes_dyn = "linear-gradient(135deg, #7C3AED 0%, #4C1D95 100%)"
        elif periodo == "tarde":
            bg_dyn = "radial-gradient(circle at 85% 5%, #F3E8FF 0%, #F6F4FA 52%, #EDE9FE 100%)"
            h_dia_dyn = "linear-gradient(135deg, #9333EA 0%, #6D28D9 100%)"
            h_mes_dyn = "linear-gradient(135deg, #7C3AED 0%, #4C1D95 100%)"
        else:
            bg_dyn = "radial-gradient(circle at 50% 0%, #DDD6FE 0%, #EDE9FE 52%, #DDD6FE 100%)"
            h_dia_dyn = "linear-gradient(135deg, #6D28D9 0%, #4C1D95 100%)"
            h_mes_dyn = "linear-gradient(135deg, #4C1D95 0%, #2E1065 100%)"

        return {
            "bg_grad": bg_dyn,
            "text_main": "#1E1B4B",
            "text_muted": "#5B21B6",
            "card_bg": "rgba(255, 255, 255, 0.78)",
            "card_border": "rgba(255, 255, 255, 0.92)",
            "row_border": "rgba(221, 214, 254, 0.70)",
            "kicker": "#6D28D9",
            "date_color": "#5B21B6",
            "hero_dia": h_dia_dyn,
            "hero_mes": h_mes_dyn,
            "hero_shadow": "rgba(109, 40, 217, 0.24)",
            "water_border": "rgba(255, 255, 255, 0.92)",
            "water_shadow": "rgba(109, 40, 217, 0.10)",
            "water_grad": "linear-gradient(180deg, rgba(196, 181, 253, 0.78) 0%, rgba(124, 58, 237, 0.92) 100%)",
            "wave_color": "#C4B5FD",
            "water_footer_bg": "rgba(255, 255, 255, 0.90)",
            "water_footer_text": "#1E1B4B",
            "primaria": "#6D28D9",
            "escura": "#4C1D95",
            "tag_bg": "#EDE9FE",
            "tag_text": "#5B21B6",
            "btn_bg": "rgba(255, 255, 255, 0.88)",
            "btn_border": "#DDD6FE",
            "btn_hover_bg": "#EDE9FE",
            "nav_bg": "rgba(255, 255, 255, 0.78)",
            "nav_border": "rgba(124, 58, 237, 0.18)",
            "nav_active": "rgba(109, 40, 217, 0.94)",
            "theme_hex": "#6D28D9",
            "skel_base": "rgba(221, 214, 254, 0.65)",
            "skel_shine": "rgba(255, 255, 255, 0.75)"
        }
    else:
        return {
            "bg_grad": "linear-gradient(180deg, #F8F7F4 0%, #EFECE6 100%)",
            "text_main": "#1F1B24",
            "text_muted": "#57534E",
            "card_bg": "rgba(255, 255, 255, 0.82)",
            "card_border": "rgba(255, 255, 255, 0.92)",
            "row_border": "#F5F5F4",
            "kicker": "#9A7420",
            "date_color": "#57534E",
            "hero_dia": "linear-gradient(135deg, #C59B27 0%, #9A7420 100%)",
            "hero_mes": "linear-gradient(135deg, #9A7420 0%, #715314 100%)",
            "hero_shadow": "rgba(154, 116, 32, 0.24)",
            "water_border": "rgba(255, 255, 255, 0.92)",
            "water_shadow": "rgba(154, 116, 32, 0.10)",
            "water_grad": "linear-gradient(180deg, rgba(212, 175, 55, 0.72) 0%, rgba(154, 116, 32, 0.90) 100%)",
            "wave_color": "#E5C158",
            "water_footer_bg": "rgba(255, 255, 255, 0.92)",
            "water_footer_text": "#1F1B24",
            "primaria": "#9A7420",
            "escura": "#715314",
            "tag_bg": "#FEF3C7",
            "tag_text": "#92400E",
            "btn_bg": "#FFFFFF",
            "btn_border": "#E5D5B0",
            "btn_hover_bg": "#FEF3C7",
            "nav_bg": "rgba(255, 255, 255, 0.82)",
            "nav_border": "rgba(184, 137, 40, 0.18)",
            "nav_active": "rgba(154, 116, 32, 0.94)",
            "theme_hex": "#9A7420",
            "skel_base": "rgba(229, 213, 176, 0.65)",
            "skel_shine": "rgba(255, 255, 255, 0.75)"
        }

hoje = datetime.now()
tema = obter_tema_usuario(st.session_state.usuario_logado, st.session_state.dark_mode, hoje.hour)
injetar_pwa_fullscreen(logo_uri, tema["theme_hex"])

# ==============================================================================
# TELA DE ACESSO / SENHA
# ==============================================================================
if st.session_state.usuario_logado is None:
    st.markdown(f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Playfair+Display:wght@600;700&display=swap');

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

    @keyframes serraPan {{
        0% {{ background-position: 48% 50%; }}
        50% {{ background-position: 52% 48%; }}
        100% {{ background-position: 48% 50%; }}
    }}

    @keyframes mistDrift {{
        0% {{ transform: translateX(-6%) translateY(0px); opacity: 0.30; }}
        50% {{ transform: translateX(6%) translateY(-8px); opacity: 0.52; }}
        100% {{ transform: translateX(-6%) translateY(0px); opacity: 0.30; }}
    }}

    @keyframes natalFloat {{
        0% {{ transform: translateY(0px) scale(0.85); opacity: 0.2; }}
        50% {{ transform: translateY(-28px) scale(1.2); opacity: 0.95; }}
        100% {{ transform: translateY(-56px) scale(0.85); opacity: 0.1; }}
    }}

    .stApp {{
        background-image:
            linear-gradient(180deg, rgba(9, 13, 22, 0.32) 0%, rgba(15, 23, 42, 0.65) 100%),
            url("{gramado_uri}") !important;
        background-size: 108% 108% !important;
        background-position: 50% 50% !important;
        background-repeat: no-repeat !important;
        background-attachment: fixed !important;
        animation: serraPan 22s ease-in-out infinite !important;
        font-family: 'Inter', sans-serif;
    }}

    .gramado-mist-layer {{
        position: fixed;
        bottom: -20px;
        left: -10%;
        width: 120%;
        height: 36vh;
        background: radial-gradient(ellipse at center, rgba(226, 232, 240, 0.26) 0%, rgba(148, 163, 184, 0.08) 55%, transparent 80%);
        filter: blur(22px);
        pointer-events: none;
        z-index: 0;
        animation: mistDrift 14s ease-in-out infinite;
    }}

    .natal-luz-particles {{
        position: fixed;
        inset: 0;
        pointer-events: none;
        z-index: 0;
        overflow: hidden;
    }}
    .nl-spark {{
        position: absolute;
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: radial-gradient(circle, #FEF3C7 0%, #F59E0B 60%, transparent 100%);
        box-shadow: 0 0 12px 3px rgba(251, 191, 36, 0.75);
        animation: natalFloat 6s ease-in-out infinite;
    }}

    .block-container {{
        position: relative !important;
        z-index: 2 !important;
        padding-top: 6vh !important;
        padding-bottom: 2rem !important;
        max-width: 440px !important;
        margin: 0 auto !important;
    }}

    div[data-testid="stForm"] {{
        background: rgba(255, 255, 255, 0.94) !important;
        backdrop-filter: blur(20px) saturate(160%) !important;
        -webkit-backdrop-filter: blur(20px) saturate(160%) !important;
        border-radius: 26px !important;
        padding: 28px 24px 24px 24px !important;
        border: 1.5px solid rgba(255, 255, 255, 0.96) !important;
        box-shadow: 0 22px 50px rgba(15, 23, 42, 0.42) !important;
    }}

    div[data-testid="stForm"] label p {{
        color: #0F172A !important;
        font-weight: 700 !important;
        font-size: 13px !important;
    }}

    div[data-testid="stForm"] div[role="radiogroup"] {{
        display: flex !important;
        flex-direction: row !important;
        gap: 10px !important;
        width: 100% !important;
        margin-top: 4px !important;
        margin-bottom: 6px !important;
    }}

    div[data-testid="stForm"] div[role="radiogroup"] > label {{
        flex: 1 1 0 !important;
        background-color: #FFFFFF !important;
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 14px !important;
        padding: 10px 12px !important;
        margin: 0 !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.06) !important;
        transition: all 0.15s ease !important;
    }}

    div[data-testid="stForm"] div[role="radiogroup"] > label p {{
        color: #0F172A !important;
        -webkit-text-fill-color: #0F172A !important;
        font-weight: 800 !important;
        font-size: 14px !important;
        opacity: 1 !important;
    }}

    div[data-testid="stForm"] div[role="radiogroup"] > label:has(input:checked) {{
        background-color: #DBEAFE !important;
        border: 2px solid #0b3b60 !important;
        box-shadow: 0 4px 12px rgba(11, 59, 96, 0.18) !important;
    }}

    div[data-testid="stForm"] div[role="radiogroup"] > label:has(input:checked) p {{
        color: #0b3b60 !important;
        -webkit-text-fill-color: #0b3b60 !important;
        font-weight: 900 !important;
    }}

    div[data-testid="stForm"] div[data-baseweb="input"] > div {{
        background-color: #FFFFFF !important;
        border: 1.5px solid #94A3B8 !important;
        border-radius: 14px !important;
        min-height: 46px !important;
    }}
    div[data-testid="stForm"] div[data-baseweb="input"] input {{
        color: #0F172A !important;
        -webkit-text-fill-color: #0F172A !important;
        font-weight: 700 !important;
        font-size: 15px !important;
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
    <div class="gramado-mist-layer"></div>
    <div class="natal-luz-particles">
        <span class="nl-spark" style="left:12%; top:72%; animation-delay:0.0s; animation-duration:5.5s;"></span>
        <span class="nl-spark" style="left:22%; top:64%; animation-delay:1.2s; animation-duration:6.8s;"></span>
        <span class="nl-spark" style="left:34%; top:78%; animation-delay:2.4s; animation-duration:5.9s;"></span>
        <span class="nl-spark" style="left:66%; top:74%; animation-delay:0.8s; animation-duration:6.2s;"></span>
        <span class="nl-spark" style="left:78%; top:62%; animation-delay:1.9s; animation-duration:5.4s;"></span>
        <span class="nl-spark" style="left:86%; top:76%; animation-delay:3.1s; animation-duration:6.6s;"></span>
    </div>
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
        user_input = st.radio(
            "Quem vai entrar?",
            list(usuarios_validos.keys()),
            horizontal=True
        )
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
# CSS DO PORTAL LOGADO
# ==============================================================================
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Playfair+Display:wght@600;700&display=swap');

* {{ box-sizing: border-box; }}

.stApp {{
    background: {tema["bg_grad"]};
    color: {tema["text_main"]};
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

label p, .stSelectbox label p, .stTextInput label p, .stNumberInput label p, .stDateInput label p, .stRadio label p {{
    color: {tema["text_main"]} !important;
}}

/* --- TIPOGRAFIA TABULAR --- */
.tabular-num,
.hero-value,
.hero-sub,
.hero-micro-bar,
.water-numbers,
.water-footer,
.bank-tx-amount,
.bank-day-header,
svg text {{
    font-variant-numeric: tabular-nums !important;
    font-feature-settings: "tnum" 1, "cv05" 1 !important;
}}

/* --- ANIMAÇÕES & SKELETON LOADING --- */
@keyframes cardFadeUp {{
    0% {{ opacity: 0; transform: translateY(10px); }}
    100% {{ opacity: 1; transform: translateY(0); }}
}}

@keyframes cloudPulse {{
    0%, 100% {{ transform: scale(1); opacity: 1; box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.55); }}
    50% {{ transform: scale(1.15); opacity: 0.85; box-shadow: 0 0 0 5px rgba(16, 185, 129, 0); }}
}}

@keyframes skeletonShimmer {{
    0% {{ background-position: -200% 0; }}
    100% {{ background-position: 200% 0; }}
}}

.skel-box {{
    border-radius: 22px;
    background: linear-gradient(90deg, {tema["skel_base"]} 25%, {tema["skel_shine"]} 50%, {tema["skel_base"]} 75%);
    background-size: 200% 100%;
    animation: skeletonShimmer 1.3s infinite linear;
}}

/* --- STATUS CLOUD SYNC --- */
.cloud-sync-pill {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 9px;
    border-radius: 999px;
    background: {tema["card_bg"]};
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid {tema["card_border"]};
    font-size: 10px;
    font-weight: 700;
    color: {tema["text_muted"]};
    margin-top: 4px;
    letter-spacing: 0.3px;
}}
.cloud-sync-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background-color: #10B981;
    display: inline-block;
    animation: cloudPulse 2.4s infinite ease-in-out;
}}

/* --- CABEÇALHO --- */
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) {{
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    justify-content: space-between !important;
    align-items: center !important;
    width: 100% !important;
    margin-bottom: 12px !important;
    padding: 4px 2px !important;
    gap: 6px !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(1) {{
    flex: 1 1 auto !important;
    min-width: 0 !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(2),
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(3) {{
    flex: 0 0 40px !important;
    width: 40px !important;
    min-width: 40px !important;
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(4) {{
    flex: 0 0 62px !important;
    width: 62px !important;
    min-width: 62px !important;
    display: flex !important;
    justify-content: flex-end !important;
    align-items: center !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) div[data-testid="element-container"]:has(#header-row-marker) {{
    display: none !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(2) button,
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(3) button {{
    width: 38px !important;
    min-width: 38px !important;
    max-width: 38px !important;
    height: 38px !important;
    min-height: 38px !important;
    border-radius: 50% !important;
    padding: 0 !important;
    background: {tema["btn_bg"]} !important;
    backdrop-filter: blur(12px) !important;
    border: 1px solid {tema["btn_border"]} !important;
    box-shadow: 0 4px 10px rgba(0, 0, 0, 0.12) !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(4) button {{
    width: 60px !important;
    min-width: 60px !important;
    max-width: 60px !important;
    height: 60px !important;
    min-height: 60px !important;
    border-radius: 50% !important;
    padding: 0 !important;
    border: 1.5px solid #C59B27 !important;
    box-shadow: 0 4px 12px rgba(180, 134, 43, 0.25) !important;
    background-color: #FFFFFF !important;
    background-image: url("{logo_uri}") !important;
    background-size: cover !important;
    background-position: center !important;
    background-repeat: no-repeat !important;
    cursor: pointer !important;
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1) !important;
}}
div[data-testid="stHorizontalBlock"]:has(#header-row-marker) > div:nth-child(4) button:hover {{
    transform: scale(1.06) !important;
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
    font-size: 25px;
    font-weight: 700;
    color: {tema["text_main"]};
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
    color: {tema["text_main"]};
    margin-bottom: 12px;
}}

/* --- CALENDÁRIO VISUAL DE VENCIMENTOS --- */
.cal-grid {{
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 6px;
    margin-top: 10px;
}}
.cal-dow {{
    text-align: center;
    font-size: 10px;
    font-weight: 800;
    color: {tema["text_muted"]};
    padding-bottom: 4px;
}}
.cal-cell {{
    border-radius: 12px;
    padding: 6px 4px;
    min-height: 46px;
    background: rgba(148, 163, 184, 0.12);
    border: 1px solid {tema["row_border"]};
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
}}
.cal-today {{
    border: 2px solid {tema["primaria"]} !important;
    background: {tema["tag_bg"]} !important;
}}
.cal-dot-row {{
    display: flex;
    gap: 3px;
    flex-wrap: wrap;
    justify-content: center;
}}
.cal-dot {{
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
}}

/* --- EXTRATO BANCÁRIO & COMPROVANTE (BOTTOM SHEET / RECIBO) --- */
.bank-day-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 10px 6px 6px 6px;
    margin-top: 6px;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.6px;
    color: {tema["text_muted"]};
    text-transform: uppercase;
}}
.bank-ledger-card {{
    background-color: {tema["card_bg"]};
    backdrop-filter: blur(18px) saturate(155%);
    -webkit-backdrop-filter: blur(18px) saturate(155%);
    border-radius: 20px;
    padding: 4px 16px;
    box-shadow: 0 8px 24px {tema["water_shadow"]};
    border: 1.5px solid {tema["card_border"]};
    margin-bottom: 10px;
    animation: cardFadeUp 0.35s cubic-bezier(0.22, 1, 0.36, 1) both;
}}
.bank-tx-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 13px 0 13px 10px;
    border-bottom: 1px solid {tema["row_border"]};
    gap: 10px;
    border-left: 3.5px solid transparent;
    transition: background-color 0.18s ease, transform 0.18s ease;
}}
.bank-tx-row:hover {{
    transform: translateX(2px);
}}
.bank-tx-row:last-child {{
    border-bottom: none;
}}
.tx-border-roberto {{ border-left-color: #0b3b60 !important; }}
.tx-border-nathalia {{ border-left-color: #6D28D9 !important; }}
.tx-border-ambos {{ border-left-color: #B88928 !important; }}

.tx-avatar-stack {{
    position: relative;
    width: 40px;
    height: 40px;
    flex-shrink: 0;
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
}}
.tx-owner-badge {{
    position: absolute;
    bottom: -2px;
    right: -2px;
    min-width: 18px;
    height: 18px;
    padding: 0 4px;
    border-radius: 999px;
    font-size: 9.5px;
    font-weight: 900;
    color: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: center;
    border: 1.5px solid #FFFFFF;
    box-shadow: 0 2px 5px rgba(0, 0, 0, 0.22);
}}
.badge-roberto {{ background: linear-gradient(135deg, #1D4ED8 0%, #0b3b60 100%); }}
.badge-nathalia {{ background: linear-gradient(135deg, #9333EA 0%, #6D28D9 100%); }}
.badge-ambos {{ background: linear-gradient(135deg, #D97706 0%, #9A7420 100%); }}

.bank-tx-info {{
    flex: 1 1 auto;
    min-width: 0;
}}
.bank-tx-title {{
    font-size: 14px;
    font-weight: 700;
    color: {tema["text_main"]};
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.bank-tx-sub {{
    font-size: 11.5px;
    color: {tema["text_muted"]};
    margin-top: 2px;
}}
.bank-tx-amount {{
    font-size: 14.5px;
    font-weight: 800;
    white-space: nowrap;
    text-align: right;
}}

/* --- RECIBO ESTILIZADO (COMPROVANTE DIGITAL) --- */
.receipt-sheet {{
    background: linear-gradient(180deg, rgba(254, 252, 232, 0.96) 0%, rgba(255, 255, 255, 0.96) 100%);
    color: #0F172A;
    border-radius: 20px;
    padding: 18px 20px;
    border: 1.5px dashed #C59B27;
    box-shadow: 0 12px 28px rgba(15, 23, 42, 0.16);
    margin-bottom: 12px;
    animation: cardFadeUp 0.28s cubic-bezier(0.22, 1, 0.36, 1) both;
}}
.receipt-row {{
    display: flex;
    justify-content: space-between;
    padding: 6px 0;
    border-bottom: 1px dotted #CBD5E1;
    font-size: 12.5px;
}}
.receipt-row:last-child {{
    border-bottom: none;
}}

/* --- DETECTOR DE ASSINATURAS --- */
.ghost-alert-card {{
    background: linear-gradient(135deg, rgba(254, 243, 199, 0.94) 0%, rgba(253, 230, 138, 0.92) 100%);
    backdrop-filter: blur(14px);
    border: 1.5px solid #F59E0B;
    border-left: 6px solid #D97706;
    border-radius: 20px;
    padding: 14px 18px;
    margin-bottom: 12px;
    color: #451A03;
    box-shadow: 0 8px 22px rgba(217, 119, 6, 0.18);
    animation: cardFadeUp 0.35s cubic-bezier(0.22, 1, 0.36, 1) both;
}}
.ghost-item-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 0;
    border-bottom: 1px dashed rgba(180, 83, 9, 0.25);
    gap: 10px;
}}
.ghost-item-row:last-child {{
    border-bottom: none;
    padding-bottom: 0;
}}

/* --- CARTÃO DE CRÉDITO FÍSICO --- */
.physical-cc-card {{
    border-radius: 22px;
    padding: 20px 22px;
    color: #FFFFFF;
    position: relative;
    overflow: hidden;
    box-shadow: 0 14px 30px rgba(0, 0, 0, 0.25);
    margin-bottom: 10px;
    border: 1px solid rgba(255, 255, 255, 0.22);
    animation: cardFadeUp 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease;
}}
.physical-cc-card:hover {{
    transform: translateY(-3px) scale(1.01);
    box-shadow: 0 20px 38px rgba(0, 0, 0, 0.32);
}}
.cc-roberto {{ background: linear-gradient(135deg, #0F172A 0%, #0b3b60 55%, #1E3A8A 100%); }}
.cc-nathalia {{ background: linear-gradient(135deg, #2E1065 0%, #6D28D9 55%, #9333EA 100%); }}
.cc-ambos {{ background: linear-gradient(135deg, #1C1917 0%, #78350F 55%, #B45309 100%); }}

/* --- SELO CONQUISTA & CARIMBO --- */
.badge-conquista {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    background: linear-gradient(135deg, rgba(254, 243, 199, 0.96) 0%, rgba(253, 230, 138, 0.96) 100%);
    backdrop-filter: blur(12px);
    border: 1.5px solid #D97706;
    border-radius: 14px;
    padding: 8px 14px;
    margin-bottom: 12px;
    color: #78350F;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.4px;
    box-shadow: 0 4px 14px rgba(217, 119, 6, 0.18);
}}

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
    background: rgba(254, 226, 226, 0.96);
    box-shadow: 0 6px 20px rgba(220, 38, 38, 0.25);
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

/* --- CARTÕES HERO & WATER --- */
.hero-card {{
    border-radius: 22px;
    padding: 16px 14px;
    color: #FFFFFF;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 124px;
    border: 1px solid rgba(255, 255, 255, 0.28);
    box-shadow: 0 10px 24px {tema["hero_shadow"]};
    animation: cardFadeUp 0.35s cubic-bezier(0.22, 1, 0.36, 1) both;
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease;
}}
.hero-card:hover {{
    transform: translateY(-3px) scale(1.01);
    box-shadow: 0 16px 32px {tema["hero_shadow"]};
}}
.hero-dia {{ background: {tema["hero_dia"]}; }}
.hero-mes {{ background: {tema["hero_mes"]}; }}
.hero-estourado {{
    background: linear-gradient(135deg, #EF4444 0%, #B91C1C 100%) !important;
    box-shadow: 0 10px 24px rgba(220, 38, 38, 0.28) !important;
}}
.hero-top-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
}}
.hero-label {{
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.7px;
    text-transform: uppercase;
    opacity: 0.95;
}}
.hero-value {{
    font-size: 21px;
    font-weight: 800;
    margin: 4px 0 2px 0;
    line-height: 1.1;
    letter-spacing: -0.3px;
}}
.hero-sub {{
    font-size: 11px;
    font-weight: 600;
    opacity: 0.92;
}}
.hero-micro-bar {{
    margin-top: 10px;
    padding-top: 7px;
    border-top: 1px solid rgba(255, 255, 255, 0.18);
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 10.5px;
    font-weight: 700;
    opacity: 0.95;
}}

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
    background-color: {tema["card_bg"]};
    backdrop-filter: blur(18px) saturate(160%);
    -webkit-backdrop-filter: blur(18px) saturate(160%);
    border-radius: 24px;
    height: 225px;
    padding: 16px 12px;
    box-shadow: 0 10px 26px {tema["water_shadow"]};
    border: 1.5px solid {tema["water_border"]};
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    animation: cardFadeUp 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease;
}}
.water-card:hover {{
    transform: translateY(-3px) scale(1.01);
    box-shadow: 0 16px 34px {tema["water_shadow"]};
}}
.water-header {{
    position: relative;
    z-index: 4;
    text-align: center;
    width: 100%;
}}
.water-title {{
    font-size: 14px;
    font-weight: 800;
    color: {tema["text_main"]};
    display: block;
}}
.water-numbers {{
    font-size: 11.5px;
    font-weight: 600;
    color: {tema["text_muted"]};
    display: block;
    margin-top: 3px;
}}
.water-numbers strong {{ font-size: 13.5px; font-weight: 800; color: {tema["primaria"]}; }}
.water-footer {{
    position: relative;
    z-index: 4;
    text-align: center;
    font-size: 11px;
    font-weight: 800;
    color: {tema["water_footer_text"]};
    background: {tema["water_footer_bg"]};
    backdrop-filter: blur(8px);
    padding: 5px 12px;
    border-radius: 999px;
    border: 1px solid {tema["card_border"]};
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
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
    background-color: {tema["card_bg"]};
    backdrop-filter: blur(18px) saturate(155%);
    -webkit-backdrop-filter: blur(18px) saturate(155%);
    color: {tema["text_main"]};
    border-radius: 22px;
    padding: 16px 18px;
    box-shadow: 0 8px 24px {tema["water_shadow"]};
    border: 1.5px solid {tema["card_border"]};
    margin-bottom: 12px;
    animation: cardFadeUp 0.35s cubic-bezier(0.22, 1, 0.36, 1) both;
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease;
}}
.white-card:hover {{
    transform: translateY(-2px);
}}
.card-accent-theme {{ border-left: 5px solid {tema["primaria"]}; }}
.card-accent-green {{ border-left: 5px solid #10B981; opacity: 0.92; }}
.card-accent-amber {{ border-left: 5px solid #F59E0B; }}

.tag-theme {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 700;
    background-color: {tema["tag_bg"]};
    color: {tema["tag_text"]};
}}

div.stButton > button, div.stDownloadButton > button {{
    width: 100%;
    border-radius: 14px;
    font-weight: 700;
    border: 1.5px solid {tema["btn_border"]};
    background-color: {tema["btn_bg"]};
    backdrop-filter: blur(12px);
    color: {tema["primaria"]};
    transition: transform 0.16s ease, background-color 0.16s ease;
}}
div.stButton > button:hover, div.stDownloadButton > button:hover {{
    background-color: {tema["btn_hover_bg"]};
    border-color: {tema["primaria"]};
    transform: translateY(-1px);
}}
div.stButton > button[kind="primary"] {{
    background-color: {tema["primaria"]} !important;
    color: #FFFFFF !important;
    border: none !important;
}}

/* --- 4 FILTROS --- */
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

/* --- BARRA INFERIOR TRANSLÚCIDA --- */
div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) {{
    position: fixed !important;
    bottom: 56px !important;
    left: 50% !important;
    transform: translateX(-50%) !important;
    width: 92% !important;
    max-width: 360px !important;
    height: 58px !important;
    background: {tema["nav_bg"]} !important;
    backdrop-filter: blur(20px) saturate(170%) !important;
    -webkit-backdrop-filter: blur(20px) saturate(170%) !important;
    border-radius: 999px !important;
    padding: 0 12px !important;
    box-shadow: 0 8px 28px rgba(0, 0, 0, 0.24) !important;
    border: 1.5px solid {tema["nav_border"]} !important;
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
# SKELETON LOADING + CONEXÃO COM GOOGLE SHEETS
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
    hora_sync = datetime.now().strftime("%H:%M")
    return df_l, df_c, df_m, df_o, hora_sync

skeleton_placeholder = st.empty()
if "dados_ja_carregados" not in st.session_state:
    skeleton_placeholder.markdown(
        '<div style="margin-top:12px;">'
        '<div class="skel-box" style="height:48px; width:65%; margin-bottom:16px;"></div>'
        '<div class="grid-2">'
        '<div class="skel-box" style="height:124px;"></div>'
        '<div class="skel-box" style="height:124px;"></div>'
        '</div>'
        '<div class="grid-2">'
        '<div class="skel-box" style="height:225px;"></div>'
        '<div class="skel-box" style="height:225px;"></div>'
        '</div>'
        '</div>',
        unsafe_allow_html=True
    )

try:
    sheet = conectar_planilha()
    ws_lanc = sheet.worksheet("Lancamentos")
    ws_contas = sheet.worksheet("Contas_Fixas")
    ws_metas = sheet.worksheet("Metas_Cartoes")
    ws_orc = sheet.worksheet("Orcamentos")
    df_lanc, df_contas, df_metas, df_orc, hora_sync_cloud = carregar_todas_abas()
    st.session_state.dados_ja_carregados = True
    skeleton_placeholder.empty()
except Exception:
    skeleton_placeholder.empty()
    st.warning("⚠️ O servidor do Google Sheets oscilou. Aguarde alguns segundos e clique abaixo.")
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
saudacao_atual = saudacao_por_horario(hoje.hour)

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

alertas_fantasmas = detectar_assinaturas_fantasmas(df_lanc, df_contas, hoje)

# --- CABEÇALHO ---
h_col1, h_col_dark, h_col_priv, h_col2 = st.columns([4.0, 0.5, 0.5, 1])
with h_col1:
    st.markdown('<span id="header-row-marker"></span>', unsafe_allow_html=True)
    html_topo = (
        f'<div><div class="top-date">{data_extenso}</div>'
        f'<div class="top-greeting">{saudacao_atual}, {usuario_atual}</div>'
        '<div class="cloud-sync-pill">'
        '<span class="cloud-sync-dot"></span>'
        f'<span>Sincronizado • Google Sheets ({hora_sync_cloud})</span>'
        '</div></div>'
    )
    st.markdown(html_topo, unsafe_allow_html=True)
with h_col_dark:
    icone_dark = "☀️" if st.session_state.dark_mode else "🌙"
    if st.button(icone_dark, key="btn_dark_mode", help="Alternar Modo Claro / Escuro"):
        st.session_state.dark_mode = not st.session_state.dark_mode
        st.rerun()
with h_col_priv:
    icone_priv = "🙈" if st.session_state.modo_privacidade else "👁️"
    if st.button(icone_priv, key="btn_privacidade", help="Ocultar ou exibir valores"):
        st.session_state.modo_privacidade = not st.session_state.modo_privacidade
        st.rerun()
with h_col2:
    if st.button("", key="btn_logo_home", help="Voltar para a Tela Inicial"):
        st.session_state.pagina_atual = "Início"
        st.rerun()

# --- 4 FILTROS ---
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

semana_na_meta = False
if orcamento_total > 0 and filtro_mes == mes_atual and not df_lanc.empty:
    cota_media_base = orcamento_total / dias_no_mes
    dt_7d = (hoje - timedelta(days=6)).strftime("%Y-%m-%d")
    df_7d = df_lanc[
        (df_lanc["Data"].astype(str).str.strip() >= dt_7d)
        & (df_lanc["Data"].astype(str).str.strip() <= hoje.strftime("%Y-%m-%d"))
        & (df_lanc["Tipo"].astype(str).str.strip() == "Despesa")
    ]
    if not df_7d.empty:
        gastos_por_d = df_7d.groupby("Data")["Valor"].sum()
        if all(float(v) <= cota_media_base for v in gastos_por_d.values):
            semana_na_meta = True

# ==============================================================================
# PÁGINA 1: INÍCIO (COM ANIMAÇÃO ODÔMETRO JS NOS VALORES HERO)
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
    elif semana_na_meta:
        carimbo_html = (
            '<div class="badge-conquista">'
            '<span>🏆</span>'
            '<span>SEMANA NA META! ÚLTIMOS 7 DIAS DENTRO DA COTA DIÁRIA</span>'
            '</div>'
        )

    anel_hero_dia = gerar_anel_apple_watch_svg(
        pct_real_dia, responsavel=usuario_atual, tamanho=50, espessura=5, modo_claro_sobre_hero=True
    )
    anel_hero_mes = gerar_anel_apple_watch_svg(
        pct_real_mes, responsavel=usuario_atual, tamanho=50, espessura=5, modo_claro_sobre_hero=True
    )

    qtd_tx_dia = len(df_l_dia) if not df_l_dia.empty else 0
    pct_calendario_mes = (int(dia_ref_str) / dias_no_mes) * 100 if dias_no_mes > 0 else 0.0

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

    attr_od_dia = f'data-target="{liberado_dia:.2f}"' if not st.session_state.modo_privacidade else ""
    attr_od_mes = f'data-target="{liberado_mes:.2f}"' if not st.session_state.modo_privacidade else ""

    html_inicio = (
        f'{carimbo_html}'
        '<div class="grid-2">'
        f'<div class="{cls_hero_dia}">'
        '<div class="hero-top-row">'
        '<div style="min-width:0;">'
        f'<div class="hero-label">LIBERADO ({lbl_dia_titulo})</div>'
        f'<div class="hero-value" {attr_od_dia}>{fmt_brl(liberado_dia)}</div>'
        f'<div class="hero-sub">Cota: {fmt_brl(cota_diaria_total)}</div>'
        '</div>'
        f'{anel_hero_dia}'
        '</div>'
        '<div class="hero-micro-bar">'
        f'<span>{qtd_tx_dia} mov. no dia</span>'
        f'<span>{dias_restantes}d restantes</span>'
        '</div>'
        '</div>'
        f'<div class="{cls_hero_mes}">'
        '<div class="hero-top-row">'
        '<div style="min-width:0;">'
        f'<div class="hero-label">LIBERADO ({filtro_mes_num}/{filtro_ano})</div>'
        f'<div class="hero-value" {attr_od_mes}>{fmt_brl(liberado_mes)}</div>'
        f'<div class="hero-sub">Teto: {fmt_brl(orcamento_total)}</div>'
        '</div>'
        f'{anel_hero_mes}'
        '</div>'
        '<div class="hero-micro-bar">'
        f'<span>Calendário: {pct_calendario_mes:.0f}%</span>'
        f'<span>Gasto: {pct_real_mes:.0f}%</span>'
        '</div>'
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
    injetar_odometro_js(not st.session_state.modo_privacidade)

# ==============================================================================
# PÁGINA 2: CONTAS FIXAS + CALENDÁRIO VISUAL DE VENCIMENTOS + DETECTOR
# ==============================================================================
elif st.session_state.pagina_atual == "Contas":
    st.markdown('<div class="section-kicker">PAINEL OPERACIONAL & FLUXO DE CAIXA</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Calendário de Vencimentos & Contas Fixas</div>', unsafe_allow_html=True)

    # --- CALENDÁRIO VISUAL MENSAL ---
    if not df_c_filt.empty:
        total_fixas = float(df_c_filt["Valor_Previsto"].sum())
        total_pagas = float(df_c_filt[df_c_filt["Status_Mes"].astype(str).str.strip() == "Pago"]["Valor_Previsto"].sum())
        total_pendentes = max(total_fixas - total_pagas, 0.0)

        cal_obj = calendar.Calendar(firstweekday=6)
        semanas_mes = cal_obj.monthdayscalendar(int(filtro_ano), int(filtro_mes_num))

        contas_por_dia = {}
        for _, rc in df_c_filt.iterrows():
            d_v = int(pd.to_numeric(rc["Dia_Vencimento"], errors="coerce") or 1)
            contas_por_dia.setdefault(d_v, []).append(rc)

        html_cal = (
            '<div class="white-card" style="padding:14px 16px;">'
            '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">'
            f'<span style="font-size:11px; font-weight:800; color:{tema["kicker"]};">📅 CALENDÁRIO DE VENCIMENTOS ({filtro_mes_num}/{filtro_ano})</span>'
            f'<span class="tabular-num" style="font-size:11px; font-weight:700; color:{tema["text_muted"]};">A pagar: {fmt_brl(total_pendentes)}</span>'
            '</div>'
            '<div class="cal-grid">'
            '<div class="cal-dow">DOM</div><div class="cal-dow">SEG</div><div class="cal-dow">TER</div>'
            '<div class="cal-dow">QUA</div><div class="cal-dow">QUI</div><div class="cal-dow">SEX</div><div class="cal-dow">SÁB</div>'
        )
        for sem in semanas_mes:
            for d_num in sem:
                if d_num == 0:
                    html_cal += '<div style="min-height:46px;"></div>'
                else:
                    eh_hoje_c = (d_num == hoje.day and filtro_mes == mes_atual)
                    cls_cell = "cal-cell cal-today" if eh_hoje_c else "cal-cell"
                    dots_html = ""
                    for item_c in contas_por_dia.get(d_num, []):
                        pg = str(item_c["Status_Mes"]).strip() == "Pago"
                        if pg:
                            cor_d = "#10B981"
                        elif filtro_mes == mes_atual and hoje.day > d_num:
                            cor_d = "#DC2626"
                        else:
                            cor_d = "#F59E0B"
                        dots_html += f'<span class="cal-dot" style="background:{cor_d};" title="{item_c["Conta"]}"></span>'
                    html_cal += (
                        f'<div class="{cls_cell}">'
                        f'<span class="tabular-num" style="font-size:11px; font-weight:800;">{d_num:02d}</span>'
                        f'<div class="cal-dot-row">{dots_html}</div>'
                        '</div>'
                    )
        html_cal += (
            '</div>'
            '<div style="display:flex; gap:14px; justify-content:center; margin-top:10px; font-size:10.5px; font-weight:700;">'
            '<span><span class="cal-dot" style="background:#10B981;"></span> Pago</span>'
            '<span><span class="cal-dot" style="background:#F59E0B;"></span> Agendado</span>'
            '<span><span class="cal-dot" style="background:#DC2626;"></span> Vencido</span>'
            '</div>'
            '</div>'
        )
        st.markdown(html_cal, unsafe_allow_html=True)

    if alertas_fantasmas:
        html_ghost = (
            '<div class="ghost-alert-card">'
            '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">'
            '<span style="font-size:11.5px; font-weight:900; letter-spacing:0.6px; color:#B45309;">'
            f'👻 DETECTOR DE ASSINATURAS & GASTOS FANTASMAS ({len(alertas_fantasmas)})</span>'
            '<span style="font-size:10.5px; font-weight:700; color:#78350F;">Últimos 90 dias</span>'
            '</div>'
        )
        for al in alertas_fantasmas[:4]:
            html_ghost += (
                '<div class="ghost-item-row">'
                '<div>'
                f'<div style="font-size:13.5px; font-weight:800; color:#451A03;">{al["nome"]} '
                f'<span style="font-size:10px; background:#FDE68A; padding:2px 6px; border-radius:999px;">{al["tipo"]}</span></div>'
                f'<div style="font-size:11px; color:#78350F;">{al["motivo"]} • {al["responsavel"]}</div>'
                '</div>'
                f'<div class="tabular-num" style="font-size:14px; font-weight:900; color:#B45309; white-space:nowrap;">{fmt_brl(al["valor"])}/mês</div>'
                '</div>'
            )
        html_ghost += '</div>'
        st.markdown(html_ghost, unsafe_allow_html=True)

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
                    f'<div class="tabular-num" style="font-size:20px; font-weight:700; color:{tema["primaria"]}; margin:6px 0;">{fmt_brl(row["Valor_Previsto"])}</div>'
                    f'<div style="font-size:12px; color:{tema["text_muted"]};">{row["Categoria"]} • {sla_txt}</div>'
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
# PÁGINA 3: LANÇAR
# ==============================================================================
elif st.session_state.pagina_atual == "Lançar":
    st.markdown('<div class="section-kicker">REGISTRO INTELIGENTE</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Novo Lançamento</div>', unsafe_allow_html=True)

    st.markdown('<div class="white-card">', unsafe_allow_html=True)
    st.markdown(f'<div style="font-size:12px; font-weight:800; color:{tema["primaria"]}; margin-bottom:6px;">✨ LANÇAMENTO POR FRASE NATURAL (1 TOQUE)</div>', unsafe_allow_html=True)
    with st.form("form_smart_input", clear_on_submit=True):
        frase_natural = st.text_input(
            "Digite tudo junto",
            placeholder='Ex: "Almoço Outback 180 credito" ou "Mercado 320 pix" ou "TV 2400 10x credito"',
            label_visibility="collapsed"
        )
        c_sm1, c_sm2 = st.columns(2)
        salvar_direto = c_sm1.form_submit_button("⚡ Lançar Direto", type="primary")
        preencher_form = c_sm2.form_submit_button("📝 Preencher Campos")

        if salvar_direto or preencher_form:
            parsed = interpretar_frase_natural(frase_natural, df_lanc)
            if not parsed or parsed["valor"] <= 0:
                st.warning("Informe pelo menos a descrição e o valor (ex: 'Café 25 pix').")
            elif preencher_form:
                st.session_state.atalho_desc = parsed["descricao"]
                st.session_state.atalho_val = parsed["valor"]
                st.session_state.atalho_cat = parsed["categoria"]
                st.session_state.atalho_pag = parsed["pagamento"]
                st.session_state.atalho_parc = parsed["parcelas"]
                st.rerun()
            elif salvar_direto:
                base_id = (
                    int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1)
                    if not df_lanc.empty
                    else 1
                )
                qtd_p = parsed["parcelas"]
                val_tot = round(parsed["valor"], 2)
                val_parc = round(val_tot / qtd_p, 2)
                novas_linhas = []
                val_fatura_mes = 0.0

                for p in range(qtd_p):
                    dt_p = avancar_mes_data(hoje.date(), p)
                    mes_p = dt_p.strftime("%Y-%m")
                    desc_p = f"{parsed['descricao']} ({p + 1}/{qtd_p})" if qtd_p > 1 else parsed["descricao"]
                    v_p = round(val_tot - val_parc * (qtd_p - 1), 2) if (p == qtd_p - 1 and qtd_p > 1) else val_parc
                    if mes_p == mes_atual:
                        val_fatura_mes += v_p
                    novas_linhas.append([
                        base_id + p,
                        dt_p.strftime("%Y-%m-%d"),
                        mes_p,
                        parsed["tipo"],
                        parsed["categoria"],
                        desc_p,
                        v_p,
                        usuario_atual,
                        parsed["pagamento"],
                        "Realizado"
                    ])

                ws_lanc.append_rows(novas_linhas, value_input_option="USER_ENTERED")
                if parsed["tipo"] == "Despesa" and parsed["pagamento"] == "Cartão Crédito" and val_fatura_mes > 0:
                    atualizar_fatura_cartao(df_metas, ws_metas, usuario_atual, val_fatura_mes)

                st.cache_data.clear()
                st.success(f"Salvo: {parsed['descricao']} • {fmt_brl(val_tot)} ({parsed['categoria']} / {parsed['pagamento']})")
                time.sleep(0.7)
                st.session_state.pagina_atual = "Início"
                st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

    with st.expander("📸 Ler Comprovante Pix / Nota Fiscal por Foto ou Print"):
        arq_comp = st.file_uploader(
            "Envie uma foto ou print do comprovante",
            type=["png", "jpg", "jpeg", "webp"],
            key="uploader_ocr"
        )
        if arq_comp is not None:
            dados_ocr = extrair_dados_comprovante(arq_comp)
            if dados_ocr["ocr_ativo"] and dados_ocr["valor"] > 0:
                st.success(f"Dados lidos: {dados_ocr['descricao']} • {fmt_brl(dados_ocr['valor'])} ({dados_ocr['data'].strftime('%d/%m/%Y')})")
            else:
                st.info("Comprovante anexado! Confira ou ajuste o valor abaixo antes de salvar.")
            if st.button("Usar Dados no Formulário Abaixo", type="primary"):
                st.session_state.atalho_desc = dados_ocr["descricao"]
                if dados_ocr["valor"] > 0:
                    st.session_state.atalho_val = dados_ocr["valor"]
                st.session_state.atalho_pag = dados_ocr["pagamento"]
                st.session_state.atalho_data = dados_ocr["data"]
                st.rerun()

    if "atalho_desc" not in st.session_state:
        st.session_state.atalho_desc = ""
    if "atalho_val" not in st.session_state:
        st.session_state.atalho_val = 0.01
    if "atalho_cat" not in st.session_state:
        st.session_state.atalho_cat = "Alimentação"
    if "atalho_pag" not in st.session_state:
        st.session_state.atalho_pag = "Conta Conjunta"
    if "atalho_parc" not in st.session_state:
        st.session_state.atalho_parc = 1
    if "atalho_data" not in st.session_state:
        st.session_state.atalho_data = hoje.date()

    st.markdown('<div class="white-card">', unsafe_allow_html=True)
    with st.form("form_lanc_mobile", clear_on_submit=True):
        f_tipo = st.radio("Tipo de Movimentação", ["Despesa", "Receita"], horizontal=True)
        f_desc = st.text_input(
            "O que foi?",
            value=st.session_state.atalho_desc,
            placeholder="Ex: Mercado, Jantar, Uber, Salário..."
        )
        c1, c2 = st.columns(2)
        f_valor = c1.number_input(
            "Valor Total (R$)",
            min_value=0.01,
            value=max(float(st.session_state.atalho_val), 0.01),
            step=10.0,
            format="%.2f"
        )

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
        f_data = c5.date_input("Data (1ª parcela)", value=st.session_state.atalho_data)
        f_parcelas = c6.number_input(
            "Parcelas (1 = à vista)",
            min_value=1,
            max_value=36,
            value=int(st.session_state.atalho_parc),
            step=1
        )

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
                st.session_state.atalho_val = 0.01
                st.session_state.atalho_cat = "Alimentação"
                st.session_state.atalho_pag = "Conta Conjunta"
                st.session_state.atalho_parc = 1
                st.session_state.atalho_data = hoje.date()
                st.cache_data.clear()
                st.session_state.mes_num_sel = f_data.strftime("%m")
                st.session_state.ano_sel = f_data.strftime("%Y")
                st.success("Lançamento salvo com sucesso!")
                time.sleep(0.6)
                st.session_state.pagina_atual = "Início"
                st.rerun()
            else:
                st.warning("Escreva uma descrição antes de salvar.")
    st.markdown('</div>', unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 4: EXTRATO BANCÁRIO + COMPROVANTE ESTILIZADO (DRAWER / RECIBO)
# ==============================================================================
elif st.session_state.pagina_atual == "Extrato":
    st.markdown('<div class="section-kicker">EXTRATO DA CONTA</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Balanço Real e Movimentações</div>', unsafe_allow_html=True)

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
        txt_comp = f'<span class="tabular-num" style="color:{cor_var}; font-weight:700;">{sinal_var}{var_pct:.1f}% vs. mês anterior</span>'
    else:
        txt_comp = f'<span style="color:{tema["text_muted"]};">Sem histórico no mês anterior</span>'

    cor_saldo_liq = "#10B981" if saldo_liquido_mes >= 0 else "#DC2626"
    html_balanco = (
        '<div class="white-card" style="padding:16px 18px;">'
        '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">'
        f'<span style="font-size:11px; font-weight:700; color:{tema["kicker"]}; letter-spacing:0.8px;">BALANÇO REAL ({filtro_mes_num}/{filtro_ano})</span>'
        f'<span style="font-size:11px;">{txt_comp}</span>'
        '</div>'
        '<div style="display:grid; grid-template-columns: repeat(3, 1fr); gap:8px; text-align:center;">'
        f'<div><span style="font-size:10px; color:{tema["text_muted"]}; font-weight:700;">ENTRADAS</span><br>'
        f'<strong class="tabular-num" style="color:#10B981; font-size:15px;">{fmt_brl(receitas_mes_total)}</strong></div>'
        f'<div><span style="font-size:10px; color:{tema["text_muted"]}; font-weight:700;">SAÍDAS</span><br>'
        f'<strong class="tabular-num" style="color:{tema["primaria"]}; font-size:15px;">{fmt_brl(despesas_mes)}</strong></div>'
        f'<div><span style="font-size:10px; color:{tema["text_muted"]}; font-weight:700;">SALDO LÍQUIDO</span><br>'
        f'<strong class="tabular-num" style="color:{cor_saldo_liq}; font-size:15px;">{fmt_brl(saldo_liquido_mes)}</strong></div>'
        '</div>'
        f'<div class="tabular-num" style="margin-top:10px; padding-top:8px; border-top:1px solid {tema["row_border"]}; '
        f'display:flex; justify-content:space-between; font-size:11px; color:{tema["text_muted"]};">'
        f'<span>Taxa de poupança: <strong>{taxa_poupanca:.1f}%</strong></span>'
        f'<span>Mês anterior: <strong>{fmt_brl(despesas_mes_ant)}</strong></span>'
        '</div>'
        '</div>'
    )
    st.markdown(html_balanco, unsafe_allow_html=True)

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

    # --- CARTÃO DE COMPROVANTE DIGITAL (INSPEÇÃO, DUPLICAÇÃO, EDIÇÃO E ESTORNO) ---
    if not df_l_exibir.empty:
        df_l_ord_edit = df_l_exibir.sort_values(by="Data", ascending=False)
        opcoes_l = {"— Selecione uma transação para abrir o Comprovante / Editar —": None}
        for idx_l, r_l in df_l_ord_edit.iterrows():
            sinal_l = "+" if str(r_l["Tipo"]).strip() == "Receita" else "-"
            rotulo_l = (
                f"{r_l['Data']} | {r_l['Descricao']} "
                f"({sinal_l} {fmt_brl(r_l['Valor'])}) [ID {r_l['ID']}]"
            )
            opcoes_l[rotulo_l] = idx_l

        sel_l = st.selectbox("🧾 Comprovante & Ações Rápidas", list(opcoes_l.keys()))
        idx_sel_l = opcoes_l[sel_l]

        if idx_sel_l is not None:
            row_sel_l = df_lanc.loc[idx_sel_l]
            resp_rec = str(row_sel_l["Responsavel"]).strip()
            badge_rec_bg = "#0b3b60" if resp_rec == "Roberto" else ("#6D28D9" if resp_rec == "Nathalia" else "#9A7420")
            sinal_rec = "+" if str(row_sel_l["Tipo"]).strip() == "Receita" else "-"

            html_recibo = (
                '<div class="receipt-sheet">'
                '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">'
                '<span style="font-size:10.5px; font-weight:900; letter-spacing:1.2px; color:#9A7420;">🧾 COMPROVANTE DIGITAL N & R</span>'
                f'<span style="background:{badge_rec_bg}; color:#FFF; font-size:10px; font-weight:800; padding:2px 9px; border-radius:999px;">{resp_rec}</span>'
                '</div>'
                f'<div style="font-size:18px; font-weight:800; color:#0F172A; margin-bottom:2px;">{row_sel_l["Descricao"]}</div>'
                f'<div class="tabular-num" style="font-size:24px; font-weight:900; color:{badge_rec_bg}; margin-bottom:10px;">{sinal_rec} {fmt_brl(row_sel_l["Valor"])}</div>'
                f'<div class="receipt-row"><span>Data do Lançamento</span><strong>{row_sel_l["Data"]}</strong></div>'
                f'<div class="receipt-row"><span>Categoria</span><strong>{row_sel_l["Categoria"]}</strong></div>'
                f'<div class="receipt-row"><span>Meio de Pagamento</span><strong>{row_sel_l["Forma_Pagamento"]}</strong></div>'
                f'<div class="receipt-row"><span>Identificador Cloud</span><strong>#{row_sel_l["ID"]}</strong></div>'
                '</div>'
            )
            st.markdown(html_recibo, unsafe_allow_html=True)

            act1, act2 = st.columns(2)
            with act1:
                if st.button("📋 Duplicar Hoje (1 Clique)", key=f"dup_tx_{idx_sel_l}", type="primary"):
                    novo_id = int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1) if not df_lanc.empty else 1
                    ws_lanc.append_row(
                        [
                            novo_id,
                            hoje.strftime("%Y-%m-%d"),
                            mes_atual,
                            str(row_sel_l["Tipo"]).strip(),
                            str(row_sel_l["Categoria"]).strip(),
                            str(row_sel_l["Descricao"]).strip(),
                            round(float(row_sel_l["Valor"]), 2),
                            resp_rec,
                            str(row_sel_l["Forma_Pagamento"]).strip(),
                            "Realizado"
                        ],
                        value_input_option="USER_ENTERED"
                    )
                    if (
                        str(row_sel_l["Tipo"]).strip() == "Despesa"
                        and str(row_sel_l["Forma_Pagamento"]).strip() == "Cartão Crédito"
                    ):
                        atualizar_fatura_cartao(df_metas, ws_metas, resp_rec, float(row_sel_l["Valor"]))
                    st.cache_data.clear()
                    st.success("Lançamento duplicado na data de hoje!")
                    time.sleep(0.5)
                    st.rerun()

            with act2:
                aguardando_del = (st.session_state.confirmar_id == f"del_lanc_{idx_sel_l}")
                lbl_del = (
                    "⚡ Confirmar Estorno/Exclusão!"
                    if aguardando_del
                    else "🗑️ Estornar / Excluir (2x)"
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
                        st.success("Lançamento estornado!")
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.rerun()

            with st.expander("✏️ Editar Campos deste Comprovante"):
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

                    if st.form_submit_button("💾 Salvar Alterações", type="primary"):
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
            cor_saldo_dia = "#10B981" if saldo_dia_mov > 0 else (tema["text_muted"] if saldo_dia_mov == 0 else "#DC2626")

            html_dia_bloco = (
                '<div class="bank-day-header">'
                f'<span>{formatar_cabecalho_dia_extrato(data_dia)}</span>'
                f'<span style="color:{cor_saldo_dia};">Saldo do dia: {sinal_dia} {fmt_brl(abs(saldo_dia_mov))}</span>'
                '</div>'
                '<div class="bank-ledger-card">'
            )

            for _, r_l in grupo_dia.iterrows():
                eh_rec = str(r_l["Tipo"]).strip() == "Receita"
                cor_v = "#10B981" if eh_rec else tema["text_main"]
                sinal = "+" if eh_rec else "-"
                ico_cat = icone_categoria(r_l["Categoria"], r_l["Tipo"])
                resp_tx = str(r_l["Responsavel"]).strip()

                if resp_tx == "Roberto":
                    cls_border_tx = "tx-border-roberto"
                    cls_badge_tx = "badge-roberto"
                    sigla_tx = "R"
                    tag_style_tx = "background:#DBEAFE; color:#0b3b60;"
                elif resp_tx == "Nathalia":
                    cls_border_tx = "tx-border-nathalia"
                    cls_badge_tx = "badge-nathalia"
                    sigla_tx = "N"
                    tag_style_tx = "background:#EDE9FE; color:#6D28D9;"
                else:
                    cls_border_tx = "tx-border-ambos"
                    cls_badge_tx = "badge-ambos"
                    sigla_tx = "N&R"
                    tag_style_tx = "background:#FEF3C7; color:#92400E;"

                html_dia_bloco += (
                    f'<div class="bank-tx-row {cls_border_tx}">'
                    '<div class="tx-avatar-stack">'
                    f'<div class="bank-tx-icon">{ico_cat}</div>'
                    f'<span class="tx-owner-badge {cls_badge_tx}">{sigla_tx}</span>'
                    '</div>'
                    '<div class="bank-tx-info">'
                    f'<div class="bank-tx-title">{r_l["Descricao"]}</div>'
                    f'<div class="bank-tx-sub">{r_l["Categoria"]} • {r_l["Forma_Pagamento"]} • '
                    f'<span class="tag-theme" style="{tag_style_tx}">{resp_tx}</span></div>'
                    '</div>'
                    f'<div class="bank-tx-amount" style="color:{cor_v};">{sinal} {fmt_brl(r_l["Valor"])}</div>'
                    '</div>'
                )

            html_dia_bloco += '</div>'
            st.markdown(html_dia_bloco, unsafe_allow_html=True)

# ==============================================================================
# PÁGINA 5: METAS, GRÁFICOS FINTECH (PLOTLY) & PDF EXECUTIVO
# ==============================================================================
elif st.session_state.pagina_atual == "Metas":
    st.markdown('<div class="section-kicker">PLANEJAMENTO & PATRIMÔNIO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Cartões, Gráficos Fintech & Fechamento PDF</div>', unsafe_allow_html=True)

    reservas_df = (
        df_metas[df_metas["Tipo"].astype(str).str.strip() != "Cartão de Crédito"]
        if not df_metas.empty
        else pd.DataFrame()
    )
    tot_meta_res = float(reservas_df["Limite_ou_Meta"].sum()) if not reservas_df.empty else 0.0
    tot_atual_res = float(reservas_df["Valor_Atual"].sum()) if not reservas_df.empty else 0.0
    pct_res_geral = min((tot_atual_res / tot_meta_res) * 100, 100.0) if tot_meta_res > 0 else 0.0
    pct_orc_anel = min(pct_real_mes, 100.0)

    r_ext, r_int = 46.0, 32.0
    c_ext, c_int = 2 * math.pi * r_ext, 2 * math.pi * r_int
    off_ext = c_ext * (1.0 - (pct_orc_anel / 100.0))
    off_int = c_int * (1.0 - (pct_res_geral / 100.0))

    svg_concentric = (
        '<svg width="114" height="114" viewBox="0 0 114 114" xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">'
        '<defs>'
        '<linearGradient id="ringRob" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#38BDF8"/><stop offset="100%" stop-color="#1D4ED8"/>'
        '</linearGradient>'
        '<linearGradient id="ringNat" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#E879F9"/><stop offset="100%" stop-color="#7C3AED"/>'
        '</linearGradient>'
        '</defs>'
        f'<circle cx="57" cy="57" r="{r_ext}" fill="none" stroke="rgba(56,189,248,0.18)" stroke-width="10"/>'
        f'<circle cx="57" cy="57" r="{r_ext}" fill="none" stroke="url(#ringRob)" stroke-width="10" stroke-linecap="round" '
        f'stroke-dasharray="{c_ext:.2f}" stroke-dashoffset="{off_ext:.2f}" transform="rotate(-90 57 57)"/>'
        f'<circle cx="57" cy="57" r="{r_int}" fill="none" stroke="rgba(232,121,249,0.18)" stroke-width="10"/>'
        f'<circle cx="57" cy="57" r="{r_int}" fill="none" stroke="url(#ringNat)" stroke-width="10" stroke-linecap="round" '
        f'stroke-dasharray="{c_int:.2f}" stroke-dashoffset="{off_int:.2f}" transform="rotate(-90 57 57)"/>'
        '</svg>'
    )

    html_rings_hero = (
        '<div class="white-card" style="display:flex; align-items:center; justify-content:space-between; gap:16px; padding:18px 20px;">'
        f'{svg_concentric}'
        '<div style="flex:1 1 auto; min-width:0;">'
        f'<div style="font-size:11px; font-weight:800; letter-spacing:0.8px; color:{tema["kicker"]}; margin-bottom:8px;">'
        'ANÉIS DE PERFORMANCE DO CASAL</div>'
        '<div style="margin-bottom:8px;">'
        '<div style="font-size:12px; font-weight:700; color:#38BDF8;">● Orçamento Mensal Utilizado</div>'
        f'<div class="tabular-num" style="font-size:14px; font-weight:800;">{fmt_brl(despesas_mes)} / {fmt_brl(orcamento_total)} ({pct_real_mes:.0f}%)</div>'
        '</div>'
        '<div>'
        '<div style="font-size:12px; font-weight:700; color:#C084FC;">● Reservas Patrimoniais Acumuladas</div>'
        f'<div class="tabular-num" style="font-size:14px; font-weight:800;">{fmt_brl(tot_atual_res)} / {fmt_brl(tot_meta_res)} ({pct_res_geral:.0f}%)</div>'
        '</div>'
        '</div>'
        '</div>'
    )
    st.markdown(html_rings_hero, unsafe_allow_html=True)

    # --- 2 GRÁFICOS INTERATIVOS ESTILO FINTECH (PLOTLY SEM GRADES) ---
    g_col1, g_col2 = st.columns(2)
    with g_col1:
        st.markdown('<div class="white-card" style="padding:12px 14px;">', unsafe_allow_html=True)
        st.markdown(f'<div style="font-size:11px; font-weight:800; color:{tema["kicker"]}; margin-bottom:4px;">📈 CURVA DE ECONOMIA MENSAL</div>', unsafe_allow_html=True)
        if not df_lanc.empty and "Mes_Referencia" in df_lanc.columns:
            meses_hist = sorted(df_lanc["Mes_Referencia"].astype(str).str.strip().unique().tolist())[-6:]
            vals_acum = []
            acum = 0.0
            for m_h in meses_hist:
                df_mh = df_lanc[df_lanc["Mes_Referencia"].astype(str).str.strip() == m_h]
                rec_h = float(df_mh[df_mh["Tipo"].astype(str).str.strip() == "Receita"]["Valor"].sum())
                desp_h = float(df_mh[df_mh["Tipo"].astype(str).str.strip() == "Despesa"]["Valor"].sum())
                acum += max(rec_h - desp_h, 0.0) if rec_h > 0 else max(orcamento_total - desp_h, 0.0)
                vals_acum.append(round(acum, 2))

            fig_area = go.Figure(
                go.Scatter(
                    x=[m[-2:] + "/" + m[:4] for m in meses_hist],
                    y=vals_acum,
                    mode="lines+markers",
                    line=dict(color=tema["primaria"], width=3, shape="spline"),
                    marker=dict(size=7, color=tema["primaria"]),
                    fill="tozeroy",
                    fillcolor="rgba(59, 130, 246, 0.16)" if usuario_atual != "Nathalia" else "rgba(139, 92, 246, 0.16)",
                    hovertemplate="<b>%{x}</b><br>Acumulado: R$ %{y:,.2f}<extra></extra>"
                )
            )
            fig_area.update_layout(
                height=210,
                margin=dict(l=4, r=4, t=8, b=8),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(size=10, color=tema["text_muted"])),
                yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                showlegend=False
            )
            st.plotly_chart(fig_area, use_container_width=True, config={"displayModeBar": False})
        st.markdown('</div>', unsafe_allow_html=True)

    with g_col2:
        st.markdown('<div class="white-card" style="padding:12px 14px;">', unsafe_allow_html=True)
        st.markdown(f'<div style="font-size:11px; font-weight:800; color:{tema["kicker"]}; margin-bottom:4px;">🍩 DISTRIBUIÇÃO POR CATEGORIA</div>', unsafe_allow_html=True)
        if not df_l_mes.empty:
            df_d_donut = df_l_mes[df_l_mes["Tipo"].astype(str).str.strip() == "Despesa"]
            if not df_d_donut.empty:
                grp_cat = df_d_donut.groupby("Categoria")["Valor"].sum().sort_values(ascending=False)
                cores_fintech = ["#0b3b60", "#7C3AED", "#2563EB", "#D97706", "#10B981", "#EC4899", "#64748B"]
                fig_donut = go.Figure(
                    go.Pie(
                        labels=grp_cat.index.tolist(),
                        values=grp_cat.values.tolist(),
                        hole=0.62,
                        marker=dict(colors=cores_fintech[:len(grp_cat)]),
                        textinfo="none",
                        hovertemplate="<b>%{label}</b><br>R$ %{value:,.2f} (%{percent})<extra></extra>"
                    )
                )
                fig_donut.update_layout(
                    height=210,
                    margin=dict(l=4, r=4, t=8, b=8),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    showlegend=False,
                    annotations=[
                        dict(
                            text=f"<b>{fmt_brl(despesas_mes)}</b>",
                            x=0.5, y=0.5,
                            font=dict(size=12, color=tema["text_main"]),
                            showarrow=False
                        )
                    ]
                )
                st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})
            else:
                st.caption("Sem despesas no mês para exibir o gráfico.")
        st.markdown('</div>', unsafe_allow_html=True)

    # --- FECHAMENTO MENSAL EM PDF EXECUTIVO ---
    receitas_pdf = (
        float(df_l_mes[df_l_mes["Tipo"].astype(str).str.strip() == "Receita"]["Valor"].sum())
        if not df_l_mes.empty
        else 0.0
    )
    saldo_liq_pdf = receitas_pdf - despesas_mes
    taxa_poup_pdf = (saldo_liq_pdf / receitas_pdf * 100) if receitas_pdf > 0 else 0.0

    try:
        pdf_bytes = gerar_pdf_fechamento_mensal(
            filtro_mes_num, filtro_ano, usuario_atual,
            receitas_pdf, despesas_mes, saldo_liq_pdf, taxa_poup_pdf, orcamento_total,
            df_l_mes, df_metas
        )
        st.download_button(
            label=f"📄 Baixar Fechamento Mensal Executivo ({filtro_mes_num}/{filtro_ano} • PDF)",
            data=pdf_bytes,
            file_name=f"Fechamento_Executivo_NR_{filtro_mes}.pdf",
            mime="application/pdf",
            type="primary"
        )
    except Exception:
        pass

    df_futuro = pd.DataFrame()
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
                '<div class="white-card card-accent-amber" style="padding:14px 18px; margin-top:10px;">'
                '<div style="display:flex; justify-content:space-between; align-items:center;">'
                '<div>'
                '<div style="font-size:11px; font-weight:700; color:#D97706; letter-spacing:0.6px;">COMPROMETIMENTO FUTURO (PARCELAS)</div>'
                f'<div class="tabular-num" style="font-size:19px; font-weight:800; color:{tema["text_main"]}; margin-top:2px;">{fmt_brl(total_futuro)}</div>'
                f'<div style="font-size:12px; color:{tema["text_muted"]};">Distribuído nos próximos {qtd_meses_fut} meses</div>'
                '</div>'
                '<div style="font-size:28px;">📅</div>'
                '</div>'
                '</div>'
            )
            st.markdown(html_futuro, unsafe_allow_html=True)

    with st.expander('🧮 Simulador de Compra Parcelada ("Cabe no Orçamento?")'):
        s_c1, s_c2 = st.columns(2)
        sim_val = s_c1.number_input("Valor da compra (R$)", min_value=50.0, value=1200.0, step=100.0, format="%.2f")
        sim_parc = s_c2.number_input("Número de parcelas", min_value=1, max_value=24, value=6, step=1)
        parc_sim_mensal = sim_val / sim_parc
        contas_fixas_tot = float(df_c_filt["Valor_Previsto"].sum()) if not df_c_filt.empty else 0.0

        st.markdown(
            f"**Parcela estimada:** {fmt_brl(parc_sim_mensal)}/mês • "
            f"**Orçamento mensal:** {fmt_brl(orcamento_total)} • "
            f"**Contas fixas:** {fmt_brl(contas_fixas_tot)}"
        )
        linhas_sim = []
        for idx_s in range(1, min(int(sim_parc), 6) + 1):
            dt_sim = avancar_mes_data(hoje, idx_s)
            m_sim_str = dt_sim.strftime("%Y-%m")
            parc_existentes_m = (
                float(df_futuro[df_futuro["Mes_Referencia"].astype(str).str.strip() == m_sim_str]["Valor"].sum())
                if not df_futuro.empty
                else 0.0
            )
            sobra_estimada = orcamento_total - contas_fixas_tot - parc_existentes_m - parc_sim_mensal
            status_sim = "✅ Cabe" if sobra_estimada >= 0 else "🚨 Aperta"
            linhas_sim.append(
                f"• **{dt_sim.strftime('%m/%Y')}** (Parc. {idx_s}/{int(sim_parc)}): "
                f"Comprometido {fmt_brl(contas_fixas_tot + parc_existentes_m + parc_sim_mensal)} → "
                f"Livre: **{fmt_brl(sobra_estimada)}** ({status_sim})"
            )
        st.markdown("<br>".join(linhas_sim), unsafe_allow_html=True)

    c_cfg1, c_cfg2 = st.columns(2)
    with c_cfg1:
        with st.expander("⚙️ Ajustar Orçamentos"):
            if not df_orc.empty:
                cats_o = df_orc["Categoria"].tolist()
                cat_sel_o = st.selectbox("Categoria", cats_o)
                idx_o = df_orc[df_orc["Categoria"] == cat_sel_o].index[0]
                val_atual_o = float(df_orc.loc[idx_o, "Orcamento_Mensal"])
                novo_val_o = st.number_input("Novo Orçamento (R$)", min_value=0.0, value=val_atual_o, step=100.0, format="%.2f")
                if st.button("Salvar Orçamento", type="primary"):
                    ws_orc.update_cell(int(idx_o) + 2, 2, float(novo_val_o))
                    st.cache_data.clear()
                    st.success("Orçamento atualizado!")
                    st.rerun()

    with c_cfg2:
        with st.expander("➕ Novo Cartão / Meta"):
            with st.form("form_nova_meta", clear_on_submit=True):
                nm_item = st.text_input("Nome", placeholder="Ex: Nubank, Reserva Viagem...")
                nm_tipo = st.selectbox("Tipo", ["Cartão de Crédito", "Meta de Reserva"])
                nm_lim = st.number_input("Limite / Meta (R$)", min_value=1.0, step=100.0, format="%.2f")
                nm_atu = st.number_input("Fatura / Saldo Atual (R$)", min_value=0.0, step=50.0, format="%.2f")
                nm_resp = st.selectbox("Responsável", ["Ambos", "Nathalia", "Roberto"])
                nm_obs = st.text_input("Obs / Final do Cartão", placeholder="Ex: Final 4829 • Fecha dia 15")
                if st.form_submit_button("Cadastrar", type="primary"):
                    if nm_item.strip():
                        ws_metas.append_row(
                            [nm_item.strip(), nm_tipo, float(nm_lim), float(nm_atu), nm_resp, nm_obs.strip()],
                            value_input_option="USER_ENTERED"
                        )
                        st.cache_data.clear()
                        st.rerun()

    if not df_metas.empty:
        st.markdown('<div class="section-kicker">CARTÕES DE CRÉDITO & RESERVAS</div>', unsafe_allow_html=True)
        for idx_m, row in df_metas.iterrows():
            limite = float(row["Limite_ou_Meta"])
            atual = float(row["Valor_Atual"])
            pct = min(atual / limite, 1.0) if limite > 0 else 0.0
            pct_100 = (atual / limite) * 100 if limite > 0 else 0.0
            tipo_item = str(row["Tipo"]).strip()
            resp_item = str(row["Responsavel"]).strip()
            obs_item = str(row.get("Observacao", "")).strip()

            if tipo_item == "Cartão de Crédito":
                cls_cc = "cc-roberto" if resp_item == "Roberto" else ("cc-nathalia" if resp_item == "Nathalia" else "cc-ambos")
                m_dig = re.search(r"(\d{4})", obs_item)
                ult_dig = m_dig.group(1) if m_dig else "8842"
                disponivel_cc = max(limite - atual, 0.0)
                chip_svg = (
                    '<svg width="36" height="26" viewBox="0 0 36 26" xmlns="http://www.w3.org/2000/svg">'
                    '<rect x="1" y="1" width="34" height="24" rx="5" fill="#FBBF24" stroke="#FDE68A" stroke-width="1"/>'
                    '<line x1="12" y1="1" x2="12" y2="25" stroke="#B45309" stroke-width="1"/>'
                    '<line x1="24" y1="1" x2="24" y2="25" stroke="#B45309" stroke-width="1"/>'
                    '<line x1="1" y1="13" x2="35" y2="13" stroke="#B45309" stroke-width="1"/>'
                    '</svg>'
                )
                html_cc = (
                    f'<div class="physical-cc-card {cls_cc}">'
                    '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;">'
                    f'<span style="font-size:15px; font-weight:800; letter-spacing:0.6px;">{row["Item"]}</span>'
                    f'<span style="font-size:11px; font-weight:700; background:rgba(255,255,255,0.18); padding:3px 10px; border-radius:999px;">{resp_item}</span>'
                    '</div>'
                    '<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:14px;">'
                    f'{chip_svg}'
                    f'<span class="tabular-num" style="font-family:monospace; font-size:14px; letter-spacing:2px; opacity:0.9;">•••• •••• •••• {ult_dig}</span>'
                    '</div>'
                    '<div style="display:flex; justify-content:space-between; align-items:flex-end;">'
                    '<div>'
                    '<div style="font-size:10px; opacity:0.8; text-transform:uppercase;">Fatura Atual</div>'
                    f'<div class="tabular-num" style="font-size:21px; font-weight:800;">{fmt_brl(atual)}</div>'
                    '</div>'
                    '<div style="text-align:right;">'
                    '<div style="font-size:10px; opacity:0.8; text-transform:uppercase;">Limite Disponível</div>'
                    f'<div class="tabular-num" style="font-size:14px; font-weight:700; color:#86EFAC;">{fmt_brl(disponivel_cc)}</div>'
                    '</div>'
                    '</div>'
                    '<div style="margin-top:12px; background:rgba(255,255,255,0.22); height:6px; border-radius:999px; overflow:hidden;">'
                    f'<div style="width:{pct*100:.1f}%; height:100%; background:#FBBF24;"></div>'
                    '</div>'
                    f'<div class="tabular-num" style="display:flex; justify-content:space-between; font-size:10.5px; opacity:0.85; margin-top:5px;">'
                    f'<span>{obs_item if obs_item else "Crédito Ativo"}</span>'
                    f'<span>{pct*100:.0f}% de {fmt_brl(limite)}</span>'
                    '</div>'
                    '</div>'
                )
                st.markdown(html_cc, unsafe_allow_html=True)
            else:
                anel_meta_svg = gerar_anel_apple_watch_svg(pct_100, responsavel=resp_item, tamanho=74, espessura=8)
                obs_html = f'<div style="font-size:11px; color:{tema["text_muted"]}; margin-top:3px;">{obs_item}</div>' if obs_item else ""
                selo_100 = ' <span style="font-size:11px; font-weight:800; color:#10B981;">🎉 100% CONCLUÍDA!</span>' if pct >= 1.0 else ""
                html_meta = (
                    '<div class="white-card" style="display:flex; align-items:center; justify-content:space-between; gap:14px; margin-bottom:8px;">'
                    f'{anel_meta_svg}'
                    '<div style="flex:1 1 auto; min-width:0;">'
                    '<div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">'
                    f'<div><strong style="font-size:15.5px;">{row["Item"]}</strong>{selo_100}</div>'
                    f'<span class="tag-theme">{resp_item}</span>'
                    '</div>'
                    '<div class="tabular-num" style="font-size:14px; margin-top:5px;">'
                    f'<strong style="color:{tema["primaria"]};">{fmt_brl(atual)}</strong> de {fmt_brl(limite)}'
                    '</div>'
                    f'{obs_html}'
                    '</div>'
                    '</div>'
                )
                st.markdown(html_meta, unsafe_allow_html=True)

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
                        if novo_atual_m >= limite and limite > 0:
                            st.balloons()
                            st.success(f"🎉 Parabéns! Meta '{row['Item']}' atingida!")
                            time.sleep(1.5)
                        else:
                            st.success(f"Aporte de R$ 200,00 registrado em {row['Item']}!")
                            time.sleep(0.5)
                        st.rerun()
                    else:
                        st.rerun()

    if not df_orc.empty:
        st.markdown('<div class="section-kicker">ORÇAMENTOS POR CATEGORIA (ANÉIS DE CONSUMO)</div>', unsafe_allow_html=True)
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
            pct_cat_100 = (gasto_cat / lim_cat) * 100 if lim_cat > 0 else 0.0
            cor_livre = "#10B981" if livre_cat >= 0 else "#DC2626"
            resp_cat = str(r_orc.get("Responsavel", usuario_atual)).strip()
            if resp_cat not in ["Roberto", "Nathalia"]:
                resp_cat = usuario_atual

            selo_ritmo = ""
            if lim_cat > 0 and gasto_cat > 0 and filtro_mes == mes_atual:
                if (gasto_cat / lim_cat) > 1.0:
                    selo_ritmo = '<span style="font-size:10px; font-weight:700; color:#DC2626;">🚨 Estourado</span>'
                elif (gasto_cat / lim_cat) > (pct_tempo_mes + 0.15):
                    selo_ritmo = '<span style="font-size:10px; font-weight:700; color:#D97706;">⚡ Ritmo acelerado</span>'
                else:
                    selo_ritmo = '<span style="font-size:10px; font-weight:700; color:#10B981;">✅ Ritmo saudável</span>'

            anel_cat_svg = gerar_anel_apple_watch_svg(pct_cat_100, responsavel=resp_cat, tamanho=60, espessura=7)

            html_orc = (
                '<div class="white-card" style="display:flex; align-items:center; justify-content:space-between; gap:14px; padding:12px 16px; margin-bottom:10px;">'
                f'{anel_cat_svg}'
                '<div style="flex:1 1 auto; min-width:0;">'
                '<div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">'
                f'<div><strong style="font-size:14.5px;">{cat_nome}</strong>  {selo_ritmo}</div>'
                f'<span class="tabular-num" style="font-size:12.5px; font-weight:700; color:{cor_livre};">Livre: {fmt_brl(livre_cat)}</span>'
                '</div>'
                f'<div class="tabular-num" style="font-size:12px; color:{tema["text_muted"]}; margin-top:4px;">Gasto {fmt_brl(gasto_cat)} de {fmt_brl(lim_cat)}</div>'
                '</div>'
                '</div>'
            )
            st.markdown(html_orc, unsafe_allow_html=True)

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
# BARRA DE NAVEGAÇÃO INFERIOR TRANSLÚCIDA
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
