# -*- coding: utf-8 -*-
"""Settings, the doctor page, offers, themes and the reviews page."""
import datetime, os, shutil, time
import db, ui, auth
from common import (need_staff, need_admin, page, spec_label, log, q, go, Redirect)

def register(route):
    route("/settings")(settings)
    route("/settings/services")(s_services)
    route("/settings/services/save", ("POST",))(s_service_save)
    route("/settings/departments")(s_departments)
    route("/settings/departments/save", ("POST",))(s_department_save)
    route("/settings/doctors")(s_doctors)
    route("/settings/doctors/save", ("POST",))(s_doctor_save)
    route("/settings/clinic-profits")(s_profits)
    route("/settings/end-of-day")(s_eod)
    route("/settings/inventory")(s_inventory)
    route("/settings/inventory/save", ("POST",))(s_inventory_save)
    route("/settings/inventory/adjust", ("POST",))(s_inventory_adjust)
    route("/settings/inventory-alerts")(s_inventory_alerts)
    route("/settings/roles")(s_roles)
    route("/settings/roles/save", ("POST",))(s_role_save)
    route("/settings/roles/permissions", ("POST",))(s_role_permissions)
    route("/settings/activity-log")(s_activity)
    route("/settings/system")(s_system)
    route("/settings/system/password", ("POST",))(s_password)
    route("/settings/system/clinic", ("POST",))(s_clinic)
    route("/settings/system/backup", ("POST",))(s_backup)
    route("/settings/system/restore", ("POST",))(s_restore)
    route("/settings/system/download")(s_download)
    route("/settings/system/demo", ("POST",))(s_demo)
    route("/settings/system/clear", ("POST",))(s_clear)
    route("/doctor/(?P<did>\\d+)")(doctor_page)
    route("/reviews")(reviews)
    route("/offers")(offers)
    route("/offers/save", ("POST",))(offer_save)
    route("/offers/delete", ("POST",))(offer_delete)
    route("/settings/themes")(themes)

TABS = [("services", "الخدمات والأسعار", "services"), ("departments", "الأقسام", "grid"),
        ("doctors", "الأطباء", "doctor"), ("clinic-profits", "أرباح العيادة", "money"),
        ("end-of-day", "نهاية اليوم", "clock"), ("inventory", "المخزون", "box"),
        ("roles", "الأدوار", "shield"), ("activity-log", "سجل النشاط", "reports"),
        ("system", "الحساب والنظام", "settings")]

def _tabs(active, counts=None):
    counts = counts or {}
    out = []
    for key, label, ic in TABS:
        extra = counts.get(key)
        text = label + ((" (%s)" % extra) if extra is not None else "")
        out.append('<a class="tab %s" href="/settings/%s">%s %s</a>' % ("on" if active == key else "", key, ui.icon(ic, 14), text))
    return '<div class="tabrow">' + "".join(out) + '</div>'

def _extra_links():
    return ('<div class="row" style="margin-bottom:12px">'
            '<a class="btn sm" href="/settings/themes">%s الثيمات والمناسبات</a>'
            '<a class="btn sm" href="/offers">%s العروض</a>'
            '<a class="btn sm" href="/reviews">%s تقييمات العملاء</a>'
            '</div>') % (ui.icon("palette", 14), ui.icon("gift", 14), ui.icon("star", 14))

def settings(ctx):
    raise Redirect("/settings/services")

# ------------------------------------------------------------------ services
def s_services(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    rows = db.rows(conn, "SELECT * FROM clinic_services ORDER BY specialtyKey, id")
    search = (ctx.query.get("q") or "").strip()
    if search:
        rows = [r for r in rows if search in r["title"]]
    trs = "".join("""<tr><td>%s</td><td>%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td>
      <td><span class="pill %s">%s</span></td>
      <td><div class="row" style="gap:4px"><a class="btn sm" href="/settings/services/%d/edit">تعديل</a>
      <form method="post" action="/settings/services/save" style="display:inline">
        <input type="hidden" name="id" value="%d"><input type="hidden" name="toggle" value="1">
        <button class="btn sm" type="submit">%s</button></form></div></td></tr>""" % (
        ui.esc(r["title"]), ui.esc(spec_label(r["specialtyKey"])), ui.money(r["defaultPrice"]),
        ui.money(r["defaultConsumablesCost"]), r["durationMinutes"], "confirmed" if r["isActive"] else "gray",
        "مفعّلة" if r["isActive"] else "موقوفة", r["id"], r["id"], "إيقاف" if r["isActive"] else "تفعيل") for r in rows)
    body = _tabs("services", {"services": ui.num(len(rows))}) + _extra_links() + """
<div class="card">
  <div class="row between"><h3>الخدمات والأسعار</h3>
    <form method="get" action="/settings/services" class="row">
      <input type="text" name="q" value="%s" placeholder="ابحث عن خدمة أو جلسة..." style="width:240px">
      <button class="btn sm" type="submit">%s</button></form></div>
  <p class="small muted">أضف خدمات التجميل والعناية مع تحديد السعر وسعر المستهلكات الافتراضي.</p>
  <div class="tbl-wrap"><table><thead><tr><th>الخدمة</th><th>القسم</th><th>السعر</th><th>المستهلكات</th><th>المدة</th><th>الحالة</th><th></th></tr></thead>
  <tbody>%s</tbody></table></div>
</div>
<div class="card">
  <h3>إضافة خدمة جديدة</h3>
  <form method="post" action="/settings/services/save">
    <div class="formgrid">
      <div class="field"><label class="f">اسم الخدمة *</label><input type="text" name="title" required></div>
      <div class="field"><label class="f">القسم</label><select name="specialtyKey">%s</select></div>
      <div class="field"><label class="f">السعر (ج.م)</label><input type="number" step="0.01" name="defaultPrice" value="0"></div>
      <div class="field"><label class="f">سعر المستهلكات</label><input type="number" step="0.01" name="defaultConsumablesCost" value="0"></div>
      <div class="field"><label class="f">المدة (دقيقة)</label><input type="number" name="durationMinutes" value="30"></div>
    </div>
    <button class="btn primary" type="submit">%s إضافة خدمة</button>
  </form>
</div>""" % (ui.esc(search), ui.icon("search", 14), trs or '<tr><td colspan="7"><div class="empty">لا توجد خدمات مطابقة</div></td></tr>',
             "".join('<option value="%s">%s</option>' % (k, v) for k, v in
                     (("DERMATOLOGY", "جلدية"), ("LASER", "ليزر"), ("FILLER", "فيلر وتجميل"), ("NUTRITION", "تغذية علاجية"))),
             ui.icon("plus", 15))
    return page(ctx, "إعدادات", body, "SETTINGS")

def s_service_save(ctx):
    user = need_admin(ctx)
    f = ctx.form
    sid = int(f.get("id") or 0)
    if f.get("toggle"):
        db.run(ctx.conn, "UPDATE clinic_services SET isActive = 1 - isActive WHERE id=?", (sid,))
        raise Redirect(go("/settings/services", "تم تحديث حالة الخدمة"))
    db.run(ctx.conn, "INSERT INTO clinic_services(specialtyKey,title,defaultPrice,defaultConsumablesCost,consumablesBreakdown,"
           "durationMinutes,isActive,createdAt) VALUES(?,?,?,?,'',?,1,?)",
           (f.get("specialtyKey") or "DERMATOLOGY", f.get("title", "").strip(), float(f.get("defaultPrice") or 0),
            float(f.get("defaultConsumablesCost") or 0), int(f.get("durationMinutes") or 30), int(time.time() * 1000)))
    log(ctx, "SETTINGS", "إضافة خدمة", f.get("title", ""), "")
    raise Redirect(go("/settings/services", "تمت إضافة الخدمة"))

# ------------------------------------------------------------------ departments
def s_departments(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    rows = db.rows(conn, "SELECT * FROM clinic_specialties ORDER BY id")
    cards = "".join("""<div class="card tight" style="display:flex;align-items:center;gap:12px">
  <div style="width:42px;height:42px;border-radius:13px;background:var(--blush);display:grid;place-items:center;color:var(--maroon)">%s</div>
  <div style="flex:1"><b>%s</b><div class="tiny muted">%s • %s</div></div>
  <span class="pill %s">%s</span>
  <a class="btn sm" href="/settings/departments/%d/edit">تعديل</a>
  <form method="post" action="/settings/departments/save"><input type="hidden" name="id" value="%d">
    <input type="hidden" name="toggle" value="1"><button class="btn sm" type="submit">%s</button></form>
</div>""" % (ui.icon("grid", 18), ui.esc(r["labelAr"]), ui.esc(r["key"]), ui.esc(r["defaultDoctorName"] or "—"),
             "confirmed" if r["isActive"] else "gray", "مفعّل" if r["isActive"] else "موقوف", r["id"], r["id"],
             "إيقاف" if r["isActive"] else "تفعيل") for r in rows)
    body = _tabs("departments") + _extra_links() + """
<div class="card"><h3>الأقسام والتخصصات</h3><p class="small muted">أقسام العيادة كما تظهر في التطبيق.</p>
<div class="grid" style="gap:8px">%s</div></div>
<div class="card"><h3>إضافة قسم</h3>
  <form method="post" action="/settings/departments/save">
    <div class="formgrid">
      <div class="field"><label class="f">اسم القسم *</label><input type="text" name="labelAr" required></div>
      <div class="field"><label class="f">المفتاح (إنجليزي)</label><input type="text" name="key" placeholder="SKIN"></div>
      <div class="field"><label class="f">الطبيبة الافتراضية</label><input type="text" name="defaultDoctorName"></div>
    </div>
    <button class="btn primary" type="submit">%s إضافة قسم</button>
  </form></div>""" % (cards, ui.icon("plus", 15))
    return page(ctx, "إعدادات", body, "SETTINGS")

def s_department_save(ctx):
    user = need_admin(ctx)
    f = ctx.form
    did = int(f.get("id") or 0)
    if f.get("toggle"):
        db.run(ctx.conn, "UPDATE clinic_specialties SET isActive = 1 - isActive WHERE id=?", (did,))
        raise Redirect(go("/settings/departments", "تم التحديث"))
    key = (f.get("key") or f.get("labelAr") or "").strip().upper().replace(" ", "_")
    db.run(ctx.conn, "INSERT INTO clinic_specialties(key,labelAr,defaultDoctorName,colorHex,iconKey,isBuiltIn,isActive,createdAt)"
           " VALUES(?,?,?,?, 'SPA',0,1,?)", (key, f.get("labelAr", "").strip(), f.get("defaultDoctorName", ""),
                                           0xFF6D2849, int(time.time() * 1000)))
    log(ctx, "SETTINGS", "إضافة قسم", f.get("labelAr", ""), "")
    raise Redirect(go("/settings/departments", "تمت إضافة القسم"))

# ------------------------------------------------------------------ doctors
def s_doctors(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    rows = db.rows(conn, "SELECT * FROM doctors ORDER BY id")
    days = {"7": "السبت", "1": "الأحد", "2": "الاثنين", "3": "الثلاثاء", "4": "الأربعاء", "5": "الخميس", "6": "الجمعة"}
    cards = "".join("""<div class="card tight prow prow-doc">
  <div class="av">%s</div>
  <div class="nm"><b>%s</b><div class="mt tiny muted">%s • %s • نسبة %s</div></div>
  <div class="sp">%s</div>
  <div class="ph num">%s</div>
  <div class="pc num">%s</div>
  <div class="wd">%s</div>
  <div class="row" style="gap:6px;flex-wrap:nowrap">
    <a class="btn sm" href="/doctor/%d">صفحة الطبيب</a>
    <a class="btn sm" href="/settings/doctors/%d/edit">تعديل</a>
    <form method="post" action="/settings/doctors/toggle"><input type="hidden" name="id" value="%d">
      <button class="btn sm" type="submit">%s</button></form>
  </div>
</div>""" % (ui.icon("doctor", 20), ui.esc(r["name"]), ui.esc(spec_label(r["specialtyKey"])), ui.esc(r["phone"]),
             ui.pct(ui.num(r["commissionPercent"])), ui.esc(spec_label(r["specialtyKey"])), ui.esc(r["phone"]),
             ui.pct(ui.num(r["commissionPercent"])),
             "، ".join(days.get(d.strip(), "") for d in r["workingDaysCsv"].split(",") if d.strip()),
             r["id"], r["id"], r["id"], "إيقاف" if r["isActive"] else "تفعيل") for r in rows)
    body = _tabs("doctors") + _extra_links() + """
<div class="card"><div class="row between"><h3>الأطباء والمستحقات</h3>
  <a class="btn sm" target="_blank" href="/reports/print?kind=profits&period=month">%s طباعة كشف مستحقات</a></div>
  <p class="small muted">أضف أطباء العيادة وحدد جدول مواعيدهم ونسبة كل طبيب ليتم حساب مستحقاتهم تلقائياً.</p>
  <div class="phead prow-doc-head"><span></span><span>الطبيبة</span><span>التخصص</span><span>الهاتف</span><span>النسبة</span><span>أيام العمل</span><span></span></div>
  <div class="grid" style="gap:8px">%s</div></div>
<div class="card"><h3>إضافة طبيب جديد</h3>
  <form method="post" action="/settings/doctors/save">
    <div class="formgrid">
      <div class="field"><label class="f">اسم الطبيبة *</label><input type="text" name="name" required></div>
      <div class="field"><label class="f">القسم</label><select name="specialtyKey">%s</select></div>
      <div class="field"><label class="f">الهاتف</label><input type="tel" name="phone"></div>
      <div class="field"><label class="f">نسبة الطبيبة %%(من الجلسة)</label><input type="number" step="0.5" name="commissionPercent" value="40"></div>
      <div class="field"><label class="f">من ساعة</label><input type="number" name="workStartHour" value="10"></div>
      <div class="field"><label class="f">إلى ساعة</label><input type="number" name="workEndHour" value="21"></div>
    </div>
    <div class="field"><label class="f">أيام العمل</label>
      <div class="row">%s</div></div>
    <button class="btn primary" type="submit">%s إضافة طبيب</button>
  </form></div>""" % (ui.icon("print", 14), cards or '<div class="empty">لا يوجد أطباء مسجلين</div>',
                    "".join('<option value="%s">%s</option>' % (k, v) for k, v in
                            (("DERMATOLOGY", "جلدية"), ("LASER", "ليزر"), ("FILLER", "فيلر وتجميل"), ("NUTRITION", "تغذية علاجية"))),
                    "".join('<label class="switch"><input type="checkbox" name="day_%s" value="1" %s> %s</label>'
                            % (k, "checked" if k in ("7", "1", "2", "3", "4", "5") else "", v) for k, v in days.items()),
                    ui.icon("plus", 15))
    return page(ctx, "إعدادات", body, "SETTINGS")

def s_doctor_save(ctx):
    user = need_admin(ctx)
    f = ctx.form
    days = [k for k in ("7", "1", "2", "3", "4", "5", "6") if f.get("day_" + k)]
    db.run(ctx.conn, "INSERT INTO doctors(name,specialtyKey,phone,photoUri,commissionPercent,isActive,workingDaysCsv,"
           "workStartHour,workEndHour,daySchedulesSerialized,createdAt) VALUES(?,?,?,'',?,1,?,?,?,'',?)",
           (f.get("name", "").strip(), f.get("specialtyKey") or "DERMATOLOGY", f.get("phone", ""),
            float(f.get("commissionPercent") or 40), ",".join(days) or "7,1,2,3,4,5",
            int(f.get("workStartHour") or 10), int(f.get("workEndHour") or 21), int(time.time() * 1000)))
    log(ctx, "SETTINGS", "إضافة طبيب", f.get("name", ""), "")
    raise Redirect(go("/settings/doctors", "تمت إضافة الطبيبة"))

# ------------------------------------------------------------------ doctor page
def doctor_page(ctx, did):
    user = need_staff(ctx, "DOCTOR_PAGE")
    conn = ctx.conn
    d = db.row(conn, "SELECT * FROM doctors WHERE id=?", (int(did),))
    if not d:
        raise Redirect(go("/settings/doctors", "الطبيبة غير موجودة"))
    period = ctx.query.get("period", "month")
    import pages_reports
    start, end, label = pages_reports.period_bounds(period)
    s = pages_reports.summary(conn, start, end, d["id"])
    by_day = {}
    for x in s["sessions"]:
        k = ui.day_start(x["sessionDate"])
        by_day.setdefault(k, [0, 0.0, 0.0])
        by_day[k][0] += 1
        by_day[k][1] += x["cost"] or 0
        by_day[k][2] += x["doctorShareAmount"] or 0
    day_rows = "".join('<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td></tr>' % (
        ui.ar_full_date(k), ui.num(v[0]), ui.money(v[1]), ui.money(v[2])) for k, v in sorted(by_day.items(), reverse=True))
    days = {"7": "السبت", "1": "الأحد", "2": "الاثنين", "3": "الثلاثاء", "4": "الأربعاء", "5": "الخميس", "6": "الجمعة"}
    body = """
<div class="card">
  <div class="row" style="gap:12px">
    <div style="width:58px;height:58px;border-radius:18px;background:var(--blush);display:grid;place-items:center;color:var(--maroon);overflow:hidden">%s</div>
    <div><h2>%s</h2><div class="small muted">%s • %s</div>
    <div class="small muted">%s — %s:00 إلى %s:00</div></div>
  </div>
  <div class="row" style="gap:8px;margin-top:14px;flex-wrap:wrap">
    <a class="btn" target="_blank" href="/reports/print?kind=profits&period=%s">%s طباعة الكشف</a>
    <a class="btn" href="/settings/doctors">رجوع</a>
  </div>
  <div class="grid g4" style="margin-top:12px">
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">جلسات</div></div></div>
    <div class="stat gold"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">إجمالي الإيراد</div></div></div>
    <div class="stat rose"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">حصة الطبيبة</div></div></div>
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">صافي العيادة</div></div></div>
  </div>
</div>
<div class="row" style="margin-bottom:10px">%s
  <form method="post" action="/settings/doctors/photo" enctype="multipart/form-data" class="row" style="gap:6px">
    <input type="hidden" name="id" value="%d">
    <input type="file" name="photo" accept="image/*" style="width:210px">
    <button class="btn sm" type="submit">حفظ الصورة</button>
  </form>
</div>
<div class="card"><h3>كشف الحساب · %s</h3>
  <div class="tbl-wrap"><table><thead><tr><th>اليوم</th><th>جلسات</th><th>الإيراد</th><th>حصة الطبيبة</th></tr></thead>
  <tbody>%s</tbody></table></div>
</div>""" % (('<img src="%s" style="width:58px;height:58px;object-fit:cover">' % ui.esc(d["photoUri"])) if d["photoUri"] else ui.icon("doctor", 26),
             ui.esc(d["name"]), ui.esc(spec_label(d["specialtyKey"])), ui.esc(d["phone"]),
             "، ".join(days.get(x.strip(), "") for x in d["workingDaysCsv"].split(",") if x.strip()),
             d["workStartHour"], d["workEndHour"], period, ui.icon("print", 14),
             ui.icon("services", 18), ui.num(len(s["sessions"])), ui.icon("money", 18), ui.money(s["billed"]),
             ui.icon("user", 18), ui.money(s["shares"]), ui.icon("check", 18), ui.money(s["billed"] - s["shares"] - s["consumables"]),
             "".join('<a class="btn sm %s" href="/doctor/%d?period=%s">%s</a>' % ("primary" if period == p else "", d["id"], p, lbl)
                     for p, lbl in (("today", "اليوم"), ("week", "هذا الأسبوع"), ("month", "هذا الشهر"))),
             d["id"], label, day_rows or '<tr><td colspan="4"><div class="empty">لا توجد جلسات في الفترة</div></td></tr>')
    return page(ctx, "صفحة الطبيب", body, "SETTINGS")

# ------------------------------------------------------------------ profits / end of day
def s_profits(ctx):
    user = need_admin(ctx)
    import pages_reports
    period = ctx.query.get("period", "month")
    start, end, label = pages_reports.period_bounds(period)
    s = pages_reports.summary(ctx.conn, start, end)
    by_day = {}
    for x in s["sessions"]:
        k = ui.day_start(x["sessionDate"])
        by_day.setdefault(k, [0, 0.0, 0.0])
        by_day[k][0] += 1
        by_day[k][1] += x["cost"] or 0
        by_day[k][2] += x["doctorShareAmount"] or 0
    rows = "".join('<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td></tr>' % (
        ui.ar_full_date(k), ui.num(v[0]), ui.money(v[1]), ui.money(v[2])) for k, v in sorted(by_day.items(), reverse=True))
    body = _tabs("clinic-profits") + """
<div class="card">
  <div class="row between"><h3>أرباح العيادة</h3>
    <div class="row"><a class="btn sm" target="_blank" href="/reports/print?kind=profits&period=%s">%s طباعة أرباح الفترة</a>
    <a class="btn sm" href="/reports/csv?kind=profits&period=%s">%s تصدير CSV</a>
    <a class="btn sm" target="_blank" href="/reports/print?kind=daily&period=%s">%s طباعة التقرير المالي</a></div></div>
  <div class="row" style="margin:10px 0">%s</div>
  <div class="grid g4">
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">إجمالي الإيرادات</div></div></div>
    <div class="stat rose"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">مصروفات ومستهلكات</div></div></div>
    <div class="stat gold"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">صافي الربح</div></div></div>
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">حصة الأطباء</div></div></div>
  </div>
</div>
<div class="card"><h3>تفاصيل الأرباح اليومية · %s</h3>
  <div class="tbl-wrap"><table><thead><tr><th>اليوم</th><th>جلسات</th><th>الإيراد</th><th>حصة الأطباء</th></tr></thead>
  <tbody>%s</tbody></table></div>
</div>""" % (period, ui.icon("print", 14), period, ui.icon("backup", 14), period, ui.icon("print", 14),
             "".join('<a class="btn sm %s" href="/settings/clinic-profits?period=%s">%s</a>' % ("primary" if period == p else "", p, lbl)
                     for p, lbl in (("today", "اليوم"), ("week", "هذا الأسبوع"), ("month", "هذا الشهر"))),
             ui.icon("money", 18), ui.money(s["billed"]), ui.icon("reports", 18), ui.money(s["expenses_total"] + s["consumables"]),
             ui.icon("check", 18), ui.money(s["net"]), ui.icon("user", 18), ui.money(s["shares"]),
             label, rows or '<tr><td colspan="4"><div class="empty">لا توجد أرباح أو جلسات ضمن هذه الفترة</div></td></tr>')
    return page(ctx, "إعدادات", body, "SETTINGS")

def s_eod(ctx):
    user = need_admin(ctx)
    import pages_reports
    day = ctx.query.get("day") or datetime.date.today().isoformat()
    d = datetime.date.fromisoformat(day)
    start = int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
    end = start + 86400000
    s = pages_reports.summary(ctx.conn, start, end)
    rows = "".join('<tr><td>%s</td><td>%s</td><td>%s</td><td class="num">%s</td><td class="num">%s</td></tr>' % (
        ui.esc(x["procedureTitle"]), ui.esc(x["fullName"]), ui.esc(x["doctorName"]), ui.money(x["cost"]), ui.money(x["paid"]))
        for x in s["sessions"])
    body = _tabs("end-of-day") + """
<div class="card">
  <div class="row between"><h3>نهاية اليوم · %s</h3>
    <div class="row">
      <form method="get" action="/settings/end-of-day" class="row">
        <input type="date" lang="en-CA" name="day" value="%s"><button class="btn sm" type="submit">عرض</button></form>
      <a class="btn sm" target="_blank" href="/reports/print?kind=eod&day=%s">%s طباعة تقرير نهاية اليوم</a></div></div>
  <div class="grid g4" style="margin:10px 0">
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">الجلسات</div></div></div>
    <div class="stat gold"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">الإيرادات</div></div></div>
    <div class="stat rose"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">المصروفات</div></div></div>
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">الصافي</div></div></div>
  </div>
  <div class="tbl-wrap"><table><thead><tr><th>الخدمة</th><th>المريضة</th><th>الطبيبة</th><th>السعر</th><th>المدفوع</th></tr></thead>
  <tbody>%s</tbody></table></div>
</div>""" % (ui.ar_full_date(start), day, day, ui.icon("print", 14),
             ui.icon("services", 18), ui.num(len(s["sessions"])), ui.icon("money", 18), ui.money(s["billed"]),
             ui.icon("reports", 18), ui.money(s["expenses_total"]), ui.icon("check", 18), ui.money(s["net"]),
             rows or '<tr><td colspan="5"><div class="empty">لا توجد جلسات مسجلة في هذا اليوم</div></td></tr>')
    return page(ctx, "إعدادات", body, "SETTINGS")

# ------------------------------------------------------------------ inventory
def s_inventory(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    mode = ctx.query.get("mode", "all")
    rows = db.rows(conn, "SELECT * FROM inventory_items ORDER BY name")
    low = [r for r in rows if r["stockQuantity"] <= r["minStockAlert"]]
    out = [r for r in rows if r["stockQuantity"] <= 0]
    if mode == "low":
        rows = low
    elif mode == "out":
        rows = out
    trs = "".join("""<tr><td>%s<div class="tiny muted">%s</div></td><td class="num">%s %s</td><td class="num">%s</td>
      <td class="num">%s</td><td><span class="pill %s">%s</span></td>
      <td><div class="row" style="gap:4px"><a class="btn sm" href="/settings/inventory/%d/edit">تعديل</a>
      <form method="post" action="/settings/inventory/adjust" class="row" style="gap:4px">
        <input type="hidden" name="id" value="%d">
        <input type="number" step="0.5" name="delta" placeholder="+/-" style="width:70px;padding:5px 7px">
        <button class="btn sm" type="submit">رصيد</button></form></div></td></tr>""" % (
        ui.esc(r["name"]), ui.esc(r["category"]), ui.num(r["stockQuantity"]), ui.esc(r["unit"]),
        ui.num(r["minStockAlert"]), ui.money(r["unitCost"]),
        "cancelled" if r["stockQuantity"] <= 0 else ("waiting" if r["stockQuantity"] <= r["minStockAlert"] else "confirmed"),
        "نفد" if r["stockQuantity"] <= 0 else ("منخفض" if r["stockQuantity"] <= r["minStockAlert"] else "متاح"),
        r["id"], r["id"]) for r in rows)
    body = _tabs("inventory", {"inventory": ui.num(len(low))}) + """
<div class="card">
  <div class="row between"><h3>المخزون والمستهلكات</h3>
    <div class="row">
      <a class="btn sm %s" href="/settings/inventory?mode=all">الكل (%s)</a>
      <a class="btn sm %s" href="/settings/inventory?mode=low">منخفض المخزون</a>
      <a class="btn sm %s" href="/settings/inventory?mode=out">نفد بالكامل</a>
      <a class="btn sm" href="/settings/inventory-alerts">%s تنبيهات المخزون</a></div></div>
  <p class="small muted">أضف مستهلكات الليزر وفيالات الفيلر والمكملات الغذائية مع حد التنبيه وتكلفة الوحدة لخصمها تلقائياً عند تسجيل الجلسات.</p>
  <div class="tbl-wrap"><table><thead><tr><th>الصنف</th><th>المتوفر</th><th>حد التنبيه</th><th>تكلفة الوحدة</th><th>الحالة</th><th>تعديل</th></tr></thead>
  <tbody>%s</tbody></table></div>
</div>
<div class="card"><h3>إضافة صنف للمخزون</h3>
  <form method="post" action="/settings/inventory/save">
    <div class="formgrid">
      <div class="field"><label class="f">اسم الصنف *</label><input type="text" name="name" required></div>
      <div class="field"><label class="f">التصنيف</label><input type="text" name="category" value="مستهلكات طبية"></div>
      <div class="field"><label class="f">الوحدة</label><input type="text" name="unit" value="وحدة"></div>
      <div class="field"><label class="f">الكمية</label><input type="number" step="0.5" name="stockQuantity" value="0"></div>
      <div class="field"><label class="f">حد التنبيه</label><input type="number" step="0.5" name="minStockAlert" value="5"></div>
      <div class="field"><label class="f">تكلفة الوحدة</label><input type="number" step="0.01" name="unitCost" value="0"></div>
    </div>
    <button class="btn primary" type="submit">%s إضافة للمخزون</button>
  </form></div>""" % ("primary" if mode == "all" else "", ui.num(len(db.rows(conn, "SELECT id FROM inventory_items"))),
                    "primary" if mode == "low" else "", "primary" if mode == "out" else "", ui.icon("bell", 14),
                    trs or '<tr><td colspan="6"><div class="empty">لا توجد أصناف مطابقة للفيلتر المحدد</div></td></tr>',
                    ui.icon("plus", 15))
    return page(ctx, "إعدادات", body, "SETTINGS")

def s_inventory_save(ctx):
    user = need_admin(ctx)
    f = ctx.form
    db.run(ctx.conn, "INSERT INTO inventory_items(name,category,unit,stockQuantity,minStockAlert,unitCost,createdAt)"
           " VALUES(?,?,?,?,?,?,?)", (f.get("name", "").strip(), f.get("category") or "مستهلكات طبية",
           f.get("unit") or "وحدة", float(f.get("stockQuantity") or 0), float(f.get("minStockAlert") or 5),
           float(f.get("unitCost") or 0), int(time.time() * 1000)))
    log(ctx, "INVENTORY", "إضافة صنف", f.get("name", ""), "")
    raise Redirect(go("/settings/inventory", "تمت إضافة الصنف"))

def s_inventory_adjust(ctx):
    user = need_admin(ctx)
    iid = int(ctx.form.get("id") or 0)
    try:
        delta = float(ctx.form.get("delta") or 0)
    except ValueError:
        delta = 0
    db.run(ctx.conn, "UPDATE inventory_items SET stockQuantity = max(0, stockQuantity + ?) WHERE id=?", (delta, iid))
    log(ctx, "INVENTORY", "تعديل رصيد", "#%d" % iid, "%+g" % delta)
    raise Redirect(go("/settings/inventory", "تم تعديل الرصيد"))

def s_inventory_alerts(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    low = db.rows(conn, "SELECT * FROM inventory_items WHERE stockQuantity <= minStockAlert ORDER BY stockQuantity")
    rows = "".join('<tr><td>%s</td><td>%s</td><td class="num">%s / %s %s</td></tr>' % (
        ui.esc(i["name"]), ui.esc(i["category"]), ui.num(i["stockQuantity"]), ui.num(i["minStockAlert"]), ui.esc(i["unit"])) for i in low)
    body = _tabs("inventory") + """
<div class="card"><div class="row between"><h3>تنبيهات المخزون</h3>
  <a class="btn sm" href="/settings/inventory">المخزون</a></div>
  <p class="small muted">الأصناف اللي وصلت لحد التنبيه أو أقل.</p>
  <table><thead><tr><th>الصنف</th><th>التصنيف</th><th>المتوفر / الحد</th></tr></thead>
  <tbody>%s</tbody></table></div>""" % (rows or '<tr><td colspan="3"><div class="empty">كل الأصناف متاحة</div></td></tr>')
    return page(ctx, "إعدادات", body, "SETTINGS")

# ------------------------------------------------------------------ roles
def s_roles(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    users = db.rows(conn, "SELECT * FROM user_accounts ORDER BY id")
    cards = []
    for u in users:
        perms = auth.parse_permissions(u["pagePermissionsSerialized"])
        perm_rows = "".join('<label class="switch" style="min-width:200px"><input type="checkbox" name="p_%s" value="1" %s> %s</label>'
                            % (key, "checked" if perms.get(key, True) else "", label) for key, label, _ in auth.PERMISSION_PAGES)
        cards.append("""<div class="card">
  <div><b>%s</b> <span class="pill completed">%s</span>
    <div class="tiny muted">%s • %s</div></div>
  <div class="row" style="gap:8px;margin-top:10px"><a class="btn sm" href="/settings/roles/%d/edit">تعديل الحساب</a>
    <a class="btn sm" href="/settings/roles?edit=%d">الصلاحيات</a></div>
  %s
</div>""" % (ui.esc(u["displayName"]), ui.esc(auth.ROLES.get(u["roleKey"], u["roleKey"])), ui.esc(u["username"]),
             "نشط" if u["isActive"] else "موقوف", u["id"], u["id"],
             ("""<form method="post" action="/settings/roles/permissions" style="margin-top:10px">
  <input type="hidden" name="id" value="%d">
  <div class="row" style="gap:6px 18px">%s</div>
  <button class="btn primary sm" type="submit" style="margin-top:10px">حفظ الصلاحيات</button>
</form>""" % (u["id"], perm_rows)) if ctx.query.get("edit") == str(u["id"]) else
             '<div class="tiny muted" style="margin-top:6px">%s</div>' % " • ".join(
                 label for key, label, _ in auth.PERMISSION_PAGES if perms.get(key, True))))
    body = _tabs("roles") + """
<div class="card"><h3>الأدوار والصلاحيات</h3>
  <p class="small muted">إدارة أدوار وحسابات Candles Clinics. أنشئ حسابات دخول للأطباء والاستقبال والسكرتارية وحدد صلاحيات كل صفحة بدقة.</p>
  <p class="small muted">نطاق صلاحيات دورك الحالي: <b>%s</b></p>
</div>
%s
<div class="card"><h3>إضافة دور / مستخدم</h3>
  <form method="post" action="/settings/roles/save">
    <div class="formgrid">
      <div class="field"><label class="f">الاسم المعروض *</label><input type="text" name="displayName" required></div>
      <div class="field"><label class="f">اسم المستخدم *</label><input type="text" name="username" required></div>
      <div class="field"><label class="f">كلمة المرور *</label><input type="password" name="password" required></div>
      <div class="field"><label class="f">الدور</label><select name="roleKey">%s</select></div>
      <div class="field"><label class="f">ربط بطبيبة</label><select name="linkedDoctorId"><option value="">—</option>%s</select></div>
    </div>
    <button class="btn primary" type="submit">%s إضافة مستخدم</button>
  </form></div>""" % (ui.esc(auth.ROLES.get(user["roleKey"], "")), "".join(cards),
                    "".join('<option value="%s">%s</option>' % (k, v) for k, v in auth.ROLES.items()),
                    "".join('<option value="%d">%s</option>' % (d["id"], ui.esc(d["name"]))
                            for d in db.rows(conn, "SELECT id,name FROM doctors")), ui.icon("plus", 15))
    return page(ctx, "إعدادات", body, "SETTINGS")

def s_role_save(ctx):
    user = need_admin(ctx)
    f = ctx.form
    username = (f.get("username") or "").strip()
    if db.one(ctx.conn, "SELECT count(*) FROM user_accounts WHERE username=?", (username,)):
        raise Redirect(go("/settings/roles", "اسم المستخدم مستخدم بالفعل"))
    salt = auth.new_salt()
    role = f.get("roleKey") or "SECRETARY"
    db.run(ctx.conn, "INSERT INTO user_accounts(username,displayName,passwordHash,passwordSalt,roleKey,linkedDoctorId,"
           "canManageAppointments,canManagePatients,canRecordSessions,canManageInventory,canViewFinancials,canManageSettings,"
           "pagePermissionsSerialized,isActive,createdAt) VALUES(?,?,?,?,?,?,1,1,?,?,?,?,'',1,?)",
           (username, f.get("displayName", "").strip(), auth.hash_password(f.get("password") or "", salt), salt,
            role, int(f.get("linkedDoctorId") or 0) or None,
            1 if role == "DOCTOR" else 0, 1 if role == "ADMIN" else 0,
            1 if role == "ADMIN" else 0, 1 if role == "ADMIN" else 0, int(time.time() * 1000)))
    log(ctx, "SETTINGS", "إضافة مستخدم", username, role)
    raise Redirect(go("/settings/roles", "تمت إضافة المستخدم"))

def s_role_permissions(ctx):
    user = need_admin(ctx)
    uid = int(ctx.form.get("id") or 0)
    perms = {key: bool(ctx.form.get("p_" + key)) for key, _, _ in auth.PERMISSION_PAGES}
    db.run(ctx.conn, "UPDATE user_accounts SET pagePermissionsSerialized=? WHERE id=?", (auth.serialize_permissions(perms), uid))
    log(ctx, "SETTINGS", "تعديل صلاحيات", "#%d" % uid, "")
    raise Redirect(go("/settings/roles", "تم حفظ الصلاحيات"))

# ------------------------------------------------------------------ activity log
def s_activity(ctx):
    user = need_admin(ctx)
    rows = db.rows(ctx.conn, "SELECT * FROM user_activity_logs ORDER BY timestamp DESC LIMIT 200")
    trs = "".join('<tr><td class="tiny">%s</td><td>%s</td><td>%s</td><td>%s</td><td class="tiny muted">%s</td></tr>' % (
        ui.dt(r["timestamp"]).strftime("%Y-%m-%d %H:%M"), ui.esc(r["actorDisplayName"]), ui.esc(r["actionType"]),
        ui.esc(r["targetTitle"]), ui.esc(r["details"])) for r in rows)
    body = _tabs("activity-log", {"activity-log": ui.num(len(rows))}) + """
<div class="card"><h3>سجل النشاط</h3>
  <p class="small muted">كل عمليات الإضافة والتعديل والحذف داخل البرنامج.</p>
  <div class="tbl-wrap"><table><thead><tr><th>الوقت</th><th>المستخدم</th><th>العملية</th><th>الهدف</th><th>تفاصيل</th></tr></thead>
  <tbody>%s</tbody></table></div></div>""" % (trs or '<tr><td colspan="5"><div class="empty">لا يوجد نشاط بعد</div></td></tr>')
    return page(ctx, "إعدادات", body, "SETTINGS")

# ------------------------------------------------------------------ system
def s_system(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    counts = {t: db.one(conn, "SELECT count(*) FROM " + t) or 0 for t in ("patients", "appointments", "session_records")}
    last = db.setting(conn, "last_backup", "")
    body = _tabs("system") + """
<div class="card">
  <h3>حسابي</h3>
  <p class="small muted">%s • %s</p>
  <form method="post" action="/settings/system/password">
    <div class="formgrid">
      <div class="field"><label class="f">كلمة المرور الجديدة</label><input type="password" name="password" required></div>
      <div class="field"><label class="f">تأكيد كلمة المرور</label><input type="password" name="password2" required></div>
    </div>
    <button class="btn primary" type="submit">حفظ كلمة المرور</button>
  </form>
</div>
<div class="card">
  <h3>بيانات العيادة</h3>
  <form method="post" action="/settings/system/clinic">
    <div class="formgrid">
      <div class="field"><label class="f">اسم العيادة</label><input type="text" name="clinic_name" value="%s"></div>
      <div class="field"><label class="f">رقم واتساب العيادة (لتأكيد الحجوزات)</label><input type="text" name="clinic_whatsapp" value="%s"></div>
      <div class="field"><label class="f">هاتف العيادة</label><input type="text" name="clinic_phone" value="%s"></div>
      <div class="field"><label class="f">العنوان</label><input type="text" name="clinic_address" value="%s"></div>
    </div>
    <button class="btn primary" type="submit">حفظ البيانات</button>
  </form>
</div>
<div class="card">
  <h3>النسخ الاحتياطي</h3>
  <p class="small muted">آخر نسخة احتياطية: %s</p>
  <div class="row">
    <form method="post" action="/settings/system/backup"><button class="btn primary" type="submit">%s نسخ الآن</button></form>
    <a class="btn" href="/settings/system/download">%s تنزيل ملف النسخة</a>
  </div>
  <div class="hint" style="margin-top:10px">الاسترجاع: حط ملف النسخة باسم <b>restore.db</b> جوه مجلد <b>data</b> جنب البرنامج، وبعدين اضغط استرجاع.</div>
  <form method="post" action="/settings/system/restore" style="margin-top:8px" data-confirm="استرجاع النسخة هيستبدل البيانات الحالية. متأكد؟">
    <button class="btn danger" type="submit">%s استرجاع</button>
  </form>
</div>
<div class="card">
  <h3>التخزين المحلي (SQLite)</h3>
  <p class="small muted">مرضى: %s • مواعيد: %s • جلسات: %s</p>
  <div class="row">
    <form method="post" action="/settings/system/demo"><button class="btn" type="submit">تحميل بيانات تجريبية</button></form>
    <form method="post" action="/settings/system/clear" data-confirm="هل أنت متأكد من حذف جميع ملفات المرضى والمواعيد وسجل الجلسات؟">
      <button class="btn danger" type="submit">مسح قاعدة البيانات المحلية</button></form>
  </div>
</div>""" % (ui.esc(user["displayName"]), ui.esc(auth.ROLES.get(user["roleKey"], "")),
             ui.esc(db.setting(conn, "clinic_name", "Candles Clinics")), ui.esc(db.setting(conn, "clinic_whatsapp")),
             ui.esc(db.setting(conn, "clinic_phone")), ui.esc(db.setting(conn, "clinic_address")),
             ui.esc(last or "لا توجد نسخة بعد"), ui.icon("backup", 15), ui.icon("backup", 15), ui.icon("backup", 15),
             ui.num(counts["patients"]), ui.num(counts["appointments"]), ui.num(counts["session_records"]))
    return page(ctx, "إعدادات", body, "SETTINGS")

def s_password(ctx):
    user = need_admin(ctx)
    pw, pw2 = ctx.form.get("password") or "", ctx.form.get("password2") or ""
    if len(pw) < 4:
        raise Redirect(go("/settings/system", "كلمة المرور قصيرة"))
    if pw != pw2:
        raise Redirect(go("/settings/system", "كلمتا المرور غير متطابقتين"))
    salt = auth.new_salt()
    db.run(ctx.conn, "UPDATE user_accounts SET passwordHash=?, passwordSalt=? WHERE id=?",
           (auth.hash_password(pw, salt), salt, user["id"]))
    log(ctx, "AUTH", "تغيير كلمة المرور", user["displayName"], "")
    raise Redirect(go("/settings/system", "تم تغيير كلمة المرور"))

def s_clinic(ctx):
    need_admin(ctx)
    for k in ("clinic_name", "clinic_whatsapp", "clinic_phone", "clinic_address"):
        if k in ctx.form:
            db.set_setting(ctx.conn, k, ctx.form[k])
    raise Redirect(go("/settings/system", "تم حفظ بيانات العيادة"))

def s_backup(ctx):
    need_admin(ctx)
    src = db.DB_PATH
    folder = os.path.join(os.path.dirname(src), "backups")
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dst = os.path.join(folder, "candles-%s.db" % stamp)
    ctx.conn.commit()
    shutil.copy2(src, dst)
    db.set_setting(ctx.conn, "last_backup", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    log(ctx, "BACKUP", "نسخة احتياطية", os.path.basename(dst), "")
    raise Redirect(go("/settings/system", "تم أخذ نسخة احتياطية"))

def s_restore(ctx):
    need_admin(ctx)
    folder = os.path.join(os.path.dirname(db.DB_PATH))
    candidate = os.path.join(folder, "restore.db")
    if not os.path.exists(candidate):
        raise Redirect(go("/settings/system", "مفيش ملف restore.db جوه مجلد data"))
    shutil.copy2(candidate, db.DB_PATH)
    log(ctx, "BACKUP", "استرجاع نسخة", "restore.db", "")
    raise Redirect(go("/settings/system", "تم الاسترجاع"))

def s_download(ctx):
    need_admin(ctx)
    return ("file", db.DB_PATH, "application/x-sqlite3")

def s_demo(ctx):
    need_admin(ctx)
    import seed
    seed.fill(ctx.conn)
    ctx.conn.commit()
    raise Redirect(go("/settings/system", "تم تحميل بيانات تجريبية"))

def s_clear(ctx):
    need_admin(ctx)
    for t in ("session_ratings", "session_records", "appointments", "patient_accounts", "patients", "clinic_expenses",
              "user_activity_logs"):
        db.run(ctx.conn, "DELETE FROM " + t)
    log(ctx, "SYSTEM", "مسح قاعدة البيانات", "", "")
    raise Redirect(go("/settings/system", "تم مسح البيانات"))

# ------------------------------------------------------------------ reviews
def reviews(ctx):
    user = need_staff(ctx)
    conn = ctx.conn
    rows = db.rows(conn, ("SELECT r.*, p.fullName, a.serviceName FROM session_ratings r "
                          "JOIN patients p ON p.id=r.patientId LEFT JOIN appointments a ON a.id=r.appointmentId "
                          "ORDER BY r.updatedAt DESC LIMIT 100"))
    avg = db.one(conn, "SELECT AVG(stars) FROM session_ratings") or 0
    cards = "".join("""<div class="card tight"><div class="row between"><b>%s</b>
      <span class="stars">%s</span></div>
      <div class="tiny muted">%s • %s</div>
      <div class="small" style="margin-top:4px">%s</div></div>""" % (
        ui.esc(r["fullName"]), "★" * r["stars"], ui.esc(r["serviceName"] or "—"), ui.ar_date(r["updatedAt"]),
        ui.esc(r["comment"] or "—")) for r in rows)
    body = """
<div class="card"><h3>تقييمات العملاء</h3>
  <p class="small muted">متوسط التقييم: <b class="stars">%s</b> من 5 (%s تقييم)</p></div>
%s""" % (ui.num(round(avg, 1)), ui.num(len(rows)), cards or '<div class="empty">لا توجد تقييمات بعد</div>')
    return page(ctx, "تقييمات العملاء", body, "SETTINGS")

# ------------------------------------------------------------------ offers
def offers(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    rows = db.rows(conn, "SELECT * FROM offers ORDER BY sortOrder, id")
    cards = "".join("""<div class="card tight">
  <div class="row between"><b>%s</b><span class="pill %s">%s</span></div>
  <div class="tiny muted">%s — %s</div>
  %s
  <div class="small" style="margin-top:4px">%s</div>
  <div class="tiny muted" style="margin-top:4px">%s</div>
  <div class="row" style="margin-top:6px">
    <a class="btn sm" href="/offers/%d/edit">تعديل</a>
    <form method="post" action="/offers/visible"><input type="hidden" name="id" value="%d">
      <button class="btn sm" type="submit">%s</button></form>
    <form method="post" action="/offers/delete" data-confirm="حذف العرض؟"><input type="hidden" name="id" value="%d">
      <button class="btn sm danger" type="submit">حذف</button></form>
  </div>
</div>""" % (ui.esc(r["title"]), "confirmed" if r["isVisible"] else "gray", "ظاهر" if r["isVisible"] else "مخفي",
             ui.ar_date(r["rangeStart"]), ui.ar_date(r["rangeEnd"]),
             ('<img src="/banner/offer/%d" style="height:64px;border-radius:8px;margin-top:6px;display:block">' % r["id"]) if r["bannerImage"] else "",
             ui.esc(r["details"] or ""),
             "لكل المريضات" if r["appliesToAll"] else "لمريضات محددات", r["id"], r["id"], "إخفاء" if r["isVisible"] else "إظهار", r["id"]) for r in rows)
    patients = db.rows(conn, "SELECT id, fullName FROM patients ORDER BY fullName LIMIT 300")
    body = """
<div class="row between" style="margin-bottom:10px"><h3>العروض</h3>
  <a class="btn sm" href="/settings/themes">%s الثيمات والمناسبات</a></div>
%s
<div class="card"><h3>عرض جديد</h3>
  <form method="post" action="/offers/save" enctype="multipart/form-data">
    <div class="formgrid">
      <div class="field"><label class="f">عنوان العرض *</label><input type="text" name="title" required></div>
      <div class="field"><label class="f">من تاريخ</label><input type="date" lang="en-CA" name="rangeStart" value="%s"></div>
      <div class="field"><label class="f">إلى تاريخ</label><input type="date" lang="en-CA" name="rangeEnd" value="%s"></div>
      <div class="field"><label class="f">لمريضة بعينها</label><select name="patientId"><option value="">الكل</option>%s</select></div>
      <div class="field"><label class="f">من سن</label><input type="number" name="ageMin"></div>
      <div class="field"><label class="f">إلى سن</label><input type="number" name="ageMax"></div>
      <div class="field"><label class="f">شهر الميلاد</label><select name="birthMonth"><option value="">—</option>%s</select></div>
    </div>
    <div class="field"><label class="f">تفاصيل العرض</label><textarea name="details"></textarea></div>
    <div class="field"><label class="f">صورة العرض</label><input type="file" name="image" accept="image/*"></div>
    <button class="btn primary" type="submit">%s حفظ العرض</button>
  </form></div>""" % (ui.icon("palette", 14), cards or '<div class="empty">لا توجد عروض</div>',
                    datetime.date.today().isoformat(), (datetime.date.today() + datetime.timedelta(days=14)).isoformat(),
                    "".join('<option value="%d">%s</option>' % (p["id"], ui.esc(p["fullName"])) for p in patients),
                    "".join('<option value="%d">%s</option>' % (i, m) for i, m in enumerate(ui.AR_MONTHS, start=1)),
                    ui.icon("check", 15))
    return page(ctx, "العروض", body, "SETTINGS")

def offer_save(ctx):
    need_admin(ctx)
    f = ctx.form
    from common import save_upload
    path = save_upload(ctx, "image", "offer")
    data = None
    if path:
        with open(os.path.join(os.path.dirname(db.DB_PATH), "media", os.path.basename(path)), "rb") as fh:
            data = fh.read()
    def ms(key, fallback_days=0):
        v = f.get(key)
        if not v:
            d = datetime.date.today() + datetime.timedelta(days=fallback_days)
        else:
            d = datetime.date.fromisoformat(v)
        return int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
    pid = int(f.get("patientId") or 0) or None
    db.run(ctx.conn, "INSERT INTO offers(title,rangeStart,rangeEnd,isVisible,details,appliesToAll,scopeNote,sortOrder,"
           "patientId,ageMin,ageMax,birthMonth,themeKey,bannerImage,createdAt) VALUES(?,?,?,1,?,?, '',0,?,?,?,?,NULL,?,?)",
           (f.get("title", "").strip(), ms("rangeStart"), ms("rangeEnd", 14), f.get("details", ""),
            0 if pid else 1, pid, int(f.get("ageMin") or 0) or None, int(f.get("ageMax") or 0) or None,
            int(f.get("birthMonth") or 0) or None, data, int(time.time() * 1000)))
    log(ctx, "OFFER", "إضافة عرض", f.get("title", ""), "")
    raise Redirect(go("/offers", "تم حفظ العرض"))

def offer_delete(ctx):
    need_admin(ctx)
    oid = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "DELETE FROM offers WHERE id=?", (oid,))
    log(ctx, "OFFER", "حذف عرض", "#%d" % oid, "")
    raise Redirect(go("/offers", "تم حذف العرض"))

# ------------------------------------------------------------------ themes
def themes(ctx):
    user = need_admin(ctx)
    conn = ctx.conn
    ts = db.row(conn, "SELECT * FROM theme_settings WHERE id=1") or {"activeThemeKey": "", "bannerImage": None}
    occasions = db.rows(conn, "SELECT * FROM occasions ORDER BY sortOrder, id")
    banners = db.rows(conn, "SELECT * FROM theme_dated_banners ORDER BY startDay DESC")
    custom = db.row(conn, "SELECT * FROM custom_banner WHERE id=1")
    theme_preview = ('<img src="/banner/theme?v=%s" style="height:74px;border-radius:10px;display:block">' % (ts.get("bannerUpdatedAt") or 0)) if ts.get("bannerImage") else '<span class="tiny muted">لا يوجد بانر</span>'
    occ_cards = "".join("""<div class="card tight">
  <div class="row between"><b>%s</b><span class="pill %s">%s</span></div>
  <div class="tiny muted">%s • من %s إلى %s</div>
  %s
  <div class="row" style="margin-top:6px">
    <form method="post" action="/settings/themes/occasion/toggle"><input type="hidden" name="id" value="%d">
      <button class="btn sm" type="submit">%s</button></form>
    <a class="btn sm" href="/settings/themes?edit=%d">تعديل</a>
  </div>
</div>""" % (ui.esc(o["name"]), "confirmed" if o["isActive"] else "gray", "مفعّلة" if o["isActive"] else "موقوفة",
             ui.esc(o["copyLine"] or ""), "%04d" % (o["fromDay"] or 0), "%04d" % (o["toDay"] or 0),
             ('<img src="/banner/occasion/%d" style="height:60px;border-radius:8px;margin-top:6px;display:block">' % o["id"]) if o["bannerImage"] else "",
             o["id"], "إيقاف" if o["isActive"] else "تفعيل", o["id"]) for o in occasions)
    editing = None
    if ctx.query.get("edit"):
        editing = db.row(conn, "SELECT * FROM occasions WHERE id=?", (int(ctx.query["edit"]),))
    def d_of(mmdd):
        if not mmdd:
            return ""
        y = datetime.date.today().year
        try:
            return datetime.date(y, mmdd // 100, mmdd % 100).isoformat()
        except ValueError:
            return ""
    banner_rows = "".join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
        ui.esc(b["themeKey"]), ui.esc(b["calendarKey"]), ui.ar_date(b["startDay"]), ui.ar_date(b["endDay"])) for b in banners)
    body = _tabs("system") + """
<div class="card"><h3>الثيمات والمناسبات</h3>
  <p class="small muted">الثيم الحالي: <b>%s</b>. البانر اللي فوق كل صفحة بيتغير تلقائياً حسب المناسبة النهاردة.</p>
  <div class="grid g2" style="margin-top:10px">
    <form method="post" action="/settings/themes/theme">
      <div class="field"><label class="f">الثيم النشط</label>
        <select name="activeThemeKey">%s</select></div>
      <button class="btn primary sm" type="submit">حفظ الثيم</button>
    </form>
    <form method="post" action="/settings/themes/banner" enctype="multipart/form-data">
      <div class="field"><label class="f">بانر الثيم (صورة)</label><input type="file" name="banner" accept="image/*"></div>
      <button class="btn primary sm" type="submit">حفظ البانر</button>
    </form>
  </div>
  <div style="margin-top:10px">%s</div>
</div>
<div class="card"><h3>البانر المخصص</h3>
  <form method="post" action="/settings/themes/custom" enctype="multipart/form-data">
    <div class="row">
      <div class="field" style="flex:1"><label class="f">صورة البانر</label><input type="file" name="image" accept="image/*"></div>
      <label class="switch"><input type="checkbox" name="isEnabled" value="1" %s> مفعّل</label>
      <button class="btn primary sm" type="submit">حفظ</button>
    </div>
  </form>
</div>
<div class="card"><h3>المناسبات</h3>
  <div class="grid g3" style="gap:8px">%s</div>
</div>
<div class="card"><h3>%s</h3>
  <form method="post" action="/settings/themes/occasion" enctype="multipart/form-data">
    <input type="hidden" name="id" value="%s">
    <div class="formgrid">
      <div class="field"><label class="f">اسم المناسبة *</label><input type="text" name="name" value="%s" required></div>
      <div class="field"><label class="f">سطر الإهداء</label><input type="text" name="copyLine" value="%s"></div>
      <div class="field"><label class="f">من تاريخ</label><input type="date" lang="en-CA" name="fromDate" value="%s"></div>
      <div class="field"><label class="f">إلى تاريخ</label><input type="date" lang="en-CA" name="toDate" value="%s"></div>
      <div class="field"><label class="f">صورة البانر</label><input type="file" name="banner" accept="image/*"></div>
      <div class="field"><label class="f">مفعّلة</label><label class="switch"><input type="checkbox" name="isActive" value="1" %s> نعم</label></div>
    </div>
    <button class="btn primary" type="submit">حفظ المناسبة</button>
  </form>
</div>
<div class="card"><h3>بانرات مؤرخة</h3>
  <div class="tbl-wrap"><table><thead><tr><th>الثيم</th><th>التقويم</th><th>من</th><th>إلى</th></tr></thead><tbody>%s</tbody></table></div>
</div>""" % (
        ui.esc(ts.get("activeThemeKey") or "الافتراضي"),
        "".join('<option value="%s" %s>%s</option>' % (k, "selected" if ts.get("activeThemeKey") == k else "", v) for k, v in
                (("", "الافتراضي (بدون ثيم)"), ("ramadan", "رمضان"), ("eid_fitr", "عيد الفطر"), ("eid_adha", "عيد الأضحى"),
                 ("new_year", "رأس السنة"), ("sham", "شم النسيم"), ("spring", "الربيع"), ("summer", "الصيف"),
                 ("autumn", "الخريف"), ("winter", "الشتاء"))),
        theme_preview,
        "checked" if custom and custom["isEnabled"] else "",
        occ_cards or '<div class="empty">لا توجد مناسبات مسجلة</div>',
        "تعديل مناسبة" if editing else "إضافة مناسبة",
        editing["id"] if editing else "",
        ui.esc(editing["name"] if editing else ""), ui.esc(editing["copyLine"] if editing else ""),
        d_of(editing["fromDay"] if editing else 0), d_of(editing["toDay"] if editing else 0),
        "checked" if editing and editing["isActive"] else "",
        banner_rows or '<tr><td colspan="4"><div class="empty">لا توجد بانرات مؤرخة</div></td></tr>')
    return page(ctx, "إعدادات", body, "SETTINGS")
