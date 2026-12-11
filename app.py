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
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- ESTILO CLARO (CLEAN MOBILE APP) + ROSA VIBRANTE ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');

    .stApp {
        background: linear-gradient(180deg, #F8F4F7 0%, #F1EBF0 100%);
        color: #1F1B24;
        font-family: 'Inter', sans-serif;
    }

    [data-testid="stSidebar"], [data-testid="collapsedControl"], #MainMenu, footer, header {
        display: none !important;
    }

    .block-container {
        padding-top: 1.4rem !important;
        padding-bottom: 6.5rem !important;
        max-width: 920px !important;
    }

    /* Cabeçalho */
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
        margin-bottom: 14px;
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

    /* Cards brancos */
    .white-card {
        background-color: #FFFFFF;
        border-radius: 22px;
        padding: 18px 20px;
        box-shadow: 0 8px 24px rgba(194, 24, 91, 0.06);
        border: 1px solid rgba(233, 30, 99, 0.08);
        margin-bottom: 14px;
    }
    .card-accent-pink { border-left: 5px solid #E91E63; }
    .card-accent-green { border-left: 5px solid #10B981; opacity: 0.85; }
    .card-accent-amber { border-left: 5px solid #F59E0B; }

    /* Hero Orçamento Livre */
    .hero-budget {
        background: linear-gradient(135deg, #E91E63 0%, #AD1457 100%);
        color: #FFFFFF;
        border-radius: 24px;
        padding: 22px 24px;
        box-shadow: 0 12px 28px rgba(233, 30, 99, 0.25);
        margin-bottom: 16px;
    }
    .hero-label {
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 0.8px;
        text-transform: uppercase;
        opacity: 0.9;
    }
    .hero-value {
        font-size: 32px;
        font-weight: 700;
        margin: 4px 0 8px 0;
    }
    .hero-sub { font-size: 13px; opacity: 0.92; }

    /* Mini KPIs */
    .kpi-box {
        background-color: #FFFFFF;
        border-radius: 18px;
        padding: 12px 8px;
        text-align: center;
        box-shadow: 0 4px 14px rgba(31, 27, 36, 0.04);
        border: 1px solid rgba(233, 30, 99, 0.08);
        margin-bottom: 8px;
    }
    .kpi-lbl {
        font-size: 10px;
        font-weight: 700;
        color: #7A6E7D;
        text-transform: uppercase;
    }
    .kpi-num {
        font-size: 16px;
        font-weight: 700;
        margin-top: 4px;
        color: #1F1B24;
    }

    /* Tag Rosa */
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

    /* Botões gerais */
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

    /* --- CORREÇÃO DA BARRA INFERIOR NO CELULAR (NÃO EMPILHA E NÃO DEFORMA) --- */
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) {
        position: fixed !important;
        bottom: 12px !important;
        left: 50% !important;
        transform: translateX(-50%) !important;
        width: 95% !important;
        max-width: 560px !important;
        background: rgba(255, 255, 255, 0.96) !important;
        backdrop-filter: blur(12px);
        border-radius: 999px !important;
        padding: 6px 8px !important;
        box-shadow: 0 10px 28px rgba(31, 27, 36, 0.18) !important;
        border: 1px solid rgba(233, 30, 99, 0.18) !important;
        z-index: 9999 !important;
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: center !important;
        justify-content: space-between !important;
        gap: 4px !important;
    }
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) > div[data-testid="column"] {
        flex: 1 1 0% !important;
        min-width: 0 !important;
        width: 20% !important;
    }
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) button {
        border-radius: 999px !important;
        padding: 6px 2px !important;
        min-height: 38px !important;
        font-size: 11px !important;
        line-height: 1.15 !important;
        white-space: pre-line !important;
        border: none !important;
        box-shadow: none !important;
    }
    div[data-testid="stHorizontalBlock"]:has(#bottom-nav-marker) button p {
        font-size: 11px !important;
        line-height: 1.15 !important;
        margin: 0 !important;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# TELA DE LOGIN (USUÁRIO E SENHA)
# ==============================================================================
if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None

if st.session_state.usuario_logado is None:
    st.write("")
    st.write("")
    _, col_login, _ = st.columns([1, 2, 1])
    with col_login:
        st.markdown("""
        <div class="white-card" style="text-align:center; padding: 28px 24px;">
            <div style="font-size: 40px; margin-bottom: 6px;">🌸</div>
            <div style="font-family: 'Playfair Display', serif; font-size: 26px; font-weight: 700; color: #1F1B24;">Portal Finanças</div>
            <div style="font-size: 13px; color: #7A6E7D; margin-top: 4px;">Acesso restrito • Conta Conjunta</div>
        </div>
        """, unsafe_allow_html=True)

        with st.form("form_login"):
            usuarios_validos = dict(st.secrets.get("usuarios", {"Roberto": "1234", "Nathalia": "1234"}))
            user_input = st.selectbox("Quem está acessando?", list(usuarios_validos.keys()))
            senha_input = st.text_input("Senha", type="password", placeholder="Digite sua senha")
            entrar = st.form_submit_button("Entrar no Portal", type="primary")

            if entrar:
                if str(usuarios_validos.get(user_input)) == str(senha_input):
                    st.session_state.usuario_logado = user_input
                    st.rerun()
                else:
                    st.error("Senha incorreta. Tente novamente.")
    st.stop()

# ==============================================================================
# DAQUI PARA BAIXO: PORTAL LOGADO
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

# --- CABEÇALHO PERSONALIZADO + BOTÃO SAIR ---
col_top1, col_top2 = st.columns([4, 1])
with col_top1:
    st.markdown(f'<div class="top-date">{data_extenso}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="top-greeting">Olá, {usuario_atual}</div>', unsafe_allow_html=True)
with col_top2:
    if st.button("🔒 Sair", key="btn_logout"):
        st.session_state.usuario_logado = None
        st.rerun()

f1, f2 = st.columns(2)
with f1:
    meses_disp = sorted(list(set(df_lanc["Mes_Referencia"].astype(str).tolist() + [mes_atual])), reverse=True) if not df_lanc.empty else [mes_atual]
    filtro_mes = st.selectbox("Período", meses_disp, index=0, label_visibility="collapsed")
with f2:
    filtro_resp = st.selectbox("Pessoa", ["Todos", "Roberto", "Nathalia", "Ambos"], label_visibility="collapsed")

df_l_filt = df_lanc[df_lanc["Mes_Referencia"].astype(str) == filtro_mes].copy() if not df_lanc.empty else pd.DataFrame()
if not df_l_filt.empty and filtro_resp != "Todos":
    df_l_filt = df_l_filt[df_l_filt["Responsavel"] == filtro_resp]

receitas = float(df_l_filt[df_l_filt["Tipo"] == "Receita"]["Valor"].sum()) if not df_l_filt.empty else 0.0
despesas = float(df_l_filt[df_l_filt["Tipo"] == "Despesa"]["Valor"].sum()) if not df_l_filt.empty else 0.0

df_c_filt = df_contas.copy()
if not df_c_filt.empty and filtro_resp != "Todos":
    df_c_filt = df_c_filt[df_c_filt["Responsavel"] == filtro_resp]

pendentes_val = float(df_c_filt[df_c_filt["Status_Mes"] == "Pendente"]["Valor_Previsto"].sum()) if not df_c_filt.empty else 0.0
qtd_pendentes = len(df_c_filt[df_c_filt["Status_Mes"] == "Pendente"]) if not df_c_filt.empty else 0

df_o_filt = df_orc.copy()
if not df_o_filt.empty and filtro_resp != "Todos":
    df_o_filt = df_o_filt[df_o_filt["Responsavel"].isin([filtro_resp, "Ambos"])]

orcamento_total = float(df_o_filt["Orcamento_Mensal"].sum()) if not df_o_filt.empty else 0.0
liberado_gastar = orcamento_total - despesas
pct_orc_usado = min(despesas / orcamento_total, 1.0) if orcamento_total > 0 else 0.0

# ==============================================================================
# PÁGINA 1: INÍCIO
# ==============================================================================
if st.session_state.pagina_atual == "Início":
    st.markdown('<div class="section-kicker">ORÇAMENTO DO MÊS</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Disponível para gastar</div>', unsafe_allow_html=True)

    cor_status_orc = "Dentro do limite" if liberado_gastar >= 0 else "Orçamento estourado"
    st.markdown(f"""
    <div class="hero-budget">
        <div class="hero-label">LIBERADO PARA GASTAR ({filtro_mes})</div>
        <div class="hero-value">R$ {liberado_gastar:,.2f}</div>
        <div class="hero-sub">Gasto: <strong>R$ {despesas:,.2f}</strong> de R$ {orcamento_total:,.2f} previstos • {cor_status_orc}</div>
    </div>
    """, unsafe_allow_html=True)
    st.progress(pct_orc_usado)

    k1, k2, k3 = st.columns(3)
    k1.markdown(f'<div class="kpi-box"><div class="kpi-lbl">Entradas</div><div class="kpi-num" style="color:#10B981;">R$ {receitas:,.2f}</div></div>', unsafe_allow_html=True)
    k2.markdown(f'<div class="kpi-box"><div class="kpi-lbl">Saídas</div><div class="kpi-num" style="color:#E91E63;">R$ {despesas:,.2f}</div></div>', unsafe_allow_html=True)
    k3.markdown(f'<div class="kpi-box"><div class="kpi-lbl">A Pagar ({qtd_pendentes})</div><div class="kpi-num" style="color:#D97706;">R$ {pendentes_val:,.2f}</div></div>', unsafe_allow_html=True)

    st.write("")
    st.markdown('<div class="section-kicker">ACOMPANHAMENTO POR CATEGORIA</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Quanto resta em cada orçamento</div>', unsafe_allow_html=True)

    if not df_o_filt.empty:
        gastos_por_cat = df_l_filt[df_l_filt["Tipo"] == "Despesa"].groupby("Categoria")["Valor"].sum().to_dict() if not df_l_filt.empty else {}
        cols_orc = st.columns(2)
        for i, (_, r_orc) in enumerate(df_o_filt.iterrows()):
            cat_nome = r_orc["Categoria"]
            lim_cat = float(r_orc["Orcamento_Mensal"])
            gasto_cat = float(gastos_por_cat.get(cat_nome, 0.0))
            livre_cat = lim_cat - gasto_cat
            pct_cat = min(gasto_cat / lim_cat, 1.0) if lim_cat > 0 else 0.0

            with cols_orc[i % 2]:
                cor_livre = "#10B981" if livre_cat >= 0 else "#DC2626"
                st.markdown(f"""
                <div class="white-card">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <strong style="font-size:15px;">{cat_nome}</strong>
                        <span style="font-size:13px; font-weight:700; color:{cor_livre};">Livre: R$ {livre_cat:,.2f}</span>
                    </div>
                    <div style="font-size:12px; color:#7A6E7D; margin-top:4px;">
                        Gasto R$ {gasto_cat:,.2f} de R$ {lim_cat:,.2f}
                    </div>
                </div>
                """, unsafe_allow_html=True)
                st.progress(pct_cat)

    st.markdown('<div class="section-kicker">PRÓXIMOS VENCIMENTOS</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Contas pendentes do mês</div>', unsafe_allow_html=True)

    pendentes_df = df_c_filt[df_c_filt["Status_Mes"] == "Pendente"].sort_values(by="Dia_Vencimento") if not df_c_filt.empty else pd.DataFrame()
    if pendentes_df.empty:
        st.markdown('<div class="white-card card-accent-green">🎉 <strong>Tudo em dia!</strong> Nenhuma conta pendente neste mês.</div>', unsafe_allow_html=True)
    else:
        for _, r_p in pendentes_df.head(4).iterrows():
            st.markdown(f"""
            <div class="white-card card-accent-pink" style="padding:14px 18px; margin-bottom:10px;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <strong>{r_p['Conta']}</strong> <span class="tag-pink">{r_p['Responsavel']}</span>
                        <div style="font-size:12px; color:#7A6E7D;">Vence dia {int(r_p['Dia_Vencimento'])} • {r_p['Categoria']}</div>
                    </div>
                    <div style="font-size:16px; font-weight:700; color:#C2185B;">R$ {float(r_p['Valor_Previsto']):,.2f}</div>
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
                        ws_contas.append_row([novo_id, nc_nome.strip(), nc_cat, int(nc_dia), float(nc_val), nc_resp, "Pendente", mes_atual])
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
                        ws_contas.update(f"B{linha}:E{linha}", [[ed_nome.strip(), row_s["Categoria"], int(ed_dia), float(ed_val)]])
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
                lbl = ("⚠️ Confirmar Reversão" if aguardando else "↩️ Reverter") if pago else ("⚡ Clique novamente p/ Confirmar!" if aguardando else "🌸 Marcar Pago (2x)")
                if st.button(lbl, key=f"btn_c_{row['ID']}", type="primary" if not pago else "secondary"):
                    if checar_duplo_clique(f"conta_{row['ID']}"):
                        novo_st = "Pendente" if pago else "Pago"
                        linha = int(idx) + 2
                        ws_contas.update_cell(linha, 7, novo_st)
                        ws_contas.update_cell(linha, 8, mes_atual)
                        if novo_st == "Pago":
                            novo_id = int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1) if not df_lanc.empty else 1
                            ws_lanc.append_row([novo_id, hoje.strftime("%Y-%m-%d"), mes_atual, "Despesa", row["Categoria"], f"Pgto: {row['Conta']}", float(row["Valor_Previsto"]), row["Responsavel"], "Conta Conjunta", "Realizado"])
                        st.rerun()
                    else:
                        st.rerun()

# ==============================================================================
# PÁGINA 3: LANÇAR NOVO GASTO OU RECEITA
# ==============================================================================
elif st.session_state.pagina_atual == "Lançar":
    st.markdown('<div class="section-kicker">REGISTRO RÁPIDO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Novo Lançamento na Conta</div>', unsafe_allow_html=True)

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

        if st.form_submit_button("🌸 Salvar Lançamento", type="primary"):
            if f_desc.strip():
                novo_id = int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1) if not df_lanc.empty else 1
                ws_lanc.append_row([novo_id, f_data.strftime("%Y-%m-%d"), f_data.strftime("%Y-%m"), f_tipo, f_cat, f_desc.strip(), float(f_valor), f_resp, f_pag, "Realizado"])
                st.success("Lançamento salvo com sucesso!")
                time.sleep(0.8)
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
# PÁGINA 5: ORÇAMENTOS, CARTÕES & METAS
# ==============================================================================
elif st.session_state.pagina_atual == "Metas":
    st.markdown('<div class="section-kicker">PLANEJAMENTO</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-title">Orçamentos Mensais, Cartões & Metas</div>', unsafe_allow_html=True)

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
                    ws_metas.append_row([nm_item.strip(), nm_tipo, float(nm_lim), float(nm_atu), nm_resp, nm_obs.strip()])
                    st.rerun()

    if not df_metas.empty:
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
# BARRA DE NAVEGAÇÃO INFERIOR FIXA (RESPONSIVA PARA CELULAR)
# ==============================================================================
nav_cols = st.columns(5)
abas_nav = [
    ("Início", "🏠\nInício"),
    ("Contas", "📌\nContas"),
    ("Lançar", "➕\nLançar"),
    ("Extrato", "📊\nExtrato"),
    ("Metas", "🎯\nMetas")
]

with nav_cols[0]:
    st.markdown('<div id="bottom-nav-marker"></div>', unsafe_allow_html=True)

for col_n, (chave, rotulo) in zip(nav_cols, abas_nav):
    with col_n:
        ativo = (st.session_state.pagina_atual == chave)
        if st.button(rotulo, key=f"nav_{chave}", type="primary" if ativo else "secondary"):
            st.session_state.pagina_atual = chave
            st.rerun()
