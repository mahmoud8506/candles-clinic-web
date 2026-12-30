# -*- coding: utf-8 -*-
"""Home, appointments, patients, the patient file, session recording and services."""
import datetime, time, urllib.parse
import db, ui
from common import (need_staff, page, spec_label, status_pill, STATUS_LABEL, log, q, go,
                    Redirect, appt_bar)

def register(route):
    route("/dashboard")(dashboard)
    route("/appointments")(appointments)
    route("/appointments/calendar")(schedule_calendar)
    route("/appointments/requests")(client_requests)
    route("/appointments/book", ("POST",))(book_post)
    route("/appointments/status", ("POST",))(status_post)
    route("/appointments/requests/confirm", ("POST",))(request_confirm)
    route("/appointments/requests/reject", ("POST",))(request_reject)
    route("/patients")(patients)
    route("/patients/new")(patient_form)
    route("/patients/save", ("POST",))(patient_save)
    route(r"/patients/(?P<pid>\d+)")(patient_file)
    route(r"/patients/(?P<pid>\d+)/edit")(patient_form)
    route(r"/patients/(?P<pid>\d+)/report")(patient_report)
    route("/sessions/new")(session_form)
    route("/sessions/save", ("POST",))(session_save)
    route(r"/sessions/(?P<sid>\d+)")(session_view)
    route(r"/sessions/(?P<sid>\d+)/invoice")(session_invoice)
    route("/services")(services)

# ------------------------------------------------------------------ helpers
def day_bounds(offset=0):
    d = datetime.date.today() + datetime.timedelta(days=offset)
    start = int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
    return start, start + 86400000

def appt_rows(conn, start=None, end=None, doctor_id=None, status=None, search=None, limit=200):
    sql = ("SELECT a.*, p.fullName, p.phone, p.fileNumber FROM appointments a "
           "JOIN patients p ON p.id=a.patientId WHERE 1=1")
    args = []
    if start is not None:
        sql += " AND a.appointmentDate >= ?"; args.append(start)
    if end is not None:
        sql += " AND a.appointmentDate < ?"; args.append(end)
    if doctor_id:
        sql += " AND a.doctorId = ?"; args.append(doctor_id)
    if status:
        sql += " AND a.statusKey = ?"; args.append(status)
    if search:
        sql += " AND (p.fullName LIKE ? OR p.phone LIKE ?)"; args += ["%" + search + "%", "%" + search + "%"]
    sql += " ORDER BY a.appointmentDate, a.timeSlot LIMIT ?"; args.append(limit)
    return db.rows(conn, sql, args)

def _wa_link(r):
    num = (r.get("phone") or "").strip()
    if not num:
        return ""
    digits = "".join(c for c in num if c.isdigit())
    if digits.startswith("0"):
        digits = "20" + digits[1:]
    txt = ("أهلاً " + r["fullName"] + "، بنفكرك بموعدك في Candles Clinics يوم " + ui.ar_date(r["appointmentDate"]) +
           " الساعة " + r["timeSlot"] + ". لو محتاجة تغيير كلمينا.")
    return "https://wa.me/" + digits + "?text=" + urllib.parse.quote(txt)

def appt_card(r, show_actions=True):
    cls = "appt request" if (r.get("notes") or "").startswith("طلب حجز") else "appt"
    acts = []
    if show_actions:
        acts.append('<a class="btn sm" href="/patients/%d">%s الملف</a>' % (r["patientId"], ui.icon("user", 14)))
        acts.append('<a class="btn sm" href="/appointments/%d/edit" title="تعديل">%s</a>' % (r["id"], ui.icon("edit", 14)))
        acts.append('<form method="post" action="/appointments/delete" style="display:inline" data-confirm="حذف الموعد نهائياً؟">'
                    '<input type="hidden" name="id" value="%d"><button class="btn sm danger" type="submit" title="حذف">%s</button></form>'
                    % (r["id"], ui.icon("trash", 14)))
        if r["statusKey"] != "COMPLETED":
            acts.append('<form method="post" action="/appointments/status" style="display:inline">'
                        '<input type="hidden" name="id" value="%d"><input type="hidden" name="status" value="COMPLETED">'
                        '<button class="btn sm primary" type="submit">%s مكتملة</button></form>' % (r["id"], ui.icon("check", 14)))
        if r["statusKey"] == "CONFIRMED":
            acts.append('<form method="post" action="/appointments/status" style="display:inline">'
                        '<input type="hidden" name="id" value="%d"><input type="hidden" name="status" value="WAITING">'
                        '<button class="btn sm" type="submit">في الانتظار</button></form>' % r["id"])
        if r["statusKey"] != "CANCELLED":
            acts.append('<form method="post" action="/appointments/status" style="display:inline" data-confirm="إلغاء الموعد؟">'
                        '<input type="hidden" name="id" value="%d"><input type="hidden" name="status" value="CANCELLED">'
                        '<button class="btn sm danger" type="submit">%s</button></form>' % (r["id"], ui.icon("close", 14)))
        wa = _wa_link(r)
        if wa:
            acts.append('<a class="btn sm" href="%s" target="_blank" title="تذكير واتساب">%s</a>' % (ui.esc(wa), ui.icon("whatsapp", 14)))
    money = (' • <b>%s ج.م</b>' % ui.money(r["price"])) if r["price"] else ""
    paid = (' • <span class="muted">مدفوع %s</span>' % ui.money(r["paidAmount"])) if r["paidAmount"] else ""
    return ('<div class="%s"><div class="top"><span class="pill gold">%s</span>'
            '<span class="name">%s</span>%s</div>'
            '<div class="meta">%s • %s • %s%s%s</div>'
            '<div class="acts">%s</div></div>') % (
        cls, ui.esc(r.get("timeSlot", "")), ui.esc(r["fullName"]), status_pill(r["statusKey"]),
        ui.esc(spec_label(r["specialtyKey"])), ui.esc(r["serviceName"]), ui.esc(r["doctorName"]), money, paid,
        "".join(acts))

def money_sum(conn, start, end, doctor_id=None):
    sql = "SELECT COALESCE(SUM(paid),0) FROM session_records WHERE sessionDate >= ? AND sessionDate < ?"
    args = [start, end]
    if doctor_id:
        sql += " AND doctorId = ?"; args.append(doctor_id)
    return db.one(conn, sql, args) or 0

def expenses_sum(conn, start, end):
    return db.one(conn, "SELECT COALESCE(SUM(amount),0) FROM clinic_expenses WHERE expenseDate >= ? AND expenseDate < ?",
                  (start, end)) or 0

def sessions_between(conn, start, end, doctor_id=None):
    sql = ("SELECT s.*, p.fullName FROM session_records s JOIN patients p ON p.id=s.patientId "
           "WHERE s.sessionDate >= ? AND s.sessionDate < ?")
    args = [start, end]
    if doctor_id:
        sql += " AND s.doctorId = ?"; args.append(doctor_id)
    return db.rows(conn, sql + " ORDER BY s.sessionDate DESC", args)

def kpi(label, value, ic, tone=""):
    return ('<div class="stat %s"><div class="icbox">%s</div>'
            '<div><div class="v num">%s</div><div class="l">%s</div></div></div>') % (tone, ui.icon(ic, 20), value, label)

def auth_label(user):
    import auth
    return auth.ROLES.get(user["roleKey"], user["roleKey"])

# ------------------------------------------------------------------ dashboard
def dashboard(ctx):
    user = need_staff(ctx)
    if user["roleKey"] == "DOCTOR":
        return doctor_home(ctx, user)
    conn = ctx.conn
    period = ctx.query.get("p", "today")
    if period == "week":
        start, end = day_bounds(-6)[0], day_bounds(1)[1]
        label = "هذا الأسبوع"
    elif period == "month":
        today = datetime.date.today()
        start = int(datetime.datetime(today.year, today.month, 1).timestamp() * 1000)
        end = int(datetime.datetime(today.year + (today.month // 12), (today.month % 12) + 1, 1).timestamp() * 1000)
        label = "هذا الشهر"
    else:
        start, end = day_bounds(0)
        label = "اليوم"

    today_s, today_e = day_bounds(0)
    todays = appt_rows(conn, today_s, today_e)
    import auth as _auth
    show_money = _auth.can_see_money(user)
    revenue = money_sum(conn, start, end) if show_money else 0
    expenses = expenses_sum(conn, start, end) if show_money else 0
    low_stock = db.rows(conn, "SELECT * FROM inventory_items WHERE stockQuantity <= minStockAlert ORDER BY stockQuantity LIMIT 5")
    patients_count = db.one(conn, "SELECT count(*) FROM patients") or 0
    upcoming = db.rows(conn, ("SELECT a.*, p.fullName, p.phone FROM appointments a JOIN patients p ON p.id=a.patientId "
                              "WHERE a.appointmentDate >= ? AND a.statusKey IN ('CONFIRMED','WAITING') "
                              "ORDER BY a.appointmentDate, a.timeSlot LIMIT 6"), (today_e,))
    requests = db.rows(conn, ("SELECT a.*, p.fullName, p.phone FROM appointments a JOIN patients p ON p.id=a.patientId "
                              "WHERE a.notes LIKE 'طلب حجز%' AND a.statusKey='WAITING' ORDER BY a.createdAt DESC LIMIT 5"))
    doctors = db.rows(conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
    spec_counts = {}
    for s in sessions_between(conn, start, end):
        spec_counts[s["specialtyKey"]] = spec_counts.get(s["specialtyKey"], 0) + 1

    role_chip = ('<span class="pill completed">%s</span>' % ui.esc(auth_label(user))) if user["roleKey"] == "ADMIN" else ""
    period_name = label.replace("هذا ", "")
    body = """
<div class="greet">
  <div class="row between">
    <div>
      <h1>أهلاً %s، %s %s</h1>
      <div class="date">%s</div>
    </div>
    <div class="row">
      <a class="btn %s" href="/dashboard?p=today">اليوم</a>
      <a class="btn %s" href="/dashboard?p=week">هذا الأسبوع</a>
      <a class="btn %s" href="/dashboard?p=month">هذا الشهر</a>
    </div>
  </div>
</div>

<div class="grid g4" style="margin-bottom:14px">
  %s
  %s
  %s
  %s
</div>

<div class="card">
  <h3>نظرة سريعة</h3>
  <div class="qa">
    <a href="/patients/new"><div class="icbox">%s</div>مريض جديد</a>
    <a href="/patients"><div class="icbox">%s</div>فتح ملف طبي</a>
    <a href="/appointments?book=1"><div class="icbox">%s</div>حجز موعد<div class="tiny muted">جدول كشف أو جلسة</div></a>
    <a href="/sessions/new"><div class="icbox">%s</div>تسجيل جلسة<div class="tiny muted">ليزر • فحص • متابعة</div></a>
    {MONEY_ACTION}
    {STOCK_ACTION}
    <a href="/patients"><div class="icbox">%s</div>المرضى<div class="tiny muted">%s مريض مسجل</div></a>
  </div>
</div>

<div class="split">
  <div>
    <div class="card">
      <h3>خدمات اليوم</h3>
      <p class="small muted">%s خدمة · %s</p>
      %s
    </div>
    <div class="card">
      <h3>المواعيد القادمة</h3>
      <p class="small muted">%s موعد قادم</p>
      %s
    </div>
    <div class="card">
      <h3>خدمات %s</h3>
      %s
    </div>
  </div>
  <div>
    <div class="card">
      <h3>حجوزات البرنامج</h3>
      <p class="small muted">%s طلب بانتظار التأكيد</p>
      %s
      <a class="btn sm" href="/appointments/requests" style="margin-top:6px">عرض الكل</a>
    </div>
    <div class="card">
      <h3>تنبيهات المخزون</h3>
      %s
      <a class="btn sm" href="/settings/inventory" style="margin-top:6px">عرض الكل</a>
    </div>
    <div class="card">
      <h3>أطباء العيادة</h3>
      %s
    </div>
  </div>
</div>
""" % (
        ui.greeting(), ui.esc(user["displayName"]), role_chip, ui.ar_full_date(time.time() * 1000),
        "primary" if period == "today" else "", "primary" if period == "week" else "", "primary" if period == "month" else "",
        kpi("خدمة اتنفذت · " + label, ui.num(len(sessions_between(conn, start, end))), "check"),
        kpi("عدد العملاء · " + label, ui.num(patients_count), "patients", "rose"),
        (kpi("إيراد اليوم", ui.money(revenue) + " ج.م", "money", "gold") if show_money
         else kpi("خدمات اليوم", ui.num(len(todays)), "services", "gold")),
        kpi("المخزون", (ui.num(len(low_stock)) + " صنف محتاج طلب") if low_stock else "كل الأصناف متاحة", "box"),
        ui.icon("plus", 20), ui.icon("patients", 20), ui.icon("calendar", 20), ui.icon("services", 20),
        ui.icon("user", 20), ui.num(patients_count),
        ui.num(len(todays)), label,
        ('<div class="apptlist">%s</div>' % "".join(appt_card(a) for a in todays)) if todays else
        '<div class="empty"><div class="icbox">' + ui.icon("calendar", 22) + '</div>لا توجد مواعيد اليوم</div>',
        ui.num(len(upcoming)),
        "".join(appt_card(a, show_actions=False) for a in upcoming) or '<div class="empty">لا توجد مواعيد قادمة</div>',
        period_name,
        "".join('<div class="row between" style="padding:6px 0;border-bottom:1px solid var(--line-soft)"><span>%s</span><b class="num">%s</b></div>'
                % (ui.esc(spec_label(k)), ui.num(v)) for k, v in spec_counts.items()) or '<div class="empty">لا توجد خدمات في هذه الفترة</div>',
        ui.num(len(requests)),
        "".join(appt_card(a, show_actions=False) for a in requests) or '<div class="empty">لا توجد طلبات بانتظار التأكيد</div>',
        "".join('<div class="row between" style="padding:6px 0;border-bottom:1px solid var(--line-soft)"><span>%s</span><span class="pill waiting">متبقي %s %s</span></div>'
                % (ui.esc(i["name"]), ui.num(i["stockQuantity"]), ui.esc(i["unit"])) for i in low_stock) or '<div class="empty">كل الأصناف متاحة</div>',
        "".join('<div class="row between" style="padding:7px 0;border-bottom:1px solid var(--line-soft)"><span><b>%s</b><div class="tiny muted">%s</div></span><a class="btn sm" href="/doctor/%d">صفحة الطبيب</a></div>'
                % (ui.esc(d["name"]), ui.esc(spec_label(d["specialtyKey"])), d["id"]) for d in doctors),
    )
    money_action = ('<a href="/reports"><div class="icbox">%s</div>التقارير المالية<div class="tiny muted">إيراد %s • مصاريف %s</div></a>'
                    % (ui.icon("reports", 20), ui.money(revenue), ui.money(expenses))) if show_money else ""
    stock_action = ('<a href="/settings/inventory"><div class="icbox">%s</div>المخزون والمستهلكات<div class="tiny muted">%s صنف • منخفض %s</div></a>'
                    % (ui.icon("box", 20), ui.num(db.one(conn, "SELECT count(*) FROM inventory_items") or 0), ui.num(len(low_stock)))) if _auth.can(user, "INVENTORY") else ""
    body = body.replace("{MONEY_ACTION}", money_action).replace("{STOCK_ACTION}", stock_action)
    return page(ctx, "الرئيسية", body, "HOME", fab=("/appointments?book=1", "حجز موعد"))

# ------------------------------------------------------------------ doctor home
def doctor_home(ctx, user):
    conn = ctx.conn
    doc = db.row(conn, "SELECT * FROM doctors WHERE id=?", (user.get("linkedDoctorId") or 0,))
    today_s, today_e = day_bounds(0)
    mine = appt_rows(conn, today_s, today_e, doctor_id=doc["id"] if doc else None)
    remaining = [a for a in mine if a["statusKey"] in ("CONFIRMED", "WAITING")]
    week = db.rows(conn, ("SELECT a.*, p.fullName, p.phone FROM appointments a JOIN patients p ON p.id=a.patientId "
                          "WHERE a.doctorId=? AND a.appointmentDate >= ? ORDER BY a.appointmentDate, a.timeSlot LIMIT 20"),
                   ((doc["id"] if doc else 0), today_e))
    days = {"7": "السبت", "1": "الأحد", "2": "الاثنين", "3": "الثلاثاء", "4": "الأربعاء", "5": "الخميس", "6": "الجمعة"}
    working = "، ".join(days.get(d.strip(), "") for d in (doc["workingDaysCsv"] if doc else "").split(",") if d.strip())
    body = """
<div class="greet"><h1>أهلاً %s، %s</h1><div class="date">%s · مواعيدي</div></div>
<div class="grid g3" style="margin-bottom:14px">
  %s %s %s
</div>
<div class="split">
  <div class="card">
    <h3>مواعيدي اليوم</h3>
    %s
  </div>
  <div>
    <div class="card">
      <div class="row" style="gap:12px">
        <div style="width:58px;height:58px;border-radius:18px;background:var(--blush);display:grid;place-items:center;color:var(--maroon)">%s</div>
        <div><b style="font-size:16px">%s</b>
        <div class="small muted">%s</div>
        <div class="small muted num">%s</div></div>
      </div>
      <div class="section-title">مواعيد الطبيبة في المركز</div>
      <div class="kv"><dt>أيام العمل</dt><dd>%s</dd>
      <dt>الساعات</dt><dd class="num">%s:00 — %s:00</dd></div>
    </div>
    <div class="card">
      <h3>المواعيد القادمة</h3>
      %s
    </div>
  </div>
</div>
""" % (
        ui.greeting(), ui.esc(doc["name"] if doc else user["displayName"]), ui.ar_full_date(time.time() * 1000),
        kpi("مواعيد اليوم", ui.num(len(mine)), "calendar"),
        kpi("متبقي", ui.num(len(remaining)), "clock", "rose"),
        kpi("مكتملة", ui.num(len([a for a in mine if a["statusKey"] == "COMPLETED"])), "check", "gold"),
        "".join(appt_card(a) for a in mine) or '<div class="empty">لا توجد مواعيد اليوم</div>',
        ui.icon("doctor", 26), ui.esc(doc["name"] if doc else user["displayName"]),
        ui.esc(spec_label(doc["specialtyKey"]) if doc else ""), ui.esc(doc["phone"] if doc else ""),
        ui.esc(working) or "غير مسجل في الإعدادات",
        (doc["workStartHour"] if doc else 10), (doc["workEndHour"] if doc else 21),
        "".join(appt_card(a) for a in week) or '<div class="empty">لا توجد مواعيد قادمة</div>',
    )
    return page(ctx, "مواعيدي", body, "HOME")

# ------------------------------------------------------------------ appointments
def appointments(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    conn = ctx.conn
    view = ctx.query.get("v", "day")
    offset = int(ctx.query.get("d", "0") or 0)
    spec = ctx.query.get("spec") or ""
    start, end = day_bounds(offset)
    doctors = db.rows(conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
    doc_filter = None
    if user["roleKey"] == "DOCTOR" and user.get("linkedDoctorId"):
        doc_filter = user["linkedDoctorId"]
    doc_q = ctx.query.get("doc")
    if doc_q:
        doc_filter = int(doc_q)

    if view == "week":
        wstart = start - 6 * 86400000
        rows = appt_rows(conn, wstart, end, doctor_id=doc_filter)
        parts = []
        for i in range(7):
            s = wstart + i * 86400000
            e = s + 86400000
            day_rows = [r for r in rows if s <= r["appointmentDate"] < e]
            parts.append('<div class="card"><h3>%s</h3>%s</div>' % (
                ui.ar_full_date(s), "".join(appt_card(r) for r in day_rows) or '<div class="empty small">لا مواعيد</div>'))
        body_days = "".join(parts)
    elif view == "month":
        d = datetime.date.today() + datetime.timedelta(days=offset * 30)
        mstart = int(datetime.datetime(d.year, d.month, 1).timestamp() * 1000)
        nxt = datetime.datetime(d.year + (d.month // 12), (d.month % 12) + 1, 1)
        mend = int(nxt.timestamp() * 1000)
        rows = appt_rows(conn, mstart, mend, doctor_id=doc_filter, limit=500)
        by_day = {}
        for r in rows:
            by_day.setdefault(r["appointmentDate"], []).append(r)
        body_days = "".join('<div class="card"><h3>%s</h3>%s</div>' % (ui.ar_full_date(k), "".join(appt_card(r) for r in v))
                            for k, v in sorted(by_day.items())) or '<div class="empty">لا مواعيد في الشهر</div>'
    else:
        rows = appt_rows(conn, start, end, doctor_id=doc_filter, status=(ctx.query.get("st") or None),
                         search=(ctx.query.get("q") or None))
        if spec:
            rows = [r for r in rows if r["specialtyKey"] == spec]
        body_days = ('<div class="apptlist">%s</div>' % "".join(appt_card(r) for r in rows)) if rows else \
            '<div class="empty"><div class="icbox">' + ui.icon("calendar", 22) + '</div>لا توجد مواعيد في اليوم المختار</div>'

    counts = {}
    for r in appt_rows(conn, start, end, doctor_id=doc_filter, limit=500):
        counts[r["doctorId"]] = counts.get(r["doctorId"], 0) + 1
    docstrip = "".join('<a class="tab" href="/appointments?doc=%d">%s <b class="num">%s</b></a>'
                       % (d["id"], ui.esc(d["name"]), ui.num(counts.get(d["id"], 0))) for d in doctors)

    book_form = _book_form(conn, start) if ctx.query.get("book") == "1" else ""
    body = """
<div class="tabrow">
  <a class="tab %s" href="/appointments?v=day&d=%d">اليوم</a>
  <a class="tab %s" href="/appointments?v=week&d=%d">الأسبوع</a>
  <a class="tab %s" href="/appointments?v=month&d=%d">الشهر</a>
  <a class="tab" href="/appointments/requests">%s حجوزات البرنامج</a>
  <a class="tab" href="/appointments?book=1">%s حجز موعد</a>
</div>
<div class="card tight"><div class="tabrow" style="padding-bottom:0">%s</div></div>
<div class="row" style="margin-bottom:10px">
  <div class="row">
    <a class="btn sm" href="/appointments?v=%s&d=%d">%s السابق</a>
    <a class="btn sm" href="/appointments?v=%s&d=0">اليوم</a>
    <a class="btn sm" href="/appointments?v=%s&d=%d">التالي</a>
    <b style="margin-inline-start:8px">%s</b>
  </div>
  <form method="get" action="/appointments" class="row">
    <input type="hidden" name="v" value="day">
    <input type="text" name="q" placeholder="بحث بالاسم أو الهاتف" value="%s" style="width:220px">
    <button class="btn sm" type="submit">%s</button>
  </form>
</div>
%s
%s
""" % ("on" if view == "day" else "", offset, "on" if view == "week" else "", offset,
       "on" if view == "month" else "", offset, ui.icon("bell", 14), ui.icon("plus", 14), docstrip,
       view, offset - 1, ui.icon("arrow", 14), view, view, offset + 1, ui.esc(ui.ar_full_date(start)),
       ui.esc(ctx.query.get("q", "")), ui.icon("search", 14), book_form, body_days)
    return page(ctx, "الحجوزات", body, "APPOINTMENTS", fab=("/appointments?book=1", "حجز موعد"))

def _book_form(conn, day_ms):
    services = db.rows(conn, "SELECT * FROM clinic_services WHERE isActive=1 ORDER BY specialtyKey, id")
    doctors = db.rows(conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
    patients = db.rows(conn, "SELECT id, fullName, phone FROM patients ORDER BY fullName LIMIT 400")
    slots = ["10:00 ص", "10:30 ص", "11:00 ص", "11:30 ص", "12:00 م", "12:30 م", "01:00 م", "01:30 م", "02:00 م",
             "02:30 م", "03:00 م", "03:30 م", "04:00 م", "04:30 م", "05:00 م", "05:30 م", "06:00 م", "06:30 م",
             "07:00 م", "07:30 م", "08:00 م"]
    return """
<div class="card" style="border-color:var(--rose-bright)">
  <h3>حجز موعد جديد</h3>
  <form method="post" action="/appointments/book">
    <div class="formgrid">
      <div class="field"><label class="f">المريضة</label>
        <select name="patientId" required>%s</select></div>
      <div class="field"><label class="f">الخدمة</label>
        <select name="serviceName" required>%s</select></div>
      <div class="field"><label class="f">الطبيبة</label>
        <select name="doctorId">%s</select></div>
      <div class="field"><label class="f">التاريخ</label><input type="date" lang="en-CA" name="date" value="%s" required></div>
      <div class="field"><label class="f">الوقت</label><select name="timeSlot">%s</select></div>
      <div class="field"><label class="f">السعر</label><input type="number" step="0.01" name="price" value="0"></div>
    </div>
    <div class="field"><label class="f">ملاحظات</label><input type="text" name="notes"></div>
    <button class="btn primary" type="submit">%s تأكيد الحجز</button>
    <a class="btn ghost" href="/appointments">إلغاء</a>
  </form>
</div>""" % (
        "".join('<option value="%d">%s — %s</option>' % (p["id"], ui.esc(p["fullName"]), ui.esc(p["phone"])) for p in patients),
        "".join('<option value="%s|%s|%s">%s — %s (%s ج.م)</option>' % (ui.esc(s["title"]), s["specialtyKey"], s["defaultPrice"],
                ui.esc(spec_label(s["specialtyKey"])), ui.esc(s["title"]), ui.money(s["defaultPrice"])) for s in services),
        "".join('<option value="%d">%s</option>' % (d["id"], ui.esc(d["name"])) for d in doctors),
        datetime.date.fromtimestamp(day_ms / 1000).isoformat(),
        "".join("<option>%s</option>" % s for s in slots),
        ui.icon("check", 15))

def book_post(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    f = ctx.form
    service = (f.get("serviceName") or "").split("|")
    title = service[0] if service else ""
    spec = service[1] if len(service) > 1 else "DERMATOLOGY"
    try:
        price = float(f.get("price") or 0)
    except ValueError:
        price = 0.0
    if not price and len(service) > 2:
        price = float(service[2])
    doc_id = int(f.get("doctorId") or 0) or None
    doc = db.row(ctx.conn, "SELECT * FROM doctors WHERE id=?", (doc_id,)) if doc_id else None
    d = datetime.date.fromisoformat(f.get("date") or datetime.date.today().isoformat())
    day_ms = int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
    db.run(ctx.conn, "INSERT INTO appointments(patientId,specialtyKey,serviceName,doctorName,doctorId,appointmentDate,timeSlot,"
           "statusKey,price,paidAmount,notes,reminder24hSent,reminder2hSent,autoRemindersScheduled,createdAt)"
           " VALUES(?,?,?,?,?,?,?,'CONFIRMED',?,0,?,0,0,1,?)",
           (int(f.get("patientId") or 0), spec, title, doc["name"] if doc else "", doc_id, day_ms,
            f.get("timeSlot") or "10:00 ص", price, f.get("notes") or "", int(time.time() * 1000)))
    log(ctx, "APPOINTMENT", "حجز موعد", title, f.get("timeSlot") or "")
    raise Redirect(go("/appointments", "تم حفظ الموعد"))

def status_post(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    aid = int(ctx.form.get("id") or 0)
    status = ctx.form.get("status") or "CONFIRMED"
    db.run(ctx.conn, "UPDATE appointments SET statusKey=? WHERE id=?", (status, aid))
    log(ctx, "APPOINTMENT", "تغيير حالة موعد", "#%d" % aid, STATUS_LABEL.get(status, status))
    raise Redirect(go(ctx.form.get("back") or "/appointments", "تم تحديث الموعد"))

# ------------------------------------------------------------------ client booking inbox
def client_requests(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    rows = db.rows(ctx.conn, ("SELECT a.*, p.fullName, p.phone, p.notes AS pnotes FROM appointments a "
                              "JOIN patients p ON p.id=a.patientId WHERE a.notes LIKE 'طلب حجز%' AND a.statusKey='WAITING' "
                              "ORDER BY a.createdAt DESC"))
    doctors = db.rows(ctx.conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
    cards = []
    for r in rows:
        new_tag = '<span class="pill pending">مريضة جديدة</span>' if (r.get("pnotes") or "").find("تطبيق الحجز") >= 0 else ""
        cards.append("""<div class="appt request">
  <div class="top"><span class="pill gold">%s</span><span class="name">%s</span>
    <span class="pill waiting">قيد الانتظار</span>%s
    <div class="acts">
      <form method="post" action="/appointments/requests/confirm" class="row" style="gap:6px">
        <input type="hidden" name="id" value="%d">
        <select name="doctorId" style="width:150px;padding:6px 8px;font-size:12px">%s</select>
        <button class="btn sm primary" type="submit">تأكيد</button>
      </form>
      <form method="post" action="/appointments/requests/reject" class="row" style="gap:6px">
        <input type="hidden" name="id" value="%d">
        <input type="text" name="reason" placeholder="سبب الرفض" style="width:140px;padding:6px 8px;font-size:12px" required>
        <button class="btn sm danger" type="submit">رفض</button>
      </form>
    </div>
  </div>
  <div class="meta">%s • %s • %s • %s</div>
</div>""" % (ui.esc(r["timeSlot"]), ui.esc(r["fullName"]), new_tag, r["id"],
             "".join('<option value="%d" %s>%s</option>' % (d["id"], "selected" if d["id"] == r["doctorId"] else "", ui.esc(d["name"])) for d in doctors),
             r["id"], ui.esc(spec_label(r["specialtyKey"])), ui.esc(r["serviceName"]), ui.esc(r["phone"]), ui.ar_date(r["appointmentDate"])))
    body = """
<div class="card">
  <div class="row between"><h3>حجوزات البرنامج</h3><a class="btn sm" href="/appointments">رجوع للحجوزات</a></div>
  <p class="small muted">الطلبات الجاية من شاشة الحجز. التأكيد بيضيفها لملف المريضة، والرفض بيبلّغها بالسبب.</p>
  %s
</div>""" % ("".join(cards) or '<div class="empty"><div class="icbox">' + ui.icon("bell", 22) + '</div>لا توجد طلبات بانتظار التأكيد</div>')
    return page(ctx, "حجوزات البرنامج", body, "APPOINTMENTS")

def request_confirm(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    aid = int(ctx.form.get("id") or 0)
    doc_id = int(ctx.form.get("doctorId") or 0) or None
    doc = db.row(ctx.conn, "SELECT * FROM doctors WHERE id=?", (doc_id,)) if doc_id else None
    appt = db.row(ctx.conn, "SELECT * FROM appointments WHERE id=?", (aid,))
    if appt:
        db.run(ctx.conn, "UPDATE appointments SET statusKey='CONFIRMED', doctorId=?, doctorName=? WHERE id=?",
               (doc_id, doc["name"] if doc else appt["doctorName"], aid))
        log(ctx, "APPOINTMENT", "تأكيد حجز من التطبيق", "#%d" % aid, doc["name"] if doc else "")
    raise Redirect(go("/appointments/requests", "تم تأكيد الحجز"))

def request_reject(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    aid = int(ctx.form.get("id") or 0)
    reason = (ctx.form.get("reason") or "").strip()
    if not reason:
        raise Redirect(go("/appointments/requests", "يرجى كتابة سبب الرفض"))
    db.run(ctx.conn, "UPDATE appointments SET statusKey='CANCELLED', notes=? WHERE id=?",
           ("طلب حجز من التطبيق — مرفوض: " + reason, aid))
    log(ctx, "APPOINTMENT", "رفض حجز من التطبيق", "#%d" % aid, reason)
    raise Redirect(go("/appointments/requests", "تم رفض الطلب"))

# ------------------------------------------------------------------ patients
def patients(ctx):
    user = need_staff(ctx, "PATIENTS")
    conn = ctx.conn
    search = (ctx.query.get("q") or "").strip()
    spec = ctx.query.get("spec") or ""
    sql = ("SELECT p.*, (SELECT max(sessionDate) FROM session_records s WHERE s.patientId=p.id) AS last_visit, "
           "(SELECT count(*) FROM session_records s WHERE s.patientId=p.id) AS visits "
           "FROM patients p WHERE 1=1")
    args = []
    if search:
        sql += " AND (p.fullName LIKE ? OR p.phone LIKE ? OR p.fileNumber LIKE ?)"
        args += ["%" + search + "%"] * 3
    if spec:
        sql += " AND EXISTS (SELECT 1 FROM session_records s WHERE s.patientId=p.id AND s.specialtyKey=?)"
        args.append(spec)
    sql += " ORDER BY p.fullName LIMIT 300"
    rows = db.rows(conn, sql, args)
    spec_tabs = "".join('<a class="tab %s" href="/patients?spec=%s&q=%s">%s</a>' % (
        "on" if spec == k else "", k, q(search), v) for k, v in
        (("", "الكل"), ("DERMATOLOGY", "جلدية"), ("LASER", "ليزر"), ("FILLER", "فيلر وتجميل"), ("NUTRITION", "تغذية علاجية")))
    cards = "".join("""<div class="card tight prow">
  <div class="av">%s</div>
  <div class="nm"><b>%s</b><div class="mt tiny muted">%s • %s سنة • ملف %s • آخر زيارة %s</div></div>
  <div class="ph num">%s</div>
  <div class="ag num">%s</div>
  <div class="fl num">%s</div>
  <div class="lv">%s</div>
  <a class="btn sm" href="/patients/%d">فتح الملف</a>
</div>""" % (ui.icon("user", 20), ui.esc(p["fullName"]), ui.esc(p["phone"]), ui.num(p["age"] or 0),
             ui.esc(p["fileNumber"] or "—"), ui.ar_date(p["last_visit"]) if p["last_visit"] else "—",
             ui.esc(p["phone"]), ui.num(p["age"] or 0), ui.esc(p["fileNumber"] or "—"),
             ui.ar_date(p["last_visit"]) if p["last_visit"] else "—", p["id"]) for p in rows)
    body = """
<div class="tabrow">%s</div>
<div class="row between" style="margin-bottom:10px">
  <form method="get" action="/patients" class="row">
    <input type="hidden" name="spec" value="%s">
    <input type="text" name="q" value="%s" placeholder="بحث بالاسم أو الهاتف أو رقم الملف" style="width:280px">
    <button class="btn sm" type="submit">%s بحث</button>
  </form>
  <a class="btn primary" href="/patients/new">%s مريض جديد</a>
</div>
<div class="phead"><span></span><span>المريضة</span><span>الهاتف</span><span>العمر</span><span>رقم الملف</span><span>آخر زيارة</span><span></span></div>
<div class="grid" style="gap:8px">%s</div>
""" % (spec_tabs, spec, ui.esc(search), ui.icon("search", 14), ui.icon("plus", 15),
       cards or '<div class="empty"><div class="icbox">' + ui.icon("patients", 22) + '</div>لا يوجد مرضى مطابقون</div>')
    return page(ctx, "المرضى", body, "PATIENTS", fab=("/patients/new", "مريض جديد"))

def patient_form(ctx, pid=None):
    user = need_staff(ctx, "PATIENTS")
    p = db.row(ctx.conn, "SELECT * FROM patients WHERE id=?", (int(pid),)) if pid else None
    skins = ["مختلطة", "دهنية", "جافة", "حساسة", "عادية"]
    birth = datetime.date.fromtimestamp(p["birthDate"] / 1000).isoformat() if p and p["birthDate"] else ""
    body = """
<div class="card">
  <h3>%s</h3>
  <form method="post" action="/patients/save">
    <input type="hidden" name="id" value="%s">
    <div class="formgrid">
      <div class="field"><label class="f">الاسم بالكامل *</label><input type="text" name="fullName" value="%s" required></div>
      <div class="field"><label class="f">رقم الهاتف *</label><input type="tel" name="phone" value="%s" required></div>
      <div class="field"><label class="f">تاريخ الميلاد</label><input type="date" lang="en-CA" name="birthDate" value="%s"></div>
      <div class="field"><label class="f">السن</label><input type="number" name="age" value="%s"></div>
      <div class="field"><label class="f">النوع</label><select name="gender">%s</select></div>
      <div class="field"><label class="f">رقم الملف</label><input type="text" name="fileNumber" value="%s"></div>
      <div class="field"><label class="f">نوع البشرة</label><select name="skinType">%s</select></div>
      <div class="field"><label class="f">فيتزباتريك</label><input type="text" name="fitzpatrickPhototype" value="%s"></div>
      <div class="field"><label class="f">الوزن (كجم)</label><input type="number" step="0.1" name="weightKg" value="%s"></div>
      <div class="field"><label class="f">الطول (سم)</label><input type="number" step="0.1" name="heightCm" value="%s"></div>
      <div class="field"><label class="f">العنوان</label><input type="text" name="address" value="%s"></div>
      <div class="field"><label class="f">رقم للطوارئ</label><input type="text" name="emergencyContact" value="%s"></div>
    </div>
    <div class="formgrid">
      <div class="field"><label class="f">الحساسية</label><textarea name="allergies">%s</textarea></div>
      <div class="field"><label class="f">أمراض مزمنة</label><textarea name="chronicConditions">%s</textarea></div>
      <div class="field"><label class="f">أدوية حالية</label><textarea name="currentMedications">%s</textarea></div>
      <div class="field"><label class="f">إجراءات تجميل سابقة</label><textarea name="previousCosmeticProcedures">%s</textarea></div>
    </div>
    <div class="field"><label class="f">ملاحظات</label><textarea name="notes">%s</textarea></div>
    <button class="btn primary" type="submit">%s حفظ</button>
    <a class="btn ghost" href="%s">إلغاء</a>
  </form>
</div>""" % (
        "تعديل بيانات المريضة" if p else "مريض جديد", p["id"] if p else "",
        ui.esc(p["fullName"] if p else ""), ui.esc(p["phone"] if p else ""), birth,
        (p["age"] if p else ""), "".join('<option %s>%s</option>' % ("selected" if p and p["gender"] == g else "", g) for g in ("أنثى", "ذكر")),
        ui.esc(p["fileNumber"] if p else ""),
        "".join('<option %s>%s</option>' % ("selected" if p and p["skinType"] == s else "", s) for s in skins),
        ui.esc(p["fitzpatrickPhototype"] if p else ""),
        (p["weightKg"] if p and p["weightKg"] is not None else ""), (p["heightCm"] if p and p["heightCm"] is not None else ""),
        ui.esc(p["address"] if p else ""), ui.esc(p["emergencyContact"] if p else ""),
        ui.esc(p["allergies"] if p else ""), ui.esc(p["chronicConditions"] if p else ""),
        ui.esc(p["currentMedications"] if p else ""), ui.esc(p["previousCosmeticProcedures"] if p else ""),
        ui.esc(p["notes"] if p else ""), ui.icon("check", 15), ("/patients/%d" % p["id"]) if p else "/patients")
    return page(ctx, "المرضى", body, "PATIENTS")

def patient_save(ctx):
    user = need_staff(ctx, "PATIENTS")
    f = ctx.form
    pid = int(f.get("id") or 0)
    birth = f.get("birthDate") or ""
    birth_ms = None
    if birth:
        d = datetime.date.fromisoformat(birth)
        birth_ms = int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
    age = int(f.get("age") or 0) or (ui.age_of(birth_ms, 28) if birth_ms else 28)
    weight = f.get("weightKg") or None
    height = f.get("heightCm") or None
    vals = (f.get("fullName", "").strip(), f.get("phone", "").strip(), age, f.get("gender", "أنثى"),
            f.get("fileNumber", ""), f.get("address", ""), f.get("emergencyContact", ""), f.get("skinType", "مختلطة"),
            f.get("fitzpatrickPhototype", ""), f.get("allergies", ""), f.get("chronicConditions", ""),
            f.get("currentMedications", ""), f.get("previousCosmeticProcedures", ""),
            float(weight) if weight else None, float(height) if height else None, birth_ms,
            f.get("notes", ""))
    if pid:
        db.run(ctx.conn, "UPDATE patients SET fullName=?,phone=?,age=?,gender=?,fileNumber=?,address=?,emergencyContact=?,"
               "skinType=?,fitzpatrickPhototype=?,allergies=?,chronicConditions=?,currentMedications=?,"
               "previousCosmeticProcedures=?,weightKg=?,heightCm=?,birthDate=?,notes=? WHERE id=?", vals + (pid,))
        log(ctx, "PATIENT", "تعديل ملف مريضة", vals[0], "")
        raise Redirect(go("/patients/%d" % pid, "تم حفظ بيانات المريضة"))
    vals = vals + (int(time.time() * 1000),)
    if not vals[4]:
        n = (db.one(ctx.conn, "SELECT count(*) FROM patients") or 0) + 101
        vals = vals[:4] + ("C-%04d" % n,) + vals[5:]
    new_id = db.run(ctx.conn, "INSERT INTO patients(fullName,phone,age,gender,fileNumber,address,emergencyContact,skinType,"
                    "fitzpatrickPhototype,allergies,chronicConditions,currentMedications,previousCosmeticProcedures,"
                    "weightKg,heightCm,birthDate,notes,createdAt) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", vals)
    log(ctx, "PATIENT", "إضافة مريضة", vals[0], vals[1])
    raise Redirect(go("/patients/%d" % new_id, "تم حفظ المريضة"))

# ------------------------------------------------------------------ patient file
def patient_file(ctx, pid):
    user = need_staff(ctx, "PATIENT_FILE")
    conn = ctx.conn
    p = db.row(conn, "SELECT * FROM patients WHERE id=?", (int(pid),))
    if not p:
        raise Redirect(go("/patients", "الملف غير موجود"))
    tab = ctx.query.get("tab", "sessions")
    sessions = db.rows(conn, "SELECT * FROM session_records WHERE patientId=? ORDER BY sessionDate DESC", (p["id"],))
    appts = db.rows(conn, "SELECT * FROM appointments WHERE patientId=? ORDER BY appointmentDate DESC, timeSlot DESC", (p["id"],))
    age = ui.age_of(p["birthDate"], p["age"])
    total_paid = sum(s["paid"] or 0 for s in sessions)
    total_due = sum(max(0, (s["cost"] or 0) - (s["paid"] or 0)) for s in sessions)
    head = """
<div class="card">
  <div class="row" style="gap:14px">
    <div style="width:64px;height:64px;border-radius:20px;background:var(--blush);display:grid;place-items:center;color:var(--maroon)">%s</div>
    <div>
      <h2>%s</h2>
      <div class="small muted">%s • %s سنة • %s • نوع البشرة: %s</div>
      <div class="small muted">ملف %s • مسجلة %s</div>
    </div>
  </div>
  <div class="row" style="gap:8px;margin-top:14px;flex-wrap:wrap">
    <a class="btn" href="/patients/%d/edit">%s تعديل</a>
    <a class="btn" href="/patients/%d/report">%s التقرير الطبي</a>
    <a class="btn primary" href="/sessions/new?patientId=%d">%s تسجيل جلسة</a>
    {DEL}
  </div>
  <div class="grid g4" style="margin-top:14px">
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">جلسات</div></div></div>
    <div class="stat rose"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">مواعيد</div></div></div>
    <div class="stat gold"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">إجمالي المدفوع</div></div></div>
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">متبقي</div></div></div>
  </div>
</div>""" % (ui.icon("user", 26), ui.esc(p["fullName"]), ui.esc(p["phone"]), ui.num(age), ui.esc(p["gender"]),
             ui.esc(p["skinType"]), ui.esc(p["fileNumber"] or "—"), ui.ar_date(p["createdAt"]),
             p["id"], ui.icon("edit", 14), p["id"], ui.icon("print", 14), p["id"], ui.icon("plus", 14),
             ui.icon("services", 18), ui.num(len(sessions)), ui.icon("calendar", 18), ui.num(len(appts)),
             ui.icon("money", 18), ui.money(total_paid) + " ج.م", ui.icon("clock", 18), ui.money(total_due) + " ج.م")

    del_html = ('<form method="post" action="/patients/delete" data-confirm="حذف ملف المريضة وكل جلساته؟">'
                '<input type="hidden" name="id" value="%d"><button class="btn danger" type="submit">%s حذف الملف</button></form>'
                % (p["id"], ui.icon("trash", 14))) if user["roleKey"] == "ADMIN" else ""
    head = head.replace("{DEL}", del_html)
    tabs = [("sessions", "الجلسات (%s)" % ui.num(len(sessions))),
            ("charting", "تدوين الطبيب والوصفات"),
            ("appointments", "المواعيد (%s)" % ui.num(len(appts))),
            ("profile", "الملف الطبي")]
    tab_html = "".join('<a class="tab %s" href="/patients/%d?tab=%s">%s</a>' % ("on" if tab == k else "", p["id"], k, v) for k, v in tabs)

    if tab == "charting":
        body_tab = _charting_tab(conn, p, sessions)
    elif tab == "appointments":
        body_tab = "".join(appt_card(dict(a, fullName=p["fullName"], phone=p["phone"])) for a in appts) or '<div class="empty">لا توجد مواعيد</div>'
    elif tab == "profile":
        body_tab = _profile_tab(p, age)
    else:
        rows = []
        for s in sessions:
            rows.append("""<div class="card tight">
  <div class="row between">
    <div><b>%s</b> <span class="pill gray">%s</span>
      <div class="tiny muted">%s • %s • %s</div></div>
    <div class="row"><b class="num">%s ج.م</b>
      <a class="btn sm" href="/sessions/%d">تفاصيل</a>
      <a class="btn sm" href="/sessions/%d/edit">%s</a>
      <a class="btn sm" href="/sessions/%d/invoice">%s فاتورة</a></div>
  </div>
  <div class="small muted" style="margin-top:6px">%s</div>
</div>""" % (ui.esc(s["procedureTitle"]), ui.esc(spec_label(s["specialtyKey"])), ui.ar_date(s["sessionDate"]),
             ui.esc(s["doctorName"]), ("مدفوع %s" % ui.money(s["paid"])), ui.money(s["cost"]),
             s["id"], s["id"], ui.icon("edit", 13), s["id"], ui.icon("print", 13),
             ui.esc((s["clinicalNotes"] or s["diagnosis"] or "")[:160])))
        body_tab = ('<div class="apptlist">%s</div>' % "".join(rows)) if rows else \
            '<div class="empty"><div class="icbox">' + ui.icon("services", 22) + '</div>لا توجد جلسات مسجلة</div>'
    body = head + '<div class="tabrow">%s</div>' % tab_html + '<div class="card">%s</div>' % body_tab
    return page(ctx, "ملف المريضة", body, "PATIENTS")

def _profile_tab(p, age):
    items = [("الاسم", p["fullName"]), ("الهاتف", p["phone"]), ("السن", ui.num(age)), ("النوع", p["gender"]),
             ("نوع البشرة", p["skinType"]), ("فيتزباتريك", p["fitzpatrickPhototype"] or "—"),
             ("الوزن", (ui.num(p["weightKg"]) + " كجم") if p["weightKg"] else "—"),
             ("الطول", (ui.num(p["heightCm"]) + " سم") if p["heightCm"] else "—"),
             ("تاريخ الميلاد", ui.ar_date(p["birthDate"]) if p["birthDate"] else "—"),
             ("العنوان", p["address"] or "—"), ("رقم للطوارئ", p["emergencyContact"] or "—"),
             ("الحساسية", p["allergies"] or "—"), ("أمراض مزمنة", p["chronicConditions"] or "—"),
             ("أدوية حالية", p["currentMedications"] or "—"), ("إجراءات سابقة", p["previousCosmeticProcedures"] or "—"),
             ("ملاحظات", p["notes"] or "—")]
    return '<dl class="kv">' + "".join('<dt>%s</dt><dd>%s</dd>' % (k, ui.esc(v)) for k, v in items) + '</dl>'

def _charting_tab(conn, p, sessions):
    quick = db.rows(conn, "SELECT * FROM quick_prescriptions ORDER BY sortOrder, id")
    last = sessions[0] if sessions else None
    hist = "".join('<div style="padding:8px 0;border-bottom:1px solid var(--line-soft)"><b>%s</b> '
                   '<span class="tiny muted">%s • %s</span><div class="small">%s</div>'
                   '<div class="small muted">%s</div></div>' %
                   (ui.esc(s["procedureTitle"]), ui.ar_date(s["sessionDate"]), ui.esc(s["doctorName"]),
                    ui.esc(s["diagnosis"] or s["clinicalNotes"] or "—"), ui.esc(s["prescription"] or "")) for s in sessions[:8])
    notes = (p.get("notes") or "").strip()
    notes_block = ('<div class="card tight" style="background:var(--low)"><b>تدوينات محفوظة</b>'
                   '<div class="small" style="white-space:pre-wrap;margin-top:4px">%s</div></div>' % ui.esc(notes)) if notes else ""
    return """
<div class="split">
  <div>
    %s
    <h3>التاريخ العلاجي</h3>
    %s
  </div>
  <div>
    <h3>وصفة سريعة</h3>
    <form method="post" action="/sessions/save">
      <input type="hidden" name="patientId" value="%d">
      <input type="hidden" name="quick" value="1">
      <div class="field"><label class="f">الوصفة / التدوين</label><textarea name="prescription" style="min-height:120px"></textarea></div>
      <div class="hint" style="margin-bottom:10px">اختيارات سريعة: %s</div>
      <button class="btn primary" type="submit">%s حفظ التدوين</button>
    </form>
  </div>
</div>""" % (notes_block, hist or '<div class="empty">لا يوجد تدوين سابق</div>', p["id"],
             " • ".join(ui.esc(x["text"]) for x in quick), ui.icon("check", 15))

# ------------------------------------------------------------------ clinical report (print)
def patient_report(ctx, pid):
    user = need_staff(ctx, "PATIENT_FILE")
    conn = ctx.conn
    p = db.row(conn, "SELECT * FROM patients WHERE id=?", (int(pid),))
    if not p:
        raise Redirect(go("/patients", "الملف غير موجود"))
    spec = ctx.query.get("spec") or ""
    sql = "SELECT * FROM session_records WHERE patientId=?"
    args = [p["id"]]
    if spec:
        sql += " AND specialtyKey=?"; args.append(spec)
    sessions = db.rows(conn, sql + " ORDER BY sessionDate DESC", args)
    age = ui.age_of(p["birthDate"], p["age"])
    rows = "".join("""<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>""" % (
        ui.ar_date(s["sessionDate"]), ui.esc(s["procedureTitle"]), ui.esc(s["doctorName"]),
        ui.esc(s["diagnosis"] or "—"), ui.esc(s["clinicalNotes"] or "—"),
        ui.esc(ui.num(s["measuredWeightKg"]) if s["measuredWeightKg"] else "—"), ui.money(s["cost"])) for s in sessions)
    return _print_shell("التقرير الطبي — " + p["fullName"], """
<h1 style="text-align:center">التقرير الطبي</h1>
<div class="row between" style="margin:10px 0 14px">
  <div><b>%s</b><div class="small">%s • %s سنة • ملف %s</div></div>
  <div class="small">%s</div>
</div>
<div class="small" style="margin-bottom:10px">الحساسية: %s &nbsp;|&nbsp; أمراض مزمنة: %s &nbsp;|&nbsp; أدوية حالية: %s</div>
<table><thead><tr><th>التاريخ</th><th>الخدمة</th><th>الطبيبة</th><th>التشخيص</th><th>ملاحظات</th><th>الوزن</th><th>السعر</th></tr></thead>
<tbody>%s</tbody></table>
<div class="small" style="margin-top:14px">عدد الجلسات: %s</div>
""" % (ui.esc(p["fullName"]), ui.esc(p["phone"]), ui.num(age), ui.esc(p["fileNumber"] or "—"), ui.ar_full_date(time.time() * 1000),
       ui.esc(p["allergies"] or "—"), ui.esc(p["chronicConditions"] or "—"), ui.esc(p["currentMedications"] or "—"),
       rows or '<tr><td colspan="7">لا توجد جلسات</td></tr>', ui.num(len(sessions))))

def _print_shell(title, inner):
    return """<!doctype html><html dir="rtl"><head><meta charset="utf-8"><title>%s</title><style>
body{font-family:"Segoe UI",Tahoma,Arial,sans-serif;color:#26111A;background:#fff;margin:0;padding:26px 30px}
.head{display:flex;align-items:center;gap:14px;border-bottom:2px solid #6B2145;padding-bottom:12px;margin-bottom:16px}
.head img{height:56px}
.head b{font-size:18px;color:#6B2145;display:block}
.head span{font-size:11px;color:#6C515C;letter-spacing:2px}
h1{font-size:19px;color:#380D23}
table{width:100%%;border-collapse:collapse;font-size:12px}
th{background:#FCE8F0;color:#47102B;text-align:right;padding:7px;border-bottom:1px solid #E9D6DC;font-size:11px}
td{padding:6px 7px;border-bottom:1px solid #F3E4E9}
.small{font-size:12px;color:#6C515C}
.row{display:flex}.between{justify-content:space-between}
.foot{margin-top:22px;font-size:11px;color:#6C515C;text-align:center;border-top:1px solid #E9D6DC;padding-top:8px}
@media print{.noprint{display:none}}
.btn{display:inline-block;background:#6B2145;color:#fff;padding:8px 14px;border-radius:10px;text-decoration:none;font-size:12px;border:none;cursor:pointer}
</style></head><body>
<div class="head"><img src="/static/candles_clinic_emblem.png"><div><b>Candles Clinics</b><span>FIND YOUR INNER GLOW</span></div>
<div style="margin-inline-start:auto"><button class="btn noprint" onclick="window.print()">طباعة</button></div></div>
%s
<div class="foot">Candles Clinics — عيادة التجميل والليزر</div>
</body></html>""" % (ui.esc(title), inner)

# ------------------------------------------------------------------ session record
def session_form(ctx):
    user = need_staff(ctx, "SESSIONS")
    conn = ctx.conn
    pid = int(ctx.query.get("patientId") or 0)
    p = db.row(conn, "SELECT * FROM patients WHERE id=?", (pid,)) if pid else None
    patients = db.rows(conn, "SELECT id, fullName, phone FROM patients ORDER BY fullName LIMIT 400")
    services = db.rows(conn, "SELECT * FROM clinic_services WHERE isActive=1 ORDER BY specialtyKey, id")
    doctors = db.rows(conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
    inventory = db.rows(conn, "SELECT * FROM inventory_items ORDER BY name")
    quick = db.rows(conn, "SELECT * FROM quick_prescriptions ORDER BY sortOrder, id")
    today = datetime.date.today().isoformat()
    def opts(items, val_key, label):
        return "".join('<option value="%s">%s</option>' % (i[val_key], ui.esc(label(i))) for i in items)
    inv_rows = "".join("""<tr><td>%s<div class="tiny muted">متبقي %s %s</div></td>
      <td style="width:110px"><input type="number" step="0.5" min="0" name="inv_%d" value="0" style="padding:6px 8px"></td></tr>"""
      % (ui.esc(i["name"]), ui.num(i["stockQuantity"]), ui.esc(i["unit"]), i["id"]) for i in inventory)
    body = """
<form method="post" action="/sessions/save" id="sessform">
<div class="card">
  <h3>بيانات الجلسة</h3>
  <div class="formgrid">
    <div class="field"><label class="f">المريضة *</label>
      <select name="patientId" required>%s</select></div>
    <div class="field"><label class="f">الخدمة *</label>
      <select name="service" id="svc" required>%s</select></div>
    <div class="field"><label class="f">الطبيبة</label><select name="doctorId">%s</select></div>
    <div class="field"><label class="f">التاريخ</label><input type="date" lang="en-CA" lang="en-CA" name="date" value="%s" required></div>
    <div class="field"><label class="f">سعر الجلسة</label><input type="number" step="0.01" name="cost" id="cost" value="0"></div>
    <div class="field"><label class="f">المدفوع</label><input type="number" step="0.01" name="paid" id="paid" value="0"></div>
    <div class="field"><label class="f">خصم (نسبة)</label><input type="number" step="0.01" name="discountPercent" id="dpct" value="0"></div>
    <div class="field"><label class="f">خصم مبلغ</label><input type="number" step="0.01" name="discountAmount" id="damt" value="0"></div>
    <div class="field"><label class="f">مستهلكات إضافية (ج.م)</label><input type="number" step="0.01" name="extraConsumables" id="xcons" value="0"></div>
    <div class="field"><label class="f">المتابعة القادمة</label><input type="date" lang="en-CA" lang="en-CA" name="nextFollowUp"></div>
  </div>
</div>
<div class="card">
  <h3>بيانات طبية</h3>
  <div class="tabrow" id="specTabs">
    <span class="tab on">ليزر</span><span class="tab">فيلر وتجميل</span><span class="tab">جلدية</span><span class="tab">تغذية</span>
  </div>
  <div class="formgrid">
    <div class="field"><label class="f">جهاز الليزر</label><input type="text" name="laserDevice"></div>
    <div class="field"><label class="f">المنطقة</label><input type="text" name="laserArea"></div>
    <div class="field"><label class="f">الفلوانس</label><input type="text" name="laserFluence"></div>
    <div class="field"><label class="f">عدد النبضات</label><input type="text" name="laserPulses"></div>
    <div class="field"><label class="f">مادة الفيلر</label><input type="text" name="fillerMaterial"></div>
    <div class="field"><label class="f">الكمية (مل)</label><input type="text" name="fillerVolumeMl"></div>
    <div class="field"><label class="f">مناطق الحقن</label><input type="text" name="injectionAreas"></div>
    <div class="field"><label class="f">رقم التشغيلة</label><input type="text" name="fillerLotNumber"></div>
    <div class="field"><label class="f">الوزن (كجم)</label><input type="number" step="0.1" name="measuredWeightKg"></div>
    <div class="field"><label class="f">نسبة الدهون</label><input type="number" step="0.1" name="bodyFatPercent"></div>
    <div class="field"><label class="f">الكتلة العضلية</label><input type="number" step="0.1" name="muscleMassKg"></div>
  </div>
</div>
<div class="card">
  <h3>التشخيص والوصفة</h3>
  <div class="grid g2">
    <div class="field"><label class="f">التشخيص</label><textarea name="diagnosis"></textarea></div>
    <div class="field"><label class="f">الوصفة الطبية</label><textarea name="prescription"></textarea></div>
  </div>
  <div class="hint" style="margin:2px 0 12px">وصفات سريعة: %s</div>
  <div class="field"><label class="f">خطة التغذية</label><textarea name="dietPlanSummary"></textarea></div>
</div>
<div class="card">
  <h3>الملاحظات</h3>
  <div class="field"><label class="f">ملاحظات إكلينيكية</label><textarea name="clinicalNotes"></textarea></div>
</div>
<div class="card">
  <h3>المستهلكات المخصومة من المخزون</h3>
  <div class="tbl-wrap" style="max-width:760px">
    <table>
      <thead><tr><th>المادة</th><th style="width:150px">الكمية</th></tr></thead>
      <tbody>%s</tbody>
    </table>
  </div>
</div>
<div class="row" style="gap:8px">
  <button class="btn primary" type="submit">%s حفظ الجلسة</button>
  <a class="btn ghost" href="%s">إلغاء</a>
</div>
</form>
<script>
var prices = {%s};
document.getElementById('svc').addEventListener('change', function(){
  var v = this.value.split('|'); if(v.length>2){ document.getElementById('cost').value = v[2]; document.getElementById('paid').value = v[2]; }
});
</script>""" % (

        "".join('<option value="%d" %s>%s — %s</option>' % (x["id"], "selected" if p and x["id"] == p["id"] else "", ui.esc(x["fullName"]), ui.esc(x["phone"])) for x in patients),
        "".join('<option value="%s|%s|%s">%s — %s (%s ج.م)</option>' % (ui.esc(s["title"]), s["specialtyKey"], s["defaultPrice"],
                ui.esc(spec_label(s["specialtyKey"])), ui.esc(s["title"]), ui.money(s["defaultPrice"])) for s in services),
        "".join('<option value="%d">%s</option>' % (d["id"], ui.esc(d["name"])) for d in doctors),
        today,
        " • ".join(ui.esc(x["text"]) for x in quick),
        inv_rows,
        ui.icon("check", 15),
        ("/patients/%d" % p["id"]) if p else "/patients",
        "{" + ",".join('"%s":%s' % (ui.esc(s["title"]).replace('"', ''), s["defaultPrice"]) for s in services) + "}")
    return page(ctx, "تسجيل جلسة", body, "", subtitle="جلسة جديدة")

def session_save(ctx):
    user = need_staff(ctx, "SESSIONS")
    f = ctx.form
    pid = int(f.get("patientId") or 0)
    if not pid:
        raise Redirect(go("/sessions/new", "اختاري المريضة أولاً"))
    now = int(time.time() * 1000)
    if f.get("quick") == "1":
        db.run(ctx.conn, "UPDATE patients SET notes=? WHERE id=?",
               ((db.one(ctx.conn, "SELECT notes FROM patients WHERE id=?", (pid,)) or "") + "\n" + (f.get("prescription") or ""), pid))
        log(ctx, "SESSION", "حفظ تدوين", "ملف #%d" % pid, "")
        raise Redirect(go("/patients/%d?tab=charting" % pid, "تم حفظ التدوين"))
    service = (f.get("service") or "").split("|")
    title = service[0] if service else ""
    spec = service[1] if len(service) > 1 else "DERMATOLOGY"
    doc_id = int(f.get("doctorId") or 0) or None
    doc = db.row(ctx.conn, "SELECT * FROM doctors WHERE id=?", (doc_id,)) if doc_id else None
    def fl(k, d=0.0):
        try:
            return float(f.get(k) or d)
        except ValueError:
            return d
    d = datetime.date.fromisoformat(f.get("date") or datetime.date.today().isoformat())
    day_ms = int(datetime.datetime(d.year, d.month, d.day, 12).timestamp() * 1000)
    nf = f.get("nextFollowUp") or ""
    nf_ms = int(datetime.datetime.fromisoformat(nf).timestamp() * 1000) if nf else None
    # --- consumables taken from stock: the full cost is deducted from the invoice net
    used, cons_cost = [], 0.0
    for k, v in list(f.items()):
        if k.startswith("inv_") and v:
            try:
                qty = float(v)
            except ValueError:
                continue
            if qty <= 0:
                continue
            iid = int(k[4:])
            item = db.row(ctx.conn, "SELECT * FROM inventory_items WHERE id=?", (iid,))
            if item:
                db.run(ctx.conn, "UPDATE inventory_items SET stockQuantity = stockQuantity - ? WHERE id=?", (qty, iid))
                used.append("%s × %s" % (item["name"], ui.num(qty)))
                cons_cost += qty * (item["unitCost"] or 0)
    cons_cost = max(0.0, cons_cost + fl("extraConsumables"))

    # --- money, the same order the phone app uses:
    #     discount on the gross invoice, then consumables, then the doctor share on what is left
    gross = max(0.0, fl("cost"))
    dpct = fl("discountPercent")
    damt = fl("discountAmount")
    discount = damt if damt else gross * dpct / 100.0
    discount = min(max(0.0, discount), gross)
    net = max(0.0, gross - discount)
    net_after = max(0.0, net - cons_cost)
    pct = min(max(0.0, (doc["commissionPercent"] if doc else 0) or 0), 100.0)
    share = net_after * pct / 100.0
    dpct_stored = (discount / gross * 100.0) if gross > 0 else 0.0
    paid = max(0.0, fl("paid"))
    sid = db.run(ctx.conn, "INSERT INTO session_records(patientId,appointmentId,doctorId,specialtyKey,procedureTitle,doctorName,"
                 "sessionDate,laserDevice,laserArea,laserFluence,laserPulses,fillerMaterial,fillerVolumeMl,injectionAreas,"
                 "fillerLotNumber,diagnosis,prescription,measuredWeightKg,bodyFatPercent,muscleMassKg,dietPlanSummary,"
                 "clinicalNotes,nextFollowUpDate,cost,paid,consumablesCost,consumablesSummary,doctorCommissionPercent,"
                 "doctorShareAmount,grossCost,discountPercent,discountAmount,offerId,createdAt)"
                 " VALUES(?,NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL,?)",
                 (pid, doc_id, spec, title, doc["name"] if doc else "", day_ms,
                  f.get("laserDevice", ""), f.get("laserArea", ""), f.get("laserFluence", ""), f.get("laserPulses", ""),
                  f.get("fillerMaterial", ""), f.get("fillerVolumeMl", ""), f.get("injectionAreas", ""), f.get("fillerLotNumber", ""),
                  f.get("diagnosis", ""), f.get("prescription", ""),
                  fl("measuredWeightKg") or None, fl("bodyFatPercent") or None, fl("muscleMassKg") or None,
                  f.get("dietPlanSummary", ""), f.get("clinicalNotes", ""), nf_ms, net, paid, cons_cost,
                  "، ".join(used), pct, share, gross, dpct_stored, discount, now))
    # close the appointment of the same day for this patient, if any
    appt = db.row(ctx.conn, "SELECT * FROM appointments WHERE patientId=? AND appointmentDate=? AND statusKey!='CANCELLED' ORDER BY id DESC LIMIT 1",
                  (pid, ui.day_start(day_ms)))
    if appt:
        db.run(ctx.conn, "UPDATE appointments SET statusKey='COMPLETED' WHERE id=?", (appt["id"],))
        db.run(ctx.conn, "UPDATE session_records SET appointmentId=? WHERE id=?", (appt["id"], sid))
    log(ctx, "SESSION", "تسجيل جلسة", title, "مريضة #%d" % pid)
    raise Redirect(go("/patients/%d" % pid, "تم حفظ الجلسة"))

def session_view(ctx, sid):
    user = need_staff(ctx, "SESSIONS")
    s = db.row(ctx.conn, "SELECT s.*, p.fullName, p.phone FROM session_records s JOIN patients p ON p.id=s.patientId WHERE s.id=?", (int(sid),))
    if not s:
        raise Redirect(go("/reports", "الجلسة غير موجودة"))
    fields = [("الخدمة", s["procedureTitle"]), ("القسم", spec_label(s["specialtyKey"])), ("الطبيبة", s["doctorName"]),
              ("التاريخ", ui.ar_date(s["sessionDate"])), ("جهاز الليزر", s["laserDevice"]), ("المنطقة", s["laserArea"]),
              ("الفلوانس", s["laserFluence"]), ("النبضات", s["laserPulses"]), ("مادة الفيلر", s["fillerMaterial"]),
              ("الكمية", s["fillerVolumeMl"]), ("مناطق الحقن", s["injectionAreas"]), ("التشغيلة", s["fillerLotNumber"]),
              ("الوزن", ui.num(s["measuredWeightKg"]) if s["measuredWeightKg"] else ""),
              ("نسبة الدهون", ui.pct(ui.num(s["bodyFatPercent"])) if s["bodyFatPercent"] else ""),
              ("الكتلة العضلية", ui.num(s["muscleMassKg"]) if s["muscleMassKg"] else ""),
              ("التشخيص", s["diagnosis"]), ("الوصفة", s["prescription"]), ("خطة التغذية", s["dietPlanSummary"]),
              ("ملاحظات", s["clinicalNotes"]), ("المتابعة", ui.ar_date(s["nextFollowUpDate"]) if s["nextFollowUpDate"] else ""),
              ("المستهلكات", s["consumablesSummary"])]
    kv = "".join('<dt>%s</dt><dd>%s</dd>' % (k, ui.esc(v)) for k, v in fields if v)
    body = """
<div class="card">
  <div class="row between"><h3>%s — %s</h3>
    <div class="row"><a class="btn" href="/patients/%d">ملف المريضة</a>
    <a class="btn" href="/sessions/%d/invoice">%s الفاتورة</a></div></div>
  <dl class="kv" style="margin-top:10px">%s</dl>
  <div class="section-title">الحساب</div>
  <div class="grid g4">
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">قبل الخصم</div></div></div>
    <div class="stat rose"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">الخصم</div></div></div>
    <div class="stat gold"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">الإجمالي</div></div></div>
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">مدفوع</div></div></div>
  </div>
</div>""" % (ui.esc(s["fullName"]), ui.esc(s["procedureTitle"]), s["patientId"], s["id"], ui.icon("print", 14), kv,
             ui.icon("money", 18), ui.money(s["grossCost"] or s["cost"]), ui.icon("close", 18), ui.money(s["discountAmount"]),
             ui.icon("check", 18), ui.money(s["cost"]), ui.icon("user", 18), ui.money(s["paid"]))
    return page(ctx, "تفاصيل الجلسة", body, "")

def session_invoice(ctx, sid):
    user = need_staff(ctx, "SESSIONS")
    s = db.row(ctx.conn, "SELECT s.*, p.fullName, p.phone, p.fileNumber FROM session_records s JOIN patients p ON p.id=s.patientId WHERE s.id=?", (int(sid),))
    if not s:
        raise Redirect(go("/reports", "الجلسة غير موجودة"))
    remaining = max(0, (s["cost"] or 0) - (s["paid"] or 0))
    return _print_shell("فاتورة — " + s["fullName"], """
<h1 style="text-align:center">فاتورة جلسة</h1>
<table style="margin-bottom:12px"><tbody>
<tr><td><b>المريضة</b></td><td>%s</td><td><b>الهاتف</b></td><td>%s</td></tr>
<tr><td><b>الملف</b></td><td>%s</td><td><b>التاريخ</b></td><td>%s</td></tr>
<tr><td><b>الطبيبة</b></td><td>%s</td><td><b>القسم</b></td><td>%s</td></tr>
</tbody></table>
<table><thead><tr><th>الخدمة</th><th>قبل الخصم</th><th>الخصم</th><th>الإجمالي</th><th>المدفوع</th><th>المتبقي</th></tr></thead>
<tbody><tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr></tbody></table>
%s
<div class="small" style="margin-top:14px">الأسعار بالجنيه المصري. شكراً لاختيارك Candles Clinics.</div>
""" % (ui.esc(s["fullName"]), ui.esc(s["phone"]), ui.esc(s["fileNumber"] or "—"), ui.ar_full_date(s["sessionDate"]),
       ui.esc(s["doctorName"]), ui.esc(spec_label(s["specialtyKey"])), ui.esc(s["procedureTitle"]),
       ui.money(s["grossCost"] or s["cost"]), ui.money(s["discountAmount"]), ui.money(s["cost"]),
       ui.money(s["paid"]), ui.money(remaining),
       ('<div class="small">الوصفة: %s</div>' % ui.esc(s["prescription"])) if s["prescription"] else ""))

# ------------------------------------------------------------------ services tab
def services(ctx):
    user = need_staff(ctx, "SERVICES_DEPARTMENTS")
    conn = ctx.conn
    spec = ctx.query.get("spec") or ""
    services_rows = db.rows(conn, "SELECT * FROM clinic_services WHERE isActive=1 ORDER BY specialtyKey, id")
    if spec:
        services_rows = [s for s in services_rows if s["specialtyKey"] == spec]
    groups = {}
    for s in services_rows:
        groups.setdefault(s["specialtyKey"], []).append(s)
    tabs = "".join('<a class="tab %s" href="/services?spec=%s">%s</a>' % ("on" if spec == k else "", k, v)
                   for k, v in (("", "الكل"), ("LASER", "ليزر"), ("DERMATOLOGY", "جلدية"), ("FILLER", "فيلر وتجميل"), ("NUTRITION", "تغذية علاجية")))
    blocks = []
    for key, items in groups.items():
        cards = "".join("""<div class="card tight" style="display:flex;align-items:center;gap:12px">
  <div style="width:42px;height:42px;border-radius:13px;background:var(--rose-silk);display:grid;place-items:center;color:var(--rose)">%s</div>
  <div style="flex:1"><b>%s</b><div class="tiny muted">%s دقيقة</div></div>
  <div class="num" style="font-weight:800;color:var(--maroon)">%s ج.م</div>
</div>""" % (ui.icon("services", 18), ui.esc(s["title"]), s["durationMinutes"], ui.money(s["defaultPrice"])) for s in items)
        blocks.append('<div class="section-title">%s</div><div class="grid g2" style="gap:8px">%s</div>' % (ui.esc(spec_label(key)), cards))
    body = '<div class="tabrow">%s</div>%s' % (tabs, "".join(blocks) or '<div class="empty">لا توجد خدمات</div>')
    return page(ctx, "الخدمات", body, "SERVICES")


# ------------------------------------------------------------------ schedule calendar
def schedule_calendar(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    conn = ctx.conn
    today = datetime.date.today()
    try:
        year, month = [int(x) for x in (ctx.query.get("m") or "%d-%d" % (today.year, today.month)).split("-")]
    except ValueError:
        year, month = today.year, today.month
    first = datetime.date(year, month, 1)
    nxt = datetime.datetime(year + (month // 12), (month % 12) + 1, 1)
    mstart = int(datetime.datetime(first.year, first.month, 1).timestamp() * 1000)
    mend = int(nxt.timestamp() * 1000)
    rows = appt_rows(conn, mstart, mend, limit=800)
    if user["roleKey"] == "DOCTOR" and user.get("linkedDoctorId"):
        rows = [r for r in rows if r["doctorId"] == user["linkedDoctorId"]]
    by_day = {}
    for r in rows:
        by_day.setdefault(r["appointmentDate"], []).append(r)
    # week starts on Saturday, as the app orders its week
    lead = (first.weekday() + 2) % 7  # Monday=0 -> Saturday=0
    cells = ['<div class="cal-cell cal-head">%s</div>' % d for d in ("السبت", "الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة")]
    for _ in range(lead):
        cells.append('<div class="cal-cell cal-empty"></div>')
    d = first
    while d < nxt.date():
        ms = int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
        items = by_day.get(ms, [])
        chips = "".join('<div class="cal-chip %s">%s %s</div>' % (
            {"CONFIRMED": "c-confirmed", "WAITING": "c-waiting", "COMPLETED": "c-completed", "CANCELLED": "c-cancelled"}.get(x["statusKey"], ""),
            ui.esc(x["timeSlot"]), ui.esc(x["fullName"].split()[0])) for x in items[:3])
        more = '<div class="cal-more">+%s</div>' % ui.num(len(items) - 3) if len(items) > 3 else ""
        cls = "cal-cell" + (" cal-today" if d == today else "")
        cells.append('<a class="%s" href="/appointments?d=%d"><b class="num">%s</b>%s%s</a>' % (
            cls, (d - today).days, ui.num(d.day), chips, more))
        d += datetime.timedelta(days=1)
    prev_m = "%d-%d" % ((year - 1, 12) if month == 1 else (year, month - 1))
    next_m = "%d-%d" % ((year + 1, 1) if month == 12 else (year, month + 1))
    body = """
<div class="tabrow">
  <a class="tab" href="/appointments?v=day">اليوم</a>
  <a class="tab" href="/appointments?v=week">الأسبوع</a>
  <a class="tab" href="/appointments?v=month">الشهر</a>
  <a class="tab on" href="/appointments/calendar">تقويم العيادة</a>
  <a class="tab" href="/appointments/requests">%s حجوزات البرنامج</a>
</div>
<div class="card">
  <div class="row between"><h3>%s %s</h3>
    <div class="row"><a class="btn sm" href="/appointments/calendar?m=%s">%s السابق</a>
    <a class="btn sm" href="/appointments/calendar">الشهر الحالي</a>
    <a class="btn sm" href="/appointments/calendar?m=%s">التالي %s</a></div></div>
  <div class="cal">%s</div>
</div>
<style>
.cal{display:grid;grid-template-columns:repeat(7,1fr);gap:6px;margin-top:10px}
.cal-cell{display:block;min-height:92px;border:1px solid var(--line-soft);border-radius:12px;padding:6px 7px;background:var(--surface);color:var(--text);font-size:11.5px}
.cal-cell b{display:block;font-size:12px;color:var(--maroon);margin-bottom:3px}
.cal-head{min-height:auto;background:var(--blush);color:var(--on-blush);text-align:center;font-weight:800;font-size:11.5px}
.cal-empty{background:var(--low);border-style:dashed}
.cal-today{outline:2px solid var(--rose-bright);background:var(--rose-silk)}
.cal-chip{border-radius:7px;padding:2px 5px;margin-bottom:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.c-confirmed{background:#EAF3EE;color:#2E7D5B}.c-waiting{background:var(--amber-bg);color:var(--amber)}
.c-completed{background:var(--blush);color:var(--maroon)}.c-cancelled{background:var(--red-bg);color:var(--red)}
.cal-more{color:var(--muted);font-weight:800}
</style>""" % (ui.icon("bell", 14), ui.AR_MONTHS[month - 1], str(year), prev_m, ui.icon("arrow", 14), next_m, ui.icon("arrow", 14), "".join(cells))
    return page(ctx, "الحجوزات", body, "APPOINTMENTS")
