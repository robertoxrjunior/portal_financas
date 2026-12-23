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


def summarize(state, today, m):
    t, bal, inv, bills, cal = model(state, today)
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


def archived(data):
    if not data:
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
        raw = w.get_all_values()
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
        saved = w.get_all_values()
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


def reports(m, t, prev, stats):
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
        c.drawString(34, 788, "N | R     Finanças da casa   /   " + monthlabel(m))
        c.setFillColorRGB(0.05, 0.19, 0.26)
        c.setFont("Helvetica", 10)

    header()
    y = 715
    for k, v in stats.items():
        c.drawString(36, y, k)
        c.drawRightString(550, y, money(round(100 * v)))
        y -= 20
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
        dict(id="home", kind="home", start=str(today), reserve=reserve, share=50),
        dict(id="cash", kind="bank", name="Conta conjunta", v=cash, owner="Ambos"),
    ] + data


import streamlit.components.v1 as components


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
        "</svg>"
    )
    b64_svg = base64.b64encode(svg_str.encode("utf-8")).decode("utf-8")
    return f"data:image/svg+xml;base64,{b64_svg}"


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


def run():
    st.set_page_config(
        page_title="N|R · Finanças",
        page_icon="◈",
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

    def logout():
        s.clear()
        st.rerun()

    if s.get("user") and time.time() - s.get("last", 0) > 900:
        logout()
    s.last = time.time()
    theme = s.get("theme", "Automático")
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
    logo = '<span class="nrmark">N|R</span>'
    for f in ("logo_nr.png", "logo_nr.jpg", "logo_nr.jpeg"):
        if Path(f).exists():
            logo = (
                '<img width="50" style="border-radius:14px" src="data:image/'
                + ("png" if f.endswith("png") else "jpeg")
                + ";base64,"
                + base64.b64encode(Path(f).read_bytes()).decode()
                + '">'
            )
            break

    def gramado():
        for nome_arq in [
            "fundo_gramado.jpg",
            "fundo_gramado.jpeg",
            "fundo_gramado.png",
        ]:
            if os.path.exists(nome_arq):
                ext = "png" if nome_arq.endswith(".png") else "jpeg"
                with open(nome_arq, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                return f"data:image/{ext};base64,{b64}"

        svg_gramado = (
            '<svg width="1600" height="900" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice" '
            'xmlns="http://www.w3.org/2000/svg">'
            "<defs>"
            '<linearGradient id="serraSky" x1="0%" y1="0%" x2="0%" y2="100%">'
            '<stop offset="0%" stop-color="#090D16"/>'
            '<stop offset="38%" stop-color="#1E3A5F"/>'
            '<stop offset="72%" stop-color="#334155"/>'
            '<stop offset="100%" stop-color="#D97706"/>'
            "</linearGradient>"
            '<radialGradient id="serraGlow" cx="68%" cy="46%" r="48%">'
            '<stop offset="0%" stop-color="#FEF3C7" stop-opacity="0.92"/>'
            '<stop offset="45%" stop-color="#F59E0B" stop-opacity="0.35"/>'
            '<stop offset="100%" stop-color="#0F172A" stop-opacity="0"/>'
            "</radialGradient>"
            '<linearGradient id="lakeGrad" x1="0%" y1="0%" x2="0%" y2="100%">'
            '<stop offset="0%" stop-color="#064E3B"/>'
            '<stop offset="50%" stop-color="#0F172A"/>'
            '<stop offset="100%" stop-color="#020617"/>'
            "</linearGradient>"
            "</defs>"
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
            "</g>"
            '<g transform="translate(240, 390)">'
            '<rect x="46" y="65" width="10" height="210" fill="#1C1917"/>'
            '<ellipse cx="51" cy="60" rx="56" ry="15" fill="#064E3B"/>'
            '<ellipse cx="26" cy="90" rx="36" ry="10" fill="#047857"/>'
            '<ellipse cx="76" cy="88" rx="36" ry="10" fill="#047857"/>'
            "</g>"
            '<g transform="translate(45, 420)">'
            '<polygon points="45,0 10,190 80,190" fill="#052E16"/>'
            '<polygon points="45,45 4,230 86,230" fill="#064E3B"/>'
            "</g>"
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
            "</g>"
            "</svg>"
        )
        b64_gram = base64.b64encode(svg_gramado.encode("utf-8")).decode("utf-8")
        return f"data:image/svg+xml;base64,{b64_gram}"

    injetar_pwa_fullscreen(obter_logo_data_uri())
    if "user" not in s:
        a, b = st.columns([1.2, 1])
        with a:
            st.html(
                f"""<div class="nrhero" style="background:linear-gradient(0deg,#0b2037ed,transparent),url({gramado()}) center/cover;padding:38px 28px">{logo}<div class="nrnum" style="margin-top:100px">Finanças da casa</div><div class="nrsmall">O mês, os planos e as escolhas de vocês.</div></div>"""
            )
        with b:
            with st.form("login"):
                st.subheader("Boas-vindas")
                u = st.selectbox("Perfil", list(users))
                password = st.text_input("Senha", type="password")
                if st.form_submit_button("Entrar", type="primary", width="stretch"):
                    if time.time() < s.get("wait", 0):
                        st.warning("Aguarde antes de tentar novamente.")
                    elif demo or hmac.compare_digest(
                        str(users[u]).encode(), password.encode()
                    ):
                        s.user = u
                        st.rerun()
                    else:
                        s.wait = time.time() + min(60, 2 ** min(6, s.get("tries", 0)))
                        s.tries = s.get("tries", 0) + 1
                        st.error("Confira seu acesso.")
        st.stop()
    user = s.user
    if user not in users:
        logout()
    import streamlit.components.v1 as components

    components.html(
        """<script>let w=window.parent;let reset=()=>{clearTimeout(w.nrTime);w.nrTime=setTimeout(()=>w.location.reload(),900000)};if(!w.nrBound){w.nrBound=true;['keydown','pointerdown','scroll','touchstart'].forEach(e=>w.document.addEventListener(e,reset,true))}reset();</script>""",
        height=0,
    )
    if demo:
        st.caption("DEMONSTRAÇÃO  /  Valores fictícios · somente nesta sessão")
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

        try:
            signature = digest(json.dumps(cred, sort_keys=True))
            client, book = connect(key, signature, cred)
            if not external or external == book.id:
                external = None
                if backup_warning:
                    backup_warning = "ID externo inválido. As cópias serão internas, na planilha principal."
            if s.get("connection") != (signature, book.id, external):
                for k in ("raw", "sheet", "attempt", "backup", "pending"):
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
                s.raw = ws.get_all_values()
                s.sync = time.time()
        except Exception:
            st.error("Leitura indisponível. Recarregue após reconectar.")
            st.stop()
        if ws is None or len(s.raw) <= 1:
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
                    with lock():
                        if ws is None:
                            ws = book.add_worksheet(
                                title=LOG, rows=max(1000, len(saved)), cols=5
                            )
                        if ws.get_all_values() not in ([], [HEADER]):
                            raise ValueError()
                        ws.update(
                            range_name="A1", values=saved, value_input_option="RAW"
                        )
                        if ws.get_all_values() != saved:
                            raise ValueError()
                except Exception:
                    st.error(
                        "Confira a origem, o saldo e o diário antes de tentar novamente."
                    )
                    st.stop()
                s.pop("raw", None)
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
    except Exception:
        st.error("Falha na leitura ou na integridade do diário. Gravação suspensa.")
        if st.button("Ler novamente"):
            s.pop("raw", None)
            st.rerun()
        st.stop()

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
            st.error(
                "Sem confirmação. Confira a conexão e tente novamente com o mesmo identificador."
            )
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
    cash, pending, inc, projected, daily, budget, spent = summarize(state, today, cur)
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
    cards = get("card")
    banks = get("bank")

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
        s.page = p
        st.rerun()

    s.setdefault("page", "Início")
    page = s.page
    with st.container(horizontal=True, vertical_alignment="center", key="nrhead"):
        st.html(
            f'<div class="brandnr">{logo}<div>Finanças da casa<div class="nrsmall">{esc(user)} · {today:%d/%m/%Y}</div></div></div>'
        )
        if st.button("Mostrar" if s.get("blind") else "Ocultar"):
            s.blind = not s.get("blind")
            st.rerun()
        with st.popover("Ajustes"):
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
    if "msg" in s:
        st.info(s.pop("msg"))
    if not demo and s.get("backup") != str(today):
        st.warning("Cópia de hoje sem confirmação. Confira Mais → Backup e histórico.")
    with st.container(key="dock"):
        for col, p in zip(
            st.columns(5), ["Início", "Contas", "Lançar", "Extrato", "Mais"]
        ):
            if col.button(
                "+ Lançar" if p == "Lançar" else p,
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
                    br(x["date"]) + " · " + x["cat"] + " · " + person(x),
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
        st.subheader("Visão da casa")
        last_month = ym(shift(today, -1))
        if last_month >= ym(home["start"]) and not state.get(
            "close" + last_month, {}
        ).get("closed"):
            st.caption(
                "Resumo de "
                + monthlabel(last_month)
                + " pronto para conferência em Mais → Relatórios."
            )
        st.html(
            f"""<div class="nrgrid"><div class="nrhero"><div class="nrsmall">Saldo em contas · hoje</div><div class="nrnum">{money(cash)}</div><div class="nrpair"><div><div class="nrsmall">Ainda a pagar</div><b>{money(pending)}</b></div><div><div class="nrsmall">Sobra projetada</div><b>{money(projected)}</b></div></div></div><div class="nrbox"><div class="nrsmall">Livre por dia · até o fim do mês</div><div class="nrnum" style="color:var(--accent)">{money(daily)}</div>{bar(spent,budget) if budget else ''}<div class="nrsmall">{money(spent)} em despesas {'de '+money(budget) if budget else '· sem orçamento'}</div></div></div>"""
        )
        with st.expander("Como chegamos a esses valores"):
            st.write(
                f'Consideramos {money(inc)} em entradas futuras e {money(home["reserve"])} de reserva mensal na projeção. O limite diário usa apenas o saldo atual após compromissos e reserva, limitado pelo orçamento restante após despesas e contas fixas do mês. Recalculado a cada lançamento.'
            )
            st.caption(
                "Compras no crédito entram no orçamento no vencimento. Parcelas futuras são estimativas. Confira débitos antigos, faturas iniciais e contas fixas duplicadas."
            )
        flags = [x for x in t if x.get("review")]
        if flags or any(not c.get("cut") for c in cards):
            st.warning(
                f"Revise {len(flags)} pagamentos antigos no Extrato e configure os cartões importados em Mais. Os totais são provisórios."
            )
        if projected < 0:
            st.warning("A projeção fica abaixo de zero. Confira o calendário.")
        l, r = st.columns(2)
        with l:
            st.subheader("Próximos movimentos")
            fut = forecast(2)
            if fut:
                box(
                    "".join(
                        line(x["Movimento"], x["Valor"], x["Data"]) for x in fut[:4]
                    )
                )
            else:
                st.caption("Sem compromissos previstos.")
        with r:
            st.subheader("Últimos lançamentos")
            display(
                sorted(
                    [x for x in t if day(x["date"]) <= today],
                    key=lambda x: x["date"],
                    reverse=True,
                )[:4]
            )
        st.caption(
            "Última leitura · "
            + datetime.fromtimestamp(s.sync, TZ).strftime("%H:%M:%S")
            + "  /  "
            + (
                "Cópia conferida"
                if s.get("backup") == str(today)
                else "Veja Backup em Mais"
            )
        )

        @st.fragment(run_every=60)
        def refresh():
            if time.time() - s.last > 890:
                logout()
            if not demo and time.time() - s.sync > 50:
                try:
                    new = ws.get_all_values()
                except Exception:
                    st.caption("Sem atualização. Confira a conexão.")
                    return
                if new != s.raw:
                    s.raw = new
                    s.sync = time.time()
                    st.rerun()

        refresh()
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
                o = st.selectbox(
                    "Responsável", owners, index=owners.index(b.get("owner", "Ambos"))
                )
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
        matches = [x for x in t if n.strip() and n.lower() in x["name"].lower()]
        suggestion = Counter(x["cat"] for x in matches).most_common(1)
        typ = st.selectbox("Movimento", ["Despesa", "Receita", "Transferência"])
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
                o = st.selectbox("Responsável", owners)
                cat = st.text_input(
                    "Categoria",
                    suggestion[0][0] if suggestion else "Outros",
                    key="cat" + str(serial) + str(len(matches)),
                )
            q = st.number_input("Parcelas", 1, 60, q0) if typ == "Despesa" else 1
            payer = st.selectbox("Quem pagou ou vai pagar?", owners)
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
        with st.expander("Importar OFX, CSV ou Excel"):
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
                    dup = (str(d), v) in seen
                    seen.add((str(d), v))
                    table.append(
                        dict(
                            Incluir=not dup and d > day(home["start"]),
                            Data=str(d),
                            Descrição=n,
                            Valor=money(v),
                            Categoria="Outros",
                            Revisar=(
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
        l, r = st.columns(2)
        o = l.selectbox("Visão", ["Todos"] + owners)
        term = r.text_input("Descrição ou categoria")
        data = sorted(
            [
                x
                for x in t
                if ym(x["date"]) == m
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
                        resp = st.selectbox(
                            "Responsável", owners, index=owners.index(person(x))
                        )
                        paidby = st.selectbox(
                            "Pago por",
                            owners,
                            index=owners.index(x.get("payer", "Ambos")),
                        )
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
            "Família",
            "Patrimônio",
            "Metas",
            "Inteligência",
            "Simulador",
            "Relatórios",
            "Backup e histórico",
        ]
        p = st.selectbox("Mais ferramentas", pages)
        st.subheader(p)
        if p == "Cartões":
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
                if c.get("cut"):
                    best = shift(today, int(today.day > c["cut"]), c["cut"])
                    st.caption(
                        f'Fecha dia {c["cut"]} · vence dia {c["due"]} · início estimado do próximo ciclo em {br(best)}. Confirme a data com o banco.'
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
                o = st.selectbox(
                    "Titular", owners, index=owners.index(z.get("owner", "Ambos"))
                )
                v = val("Teto mensal", z.get("v", 0))
                res = val("Reserva mensal da casa", home["reserve"])
                if st.form_submit_button("Salvar orçamento"):
                    data = [dict(home, reserve=res)]
                    if n.strip():
                        data.append(dict(item("budget", n, v, o), id=i or uid()))
                    save("Orçamento", data)
        elif p == "Família":
            m = month("family")
            if len(names) < 2:
                st.info("Configure os dois perfis em usuarios.")
                st.stop()
            a, b = names[:2]
            st.caption(
                "O acerto considera despesas de responsabilidade compartilhada pagas individualmente."
            )
            mode = st.radio(
                "Divisão",
                ["Igual", "Proporcional às receitas", "Personalizada"],
                horizontal=True,
            )
            income = [
                sum(
                    x["v"]
                    for x in t
                    if x["owner"] == o and x["typ"] == "Receita" and ym(x["date"]) == m
                )
                for o in (a, b)
            ]
            pct = 50
            if mode == "Personalizada":
                pct = st.slider("Parte de " + a, 0, 100, home.get("share", 50))
            if mode.startswith("Proporcional"):
                if not sum(income):
                    st.warning(
                        "Cadastre receitas individuais para o cálculo proporcional."
                    )
                    st.stop()
                pct = 100 * income[0] / sum(income)
            if st.button("Guardar percentual personalizado"):
                save("Divisão", [dict(home, share=round(pct))])
            common = [
                x
                for x in t
                if x["owner"] == "Ambos"
                and x["typ"] == "Despesa"
                and ym(x["date"]) == m
                and day(x["date"]) <= today
            ]
            paid = [sum(x["v"] for x in common if x.get("payer") == o) for o in (a, b)]
            part = round(sum(paid) * pct / 100)
            diff = paid[0] - part
            box(
                line(a, money(paid[0]), f"Parte de {pct:.1f}% · " + money(part))
                + line(
                    b,
                    money(paid[1]),
                    f"Parte de {100-pct:.1f}% · " + money(sum(paid) - part),
                )
            )
            st.info(
                (b + " deve compensar " + a if diff > 0 else a + " deve compensar " + b)
                + " em "
                + money(abs(diff))
                if diff
                else "Divisão equilibrada."
            )
            st.caption(
                "Conta conjunta ou pagador não informado · "
                + money(sum(x["v"] for x in common) - sum(paid))
            )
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
            st.caption(
                "Divida o saldo inicial entre suas contas por meio de transferências. Cadastre somente bens e investimentos fora do saldo bancário e das metas."
            )
            with st.form("bank" + str(serial)):
                n = st.text_input("Nova conta bancária")
                if st.form_submit_button("Criar com saldo zero") and n.strip():
                    save("Conta", [item("bank", n)])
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
            term = st.text_input(
                "Pergunte por uma categoria ou descrição",
                placeholder="Quanto gastamos com mercado nos últimos 3 meses?",
            )
            periods = st.slider("Meses incluindo o atual", 1, 24, 3)
            match = re.search(r"(\d+)\s+mes", term)
            if match:
                periods = max(1, min(24, int(match[1])))
            if "neste mês" in term.lower():
                periods = 1
            tokens = [
                a
                for a in re.findall(r"\w+", term.casefold())
                if len(a) > 2
                and a
                not in "quanto gastamos gastei com nos nas últimos ultimos meses neste mês qual valor despesas foi gasto gastos este total".split()
            ]
            expenses = [x for x in t if x["typ"] == "Despesa"]
            hist = {}
            for i in reversed(range(periods)):
                m = ym(shift(today, -i))
                hist[m] = sum(
                    x["v"]
                    for x in expenses
                    if ym(x["date"]) == m
                    and all(
                        w in (x["name"] + " " + x["cat"]).casefold() for w in tokens
                    )
                )
            st.metric("Despesas encontradas", money(sum(hist.values())))
            st.bar_chart(pd.Series({k: v / 100 for k, v in hist.items()}, name="R$"))
            st.caption(
                "Busca local por palavras e período. Inclui parcelas agendadas no mês."
            )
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
            recurring = [
                line(n, money(v), f"{len(ms)} meses com o mesmo valor")
                for (n, v), ms in freq.items()
                if len(ms) >= 3
            ]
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
            base = list(cal(shift(today, mcount - 1, 31)))
            out = []
            a, b = cash - spot, cash
            low = b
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
            box("".join(line(k, money(round(v * 100))) for k, v in stats.items()))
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
            pdf, xls = reports(m, data, prev, stats)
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
