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
    page_icon="💳",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- ESTILO DARK & CARDS ---
st.markdown("""
<style>
    .stApp { background-color: #0E1117; color: #FAFAFA; }
    .metric-card {
        background-color: #161B22;
        border: 1px solid #30363D;
        border-radius: 10px;
        padding: 16px;
        text-align: center;
    }
    .metric-title { font-size: 13px; color: #8B949E; margin-bottom: 4px; }
    .metric-value { font-size: 24px; font-weight: 700; color: #F0F6FC; }
    .conta-card {
        background-color: #161B22;
        border-left: 5px solid #F85149;
        border-top: 1px solid #30363D;
        border-right: 1px solid #30363D;
        border-bottom: 1px solid #30363D;
        border-radius: 8px;
        padding: 12px 14px;
        margin-bottom: 8px;
    }
    .conta-paga { border-left-color: #2EA043; opacity: 0.78; }
    .conta-alerta { border-left-color: #D29922; }
    .meta-card {
        background-color: #161B22;
        border: 1px solid #30363D;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 12px;
    }
    .tag-resp {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 12px;
        font-size: 11px;
        font-weight: 600;
        background-color: #21262D;
        color: #58A6FF;
        border: 1px solid #30363D;
    }
    div.stButton > button {
        width: 100%;
        border-radius: 6px;
        font-weight: 600;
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

# --- ESTADO DE CONFIRMAÇÃO (DUPLO CLIQUE) ---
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

# --- CARREGAR DADOS & RESET MENSAL DE CONTAS FIXAS ---
hoje = datetime.now()
mes_atual = hoje.strftime("%Y-%m")

df_lanc = pd.DataFrame(ws_lanc.get_all_records())
df_contas = pd.DataFrame(ws_contas.get_all_records())
df_metas = pd.DataFrame(ws_metas.get_all_records())

if not df_lanc.empty and "Valor" in df_lanc.columns:
    df_lanc["Valor"] = df_lanc["Valor"].apply(limpar_valor)

if not df_contas.empty and "Valor_Previsto" in df_contas.columns:
    df_contas["Valor_Previsto"] = df_contas["Valor_Previsto"].apply(limpar_valor)

if not df_metas.empty:
    if "Limite_ou_Meta" in df_metas.columns:
        df_metas["Limite_ou_Meta"] = df_metas["Limite_ou_Meta"].apply(limpar_valor)
    if "Valor_Atual" in df_metas.columns:
        df_metas["Valor_Atual"] = df_metas["Valor_Atual"].apply(limpar_valor)

# Reseta contas fixas automaticamente se virou o mês
if not df_contas.empty and "Mes_Atualizado" in df_contas.columns:
    precisa_reset = False
    for idx, row in df_contas.iterrows():
        if str(row["Mes_Atualizado"]) != mes_atual:
            ws_contas.update_cell(idx + 2, 7, "Pendente")
            ws_contas.update_cell(idx + 2, 8, mes_atual)
            precisa_reset = True
    if precisa_reset:
        st.rerun()

# --- CABEÇALHO E FILTROS ---
col_t1, col_t2, col_t3 = st.columns([3, 1.2, 1.2])
with col_t1:
    st.title("💳 Portal Finanças — Conta Conjunta")
with col_t2:
    meses_disp = sorted(list(set(df_lanc["Mes_Referencia"].astype(str).tolist() + [mes_atual])), reverse=True) if not df_lanc.empty else [mes_atual]
    filtro_mes = st.selectbox("Mês", meses_disp, index=0)
with col_t3:
    filtro_resp = st.selectbox("Responsável", ["Todos", "Roberto", "Nathalia", "Ambos"])

# Filtra lançamentos
df_l_filt = df_lanc[df_lanc["Mes_Referencia"].astype(str) == filtro_mes].copy() if not df_lanc.empty else pd.DataFrame()
if not df_l_filt.empty and filtro_resp != "Todos":
    df_l_filt = df_l_filt[df_l_filt["Responsavel"] == filtro_resp]

receitas = float(df_l_filt[df_l_filt["Tipo"] == "Receita"]["Valor"].sum()) if not df_l_filt.empty else 0.0
despesas = float(df_l_filt[df_l_filt["Tipo"] == "Despesa"]["Valor"].sum()) if not df_l_filt.empty else 0.0
saldo = receitas - despesas

# Filtra contas fixas
df_c_filt = df_contas.copy()
if not df_c_filt.empty and filtro_resp != "Todos":
    df_c_filt = df_c_filt[df_c_filt["Responsavel"] == filtro_resp]

pendentes_val = float(df_c_filt[df_c_filt["Status_Mes"] == "Pendente"]["Valor_Previsto"].sum()) if not df_c_filt.empty else 0.0

# --- CARDS DE RESUMO ---
m1, m2, m3, m4 = st.columns(4)
m1.markdown(f'<div class="metric-card"><div class="metric-title">ENTRADAS ({filtro_mes})</div><div class="metric-value" style="color:#2EA043;">R$ {receitas:,.2f}</div></div>', unsafe_allow_html=True)
m2.markdown(f'<div class="metric-card"><div class="metric-title">SAÍDAS LANÇADAS</div><div class="metric-value" style="color:#F85149;">R$ {despesas:,.2f}</div></div>', unsafe_allow_html=True)
m3.markdown(f'<div class="metric-card"><div class="metric-title">SALDO ATUAL</div><div class="metric-value">R$ {saldo:,.2f}</div></div>', unsafe_allow_html=True)
m4.markdown(f'<div class="metric-card"><div class="metric-title">CONTAS A PAGAR</div><div class="metric-value" style="color:#D29922;">R$ {pendentes_val:,.2f}</div></div>', unsafe_allow_html=True)

st.write("")

# --- ABAS PRINCIPAIS ---
tab_contas, tab_extrato, tab_metas = st.tabs([
    "📌 Contas a Pagar (Cards)",
    "💸 Fluxo de Caixa & Novo Gasto",
    "🎯 Cartões & Metas"
])

# ==========================================
# ABA 1: CONTAS A PAGAR (CARDS + CADASTRO/EDIÇÃO)
# ==========================================
with tab_contas:
    col_g1, col_g2 = st.columns(2)

    with col_g1:
        with st.expander("➕ Cadastrar Nova Conta Fixa"):
            with st.form("form_nova_conta", clear_on_submit=True):
                nc_nome = st.text_input("Nome da Conta", placeholder="Ex: Condomínio, Internet, Energia...")
                c1, c2 = st.columns(2)
                nc_cat = c1.selectbox("Categoria", ["Moradia", "Assinaturas", "Saúde", "Transporte", "Educação", "Outros"])
                nc_dia = c2.number_input("Dia Vencimento", min_value=1, max_value=31, value=10)
                c3, c4 = st.columns(2)
                nc_val = c3.number_input("Valor Previsto (R$)", min_value=0.01, step=10.0, format="%.2f")
                nc_resp = c4.selectbox("Responsável", ["Ambos", "Roberto", "Nathalia"])

                if st.form_submit_button("Adicionar Conta Fixa", type="primary"):
                    if nc_nome.strip():
                        novo_id = int(pd.to_numeric(df_contas["ID"], errors="coerce").max() + 1) if not df_contas.empty else 1
                        ws_contas.append_row([
                            novo_id,
                            nc_nome.strip(),
                            nc_cat,
                            int(nc_dia),
                            float(nc_val),
                            nc_resp,
                            "Pendente",
                            mes_atual
                        ])
                        st.success(f"Conta '{nc_nome}' cadastrada!")
                        st.rerun()
                    else:
                        st.warning("Informe o nome da conta.")

    with col_g2:
        with st.expander("✏️ Editar ou Excluir Conta Fixa"):
            if df_contas.empty:
                st.info("Nenhuma conta cadastrada.")
            else:
                opcoes_contas = {f"{r['ID']} - {r['Conta']} (R$ {float(r['Valor_Previsto']):,.2f})": idx for idx, r in df_contas.iterrows()}
                sel_conta_label = st.selectbox("Selecione a conta", list(opcoes_contas.keys()))
                idx_sel = opcoes_contas[sel_conta_label]
                row_sel = df_contas.loc[idx_sel]

                with st.form("form_editar_conta"):
                    ed_nome = st.text_input("Nome da Conta", value=str(row_sel["Conta"]))
                    ec1, ec2 = st.columns(2)
                    cats = ["Moradia", "Assinaturas", "Saúde", "Transporte", "Educação", "Outros"]
                    cat_idx = cats.index(row_sel["Categoria"]) if row_sel["Categoria"] in cats else 0
                    ed_cat = ec1.selectbox("Categoria", cats, index=cat_idx)
                    ed_dia = ec2.number_input("Dia Vencimento", min_value=1, max_value=31, value=int(row_sel["Dia_Vencimento"]))
                    ec3, ec4 = st.columns(2)
                    ed_val = ec3.number_input("Valor Previsto (R$)", min_value=0.01, value=float(row_sel["Valor_Previsto"]), step=10.0, format="%.2f")
                    resps = ["Ambos", "Roberto", "Nathalia"]
                    resp_idx = resps.index(row_sel["Responsavel"]) if row_sel["Responsavel"] in resps else 0
                    ed_resp = ec4.selectbox("Responsável", resps, index=resp_idx)

                    b1, b2 = st.columns(2)
                    salvar_ed = b1.form_submit_button("💾 Salvar Alterações", type="primary")
                    excluir_ed = b2.form_submit_button("🗑️ Excluir Conta")

                    if salvar_ed and ed_nome.strip():
                        linha_sheet = int(idx_sel) + 2
                        ws_contas.update(f"B{linha_sheet}:F{linha_sheet}", [[
                            ed_nome.strip(), ed_cat, int(ed_dia), float(ed_val), ed_resp
                        ]])
                        st.success("Conta atualizada!")
                        st.rerun()

                    if excluir_ed:
                        ws_contas.delete_rows(int(idx_sel) + 2)
                        st.warning("Conta removida.")
                        st.rerun()

    st.divider()

    if df_c_filt.empty:
        st.info("Nenhuma conta fixa cadastrada para este filtro.")
    else:
        pendentes = df_c_filt[df_c_filt["Status_Mes"] == "Pendente"]
        if pendentes.empty:
            st.success("🎉 TODAS AS CONTAS DO MÊS ESTÃO PAGAS!")

        df_c_ord = df_c_filt.sort_values(by=["Status_Mes", "Dia_Vencimento"], ascending=[False, True])

        cols = st.columns(3)
        for i, (idx, row) in enumerate(df_c_ord.iterrows()):
            pago = row["Status_Mes"] == "Pago"
            dia_venc = int(row["Dia_Vencimento"])
            atrasado = (not pago) and (hoje.day > dia_venc) and (filtro_mes == mes_atual)
            alerta = (not pago) and (0 <= dia_venc - hoje.day <= 3) and (filtro_mes == mes_atual)

            classe_card = "conta-card conta-paga" if pago else ("conta-card conta-alerta" if alerta else "conta-card")
            badge_sla = "✅ PAGO" if pago else ("🚨 VENCIDA" if atrasado else (f"⚠️ Vence dia {dia_venc}" if alerta else f"📅 Dia {dia_venc}"))

            with cols[i % 3]:
                st.markdown(f"""
                <div class="{classe_card}">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <strong>{row['Conta']}</strong>
                        <span class="tag-resp">{row['Responsavel']}</span>
                    </div>
                    <div style="font-size:18px; font-weight:700; margin:6px 0;">R$ {float(row['Valor_Previsto']):,.2f}</div>
                    <div style="font-size:12px; color:#8B949E;">{row['Categoria']} • {badge_sla}</div>
                </div>
                """, unsafe_allow_html=True)

                aguardando = (st.session_state.confirmar_id == f"conta_{row['ID']}")
                if pago:
                    lbl_btn = "⚠️ Clique p/ Reverter" if aguardando else "↩️ Reverter"
                else:
                    lbl_btn = "⚡ Confirmar Pagamento!" if aguardando else "✔️ Marcar Pago (2x)"

                if st.button(lbl_btn, key=f"btn_c_{row['ID']}", type="primary" if not pago else "secondary"):
                    if checar_duplo_clique(f"conta_{row['ID']}"):
                        novo_status = "Pendente" if pago else "Pago"
                        linha_sheet = int(idx) + 2
                        ws_contas.update_cell(linha_sheet, 7, novo_status)
                        ws_contas.update_cell(linha_sheet, 8, mes_atual)

                        if novo_status == "Pago":
                            novo_id = int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1) if not df_lanc.empty else 1
                            ws_lanc.append_row([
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
                            ])
                        st.rerun()
                    else:
                        st.rerun()

# ==========================================
# ABA 2: FLUXO DE CAIXA & NOVO GASTO
# ==========================================
with tab_extrato:
    c_form, c_tab = st.columns([1, 2])
    with c_form:
        st.subheader("➕ Novo Lançamento")
        with st.form("form_lancamento", clear_on_submit=True):
            f_tipo = st.selectbox("Tipo", ["Despesa", "Receita"])
            f_desc = st.text_input("Descrição", placeholder="Ex: Mercado, Jantar, Salário...")
            f_cat = st.selectbox("Categoria", ["Moradia", "Alimentação", "Restaurante/Lazer", "Transporte", "Saúde", "Assinaturas", "Salário/Renda", "Outros"])
            f_valor = st.number_input("Valor (R$)", min_value=0.01, step=10.0, format="%.2f")
            f_resp = st.selectbox("Quem gastou / recebeu?", ["Roberto", "Nathalia", "Ambos"])
            f_pag = st.selectbox("Forma de Pagamento", ["Conta Conjunta", "Cartão Crédito", "Pix", "Débito"])
            f_data = st.date_input("Data", value=hoje)

            if st.form_submit_button("Salvar Lançamento", type="primary"):
                if f_desc.strip():
                    novo_id = int(pd.to_numeric(df_lanc["ID"], errors="coerce").max() + 1) if not df_lanc.empty else 1
                    ws_lanc.append_row([
                        novo_id,
                        f_data.strftime("%Y-%m-%d"),
                        f_data.strftime("%Y-%m"),
                        f_tipo,
                        f_cat,
                        f_desc.strip(),
                        float(f_valor),
                        f_resp,
                        f_pag,
                        "Realizado"
                    ])
                    st.success("Lançamento registrado!")
                    st.rerun()
                else:
                    st.warning("Informe uma descrição.")

    with c_tab:
        st.subheader("📋 Extrato do Período")
        if not df_l_filt.empty:
            st.dataframe(
                df_l_filt[["Data", "Tipo", "Categoria", "Descricao", "Valor", "Responsavel", "Forma_Pagamento"]],
                use_container_width=True,
                hide_index=True
            )
            st.subheader("📊 Gastos por Categoria")
            gastos_cat = df_l_filt[df_l_filt["Tipo"] == "Despesa"].groupby("Categoria")["Valor"].sum()
            if not gastos_cat.empty:
                st.bar_chart(gastos_cat)
        else:
            st.info("Sem lançamentos para o filtro selecionado.")

# ==========================================
# ABA 3: CARTÕES & METAS (GESTÃO COMPLETA)
# ==========================================
with tab_metas:
    col_m1, col_m2 = st.columns(2)

    with col_m1:
        with st.expander("➕ Novo Cartão ou Meta"):
            with st.form("form_nova_meta", clear_on_submit=True):
                nm_item = st.text_input("Nome", placeholder="Ex: Cartão Itaú, Reserva Emergência, Viagem...")
                mc1, mc2 = st.columns(2)
                nm_tipo = mc1.selectbox("Tipo", ["Cartão de Crédito", "Meta de Reserva"])
                nm_resp = mc2.selectbox("Responsável", ["Ambos", "Roberto", "Nathalia"])
                mc3, mc4 = st.columns(2)
                nm_lim = mc3.number_input("Limite ou Meta Total (R$)", min_value=1.0, step=100.0, format="%.2f")
                nm_atu = mc4.number_input("Valor Atual / Fatura (R$)", min_value=0.0, step=50.0, format="%.2f")
                nm_obs = st.text_input("Observação", placeholder="Ex: Fecha dia 15 / Meta até dez/2027")

                if st.form_submit_button("Cadastrar", type="primary"):
                    if nm_item.strip():
                        ws_metas.append_row([
                            nm_item.strip(),
                            nm_tipo,
                            float(nm_lim),
                            float(nm_atu),
                            nm_resp,
                            nm_obs.strip()
                        ])
                        st.success("Cadastrado com sucesso!")
                        st.rerun()
                    else:
                        st.warning("Informe o nome do cartão ou meta.")

    with col_m2:
        with st.expander("🔄 Atualizar Valor / Fatura / Meta"):
            if df_metas.empty:
                st.info("Nenhum item cadastrado.")
            else:
                opcoes_metas = {f"{r['Item']} ({r['Tipo']})": idx for idx, r in df_metas.iterrows()}
                sel_meta_label = st.selectbox("Selecione o item", list(opcoes_metas.keys()))
                idx_m = opcoes_metas[sel_meta_label]
                row_m = df_metas.loc[idx_m]

                with st.form("form_atualizar_meta"):
                    modo_att = st.radio(
                        "Como deseja atualizar?",
                        ["Definir novo valor total", "Somar valor ao atual (+)", "Subtrair valor (-)"],
                        horizontal=True
                    )
                    val_input = st.number_input("Valor (R$)", min_value=0.0, value=float(row_m["Valor_Atual"]) if modo_att == "Definir novo valor total" else 0.0, step=50.0, format="%.2f")
                    novo_lim = st.number_input("Limite / Meta Total (R$)", min_value=1.0, value=float(row_m["Limite_ou_Meta"]), step=100.0, format="%.2f")
                    nova_obs = st.text_input("Observação", value=str(row_m["Observacao"]))

                    bm1, bm2 = st.columns(2)
                    btn_att = bm1.form_submit_button("💾 Atualizar", type="primary")
                    btn_del_m = bm2.form_submit_button("🗑️ Excluir")

                    if btn_att:
                        atual_base = float(row_m["Valor_Atual"])
                        if modo_att == "Definir novo valor total":
                            valor_final = float(val_input)
                        elif modo_att == "Somar valor (+)":
                            valor_final = atual_base + float(val_input)
                        else:
                            valor_final = max(0.0, atual_base - float(val_input))

                        linha_m = int(idx_m) + 2
                        ws_metas.update(f"C{linha_m}:F{linha_m}", [[
                            float(novo_lim), valor_final, row_m["Responsavel"], nova_obs.strip()
                        ]])
                        st.success("Atualizado!")
                        st.rerun()

                    if btn_del_m:
                        ws_metas.delete_rows(int(idx_m) + 2)
                        st.warning("Item excluído.")
                        st.rerun()

    st.divider()

    if df_metas.empty:
        st.info("Cadastre seus cartões e metas no botão acima.")
    else:
        df_m_filt = df_metas.copy()
        if filtro_resp != "Todos":
            df_m_filt = df_m_filt[df_m_filt["Responsavel"] == filtro_resp]

        cols_m = st.columns(2)
        for i, (_, row) in enumerate(df_m_filt.iterrows()):
            limite = float(row["Limite_ou_Meta"])
            atual = float(row["Valor_Atual"])
            pct = min(atual / limite, 1.0) if limite > 0 else 0.0
            restante = limite - atual
            icone = "💳" if row["Tipo"] == "Cartão de Crédito" else "🎯"
            lbl_rest = f"Disponível: R$ {restante:,.2f}" if row["Tipo"] == "Cartão de Crédito" else f"Falta: R$ {max(0.0, restante):,.2f}"

            with cols_m[i % 2]:
                st.markdown(f"""
                <div class="meta-card">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <span style="font-size:16px; font-weight:700;">{icone} {row['Item']}</span>
                        <span class="tag-resp">{row['Responsavel']}</span>
                    </div>
                    <div style="margin-top:8px; font-size:14px;">
                        <strong>R$ {atual:,.2f}</strong> de R$ {limite:,.2f} ({pct*100:.0f}%) • <span style="color:#8B949E;">{lbl_rest}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                st.progress(pct)
                if row["Observacao"]:
                    st.caption(f"📝 {row['Observacao']}")
                    