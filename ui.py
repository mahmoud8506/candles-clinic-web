# -*- coding: utf-8 -*-
"""Look and layout: the Candles Clinics palette, the header that every page carries,
and the small components the pages are built from."""
import datetime, html, re

# ---------------------------------------------------------------- formatting
AR_MONTHS = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
AR_DAYS = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]

def esc(v):
    return html.escape(str(v if v is not None else ""))

def num(v):
    if v is None:
        return "\u2066" + "0" + "\u2069"
    if isinstance(v, float) and v == int(v):
        return "\u2066" + f"{int(v):,}" + "\u2069"
    if isinstance(v, float):
        return "\u2066" + f"{v:,.2f}" + "\u2069"
    if isinstance(v, int):
        return "\u2066" + f"{v:,}" + "\u2069"
    return str(v)

def money(v):
    return num(round(float(v or 0), 2))

def dt(ms_val):
    if not ms_val:
        return "—"
    return datetime.datetime.fromtimestamp(ms_val / 1000)

def ar_date(ms_val, with_year=True):
    """Dates print as 2026-12-30 everywhere: Latin digits, no month/day swap."""
    if not ms_val:
        return "—"
    d = dt(ms_val)
    return f"{d.year:04d}-{d.month:02d}-{d.day:02d}"

def ar_full_date(ms_val):
    d = dt(ms_val)
    return f"{AR_DAYS[d.weekday()]} {d.day} {AR_MONTHS[d.month - 1]} {d.year}"

def pct(v):
    """A percentage keeps its sign on the right in RTL text."""
    return "\u2066%s%%\u2069" % v

def hhmm(ms_val):
    d = dt(ms_val)
    return d.strftime("%H:%M")

def greeting():
    h = datetime.datetime.now().hour
    if h < 12:
        return "صباح الخير"
    if h < 17:
        return "مساء الخير"
    return "مساء الخير"

def age_of(birth_ms, fallback=None):
    if birth_ms:
        b = dt(birth_ms)
        t = datetime.date.today()
        return t.year - b.year - ((t.month, t.day) < (b.month, b.day))
    return fallback

def day_start(ms_val):
    d = dt(ms_val).date()
    return int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)

def today_start():
    t = datetime.date.today()
    return int(datetime.datetime(t.year, t.month, t.day).timestamp() * 1000)

# ---------------------------------------------------------------- icons
_ICONS = {
 "home": '<path d="M4 11.2 12 4.5l8 6.7"/><path d="M6.5 10.2V19h11v-8.8"/>',
 "calendar": '<rect x="3.5" y="5.5" width="17" height="15" rx="3"/><path d="M8 3.5v4M16 3.5v4M3.5 10.5h17"/>',
 "patients": '<circle cx="9" cy="8.5" r="3.2"/><path d="M3.6 19.2c.5-3.2 2.8-5 5.4-5s4.9 1.8 5.4 5"/><path d="M16.5 6.2a2.6 2.6 0 0 1 0 5.1"/><path d="M18 19.2c-.2-1.6-.7-2.9-1.5-3.9"/>',
 "services": '<path d="M12 3.6c2.4 2.1 3.6 4.2 3.6 6.2a3.6 3.6 0 0 1-7.2 0c0-2 1.2-4.1 3.6-6.2Z"/><path d="M5 20.4c1.4-3.3 3.9-5 7-5s5.6 1.7 7 5"/>',
 "reports": '<path d="M4.5 19.5h15"/><rect x="6" y="11" width="3" height="6" rx="1"/><rect x="10.5" y="7.5" width="3" height="9.5" rx="1"/><rect x="15" y="4.5" width="3" height="12.5" rx="1"/>',
 "settings": '<circle cx="12" cy="12" r="3"/><path d="M19.4 14.2a7.6 7.6 0 0 0 0-4.4l1.6-1.2-1.9-3.3-1.9.8a7.6 7.6 0 0 0-3.8-2.2L13 2h-3.8l-.4 1.9A7.6 7.6 0 0 0 5 6.1l-1.9-.8L1.2 8.6l1.6 1.2a7.6 7.6 0 0 0 0 4.4L1.2 15.4l1.9 3.3 1.9-.8a7.6 7.6 0 0 0 3.8 2.2l.4 1.9H13l.4-1.9a7.6 7.6 0 0 0 3.8-2.2l1.9.8 1.9-3.3Z"/>',
 "money": '<rect x="3" y="6.5" width="18" height="11" rx="3"/><circle cx="12" cy="12" r="2.4"/><path d="M6.5 12h.01M17.5 12h.01"/>',
 "box": '<path d="M4 8.5 12 4l8 4.5v7L12 20l-8-4.5Z"/><path d="M4 8.5 12 13l8-4.5M12 13v7"/>',
 "bell": '<path d="M6.5 10a5.5 5.5 0 0 1 11 0c0 4 1.5 5.5 1.5 5.5H5S6.5 14 6.5 10Z"/><path d="M10 19a2.2 2.2 0 0 0 4 0"/>',
 "plus": '<path d="M12 5v14M5 12h14"/>',
 "filter": '<path d="M4 6h16M7 12h10M10 18h4"/>',
 "search": '<circle cx="11" cy="11" r="6.2"/><path d="m16 16 4 4"/>',
 "print": '<path d="M7 9V4h10v5"/><rect x="4" y="9" width="16" height="7" rx="2"/><path d="M7 14h10v6H7z"/>',
 "whatsapp": '<path d="M20 12a8 8 0 0 1-11.8 7.1L4 20.5l1.5-4A8 8 0 1 1 20 12Z"/><path d="M9.2 9.4c.3 2.2 2.2 4.1 4.4 4.4l1-1.1 1.6.8-.4 1.4c-2.9.6-6.6-3.1-6.9-6l1.3-.4.8 1.6Z"/>',
 "edit": '<path d="M4 20h4l10-10-4-4L4 16Z"/><path d="m14.5 5.5 4 4"/>',
 "trash": '<path d="M5 7h14M9 7V5h6v2M7 7l1 13h8l1-13"/>',
 "check": '<path d="m5 13 4.5 4.5L19 7"/>',
 "close": '<path d="M6 6l12 12M18 6 6 18"/>',
 "user": '<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20c.7-3.6 3.6-5.4 7-5.4s6.3 1.8 7 5.4"/>',
 "doctor": '<circle cx="12" cy="8" r="3.4"/><path d="M5.5 20c.6-3.6 3.3-5.4 6.5-5.4s5.9 1.8 6.5 5.4"/><path d="M18 4v4M16 6h4"/>',
 "clock": '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/>',
 "star": '<path d="m12 4 2.4 5 5.6.8-4 4 1 5.6-5-2.7-5 2.7 1-5.6-4-4 5.6-.8Z"/>',
 "gift": '<rect x="3.5" y="9" width="17" height="4" rx="1.2"/><path d="M5 13v7h14v-7M12 9v11"/><path d="M12 9c-3.5 0-4.5-1.2-4.5-2.6S9 4 12 9Zm0 0c3.5 0 4.5-1.2 4.5-2.6S15 4 12 9Z"/>',
 "palette": '<path d="M12 3.6a8.4 8.4 0 0 0 0 16.8c1.4 0 1.9-1 1.4-2s-.2-2 1.4-2h1.6a4 4 0 0 0 4-4c0-4.9-3.8-8.8-8.4-8.8Z"/><circle cx="8" cy="10" r="1"/><circle cx="12" cy="7.6" r="1"/><circle cx="15.6" cy="10" r="1"/>',
 "shield": '<path d="M12 3.5 19 6v6c0 4.2-3 7-7 8.5C8 19 5 16.2 5 12V6Z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
 "backup": '<path d="M4 7.5h16v11H4z"/><path d="M4 7.5 8 4h8l4 3.5"/><path d="M12 11v4M9.8 13.2 12 15.4l2.2-2.2"/>',
 "arrow": '<path d="M15 6l-6 6 6 6"/>',
 "grid": '<rect x="4" y="4" width="7" height="7" rx="2"/><rect x="13" y="4" width="7" height="7" rx="2"/><rect x="4" y="13" width="7" height="7" rx="2"/><rect x="13" y="13" width="7" height="7" rx="2"/>',
 "logout": '<path d="M14 7V5H6v14h8v-2"/><path d="M11 12h9M17 9l3 3-3 3"/>',
}

def icon(name, size=20):
    body = _ICONS.get(name, _ICONS["grid"])
    return (f'<svg class="ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')

# ---------------------------------------------------------------- styles
CSS = """
:root{
 --maroon:#6B2145; --maroon-dark:#380D23; --blush:#FCE8F0; --on-blush:#47102B;
 --rose:#C26480; --rose-bright:#F4ADC2; --rose-silk:#FAEBEE; --gold:#C88C5E; --champagne:#FDF1E7;
 --bg:#FDF9FA; --surface:#FFFFFF; --subtle:#F8EFF2; --low:#FBF4F6; --line:#EADAE0; --line-soft:#F2E5EA;
 --text:#241019; --muted:#5C4450; --green:#2E7D5B; --green-bg:#E9F5EF; --amber:#9A6A12; --amber-bg:#FDF3E0;
 --red:#A32C3F; --red-bg:#FBEAED; --radius:18px; --shadow:0 6px 20px rgba(107,33,69,.055);
 --shadow-sm:0 2px 8px rgba(107,33,69,.05);
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--text);font-family:"Segoe UI",Tahoma,"Noto Sans Arabic","Noto Naskh Arabic",Arial,sans-serif;
 font-size:15px;line-height:1.7;-webkit-font-smoothing:antialiased;
 font-language-override:"ENG";font-variant-numeric:lining-nums;font-feature-settings:"lnum" 1,"tnum" 1}
a{color:var(--maroon);text-decoration:none}
h1,h2,h3,h4{margin:0;font-weight:800;color:var(--maroon-dark);letter-spacing:0}
h1{font-size:24px;line-height:1.35;color:var(--maroon-dark)}
h2{font-size:18px;line-height:1.4}
h3{font-size:15.5px;line-height:1.5}
p{margin:0 0 8px}
.wrap{max-width:1560px;margin:0 auto;padding:0 26px 90px}
.content{flex:1 1 auto;min-width:0;max-width:none;padding:0 26px 90px}
.muted{color:var(--muted)}
.small{font-size:13px}
.tiny{font-size:12px}
.num{font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.row.between{justify-content:space-between}
.spacer{flex:1}
.ic{flex:0 0 auto}

/* header */
.topbar{background:var(--surface);border-bottom:1px solid var(--line-soft);position:relative;z-index:20}
.banner{position:relative;background:linear-gradient(100deg,var(--maroon) 0%,#8C3358 48%,var(--rose) 100%);
 color:#fff;overflow:hidden;border-bottom:2px solid rgba(200,140,94,.45)}
.banner .inner{max-width:1560px;margin:0 auto;padding:16px 26px;display:flex;align-items:center;gap:16px}
.banner .glow{position:absolute;inset:0;background:radial-gradient(620px 130px at 88% 0%,rgba(255,255,255,.20),transparent 72%)}
.brandlogo{height:56px;width:auto;filter:drop-shadow(0 3px 8px rgba(0,0,0,.18))}
.banner .words{display:flex;flex-direction:column;gap:1px;position:relative}
.banner .words b{font-size:19px;letter-spacing:.3px;line-height:1.3}
.banner .words span{font-size:12.5px;opacity:.9}
.banner .tagline{margin-inline-start:auto;text-align:right;font-size:10.5px;letter-spacing:2.6px;opacity:.8;position:relative}

/* side menu */
.shell{display:flex;align-items:flex-start;gap:0;max-width:1560px;margin:0 auto}
.side{width:216px;flex:0 0 216px;position:sticky;top:0;align-self:flex-start;background:var(--surface);
 border-inline-end:1px solid var(--line-soft);border-radius:0 0 20px 20px;padding:14px 12px;min-height:calc(100vh - 64px);
 box-shadow:var(--shadow-sm)}
.side .cap{font-size:11px;font-weight:800;color:var(--muted);padding:2px 12px 10px;letter-spacing:.6px}
.side a{display:flex;align-items:center;gap:11px;padding:11px 12px;border-radius:13px;color:var(--muted);
 font-weight:700;font-size:13.5px;margin-bottom:3px;border:1px solid transparent;transition:background .15s,color .15s}
.side a.on{color:#fff;background:var(--maroon);border-color:var(--maroon);box-shadow:0 4px 12px rgba(107,33,69,.22)}
.side a:hover{background:var(--low);color:var(--maroon)}
.side a.on:hover{background:var(--maroon-dark);color:#fff}
.side .lbl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@media(max-width:900px){
 .side{width:64px;flex:0 0 64px;padding:10px 6px;border-radius:0;box-shadow:none}
 .side .lbl,.side .cap{display:none}
 .side a{justify-content:center;padding:12px 0}
}

/* patients list: table-like rows on wide screens */
.prow{display:grid;grid-template-columns:46px minmax(190px,1.6fr) 150px 84px 132px 158px 112px;gap:12px;align-items:center}
.prow .av{width:44px;height:44px;border-radius:14px;background:var(--blush);display:grid;place-items:center;color:var(--maroon)}
.prow .nm b{font-size:15px}
.prow .ph,.prow .ag,.prow .fl,.prow .lv{font-size:13px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.prow .mt{display:none}
.phead{display:grid;grid-template-columns:46px minmax(190px,1.6fr) 150px 84px 132px 158px 112px;gap:12px;
 padding:0 16px 6px;font-size:12px;font-weight:800;color:var(--muted)}
@media(max-width:1000px){
 .phead{display:none}
 .prow{grid-template-columns:46px 1fr auto;gap:10px}
 .prow .ph,.prow .ag,.prow .fl,.prow .lv{display:none}
 .prow .mt{display:block}
}

.prow-doc,.prow-doc-head{grid-template-columns:46px minmax(170px,1.4fr) 118px 122px 78px minmax(120px,1fr) auto}
.prow .sp,.prow .wd{font-size:13px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@media(max-width:1100px){
 .prow-doc{grid-template-columns:46px 1fr auto;row-gap:6px}
 .prow-doc .sp,.prow-doc .ph,.prow-doc .pc,.prow-doc .wd{display:none}
 .prow-doc .mt{display:block}
}

/* bookings bar */
.apptbar{background:var(--blush);border-top:1px solid var(--line-soft)}
.apptbar .inner{max-width:1560px;margin:0 auto;padding:10px 26px;display:flex;gap:16px;justify-content:space-between;align-items:center;flex-wrap:wrap;
 font-size:13px;color:var(--on-blush)}
.apptbar b{color:var(--maroon)}

/* page */
.page{padding-top:20px}
.pagehead{display:flex;align-items:baseline;gap:12px;margin-bottom:16px;flex-wrap:wrap}
.pagehead .sub{color:var(--muted);font-size:12.5px}
.greet{background:linear-gradient(120deg,var(--champagne),var(--rose-silk));border:1px solid var(--line-soft);
 border-radius:20px;padding:18px 20px;margin-bottom:16px}
.greet h1{font-size:20px}
.greet .date{color:var(--muted);font-size:12.5px;margin-top:3px}
.greet .row.between{justify-content:flex-start;flex-wrap:wrap}

/* cards */
.card{background:var(--surface);border:1px solid var(--line-soft);border-radius:var(--radius);box-shadow:var(--shadow);
 padding:18px 20px;margin-bottom:16px}
.card.tight{padding:12px 14px}
.card h2,.card h3{margin-bottom:10px}
.grid{display:grid;gap:14px}
.g2{grid-template-columns:repeat(2,minmax(0,1fr))}
.g3{grid-template-columns:repeat(3,minmax(0,1fr))}
.g4{grid-template-columns:repeat(4,minmax(0,1fr))}
.g5{grid-template-columns:repeat(5,minmax(0,1fr))}
@media(max-width:980px){.g4,.g5{grid-template-columns:repeat(2,minmax(0,1fr))}.g3{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:640px){.g2,.g3,.g4,.g5{grid-template-columns:1fr}}

/* counters */
.stat{background:var(--surface);border:1px solid var(--line-soft);border-radius:17px;padding:14px 16px;box-shadow:var(--shadow);
 display:flex;align-items:center;gap:13px;transition:border-color .15s,transform .15s}
.stat:hover{border-color:var(--rose-bright);transform:translateY(-1px)}
.stat .icbox{width:44px;height:44px;border-radius:14px;display:grid;place-items:center;background:var(--blush);color:var(--maroon)}
.stat .v{font-size:23px;font-weight:800;color:var(--maroon-dark);line-height:1.2}
.stat .l{font-size:12.5px;color:var(--muted);font-weight:600}
.stat.gold .icbox{background:var(--champagne);color:var(--gold)}
.stat.rose .icbox{background:var(--rose-silk);color:var(--rose)}

/* quick actions */
.qa{display:flex;flex-wrap:wrap;gap:12px;justify-content:flex-start;align-items:stretch}
.qa a{flex:1 1 132px;max-width:190px;background:var(--surface);border:1px solid var(--line-soft);border-radius:17px;padding:14px 12px;
 text-align:center;color:var(--text);font-weight:700;font-size:12.5px;box-shadow:var(--shadow-sm);display:block;
 transition:border-color .15s,transform .15s,box-shadow .15s}
.qa a .icbox{width:42px;height:42px;border-radius:14px;display:grid;place-items:center;margin:0 auto 9px;background:var(--blush);color:var(--maroon)}
.qa a:hover{transform:translateY(-2px);border-color:var(--rose-bright);box-shadow:var(--shadow)}
.qa a.on{border-color:var(--maroon);background:var(--blush)}
.qa a.on .icbox{background:var(--maroon);color:#fff}

/* tabs and chips */
.tabrow{display:flex;gap:8px;overflow-x:auto;padding:4px 2px 12px;scrollbar-width:none}
.tabrow::-webkit-scrollbar{display:none}
.tab{white-space:nowrap;padding:8px 15px;border-radius:999px;border:1px solid var(--line);background:var(--surface);
 color:var(--muted);font-weight:700;font-size:12.5px;transition:background .15s,color .15s,border-color .15s}
.tab:hover{border-color:var(--rose-bright);color:var(--maroon)}
.tab.on{background:var(--maroon);border-color:var(--maroon);color:#fff}

/* buttons */
.btn{display:inline-flex;align-items:center;gap:7px;border-radius:12px;border:1px solid var(--line);
 background:var(--surface);color:var(--maroon);font-weight:700;font-size:13px;padding:9px 15px;cursor:pointer;
 font-family:inherit;text-decoration:none;transition:background .15s,border-color .15s,box-shadow .15s}
.btn:hover{background:var(--low);border-color:var(--rose-bright)}
.btn.primary{background:var(--maroon);border-color:var(--maroon);color:#fff}
.btn.primary:hover{background:var(--maroon-dark);box-shadow:0 4px 12px rgba(107,33,69,.20)}
.btn.rose{background:var(--rose);border-color:var(--rose);color:#fff}
.btn.ghost{background:transparent}
.btn.danger{color:var(--red);border-color:#F0CDD3;background:var(--red-bg)}
.btn.danger:hover{background:#F7DCE1}
.btn.sm{padding:6px 11px;font-size:12px;border-radius:10px}
.btn.icononly{padding:8px;border-radius:11px}
.btn:disabled{opacity:.5;cursor:not-allowed}

/* pills */
.pill{display:inline-flex;align-items:center;gap:5px;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:800}
.pill.confirmed{background:#EAF3EE;color:#2E7D5B}
.pill.waiting{background:var(--amber-bg);color:var(--amber)}
.pill.completed{background:var(--blush);color:var(--maroon)}
.pill.cancelled{background:var(--red-bg);color:var(--red)}
.pill.pending{background:#EEF1FB;color:#3B4C99}
.pill.gray{background:var(--subtle);color:var(--muted)}
.pill.gold{background:var(--champagne);color:var(--gold)}

/* tables */
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{text-align:right;font-size:12px;color:var(--muted);font-weight:800;padding:11px 13px;background:var(--low);
 border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:12px 13px;border-bottom:1px solid var(--line-soft);vertical-align:middle;line-height:1.6}
tr:last-child td{border-bottom:none}
tbody tr{transition:background .12s}
tbody tr:hover{background:var(--low)}
.tbl-wrap{overflow-x:auto;border:1px solid var(--line-soft);border-radius:14px}
.tbl-wrap table{border-radius:14px}

/* forms */
label.f{display:block;font-size:12.5px;font-weight:700;color:var(--muted);margin:0 0 6px}
input[type=text],input[type=password],input[type=number],input[type=date],input[type=tel],input[type=file],select,textarea{
 width:100%;padding:11px 13px;border:1px solid var(--line);border-radius:12px;background:var(--surface);color:var(--text);
 font-family:inherit;font-size:13.5px;transition:border-color .15s,box-shadow .15s}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--rose);box-shadow:0 0 0 3px rgba(194,100,128,.18)}
textarea{min-height:86px;resize:vertical}
.field{margin-bottom:14px}
.formgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:0 16px}
.switch{display:flex;align-items:center;gap:8px;font-size:13px}
input[type=checkbox]{width:17px;height:17px;accent-color:var(--maroon)}

/* appointment cards */
.appt{border:1px solid var(--line-soft);border-radius:15px;padding:12px 14px;background:var(--surface);margin-bottom:10px;
 transition:border-color .15s,box-shadow .15s}
.appt:hover{border-color:var(--rose-bright);box-shadow:var(--shadow-sm)}
.appt .top{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
.appt .name{flex:0 1 auto;min-width:110px;font-weight:800;color:var(--maroon-dark)}
.appt .meta{font-size:12.5px;color:var(--muted);margin-top:4px}
.appt .row{gap:6px;flex-wrap:wrap}
.appt .btn{padding:6px 10px;font-size:12px;border-radius:11px}
.appt .pill{padding:4px 9px;font-size:11.5px}
.appt .iconbtn{padding:5px 7px}
.appt .acts{display:grid;grid-template-columns:repeat(auto-fit,minmax(74px,1fr));gap:6px;align-items:center;margin-top:10px}
.appt .acts form{display:block;margin:0}
.appt .acts .btn{width:100%;justify-content:center;padding:6px 4px}
@media(max-width:700px){.appt .acts{grid-template-columns:repeat(auto-fit,minmax(88px,1fr))}}
.appt.request{border-color:#C9D2F2;background:#F8FAFF}

/* misc */
.empty{text-align:center;color:var(--muted);padding:28px 12px;font-size:13px;border:1px dashed var(--line);border-radius:16px;background:var(--low)}
.empty .icbox{width:52px;height:52px;border-radius:16px;background:var(--surface);border:1px solid var(--line-soft);
 display:grid;place-items:center;margin:0 auto 10px;color:var(--rose)}
.fab{position:fixed;inset-inline-start:26px;bottom:26px;width:56px;height:56px;border-radius:50%;background:var(--maroon);
 color:#fff;display:grid;place-items:center;box-shadow:0 10px 24px rgba(107,33,69,.30);border:none;cursor:pointer;z-index:30;
 transition:background .15s,transform .15s}
.fab:hover{background:var(--maroon-dark);transform:translateY(-2px)}
.toast{position:fixed;bottom:28px;left:50%;transform:translateX(-50%) translateY(20px);background:var(--green);color:#fff;
 padding:11px 20px;border-radius:999px;font-weight:700;font-size:13px;opacity:0;transition:.28s;z-index:60;pointer-events:none;
 display:flex;align-items:center;gap:8px;box-shadow:0 10px 24px rgba(46,125,91,.28)}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
details.card summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:8px;font-weight:800;color:var(--maroon-dark)}
details.card summary::-webkit-details-marker{display:none}
details.card summary .chev{margin-inline-start:auto;transition:.2s}
details.card[open] summary .chev{transform:rotate(-90deg)}
.kv{display:grid;grid-template-columns:auto 1fr;gap:7px 16px;font-size:13px}
.kv dt{color:var(--muted);font-size:12.5px}
.kv dd{margin:0;font-weight:600}
.section-title{display:flex;align-items:center;gap:8px;margin:18px 0 11px;font-weight:800;color:var(--maroon-dark);font-size:14px}
.section-title:before{content:"";width:5px;height:16px;border-radius:3px;background:var(--rose);display:inline-block}
.hint{background:var(--low);border:1px dashed var(--line);border-radius:14px;padding:11px 13px;font-size:12.5px;color:var(--muted)}
.bar{height:8px;border-radius:99px;background:var(--subtle);overflow:hidden}
.bar > i{display:block;height:100%;background:linear-gradient(90deg,var(--rose),var(--maroon))}
.stars{color:var(--gold);letter-spacing:1px}
.split{display:grid;grid-template-columns:2.4fr 1fr;gap:16px}
.apptlist{display:grid;grid-template-columns:repeat(auto-fill,minmax(400px,1fr));gap:10px;align-items:start}
@media(max-width:1100px){.apptlist{grid-template-columns:1fr}}
@media(max-width:980px){.split{grid-template-columns:1fr}}
.login-wrap{max-width:430px;margin:6vh auto 40px;padding:0 16px}
.login-card{background:var(--surface);border:1px solid var(--line-soft);border-radius:22px;box-shadow:0 18px 44px rgba(107,33,69,.10);padding:22px}
.login-banner{width:100%;border-radius:16px;display:block;margin-bottom:16px}
.err{background:var(--red-bg);color:var(--red);border-radius:12px;padding:10px 13px;font-size:12.5px;font-weight:700;margin-bottom:10px}
.ok{background:var(--green-bg);color:var(--green);border-radius:12px;padding:10px 13px;font-size:12.5px;font-weight:700;margin-bottom:10px}
.modal-bg{position:fixed;inset:0;background:rgba(38,17,26,.42);display:grid;place-items:center;z-index:50;padding:18px}
.modal{background:var(--surface);border-radius:20px;max-width:640px;width:100%;padding:20px;max-height:88vh;overflow:auto;
 box-shadow:0 24px 60px rgba(38,17,26,.28)}

/* ================== AuraOB page construction (approved visual reference) ==================
   Same blocks, same spacing and type scale as the AuraOB local program, mirrored for Arabic
   RTL and keeping the Candles maroon/cream identity. */
:root{
 --bg:#F4F1EC; --surface:#FFFFFF; --line:#E7E0D6; --line-soft:#EFE7DC; --low:#FCFAF7; --subtle:#F7F1E8;
 --text:#231B1B; --muted:#6E6363;
 --maroon:#6B2145; --maroon-dark:#42122B; --blush:#F6EDE9; --on-blush:#42122B;
 --rose:#A94A6B; --rose-bright:#D8A0B3; --rose-silk:#F7E7EC;
 --gold:#C39B3E; --champagne:#FBF1DE;
 --radius:14px; --shadow:0 1px 2px rgba(50,30,30,.04); --shadow-sm:0 1px 2px rgba(50,30,30,.04);
}
body{font-size:14.5px;line-height:1.65;font-family:"Segoe UI",Tahoma,"Noto Sans Arabic",Arial,sans-serif}
h1{font-size:19px;font-weight:700;color:var(--text)}
h2{font-size:15px;font-weight:700;color:var(--text)}
h3{font-size:14px;font-weight:600;color:var(--text)}
.app{display:flex;min-height:100vh;align-items:stretch}
.main{flex:1 1 auto;min-width:0;display:flex;flex-direction:column}

/* ---- sidebar: dark burgundy, grouped nav, gold active edge (right side in RTL) ---- */
.side{width:248px;flex:0 0 248px;background:linear-gradient(180deg,var(--maroon),var(--maroon-dark));
 color:#F3E9DF;display:flex;flex-direction:column;padding:20px 14px 14px;position:sticky;top:0;height:100vh;
 border:none;border-radius:0;box-shadow:none;min-height:0;margin:0}
.side .brand{display:flex;align-items:center;gap:11px;padding:0 6px 16px;border-bottom:1px solid rgba(255,255,255,.13)}
.side .mark{width:44px;height:44px;flex:0 0 44px;border-radius:11px;background:#fff;border:1.5px solid var(--gold);
 display:grid;place-items:center;overflow:hidden}
.side .mark img{width:100%;height:100%;object-fit:contain;padding:2px}
.side .brand b{display:block;font-size:14.5px;font-weight:700;color:#fff;letter-spacing:.2px;line-height:1.3}
.side .brand span{display:block;font-size:10.5px;color:#C9B7AE;margin-top:3px}
.side .nav{margin-top:12px;display:flex;flex-direction:column;gap:2px;overflow-y:auto;flex:1}
.side .grp{font-size:10px;letter-spacing:.12em;color:#A08D87;padding:12px 12px 6px;font-weight:700}
.side a{display:flex;align-items:center;gap:11px;padding:9px 12px;border-radius:9px;color:#E9DCD2;
 font-weight:600;font-size:13.5px;white-space:nowrap;border:none;margin:0;background:transparent;box-shadow:none}
.side a:hover{background:rgba(255,255,255,.07);color:#fff}
.side a.on{background:rgba(255,255,255,.12);color:#fff;box-shadow:inset -3px 0 0 var(--gold)}
.side a.on .ic{color:var(--gold)}
.side .foot{margin-top:10px;border-top:1px solid rgba(255,255,255,.13);padding-top:12px;display:flex;align-items:center;gap:10px}
.side .foot .av{width:34px;height:34px;flex:0 0 34px;border-radius:50%;background:#EADFC4;color:var(--maroon);
 display:grid;place-items:center;font-weight:800;font-size:12px}
.side .foot b{font-size:12.5px;display:block;color:#fff;line-height:1.3}
.side .foot span{font-size:10.5px;color:#C9B7AE}
.side .foot a.out{margin-inline-start:auto;color:#E9DCD2;padding:7px;border-radius:8px;display:grid;place-items:center}
.side .foot a.out:hover{background:rgba(255,255,255,.1);color:#fff}
@media(max-width:900px){
 .side{width:64px;flex:0 0 64px;padding:14px 6px 10px}
 .side .brand{padding:0 0 12px;justify-content:center}
 .side .mark{width:36px;height:36px;flex:0 0 36px}
 .side .brand b,.side .brand span,.side .grp,.side .lbl,.side .foot b,.side .foot span{display:none}
 .side a{justify-content:center;padding:11px 0}
 .side .foot{justify-content:center}
 .side .foot a.out{margin:0}
}

/* ---- one full-width top bar with the page title ---- */
.top{height:66px;background:#fff;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:16px;
 padding:0 26px;position:sticky;top:0;z-index:20}
.top h1{font-size:18px;font-weight:700;margin:0;line-height:1.3}
.top .crumb{font-size:12px;color:var(--muted);margin-top:2px}
.topact{margin-inline-start:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.body{padding:22px 26px 44px;display:flex;flex-direction:column;gap:16px;min-width:0}
.body>*{margin-bottom:0}

/* ---- cards ---- */
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow);
 padding:16px 18px;margin-bottom:0}
.card.tight{padding:12px 14px}
.card>h2:first-child,.card>h3:first-child{margin:-16px -18px 14px;padding:13px 18px;border-bottom:1px solid var(--line);
 background:#FCFAF7;border-radius:14px 14px 0 0;font-size:14px;font-weight:700;display:flex;align-items:center;gap:8px}
.card.tight>h2:first-child,.card.tight>h3:first-child{margin:-12px -14px 12px;padding:11px 14px}
.card h2,.card h3{margin-bottom:10px}
details.card>summary{margin:-16px -18px 0;padding:13px 18px;border-bottom:1px solid transparent}
details.card[open]>summary{border-bottom-color:var(--line);background:#FCFAF7;border-radius:14px 14px 0 0;margin-bottom:14px}
.greet{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin-bottom:0;box-shadow:var(--shadow)}
.greet h1{font-size:18px;font-weight:700}
.greet .date{font-size:12px;color:var(--muted);margin-top:3px}
.greet .row.between{justify-content:space-between;width:100%}
@media(max-width:900px){.qa{grid-template-columns:repeat(2,minmax(0,1fr))}.appt .acts{grid-template-columns:repeat(3,minmax(0,1fr))}}

/* ---- stat cards: small label, big figure, gold edge ---- */
.stat{background:#fff;border:1px solid var(--line);border-radius:14px;padding:15px 17px;box-shadow:var(--shadow);
 display:flex;align-items:center;gap:12px;position:relative;overflow:hidden;transform:none}
.stat:hover{transform:none;border-color:var(--line)}
.stat:before{content:"";position:absolute;inset-inline-start:0;top:0;bottom:0;width:4px;background:var(--gold)}
.stat.gold:before{background:var(--gold)}
.stat.rose:before{background:var(--rose)}
.stat>div:last-child{display:flex;flex-direction:column-reverse;gap:5px;min-width:0}
.stat .v{font-size:26px;font-weight:700;color:var(--text);line-height:1.1}
.stat .l{font-size:11.5px;font-weight:600;color:var(--muted);letter-spacing:.03em}
.stat .icbox{order:2;margin-inline-start:auto;width:34px;height:34px;border-radius:9px;background:#FCFAF7;
 border:1px solid var(--line);color:var(--muted);display:grid;place-items:center}
.stat.gold .icbox,.stat.rose .icbox{background:#FCFAF7;color:var(--muted)}

/* ---- quick actions: bordered tiles, icon on the reading edge ---- */
.qa{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;justify-content:stretch;align-items:stretch}
.qa a{display:flex;align-items:center;gap:9px;text-align:start;background:#FCFAF7;border:1px solid var(--line);
 border-radius:11px;padding:12px 13px;font-size:12.5px;font-weight:600;color:var(--text);box-shadow:none;
 max-width:none;flex:none;transform:none;white-space:nowrap}
.qa a .icbox{width:30px;height:30px;flex:0 0 30px;border-radius:8px;margin:0;background:#fff;border:1px solid var(--line);color:var(--maroon)}
.qa a:hover{background:#F7F1E8;border-color:var(--gold);transform:none;box-shadow:none}
.qa a.on{background:var(--maroon);border-color:var(--maroon);color:#fff}
.qa a.on .icbox{background:rgba(255,255,255,.14);border-color:rgba(255,255,255,.2);color:#fff}

/* ---- tabs as chips, page tabs underlined ---- */
.tabrow{display:flex;gap:8px;overflow-x:auto;padding:0 0 14px;scrollbar-width:none}
.tab{padding:7px 13px;border-radius:20px;border:1px solid var(--line);background:#fff;color:var(--muted);
 font-weight:600;font-size:12px;white-space:nowrap}
.tab:hover{border-color:var(--rose-bright);color:var(--maroon)}
.tab.on{background:var(--maroon);border-color:var(--maroon);color:#F8EFE3}

/* ---- buttons ---- */
.btn{border-radius:9px;padding:8px 14px;font-size:12.5px;font-weight:600;gap:7px;color:var(--text);
 border:1px solid var(--line);background:#fff;box-shadow:none}
.btn:hover{background:#FBF7F1;border-color:var(--line)}
.btn.primary{background:var(--maroon);border-color:var(--maroon);color:#F8EFE3}
.btn.primary:hover{background:#7A2740;box-shadow:none}
.btn.rose{background:var(--rose);border-color:var(--rose);color:#fff}
.btn.gold{background:var(--gold);border-color:#B08C33;color:#3A2410}
.btn.ghost{background:transparent}
.btn.danger{color:#A93A3A;border-color:#EFD2D2;background:#FBEAEA}
.btn.danger:hover{background:#F7DEDE}
.btn.sm{padding:6px 11px;font-size:12px;border-radius:8px}
.btn.icononly{padding:7px;border-radius:9px}

/* ---- pills ---- */
.pill{font-size:11px;padding:3px 9px;border-radius:20px;font-weight:600;border:1px solid var(--line);background:#FBF8F3;color:var(--muted)}
.pill.confirmed{background:#EAF4EE;border-color:#CFE6D8;color:#2E7D4F}
.pill.waiting{background:#FBF1DE;border-color:#F0DFBC;color:#8A6314}
.pill.completed{background:var(--blush);border-color:#E6D3CB;color:var(--maroon)}
.pill.cancelled{background:#FBEAEA;border-color:#F0CFCF;color:#A93A3A}
.pill.pending{background:#F0EDF7;border-color:#DDD6EC;color:#54407F}
.pill.gray{background:#F7F1E8;color:var(--muted)}
.pill.gold{background:var(--champagne);border-color:#EADFC4;color:#8A6314}

/* ---- tables ---- */
table{font-size:13px}
th{text-align:right;font-size:11px;letter-spacing:.05em;color:#8A7E7E;font-weight:700;padding:11px 14px;
 background:#FCFAF7;border-bottom:1px solid var(--line);white-space:normal}
td{padding:12px 14px;border-bottom:1px solid #F3EDE5;font-size:13px;vertical-align:middle;line-height:1.55}
tbody tr:last-child td{border-bottom:none}
tbody tr:hover{background:#FDFBF7}
.tbl-wrap{border:1px solid var(--line);border-radius:12px;overflow-x:auto;overflow-y:hidden}
.tbl-wrap table{border-radius:12px}

/* ---- forms ---- */
.field{margin-bottom:14px}
label.f{font-size:11px;letter-spacing:.05em;color:#8A7E7E;font-weight:700;margin-bottom:6px}
input[type=text],input[type=password],input[type=number],input[type=date],input[type=tel],input[type=file],select,textarea{
 padding:9px 12px;border:1px solid var(--line);border-radius:9px;background:#FCFAF7;font-size:13px}
input:focus,select:focus,textarea:focus{border-color:var(--gold);background:#fff;box-shadow:0 0 0 3px rgba(195,155,62,.15)}
.formgrid{gap:0 14px}

/* ---- appointment cards ---- */
.appt{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin-bottom:10px}
.appt:hover{border-color:var(--rose-bright);box-shadow:none}
.appt .name{font-size:13.5px;font-weight:700}
.appt .meta{font-size:12px;color:var(--muted)}
.appt .acts{grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.appt .acts .btn{border-radius:8px}
.appt.request{border-color:#DDD6EC;background:#FBFAFE}

/* ---- lists and rows ---- */
.phead{font-size:11px;letter-spacing:.05em;color:#8A7E7E;font-weight:700;padding:11px 16px;
 background:#FCFAF7;border-bottom:1px solid var(--line);border-radius:12px 12px 0 0;margin-bottom:0}
.prow{border-bottom:1px solid #F3EDE5;padding:11px 16px}
.prow:hover{background:#FDFBF7}
.prow .av{width:38px;height:38px;border-radius:11px}
.prow .nm b{font-size:13.5px}

/* ---- misc ---- */
.section-title{font-size:12px;letter-spacing:.05em;color:#8A7E7E;font-weight:700;margin:16px 0 10px;gap:8px}
.section-title:before{width:4px;height:14px;background:var(--gold);border-radius:2px}
.kv{gap:8px 16px}
.kv dt{font-size:11px;color:#8A7E7E;letter-spacing:.03em}
.kv dd{font-size:13px;font-weight:600}
.empty{border:1px solid var(--line);background:#FCFAF7;border-radius:12px;padding:32px 16px;font-size:13px;color:#8A7E7E}
.empty .icbox{background:#fff;border:1px solid var(--line);border-radius:11px;color:var(--maroon)}
.hint{background:#FCFAF7;border:1px solid var(--line);border-radius:11px;font-size:12px;color:var(--muted)}
.apptbar{background:#FCFAF7;border-top:none;border-bottom:1px solid var(--line)}
.apptbar .inner{padding:10px 26px;font-size:12.5px}
.split{gap:16px}
.apptlist{gap:12px}
.login-wrap{max-width:430px}
.login-card{border:1px solid var(--line);border-radius:14px;box-shadow:0 10px 30px rgba(50,30,30,.08)}
.err,.ok{border-radius:9px;font-size:12px;font-weight:600}
.toast{border-radius:10px;font-size:12.5px}

/* floating add button sits on the far side, clear of the sidebar user card */
.fab{inset-inline-start:auto;inset-inline-end:26px;bottom:26px}
/* a single session/record row fills the row instead of sitting in a narrow column */
.apptlist>.card:only-child{grid-column:1/-1}
/* file inputs: Arabic button + chosen file name */
.filefield{display:inline-flex;align-items:center;gap:10px;flex-wrap:wrap}
.filefield input[type=file]{position:absolute;width:1px;height:1px;opacity:0;overflow:hidden}
.filefield label.btn{cursor:pointer;margin:0}
.filefield .fname{font-size:12px;color:var(--muted)}
/* date fields read 2026-12-30 whatever the browser locale */
.datefield{position:relative;display:inline-flex;align-items:center;gap:6px;width:100%}
.datefield .dtext{width:100%;font-variant-numeric:tabular-nums;letter-spacing:.3px}
.datefield .dpickwrap{position:relative;flex:0 0 34px;width:34px;height:34px}
.datefield .dicon{position:absolute;inset:0;display:grid;place-items:center;color:var(--muted);
 border:1px solid var(--line);border-radius:9px;background:#FCFAF7;pointer-events:none}
.datefield .dpick{position:absolute;inset:0;width:100%;height:100%;opacity:0;cursor:pointer;border:0;padding:0}
/* state pills read clearly at table size */
td .pill,th .pill{font-size:11.5px;padding:4px 11px}
/* forms inside a card keep a calm 4-column rhythm */
.card .formgrid{grid-template-columns:repeat(auto-fill,minmax(260px,1fr))}
@media print{
 .side,.top,.apptbar,.fab,.noprint{display:none !important}
 .body{padding:0}
 body{background:#fff}
 .card{border:none;box-shadow:none}
}

"""

# ---------------------------------------------------------------- shell
TABS = [
    ("/dashboard", "الرئيسية", "home", "HOME"),
    ("/appointments", "الحجوزات", "calendar", "APPOINTMENTS"),
    ("/patients", "المرضى", "patients", "PATIENTS"),
    ("/services", "الخدمات", "services", "SERVICES"),
    ("/reports", "التقارير", "reports", "SESSIONS"),
    ("/settings", "إعدادات", "settings", "SETTINGS"),
]

def toast(msg):
    if not msg:
        return ""
    return f'<div class="toast show" id="toast">{icon("check",16)}<span>{esc(msg)}</span></div>'

_DATE_RX = re.compile(r'<input type="date"([^>]*)>')

def _datefields(html_str):
    """Dates read 2026-12-30 whatever the browser locale is: a text field carries the value,
    and the calendar button opens the native picker for the same field."""
    def rep(m):
        attrs = m.group(1)
        name = re.search(r'name="([^"]*)"', attrs)
        val = re.search(r'value="([^"]*)"', attrs)
        req = " required" if "required" in attrs else ""
        v = val.group(1) if val else ""
        return ('<span class="datefield">'
                '<input type="text" class="dtext" name="%s" value="%s" placeholder="YYYY-MM-DD"'
                ' inputmode="numeric" maxlength="10" pattern="\\d{4}-\\d{2}-\\d{2}" autocomplete="off"%s>'
                '<span class="dpickwrap"><input type="date" class="dpick" value="%s" tabindex="-1" aria-hidden="true">'
                '<span class="dicon">%s</span></span></span>'
                % (name.group(1) if name else "", v, req, v, icon("calendar", 16)))
    return _DATE_RX.sub(rep, html_str)

_FILE_RX = re.compile(r'<input type="file"([^>]*)>')
_FILE_N = [0]

def _filefields(html_str):
    """Every file input gets an Arabic button and a line with the chosen file name."""
    def rep(m):
        _FILE_N[0] += 1
        fid = "ff%d" % _FILE_N[0]
        return ('<span class="filefield"><input type="file" id="%s"%s>'
                '<label for="%s" class="btn sm">اختر صورة</label>'
                '<span class="fname">لم يتم اختيار ملف</span></span>' % (fid, m.group(1), fid))
    return _FILE_RX.sub(rep, html_str)

def layout(title, body, user=None, active="", appt_bar="", fab=None, subtitle="", actions="", extra_head="", msg="", banner=""):
    tabs_html = ""
    if user:
        import auth
        need = {"APPOINTMENTS": "APPOINTMENTS", "PATIENTS": "PATIENTS", "SERVICES": "SERVICES_DEPARTMENTS",
                "SESSIONS": "FINANCIAL_REPORTS"}
        made = {}
        for href, label, ic, key in TABS:
            if key == "SETTINGS" and user["roleKey"] != "ADMIN" and not user.get("canManageSettings"):
                continue
            if key in need and not auth.can(user, need[key]):
                continue
            on = " on" if key == active else ""
            made[key] = f'<a class="{on.strip()}" href="{href}" title="{label}">{icon(ic,19)}<span class="lbl">{label}</span></a>'
        groups = [("العمليات", ["HOME", "APPOINTMENTS", "PATIENTS"]),
                  ("الإدارة", ["SERVICES", "SESSIONS", "SETTINGS"])]
        nav = ""
        for gname, keys in groups:
            items = "".join(made.pop(k, "") for k in keys)
            if items:
                nav += f'<div class="grp">{gname}</div>{items}'
        nav += "".join(made.values())
        uname = user.get("displayName") or user.get("username") or ""
        urole = auth.ROLES.get(user["roleKey"], user["roleKey"])
        initials = "".join(w[0] for w in uname.split()[:2]) or "•"
        tabs_html = ('<aside class="side">'
                     '<div class="brand"><div class="mark"><img src="/static/ic_launcher_logo.png" alt="Candles Clinics"></div>'
                     '<div><b>Candles Clinics</b><span>عيادة التجميل والليزر</span></div></div>'
                     f'<div class="nav">{nav}</div>'
                     f'<div class="foot"><div class="av">{esc(initials)}</div><div><b>{esc(uname)}</b><span>{esc(urole)}</span></div>'
                     f'<a class="out" href="/logout" title="تسجيل الخروج">{icon("logout",18)}</a></div>'
                     '</aside>')
    body = _datefields(_filefields(body))
    head_actions = f'<div class="topact">{actions}</div>' if actions else ""
    fab_html = ""
    if fab:
        href, label = fab
        fab_html = f'<a class="fab" href="{href}" title="{esc(label)}">{icon("plus",24)}</a>'
    return f"""<!doctype html>
<html dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} — Candles Clinics</title>
<link rel="icon" href="/static/ic_launcher_logo.png">
<style>{CSS}</style>{extra_head}</head>
<body>
<div class="app">
  {tabs_html}
  <div class="main">
    <div class="top">
      <div><h1>{esc(title)}</h1>{f'<div class="crumb">{esc(subtitle)}</div>' if subtitle else ''}</div>
      {head_actions}
    </div>
    {appt_bar}
    <div class="body">
{body}
    </div>
  </div>
</div>
{fab_html}
{toast(msg)}
<script>
document.querySelectorAll('[data-confirm]').forEach(function(f){{
  f.addEventListener('submit', function(e){{
    if(!confirm(f.getAttribute('data-confirm'))) e.preventDefault();
  }});
}});
setTimeout(function(){{var t=document.getElementById('toast'); if(t) t.classList.remove('show');}}, 2400);
document.querySelectorAll('.datefield').forEach(function(w){{
  var t = w.querySelector('.dtext'), p = w.querySelector('.dpick');
  if(!t || !p) return;
  p.addEventListener('change', function(){{ if(p.value) t.value = p.value; }});
  t.addEventListener('input', function(){{ if(/^\d{{4}}-\d{{2}}-\d{{2}}$/.test(t.value)) p.value = t.value; }});
  var b = w.querySelector('.dicon');
  if(b) b.parentElement.addEventListener('click', function(ev){{ if(ev.target.tagName === 'INPUT') return; try{{ p.showPicker(); }}catch(e){{}} }});
}});
document.querySelectorAll('.filefield input[type=file]').forEach(function(i){{
  i.addEventListener('change', function(){{
    var s = i.parentElement.querySelector('.fname');
    if(s) s.textContent = (i.files && i.files.length) ? i.files[0].name : 'لم يتم اختيار ملف';
  }});
}});
</script>
</body></html>"""

_MSG = {}
def set_msg(m):
    _MSG["m"] = m

def request_msg():
    return _MSG.pop("m", "")
