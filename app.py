"""N|R · Finanças da casa. Streamlit + Google Sheets. Valores em centavos."""

import os, io, re, time, base64, json, uuid, calendar, hashlib, hmac, zlib, threading, html, statistics
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict, Counter
from pathlib import Path
import streamlit as st
import pandas as pd
import gspread
from google.oauth2.service_account import Credentials
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from PIL import Image

TZ = ZoneInfo("America/Sao_Paulo")


def now():
    return datetime.now(TZ)


def uid():
    return uuid.uuid4().hex


def cents(v):
    s = str(v).replace("R$", "").replace(" ", "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return int((Decimal(s or "0") * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def money(x):
    return (
        ("−" if x < 0 else "")
        + "R$ "
        + f"{abs(x)//100:,}".replace(",", ".")
        + f",{abs(x)%100:02d}"
    )


def day(s):
    if isinstance(s, (int, float)):
        return date(1899, 12, 30) + timedelta(days=int(s))
    return pd.to_datetime(str(s), dayfirst="/" in str(s), errors="raise").date()


def shift(d, n=0, k=None):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(k or d.day, calendar.monthrange(y, m + 1)[1]))


def ym(d):
    return str(d)[:7]


def br(d):
    return day(d).strftime("%d/%m/%Y")


def monthlabel(m):
    return m[5:] + "/" + m[:4]


def due(d, c):
    cut = shift(d, 0, c["cut"])
    if d >= cut:
        cut = shift(d, 1, c["cut"])
    return shift(cut, int(c["due"] <= c["cut"]), c["due"])


def pack(obj):
    return base64.b64encode(
        zlib.compress(
            json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
        )
    ).decode()


def unpack(x):
    return json.loads(zlib.decompress(base64.b64decode(x)))


def digest(x):
    return hashlib.sha256(x.encode()).hexdigest()


def parts(x):
    return [x[i : i + 39000] for i in range(0, len(x), 39000)]


def item(kind, name, v=0, owner="Ambos", **kw):
    return dict(id=uid(), kind=kind, name=name.strip(), v=int(v), owner=owner, **kw)


def tx(name, v, d, typ="Despesa", owner="Ambos", cat="Outros", **kw):
    return item("tx", name, v, owner, date=str(d), typ=typ, cat=cat, **kw)


def splitbuy(name, v, d, n, card=None, **kw):
    a = due(d, card) if card else d
    group = uid()
    if v < n:
        raise ValueError("O valor deve cobrir pelo menos um centavo por parcela.")
    return [
        tx(
            name + (f" ({i+1}/{n})" if n > 1 else ""),
            v // n + int(i < v % n),
            shift(a, i, card["due"] if card else None),
            card=card["id"] if card else "",
            purchase=str(d),
            group=group,
            **kw,
        )
        for i in range(n)
    ]


OLD = ["Lancamentos", "Contas_Fixas", "Metas_Cartoes", "Orcamentos"]
LOG = "NR_Diario_v2"
HEADER = ["Operacao", "Parte", "Total", "SHA256", "Conteudo"]


def legacy(sheets):
    out = []
    for title, rows in zip(OLD, sheets):
        if not rows:
            continue
        fields = [str(h).strip() for h in rows[0]]
        for ix, r in enumerate(rows[1:], 2):
            if not any(str(x).strip() for x in r):
                continue
            x = dict(zip(fields, r))
            try:
                o = str(x.get("Responsavel") or "Ambos").strip()
                if title == OLD[0]:
                    d = day(x["Data"])
                    typ = x["Tipo"].strip()
                    if typ not in ("Receita", "Despesa"):
                        raise ValueError()
                    p = tx(
                        str(x.get("Descricao") or "Sem descrição"),
                        cents(x["Valor"]),
                        d,
                        typ,
                        o,
                        str(x.get("Categoria") or "Outros"),
                        method=str(x.get("Forma_Pagamento", "")),
                    )
                    if re.match(r"^Pgto:.*(cart[aã]o|fatura)", p["name"], re.I):
                        p["review"] = True
                elif title == OLD[1]:
                    paid = (
                        str(x.get("Mes_Atualizado", ""))
                        if str(x.get("Status_Mes", "")).strip() == "Pago"
                        else ""
                    )
                    p = item(
                        "bill",
                        x["Conta"],
                        cents(x["Valor_Previsto"]),
                        o,
                        k=int(x.get("Dia_Vencimento", x.get("Dia_Num"))),
                        cat=x["Categoria"],
                        paid=paid,
                    )
                    if not 1 <= p["k"] <= 31:
                        raise ValueError()
                elif title == OLD[2]:
                    p = item(
                        "card" if "cart" in x["Tipo"].lower() else "goal",
                        x["Item"],
                        cents(x["Limite_ou_Meta"]),
                        o,
                        initial=cents(x["Valor_Atual"]),
                        obs=str(r[5] if len(r) > 5 else ""),
                    )
                else:
                    p = item("budget", x["Categoria"], cents(x["Orcamento_Mensal"]), o)
                if p["v"] < 0 or not p["name"]:
                    raise ValueError()
                if p["kind"] == "bill":
                    p["from_month"] = p.get("paid") or str(
                        x.get("Mes_Atualizado") or ym(now().date())
                    )
                    if not re.fullmatch(r"\d{4}-\d{2}", p["from_month"]):
                        p["from_month"] = ym(now().date())
                p.update(old=True, source=f"{title} {ix}", original=x)
                out.append(p)
            except Exception as e:
                raise ValueError(
                    f"Confira {title}, linha {ix}. Importação interrompida."
                ) from e
    return out


def replay(rows):
    if not rows or rows[0][:5] != HEADER:
        raise ValueError("Cabeçalho do diário inválido.")
    events = []
    state = {}
    seen = set()
    i = 1
    while i < len(rows):
        rid, _, n, h, _ = rows[i][:5]
        n = int(n)
        block = rows[i : i + n]
        i += n
        if (
            n < 1
            or len(block) != n
            or any(
                r[0] != rid or int(r[1]) != j or r[3] != h for j, r in enumerate(block)
            )
        ):
            raise ValueError("Gravação incompleta.")
        body = "".join(r[4] for r in block)
        if digest(body) != h:
            raise ValueError("Dados divergentes.")
        if rid in seen:
            continue
        seen.add(rid)
        e = unpack(body)
        if e["id"] != rid:
            raise ValueError("Identificador inconsistente.")
        ok = e["prev"] == (events[-1]["id"] if events else "")
        e["ok"] = ok
        if ok:
            for x in e["data"]:
                state[x["id"]] = x
        events.append(e)
    return state, events


def event(prev, user, action, changes):
    return dict(
        id=uid(),
        prev=prev,
        user=user,
        when=now().isoformat(timespec="seconds"),
        action=action,
        data=changes,
    )


def rows_for(e):
    s = pack(e)
    a = parts(s)
    return [[e["id"], str(i), str(len(a)), digest(s), b] for i, b in enumerate(a)]


def commit(ws, e):
    with lock():
        state, events = replay(ws.get_all_values())
        found = next((x for x in events if x["id"] == e["id"]), None)
        if found:
            return found["ok"]
        if e["prev"] != (events[-1]["id"] if events else ""):
            return False
        ws.append_rows(rows_for(e), value_input_option="RAW", table_range="A:E")
        events = replay(ws.get_all_values())[1]
        return next(x["ok"] for x in events if x["id"] == e["id"])


@st.cache_resource
def lock():
    return threading.RLock()


def active(state, kind):
    return [x for x in state.values() if x["kind"] == kind and not x.get("deleted")]


def model(state, today):
    t = active(state, "tx")
    basis = state["home"]
    start = day(basis["start"])

    def flow(x):
        if x.get("card") or x.get("noncash") or x["typ"] == "Transferência":
            return 0
        return x["v"] * (
            1 if x["typ"] in ("Receita", "Resgate", "Ajuste positivo") else -1
        )

    bal = {a["id"]: a["v"] for a in active(state, "bank")}
    for x in t:
        if day(x["date"]) > today or x.get("old") and day(x["date"]) <= start:
            continue
        a = x.get("bank") or "cash"
        if x["typ"] == "Transferência":
            bal[a] -= x["v"]
            bal[x["to"]] += x["v"]
        else:
            bal[a] += flow(x)
    inv = defaultdict(int)
    for c in active(state, "card"):
        if c["initial"]:
            inv[c["id"], c.get("first", str(start))] += c["initial"]
    for x in t:
        if x.get("card"):
            inv[x["card"], x["date"]] += x["v"]
        if x.get("pay"):
            inv[x["pay"], x["cycle"]] -= x["v"]

    def bills(m):
        for b in active(state, "bill"):
            if b.get("from_month", "") > m or b.get("until", "9999-12") < m:
                continue
            d = shift(day(m + "-01"), 0, b["k"])
            key = b["id"] + m
            done = b.get("paid") == m or any(x.get("bill") == key for x in t)
            yield b, d, done

    def calendar_rows(end):
        for x in t:
            d = day(x["date"])
            if today < d <= end and flow(x):
                yield d, x["name"], flow(x)
        for (cid, s), v in inv.items():
            if v > 0 and day(s) <= end:
                yield max(today, day(s)), "Fatura · " + state[cid]["name"], -v
        for j in range(
            min(0, (start.year - today.year) * 12 + start.month - today.month),
            (end.year - today.year) * 12 + end.month - today.month + 1,
        ):
            m = ym(shift(today, j))
            for b, d, done in bills(m):
                if not done and d <= end:
                    yield max(today, d), b["name"], -b["v"]

    return t, bal, dict(inv), bills, calendar_rows


def parsefile(f):
    raw = f.getvalue()
    if f.name.lower().endswith(".ofx"):
        try:
            s = raw.decode("utf8")
        except UnicodeError:
            s = raw.decode("cp1252")
        records = []
        for block in re.split(r"<STMTTRN>", s, flags=re.I)[1:]:

            def field(k):
                m = re.search("<" + k + ">([^<\r\n]+)", block, re.I)
                return m[1].strip() if m else ""

            records.append(
                [
                    datetime.strptime(field("DTPOSTED")[:8], "%Y%m%d").date(),
                    field("MEMO") or field("NAME"),
                    field("TRNAMT"),
                ]
            )
    else:
        if f.name.lower().endswith(".xlsx"):
            df = pd.read_excel(io.BytesIO(raw))
        else:
            try:
                df = pd.read_csv(io.BytesIO(raw), sep=None, engine="python", dtype=str)
            except UnicodeError:
                df = pd.read_csv(
                    io.BytesIO(raw),
                    sep=None,
                    engine="python",
                    dtype=str,
                    encoding="latin1",
                )
        import unicodedata

        df.columns = [
            unicodedata.normalize("NFKD", str(c))
            .encode("ascii", "ignore")
            .decode()
            .lower()
            .strip()
            for c in df
        ]
        records = df[["data", "descricao", "valor"]].dropna().values.tolist()
    return [(day(d), str(n), cents(v)) for d, n, v in records if cents(v)]


def summarize(state, today, m, prepared=None):
    t, bal, inv, bills, cal = prepared or model(state, today)
    budget = sum(x["v"] for x in active(state, "budget"))
    end = shift(today, 0, 31)
    future = list(cal(end))
    cash = sum(bal.values())
    inc = sum(v for _, _, v in future if v > 0)
    pending = -sum(v for _, _, v in future if v < 0)
    reserve = state["home"].get("reserve", 0)
    net = cash - pending - reserve
    spent = sum(
        x["v"] for x in t if x["typ"] == "Despesa" and ym(x["date"]) == ym(today)
    )
    fixed = sum(b["v"] for b, d, paid in bills(ym(today)) if not paid)
    free = min(net, budget - spent - fixed) if budget else net
    return (
        cash,
        pending,
        inc,
        net + inc,
        max(0, free) // ((end - today).days + 1),
        budget,
        spent,
    )


ARCHIVE = ["Referencia", "Parte", "Total", "SHA256", "Diario_NR_v2"]


class SetupIssue(ValueError):
    pass


def blank214(rows):
    return isinstance(rows,list) and all(isinstance(row,list) and all(v is None or v=="" for v in row) for row in rows)


def protected_values(ws):
    # Fórmulas que exibem uma string vazia também ocupam a aba.
    rows=ws.get_all_values(value_render_option="FORMULA")
    return [] if blank214(rows) else rows


def open_initial(book, saved):
    model_state,events=replay(saved)
    if not events or "home" not in model_state or "cash" not in model_state:
        raise SetupIssue("O arquivo precisa ser um diário N|R completo, com saldo inicial. Não use a cópia das quatro abas como diário.")
    model(model_state,now().date())
    with lock():
        try:
            target=book.worksheet(LOG)
        except gspread.WorksheetNotFound:
            try:
                target=book.add_worksheet(title=LOG,rows=max(1000,len(saved)),cols=5)
            except Exception as original:
                try:target=book.worksheet(LOG)
                except Exception:raise original
        prior=protected_values(target)
        if prior==saved:return target,saved
        if prior and prior!=[HEADER]:
            raise SetupIssue("NR_Diario_v2 já contém dados ou fórmulas. Nada foi substituído. Clique em Reconsultar diário para verificar se a configuração já terminou.")
        if target.row_count<len(saved) or target.col_count<5:
            raise SetupIssue("A aba NR_Diario_v2 não tem espaço suficiente. Amplie para pelo menos cinco colunas e "+str(len(saved))+" linhas sem excluir dados.")
        try:
            target.update(range_name="A1",values=saved,value_input_option="RAW")
        except Exception as write_error:
            try:confirmed=protected_values(target)
            except Exception:raise write_error
            if confirmed!=saved:raise write_error
        else:confirmed=protected_values(target)
        if confirmed!=saved:
            raise SetupIssue("A gravação não pôde ser conferida. Reconsulte o diário antes de repetir. Não apague abas.")
        replay(confirmed)
        return target,confirmed


def setup_message(err,phase):
    if isinstance(err,SetupIssue):return str(err)
    status=getattr(getattr(err,"response",None),"status_code",None)
    if isinstance(err,PermissionError) or status==403:
        return "O Google recusou a edição. Confira se o e-mail client_email da conta de serviço é Editor e se a aba NR_Diario_v2 está protegida."
    if status==429:return "Limite temporário do Google Sheets. Aguarde um minuto e reconsulte o diário."
    if status==401:return "O Google recusou a autenticação. Confira a conta de serviço."
    if status==400:return "O Google recusou a alteração. Confira o espaço na planilha e as dimensões da aba NR_Diario_v2."
    if phase=="restauração":return "O arquivo não passou na conferência. Selecione o JSON exportado pelo diário N|R."
    return f"Falha na etapa de {phase} ({type(err).__name__}). Reconsulte o diário antes de repetir. Não apague abas."


def archived(data):
    if blank214(data):
        return {}
    if data[0] != ARCHIVE:
        raise ValueError("Aba ocupada")
    result = {}
    i = 1
    while i < len(data):
        tag, _, n, h, _ = data[i]
        n = int(n)
        block = data[i : i + n]
        if (
            n < 1
            or len(block) != n
            or any(r[:4] != [tag, str(j), str(n), h] for j, r in enumerate(block))
        ):
            raise ValueError("Bloco incompleto")
        result[tag] = (h, block)
        i += n
    return result


def recover(pair):
    h, block = pair
    body = "".join(r[4] for r in block)
    if digest(body) != h:
        raise ValueError("Cópia inválida")
    saved = unpack(body)
    replay(saved)
    return saved


def internal_backup(book, rows, tag):
    name = "Backup_Mensal" if tag.startswith("Fecho_") else "Backup_Diario"
    with lock():
        try:
            w = book.worksheet(name)
        except gspread.WorksheetNotFound:
            w = book.add_worksheet(title=name, rows=100, cols=5)
        raw = protected_values(w)
        copies = archived(raw)
        if tag not in copies:
            body = pack(rows)
            a = parts(body)
            block = [
                [tag, str(j), str(len(a)), digest(body), part]
                for j, part in enumerate(a)
            ]
            w.append_rows(
                ([] if raw else [ARCHIVE]) + block,
                value_input_option="RAW",
                table_range="A:E",
            )
            copies = archived(w.get_all_values())
        if recover(copies[tag]) != rows:
            raise ValueError("Cópia divergente")


def backup(book, rows, tag):
    name = "NR_" + tag
    with lock():
        try:
            w = book.worksheet(name)
        except gspread.WorksheetNotFound:
            w = book.add_worksheet(title=name, rows=max(20, len(rows) + 10), cols=5)
        saved = protected_values(w)
        if not saved:
            w.update(range_name="A1", values=rows, value_input_option="RAW")
            saved = w.get_all_values()
        replay(saved)
        if saved != rows:
            raise ValueError("Cópia diferente da base.")


def wealth_now(state, bal, inv):
    savings = sum(x["initial"] for x in active(state, "goal")) + sum(
        (1 if x["typ"] == "Aporte" else -1) * x["v"]
        for x in active(state, "tx")
        if x.get("goal")
    )
    return (
        sum(bal.values())
        + sum(x["v"] for x in active(state, "asset"))
        + savings
        - sum(inv.values())
    )


def reports(m, t, prev, stats,changes=(),previous_income=None):
    def clean(s):
        return "'" + s if str(s).startswith(("=", "+", "-", "@")) else s

    lines = [
        [
            br(x["date"]),
            clean(x["name"]),
            x["typ"],
            clean(x["cat"]),
            clean(x["owner"]),
            x["v"] / 100,
        ]
        for x in t
    ]
    cols = ["Data", "Descrição", "Tipo", "Categoria", "Responsável", "Valor (R$)"]
    b = io.BytesIO()
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        pd.DataFrame(stats.items(), columns=["Indicador", "R$"]).to_excel(
            w, sheet_name="Resumo", index=False
        )
        pd.DataFrame(lines, columns=cols).to_excel(w, sheet_name="Extrato", index=False)
        for sh in w.sheets:
            for col in "ABCDEF":
                w.sheets[sh].column_dimensions[col].width = 44 if col in "AB" else 23
    pdf = io.BytesIO()
    c = Canvas(pdf, pagesize=A4)

    def header():
        c.setFillColorRGB(0.045, 0.14, 0.24)
        c.rect(0, 751, 600, 100, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica-Bold", 19)
        from reportlab.lib.utils import ImageReader
        c.drawImage(ImageReader(io.BytesIO(base64.b64decode(ICON216.split(",")[1]))),30,772,50,50,mask="auto")
        c.drawString(94, 788, "Finanças da casa   /   " + monthlabel(m))
        c.setFillColorRGB(0.05, 0.19, 0.26)
        c.setFont("Helvetica", 10)

    header()
    y = 715
    for k, v in stats.items():
        c.drawString(36, y, k)
        c.drawRightString(550, y, money(round(100 * v)))
        y -= 20
    if previous_income is not None:
        c.drawString(36,y,"Receitas anteriores "+money(previous_income)+"    Despesas anteriores "+money(prev))
        y-=18
    for cat,delta in changes[:4]:
        c.drawString(36,y,"Variacao - "+str(cat)[:38]);c.drawRightString(550,y,money(delta));y-=16
    y -= 22
    for d, n, kind, cat, o, v in lines:
        if y < 45:
            c.showPage()
            header()
            y = 715
        c.drawString(36, y, d)
        c.drawString(108, y, n[:33])
        c.drawString(310, y, kind)
        c.drawString(398, y, o[:10])
        c.drawRightString(553, y, money(round(v * 100)))
        y -= 17
    c.save()
    return pdf.getvalue(), b.getvalue()


def sample():
    a = now().date()
    d = a.replace(day=1)
    c = item(
        "card",
        "Horizonte",
        850000,
        initial=132000,
        cut=18,
        due=26,
        first=str(shift(d, 0, 26)),
        last="4829",
        brand="Visa",
        color="#164959",
    )
    return [
        c,
        item("budget", "Casa", 750000),
        item("goal", "Viagem a Gramado", 900000, initial=495000),
        item("bill", "Internet", 12990, k=25, cat="Casa"),
        item("bill", "Energia", 21450, k=28, cat="Casa"),
        tx("Salário", 820000, d, "Receita", "Roberto", "Renda"),
        tx(
            "Mercado",
            35879,
            min(a, d + timedelta(days=3)),
            owner="Nathalia",
            cat="Mercado",
        ),
        tx("Aluguel", 220000, d, cat="Casa"),
        tx("Café e padaria", 4250, a, cat="Alimentação"),
    ]


def bootstrap(data, today, cash, reserve):
    return [
        dict(id="home", kind="home", start=str(today), reserve=reserve),
        dict(id="cash", kind="bank", name="Conta conjunta", v=cash, owner="Ambos"),
    ] + data


import streamlit.components.v1 as components


ICON216 = "data:image/png;base64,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"

@st.cache_resource(show_spinner=False)
def access216():
    return threading.RLock(), {}, defaultdict(list)

def record216(profile, event):
    mutex, _, log = access216()
    with mutex:
        log[profile].insert(0,now().strftime("%d/%m/%Y · %H:%M:%S")+" — "+event)
        del log[profile][30:]

def verify216(profile, valid):
    mutex, attempts, _ = access216()
    with mutex:
        t=time.monotonic()
        times=[v for v in attempts.get(profile,[]) if t-v<300]
        if len(times)>=5:
            return "Aguarde "+str(int(300-(t-times[0]))+1)+" s para tentar novamente."
        if valid:
            attempts.pop(profile,None)
            record216(profile,"Entrada")
            return ""
        attempts[profile]=times+[t]
        record216(profile,"Tentativa sem sucesso")
        return "Limite atingido. Aguarde até 5 minutos." if len(times)==4 else "Confira o perfil e a senha."

def token216(name):
    return hashlib.sha256(name.encode()).hexdigest()[:24]

def injetar_pwa_fullscreen(icon_data_uri, theme_hex="#060e28"):
    manifest_obj = {
        "name": "N|R Finanças",
        "short_name": "N|R Finanças",
        "start_url": ".",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": theme_hex,
        "theme_color": theme_hex,
        "icons": [
            {
                "src": icon_data_uri,
                "sizes": "512x512",
                "type": icon_data_uri.split(";")[0][5:],
                "purpose": "any maskable",
            }
        ],
    }
    manifest_b64 = base64.b64encode(json.dumps(manifest_obj).encode("utf-8")).decode(
        "utf-8"
    )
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
            setMeta('apple-mobile-web-app-title', 'N|R Finanças');
            setMeta('application-name', 'N|R Finanças');
            setMeta('theme-color', '{theme_hex}');

            setLink('apple-touch-icon', '{icon_data_uri}', '512x512');
            setLink('icon', '{icon_data_uri}', '512x512');
            setLink('manifest', '{manifest_href}');
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


def sheet_key(value):
    value = str(value or "").strip()
    if not value:
        return ""
    m = re.fullmatch(
        r"https://docs[.]google[.]com/spreadsheets/(?:u/\d+/)?d/([A-Za-z0-9_-]+)(?:[/?#].*)?",
        value,
    )
    if m:
        value = m.group(1)
    if value.upper().startswith(("ID_DA_", "ID_DO_")) or not re.fullmatch(
        r"[A-Za-z0-9_-]{16,}", value
    ):
        raise ValueError("ID de exemplo ou inválido")
    return value


def parse_google(raw):
    if isinstance(raw, str):
        if re.search(r"(?m)^\s*finance_(?:sheet|backup)_id\s*=", raw):
            raise ValueError(
                "Os campos finance_sheet_id e finance_backup_id ficaram dentro de google_json. Mova as duas linhas para o início dos Secrets, acima de google_json."
            )
        try:
            cred = json.loads(raw.strip())
        except ValueError:
            raise ValueError(
                "google_json está com JSON inválido. Cole o conteúdo original da conta de serviço, entre as aspas triplas, sem outras configurações."
            ) from None
    else:
        cred = dict(raw)
    if not isinstance(cred, dict) or not all(
        cred.get(k) for k in ("client_email", "private_key", "token_uri")
    ):
        raise ValueError(
            "google_json incompleto. Confira client_email, private_key e token_uri no JSON original."
        )
    return cred


import unicodedata

def normshop(n):
    return " ".join(re.findall("[a-z0-9]+",unicodedata.normalize("NFKD",n.casefold()).encode("ascii","ignore").decode()))

def aisle(n):
    for group,words in [
        ("Hortifrúti","banana maca tomate cebola alho alface fruta batata cenoura laranja limao"),
        ("Geladeira","leite queijo manteiga iogurte ovos ovo requeijao"),
        ("Carnes","carne peixe frango bife patinho"),
        ("Limpeza","detergente sabao esponja desinfetante amaciante"),
        ("Higiene","papel shampoo sabonete pasta dental fralda"),
        ("Padaria","pao bolo bisnaga")]:
        if set(words.split()) & set(normshop(n).split()):return group
    return "Mercearia"

def product(n,q=1,v=0,cart=False):
    n=n.strip()
    if not normshop(n) or len(n)>100 or not 1<=q<=999 or not 0<=v<=99999999:raise ValueError()
    return item("grocery",n,v,q=q,cart=cart,aisle=aisle(n))

def listread(text):
    result={}
    for l in text.splitlines():
        n=re.sub(r"^[\s•☐○◯□\-*]+","",l).strip()
        if normshop(n) in ("concluidos","comprados","itens concluidos","itens comprados"):break
        if not n or n.startswith(("☑","✓","✔")) or normshop(n) in ("","lista de compras","compras","adicionar item","adicionar","alexa","compartilhar","pendentes"):continue
        m=re.match(r"^(\d{1,3})\s*(?:[xX]\s*|\s+)(.+)$",n)
        q=1
        if m and not re.match(r"^(kg|g|ml|l)\b",m[2],re.I):q,n=int(m[1]),m[2]
        if normshop(n):result.setdefault(normshop(n),product(n,q))
    return list(result.values())

def slipread(text):
    items=[];total=0
    for l in text.splitlines():
        m=re.search(r"(\d+(?:\.\d{3})*[,.]\d{2})\s*[A-Z]?\s*$",l)
        if not m:continue
        prefix=l[:m.start()].strip()
        v=cents(m[1])
        if re.match(r"^(valor total|total|valor a pagar)",normshop(prefix)):
            total=min(v,99999999);break
        if re.search(r"cnpj|troco|desconto|tributo|pagamento|subtotal|credito|debito|dinheiro|pix",normshop(prefix)):continue
        name=re.sub(r"^\d+\s+(?:\d{6,}\s+)?","",prefix)
        name=re.split(r"\s+\d+(?:[,.]\d+)?\s*(?:un|kg|x)\b",name,flags=re.I)[0]
        name=re.sub(r"\s*R\$\s*$","",name).strip()
        if 0<v<=99999999 and normshop(name):items.append((name[:100],v))
    return items,total

def readshop(files):
    import pytesseract
    from PIL import ImageOps
    lang="por" if "por" in pytesseract.get_languages() else "eng"
    out=[]
    if not 1<=len(files)<=6:raise ValueError()
    for f in files:
        if f.size>12000000:raise ValueError()
        with Image.open(io.BytesIO(f.getvalue())) as im:
            if im.width*im.height>20000000:raise ValueError()
            pic=ImageOps.exif_transpose(im).convert("L")
            pic.thumbnail((2000,3500))
            pic=ImageOps.autocontrast(pic)
            if pic.resize((1,1)).getpixel((0,0))<110:pic=ImageOps.invert(pic)
            out.append(pytesseract.image_to_string(pic,lang=lang,config="--psm 6",timeout=25))
    return "\n".join(out)

def pricebook(history):
    book=defaultdict(list)
    for r in sorted(history,key=lambda r:r["date"]):
        for x in r["lines"]:
            book[normshop(x["name"])].append((day(r["date"]),round(x["v"]/x["q"]),x["name"]))
    return book

def replen(book,names,today):
    for key,rows in book.items():
        if key in names:continue
        ds=sorted(set(k[0] for k in rows))
        if len(ds)<3:continue
        gap=round(statistics.median([(b-a).days for a,b in zip(ds,ds[1:])]))
        if (today-ds[-1]).days>=gap-2:yield rows[-1][2],gap


def horizon213(today,cash,cal):
    movements=sorted(cal(today+timedelta(days=90)),key=lambda x:(x[0],x[2]))
    delta=Counter()
    for d,n,v in movements:delta[d]+=v
    series=[]
    for i in range(91):
        cash+=delta[today+timedelta(days=i)]
        series.append(cash)
    return movements,series

def risks213(t,today):
    months=[ym(shift(today,-i)) for i in range(4)]
    sums=defaultdict(Counter);freq=defaultdict(set)
    for x in t:
        if x["typ"]!="Despesa" or day(x["date"])>today:continue
        m=ym(x["date"])
        sums[x["cat"]][m]+=x["v"]
        if not x.get("bill") and not re.search(r"\(\d+/\d+\)",x["name"]):
            freq[x["name"],x["v"]].add(m)
    alerts=[]
    for cat,s in sums.items():
        base=[s[m] for m in months[1:] if m in s]
        if len(base)<2:continue
        avg=round(statistics.mean(base))
        if s[months[0]]>avg*1.25:alerts.append((cat,s[months[0]],avg))
    return sorted(alerts,key=lambda a:a[2]-a[1]),[(n,v) for (n,v),ms in freq.items() if len(ms.intersection(months))>=3]

def ask213(question,t,today,goals,cash,pending,projected,daily,series):
    q=normshop(question)
    def expenses(m):return [x for x in t if x["typ"]=="Despesa" and ym(x["date"])==m and day(x["date"])<=today]
    if any(w in q for w in ["viagem","meta","economizar","guardar","gramado"]):
        results=[]
        for g in goals:
            saved=g["initial"]+sum(x["v"]*(1 if x["typ"]=="Aporte" else -1) for x in t if x.get("goal")==g["id"] and day(x["date"])<=today)
            target=day(g.get("target") or str(shift(today,12)))
            months=max(1,12*(target.year-today.year)+target.month-today.month)
            left=max(0,g["v"]-saved)
            results.append(g["name"]+" · faltam "+money(left)+" · "+money((left+months-1)//months)+" por mês até "+br(target))
        return "\n".join(results) or "Cadastre uma meta em Mais → Metas para calcular o aporte mensal."
    if "por dia" in q or "diario" in q or "hoje gastar" in q:return "Limite diário estimado para a casa · "+money(daily)
    if any(w in q for w in ["aument","subiram","crescer","maior alta"]):
        net=Counter()
        for i in range(2):
            for x in expenses(ym(shift(today,-i))):
                if day(x["date"]).day<=today.day:net[x["cat"]]+=x["v"]*(-1 if i else 1)
        return "Altas até o mesmo dia do mês anterior · "+(", ".join(k+" +"+money(v) for k,v in net.most_common(4) if v>0) or "nenhuma identificada")
    if any(w in q for w in ["saldo","fatura","disponivel","sobr","teremos","resta","projecao"]):
        match=re.search(r"(\d+)\s*dias",q)
        if match:
            i=int(match[1])
            return "Caixa projetado em "+str(i)+" dias · "+money(series[i]) if i<=90 else "Use um prazo de até 90 dias."
        return "Após os pagamentos previstos até o fim do mês, sem contar novas entradas · "+money(cash-pending)+". Com entradas e reserva · "+money(projected)+"."
    period=re.search(r"(\d+)\s*mes",q)
    count=int(period[1]) if period else (3 if "tres meses" in q else 1)
    if not 1<=count<=24:return "Escolha de 1 a 24 meses."
    skip=int("mes passado" in q or "mes anterior" in q)
    words=[w for w in q.split() if len(w)>2 and not w.isdigit() and w not in "quanto gastamos gastei com nos nas ultimos ultimas meses tres neste mes nesse esse qual valor despesas foi gasto gastos este total passado anterior casa por das dos".split()]
    months=[ym(shift(today,-i)) for i in range(skip,skip+count)]
    subset=[x for m in months for x in expenses(m) if all(w in normshop(x["name"]+" "+x["cat"]) for w in words)]
    if not subset:return "Não encontrei lançamentos correspondentes. Tente o nome da categoria ou uma descrição curta."
    return f"{money(sum(x['v'] for x in subset))} em {len(subset)} despesa(s) · {monthlabel(months[-1])}"+(" a "+monthlabel(months[0]) if count>1 else "")+"."

def scan213(f):
    import zxingcpp
    from PIL import ImageOps
    with Image.open(io.BytesIO(f.getvalue())) as pic:
        if pic.width*pic.height>20000000:raise ValueError()
        codes={z.text for z in zxingcpp.read_barcodes(ImageOps.exif_transpose(pic).convert("RGB")) if re.fullmatch(r"\d{8}|\d{12,14}",z.text)}
    if len(codes)!=1:raise ValueError()
    return codes.pop()

def unit213(x):
    return x["v"]/(x["q"]*x.get("size",1))

def basket213(orders,cur):
    groups=defaultdict(lambda:defaultdict(list))
    for r in orders:
        for x in r["lines"]:
            key=(normshop(x.get("family") or x["name"]),normshop(x.get("brand","")),x.get("unit","un"))
            groups[key][ym(r["date"])].append(unit213(x))
    prev=ym(shift(day(cur+"-01"),-1))
    pairs=[(statistics.mean(m[prev]),statistics.mean(m[cur])) for m in groups.values() if prev in m and cur in m]
    return (len(pairs),100*statistics.mean(b/a-1 for a,b in pairs)) if pairs else (0,0)


def guard214(state,today,cash,cal):
    # Deduz apenas obrigações conhecidas e compras ainda abertas.
    h=state["home"]; prices=pricebook(active(state,"shoporder"))
    plan=unknown=0
    for x in active(state,"grocery"):
        if x.get("removed"):continue
        last=prices.get(normshop(x["name"]))
        v=x["v"] or (x["q"]*last[-1][1] if last else 0)
        plan+=v
        unknown+=int(v==0)
    end=shift(today,0,31)
    debits=[(d,n,-v) for d,n,v in cal(end) if v<0]
    protected=h.get("reserve",0)
    net=cash-sum(v for d,n,v in debits)-protected-plan
    return net,plan,unknown,debits

def variance214(t,m):
    prev=ym(shift(day(m+"-01"),-1))
    diff=Counter()
    for x in t:
        if x["typ"]=="Despesa" and ym(x["date"]) in (prev,m):
            diff[x["cat"]]+=x["v"]*(1 if ym(x["date"])==m else -1)
    return sorted(((k,v) for k,v in diff.items() if v),key=lambda r:-abs(r[1]))

def calendar214(start,cards,transactions,cal):
    end=shift(start,0,31)
    entries=defaultdict(list)
    for d,n,v in cal(end):
        if d>=start:entries[d].append(("Entrada" if v>0 else "Vencimento",n,v))
    for c in cards:
        if c.get("cut"):entries[shift(start,0,c["cut"])].append(("Fechamento",c["name"],None))
    for x in transactions:
        d=day(x["date"])
        if start<=d<=end:
            if x["typ"]=="Aporte":entries[d].append(("Meta",x["name"],x["v"]))
            if re.search(r"\(\d+/\d+\)$",x["name"]):entries[d].append(("Parcela",x["name"],x["v"]))
    return entries

def compare214(orders,goods):
    stores=defaultdict(dict)
    for r in sorted(orders,key=lambda x:x["date"]):
        for x in r["lines"]:
            if x["q"]>0:stores[r["name"]][normshop(x["name"])]=(unit213(x),x.get("unit","un"),r["date"])
    out=[]
    for name,values in stores.items():
        cost=hits=0;dates=[]
        for x in goods:
            row=values.get(normshop(x["name"]))
            if row and row[1]==x.get("unit","un"):
                hits+=1;cost+=round(row[0]*x["q"]*x.get("size",1));dates.append(row[2])
        if hits:out.append((hits,cost,name,min(dates)))
    return sorted(out,key=lambda r:(-r[0],r[1]))

def shopping214(history,today):
    by=defaultdict(list)
    for o in sorted(history,key=lambda r:r["date"]):
        for x in o["lines"]:
            by[(normshop(x["name"]),x.get("unit","un"))].append((unit213(x),x["name"]))
    alerts=[];savings=0
    for key,seq in by.items():
        if len(seq)>1 and seq[-2][0] and seq[-1][0]>1.1*seq[-2][0]:
            alerts.append((seq[-1][1],100*(seq[-1][0]/seq[-2][0]-1)))
    prev={};months=Counter()
    for o in sorted(history,key=lambda r:r["date"]):
        for x in o["lines"]:
            key=(normshop(x["name"]),x.get("unit","un"))
            price=unit213(x)
            if key in prev:months[ym(o["date"])]+=round((prev[key]-price)*x["q"]*x.get("size",1))
            prev[key]=price
    return alerts,months

def stress214(cash,base,scenarios,today,end,reserve,spot,planned):
    entries=Counter();payments=Counter()
    for d,n,v in base:entries[d]+=v
    for x in scenarios:payments[day(x["date"])]+=x["v"]
    a=cash-spot-planned;b=cash-planned
    lows={}
    for i in range((end-today).days+1):
        d=today+timedelta(days=i)
        delta=entries[d]-(reserve if d==today or d.day==1 else 0)
        a+=delta;b+=delta-payments[d]
        aa,bb=lows.get(ym(d),(a,b))
        lows[ym(d)]=(min(aa,a),min(bb,b))
    return lows


# N|R 2.15 · leitura local, sem serviço externo de OCR
def ocr215(image):
    from PIL import ImageOps
    import pytesseract
    if image.width*image.height>24000000:raise ValueError("Resolução muito alta. Recorte apenas os gastos.")
    image=ImageOps.exif_transpose(image).convert("L")
    image.thumbnail((2150,3250))
    if image.width<1000:image=image.resize((image.width*2,image.height*2))
    if image.resize((1,1)).getpixel((0,0))<112:image=ImageOps.invert(image)
    return pytesseract.image_to_string(ImageOps.autocontrast(image),lang="por" if "por" in pytesseract.get_languages() else "eng",config="--psm 6",timeout=30)

@st.cache_resource
def pdfmutex215():
    return threading.Lock()

def read215(upload,force=False):
    raw=upload.getvalue()
    if len(raw)>12000000:raise ValueError("Limite de 12 MB por arquivo.")
    if not upload.name.lower().endswith(".pdf"):
        with Image.open(io.BytesIO(raw)) as pic:return ocr215(pic)
    import pypdfium2 as pdf
    pages=[]
    with pdfmutex215():
        doc=pdf.PdfDocument(raw)
        try:
            if not 1<=len(doc)<=12:raise ValueError("Separe o documento em arquivos com até 12 páginas.")
            for i in range(len(doc)):
                page=doc[i]
                try:
                    txt=""
                    if not force:
                        tp=page.get_textpage()
                        try:txt=tp.get_text_bounded()
                        finally:tp.close()
                    if not re.search(r"\d[,.]\d\d\b",txt):
                        largest=max(page.get_size())
                        if not 0<largest<=15000:raise ValueError("Dimensões de página inválidas.")
                        bm=page.render(scale=min(3,2550/largest))
                        try:txt=ocr215(bm.to_pil().copy())
                        finally:bm.close()
                    pages.append(txt)
                finally:page.close()
        finally:doc.close()
    return "\n\n".join(pages)

def merchant215(n):
    return normshop(re.sub(r"\s*\(\d+/\d+\)$","",n))

def category215(n,t):
    key=merchant215(n)
    matches=[x for x in t if key and merchant215(x["name"])==key and x.get("cat") not in (None,"","Outros") and x.get("typ","Despesa")=="Despesa" and not x.get("deleted")]
    if matches:
        return Counter(x["cat"] for x in sorted(matches,key=lambda x:x.get("purchase") or x.get("date",""),reverse=True)).most_common(1)[0][0]
    for group,patterns in [("Mercado","supermercado mercado atacadao carrefour hortifruti assai"),("Transporte","uber 99taxi posto gasolina estacionamento metro"),("Saúde","farmacia drogaria drogasil laboratorio"),("Alimentação","ifood restaurante padaria lanchonete cafe pizzaria"),("Lazer","netflix spotify cinema"),("Casa","energia aluguel internet condominio")]:
        if set(key.split()) & set(patterns.split()):return group
    return "Outros"

def special215(name):
    k=normshop(name)
    if re.search(r"\b(fatura|pagamento cartao|pgto cartao|pag cartao|pagamento recebido|pagamento efetuado)\b",k):return "Pagamento de fatura"
    if re.search(r"\b(transferencia|ted|doc|pix entre contas|mesma titularidade)\b",k):return "Transferência"
    if re.search(r"\b(pendente|processando|cancelada|cancelado|estorno|credito recebido|reembolso|devolucao|contestada)\b",k):return "Crédito, estorno ou pendência"
    return ""

def cardlines215(text,ref):
    # Valor final por linha. Datas explícitas prevalecem sobre a data de referência.
    months="jan fev mar abr mai jun jul ago set out nov dez".split()
    current=ref;pending="";data=[];skipped=[]
    for original in text.splitlines():
        line=" ".join(original.strip().split()).strip("• ")
        if not line:continue
        line=line.replace("−","-").replace("–","-")
        line=re.sub(r"^ontem\b",(ref-timedelta(days=1)).strftime("%d/%m/%Y"),line,flags=re.I)
        line=re.sub(r"^hoje\b",ref.strftime("%d/%m/%Y"),line,flags=re.I)
        month=re.match(r"^(\d{1,2})\s+(?:de\s+)?([a-zç]{3})[a-zç]*\.?(?:\s+(?:de\s+)?(\d{4}))?\b",line,re.I)
        if month and month[2].lower() in months:
            line=month[1]+"/"+str(months.index(month[2].lower())+1)+("/"+month[3] if month[3] else "")+line[month.end():]
        m=re.match(r"^(\d{1,2})[./-](\d{1,2})(?:[./-](\d{4}|\d{2}))?(?=\s|$)",line)
        if m:
            try:
                year=int(m[3]) if m[3] else ref.year-int(int(m[2])>ref.month)
                current=date(year+2000 if year<100 else year,int(m[2]),int(m[1]))
            except ValueError:
                skipped.append("Data inválida");current=None;pending="";continue
            line=line[m.end():].strip()
            pending=""
            if not line:continue
        line=re.sub(r"^\d\d?:\d\d(?:\s*[-|·])?\s*","",line)
        amount=re.search(r"(?<!\d)([+-]?)\s*(?:R\$\s*)?([+-]?)\s*((?:\d{1,3}(?:\.\d{3})+|\d+)[,.]\d{2})\s*([CD+-]?)$",line,re.I)
        if not amount:
            if re.search(r"\d[,.]\d\d\b",line):skipped.append("Layout incompleto")
            pending=line[:100] if not re.search(r"\d[,.]\d\d\b",line) else ""
            continue
        n=line[:amount.start()].strip(" |·:") or pending
        pending=""
        k=normshop(n)
        if not current or not k or not re.search("[a-z]",k) or special215(n) or any(x in k.split() for x in ["total","subtotal","saldo","limite","vencimento","fatura","resumo","pagamento","anterior","disponivel","dolar","usd"]) or re.search(r"\d[,.]\d\d\b|US\$|\b\d{11,}\b",n,re.I):
            skipped.append("Cabeçalho, movimento especial ou linha ambígua");continue
        if amount[1] or amount[2] or amount[4].upper() in ("C","-","+") or n.endswith(("-","+","(")):
            skipped.append("Valor com sinal ou crédito");continue
        v=cents(amount[3])
        if not 0<v<=99999999:skipped.append("Valor inválido");continue
        note=""
        if re.search(r"\b(?:parc\w*|\d{1,2}\s*(?:/|de|x)\s*\d{0,2})\b",n,re.I):note="Parcela · confira o valor exibido"
        data.append(dict(Data=current.strftime("%d/%m/%Y"),Descrição=n[:100],Valor=money(v)[3:].strip(),Revisar=note))
        if len(data)>300:raise ValueError("Use até 300 compras por lote.")
    return data,skipped

def duplicate215(t,card,when,cycle,name,v):
    for x in t:
        if x.get("card")!=card or x["v"]!=v:continue
        if x.get("purchase")==str(when) or (x["date"]==str(cycle) and merchant215(x["name"])==merchant215(name)):return True
    return False

def reconcile215(t,gap,today):
    groups=defaultdict(list);result=[]
    for x in t:
        if x.get("card") or x.get("noncash") or x.get("old") or not 0<=(today-day(x["date"])).days<=60:continue
        k=(x["date"],merchant215(x["name"]),x["v"],x["typ"])
        groups[k].append(x)
        if abs(gap)==x["v"]:result.append("Mesmo valor · "+x["name"]+" · "+br(x["date"]))
    return ["Possível duplicidade · "+v[0]["name"]+" · "+br(k[0]) for k,v in groups.items() if len(v)>1]+result[:8]

def annual215(x,today):
    d=day(x["deadline"])
    count=max(1,(d.year-today.year)*12+d.month-today.month+1)
    return (max(0,x["v"]-x["funded"])+count-1)//count

def previous215(events,idx):
    ids={x["id"] for x in events[idx]["data"]}
    return {x["id"]:x for e in events[:idx] if e["ok"] for x in e["data"] if x["id"] in ids}

def undo215(events,state,idx):
    e=events[idx]
    before=previous215(events,idx)
    restore=[]
    if not e["ok"] or not e["data"] or len(e["data"])>150:return []
    touched={x["id"] for a in events[idx+1:] if a["ok"] for x in a["data"]}
    for x in e["data"]:
        k=x["id"]
        if k in touched or k not in state or x["kind"] not in ("tx","grocery","annual","lot","check215"):return []
        if x["kind"]=="tx" and (x.get("pay") or x.get("bill") or x.get("goal") or x.get("old") or any(z.get("txid")==k for z in state.values())):return []
        old=before.get(k)
        if old:restore.append(old)
        elif x["kind"]=="tx":restore.append(dict(x,deleted=True))
        elif x["kind"]=="lot":restore.append(dict(x,q=0))
        else:restore.append(dict(x,removed=True))
    return restore


def allowance217(today,cash,reserve,planned,moves,transactions,budget=0,spent=0,fixed=0):
    end=shift(today,0,31)
    target=min((day(x["date"]) for x in transactions if x["typ"]=="Receita" and x["v"]>0 and not any(x.get(k) for k in ("noncash","card","deleted")) and today<day(x["date"])<=today+timedelta(days=90)),default=None)
    days=(target-today).days if target else (end-today).days+1
    room=cash-reserve-planned+sum(v for d,n,v in moves if v<0 and d<=(target or end))
    limit=room//days
    if budget:limit=min(limit,(budget-spent-fixed-planned)//((end-today).days+1))
    return target,max(0,limit),room,days


def run():
    st.set_page_config(
        page_title="N|R · Finanças",
        page_icon=ICON216,
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    s = st.session_state
    today = now().date()
    cur = ym(today)
    demo = os.getenv("NR_DEMO") == "1"
    if demo:
        users = {"Roberto": "", "Nathalia": ""}
    else:
        try:
            users = dict(st.secrets["usuarios"])
            if any(
                k in users
                for k in ("finance_sheet_id", "finance_backup_id", "google_json")
            ):
                st.error(
                    "Há configurações do Google dentro de [usuarios]. Mova os campos do Google para o início dos Secrets, antes de [usuarios]."
                )
                st.stop()
        except Exception:
            users = {}
        if (
            not users
            or "Ambos" in users
            or any(not str(p).strip() or str(p) == "1234" for p in users.values())
        ):
            st.error(
                "Configure [usuarios] nos Secrets com uma senha pessoal por usuário. A senha padrão antiga foi desativada."
            )
            st.stop()

    def logout(reason="Saída"):
        previous=s.get("user")
        if previous: record216(previous,reason)
        keep=s.get("remember216",False)
        s.clear()
        s["remember216"]=keep
        s["recent216"]=previous if keep else None
        st.rerun()

    if s.get("user") and time.time()-s.get("last",0)>=900:
        logout("Bloqueio automático")
    s.last = time.time()
    theme = s.get("theme", "Claro")
    dark = "--bg:#0d1927;--paper:#152637;--ink:#edf4fb;--soft:#b2c4d6;--edge:#304356;--accent:#6be1bd;--loss:#ffa894;color-scheme:dark"
    darkcss = (
        (":root{" + dark + "}")
        if theme == "Escuro"
        else (
            "@media(prefers-color-scheme:dark){:root{" + dark + "}}"
            if theme == "Automático"
            else ""
        )
    )
    st.html(
        """<style>
    :root{--bg:#f3f6f8;--paper:#fff;--ink:#102b43;--soft:#51687e;--edge:#dde5eb;--accent:#08775f;--loss:#ad4833;color-scheme:light}
    """
        + darkcss
        + """
    header[data-testid=stHeader], [data-testid=stSidebar],footer{display:none!important}
    .stApp{background:var(--bg);color:var(--ink)}
    .stMainBlockContainer{max-width:1160px;padding:2rem 1.25rem 8rem}
    .stApp :is(h1,h2,h3,label,p,li){color:var(--ink)}
    .stApp h2{font-size:1.45rem;letter-spacing:-.6px}
    .stApp button:not([kind=primary]){background:var(--paper);border-color:var(--edge);border-radius:14px;color:var(--ink)}
    .stApp button[kind=primary]{background:#096650;border:0;color:white;border-radius:14px}
    .stApp button[kind=primary] p{color:white}
    .stApp button:active{transform:scale(.98)}
    .stApp input,.stApp [data-baseweb=select]>div,.stApp [data-baseweb=input],.stApp [data-baseweb=base-input]{background:var(--paper)!important;color:var(--ink)!important;-webkit-text-fill-color:var(--ink)}
    .stApp [data-testid=stForm],.stApp [data-testid=stExpander] details{background:var(--paper);border:1px solid var(--edge);border-radius:18px}
    .brandnr{display:flex;gap:13px;align-items:center;font-weight:700;font-size:18px;letter-spacing:-.3px}
    .nrmark{color:#f9dda0;background:#102a41;border-radius:15px;font:21px Georgia;padding:13px}
    .nrgrid{display:grid;grid-template-columns:1.35fr 1fr;gap:16px;margin:8px 0}
    .nrhero,.nrbox{padding:24px;border-radius:23px;background:var(--paper);border:1px solid var(--edge);color:var(--ink);min-width:0;overflow-wrap:anywhere}
    .nrhero{position:relative;overflow:hidden;background:radial-gradient(ellipse at 105% 0%,#266762,transparent 65%),linear-gradient(125deg,#0b2037,#103650);color:white;border:0}
    .nrhero:after{content:"";position:absolute;right:-125px;top:-150px;width:320px;height:320px;border:1px solid #ffffff28;box-shadow:0 0 0 25px #ffffff08,0 0 0 55px #ffffff08;border-radius:50%;pointer-events:none}
    .nrnum{font-size:clamp(24px,3vw,38px);letter-spacing:-1px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.4;margin:5px 0 12px}
    .nrsmall{font-size:13px;color:var(--soft);font-weight:500}
    .nrhero .nrsmall{color:#dce8ef}
    .nrpair{display:flex;justify-content:space-between;gap:10px;align-items:center;font-size:15px;flex-wrap:wrap}
    .nrline{padding:13px 0;border-bottom:1px solid var(--edge)}
    .nrline:last-child{border:0}
    .nrtrack{border-radius:8px;height:7px;background:var(--edge);margin:12px 0;overflow:hidden}
    .nrtrack div{background:linear-gradient(90deg,#138977,#33c699);height:100%;border-radius:8px}
    .st-key-dock{position:fixed;bottom:max(9px,env(safe-area-inset-bottom));left:50%;transform:translateX(-50%);width:min(710px,96vw)!important;z-index:990;background:var(--paper);border:1px solid var(--edge);border-radius:23px;padding:7px;box-shadow:0 6px 35px #0c233524}
    .st-key-dock [data-testid=stHorizontalBlock]{flex-wrap:nowrap!important;gap:3px}
    .st-key-dock [data-testid=stColumn]{min-width:0!important;flex:1!important}
    .st-key-dock button{border:0!important;padding:4px!important;min-height:46px}
    .st-key-dock button p{font-size:14px;white-space:nowrap}
    @media(max-width:680px){.st-key-nrhead .brandnr{font-size:14px;gap:6px}.st-key-nrhead .nrsmall{font-size:10px}.st-key-nrhead .nrmark{font-size:16px;padding:9px}.st-key-nrhead button p{font-size:12px}.st-key-nrhead button{padding:4px 7px}.nrgrid{grid-template-columns:1fr;gap:10px}.nrhero,.nrbox{padding:17px}.stMainBlockContainer{padding:1rem .9rem 8rem}.st-key-dock button p{font-size:12px}.nrnum{font-size:29px}.nrpair{font-size:14px}}
    @media(prefers-reduced-motion:no-preference){.nrhero,.nrbox{animation:nrIn .23s ease-out}@keyframes nrIn{from{opacity:.6;transform:translateY(3px)}}}
    </style>"""
    )
    esc = lambda x: html.escape(str(x))
    logo=f'<img src="{ICON216}" width="46" alt="N|R">'
    injetar_pwa_fullscreen(ICON216)
    import streamlit.components.v1 as components
    if "user" not in s:
        curves="".join(f'<path d="M-5 {72+i*5} C125 {25+i*8} 175 {215-i*6} 405 {6+i*8}" stroke="#13ef97" stroke-opacity="{0.42 if i%3==0 else 0.19}" stroke-width="1" fill="none"/>' for i in range(14))
        wave=base64.b64encode(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 160" preserveAspectRatio="none">{curves}</svg>'.encode()).decode()
        st.html("""<style>
        .stApp{--paper:#060e28;--ink:#f6f9ff;--soft:#bec9e0;background:#060e28 url(data:image/svg+xml;base64,WAVES) center bottom/100% min(21vh,195px) no-repeat;color-scheme:dark}
        .stMainBlockContainer{max-width:1000px;padding:clamp(25px,12vh,140px) 36px 100px}
        .stApp [data-testid=stForm]{background:transparent;border:0;padding:0}
        .st-key-loginGrid :is([data-testid=stSelectbox] [role=group],[data-testid=stTextInputRootElement]){border:1px solid #94a1ba!important;border-radius:13px!important;min-height:51px;box-shadow:none!important;background:#060e28!important}
        .stApp .st-key-loginGrid :is([data-testid=stSelectbox],[data-testid=stTextInputRootElement]) *{background:transparent!important;color:white!important;-webkit-text-fill-color:white!important}
        .st-key-loginGrid [data-testid=stSelectbox] [role=group]:before{content:"";width:24px;height:24px;flex:none;align-self:center;margin-left:14px;background:center/22px no-repeat url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' fill='none' stroke='%23fff' stroke-width='1.5'%3E%3Ccircle cx='12' cy='7' r='4'/%3E%3Cpath d='M4 21v-2a8 6 0 0 1 16 0v2Z'/%3E%3C/svg%3E")}
        .st-key-loginGrid [data-testid=stSelectbox] svg{fill:white}
        .st-key-loginGrid [data-testid=stTextInputRootElement] button{border:0!important}
        .st-key-loginGrid [data-testid=stTextInputRootElement]{padding-left:17px}
        .st-key-loginGrid :is([data-testid=stSelectbox] [role=group],[data-testid=stTextInputRootElement]):focus-within{border-color:#20edab!important}
        .stApp .st-key-loginGrid [data-testid=stFormSubmitButton] button,.stApp .st-key-loginGrid button[kind=primaryFormSubmit]{background:#12f39d!important;color:#050f28!important;border:0!important;border-radius:13px!important;min-height:53px}
        .stApp .st-key-loginGrid [data-testid=stFormSubmitButton] button p,.stApp .st-key-loginGrid button[kind=primaryFormSubmit] p{color:#050f28!important;font-size:18px;font-weight:750}
        .st-key-loginGrid [data-testid=InputInstructions],.st-key-loginGrid [data-testid=stInputInstructions]{display:none!important}
        .nrWelcome{font-size:35px;font-weight:700;letter-spacing:-1px;line-height:1.2}
        .nrCaption{color:#d1d9ea;margin:6px 0 10px;font-size:17px}
        .nrArt{text-align:center;padding-top:40px;font-size:23px;line-height:1.1}
        .nrArt img{display:block;width:213px;margin:auto auto -22px}
        @media(max-width:760px){
        .stMainBlockContainer{max-width:460px;padding:clamp(5px,4vh,44px) 28px 58px}
        .st-key-loginGrid [data-testid=stHorizontalBlock]:has(.nrArt){flex-direction:column;gap:0}
        .st-key-loginGrid [data-testid=stColumn]:has(.nrArt),.st-key-loginGrid [data-testid=stColumn]:has(.nrWelcome){width:100%!important;flex:auto!important}
        .nrArt{padding:0 0 clamp(22px,6vh,60px);font-size:15px}
        .nrArt img{width:118px;margin:0 auto -23px}
        .nrWelcome{font-size:34px}
        }
        @media(max-height:740px){.stMainBlockContainer{padding-top:5px}.nrArt{padding:0 0 17px}.stApp{background-size:100% 12vh}}
        </style>""".replace("WAVES",wave))
        names=list(users)
        cookie=st.context.cookies.get("nr216","")
        recent=s.get("recent216",next((n for n in names if token216(n)==cookie),None))
        with st.container(key="loginGrid"):
            left,right=st.columns([1.22,1],gap="large")
            with left:
                st.html(f'<div class="nrArt"><img src="{ICON216}" alt="N|R">Finanças da casa</div>')
            with right:
                greeting="Olá"
                place=st.empty()
                u=st.selectbox("Perfil",names,index=names.index(recent) if recent in names else 0)
                place.html(f'<div class="nrWelcome">{greeting}, {html.escape(u)}</div><div class="nrCaption">Acesse sua conta compartilhada.</div>')
                with st.form("login",clear_on_submit=True):
                    password=st.text_input("Senha",type="password",icon=":material/lock:")
                    remember=st.checkbox("Lembrar perfil neste dispositivo",value=s.get("remember216",recent in names))
                    if st.form_submit_button("Entrar",type="primary",width="stretch"):
                        msg=verify216(u,demo or hmac.compare_digest(str(users[u]).encode(),password.encode()))
                        if msg:st.error(msg)
                        else:
                            s.user=u
                            s["remember216"]=remember
                            s["write216"]=True
                            st.rerun()
        st.stop()
    user = s.user
    if user not in users:
        logout()
    if s.pop("write216",False):
        age=2592000 if s.get("remember216") else 0
        components.html(f"""<script>window.parent.document.cookie="nr216={token216(user)}; Max-Age={age}; Path=/; SameSite=Lax; Secure"</script>""",height=0)
    @st.fragment(run_every=15)
    def idle216():
        if time.time()-s.last>=900:logout("Bloqueio automático")
    idle216()
    loading=st.empty()
    if not s.get("loaded216"):
        loading.html(f'<div style="text-align:center;padding:24px">{logo}<br>Carregando as finanças da casa…</div>')
        s.loaded216=True
    def contingency214(message):
        loading.empty()
        cache=s.get("checked214")
        st.error(message)
        if cache and cache[0]==s.get("connection") and cache[1]==user:
            _,_,stamp,copyrows=cache
            st.warning("Somente consulta · dados desatualizados de "+datetime.fromtimestamp(stamp,TZ).strftime("%d/%m/%Y às %H:%M:%S")+". Gravações bloqueadas.")
            if not s.get("blind"):
                old,_=replay(copyrows)
                ref=datetime.fromtimestamp(stamp,TZ).date()
                ts,balances,_,_,agenda=model(old,ref)
                st.metric("Último saldo conferido",money(sum(balances.values())))
                st.caption("Agenda registrada no momento da última leitura")
                st.dataframe([{"Data":br(d),"Movimento":n,"Valor":money(v)} for d,n,v in sorted(agenda(ref+timedelta(days=30)))][:30],hide_index=True,width="stretch")
                st.caption("Últimos lançamentos")
                for x in sorted([x for x in ts if day(x["date"])<=ref],key=lambda x:x["date"],reverse=True)[:5]:
                    st.text(br(x["date"])+" · "+x["name"]+" · "+money(x["v"]))
        if st.button("Mostrar dados" if s.get("blind") else "Ocultar dados",key="blind214"):
            s.blind=not s.get("blind");s["offline214"]=True;st.rerun()
        if st.button("Reconectar",key="retry214"):
            for k in ("raw","sheet","sync","offline214"):s.pop(k,None)
            st.rerun()
        if st.button("Sair",key="exit214"):logout()
        st.stop()

    if s.get("offline214"):contingency214("Não foi possível consultar o Google Sheets.")
    if demo:
        if "mock" not in s:
            s.mock = [HEADER] + rows_for(
                event("", user, "Exemplo", bootstrap(sample(), today, 725400, 60000))
            )

        class Mock:
            def get_all_values(self):
                return s.mock

            def append_rows(self, r, **kw):
                s.mock = s.mock + r

        ws = Mock()
        external = None
    else:

        def fail(msg):
            loading.empty()
            st.error(msg)
            if st.button("Conferir novamente"):
                s.pop("sheet", None)
                s.pop("raw", None)
                st.rerun()
            st.stop()

        if "google_json" not in st.secrets:
            fail(
                "google_json ausente no nível principal dos Secrets. Confira se está antes de [usuarios]."
            )
        try:
            cred = parse_google(st.secrets["google_json"])
        except ValueError as err:
            fail(str(err))
        except Exception:
            fail(
                "Formato inválido em google_json. Use o JSON original da conta de serviço."
            )
        try:
            key = sheet_key(st.secrets.get("finance_sheet_id", ""))
        except ValueError:
            fail(
                "finance_sheet_id está com um exemplo ou valor inválido. Use o ID real ou a URL da planilha principal de finanças."
            )
        backup_warning = ""
        try:
            external = sheet_key(st.secrets.get("finance_backup_id", ""))
        except ValueError:
            external = ""
            backup_warning = "finance_backup_id contém um exemplo ou ID inválido. Backup e fechamento suspensos até configurar uma segunda planilha."

        @st.cache_resource(ttl=1800, show_spinner=False)
        def connect(key, signature, _cred):
            try:
                credentials = Credentials.from_service_account_info(
                    _cred,
                    scopes=[
                        "https://www.googleapis.com/auth/spreadsheets",
                        "https://www.googleapis.com/auth/drive",
                    ],
                )
                client = gspread.authorize(credentials)
            except Exception:
                raise ValueError(
                    "Credencial inválida. Confira a chave privada no JSON original da conta de serviço."
                ) from None
            book = (
                client.open_by_key(key)
                if key
                else client.open("Base_Financas_Pessoais")
            )
            return client, book

        signature=None
        try:
            signature = digest(json.dumps(cred, sort_keys=True))
            client, book = connect(key, signature, cred)
            if not external or external == book.id:
                external = None
                if backup_warning:
                    backup_warning = "ID externo inválido. As cópias serão internas, na planilha principal."
            if s.get("connection") != (signature, book.id, external):
                for k in ("raw", "sheet", "attempt", "backup", "pending","checked214"):
                    s.pop(k, None)
                s.connection = (signature, book.id, external)
            if "sheet" not in s:
                s.sheet = book.worksheet(LOG)
            ws = s.sheet
        except gspread.WorksheetNotFound:
            ws = None
        except gspread.SpreadsheetNotFound:
            fail(
                "Planilha não localizada. Confira o ID, o nome Base_Financas_Pessoais e o compartilhamento com o client_email."
            )
        except PermissionError:
            fail(
                "Google recusou o acesso à planilha principal. Compartilhe com o client_email como editor."
            )
        except ValueError:
            fail(
                "Credencial recusada. Verifique se google_json corresponde ao arquivo original completo da conta de serviço."
            )
        except Exception as err:
            code = getattr(getattr(err, "response", None), "status_code", None)
            if code not in (401,403,404) and s.get("checked214") and s.get("connection",(None,))[0]==signature:
                contingency214("A conexão com o Google Sheets falhou.")
            fail(
                {
                    403: "Acesso negado. Confira as permissões da planilha e das APIs Google Sheets e Drive.",
                    429: "Limite temporário de consultas. Aguarde um minuto e tente novamente.",
                    401: "Falha de autenticação do Google. Confira a conta de serviço.",
                }.get(
                    code,
                    "Falha ao abrir a base no Google. Confira a conta de serviço, as permissões e a conexão. Código técnico · "
                    + type(err).__name__,
                )
            )
        if backup_warning:
            st.warning(backup_warning)
        try:
            if ws is not None and (
                "raw" not in s or time.time() - s.get("sync", 0) > 25
            ):
                loading.empty()
                with st.spinner("Conferindo o diário da casa…"):
                    s.raw = ws.get_all_values()
                s.sync = time.time()
        except Exception:
            contingency214("Leitura indisponível. Recarregue após reconectar.")
            st.stop()
        loading.empty()
        if ws is None or len(s.raw) <= 1 or blank214(s.raw):
            if st.button("Reconsultar diário",icon=":material/refresh:"):
                s.pop("sheet",None);s.pop("raw",None);st.rerun()
            st.subheader("Vamos conferir as finanças da casa")
            st.write(
                "Faça esta configuração uma única vez. Pare de lançar na versão antiga. As quatro abas originais serão preservadas."
            )
            try:
                raw = [
                    w.get("A:Z", value_render_option="UNFORMATTED_VALUE")
                    for w in [book.worksheet(k) for k in OLD]
                ]
                data = legacy(raw)
            except ValueError as e:
                st.error(str(e))
                st.stop()
            except Exception:
                st.error("Não foi possível conferir as quatro abas originais.")
                st.stop()
            counts = Counter(x["kind"] for x in data)
            labels = {
                "tx": "Lançamentos",
                "bill": "Contas fixas",
                "card": "Cartões",
                "goal": "Metas",
                "budget": "Orçamentos",
            }
            tiles = "".join(
                f'<div style="padding:13px 16px;background:var(--paper);border:1px solid var(--edge);border-radius:16px"><div class="nrsmall">{label}</div><strong style="font-size:25px">{counts[k]}</strong></div>'
                for k, label in labels.items()
            )
            st.html(
                '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(132px,1fr));gap:10px">'
                + tiles
                + "</div>"
            )
            st.caption(
                "Backup interno na mesma planilha · diário e fechamento mensal"
                if not external
                else "Backup em planilha externa"
            )
            cash = st.number_input(
                "Saldo atual das contas (R$)",
                value=None,
                step=100.0,
                help="Some os saldos disponíveis de hoje. Não inclua limites de cartão, investimentos ou saldos das metas. Não desconte de novo despesas já pagas.",
            )
            reserve = st.number_input(
                "Quanto ainda quer reservar neste mês? (R$)", min_value=0.0, step=50.0
            )
            st.caption(
                "Use zero se não quiser separar mais dinheiro neste mês. Revise os cartões e as parcelas antigas depois da importação."
            )
            with st.expander("Já tenho um diário N|R para restaurar"):
                file = st.file_uploader("Cópia JSON do diário N|R", type=["json"])
            st.download_button(
                "Guardar cópia dos dados originais",
                json.dumps(dict(zip(OLD, raw)), ensure_ascii=False).encode(),
                "Dados_originais_NR.json",
                "application/json",
            )
            st.caption(
                "A cópia acima contém os valores das quatro abas. A restauração opcional aceita somente o diário exportado pelo novo portal."
            )
            ready = st.checkbox("Conferi os dados e guardei uma cópia")
            if st.button(
                "Restaurar diário" if file else "Criar diário e abrir painel",
                type="primary",
                disabled=not ready or (not file and cash is None),
            ):
                phase="restauração" if file else "preparação dos registros"
                try:
                    if file:
                        saved = json.loads(file.getvalue())
                        assertion = replay(saved)
                        if "home" not in assertion[0]:
                            raise ValueError()
                    else:
                        if cash is None or not data:
                            raise ValueError()
                        saved = [HEADER] + rows_for(
                            event(
                                "",
                                user,
                                "Importação inicial",
                                bootstrap(data, today, cents(cash), cents(reserve)),
                            )
                        )
                    if not isinstance(saved,list) or not saved or any(not isinstance(r,list) or len(r)!=5 or not all(isinstance(cell,str) for cell in r) for r in saved):
                        raise ValueError()
                    if file:
                        trial,_=replay(saved)
                        model(trial,today)
                    phase="criação e conferência de NR_Diario_v2"
                    new_ws,verified=open_initial(book,saved)
                except Exception as error:
                    st.error(setup_message(error,phase))
                    st.stop()
                s.sheet=new_ws
                s.raw=verified
                s.sync=time.time()
                s.msg="Diário conferido. As abas de origem foram preservadas."
                st.rerun()
            st.stop()
    try:
        if "raw" not in s or time.time() - s.get("sync", 0) > 25:
            s.raw = ws.get_all_values()
            s.sync = time.time()
        rows = s.raw
        state, events = replay(rows)
        head = events[-1]["id"]
        home = state["home"]
        for record in state.values():
            if record["kind"] in ("tx","bill","goal","budget"):
                record["owner"]="Ambos"
                record["payer"]="Ambos"
    except Exception:
        st.error("Não foi possível validar NR_Diario_v2. Gravação suspensa. Preserve a aba e confira a última cópia do diário.")
        if st.button("Ler novamente"):
            s.pop("raw", None)
            st.rerun()
        st.stop()

    old214=s.get("lasthead214")
    s["lasthead214"]=head
    refreshed214=bool(old214 and old214!=head and not s.get("msg") and not s.get("pending"))
    s["checked214"]=(s.get("connection"),user,s.sync,rows)
    def snapshot(tag):
        if demo:
            return True
        try:
            if not external:
                internal_backup(book, rows, tag)
                return True
            backup(client.open_by_key(external), rows, tag)
            return True
        except Exception:
            return False

    if (
        not demo
        and not external
        and s.get("backup") != str(today)
        and time.time() - s.get("attempt", 0) > 300
    ):
        s.attempt = time.time()
        try:
            try:
                copies = archived(book.worksheet("Backup_Diario").get_all_values())
            except gspread.WorksheetNotFound:
                copies = {}
            prefix = "Dia_" + str(today) + "_"
            previous = next((k for k in reversed(copies) if k.startswith(prefix)), None)
            copyrows = recover(copies[previous]) if previous else []
            if (copyrows and rows[: len(copyrows)] == copyrows) or snapshot(
                prefix + head[:10]
            ):
                s.backup = str(today)
        except Exception:
            pass
    if (
        external
        and s.get("backup") != str(today)
        and time.time() - s.get("attempt", 0) > 300
    ):
        s.attempt = time.time()
        try:
            prefix = "NR_" + today.strftime("%Y%m%d") + "_"
            copies = [
                a
                for a in client.open_by_key(external).worksheets()
                if a.title.startswith(prefix)
            ]
            if copies:
                copyrows = copies[0].get_all_values()
                replay(copyrows)
                if len(copyrows) > 1 and rows[: len(copyrows)] == copyrows:
                    s.backup = str(today)
            if s.get("backup") != str(today) and snapshot(
                today.strftime("%Y%m%d") + "_" + head[:8]
            ):
                s.backup = str(today)
        except Exception:
            pass

    def save(action, data):
        if refreshed214:
            st.warning("O diário mudou desde a última tela. Confira os valores atualizados e confirme novamente.")
            st.stop()
        data=[dict(x,owner="Ambos",payer="Ambos") if x["kind"] in ("tx","bill","budget","goal") else x for x in data]
        trial = {**state, **{x["id"]: x for x in data}}
        if any(v < 0 for v in model(trial, today)[2].values()):
            st.warning(
                "A alteração deixaria uma fatura negativa. Confira ou estorne o pagamento antes."
            )
            st.stop()
        if any(
            g["initial"]
            + sum(
                (1 if x["typ"] == "Aporte" else -1) * x["v"]
                for x in active(trial, "tx")
                if x.get("goal") == g["id"]
            )
            < 0
            for g in active(trial, "goal")
        ):
            st.warning("A alteração deixaria uma meta negativa.")
            st.stop()
        if not data:
            st.warning("Selecione pelo menos um registro.")
            st.stop()
        changed = {ym(x["date"]) for x in data if x["kind"] == "tx"}
        changed.update(
            ym(state[x["id"]]["date"])
            for x in data
            if x["kind"] == "tx" and x["id"] in state
        )
        if any(state.get("close" + m, {}).get("closed") for m in changed):
            st.error("Reabra o mês em Relatórios para alterar este lançamento.")
            st.stop()
        s.pending = event(head, user, action, data)
        send()

    def send():
        try:
            ok = commit(ws, s.pending)
        except Exception:
            s.pop("raw",None)
            contingency214("Gravação sem confirmação. Reconecte e confira a operação pendente antes de repetir.")
            st.stop()
        s.pop("pending", None)
        s.pop("raw", None)
        s.msg = (
            "Gravação conferida."
            if ok
            else "A base mudou. Confira os últimos dados e refaça a operação."
        )
        s.serial = s.get("serial", 0) + 1
        s.pop("draft", None)
        st.rerun()

    if "pending" in s:
        st.warning("Operação sem confirmação · " + s.pending["action"])
        if st.button("Conferir e tentar novamente"):
            send()
        if st.button("Recarregar sem reenviar"):
            s.pop("pending")
            s.pop("raw", None)
            st.rerun()
        st.stop()

    def get(k):
        return active(state, k)

    t, bal, inv, bills, cal = model(state, today)
    cash, pending, inc, projected, daily, budget, spent = summarize(state, today, cur,(t,bal,inv,bills,cal))
    names = list(
        dict.fromkeys(
            list(users)
            + [
                x["owner"]
                for x in state.values()
                if x.get("owner") and x["owner"] != "Ambos"
            ]
        )
    )
    owners = ["Ambos"] + names
    future213,series=horizon213(today,cash,cal)
    alerts213,subs213=risks213(t,today)
    safe214,planned214,unknown214,debits214=guard214(state,today,cash,lambda until: (row for row in future213 if row[0]<=until))
    fixed214=sum(b["v"] for b,d,paid in bills(cur) if not paid)
    target217,limit217,room217,days217=allowance217(today,cash,home["reserve"],planned214,future213,t,budget,spent,fixed214)
    daily=limit217
    cards = get("card")
    banks = get("bank")

    annuals=[x for x in get("annual") if not x.get("removed")]
    checks215=[x for x in get("check215") if not x.get("removed")]
    params=home.get("score215",[80,3,40])
    revenue=sum(x["v"] for x in t if x["typ"]=="Receita" and ym(x["date"])==cur)
    limits=sum(x["v"] for x in cards)
    used215=sum(inv.values())
    goals215=get("goal")
    full215=sum(g["v"] for g in goals215)
    held215=sum(g["initial"]+sum(x["v"]*(1 if x["typ"]=="Aporte" else -1) for x in t if x.get("goal")==g["id"] and day(x["date"])<=today) for g in goals215)
    expense215=spent+fixed214
    prior215=sum(x["v"] for x in t if x["typ"]=="Despesa" and ym(x["date"])==ym(shift(today,-1)))
    factors215=[
        ("Renda",min(1,params[0]*revenue/100/max(1,expense215)) if revenue else None,f"Gastos e contas do mês / renda · alvo até {params[0]}%"),
        ("Reserva",min(1,home.get("em215",0)/(prior215*params[1])) if prior215 else None,f"Alvo de {params[1]} meses da despesa anterior"),
        ("Cartões",min(1,params[2]*limits/100/max(1,used215)) if limits else None,f"Total em aberto / limites · alvo até {params[2]}%"),
        ("Orçamento",min(1,budget/max(1,expense215)) if budget else None,"Limites da casa / gastos e contas do mês"),
        ("Metas",min(1,max(0,held215/full215)) if full215 else None,"Total acumulado / objetivos"),
        ("Recorrências",min(1,.5*revenue/max(1,sum(x["v"] for x,d,paid in bills(cur)))) if revenue else None,"Contas recorrentes / renda do mês · alvo até 50%")]
    scores=[r for _,r,_ in factors215 if r is not None]
    score215=round(100*statistics.mean(scores)) if scores else None
    notifications=[]
    for d,n,v in future213:
        if d<=today+timedelta(days=4):notifications.append(("Hoje" if d==today else "Próximo",n,br(d)+" · "+money(v)))
    shop215=sum(x["v"] for x in t if x["typ"]=="Despesa" and ym(x.get("purchase") or x["date"])==cur and x["cat"]==home.get("shopcat","Mercado"))
    if home.get("shopcap") and (shop215+planned214)>=.85*home["shopcap"]:notifications.append(("Atenção","Limite de mercado","Incluindo a lista · "+money(shop215+planned214)))
    for x in get("lot"):
        if x["q"] and x.get("expiry") and day(x["expiry"])<=today+timedelta(days=7):notifications.append(("Atenção",x["name"],"Validade · "+br(x["expiry"])))
    for g in goals215:
        gheld=g["initial"]+sum(x["v"]*(1 if x["typ"]=="Aporte" else -1) for x in t if x.get("goal")==g["id"] and day(x["date"])<=today)
        if g["v"] and gheld/g["v"]>=.6:notifications.append(("Meta",g["name"],f"{gheld/g['v']:.0%} atingidos"))
    if not demo and s.get("backup")!=str(today):notifications.append(("Atenção","Backup diário","Sem confirmação"))
    if safe214<0:notifications.insert(0,("Prioridade","Saldo livre negativo",money(safe214)))
    for z in annuals:
        if z["funded"]<z["v"] and day(z["deadline"])<=today+timedelta(days=30):notifications.append(("Atenção",z["name"],"Plano até "+br(z["deadline"])))
    for cat,total,_ in alerts213:
        notifications.append(("Atenção",cat+" acima do padrão",money(total)+" no mês"))
    if checks215 and checks215[-1].get("gap"):notifications.append(("Prioridade","Divergência na última conferência",money(checks215[-1]["gap"])))
    if unknown214:notifications.append(("Atenção","Lista incompleta",str(unknown214)+" produto(s) sem preço"))
    notifications.sort(key=lambda x:["Prioridade","Hoje","Atenção","Próximo","Meta"].index(x[0]))

    def opts(arr):
        return {
            x["id"]: x["name"] + " · " + x["owner"] + " · " + x["id"][:4] for x in arr
        }

    def choose(label, arr, key=None, default=None):
        choices = opts(arr)
        return st.selectbox(
            label,
            list(choices),
            index=list(choices).index(default) if default in choices else 0,
            format_func=choices.get,
            key=key,
        )

    def val(label, v=0):
        return cents(
            st.number_input(
                label, min_value=0.0, value=v / 100, step=10.0, format="%.2f"
            )
        )

    def line(a, b, sub="", color="var(--ink)"):
        return f'<div class="nrpair nrline"><div><b>{esc(a)}</b><div class="nrsmall">{esc(sub)}</div></div><strong style="color:{color}">{esc(b)}</strong></div>'

    def bar(v, total):
        return f'<div class="nrtrack"><div style="width:{max(0,min(100,v*100/max(1,total)))}%"></div></div>'

    def box(x):
        st.html('<div class="nrbox">' + x + "</div>")

    def move(p):
        if p!="Lançar":s.pop("import217",None)
        s.page = p
        st.rerun()

    categories217={}
    for entry in (sorted(t,key=lambda row:row.get("purchase") or row["date"],reverse=True) if s.get("page") in ("Lançar","Mais") else ()):
        if entry["typ"]=="Despesa" and entry.get("cat") not in ("Outros",None,""):
            categories217.setdefault(merchant215(entry["name"]),Counter())[entry["cat"]]+=1
    def suggest217(name):
        counts=categories217.get(merchant215(name))
        return counts.most_common(1)[0][0] if counts else category215(name,[])
    def card_import215():
        available=[x for x in cards if x.get("cut") and x.get("due")]
        if not available:
            st.info("Configure fechamento e vencimento em Mais → Cartões antes de importar.")
            return
        cid=choose("Cartão da compra",available,"cardpick215")
        card=state[cid]
        ref=st.date_input("Dia dos gastos sem data",today,max_value=today,key="ref215")
        st.caption("Use uma captura só das compras ou PDF sem senha. O texto é processado no servidor do portal. Recorte dados pessoais. Não envie senha, CVV nem o número completo do cartão.")
        files=st.file_uploader("Print ou fatura · JPG, PNG ou PDF",type=["png","jpg","jpeg","pdf"],accept_multiple_files=True,key="docs215"+str(serial))
        force=st.checkbox("Forçar leitura por imagem no PDF",key="force215")
        key="ctext215"+str(serial)+cid+digest("|".join(hashlib.sha256(f.getvalue()).hexdigest() if f.size<=12000000 else f.name for f in files))[:12]
        if st.button("Reconhecer gastos",disabled=not files):
            if len(files)>5 or sum(f.size for f in files)>20000000:st.warning("Envie no máximo cinco arquivos e 20 MB por lote.")
            else:
                try:
                    with st.spinner("Identificando as compras…"):
                        pieces=[read215(file,force) for file in files]
                    s[key]=("\n"+ref.strftime("%d/%m/%Y")+"\n").join(pieces)
                    if not s[key].strip():st.warning("Sem texto legível. Tente outra foto ou cole as linhas abaixo.")
                except Exception:st.warning("Não consegui ler o lote. Confira a nitidez, o Tesseract, o limite de 12 páginas e 12 MB por arquivo e se o PDF está desbloqueado. Você pode colar o texto.")
        txt=st.text_area("Texto reconhecido ou colado",height=145,placeholder="29/12/2026 Mercado Central 89,90\nCafé da Praça 12,50",key=key,max_chars=120000)
        if not txt.strip():return
        try:entries,skipped=cardlines215(txt,ref)
        except ValueError as err:st.warning(str(err));return
        st.caption("Confira o texto original. Use uma compra por linha com preço positivo no final. Datas sem ano usam a ocorrência mais recente até o mês de referência. Uma data no cabeçalho vale para as linhas seguintes.")
        if skipped:st.warning(f"{len(skipped)} linha(s) suspeita(s) ou não importável(is). Confira as ausências no texto, inclusive sinais negativos, pagamentos e estornos. Nenhum crédito é lançado aqui.")
        if not entries:st.info("Nenhuma compra identificada. Exemplo · 29/12/2026 Padaria 12,30");return
        identified=set()
        for row in entries:
            d=datetime.strptime(row["Data"],"%d/%m/%Y").date();n=row["Descrição"];v=cents(row["Valor"])
            signature=(d,v)
            if d>today:row["Revisar"]="Data futura"
            elif duplicate215(t,cid,d,due(d,card),n,v) or signature in identified:row["Revisar"]="Possível duplicidade"
            elif d<=day(home["start"]):row["Revisar"]="Conferir fatura inicial"
            identified.add(signature)
            row.update(Incluir=not row["Revisar"],Categoria=suggest217(n),Vencimento=br(due(d,card)))
        st.caption("Parcelas ficam desmarcadas. Inclua somente o valor da parcela exibida e informe o vencimento desta fatura. Para dividir o preço integral em várias parcelas use Lançar. Confira também compras que já compõem o saldo inicial do cartão.")
        editkey=digest(repr((txt,cid,ref,head)))[:16]
        edited=st.data_editor(pd.DataFrame(entries)[["Incluir","Data","Descrição","Valor","Categoria","Vencimento","Revisar"]],key="cgrid"+editkey,hide_index=True,width="stretch",disabled=["Revisar"])
        changes=[];found=set();risky=False
        for r in edited.to_dict("records"):
            if not r["Incluir"]:continue
            try:
                d=datetime.strptime(r["Data"],"%d/%m/%Y").date()
                cycle=datetime.strptime(r["Vencimento"],"%d/%m/%Y").date()
                n=r["Descrição"].strip();v=cents(r["Valor"]);category=r["Categoria"].strip()
                if not category or not n or not re.fullmatch(r"(?:\d{1,3}(?:\.\d{3})+|\d+)[,.]\d{2}",r["Valor"].strip()) or not 0<v<=99999999 or d>today or cycle<d or special215(n) or re.search(r"(?:\d[ -]?){13,19}",n):raise ValueError()
            except Exception:st.error("Revise datas, valor, estabelecimento e categoria. Edite o vencimento se corrigiu a data. Retire pagamentos ou créditos.");return
            if r["Revisar"] or (d,v) in found or duplicate215(t,cid,d,cycle,n,v) or cycle!=due(d,card):risky=True
            found.add((d,v))
            changes.append(tx(n,v,cycle,cat=category,card=cid,bank="",method=card["name"],purchase=str(d),origin="cartao215"))
        if not changes:st.info("Selecione as compras que deseja conferir.");return
        totals=Counter()
        for x in changes:totals[x["date"]]+=x["v"]
        st.markdown(f"**{len(changes)} compra(s) · {money(sum(totals.values()))}**")
        for d,v in sorted(totals.items()):st.caption("Fatura de "+br(d)+" · "+money(inv.get((cid,d),0))+" → "+money(inv.get((cid,d),0)+v))
        if risky:st.warning("Há parcelas, coincidências ou datas para revisar na seleção. Confira antes de confirmar.")
        approval=digest(repr((head,[(x["name"],x["v"],x["cat"],x["date"],x["purchase"],cid) for x in changes])))
        checked=st.checkbox("Conferi as compras, parcelas, valores e vencimentos selecionados",key="confirm215"+approval)
        if st.button("Lançar no cartão",type="primary",disabled=not checked,key="add215"+approval):
            save("Importação de cartão",changes)


    s.setdefault("page", "Início")
    page = s.page
    st.html("""<style>.stMainBlockContainer{padding-top:0!important;max-width:1160px}
.st-key-nrhead{background:#060e28;box-shadow:0 0 0 100vw #060e28;clip-path:inset(0 -100vw);padding:6px 0;min-height:74px;border-bottom:1px solid #ffffff24;gap:10px!important}
.st-key-nrhead button,.st-key-nrhead button p,.st-key-nrhead button span{background:transparent!important;color:white!important;border:0!important}
.st-key-nrhead button{padding:5px!important}
.st-key-nrhead img{width:72px;display:block}
.st-key-nrhead [data-testid=stElementContainer]:has(img){margin-right:auto!important}
.st-key-dock{top:13px!important;bottom:auto!important;width:min(49vw,640px)!important;left:44%;background:#060e28!important;border:0;box-shadow:none;padding:0;border-radius:14px}
.st-key-dock button,.st-key-dock button p,.st-key-dock button span{background:transparent!important;color:#e6ecff!important;font-size:14px}
.st-key-dock button[kind=primary] *,.st-key-dock button:hover *{color:#24edac!important}
.st-key-dock button span[data-testid=stIconMaterial]{font-size:19px!important}
.hero217{position:relative;background:#060e28;color:white;box-shadow:0 0 0 100vw #060e28;clip-path:inset(0 -100vw);margin-top:-17px;padding:23px 0 80px;isolation:isolate}
.hero217 svg{position:absolute;bottom:0;right:calc((100% - 100vw)/2);width:70%;height:100%;mask-image:linear-gradient(90deg,transparent,#000 28%);z-index:-1}
.hero217 small{color:#c8d4e9;font-size:14px;margin-left:13px;font-weight:400}.hello217{font-size:24px;font-weight:700;margin-bottom:20px}
.amt217{font-size:47px;font-weight:720;letter-spacing:-1.4px;line-height:1.25}
.today217{font-size:16px;margin:6px 0 9px;color:#eaf1ff}.today217 b{color:#22edaa;margin-left:8px}
.sync217{font-size:13px;color:#c6d3e4}
.st-key-quick217{margin-top:-62px!important;background:var(--paper);padding:14px 6%;border-radius:19px;box-shadow:0 5px 22px #1322370b;position:relative}
.st-key-quick217 [data-testid=stHorizontalBlock]{flex-wrap:nowrap!important;gap:0!important}
.st-key-quick217 [data-testid=stColumn]{min-width:0!important;flex:1!important}
.st-key-quick217 button{border:0!important;padding:0!important;background:transparent!important}
.st-key-quick217 button>div,.st-key-quick217 button{flex-direction:column;gap:6px}
.st-key-quick217 button span[data-testid=stIconMaterial]{display:grid;place-items:center;width:45px;height:45px;background:#eef3fa;color:#15294a;border-radius:50%;font-size:23px}
.st-key-quick217 [data-testid=stColumn]:first-child button span[data-testid=stIconMaterial]{background:#14efaa}
.st-key-quick217 button p{font-size:14px;font-weight:600}
.head217,.item217,.title217{display:flex;align-items:center;justify-content:space-between;gap:10px}
.head217{margin:9px 0 0;font-size:21px;font-weight:bold}.grid217{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.grid217 article{padding:22px;background:var(--paper);border-radius:20px;border:1px solid var(--edge);min-width:0}
.title217{font-size:19px;font-weight:700;margin-bottom:12px}
.grid217 small,.head217 small{color:var(--soft);font-size:13px;font-weight:400;display:block}
.item217{font-size:15px;min-height:43px}.item217 div{flex:1;overflow-wrap:anywhere}.item217 i{width:10px;height:10px;border-radius:100%}
.item217 strong{text-align:center;background:#7c93bb19;padding:6px 12px;border-radius:10px}.item217 strong small{font-size:10px}
.item217:has(strong){min-height:66px;border-top:1px solid var(--edge)}
.track217{display:flex;gap:3px;border-radius:10px;height:11px;overflow:hidden;margin:19px 0 12px;background:var(--edge)}
.st-key-list217 button{background:#dcf8ef!important;border:0!important}.st-key-list217 button *{color:#07614a!important}
@media(prefers-reduced-motion:no-preference){.grid217,.amt217{animation:nrIn .22s ease-out}}
@media(max-width:1040px){
.st-key-dock{top:auto!important;bottom:0!important;left:50%;width:100vw!important;background:var(--paper)!important;border-top:1px solid var(--edge);border-radius:0;padding:8px 0 max(10px,env(safe-area-inset-bottom))}
.st-key-dock button,.st-key-dock button>div{flex-direction:column;gap:3px}
.st-key-dock button p,.st-key-dock button span{color:var(--soft)!important;font-size:11px!important}
.st-key-dock button[kind=primary] *{color:var(--accent)!important}
}
@media(max-width:730px){
.grid217{grid-template-columns:1fr;gap:12px}.grid217 article{padding:16px}.title217{font-size:17px;margin-bottom:7px}.item217{font-size:14px;min-height:36px}
.st-key-nrhead{min-height:62px;gap:3px!important}.st-key-nrhead img{width:54px}
.st-key-nrhead button{min-width:26px!important;padding:3px!important}
.hero217{padding:15px 4px 100px}.hello217{font-size:22px;margin-bottom:15px}.hero217 small{font-size:12px}
.amt217{font-size:37px}.today217{font-size:14px}.hero217 svg{height:94px;width:110%;bottom:23px;mask-image:none}
.st-key-quick217{padding:12px 3px}.st-key-quick217 button p{font-size:clamp(10px,2.9vw,13px);white-space:nowrap}
.st-key-quick217 button span[data-testid=stIconMaterial]{width:40px;height:40px}
.head217{font-size:18px;margin:2px 0 0}.head217 small{font-size:12px}
}
.st-key-quick217 [data-has-shortcut]{display:flex!important;flex-direction:column!important;align-items:center!important;gap:6px!important}
.st-key-quick217 [data-has-shortcut]>span:first-child{display:block!important;width:45px!important}
.st-key-quick217 button span[data-testid=stIconMaterial]{margin:auto}
.st-key-nrhead{position:fixed!important;top:0;left:50%;transform:translateX(-50%);width:min(1120px,94vw)!important;z-index:970}
.stMainBlockContainer{padding-top:74px!important}
.hero217{margin-top:-54px;padding-top:42px}
.hero217:after{content:"";background:url(data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA4MDAgMjYwIiBwcmVzZXJ2ZUFzcGVjdFJhdGlvPSJub25lIj48cGF0aCBkPSJNMCAxMTAgQzIzMCAxNTAgMzYwIDMxNSA4MDAgMTAiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzEzZjVhMyIgb3BhY2l0eT0iMC41OCIvPjxwYXRoIGQ9Ik0wIDExNCBDMjMwIDE0NCAzNjAgMzA4IDgwMCAxOSIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTNmNWEzIiBvcGFjaXR5PSIwLjI2Ii8+PHBhdGggZD0iTTAgMTE4IEMyMzAgMTM4IDM2MCAzMDEgODAwIDI4IiBmaWxsPSJub25lIiBzdHJva2U9IiMxM2Y1YTMiIG9wYWNpdHk9IjAuMjYiLz48cGF0aCBkPSJNMCAxMjIgQzIzMCAxMzIgMzYwIDI5NCA4MDAgMzciIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzEzZjVhMyIgb3BhY2l0eT0iMC4yNiIvPjxwYXRoIGQ9Ik0wIDEyNiBDMjMwIDEyNiAzNjAgMjg3IDgwMCA0NiIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTNmNWEzIiBvcGFjaXR5PSIwLjU4Ii8+PHBhdGggZD0iTTAgMTMwIEMyMzAgMTIwIDM2MCAyODAgODAwIDU1IiBmaWxsPSJub25lIiBzdHJva2U9IiMxM2Y1YTMiIG9wYWNpdHk9IjAuMjYiLz48cGF0aCBkPSJNMCAxMzQgQzIzMCAxMTQgMzYwIDI3MyA4MDAgNjQiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzEzZjVhMyIgb3BhY2l0eT0iMC4yNiIvPjxwYXRoIGQ9Ik0wIDEzOCBDMjMwIDEwOCAzNjAgMjY2IDgwMCA3MyIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTNmNWEzIiBvcGFjaXR5PSIwLjI2Ii8+PHBhdGggZD0iTTAgMTQyIEMyMzAgMTAyIDM2MCAyNTkgODAwIDgyIiBmaWxsPSJub25lIiBzdHJva2U9IiMxM2Y1YTMiIG9wYWNpdHk9IjAuNTgiLz48cGF0aCBkPSJNMCAxNDYgQzIzMCA5NiAzNjAgMjUyIDgwMCA5MSIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTNmNWEzIiBvcGFjaXR5PSIwLjI2Ii8+PHBhdGggZD0iTTAgMTUwIEMyMzAgOTAgMzYwIDI0NSA4MDAgMTAwIiBmaWxsPSJub25lIiBzdHJva2U9IiMxM2Y1YTMiIG9wYWNpdHk9IjAuMjYiLz48cGF0aCBkPSJNMCAxNTQgQzIzMCA4NCAzNjAgMjM4IDgwMCAxMDkiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzEzZjVhMyIgb3BhY2l0eT0iMC4yNiIvPjxwYXRoIGQ9Ik0wIDE1OCBDMjMwIDc4IDM2MCAyMzEgODAwIDExOCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTNmNWEzIiBvcGFjaXR5PSIwLjU4Ii8+PHBhdGggZD0iTTAgMTYyIEMyMzAgNzIgMzYwIDIyNCA4MDAgMTI3IiBmaWxsPSJub25lIiBzdHJva2U9IiMxM2Y1YTMiIG9wYWNpdHk9IjAuMjYiLz48cGF0aCBkPSJNMCAxNjYgQzIzMCA2NiAzNjAgMjE3IDgwMCAxMzYiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzEzZjVhMyIgb3BhY2l0eT0iMC4yNiIvPjxwYXRoIGQ9Ik0wIDE3MCBDMjMwIDYwIDM2MCAyMTAgODAwIDE0NSIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTNmNWEzIiBvcGFjaXR5PSIwLjI2Ii8+PHBhdGggZD0iTTAgMTc0IEMyMzAgNTQgMzYwIDIwMyA4MDAgMTU0IiBmaWxsPSJub25lIiBzdHJva2U9IiMxM2Y1YTMiIG9wYWNpdHk9IjAuNTgiLz48cGF0aCBkPSJNMCAxNzggQzIzMCA0OCAzNjAgMTk2IDgwMCAxNjMiIGZpbGw9Im5vbmUiIHN0cm9rZT0iIzEzZjVhMyIgb3BhY2l0eT0iMC4yNiIvPjxwYXRoIGQ9Ik0wIDE4MiBDMjMwIDQyIDM2MCAxODkgODAwIDE3MiIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMTNmNWEzIiBvcGFjaXR5PSIwLjI2Ii8+PC9zdmc+) no-repeat center/100% 100%;position:absolute;bottom:0;right:calc((100% - 100vw)/2);width:70%;height:95%;mask-image:linear-gradient(90deg,transparent,#000 28%);z-index:-1}
@media(max-width:1040px){
.st-key-dock [data-has-shortcut]{display:flex!important;flex-direction:column!important;align-items:center!important;gap:4px!important}
.st-key-dock [data-has-shortcut]>span:first-child{margin:0!important}
}
@media(max-width:730px){
.stMainBlockContainer{padding-top:62px!important}
.hero217:after{height:104px;width:110%;bottom:22px;mask-image:none}
.hero217{padding-top:32px}
.st-key-quick217 [data-has-shortcut]>span:first-child{width:40px!important}
}
.st-key-quick217 [data-has-shortcut]>span:first-child{height:45px!important;min-height:45px!important;margin:0!important}
.st-key-quick217 button{min-height:76px!important}
.st-key-quick217 [data-has-shortcut]{height:auto!important;overflow:visible!important}
@media(max-width:730px){
.st-key-quick217 [data-has-shortcut]>span:first-child{height:40px!important;min-height:40px!important}
.st-key-quick217 button{min-height:63px!important}
.hero217{margin-top:-62px;padding-top:18px}
}
</style>""")
    loading.empty()
    with st.container(horizontal=True, vertical_alignment="center", key="nrhead"):
        st.html(logo)
        if st.button("",icon=":material/visibility_off:" if s.get("blind") else ":material/visibility:",help="Mostrar" if s.get("blind") else "Ocultar",key="privacy217"):
            s.blind = not s.get("blind")
            st.rerun()
        if not s.get("blind") and st.button(str(len(notifications)),icon=":material/notifications:",key="bell215",help="Notificações"):
            s["tools213"]="Notificações";move("Mais")
        if st.button("",icon=":material/lock:",help="Bloquear portal",key="lock216"):
            logout("Bloqueio manual")
        with st.popover(user[:1].upper(),help="Ajustes"):
            st.subheader("Ajustes")
            if st.toggle("Histórico de acessos"):
                st.caption("Perfil atual · últimos 30 eventos desde o início do servidor · Brasília")
                mutex,_,events=access216()
                with mutex: history=list(events[user])
                for entry in history:st.caption(entry)

            choice = st.selectbox(
                "Aparência",
                ["Automático", "Claro", "Escuro"],
                index=["Automático", "Claro", "Escuro"].index(theme),
            )
            if choice != theme:
                s.theme = choice
                st.rerun()
            if st.button("Sincronizar agora"):
                s.pop("raw", None)
                st.rerun()
            if st.button("Sair"):
                logout()
    if s.get("blind"):
        st.info("Valores ocultos")
        st.stop()
    @st.fragment(run_every=45)
    def live214():

        if demo or time.time()-s.get("sync",0)<35:return
        try:
            incoming=ws.get_all_values()
            if not incoming or len(incoming)<2:raise ValueError()
            if incoming!=s.raw:replay(incoming)
        except Exception:
            s.pop("raw",None)
            s["offline214"]=True
            st.rerun()
        if incoming!=s.raw:
            if page=="Início" or (page=="Compras" and s.get("shopmode")=="Lista" and not s.get("shopedit") and not s.get("code213")):
                s.raw=incoming;s.sync=time.time()
                s["remote214"]=True
                st.rerun()
            st.warning("A conta mudou em outro dispositivo. Atualize antes de continuar. A atualização pode limpar edições em andamento.")
            if st.button("Ler alterações",key="update214"):
                s.pop("raw",None);st.rerun()
        else:
            s.sync=time.time()
            s["checked214"]=(s.get("connection"),user,s.sync,incoming)
    live214()
    if s.pop("remote214",False):st.toast("Alterações recebidas · "+str(events[-1].get("action","Diário atualizado")))
    st.html("""<style>
    @media(prefers-reduced-motion:no-preference){.sum214 article,.shopsummary,.nrbox,[class*=st-key-srow],.big214{animation:nrIn .21s ease-out}button{transition:background-color .16s,box-shadow .16s}}
    .stApp :is([data-baseweb=select],[data-baseweb=input]) input{-webkit-text-fill-color:var(--ink)}
    .stApp [data-testid=stSkeleton]{border-radius:16px}
    </style>""")
    if demo and page!="Início":st.caption("Demonstração · valores fictícios")
    def notices217():
        if "msg" in s:
            st.info(s.pop("msg"))
        if refreshed214:st.caption("O diário mudou · confira os valores atualizados.")
        if not demo and s.get("backup") != str(today):
            st.warning("Cópia de hoje sem confirmação. Confira Mais → Backup e histórico.")
    if page!="Início":notices217()
    st.html("""<style>@media(max-width:680px){.st-key-dock button p{font-size:clamp(9px,2.65vw,12px)!important}.st-key-dock button{padding:0!important}.st-key-dock [data-testid=stHorizontalBlock]{gap:0!important}}</style>""")
    with st.container(key="dock"):
        for col, p in zip(
            st.columns(6), ["Início", "Contas", "Lançar", "Compras", "Extrato", "Mais"]
        ):
            if col.button(
                p,
                icon=":material/"+dict(zip(["Início","Contas","Lançar","Compras","Extrato","Mais"],["home","account_balance_wallet","add","shopping_cart","receipt_long","more_horiz"]))[p]+":",
                type="primary" if page == p else "secondary",
                width="stretch",
            ):
                move(p)
    serial = s.get("serial", 0)

    def month(key):
        months = sorted(
            set(
                [ym(shift(today, i)) for i in range(-12, 37)]
                + [ym(x["date"]) for x in t]
            )
        )
        return st.selectbox(
            "Mês", months, index=months.index(cur), format_func=monthlabel, key=key
        )

    def person(x):
        return x.get("owner", "Ambos")

    def sign(x):
        return (1 if x["typ"] in ["Receita", "Resgate", "Ajuste positivo"] else -1) * x[
            "v"
        ]

    def display(a):
        if not a:
            st.caption("Nenhum lançamento neste período.")
            return
        box(
            "".join(
                line(
                    x["name"],
                    money(sign(x)),
                    br(x["date"]) + " · " + x["cat"] + " · " + (state.get(x.get("card"),{}).get("name","Cartão") if x.get("card") else "Pagamento de fatura" if x.get("pay") else person(x)),
                    "var(--accent)" if sign(x) > 0 else "var(--ink)",
                )
                for x in a
            )
        )

    def forecast(n=1):
        a = cash
        out = []
        for d, name, v in sorted(
            cal(shift(today, n - 1, 31)), key=lambda l: (l[0], l[2])
        ):
            a += v
            out.append(
                {"Data": br(d), "Movimento": name, "Valor": money(v), "Saldo": money(a)}
            )
        return out

    if page == "Início":
        stamp=datetime.fromtimestamp(s.sync,TZ).strftime("%H:%M")
        partial=unknown214 or any(x.get("review") for x in t) or any(not c.get("cut") for c in cards)
        amount="Revisar lista" if unknown214 else money(limit217)+(" *" if partial else "")
        st.html(f"""<div class="hero217">
        <div class="hello217">Olá, {esc(user)}<small>Conta compartilhada</small></div>
        Saldo da casa<div class="amt217">{money(cash)}</div>
        <div class="today217">Quanto podemos gastar hoje? <b>{amount}</b></div>
        <div class="sync217">✓ {'Demonstração' if demo else 'Sincronizado'} às {stamp}</div></div>""")
        with st.container(key="quick217"):
            for col,label,icon in zip(st.columns(5),["Lançar","Importar","Cartões","Compras","Agenda"],["add","download","credit_card","shopping_cart","calendar_month"]):
                if col.button(label,icon=f":material/{icon}:",key="fast217"+label,width="stretch"):
                    if label=="Importar":
                        s["import217"]=True
                        move("Lançar")
                    if label in ("Lançar","Compras"):move(label)
                    s["tools213"]="Agenda da casa" if label=="Agenda" else label
                    move("Mais")
        notices217()
        mn=min(series)
        end217=today+timedelta(days=7)
        pay217=[(d,n,-v) for d,n,v in future213 if d<=end217 and v<0]
        total217=sum(v for _,_,v in pay217)
        free217=cash-total217-home["reserve"]-planned214
        dist=[("Contas a pagar",total217,"#5382ea"),("Reserva",home["reserve"],"#a394ed"),("Lista de compras"+(" · parcial" if unknown214 else ""),planned214,"#ffbb6a"),("Livre para gastar" if free217>=0 else "Faltam",abs(free217),"#10c895" if free217>=0 else "#ea5263")]
        track="".join(f'<div style="flex:{v};background:{c}"></div>' for n,v,c in dist if v and n!="Faltam")
        legend="".join(f'<div class="item217"><i style="background:{c}"></i><div>{n}</div><b>{money(v)}</b></div>' for n,v,c in dist)
        rows217=""
        for d,n,v in pay217[:3]:
            diff=(d-today).days
            when="Hoje ou em atraso" if not diff else "Amanhã" if diff==1 else f"Em {diff} dias"
            mon="JAN FEV MAR ABR MAI JUN JUL AGO SET OUT NOV DEZ".split()[d.month-1]
            rows217+=f'<div class="item217"><strong>{d:%d}<small>{mon}</small></strong><div>{esc(n)}<small>{when}</small></div><b>{money(v)}</b></div>'
        if len(pay217)>3:rows217+=f'<small>Mais {len(pay217)-3} na agenda</small>'
        st.html(f'<div class="head217">Visão geral<small>{today:%d/%m/%Y}</small></div>')
        st.html(f"""<div class="grid217"><article><div class="title217">Destino do saldo</div><small>Próximos 7 dias · até {end217:%d/%m}</small>
        <div class="track217">{track}</div>{legend}</article><article><div class="title217">Próximos pagamentos</div>{rows217 or '<small>Nenhum pagamento previsto nos próximos 7 dias.</small>'}</article></div>""")
        open215=[x for x in get("grocery") if not x.get("removed")]
        picked215=[x for x in open215 if x["cart"]]
        with st.container(key="list217"):
            if st.button(f"Lista de compras · {len(picked215)} de {len(open215)} no carrinho",icon=":material/shopping_cart:",width="stretch"):
                s["shopmode"]="Lista";move("Compras")
        if unknown214:st.warning(f"Estimativa parcial. Preencha o preço de {unknown214} produto(s) na lista.")
        elif partial:st.caption("* Estimativa provisória. Confira os cartões e o extrato.")
        if mn<0:st.warning("Caixa negativo previsto em "+br(today+timedelta(days=next(j for j,v in enumerate(series) if v<0))))
        if room217<0:st.warning("Faltam "+money(-room217)+" para os compromissos, a reserva e a lista no período do cálculo diário.")
        if alerts213:st.caption(alerts213[0][0]+" acima do padrão · "+money(alerts213[0][1])+" no mês.")
        with st.expander("Quanto podemos gastar hoje? · Entenda o cálculo"):
            st.write(f"Próxima receita em {br(target217)}." if target217 else "Sem receita prevista em 90 dias. Usamos o fim deste mês.")
            st.write(f"Saldo atual menos pagamentos até {br(target217 or shift(today,0,31))}, reserva e compras previstas = {money(room217)}. Dividimos o valor positivo por {days217} dia(s), sem antecipar receitas. Incluímos pagamentos no dia do recebimento.")
            if budget:st.caption("O orçamento restante deste mês também limita a sugestão diária.")
            st.caption("A visão de sete dias usa um intervalo fixo. Gastos não registrados podem mudar a estimativa.")
        with st.expander("Evolução do saldo · 7, 15, 30 ou 90 dias"):
            period=st.radio("Horizonte",[7,15,30,90],horizontal=True,format_func=lambda x:f"{x} dias")
            part=series[:period+1]
            st.line_chart(pd.DataFrame({"Saldo (R$)":[v/100 for v in part]},index=pd.date_range(today,periods=len(part))),color="#0c987a")
            st.caption("Menor saldo em "+br(today+timedelta(days=part.index(min(part))))+" · "+money(min(part))+"  |  Saldo final · "+money(part[-1]))
            st.caption("Inclui entradas e saídas registradas. A reserva e a lista aberta não são saídas realizadas.")
        with st.expander("Atividade da conta compartilhada"):
            for ev in reversed([e for e in events if e["ok"]][-6:]):
                st.text(f'{ev.get("when","")[:16].replace("T"," ")} · {ev.get("user","Casa")} · {ev.get("action","Atualização")}')
        with st.container(horizontal=True):
            for label,route in [("Conferir saldo","Conferir saldo"),("Importar cartão","Importar cartão"),("Posso comprar?","Simulador"),("Assistente","Inteligência")]:
                if st.button(label,key="go214"+route):
                    s["tools213"]=route;move("Mais")
        with st.expander("Planos da casa"):
            plans=[]
            if home.get("shopcap"):
                market=sum(x["v"] for x in t if x["typ"]=="Despesa" and x["cat"]==home.get("shopcat","Mercado") and ym(x.get("purchase") or x["date"])==cur)
                plans.append((home.get("shopcat","Mercado"),market,home["shopcap"]))
            for b in get("budget"):
                if b["name"] not in [p[0] for p in plans]:plans.append((b["name"],sum(x["v"] for x in t if x["typ"]=="Despesa" and ym(x["date"])==cur and x["cat"]==b["name"]),b["v"]))
            plans=plans[:2]+[(g["name"],g["initial"]+sum(-sign(x) for x in t if x.get("goal")==g["id"] and day(x["date"])<=today),g["v"]) for g in get("goal")][:2]
            if plans:box("".join(line(n,f"{v/limit:.0%}" if limit else "—",money(v)+" de "+money(limit))+bar(v,limit) for n,v,limit in plans))
            else:st.caption("Cadastre orçamentos e metas em Mais.")
        with st.expander("Como chegamos aos valores"):
            box(line("Caixa atual",money(cash))+line("Pagamentos até o fim do mês",money(-pending))+line("Reserva",money(-home["reserve"]))+line("Lista de compras aberta",money(-planned214))+line("Saldo livre",money(safe214))+line("Fim do mês com entradas previstas",money(projected-planned214)))
            st.caption("Saldo livre e limite diário ignoram novas entradas e deduzem a lista uma vez. O limite respeita também o orçamento restante. O gráfico usa apenas movimentos cadastrados, antes da reserva e da lista. Vincule compras já lançadas para evitar dupla contagem temporária.")
        with st.expander("Últimos lançamentos"):
            display(sorted([x for x in t if day(x["date"])<=today],key=lambda x:x["date"],reverse=True)[:8])
        if any(x.get("review") for x in t) or any(not c.get("cut") for c in cards):st.warning("Confira itens pendentes no extrato e cartões sem fechamento. Saldos provisórios.")
        last_month=ym(shift(today,-1))
        if last_month>=ym(home["start"]) and not state.get("close"+last_month,{}).get("closed"):st.caption("Resumo de "+monthlabel(last_month)+" disponível em Mais → Relatórios.")
    elif page=="Compras":
        goods=[x for x in get("grocery") if not x.get("removed")]
        byname={normshop(x["name"]):x for x in goods}
        orders=get("shoporder")
        book=pricebook(orders)
        def estimate(x):
            h=book.get(normshop(x["name"]))
            return x["v"] or (x["q"]*h[-1][1] if h else 0)
        cart=[x for x in goods if x["cart"]]
        waiting=[x for x in goods if not x["cart"]]
        total=sum(x["v"] for x in cart)
        missing=sum(not estimate(x) for x in goods)
        projected_shop=sum(estimate(x) for x in goods)
        category=home.get("shopcat","Mercado")
        cap=home.get("shopcap",0)
        used=sum(x["v"] for x in t if x["typ"]=="Despesa" and x["cat"]==category and ym(x.get("purchase") or x["date"])==cur)
        remaining=cap-used-projected_shop
        st.html("""<style>
        .st-key-shopmode,.st-key-shopmode [data-testid=stRadio],.st-key-shopmode [role=radiogroup]{width:100%!important;max-width:100%!important}.st-key-shopmode [role=radiogroup]{display:grid!important;grid-template-columns:repeat(5,minmax(0,1fr))!important;flex-wrap:nowrap!important;background:var(--paper);padding:4px;border:1px solid var(--edge);border-radius:15px;gap:1px!important}
        .st-key-shopmode [role=radiogroup] label{width:100%!important;min-width:0!important;margin:0!important;flex:1!important;justify-content:center;min-height:42px;border-radius:11px;padding:0!important;gap:0!important}
        .st-key-shopmode [role=radiogroup] label>div>div:first-child{position:absolute!important;opacity:0!important;width:0!important} .st-key-shopmode [role=radiogroup] label{align-items:center!important;display:flex!important} .st-key-shopmode [role=radiogroup] label div:has(p){gap:0!important;padding:0!important;margin:0!important}
        .st-key-shopmode [role=radiogroup] label:has(input:checked){background:#096650}
        .st-key-shopmode [role=radiogroup] label:has(input:checked) p{color:white!important}
        .st-key-shopmode [role=radiogroup] label:focus-within{outline:2px solid #4ac3ab}
        .st-key-shopmode [role=radiogroup] label p{font-size:clamp(11px,2.95vw,14px)!important;font-weight:600}
        .shopsummary{background:linear-gradient(110deg,#102f47,#116257);color:white;padding:21px 26px;border-radius:20px;display:grid;grid-template-columns:1.2fr 1fr 1fr;align-items:center;gap:15px}
        .shopsummary small{display:block;color:#d5ebe7;font-size:13px}.shopsummary b{display:block;font-size:23px;letter-spacing:-.5px;margin:3px 0}
        .shopsummary div:first-child b{font-size:32px}.shopsummary em{font-size:12px;color:#b6f5da;font-style:normal}
        .shopline{display:flex;justify-content:space-between;align-items:center;gap:6px;font-size:15px;overflow-wrap:anywhere}.shopline small{display:block;font-size:12px;color:var(--ink);opacity:.75}.shopline strong{white-space:nowrap;font-size:14px}
        div[class*=st-key-srow]{background:var(--paper);border:1px solid var(--edge);border-radius:15px;padding:8px 13px}
        div[class*=st-key-srow] [data-testid=stHorizontalBlock]{flex-wrap:nowrap!important;gap:10px!important}
        div[class*=st-key-srow] [data-testid=stColumn]{min-width:0!important;flex:1!important}
        div[class*=st-key-srow] [data-testid=stColumn]:first-child,div[class*=st-key-srow] [data-testid=stColumn]:last-child{flex:0 0 44px!important}
        div[class*=st-key-srow] button{min-height:44px!important;padding:0!important}
        @media(max-width:680px){.shopsummary{padding:16px;grid-template-columns:1fr 1fr;gap:9px}.shopsummary div:first-child{grid-column:span 2}.shopsummary div:first-child b{font-size:26px}.shopsummary b{font-size:17px}.shopsummary small,.shopsummary em{font-size:11px}.shopline{font-size:14px}.shopline strong{font-size:12px}div[class*=st-key-srow]{padding:6px 8px}}
        </style>""")
        st.subheader("Compras da casa")
        st.html(f"""<div class="shopsummary"><div><small>No carrinho · {len(cart)} de {len(goods)} produtos</small><b>{money(total)}</b><em>{len(waiting)} para pegar · {missing} sem estimativa</em></div><div><small>Lista completa · estimativa</small><b>{money(projected_shop)}</b><em>{money(projected_shop-total)} além do carrinho</em></div><div><small>{'Saldo projetado' if cap else 'Gasto no mês'} · {esc(category)}</small><b>{money(remaining if cap else used)}</b><em>{money(used)+' de '+money(cap) if cap else 'Defina um limite em Histórico'}</em></div></div>""")
        if cap and 0<=remaining<cap*.15:st.info("A lista e os gastos do mês já comprometem mais de 85% do limite.")
        if cap and remaining<0:st.warning("Estimativa acima do limite em "+money(-remaining))
        if missing:st.caption("Produtos sem preço ficam fora da estimativa. O carrinho soma apenas preços informados.")
        modes=["Lista","Importar","Cupom","Finalizar","Histórico","Despensa"]
        mode=st.radio("Área de compras",modes,horizontal=True,label_visibility="collapsed",key="shopmode")
        st.html("""<style>.st-key-shopmode [role=radiogroup]{grid-template-columns:repeat(6,minmax(0,1fr))!important}@media(max-width:670px){.st-key-shopmode [role=radiogroup]{grid-template-columns:repeat(3,minmax(0,1fr))!important}}</style>""")
        def cashinput(label,v=0,key=None):
            return cents(st.number_input(label,0.,999999.99,v/100,step=.1,format="%.2f",key=key))
        def remember(action,changes):
            s.pop("shopedit",None)
            save(action,changes)
        expiring=[l["name"] for l in get("lot") if l["q"] and l["expiry"] and day(l["expiry"])<=today+timedelta(days=7)]
        if expiring and mode=="Lista":st.warning("Vencidos ou com validade em até 7 dias · "+", ".join(expiring[:6]))
        if mode=="Despensa":
            st.caption("Estoque em embalagens. Finalizar uma compra adiciona os produtos automaticamente. Registre o consumo por lote.")
            with st.expander("Cadastrar estoque existente"):
                with st.form("stockadd",clear_on_submit=True):
                    nm=st.text_input("Produto",max_chars=100)
                    num=st.number_input("Embalagens",1,999)
                    valid=st.date_input("Validade",None)
                    if st.form_submit_button("Guardar") and normshop(nm):remember("Estoque inicial",[item("lot",nm,q=num,expiry=str(valid or ""))])
            lots=[x for x in get("lot") if x["q"]]
            if not lots:st.info("O estoque começa com o cadastro manual ou a próxima compra finalizada.")
            for lot in sorted(lots,key=lambda x:x["expiry"] or "9999"):
                e=lot["expiry"]
                left=(day(e)-today).days if e else None
                note="Sem validade" if left is None else "Vencido" if left<0 else "Vence hoje" if left==0 else f"Vence em {left} dias"
                if left is not None and left<=7:st.warning(lot["name"]+" · "+note)
                with st.expander(f"{lot['name']} · {lot['q']} un. · {note}"):
                    with st.form("lot"+lot["id"]+str(serial)):
                        count=st.number_input("Quantidade restante",0,999,lot["q"])
                        valid=st.date_input("Validade",day(e) if e else None)
                        if st.form_submit_button("Atualizar estoque"):remember("Conferir estoque",[dict(lot,q=count,expiry=str(valid or ""))])
                    if normshop(lot["name"]) not in byname and st.button("Repor na lista",key="rep"+lot["id"]):remember("Reposição",[product(lot["name"])])
        elif mode=="Lista":
            marketmode=st.toggle("Modo mercado",key="market215")
            if marketmode:
                st.html("""<style>.st-key-marketbar215{position:fixed!important;z-index:980;left:50%;transform:translateX(-50%);bottom:calc(83px + env(safe-area-inset-bottom));width:min(695px,94vw)!important;border-radius:15px;background:#0a514b!important;color:white!important;box-shadow:0 3px 14px #153e4930;padding:11px 15px!important}.stMainBlockContainer{padding-bottom:14rem!important}</style>""")
                with st.container(key="marketbar215"):
                    st.html(f'<div class="row214" style="color:white;font-size:14px;display:flex;justify-content:space-between;gap:10px"><b>{money(total)}</b><span>Faltam {len(waiting)} · {money(projected_shop-total)}{" + itens sem preço" if missing else ""}</span></div>')
                if events[-1]["action"] in ("Atualizar produto","Voltar à lista","Remover produto","Adicionar produto","Produto pelo código","Cupom revisado"):
                    restore215=undo215(events,state,len(events)-1)
                    if restore215 and st.button("Desfazer última alteração da lista"):remember("Desfazer lista",restore215)
            with st.expander("Código de barras · câmera ou foto"):
                source=st.radio("Origem",["Foto","Câmera"],horizontal=True)
                pic=st.camera_input("Fotografe o código") if source=="Câmera" else st.file_uploader("Foto do código",type=["jpg","png","jpeg"])
                if pic and st.button("Ler código"):
                    try:s["code213"]=scan213(pic)
                    except Exception:st.warning("Centralize um único código ou digite os números abaixo.")
                code=st.text_input("Código do produto",key="code213",max_chars=14)
                st.caption("O primeiro cadastro associa um código ao nome usado na casa. Não há consulta a catálogos externos.")
                if re.fullmatch(r"\d{8}|\d{12,14}",code):
                    rec=state.get("barcode"+code)
                    title=st.text_input("Produto",rec["name"] if rec else "",key="bar"+code,max_chars=100)
                    if st.button("Salvar código e incluir uma unidade") and normshop(title):
                        old=byname.get(normshop(title))
                        if old and old["q"]>=999:st.warning("Limite de quantidade atingido.")
                        else:
                            new=product(title) if not old else dict(old,q=old["q"]+1,v=round(old["v"]*(old["q"]+1)/old["q"]),cart=False)
                            remember("Produto pelo código",[dict(item("barcode",title),id="barcode"+code),new])
            with st.container(horizontal=True,vertical_alignment="center",gap="small"):
                with st.popover("Adicionar",icon=":material/add:"):
                    with st.form("addshop",clear_on_submit=True):
                        n=st.text_input("Produto",max_chars=100)
                        q=st.number_input("Quantidade",1,999)
                        v=cashinput("Preço unitário estimado (R$)")
                        if st.form_submit_button("Incluir na lista"):
                            if normshop(n) in byname:st.warning("Já está na lista. Edite a quantidade.")
                            else:
                                try:new=product(n,q,v*q)
                                except ValueError:st.warning("Confira o nome e o valor.")
                                else:remember("Adicionar produto",[new])
                if st.button("Atualizar"):
                    s.pop("raw",None);st.rerun()
                focus=st.toggle("Só pendentes",key="pending215") if not marketmode else True
            if marketmode:
                focus=not st.toggle("Mostrar itens do carrinho",key="showcart215")
            sections=sorted(set(x["aisle"] for x in goods))
            if marketmode and sections:
                seq=st.multiselect("Ordem dos corredores · selecione na sequência da loja",sections,key="order215",placeholder="Ordem padrão")
                sections=seq+[k for k in sections if k not in seq]
                if not waiting and focus:st.success("Todos os produtos estão no carrinho. Abra Finalizar para conferir.")
            if len(goods)>8:
                select=st.selectbox("Corredor",["Todos"]+sections)
                if select!="Todos":sections=[select]
            if marketmode and cap and used+total>=cap:st.warning("O carrinho atingiu o limite mensal de mercado.")
            if not goods:st.info("Adicione um produto ou abra Importar para trazer a lista da Alexa.")
            st.html("""<style>
            .st-key-goods214 [data-testid=stVerticalBlock]{gap:7px!important}
            body .st-key-goods214 div[class*=st-key-srow]{padding:2px 8px!important;border:1px solid var(--edge)!important;border-radius:13px!important;background:var(--paper);box-shadow:0 2px 4px #0a334003;transition:border-color .16s}
            body .st-key-goods214 div[class*=st-key-srow]:hover{border-color:#65aa9f!important}
            body .st-key-goods214 div[class*=st-key-srowDone]{background:color-mix(in srgb,var(--paper) 94%,#16a585)!important;border-color:color-mix(in srgb,var(--edge) 63%,#54b39e)!important}
            .st-key-goods214 div[class*=st-key-srow] button{box-shadow:none!important;background:transparent!important;border:0!important;border-radius:10px!important;min-height:44px!important}
            .st-key-goods214 div[class*=st-key-srow] button:hover{background:#91aca524!important}
            .st-key-goods214 div[class*=st-key-pick] button p{display:grid;place-items:center;width:24px;height:24px;border-radius:8px;background:var(--paper);border:1px solid #a9c2c8;color:var(--accent)!important;font-size:15px;font-weight:600}
            .st-key-goods214 div[class*=st-key-srowDone] div[class*=st-key-pick] button p{background:#0b806d!important;border-color:#0b806d;color:white!important}
            .st-key-goods214 div[class*=st-key-edit] button p{letter-spacing:1.6px;color:var(--soft)!important;font-size:12px}
            .product214{display:flex;align-items:center;justify-content:space-between;gap:10px;line-height:1.25;min-height:42px;font-size:15px;color:var(--ink);overflow-wrap:anywhere}
            .product214 strong{font-weight:610}.product214 small{font-size:12px;display:block;color:var(--soft);margin-top:2px}
            .product214 b{font-weight:650;white-space:nowrap;font-variant-numeric:tabular-nums;letter-spacing:-.25px}
            .group214{color:var(--soft);display:flex;gap:10px;align-items:center;font-size:12px;text-transform:uppercase;letter-spacing:1.1px;font-weight:650;margin:10px 1px 0}
            .group214:after{content:"";flex:1;height:1px;background:var(--edge)}
            @media(max-width:680px){body .st-key-goods214 div[class*=st-key-srow]{padding:1px 2px!important}.st-key-goods214 [data-testid=stHorizontalBlock]{gap:3px!important}.product214{font-size:14px}.product214 small{font-size:11px}}
            </style>""")
            with st.container(key="goods214"):
                for group in sections:
                    entries=[x for x in goods if x["aisle"]==group and not(focus and x["cart"])]
                    if not entries:continue
                    st.html(f'<div class="group214">{esc(group)} · {sum(bool(x["cart"]) for x in entries)}/{len(entries)}</div>')
                    for x in sorted(entries,key=lambda x:(x["cart"],x["name"])):
                        k=x["id"]
                        with st.container(key=("srowDone" if x["cart"] else "srowWait")+k):
                            a,b,c=st.columns([1,8,1],vertical_alignment="center")
                            if a.button("✓" if x["cart"] else "＋",key="pick"+k,type="primary" if x["cart"] else "secondary",width="stretch",help="Devolver à lista" if x["cart"] else "Conferir preço e pegar"):
                                if x["cart"]:remember("Voltar à lista",[dict(x,cart=False)])
                                else:s.shopedit=k
                            price=estimate(x)
                            desc=str(x["q"])+" un. · "+("No carrinho" if x["cart"] else "Estimativa" if price else "Informar preço")
                            if x["q"]>1 and price:desc+=" · "+money(round(price/x["q"]))+"/un."
                            b.html(f"""<div class="product214"><div><strong>{esc(x["name"])}</strong><small>{desc}</small></div><b style="color:{'var(--accent)' if x['cart'] else 'var(--ink)'}">{money(price) if price else '—'}</b></div>""")
                            if c.button("•••",key="edit"+k,width="stretch",help="Editar produto"):s.shopedit=k
                        if s.get("shopedit")==k:
                            if marketmode:
                                with st.form("quick"+k+str(serial)):
                                    qprice=cashinput("Preço por unidade · "+x["name"],round(price/x["q"]))
                                    if st.form_submit_button("Pegar · "+str(x["q"])+" un.",type="primary"):
                                        if qprice and qprice*x["q"]<=99999999:remember("Atualizar produto",[dict(x,v=qprice*x["q"],cart=True)])
                                        else:st.warning("Confira o preço da embalagem.")
                            with st.form("editprod"+k+str(serial)):
                                name=st.text_input("Nome do produto",x["name"],max_chars=100)
                                qty=st.number_input("Unidades",1,999,x["q"])
                                unit=cashinput("Preço por unidade (R$)",round(price/x["q"]))
                                st.caption("Para produtos por peso, use uma unidade e o valor total da embalagem.")
                                family=st.text_input("Produto para comparar",x.get("family",x["name"]),max_chars=80)
                                brand=st.text_input("Marca",x.get("brand",""),max_chars=60)
                                units=["un","kg","L"]
                                u=st.selectbox("Unidade de comparação",units,index=units.index(x.get("unit","un")))
                                size=st.number_input("Conteúdo por embalagem · 500 g = 0,5 kg",0.001,10000.,float(x.get("size",1)),format="%.3f")
                                pick=st.form_submit_button("Confirmar no carrinho",type="primary")
                                change=st.form_submit_button("Salvar na lista")
                                remove=st.form_submit_button("Remover produto")
                                if remove:remember("Remover produto",[dict(x,removed=True)])
                                if pick or change:
                                    if qty*unit>99999999 or not normshop(name) or byname.get(normshop(name),x)["id"]!=k or (pick and not unit):st.warning("Confira nome, duplicidade e preço.")
                                    else:remember("Atualizar produto",[dict(x,name=name.strip(),aisle=aisle(name),v=qty*unit,q=qty,cart=pick,family=family.strip() or name.strip(),brand=brand.strip(),size=size,unit=u)])
                            if st.button("Cancelar",key="cancel"+k):s.pop("shopedit",None);st.rerun()
            suggested=list(replen(book,set(byname)|{normshop(l["name"]) for l in get("lot") if l["q"] and (not l["expiry"] or day(l["expiry"])>=today)},today))
            if suggested:
                with st.expander(f"Reposição sugerida · {len(suggested)}"):
                    picked=st.multiselect("Consumo habitual sem estoque disponível",[n for n,g in suggested],default=[n for n,g in suggested],format_func=lambda n:n+" · a cada "+str(dict(suggested)[n])+" dias")
                    if st.button("Incluir na lista",disabled=not picked,key="replen214"):remember("Reposição em lote",[product(n) for n in picked])
            st.caption("Lista compartilhada entre os perfis da casa. Use Atualizar para conferir mudanças de outro dispositivo.")
        elif mode in ("Importar","Cupom"):
            slip=mode=="Cupom"
            st.markdown("**Conferir cupom fiscal**" if slip else "**Importar lista padrão da Alexa**")
            st.caption("Use até seis imagens nítidas. Confira o texto antes de continuar. As fotos não são gravadas no diário." if slip else "Faça capturas da lista no aplicativo Alexa ou cole um produto por linha. A importação é manual e não altera a Alexa.")
            key=mode+str(serial)
            uploads=st.file_uploader("Imagens JPG ou PNG",type=["png","jpg","jpeg"],accept_multiple_files=True,key="files"+key)
            if st.button("Ler imagens",disabled=not uploads):
                try:
                    with st.spinner("Lendo produtos…"):s["txt"+key]=readshop(uploads)
                except Exception:st.error("Confira os arquivos, os limites de 6 fotos e 12 MB por foto e a instalação do Tesseract. Você também pode colar o texto.")
            text=st.text_area("Texto para revisão",height=166,placeholder="Arroz 29,90\nLeite 12,00\nTOTAL 41,90" if slip else "2 leite\nArroz 5 kg\nCafé",key="txt"+key)
            if not slip and text.strip():
                try:parsed=listread(text)
                except ValueError:st.error("Confira quantidades, nomes e linhas muito longas.");st.stop()
                options={x["name"]:x for x in parsed if normshop(x["name"]) not in byname}
                st.caption("Repetições de nome são ignoradas. Mantenha a quantidade desejada em uma única linha. Confira se há itens já comprados ou textos da tela.")
                if len(parsed)>len(options):st.info("Já na lista · "+", ".join(x["name"] for x in parsed if x["name"] not in options))
                selected=st.multiselect("Produtos novos",list(options),default=list(options),format_func=lambda n:str(options[n]["q"])+" × "+n)
                if st.button("Importar selecionados",disabled=not selected,type="primary"):remember("Importação revisada da Alexa",[options[n] for n in selected])
            if slip and text.strip():
                items,detected=slipread(text)
                st.caption("Uma linha por produto, com o total da linha no final. Corrija descontos e remova dados fiscais. Cada produto deve aparecer uma única vez. Aplique quantidades inteiras ou use uma embalagem para itens por peso.")
                if not items:st.warning("Nenhum preço reconhecido. Exemplo · Arroz 29,90")
                else:
                    salt=hashlib.sha256(text.encode()).hexdigest()[:12]+key
                    with st.form("receipt"+salt):
                        options=["Novo produto"]+[x["name"] for x in goods]
                        changes=[];seen=set();invalid=False
                        for i,(n,v) in enumerate(items):
                            old=byname.get(normshop(n))
                            ref=str(i)+salt
                            target=st.selectbox("Vincular · "+n,options,index=options.index(old["name"]) if old else 0,key="ln"+ref)
                            name=n if target==options[0] else target
                            prev=byname.get(normshop(name))
                            q=st.number_input("Quantidade · "+name,1,999,prev["q"] if prev else 1,key="qty"+ref)
                            price=cashinput("Valor total · "+name,v,key="price"+ref)
                            if not price or not normshop(name) or normshop(name) in seen:invalid=True
                            seen.add(normshop(name))
                            changes.append(dict(prev or product(name),v=price,q=q,cart=True))
                        dueval=cashinput("Total final impresso no cupom",detected)
                        st.caption("Os itens conferidos substituem o carrinho. Os demais voltam à lista. A despesa só é registrada em Finalizar.")
                        if st.form_submit_button("Conferir e aplicar ao carrinho"):
                            vs=sum(x["v"] for x in changes)
                            if invalid or vs!=dueval:st.warning("Soma das linhas · "+money(vs)+". Confira total, duplicidades e preços.")
                            else:remember("Cupom revisado",changes+[dict(x,cart=False) for x in cart if normshop(x["name"]) not in seen])
        elif mode=="Finalizar":
            if not cart:st.info("O carrinho está vazio. Confirme os produtos na lista ou importe um cupom.")
            else:
                box("".join(line(x["name"],money(x["v"]),str(x["q"])+" un.") for x in cart)+line("Total",money(total)))
                store=st.text_input("Estabelecimento","Supermercado",max_chars=80)
                when=st.date_input("Data da compra",today,max_value=today)
                usedids={x["txid"] for x in orders}
                matches=[x for x in t if x["typ"]=="Despesa" and x["v"]==total and (x.get("purchase") or x["date"])==str(when)]
                available=[x for x in matches if x["id"] not in usedids]
                if matches:st.warning("Já há despesa com esse valor e data. Confira o extrato antes de prosseguir.")
                link=st.selectbox("Registro financeiro",[x["id"] for x in available]+[""],format_func=lambda i:"Vincular · "+state[i]["name"]+" · "+state[i]["cat"]+" · "+i[:6] if i else "Criar despesa em "+category)
                if link:st.caption("A categoria e a conta originais serão mantidas. O limite considera apenas a categoria "+category+".")
                else:
                    owner="Ambos"
                    source=st.selectbox("Pagamento",[x["id"] for x in banks+cards],format_func=lambda k:("Cartão · " if state[k]["kind"]=="card" else "Conta · ")+state[k]["name"])
                if waiting:st.caption(f"{len(waiting)} produto(s) permanecerão na lista.")
                if st.checkbox("Conferi o total e o extrato e quero finalizar esta compra",key="approve"+head+str(link)+str(when)):
                    if st.button("Confirmar compra · "+money(total),type="primary",width="stretch"):
                        changes=[]
                        if not link:
                            cc=state[source] if state[source]["kind"]=="card" else None
                            changes=splitbuy(store.strip() or "Mercado",total,when,1,cc,bank="cash" if cc else source,owner=owner,cat=category)
                            link=changes[0]["id"]
                        changes.extend(item("lot",x["name"],q=x["q"],expiry="") for x in cart)
                        changes.append(item("shoporder",store.strip() or "Mercado",total,date=str(when),lines=cart,txid=link))
                        remember("Compra finalizada",changes+[dict(x,removed=True) for x in cart])
        else:
            with st.expander("Limite mensal e categoria",expanded=not cap):
                st.caption("Limite de acompanhamento separado do orçamento geral. Conta as despesas dessa categoria pela data de compra, inclusive no crédito.")
                with st.form("limitshop"):
                    cat=st.text_input("Categoria exata no extrato",category,max_chars=60)
                    limit=cashinput("Limite mensal · zero desativa",cap)
                    if st.form_submit_button("Salvar limite") and cat.strip():remember("Limite de compras",[dict(home,shopcap=limit,shopcat=cat.strip())])
            st.markdown("**A mesma lista em outras lojas**")
            comparisons=compare214(orders,goods)
            if comparisons:
                box("".join(line(n,money(cost),f"{hits}/{len(goods)} produtos · preço mais antigo de {br(d)}"+(" · parcial" if hits<len(goods) else "")) for hits,cost,n,d in comparisons))
                st.caption("Apenas totais de listas completas são comparáveis. Último preço pago por nome e unidade, sem consulta externa.")
            else:st.caption("Inclua itens com histórico de compras para comparar a cesta.")
            raises,months214=shopping214(orders,today)
            if raises:st.warning("Aumentos acima de 10% desde a compra anterior · "+", ".join(f"{n} +{pct:.0f}%" for n,pct in raises))
            if months214:
                st.markdown("**Economia estimada por mês**")
                box("".join(line(monthlabel(m),money(v),"Diferença frente ao preço anterior · negativo indica aumento") for m,v in sorted(months214.items(),reverse=True)[:12]))
            st.markdown("**Comparar preços**")
            nbase,idx=basket213(orders,cur)
            st.caption(f"Variação média da cesta · {idx:+.1f}% · {nbase} combinações de produto, marca e unidade nos dois meses. Pesos iguais." if nbase else "A variação da cesta exige compras comparáveis neste mês e no anterior.")
            options=sorted({(normshop(x.get("family") or x["name"]),x.get("unit","un")) for r in orders for x in r["lines"]})
            if options:
                family,u=st.selectbox("Produto e unidade",options,format_func=lambda a:a[0].title()+" · "+a[1])
                latest={}
                for r in sorted(orders,key=lambda x:x["date"]):
                    for x in r["lines"]:
                        if (normshop(x.get("family") or x["name"]),x.get("unit","un"))==(family,u):
                            latest[r["name"],x.get("brand") or "Sem marca"]=(unit213(x),r["date"])
                box("".join(line(store+" · "+brand,money(round(v))+"/"+u,br(d)+(" · menor preço registrado" if i==0 else "")) for i,((store,brand),(v,d)) in enumerate(sorted(latest.items(),key=lambda a:a[1][0]))))
                st.caption("Última compra em cada loja e marca. Preços históricos, sem consulta de ofertas atuais.")
            st.markdown("**Histórico de preços por unidade**")
            st.caption("Compare produtos de mesma marca e tamanho usando sempre o mesmo nome. Após três datas de compra, a lista sugere reposição pelo intervalo mediano.")
            for key,h in sorted(book.items()):
                d,v,n=h[-1]
                box(line(n,money(v),br(d)+(" · anterior "+money(h[-2][1])+f" · {(v/h[-2][1]-1)*100:+.1f}%" if len(h)>1 and h[-2][1] else "")))
            if not orders:st.info("As compras finalizadas aparecerão aqui.")
            for r in sorted(orders,key=lambda a:a["date"],reverse=True):
                with st.expander(br(r["date"])+" · "+r["name"]+" · "+money(r["v"])):
                    linked=state.get(r["txid"],{})
                    if linked.get("deleted") or linked.get("v")!=r["v"]:st.warning("Lançamento alterado ou excluído. Este histórico preserva a compra original.")
                    for x in r["lines"]:st.write(str(x["q"])+" × "+x["name"]+" · "+money(x["v"]))

    elif page == "Contas":
        st.subheader("Contas da casa")
        m = month("mb")
        with st.expander("Calendário de caixa · mês atual e próximos dois meses"):
            st.dataframe(forecast(3), hide_index=True, width="stretch")
        for b, d, done in sorted(bills(m), key=lambda a: a[1]):
            key = b["id"] + m
            with st.expander(
                ("Pago" if done else "Vencida" if d < today else br(d)[:5])
                + "  ·  "
                + b["name"]
                + "   /   "
                + money(b["v"])
            ):
                st.caption(b["cat"] + " · " + b["owner"])
                if done:
                    linked = next((x for x in t if x.get("bill") == key), None)
                    if linked and st.button("Reabrir e estornar", key="undo" + key):
                        save("Reabrir conta", [dict(linked, deleted=True)])
                    if not linked:
                        st.caption(
                            "Pagamento anterior à importação. Revise o extrato original."
                        )
                else:
                    bank = choose("Debitar de", banks, "bank" + key)
                    v = val("Valor pago · " + b["name"] + " " + key[:4], b["v"])
                    if st.button("Marcar como paga", key="pay" + key) and v:
                        save(
                            "Conta paga",
                            [
                                tx(
                                    b["name"],
                                    v,
                                    today,
                                    owner=b["owner"],
                                    cat=b["cat"],
                                    bill=key,
                                    bank=bank,
                                )
                            ],
                        )
        with st.expander("Criar ou ajustar conta fixa"):
            existing = opts(get("bill"))
            existing = {"": "Nova conta", **existing}
            i = st.selectbox("Cadastro", list(existing), format_func=existing.get)
            b = state.get(i, {})
            with st.form("bill" + i + str(serial)):
                n = st.text_input("Nome da conta", b.get("name", ""))
                v = val("Valor previsto", b.get("v", 0))
                k = st.number_input("Dia de vencimento", 1, 31, b.get("k", 5))
                cat = st.text_input("Categoria", b.get("cat", "Casa"))
                o = "Ambos"
                if st.form_submit_button("Salvar conta") and n.strip() and v:
                    z = item("bill", n, v, o, k=k, cat=cat, from_month=m)
                    if i:
                        z = {**b, **z, "id": i, "from_month": b.get("from_month", "")}
                    save("Conta fixa", [z])
            if i and st.button("Encerrar recorrência a partir do mês selecionado"):
                save(
                    "Fim da recorrência", [dict(b, until=ym(shift(day(m + "-01"), -1)))]
                )
        st.caption(
            "Pague faturas em Mais → Cartões. Encerre as contas fixas que representam a mesma fatura para evitar duplicidade."
        )
    elif page == "Lançar":
        st.subheader("Novo lançamento")
        importing=s.get("import217",False)
        if st.button("Importar gastos do cartão · print ou PDF",key="credit215"):
            s["tools213"]="Importar cartão";move("Mais")
        if not importing:
            with st.expander("Frase, voz ou comprovante"):
                voice = st.components.v2.component(
                    "nrvoice",
                    html='<button style="border:0;border-radius:12px;padding:12px;color:white;background:#116957">Ditar em português</button><small></small>',
                    js="""
    export default function({parentElement:p,setTriggerValue:fire}){
    let b=p.querySelector('button'),s=p.querySelector('small');b.onclick=()=>{let R=window.SpeechRecognition||window.webkitSpeechRecognition;if(!R){s.textContent=' Use o ditado do teclado.';return}let r=new R();r.lang='pt-BR';r.onresult=e=>fire('phrase',e.results[0][0].transcript);r.onerror=()=>s.textContent=' Use o ditado do teclado.';r.start()}}
    """,
                )
                st.caption(
                    "O ditado pode usar o serviço de voz do navegador. Se indisponível, use o microfone do teclado."
                )
                resp = voice(key="voice", on_phrase_change=lambda: None)
                if resp.phrase:
                    s.phrase = resp.phrase
                phrase = st.text_input(
                    "Exemplo · Mercado 245,90 no Nubank em 3x", key="phrase"
                )
                photo = st.file_uploader(
                    "Imagem de comprovante", type=["jpg", "jpeg", "png"]
                )
                if st.button("Preencher para revisão"):
                    try:
                        d = today
                        if photo:
                            import pytesseract
    
                            im = Image.open(photo)
                            im.thumbnail((2200, 2200))
                            text = pytesseract.image_to_string(
                                im,
                                lang=(
                                    "por" if "por" in pytesseract.get_languages() else "eng"
                                ),
                                timeout=18,
                            )
                            values = re.findall(r"R\$\s*([\d.]+,\d{2})", text)
                            v = max(cents(x) for x in values)
                            n = "Comprovante Pix"
                            q = 1
                            dt = re.search(r"\d{2}/\d{2}/20\d{2}", text)
                            if dt:
                                d = day(dt[0])
                            method = "Pix"
                        else:
                            a = re.search(
                                r"\d+\.\d{2}(?!\d)|\d+(?:\.\d{3})*(?:,\d{1,2})?", phrase
                            )
                            v = cents(a[0])
                            n = phrase[: a.start()].replace("R$", "").strip()
                            q = int(
                                (
                                    re.search(r"(\d+)\s*(?:x|parcelas)", phrase, re.I)
                                    or [None, 1]
                                )[1]
                            )
                            method = next(
                                (
                                    c["id"]
                                    for c in cards
                                    if c.get("cut")
                                    and c["name"].casefold() in phrase.casefold()
                                ),
                                "Pix",
                            )
                        s.draft = (n, v, d, min(60, max(1, q)), method)
                        s.serial = serial + 1
                        st.rerun()
                    except Exception:
                        st.warning(
                            "Não consegui ler. Confira a imagem ou preencha manualmente."
                        )
            n0, v0, d0, q0, p0 = s.get("draft", ("", 0, today, 1, "Pix"))
            n = st.text_input("Descrição", n0, key=f"name{serial}")
            typ = st.selectbox("Movimento", ["Despesa", "Receita"] + (["Transferência"] if len(banks)>1 else []))
            methods = {
                "Pix": "Pix",
                "Débito": "Débito",
                "Dinheiro": "Dinheiro",
                "Boleto": "Boleto",
            }
            if typ == "Despesa":
                methods.update(opts([c for c in cards if c.get("cut")]))
            method = st.selectbox(
                "Forma de pagamento",
                list(methods),
                format_func=methods.get,
                index=list(methods).index(p0) if p0 in methods else 0,
                key="method" + str(serial),
            )
            card = state.get(method)
            bank = choose("Conta de origem ou destino", banks) if not card else ""
            dest = (
                choose("Transferir para", banks, "dest") if typ == "Transferência" else ""
            )
            with st.form("add" + str(serial) + typ):
                l, r = st.columns(2)
                with l:
                    v = val("Valor total (R$)", v0)
                    d = st.date_input("Data", d0)
                with r:
                    o = "Ambos"
                    cat = st.text_input(
                        "Categoria",
                        suggest217(n) if typ=="Despesa" else "Outros",
                        key="cat" + str(serial) + merchant215(n),
                    )
                q = st.number_input("Parcelas", 1, 60, q0) if typ == "Despesa" else 1
                payer = "Ambos"
                ignore = st.checkbox("Permitir repetição de lançamento semelhante")
                if st.form_submit_button("Confirmar lançamento", type="primary"):
                    if not n.strip() or v < q or (dest and dest == bank):
                        st.warning("Confira descrição, valor e contas.")
                    else:
                        data = splitbuy(
                            n,
                            v,
                            d,
                            q,
                            card,
                            typ=typ,
                            owner=o,
                            cat=cat,
                            bank=bank,
                            to=dest,
                            payer=payer,
                            method=methods[method],
                        )
                        if not ignore and any(
                            x["name"].casefold() == data[0]["name"].casefold()
                            and x["date"] == data[0]["date"]
                            and x["v"] == data[0]["v"]
                            for x in t
                        ):
                            st.warning(
                                "Possível duplicidade. Confira o extrato antes de permitir a repetição."
                            )
                        else:
                            save("Lançamento", [*data])
        if importing and st.button("Voltar ao lançamento manual"):
            s.pop("import217",None);st.rerun()
        with st.expander("Importar OFX, CSV ou Excel",expanded=bool(s.get("import217"))):
            f = st.file_uploader(
                "Extrato · colunas Data, Descrição e Valor, com despesas negativas",
                type=["csv", "xlsx", "ofx"],
                key="upload" + str(serial),
            )
            target = choose("Conta do extrato", banks, "importbank")
            if f:
                try:
                    imported = parsefile(f)
                    if not imported or len(imported) > 2000:
                        raise ValueError()
                except Exception:
                    st.warning("Confira o formato e use até 2.000 linhas por arquivo.")
                    st.stop()
                seen = {(x["date"], sign(x)) for x in t}
                table = []
                for d, n, v in imported:
                    reason=special215(n)
                    dup = (str(d), v) in seen
                    seen.add((str(d), v))
                    table.append(
                        dict(
                            Incluir=not dup and not reason and d > day(home["start"]),
                            Data=str(d),
                            Descrição=n,
                            Valor=money(v),
                            Categoria=suggest217(n),
                            Revisar=reason or (
                                "Possível repetição"
                                if dup
                                else "Saldo inicial" if d <= day(home["start"]) else ""
                            ),
                        )
                    )
                st.caption(
                    "Desmarque transferências e pagamentos de faturas. Datas anteriores ou iguais ao saldo inicial ficam desmarcadas."
                )
                edits = st.data_editor(
                    pd.DataFrame(table),
                    disabled=["Data", "Descrição", "Valor", "Revisar"],
                    hide_index=True,
                )
                if st.button("Importar selecionados"):
                    save(
                        "Importação",
                        [
                            tx(
                                n,
                                abs(v),
                                d,
                                "Receita" if v > 0 else "Despesa",
                                cat=str(edits.iloc[i]["Categoria"]),
                                bank=target,
                                old=d <= day(home["start"]),
                            )
                            for i, (d, n, v) in enumerate(imported)
                            if edits.iloc[i]["Incluir"]
                        ],
                    )
    elif page == "Extrato":
        st.subheader("Movimentações")
        m = month("me")
        o="Todos"
        term=st.text_input("Descrição ou categoria")
        source217=st.selectbox("Origem",["Todas","Conta","Compras no cartão","Pagamentos de fatura"])
        def origin217(x):
            if x.get("pay") or x["typ"]=="Fatura":return "Pagamentos de fatura"
            if x.get("card"):return "Compras no cartão"
            return "Conta"
        st.caption("Compras no cartão entram no mês da fatura. O pagamento movimenta o caixa sem repetir a despesa.")
        data = sorted(
            [
                x
                for x in t
                if ym(x["date"]) == m
                and (source217=="Todas" or source217==origin217(x))
                and (o == "Todos" or person(x) == o)
                and term.casefold() in (x["name"] + " " + x["cat"]).casefold()
            ],
            key=lambda x: x["date"],
            reverse=True,
        )
        st.caption(
            f"{len(data)} movimentos · Receitas "
            + money(sum(x["v"] for x in data if x["typ"] == "Receita"))
            + " · Despesas "
            + money(sum(x["v"] for x in data if x["typ"] == "Despesa"))
        )
        if st.checkbox("Somente faturas antigas para revisão"):
            data = [x for x in data if x.get("review")]
        if data:
            with st.expander("Comprovante, edição e estorno"):
                i = st.selectbox(
                    "Movimento",
                    [x["id"] for x in data],
                    format_func=lambda k: br(state[k]["date"])
                    + " · "
                    + state[k]["name"]
                    + " · "
                    + money(state[k]["v"])
                    + " · "
                    + k[:5],
                )
                x = state[i]
                st.write(x["typ"], x.get("method", ""), x.get("source", ""))
                st.download_button(
                    "Baixar comprovante PDF",
                    reports(m, [x], [], {"Valor": x["v"] / 100})[0],
                    f"Comprovante_{i[:6]}.pdf",
                )
                if x.get("review"):
                    st.warning(
                        "Possível pagamento de fatura já incluído nas despesas. Verifique antes de reclassificar."
                    )
                if x["typ"] in ("Receita", "Despesa") and not x.get("bill"):
                    with st.form("edit" + i):
                        n = st.text_input("Descrição", x["name"])
                        v = val("Valor da parcela ou lançamento", x["v"])
                        cat = st.text_input("Categoria", x["cat"])
                        d = st.date_input(
                            "Data de referência",
                            day(x["date"]),
                            disabled=bool(x.get("card")),
                        )
                        resp=paidby="Ambos"
                        omit = x.get("old") and st.checkbox(
                            "Pagamento histórico já contabilizado nas compras"
                        )
                        if st.form_submit_button("Atualizar") and v and n.strip():
                            save(
                                "Edição",
                                [
                                    dict(
                                        x,
                                        name=n,
                                        v=v,
                                        cat=cat,
                                        date=str(d),
                                        owner=resp,
                                        payer=paidby,
                                        review=False,
                                        typ="Fatura antiga" if omit else x["typ"],
                                    )
                                ],
                            )
                    if (
                        not x.get("card")
                        and x.get("old")
                        and day(x["date"]) > day(home["start"])
                        and x["typ"] == "Despesa"
                    ):
                        usable = [c for c in cards if c.get("cut")]
                        if usable:
                            cc = choose(
                                "Vincular parcela futura ao cartão", usable, "link" + i
                            )
                            due_date = st.date_input(
                                "Vencimento confirmado da parcela",
                                day(x["date"]),
                                key="venc" + i,
                            )
                            st.caption(
                                "Exclua esta parcela do saldo inicial da fatura antes de vincular."
                            )
                            if st.button("Vincular à fatura", key="vinc" + i):
                                save(
                                    "Vínculo",
                                    [
                                        dict(
                                            x,
                                            card=cc,
                                            date=str(due_date),
                                            method=state[cc]["name"],
                                        )
                                    ],
                                )
                    if st.button("Repetir hoje") and not x.get("card"):
                        save(
                            "Repetição",
                            [
                                tx(
                                    x["name"],
                                    x["v"],
                                    today,
                                    x["typ"],
                                    x["owner"],
                                    x["cat"],
                                    bank=x.get("bank") or "cash",
                                )
                            ],
                        )
                if st.checkbox(
                    "Confirmo o estorno deste movimento", key="confirm" + i
                ) and st.button("Enviar à lixeira"):
                    save("Estorno", [dict(x, deleted=True)])
        display(data[:100])
        if len(data) > 100:
            st.caption("100 movimentos recentes. O relatório exporta o mês completo.")
    else:
        pages = [
            "Cartões",
            "Orçamento",
            "Agenda da casa",
            "Conferir saldo",
            "Importar cartão",
            "Notificações",
            "Planejamento anual",
            "Saúde financeira",
            "Diagnóstico",
            "Patrimônio",
            "Metas",
            "Inteligência",
            "Simulador",
            "Relatórios",
            "Backup e histórico",
        ]
        p = st.selectbox("Mais ferramentas", pages,key="tools213")
        st.subheader(p)
        if p=="Importar cartão":
            card_import215()
        elif p=="Conferir saldo":
            st.caption("Informe o saldo disponível da conta conjunta, sem incluir o limite. A conferência não altera seu saldo.")
            valbank=st.number_input("Saldo no aplicativo do banco",value=None,step=1.,format="%.2f")
            if valbank is not None:
                gap=cents(valbank)-cash
                box(line("Portal",money(cash))+line("Banco",money(cents(valbank)))+line("Banco menos portal",money(gap)))
                suggestions=reconcile215(t,gap,today)
                if gap:
                    st.warning("Confira o extrato antes de registrar um movimento faltante. Correspondências de valor são pistas.")
                    if st.button("Abrir extrato"):move("Extrato")
                else:st.success("Os saldos coincidem.")
                for a in suggestions:st.caption(a)
                if st.button("Registrar conferência"):
                    save("Conferência de saldo",[item("check215","Saldo",cents(valbank),gap=gap,at=now().isoformat(),recorded=cash)])
            for x in list(reversed(checks215))[:6]:st.text(x["at"][:16].replace("T"," ")+" · diferença "+money(x["gap"]))
        elif p=="Planejamento anual":
            st.caption("Planejamento separado do caixa. Os valores já reservados são informativos. Nenhum pagamento ou desconto é feito automaticamente.")
            for x in annuals:
                box(line(x["name"],money(annual215(x,today))+" / mês","Até "+br(x["deadline"])+" · "+money(x["funded"])+" de "+money(x["v"]))+bar(x["funded"],x["v"]))
            st.metric("Reserva mensal sugerida",money(sum(annual215(x,today) for x in annuals)))
            selected=st.selectbox("Plano",[""]+[x["id"] for x in annuals],format_func=lambda k:state[k]["name"] if k else "Novo plano")
            z=state.get(selected,{})
            with st.form("annual"+selected+str(serial)):
                name=st.text_input("Despesa anual",z.get("name",""))
                total=val("Valor previsto",z.get("v",0))
                held=val("Já reservado",z.get("funded",0))
                deadline=st.date_input("Pagar até",day(z["deadline"]) if z else shift(today,11))
                if st.form_submit_button("Salvar plano"):
                    if name.strip() and total>0 and held<=total:save("Plano anual",[dict(item("annual",name,total,deadline=str(deadline),funded=held),id=selected or uid())])
                    else:st.warning("Revise o nome e os valores.")
            if selected and st.button("Arquivar plano"):save("Arquivar plano",[dict(z,removed=True)])
        elif p=="Saúde financeira":
            st.caption("Indicador doméstico de 0 a 100. Os seis critérios têm pesos iguais. Não é uma avaliação de crédito.")
            st.metric("Pontuação estimada",str(score215)+" / 100" if score215!=None else "Sem dados")
            for label,ratio,desc in factors215:box(line(label,"Sem base" if ratio is None else f"{ratio:.0%}",desc))
            with st.form("targets"):
                r1=st.slider("Comprometimento máximo da renda (%)",10,100,params[0])
                r2=st.slider("Reserva de emergência desejada em meses",1,12,params[1])
                r3=st.slider("Utilização máxima dos cartões (%)",5,100,params[2])
                reserve215=val("Reserva de emergência disponível",home.get("em215",0))
                if st.form_submit_button("Atualizar parâmetros"):save("Indicador da casa",[dict(home,score215=[r1,r2,r3],em215=reserve215)])
            st.caption("Cada critério mede a fração do alvo atingida, limitada a 100%. Para limites máximos, usamos alvo dividido pelo uso. Critérios sem base ficam fora da média. Reserva informada aqui não movimenta dinheiro.")
        elif p=="Diagnóstico":
            st.caption("Posição desta sessão. Não exibe chaves ou credenciais.")
            box(line("Diário",str(len(events))+" operações","Conferência de integridade concluída")+line("Leitura",datetime.fromtimestamp(s.sync,TZ).strftime("%H:%M:%S"),"Demonstração" if demo else "Google Sheets")+line("Gravações pendentes",str(int("pending" in s)))+line("Cópia diária","Conferida" if s.get("backup")==str(today) else "Sem confirmação")+line("Conflitos registrados",str(sum(not e["ok"] for e in events))))
            if not demo and st.button("Consultar permissão de edição"):
                try:
                    response=client.http_client.request("get","https://www.googleapis.com/drive/v3/files/"+book.id,params={"fields":"capabilities(canEdit)","supportsAllDrives":"true"})
                    allowed=response.json()["capabilities"]["canEdit"]
                    if allowed:st.success("O Google confirmou edição do arquivo pela conta de serviço. Abas protegidas podem ter regras próprias.")
                    else:st.warning("A conta de serviço está sem permissão para editar o arquivo.")
                except Exception:st.warning("Sem confirmação do Drive. Confira o compartilhamento com a conta de serviço.")
            st.caption("A existência de uma leitura não comprova permissão de edição. A verificação abaixo consulta a cópia sem criar lançamentos.")
            if st.button("Verificar diário e backup"):
                try:
                    latest=ws.get_all_values()
                    replay(latest)
                    if latest!=rows:st.warning("Base atualizada por outro dispositivo. Sincronize.")
                    else:st.success("Diário conferido.")
                    if demo:st.info("Demonstração sem planilha real.")
                    else:
                        if external:
                            opts215=[a for a in client.open_by_key(external).worksheets() if a.title.startswith("NR_"+today.strftime("%Y%m%d")+"_")]
                            backup215=opts215[-1].get_all_values()
                        else:
                            copies215=archived(book.worksheet("Backup_Diario").get_all_values())
                            backup215=recover(next(v for k,v in reversed(list(copies215.items())) if k.startswith("Dia_"+str(today)+"_")))
                        replay(backup215)
                        if not backup215 or latest[:len(backup215)]!=backup215:raise ValueError()
                        st.success("Cópia de hoje íntegra até a operação "+str(len(replay(backup215)[1]))+".")
                except Exception:st.warning("Não foi possível validar a leitura ou a cópia de hoje. Consulte Backup e histórico.")
            if st.button("Testar gravação com cópia manual",disabled=demo):
                if snapshot("Manual_"+head[:10]):st.success("Cópia conferida no destino. Isso não testa a edição de abas protegidas.")
                else:st.error("Não foi possível confirmar a cópia. Confira as permissões.")
        elif p=="Notificações":
            if not notifications:st.success("Nenhum aviso ativo.")
            for priority,n,desc in notifications:box(line(n,priority,desc))
        elif p=="Cartões":
            for c in cards:
                cid = c["id"]
                cycles = sorted((k, v) for (i, k), v in inv.items() if i == cid and v)
                used = sum(v for k, v in cycles)
                color = c.get("color", "#173a5a")
                if not re.fullmatch("#[a-fA-F0-9]{6}", color):
                    color = "#173a5a"
                st.html(
                    f"""<div class="nrhero" style="background:linear-gradient(125deg,#0c233a,{color})"><div class="nrpair"><b>{esc(c['name'])}</b><span>{esc(c.get('brand',''))} •••• {esc(c.get('last',''))}</span></div><div class="nrsmall">Limite livre · {esc(c['owner'])}</div><div class="nrnum">{money(c['v']-used)}</div>{bar(used,c['v'])}<div class="nrpair"><span>Comprometido {money(used)}</span><span>Limite {money(c['v'])}</span></div></div>"""
                )
                next217=next(((k,v) for k,v in cycles if day(k)>=today and v>0),None)
                if next217:
                    k,v=next217
                    installments=sum(x["v"] for x in t if x.get("card")==cid and x["date"]==k and re.search(r"\(\d+/\d+\)$",x["name"]))
                    st.caption("Próxima fatura estimada · "+br(k)+" · "+money(v)+" em aberto. Parcelas identificadas antes dos pagamentos · "+money(installments)+". Considera só compras registradas e saldo inicial.")
                with st.expander("Limite e compromissos · 12 meses",key="credit214"+cid):
                    free=c["v"]-used
                    st.caption("Liberação estimada após pagamento integral. A confirmação depende da operadora.")
                    monthly=[]
                    for j in range(12):
                        m214=ym(shift(today,j))
                        part=sum(v for k,v in cycles if ym(k)==m214 or (not j and ym(k)<cur))
                        free+=part
                        income=sum(x["v"] for x in t if x["typ"]=="Receita" and ym(x["date"])==m214)
                        monthly.append({"Mês":monthlabel(m214),"Faturas":money(part),"Limite após pagar":money(free),"Renda comprometida":f"{part/income:.1%}" if income else "Sem renda prevista"})
                    st.dataframe(monthly,hide_index=True,width="stretch")
                    for x in t:
                        seq=re.search(r"\((\d+)/(\d+)\)$",x["name"])
                        if seq and seq[1]==seq[2] and x.get("card")==cid and today<=day(x["date"])<=today+timedelta(days=90):st.caption("Última parcela · "+x["name"]+" · "+br(x["date"]))
                if c.get("cut"):
                    closing214=shift(today,0,c["cut"])
                    best=shift(today,int(today>closing214),c["cut"])
                    st.caption(
                        f'Fecha dia {c["cut"]} · vence dia {c["due"]} · melhor data estimada para comprar em {br(best)}. Confirme a data com o banco.'
                    )
                else:
                    st.warning(
                        "Informe o fechamento, o vencimento e a primeira fatura no cadastro abaixo."
                    )
                with st.expander("Faturas e pagamentos · " + c["name"]):
                    if not cycles:
                        st.caption("Sem faturas pendentes.")
                    for k, v in cycles:
                        d = day(k)
                        cut = shift(
                            d, -int(c.get("due", 1) <= c.get("cut", 1)), c.get("cut", 1)
                        )
                        label = (
                            "Vencida"
                            if d < today
                            else "Fechada" if today >= cut else "Aberta"
                        )
                        st.write(br(k), label, money(v))
                        if v > 0 and c.get("cut"):
                            a = choose("Conta para pagamento", banks, cid + k)
                            amt = cents(
                                st.number_input(
                                    "Pagar (R$)",
                                    0.0,
                                    v / 100,
                                    v / 100,
                                    key="amt" + cid + k,
                                )
                            )
                            if st.button("Pagar fatura", key="pay" + cid + k) and amt:
                                save(
                                    "Pagamento de fatura",
                                    [
                                        tx(
                                            "Fatura · " + c["name"],
                                            amt,
                                            today,
                                            "Fatura",
                                            c["owner"],
                                            "Cartões",
                                            bank=a,
                                            pay=cid,
                                            cycle=k,
                                        )
                                    ],
                                )
                        elif v < 0:
                            st.warning(
                                "Crédito ou pagamento excedente. Confira os estornos."
                            )
                    display(
                        [x for x in t if x.get("pay") == cid or x.get("card") == cid][
                            :30
                        ]
                    )
            choices = {"": "Novo cartão", **opts(cards)}
            i = st.selectbox(
                "Configurar cartão", list(choices), format_func=choices.get
            )
            c = state.get(i, {})
            with st.form("card" + i + str(serial)):
                n = st.text_input("Banco ou apelido", c.get("name", ""))
                o = st.selectbox(
                    "Titular", owners, index=owners.index(c.get("owner", "Ambos"))
                )
                last = st.text_input(
                    "Somente os quatro finais", c.get("last", ""), max_chars=4
                )
                brand = st.text_input("Bandeira", c.get("brand", ""))
                color = st.color_picker("Cor", c.get("color", "#174e61"))
                v = val("Limite", c.get("v", 0))
                initial = val(
                    "Saldo inicial não registrado em compras", c.get("initial", 0)
                )
                cut = st.number_input("Fechamento", 1, 31, c.get("cut", 15))
                du = st.number_input("Vencimento", 1, 31, c.get("due", 25))
                first = st.date_input(
                    "Vencimento do saldo inicial",
                    day(c.get("first", str(shift(today, 0, du)))),
                )
                st.caption(
                    "As parcelas antigas já no extrato continuam independentes. Não inclua esses valores novamente. "
                    + str(c.get("obs", ""))
                )
                if st.form_submit_button("Salvar cartão") and n.strip() and v:
                    z = item(
                        "card",
                        n,
                        v,
                        o,
                        cut=cut,
                        due=du,
                        last=last,
                        brand=brand,
                        color=color,
                        initial=initial,
                        first=str(first),
                    )
                    if i:
                        z = {**c, **z, "id": i}
                    save("Cadastro de cartão", [z])
        elif p == "Orçamento":
            for b in get("budget"):
                total = sum(
                    x["v"]
                    for x in t
                    if x["typ"] == "Despesa"
                    and ym(x["date"]) == cur
                    and x["cat"] == b["name"]
                    and b["owner"] in ("Ambos", x["owner"])
                )
                box(
                    line(b["name"], money(total) + " / " + money(b["v"]), b["owner"])
                    + bar(total, b["v"])
                )
            options = {"": "Novo orçamento", **opts(get("budget"))}
            i = st.selectbox(
                "Categoria do orçamento", list(options), format_func=options.get
            )
            z = state.get(i, {})
            with st.form("budget" + i):
                n = st.text_input("Categoria", z.get("name", ""))
                o = "Ambos"
                v = val("Teto mensal", z.get("v", 0))
                res = val("Reserva mensal da casa", home["reserve"])
                if st.form_submit_button("Salvar orçamento"):
                    data = [dict(home, reserve=res)]
                    if n.strip():
                        data.append(dict(item("budget", n, v, o), id=i or uid()))
                    save("Orçamento", data)
        elif p=="Agenda da casa":
            st.caption("Compromissos de ambos os perfis. Valores vencidos em aberto entram na projeção de hoje.")
            if not future213:st.info("Sem compromissos cadastrados nos próximos 90 dias.")
            options214=[ym(shift(today,i)) for i in range(12)]
            month214=st.selectbox("Mês da agenda",options214,format_func=monthlabel)
            start214=day(month214+"-01")
            end214=shift(start214,0,31)
            marks=calendar214(start214,cards,t,cal)
            colors={"Entrada":"#11a27b","Vencimento":"#dc6060","Fechamento":"#4080c9","Parcela":"#d99519","Meta":"#9670d5"}
            st.html('<div style="display:flex;flex-wrap:wrap;gap:12px;font-size:13px">'+"".join(f'<span><b style="color:{v}">●</b> {k}</span>' for k,v in colors.items())+'</div>')
            grid="".join(f'<b>{d}</b>' for d in "Seg Ter Qua Qui Sex Sáb Dom".split())
            grid+="<span></span>"*start214.weekday()
            for i in range(1,end214.day+1):
                d=start214.replace(day=i)
                dots="".join(f'<span style="color:{colors[k]}">●</span>' for k in dict.fromkeys(r[0] for r in marks[d]))
                edge="var(--accent)" if d==today else "var(--edge)"
                grid+=f'<div style="border:1px solid {edge};border-radius:10px;padding:5px 0;background:var(--paper)">{i}<div style="font-size:10px;min-height:14px">{dots}</div></div>'
            st.html('<div style="display:grid;grid-template-columns:repeat(7,1fr);text-align:center;gap:4px;font-size:14px">'+grid+'</div>')
            chosen=st.selectbox("Consultar dia",list(range(1,end214.day+1)),index=today.day-1 if month214==cur else 0,key="when214"+month214,format_func=lambda i:br(start214.replace(day=i)))
            picked=start214.replace(day=chosen)
            if picked>=today:st.metric("Caixa previsto ao fim do dia",money(cash+sum(v for d,n,v in cal(picked))))
            if marks[picked]:box("".join(line(n,money(v) if v is not None else "—",kind) for kind,n,v in marks[picked]))
            else:st.caption("Nenhum compromisso marcado para o dia.")
            st.caption("Parcelas e aportes são detalhes. O caixa usa cada fluxo uma vez. Pagamentos em atraso entram na data de hoje. O calendário mostra o que está em aberto, mais fechamentos, parcelas e aportes.")
            st.caption("Fluxos nos próximos 90 dias")
            if future213:st.dataframe([dict(Data=br(d),Compromisso=n,Valor=money(v),Saldo_no_dia=money(series[(d-today).days])) for d,n,v in future213],hide_index=True,width="stretch")
            st.markdown("**Atividade por perfil**")
            st.caption("Mostra quem registrou cada operação. Todas as despesas pertencem à casa.")
            who=st.selectbox("Filtrar registros",["Todos"]+list(users))
            st.dataframe([dict(Quando=e["when"][:16].replace("T"," "),Perfil=e["user"],Operação=e["action"]) for e in reversed(events) if e["ok"] and who in ("Todos",e["user"])][:80],hide_index=True,width="stretch")
        elif p == "Patrimônio":
            assets = get("asset")
            total = wealth_now(state, bal, inv)
            box(
                line("Patrimônio líquido", money(total), "Inclui saldos das metas")
                + "".join(line(state[i]["name"], money(v)) for i, v in bal.items())
                + "".join(line(x["name"], money(x["v"]), x["type"]) for x in assets)
                + line("Cartões em aberto", money(-sum(inv.values())))
            )
            with st.expander("Conferir ou corrigir saldo bancário"):
                bk = choose("Conta para conferência", banks, "balcheck")
                real = cents(
                    st.number_input(
                        "Saldo verificado (R$)",
                        value=bal[bk] / 100,
                        key="real" + bk + str(serial),
                    )
                )
                diff = real - bal[bk]
                st.caption(
                    "Diferença de "
                    + money(diff)
                    + " · ajustes de saldo não são renda nem despesa."
                )
                if diff and st.button("Registrar ajuste de saldo"):
                    save(
                        "Ajuste bancário",
                        [
                            tx(
                                "Conferência de saldo",
                                abs(diff),
                                today,
                                "Ajuste positivo" if diff > 0 else "Ajuste negativo",
                                bank=bk,
                            )
                        ],
                    )
            st.caption("Conta compartilhada. Registre somente bens fora do saldo bancário e das metas.")
            options = {"": "Novo item", **opts(assets)}
            i = st.selectbox(
                "Atualizar patrimônio", list(options), format_func=options.get
            )
            z = state.get(i, {})
            with st.form("assets" + i):
                n = st.text_input("Descrição", z.get("name", ""))
                kinds = [
                    "Investimento",
                    "Reserva",
                    "Bem",
                    "Financiamento",
                    "Empréstimo",
                    "Dívida",
                ]
                k = st.selectbox("Tipo", kinds, index=kinds.index(z.get("type", "Bem")))
                v = val("Valor atual", abs(z.get("v", 0)))
                if st.form_submit_button("Salvar valor") and n.strip():
                    save(
                        "Patrimônio",
                        [
                            dict(
                                item("asset", n, -v if k in kinds[3:] else v, type=k),
                                id=i or uid(),
                            )
                        ],
                    )
            hist = {x["m"]: x["wealth"] / 100 for x in get("closing") if x["closed"]}
            hist[cur] = total / 100
            st.line_chart(pd.Series(hist, name="Patrimônio · R$").sort_index())
        elif p == "Metas":
            for g in get("goal"):
                moves = [x for x in t if x.get("goal") == g["id"]]
                saved = g["initial"] + sum(-sign(x) for x in moves)
                left = max(0, g["v"] - saved)
                d = day(g.get("target", str(shift(today, 12))))
                months = max(1, (d.year - today.year) * 12 + d.month - today.month)
                if g.get("img"):
                    st.image(base64.b64decode(g["img"]), width=240)
                box(
                    line(
                        g["name"],
                        money(saved) + " / " + money(g["v"]),
                        (
                            "Meta alcançada ✓"
                            if not left
                            else f"Até {br(d)} · "
                            + money((left + months - 1) // months)
                            + " por mês"
                        ),
                    )
                    + bar(saved, g["v"])
                )
                with st.expander("Planejar e movimentar · " + g["name"]):
                    target = st.date_input("Data desejada", d, key="target" + g["id"])
                    if st.button("Atualizar prazo", key="deadline" + g["id"]):
                        save("Prazo da meta", [dict(g, target=str(target))])
                    extra = cents(
                        st.number_input(
                            "Aporte mensal simulado",
                            min_value=0.0,
                            key="extra" + g["id"],
                        )
                    )
                    if extra and left:
                        duration=(left+extra-1)//extra
                        st.caption(f"Com esse aporte, a meta leva {duration} mês(es). "+(f"Antecipação de {months-duration} mês(es)." if duration<months else "Prazo mantido." if duration==months else f"Atraso de {duration-months} mês(es)."))
                    if extra:
                        st.write(
                            "Conclusão estimada · "
                            + monthlabel(ym(shift(today, (left + extra - 1) // extra)))
                            if left <= extra * 1200
                            else "Prazo superior a 100 anos."
                        )
                    display(moves)
                    with st.form(g["id"] + str(serial)):
                        acct = choose("Conta", banks, "goalbank" + g["id"])
                        v = val("Movimentação (R$)")
                        k = st.radio("Operação", ["Aporte", "Resgate"])
                        if st.form_submit_button("Registrar") and v:
                            if k == "Resgate" and v > saved:
                                st.warning("Saldo da meta insuficiente.")
                            else:
                                save(
                                    k,
                                    [
                                        tx(
                                            g["name"],
                                            v,
                                            today,
                                            k,
                                            g["owner"],
                                            "Metas",
                                            goal=g["id"],
                                            bank=acct,
                                        )
                                    ],
                                )
            with st.form("goal" + str(serial)):
                n = st.text_input("Nova meta")
                v = val("Objetivo")
                d = st.date_input("Prazo", shift(today, 12))
                pic = st.file_uploader("Foto opcional", type=["png", "jpg", "jpeg"])
                if st.form_submit_button("Criar meta") and n.strip() and v:
                    img = ""
                    if pic:
                        im = Image.open(pic).convert("RGB")
                        im.thumbnail((420, 280))
                        out = io.BytesIO()
                        im.save(out, "JPEG", quality=70)
                        img = base64.b64encode(out.getvalue()).decode()
                    save(
                        "Meta", [item("goal", n, v, initial=0, target=str(d), img=img)]
                    )
        elif p == "Inteligência":
            st.caption("Assistente local · consulta os lançamentos da casa. Não envia dados para serviços de IA.")
            term=st.text_input("Pergunte sobre os gastos, metas ou saldo",placeholder="Quanto gastamos com mercado nos últimos 3 meses?")
            if not term:
                term=st.selectbox("Perguntas rápidas",["Quanto teremos após pagar todas as faturas?","Quais despesas aumentaram?","Quanto economizar para as metas?","Qual o saldo em 90 dias?","Quanto gastamos com mercado nos últimos 3 meses?"])
            question217=normshop(term)
            if any(part in question217 for part in ("por dia","diario","hoje gastar","gastar hoje")):
                st.info("Revise os itens sem preço." if unknown214 else "Sugestão diária da casa · "+money(daily))
            else:st.info(ask213(term,t,today,get("goal"),cash,pending,projected,daily,series))
            st.caption("Despesas por data de lançamento até hoje. No crédito, usa o vencimento. Metas sem data usam doze meses.")
            expenses=[x for x in t if x["typ"]=="Despesa"]
            if alerts213:box("".join(line(c,money(v),"Acima de 125% da média de "+money(a)+" nos meses com registros") for c,v,a in alerts213))
            st.subheader("Mudanças no orçamento")
            trends = []
            freq = defaultdict(set)
            for cat in set(x["cat"] for x in expenses):
                vals = [
                    sum(
                        x["v"]
                        for x in expenses
                        if x["cat"] == cat and ym(x["date"]) == ym(shift(today, -j))
                    )
                    for j in range(4)
                ]
                avg = sum(vals[1:]) / 3
                if avg:
                    trends.append(
                        (
                            abs(vals[0] - avg),
                            line(
                                cat,
                                money(vals[0]),
                                f"{100*(vals[0]/avg-1):+.0f}% frente à média dos 3 meses anteriores",
                            ),
                        )
                    )
            if trends:
                box("".join(v for _, v in sorted(trends, reverse=True)[:6]))
            for x in expenses:
                if ym(shift(today, -3)) <= ym(x["date"]) <= cur:
                    freq[x["name"].casefold(), x["v"]].add(ym(x["date"]))
            st.subheader("Possíveis assinaturas")
            recurring=[line(n,money(v),"Mesmo valor em pelo menos 3 dos últimos 4 meses · confira se ainda usa") for n,v in subs213]
            if recurring:
                box("".join(recurring))
            else:
                st.caption("Nenhuma repetição em três meses com o mesmo valor.")
            groups = defaultdict(list)
            for x in expenses:
                if x.get("group"):
                    groups[x["group"]].append(x)
            for seq in groups.values():
                end = max(seq, key=lambda x: x["date"])
                if len(seq) > 1 and day(end["date"]) >= today:
                    st.write(
                        end["name"]
                        + " · última parcela em "
                        + br(end["date"])
                        + " · "
                        + money(end["v"])
                    )
        elif p == "Simulador":
            v = val("Preço parcelado", 120000)
            spot = val("À vista", v)
            n = st.slider("Número de parcelas", 1, 60, 6)
            usable = [c for c in cards if c.get("cut")]
            c = state[choose("Cartão", usable)] if usable else None
            if c and v > c["v"] - sum(z for (i, _), z in inv.items() if i == c["id"]):
                st.warning("Compra acima do limite livre.")
            if v < n:
                st.info("Confira o preço.")
                st.stop()
            scenarios = splitbuy("Compra", v, today, n, c)
            end = day(scenarios[-1]["date"])
            mcount = (end.year - today.year) * 12 + end.month - today.month + 1
            mcount=max(mcount,3)
            base = list(cal(shift(today, mcount - 1, 31)))
            risks=stress214(cash,base,scenarios,today,shift(today,mcount-1,31),home["reserve"],spot,planned214)
            danger=[monthlabel(k) for k,(aa,bb) in risks.items() if bb<0]
            if c and v>c["v"]-sum(z for (i,_) ,z in inv.items() if i==c["id"]):st.warning("O cartão selecionado não comporta o valor integral.")
            elif danger:st.warning("Risco de caixa negativo no parcelamento · "+", ".join(danger))
            else:st.success("O parcelamento cabe no caixa projetado com os movimentos informados.")
            st.caption("Inclui a lista aberta uma vez e a reserva em cada mês. Mínimos diários à vista e parcelado · "+money(min(z[0] for z in risks.values()))+" e "+money(min(z[1] for z in risks.values())))
            if unknown214:st.warning("Lista com preços faltantes. A simulação está incompleta.")
            if c:
                cycle=ym(scenarios[0]["date"])
                existing=sum(z for (i,d),z in inv.items() if i==c["id"] and ym(d)==cycle)
                st.info(c["name"]+" · primeira fatura em "+br(scenarios[0]["date"])+" · de "+money(existing)+" para "+money(existing+scenarios[0]["v"]))
            out = []
            a, b = cash - spot-planned214, cash-planned214
            low = float("inf")
            for i in range(mcount):
                m = ym(shift(today, i))
                delta = sum(z for d, _, z in base if ym(d) == m) - home["reserve"]
                cost = sum(x["v"] for x in scenarios if ym(x["date"]) == m)
                a += delta
                b += delta - cost
                low = min(low, b)
                out.append(
                    {
                        "Mês": monthlabel(m),
                        "Parcela": money(cost),
                        "Menor caixa diário":money(risks[m][1]),
                        "Renda na parcela":f"{cost/inc214:.1%}" if (inc214:=sum(x["v"] for x in t if x["typ"]=="Receita" and ym(x["date"])==m)) else "Sem renda prevista",
                        "Caixa à vista": money(a),
                        "Caixa parcelado": money(b),
                        "Acima do orçamento": (
                            "Sim"
                            if budget
                            and sum(
                                x["v"]
                                for x in t
                                if ym(x["date"]) == m and x["typ"] == "Despesa"
                            )
                            + sum(x["v"] for x, d, done in bills(m) if not done)
                            + cost
                            > budget
                            else "—"
                        ),
                    }
                )
            st.dataframe(out, hide_index=True, width="stretch")
            st.metric("Menor saldo projetado entre fechamentos", money(low))
            st.caption(
                "Projeção com entradas cadastradas, reserva mensal e compromissos conhecidos. Sem supor salários futuros ou juros adicionais."
            )
            for g in get("goal"):
                held=g["initial"]+sum(-sign(x) for x in t if x.get("goal")==g["id"] and day(x["date"])<=today)
                remaining214=max(0,g["v"]-held)
                if remaining214:
                    target214=day(g.get("target") or str(shift(today,12)))
                    span=max(1,(target214.year-today.year)*12+target214.month-today.month)
                    due214=(remaining214+span-1)//span
                    st.caption(g["name"]+" · aporte mensal para o prazo atual "+money(due214)+". Com a primeira parcela e o mesmo valor mensal disponível, sobrariam "+money(max(0,due214-scenarios[0]["v"]))+" para a meta.")
                st.write(
                    g["name"]
                    + " · se o valor à vista fosse destinado a esta meta, cobriria "
                    + f'{100*spot/max(1,g["v"]):.1f}% do objetivo.'
                )
        elif p == "Relatórios":
            m = month("mr")
            start = day(m + "-01")

            def totals(month):
                return [
                    sum(x["v"] for x in t if ym(x["date"]) == month and x["typ"] == typ)
                    for typ in ["Receita", "Despesa"]
                ]

            rec, exp = totals(m)
            prev = totals(ym(shift(start, -1)))[1]
            stats = {
                "Receitas": rec / 100,
                "Despesas": exp / 100,
                "Resultado": (rec - exp) / 100,
                "Variação das despesas": (exp - prev) / 100,
            }
            top=Counter()
            for entry in t:
                if ym(entry["date"])==m and entry["typ"]=="Despesa":top[entry["cat"]]+=entry["v"]
            st.info(f"{monthlabel(m)} · resultado de {money(rec-exp)} · despesas {money(exp-prev)} em relação ao mês anterior." + (" Maior categoria · "+top.most_common(1)[0][0]+" ("+money(max(top.values()))+")." if top else ""))
            changes214=variance214(t,m)
            if changes214:
                st.caption("Categorias que mais explicam a variação das despesas · mês selecionado menos mês anterior")
                box("".join(line(k,money(v),"Aumento" if v>0 else "Redução") for k,v in changes214[:4]))
            box("".join(line(k, money(round(v * 100))) for k, v in stats.items()))
            previous_income214=totals(ym(shift(start,-1)))[0]
            box(line("Resultado anterior",money(previous_income214-prev),"Receitas "+money(previous_income214)+" · despesas "+money(prev))+line("Mudança do resultado",money(rec-exp-previous_income214+prev),"Mês selecionado menos mês anterior"))
            if rec:
                st.caption(f"Taxa de economia · {100*(rec-exp)/rec:.1f}%")
            st.bar_chart(
                pd.DataFrame(
                    [totals(m[:4] + f"-{i:02d}") for i in range(1, 13)],
                    columns=["Receitas", "Despesas"],
                    index=[f"{i:02d}" for i in range(1, 13)],
                )
                / 100,
                stack=False,
            )
            data = [x for x in t if ym(x["date"]) == m]
            pdf, xls = reports(m, data, prev, stats,changes214,totals(ym(shift(start,-1)))[0])
            l, r = st.columns(2)
            l.download_button("Relatório PDF", pdf, "Resumo_" + m + ".pdf")
            r.download_button("Excel", xls, "Extrato_" + m + ".xlsx")
            z = state.get("close" + m, {})
            openb = [b["name"] for b, d, done in bills(m) if not done] + [
                state[i]["name"] for (i, k), v in inv.items() if ym(k) == m and v > 0
            ]
            if z.get("closed"):
                st.success("Mês fechado em " + z["stamp"])
                if st.button("Reabrir mês"):
                    save("Reabertura", [dict(z, closed=False)])
            elif m <= cur:
                if openb:
                    st.warning("Pendências · " + ", ".join(openb))
                if not external and not demo:
                    st.info(
                        "O fechamento será liberado após conferir a cópia na aba Backup_Mensal."
                    )
                if st.checkbox(
                    "Conferi os saldos, pagamentos e parcelas deste mês"
                ) and st.button("Fazer cópia e encerrar mês"):
                    if (
                        openb
                        or any(x.get("review") for x in data)
                        or any(not c.get("cut") for c in cards)
                    ):
                        st.error("Regularize pagamentos e pendências antes de fechar.")
                    elif snapshot("Fecho_" + m + "_" + head[:8]):
                        wealth = wealth_now(state, bal, inv)
                        save(
                            "Fechamento",
                            [
                                dict(
                                    kind="closing",
                                    id="close" + m,
                                    m=m,
                                    stamp=br(today),
                                    closed=True,
                                    wealth=wealth,
                                    stats=stats,
                                )
                            ],
                        )
                    else:
                        st.error("Sem confirmação da cópia. Mês mantido aberto.")
        elif p == "Backup e histórico":
            if not external and not demo:
                st.info(
                    "Cópias internas em Backup_Diario e Backup_Mensal. Baixe também uma cópia no seu dispositivo para o caso de perder a planilha."
                )
            st.caption(
                "Cópia diária na primeira abertura. A cópia contém o diário completo, inclusive as fotos das metas."
            )
            if st.button("Criar cópia agora"):
                if snapshot("Manual_" + head[:10]):
                    s.backup = str(today)
                    st.success("Cópia confirmada.")
                else:
                    st.error(
                        "Confira as permissões de edição e as abas de backup. Nenhuma cópia foi confirmada."
                    )
            if not external and not demo:
                if st.checkbox("Consultar cópias internas anteriores"):
                    name = st.selectbox("Arquivo", ["Backup_Diario", "Backup_Mensal"])
                    try:
                        copies = archived(book.worksheet(name).get_all_values())
                        if copies:
                            ref = st.selectbox(
                                "Ponto de recuperação", list(reversed(copies))
                            )
                            st.download_button(
                                "Baixar esta cópia",
                                json.dumps(recover(copies[ref])).encode(),
                                ref + ".json",
                                "application/json",
                            )
                    except gspread.WorksheetNotFound:
                        st.caption("Ainda não há cópias deste tipo.")
                    except Exception:
                        st.warning("Não foi possível validar esta cópia.")
            st.download_button(
                "Baixar diário para restauração",
                json.dumps(rows).encode(),
                "NR_" + cur + ".json",
            )
            with st.expander("Comparar e desfazer operações recentes"):
                indices=[i for i in range(len(events)-1,0,-1) if events[i]["ok"]][:40]
                if indices:
                    idx=st.selectbox("Operação registrada",indices,format_func=lambda i:events[i]["when"][:16]+" · "+events[i]["user"]+" · "+events[i]["action"]+" · "+str(i))
                    prev215=previous215(events,idx)
                    diff215=[]
                    for rec in events[idx]["data"]:
                        old215=prev215.get(rec["id"],{})
                        for field in sorted(set(rec)|set(old215)):
                            if field in ("img","id","original","lines","kind") or old215.get(field)==rec.get(field):continue
                            def pretty215(obj):
                                v=obj.get(field)
                                if field in ("v","initial","funded","reserve","shopcap") and isinstance(v,int):return money(v)
                                return str(v)[:90] if v is not None else "—"
                            diff215.append({"Item":rec.get("name",rec["kind"]),"Campo":{"v":"Valor","date":"Data","cat":"Categoria","q":"Quantidade","cart":"No carrinho","deleted":"Excluído"}.get(field,field),"Antes":pretty215(old215),"Depois":pretty215(rec)})
                    if diff215:st.dataframe(diff215,hide_index=True,width="stretch")
                    reversal=undo215(events,state,idx)
                    if reversal:
                        if st.checkbox("Conferi a alteração a desfazer",key="revert"+events[idx]["id"]) and st.button("Desfazer operação",key="rev"+events[idx]["id"]):
                            save("Desfazer · "+events[idx]["action"],reversal)
                    else:st.caption("Operação vinculada, protegida ou já alterada. Revise pelo cadastro de origem.")
                else:st.caption("Nenhuma alteração recente.")
            with st.expander("Lixeira"):
                for x in state.values():
                    if x.get("deleted"):
                        if st.button(
                            "Restaurar · " + x["name"] + " · " + br(x["date"]),
                            key="restore" + x["id"],
                        ):
                            if x.get("bill") and any(
                                y.get("bill") == x["bill"] for y in t
                            ):
                                st.warning("Conta já paga.")
                            else:
                                save("Restauração", [dict(x, deleted=False)])
            st.dataframe(
                [
                    {
                        "Data": e["when"],
                        "Perfil": e["user"],
                        "Operação": e["action"],
                        "Registros": len(e["data"]),
                        "Estado": "Confirmado" if e["ok"] else "Conflito ignorado",
                    }
                    for e in events[::-1]
                ],
                hide_index=True,
            )


if __name__ == "__main__":
    run()
