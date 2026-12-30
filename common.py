# -*- coding: utf-8 -*-
"""Bits every page shares: who may open it, the appointments bar under the header,
and the activity log."""
import os, urllib.parse, time
import db, ui

HERE = os.path.dirname(os.path.abspath(__file__))
MEDIA_DIR = os.path.join(HERE, "data", "media")

def save_upload(ctx, field, prefix):
    item = (getattr(ctx, "files", {}) or {}).get(field)
    if not item:
        return None
    name, data = item
    if not data:
        return None
    ext = os.path.splitext(name or "")[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
        ext = ".png"
    fname = "%s-%d%s" % (prefix, int(time.time() * 1000), ext)
    os.makedirs(MEDIA_DIR, exist_ok=True)
    with open(os.path.join(MEDIA_DIR, fname), "wb") as f:
        f.write(data)
    return "/media/" + fname

def today_mmdd():
    import datetime
    d = datetime.date.today()
    return d.month * 100 + d.day

def header_banner(conn):
    """The banner on top of every page: today's occasion, else the custom banner, else the theme banner."""
    mmdd = today_mmdd()
    occ = db.rows(conn, "SELECT * FROM occasions WHERE isActive=1 ORDER BY sortOrder DESC, id DESC")
    for o in occ:
        f, t = o["fromDay"] or 0, o["toDay"] or 0
        if not f or not t:
            continue
        inside = (f <= mmdd <= t) if f <= t else (mmdd >= f or mmdd <= t)
        if inside and o["bannerImage"]:
            return "/banner/occasion/%d" % o["id"], o["name"]
    custom = db.row(conn, "SELECT * FROM custom_banner WHERE id=1")
    if custom and custom["isEnabled"] and custom["image"]:
        return "/banner/custom", "بانر مخصص"
    ts = db.row(conn, "SELECT * FROM theme_settings WHERE id=1")
    if ts and ts["bannerImage"]:
        return "/banner/theme", "بانر الثيم"
    return "", ""

STATUS_LABEL = {"CONFIRMED": "مؤكد", "WAITING": "في الانتظار", "COMPLETED": "مكتملة", "CANCELLED": "ملغي"}
STATUS_CLASS = {"CONFIRMED": "confirmed", "WAITING": "waiting", "COMPLETED": "completed", "CANCELLED": "cancelled"}
SPECIALTY_LABEL = {"DERMATOLOGY": "جلدية", "LASER": "ليزر", "FILLER": "فيلر وتجميل", "NUTRITION": "تغذية علاجية"}
SPECIALTY_COLOR = {"DERMATOLOGY": "#8B3E6E", "LASER": "#C26480", "FILLER": "#C88C5E", "NUTRITION": "#6B2145"}

def spec_label(key):
    return SPECIALTY_LABEL.get(key, key or "")

def q(s):
    return urllib.parse.quote(str(s or ""))

def go(url, msg=""):
    if msg:
        url += ("&" if "?" in url else "?") + "msg=" + q(msg)
    return url

def redirect(url, msg=""):
    raise Redirect(go(url, msg))

class Redirect(Exception):
    pass

def status_pill(key):
    return f'<span class="pill {STATUS_CLASS.get(key,"gray")}">{ui.esc(STATUS_LABEL.get(key,key))}</span>'

def log(ctx, category, action, target="", details=""):
    u = ctx.user
    db.run(ctx.conn, "INSERT INTO user_activity_logs(actorUserId,actorUsername,actorDisplayName,actorRoleKey,categoryKey,"
                     "actionType,targetTitle,details,timestamp) VALUES(?,?,?,?,?,?,?,?,?)",
           (u["id"] if u else 0, u["username"] if u else "—", u["displayName"] if u else "—",
            u["roleKey"] if u else "—", category, action, target, details, int(time.time() * 1000)))

def need_staff(ctx, page=None):
    if not ctx.user:
        raise Redirect("/login")
    if page and not (ctx.user["roleKey"] == "ADMIN" or _perm(ctx.user, page)):
        raise Redirect("/dashboard?msg=" + q("ليس لديك صلاحية لهذه الصفحة"))
    return ctx.user

def _perm(user, page):
    import auth
    return auth.can(user, page)

def need_admin(ctx):
    if not ctx.user:
        raise Redirect("/login")
    if ctx.user["roleKey"] != "ADMIN" and not ctx.user.get("canManageSettings"):
        raise Redirect("/dashboard?msg=" + q("هذه الصفحة لمدير النظام"))
    return ctx.user

def appt_bar(ctx):
    """The strip on the header's edge: today's counts and the next appointment."""
    conn, user = ctx.conn, ctx.user
    if not user:
        return ""
    start = ui.today_start()
    end = start + 86400000
    where = "a.appointmentDate >= ? AND a.appointmentDate < ?"
    args = [start, end]
    if user["roleKey"] == "DOCTOR" and user.get("linkedDoctorId"):
        where += " AND a.doctorId = ?"
        args.append(user["linkedDoctorId"])
    rows = db.rows(conn, f"SELECT a.*, p.fullName FROM appointments a JOIN patients p ON p.id=a.patientId WHERE {where} ORDER BY a.timeSlot", args)
    total = len(rows)
    done = sum(1 for r in rows if r["statusKey"] == "COMPLETED")
    waiting = sum(1 for r in rows if r["statusKey"] == "WAITING")
    requests = db.one(conn, "SELECT count(*) FROM appointments WHERE statusKey='WAITING' AND notes LIKE 'طلب حجز%'") or 0
    nxt = next((r for r in rows if r["statusKey"] in ("CONFIRMED", "WAITING")), None)
    parts = [f'<span>{ui.icon("calendar",15)} مواعيد اليوم <b>{ui.num(total)}</b></span>',
             f'<span>مكتملة <b>{ui.num(done)}</b></span>',
             f'<span>في الانتظار <b>{ui.num(waiting)}</b></span>']
    if requests and user["roleKey"] in ("ADMIN", "SECRETARY"):
        parts.append(f'<a href="/appointments/requests" style="color:#3B4C99;font-weight:800">{ui.icon("bell",15)} حجوزات البرنامج <b>{ui.num(requests)}</b></a>')
    if nxt:
        parts.append(f'<span class="muted">التالي: <b>{ui.esc(nxt["fullName"])}</b> — {ui.esc(nxt["timeSlot"])}</span>')
    return f'<div class="apptbar"><div class="inner">{"".join(parts)}</div></div>'

def page(ctx, title, body, active="", fab=None, subtitle="", actions="", msg=""):
    bar = appt_bar(ctx) if ctx.user else ""
    banner, banner_name = header_banner(ctx.conn)
    return ui.layout(title, body, ctx.user, active, bar, fab, subtitle, actions, msg=msg or ctx.msg, banner=banner)

def toast(msg):
    return ui.toast(msg)
