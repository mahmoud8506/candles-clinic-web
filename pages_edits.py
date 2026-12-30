# -*- coding: utf-8 -*-
"""The edit and delete actions every APK screen offers, on the same records."""
import datetime, time
import db, ui, auth
from common import need_staff, need_admin, page, spec_label, log, q, go, Redirect

def register(route):
    route(r"/appointments/(?P<aid>\d+)/edit", ("GET", "POST"))(appointment_edit)
    route("/appointments/delete", ("POST",))(appointment_delete)
    route("/appointments/paid", ("POST",))(appointment_paid)
    route("/appointments/reminders", ("POST",))(appointment_reminders)
    route(r"/sessions/(?P<sid>\d+)/edit", ("GET", "POST"))(session_edit)
    route("/sessions/delete", ("POST",))(session_delete)
    route(r"/reports/expense/(?P<eid>\d+)/edit", ("GET", "POST"))(expense_edit)
    route(r"/settings/services/(?P<sid>\d+)/edit", ("GET", "POST"))(service_edit)
    route("/settings/services/delete", ("POST",))(service_delete)
    route(r"/settings/doctors/(?P<did>\d+)/edit", ("GET", "POST"))(doctor_edit)
    route("/settings/doctors/toggle", ("POST",))(doctor_toggle)
    route("/settings/doctors/delete", ("POST",))(doctor_delete)
    route(r"/settings/departments/(?P<did>\d+)/edit", ("GET", "POST"))(department_edit)
    route("/settings/departments/delete", ("POST",))(department_delete)
    route(r"/settings/inventory/(?P<iid>\d+)/edit", ("GET", "POST"))(inventory_edit)
    route("/settings/inventory/delete", ("POST",))(inventory_delete)
    route(r"/settings/roles/(?P<uid>\d+)/edit", ("GET", "POST"))(user_edit)
    route("/settings/roles/delete", ("POST",))(user_delete)
    route(r"/offers/(?P<oid>\d+)/edit", ("GET", "POST"))(offer_edit)
    route("/offers/visible", ("POST",))(offer_visible)
    route("/settings/themes/occasion/delete", ("POST",))(occasion_delete)
    route("/patients/delete", ("POST",))(patient_delete)

# ------------------------------------------------------------------ helpers
def _field(label, control):
    return '<div class="field"><label class="f">%s</label>%s</div>' % (label, control)

def _input(name, value="", type="text", extra=""):
    return '<input type="%s" name="%s" value="%s" %s>' % (type, name, ui.esc(value), extra)

def _select(name, options, selected=None):
    return '<select name="%s">%s</select>' % (name, "".join(
        '<option value="%s" %s>%s</option>' % (v, "selected" if str(v) == str(selected) else "", ui.esc(l)) for v, l in options))

def _area(name, value=""):
    return '<textarea name="%s">%s</textarea>' % (name, ui.esc(value))

def _form(title, action, body, back, extra=""):
    return """
<div class="card">
  <div class="row between"><h3>%s</h3><a class="btn sm" href="%s">رجوع</a></div>
  <form method="post" action="%s" %s>
    %s
    <div class="row" style="margin-top:12px">
      <button class="btn primary" type="submit">%s حفظ</button>
      <a class="btn ghost" href="%s">إلغاء</a>
    </div>
  </form>
</div>""" % (title, back, action, extra, body, ui.icon("check", 15), back)

def _back(pid=None, url="/appointments"):
    return url

SPECS = (("DERMATOLOGY", "جلدية"), ("LASER", "ليزر"), ("FILLER", "فيلر وتجميل"), ("NUTRITION", "تغذية علاجية"))
STATUSES = (("CONFIRMED", "مؤكد"), ("WAITING", "في الانتظار"), ("COMPLETED", "مكتملة"), ("CANCELLED", "ملغي"))
SLOTS = ["10:00 ص", "10:30 ص", "11:00 ص", "11:30 ص", "12:00 م", "12:30 م", "01:00 م", "01:30 م", "02:00 م",
         "02:30 م", "03:00 م", "03:30 م", "04:00 م", "04:30 م", "05:00 م", "05:30 م", "06:00 م", "06:30 م",
         "07:00 م", "07:30 م", "08:00 م"]

# ------------------------------------------------------------------ appointments
def appointment_edit(ctx, aid):
    user = need_staff(ctx, "APPOINTMENTS")
    conn = ctx.conn
    a = db.row(conn, "SELECT a.*, p.fullName FROM appointments a JOIN patients p ON p.id=a.patientId WHERE a.id=?", (int(aid),))
    if not a:
        raise Redirect(go("/appointments", "الموعد غير موجود"))
    if ctx.h.command == "POST":
        f = ctx.form
        svc = (f.get("serviceName") or "").split("|")
        doc_id = int(f.get("doctorId") or 0) or None
        doc = db.row(conn, "SELECT * FROM doctors WHERE id=?", (doc_id,)) if doc_id else None
        d = datetime.date.fromisoformat(f.get("date") or datetime.date.today().isoformat())
        db.run(conn, "UPDATE appointments SET specialtyKey=?, serviceName=?, doctorName=?, doctorId=?, appointmentDate=?, "
               "timeSlot=?, statusKey=?, price=?, paidAmount=?, notes=?, autoRemindersScheduled=? WHERE id=?",
               (svc[1] if len(svc) > 1 else a["specialtyKey"], svc[0] if svc else a["serviceName"],
                doc["name"] if doc else a["doctorName"], doc_id,
                int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000),
                f.get("timeSlot") or a["timeSlot"], f.get("status") or a["statusKey"],
                float(f.get("price") or 0), float(f.get("paid") or 0), f.get("notes") or "",
                1 if f.get("autoReminders") else 0, int(aid)))
        log(ctx, "APPOINTMENT", "تعديل موعد", a["fullName"], f.get("timeSlot") or "")
        raise Redirect(go("/appointments", "تم حفظ الموعد"))
    services = db.rows(conn, "SELECT * FROM clinic_services WHERE isActive=1 ORDER BY specialtyKey, id")
    doctors = db.rows(conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
    cur_svc = next(("%s|%s|%s" % (s["title"], s["specialtyKey"], s["defaultPrice"]) for s in services
                    if s["title"] == a["serviceName"]), "%s|%s|0" % (a["serviceName"], a["specialtyKey"]))
    body = _field("المريضة", '<input type="text" value="%s" disabled>' % ui.esc(a["fullName"])) + \
        _field("الخدمة", _select("serviceName", [(("%s|%s|%s" % (s["title"], s["specialtyKey"], s["defaultPrice"])),
                                                  "%s — %s" % (spec_label(s["specialtyKey"]), s["title"])) for s in services], cur_svc)) + \
        '<div class="formgrid">' + \
        _field("الطبيبة", _select("doctorId", [(d["id"], d["name"]) for d in doctors], a["doctorId"])) + \
        _field("التاريخ", _input("date", ui.dt(a["appointmentDate"]).date().isoformat(), "date")) + \
        _field("الوقت", _select("timeSlot", [(s, s) for s in SLOTS], a["timeSlot"])) + \
        _field("الحالة", _select("status", STATUSES, a["statusKey"])) + \
        _field("السعر", _input("price", a["price"], "number", 'step="0.01"')) + \
        _field("المدفوع", _input("paid", a["paidAmount"], "number", 'step="0.01"')) + \
        '</div>' + _field("ملاحظات", _input("notes", a["notes"])) + \
        '<label class="switch"><input type="checkbox" name="autoReminders" value="1" %s> تذكير تلقائي</label>' % (
            "checked" if a["autoRemindersScheduled"] else "")
    return page(ctx, "تعديل موعد", _form("تعديل موعد", "/appointments/%d/edit" % a["id"], body, "/appointments"), "APPOINTMENTS")

def appointment_delete(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    aid = int(ctx.form.get("id") or 0)
    a = db.row(ctx.conn, "SELECT a.*, p.fullName FROM appointments a JOIN patients p ON p.id=a.patientId WHERE a.id=?", (aid,))
    db.run(ctx.conn, "DELETE FROM appointments WHERE id=?", (aid,))
    log(ctx, "APPOINTMENT", "حذف موعد", a["fullName"] if a else "#%d" % aid, "")
    raise Redirect(go(ctx.form.get("back") or "/appointments", "تم حذف الموعد"))

def appointment_paid(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    aid = int(ctx.form.get("id") or 0)
    try:
        amount = float(ctx.form.get("paid") or 0)
    except ValueError:
        amount = 0
    db.run(ctx.conn, "UPDATE appointments SET paidAmount=? WHERE id=?", (amount, aid))
    log(ctx, "APPOINTMENT", "تعديل المدفوع", "#%d" % aid, ui.money(amount))
    raise Redirect(go(ctx.form.get("back") or "/appointments", "تم تحديث المدفوع"))

def appointment_reminders(ctx):
    user = need_staff(ctx, "APPOINTMENTS")
    aid = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "UPDATE appointments SET autoRemindersScheduled = 1 - autoRemindersScheduled WHERE id=?", (aid,))
    raise Redirect(go(ctx.form.get("back") or "/appointments", "تم تحديث التذكير"))

# ------------------------------------------------------------------ sessions
def session_edit(ctx, sid):
    user = need_staff(ctx, "SESSIONS")
    conn = ctx.conn
    s = db.row(conn, "SELECT s.*, p.fullName FROM session_records s JOIN patients p ON p.id=s.patientId WHERE s.id=?", (int(sid),))
    if not s:
        raise Redirect(go("/reports", "الجلسة غير موجودة"))
    back = "/sessions/%d" % s["id"]
    if ctx.h.command == "POST":
        f = ctx.form
        def fl(k, d=0.0):
            try:
                return float(f.get(k) or d)
            except ValueError:
                return d
        gross = fl("cost")
        dpct = fl("discountPercent")
        damt = fl("discountAmount")
        discount = damt if damt else gross * dpct / 100.0
        net = max(0.0, gross - discount)
        pct = fl("doctorCommissionPercent")
        nf = f.get("nextFollowUp") or ""
        nf_ms = int(datetime.datetime.fromisoformat(nf).timestamp() * 1000) if nf else None
        d = datetime.date.fromisoformat(f.get("date") or ui.dt(s["sessionDate"]).date().isoformat())
        db.run(conn, "UPDATE session_records SET procedureTitle=?, doctorName=?, sessionDate=?, diagnosis=?, prescription=?, "
               "clinicalNotes=?, nextFollowUpDate=?, cost=?, paid=?, grossCost=?, discountPercent=?, discountAmount=?, "
               "doctorCommissionPercent=?, doctorShareAmount=?, laserDevice=?, laserArea=?, fillerMaterial=?, "
               "fillerVolumeMl=?, measuredWeightKg=? WHERE id=?",
               (f.get("procedureTitle") or s["procedureTitle"], f.get("doctorName") or s["doctorName"],
                int(datetime.datetime(d.year, d.month, d.day, 12).timestamp() * 1000),
                f.get("diagnosis", ""), f.get("prescription", ""), f.get("clinicalNotes", ""), nf_ms,
                net, fl("paid"), gross, dpct, discount, pct, net * pct / 100.0,
                f.get("laserDevice", ""), f.get("laserArea", ""), f.get("fillerMaterial", ""),
                f.get("fillerVolumeMl", ""), fl("measuredWeightKg") or None, int(sid)))
        log(ctx, "SESSION", "تعديل جلسة", s["fullName"], s["procedureTitle"])
        raise Redirect(go(back, "تم حفظ الجلسة"))
    body = _field("المريضة", '<input type="text" value="%s" disabled>' % ui.esc(s["fullName"])) + \
        '<div class="formgrid">' + \
        _field("الخدمة", _input("procedureTitle", s["procedureTitle"])) + \
        _field("الطبيبة", _input("doctorName", s["doctorName"])) + \
        _field("التاريخ", _input("date", ui.dt(s["sessionDate"]).date().isoformat(), "date")) + \
        _field("سعر الجلسة", _input("cost", s["grossCost"] or s["cost"], "number", 'step="0.01"')) + \
        _field("المدفوع", _input("paid", s["paid"], "number", 'step="0.01"')) + \
        _field("خصم %", _input("discountPercent", s["discountPercent"], "number", 'step="0.01"')) + \
        _field("خصم مبلغ", _input("discountAmount", s["discountAmount"], "number", 'step="0.01"')) + \
        _field("نسبة الطبيبة", _input("doctorCommissionPercent", s["doctorCommissionPercent"], "number", 'step="0.5"')) + \
        _field("المتابعة القادمة", _input("nextFollowUp", ui.dt(s["nextFollowUpDate"]).date().isoformat() if s["nextFollowUpDate"] else "", "date")) + \
        _field("جهاز الليزر", _input("laserDevice", s["laserDevice"])) + \
        _field("المنطقة", _input("laserArea", s["laserArea"])) + \
        _field("مادة الفيلر", _input("fillerMaterial", s["fillerMaterial"])) + \
        _field("الكمية", _input("fillerVolumeMl", s["fillerVolumeMl"])) + \
        _field("الوزن", _input("measuredWeightKg", s["measuredWeightKg"] or "", "number", 'step="0.1"')) + \
        '</div>' + _field("التشخيص", _area("diagnosis", s["diagnosis"])) + \
        _field("الوصفة", _area("prescription", s["prescription"])) + \
        _field("ملاحظات إكلينيكية", _area("clinicalNotes", s["clinicalNotes"]))
    extra = ('<div class="row" style="margin-top:8px"><span class="small muted">حذف الجلسة نهائياً</span></div>')
    html = _form("تعديل جلسة", "/sessions/%d/edit" % s["id"], body, back)
    html += ('<div class="card"><h3>حذف الجلسة</h3><p class="small muted">الحذف نهائي ويرجع الأثر المالي.</p>'
             '<form method="post" action="/sessions/delete" data-confirm="حذف الجلسة نهائياً؟">'
             '<input type="hidden" name="id" value="%d"><button class="btn danger" type="submit">حذف الجلسة</button>'
             '</form></div>' % s["id"])
    return page(ctx, "تعديل جلسة", html, "")

def session_delete(ctx):
    user = need_staff(ctx, "SESSIONS")
    sid = int(ctx.form.get("id") or 0)
    s = db.row(ctx.conn, "SELECT s.*, p.fullName FROM session_records s JOIN patients p ON p.id=s.patientId WHERE s.id=?", (sid,))
    db.run(ctx.conn, "DELETE FROM session_records WHERE id=?", (sid,))
    log(ctx, "SESSION", "حذف جلسة", s["fullName"] if s else "#%d" % sid, s["procedureTitle"] if s else "")
    raise Redirect(go("/patients/%d" % s["patientId"] if s else "/reports", "تم حذف الجلسة"))

# ------------------------------------------------------------------ expenses
def expense_edit(ctx, eid):
    user = need_staff(ctx, "FINANCIAL_REPORTS")
    conn = ctx.conn
    e = db.row(conn, "SELECT * FROM clinic_expenses WHERE id=?", (int(eid),))
    if not e:
        raise Redirect(go("/reports?tab=finance", "المصروف غير موجود"))
    import pages_reports
    if ctx.h.command == "POST":
        f = ctx.form
        d = datetime.date.fromisoformat(f.get("date") or datetime.date.today().isoformat())
        db.run(conn, "UPDATE clinic_expenses SET title=?, categoryKey=?, amount=?, expenseDate=?, notes=? WHERE id=?",
               (f.get("title", "").strip(), f.get("categoryKey") or "OTHER", float(f.get("amount") or 0),
                int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000), f.get("notes", ""), int(eid)))
        log(ctx, "FINANCE", "تعديل مصروف", f.get("title", ""), "")
        raise Redirect(go("/reports?tab=finance", "تم حفظ المصروف"))
    body = '<div class="formgrid">' + \
        _field("البيان *", _input("title", e["title"])) + \
        _field("التصنيف", _select("categoryKey", pages_reports.EXPENSE_CATS, e["categoryKey"])) + \
        _field("المبلغ", _input("amount", e["amount"], "number", 'step="0.01"')) + \
        _field("التاريخ", _input("date", ui.dt(e["expenseDate"]).date().isoformat(), "date")) + \
        '</div>' + _field("ملاحظات", _input("notes", e["notes"]))
    return page(ctx, "تعديل مصروف", _form("تعديل المصروف", "/reports/expense/%d/edit" % e["id"], body, "/reports?tab=finance"), "SESSIONS")

# ------------------------------------------------------------------ services
def service_edit(ctx, sid):
    user = need_admin(ctx)
    conn = ctx.conn
    s = db.row(conn, "SELECT * FROM clinic_services WHERE id=?", (int(sid),))
    if not s:
        raise Redirect(go("/settings/services", "الخدمة غير موجودة"))
    if ctx.h.command == "POST":
        f = ctx.form
        db.run(conn, "UPDATE clinic_services SET title=?, specialtyKey=?, defaultPrice=?, defaultConsumablesCost=?, "
               "durationMinutes=?, isActive=? WHERE id=?",
               (f.get("title", "").strip(), f.get("specialtyKey") or s["specialtyKey"], float(f.get("defaultPrice") or 0),
                float(f.get("defaultConsumablesCost") or 0), int(f.get("durationMinutes") or 30),
                1 if f.get("isActive") else 0, int(sid)))
        log(ctx, "SETTINGS", "تعديل خدمة", f.get("title", ""), "")
        raise Redirect(go("/settings/services", "تم حفظ الخدمة"))
    body = '<div class="formgrid">' + \
        _field("اسم الخدمة *", _input("title", s["title"])) + \
        _field("القسم", _select("specialtyKey", SPECS, s["specialtyKey"])) + \
        _field("السعر", _input("defaultPrice", s["defaultPrice"], "number", 'step="0.01"')) + \
        _field("سعر المستهلكات", _input("defaultConsumablesCost", s["defaultConsumablesCost"], "number", 'step="0.01"')) + \
        _field("المدة", _input("durationMinutes", s["durationMinutes"], "number")) + \
        '</div><label class="switch"><input type="checkbox" name="isActive" value="1" %s> مفعّلة</label>' % (
            "checked" if s["isActive"] else "")
    html = _form("تعديل خدمة", "/settings/services/%d/edit" % s["id"], body, "/settings/services")
    html += ('<div class="card"><h3>حذف الخدمة</h3><form method="post" action="/settings/services/delete" '
             'data-confirm="حذف الخدمة نهائياً؟"><input type="hidden" name="id" value="%d">'
             '<button class="btn danger" type="submit">حذف الخدمة</button></form></div>' % s["id"])
    return page(ctx, "إعدادات", html, "SETTINGS")

def service_delete(ctx):
    need_admin(ctx)
    sid = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "DELETE FROM doctor_services WHERE serviceId=?", (sid,))
    db.run(ctx.conn, "DELETE FROM clinic_services WHERE id=?", (sid,))
    log(ctx, "SETTINGS", "حذف خدمة", "#%d" % sid, "")
    raise Redirect(go("/settings/services", "تم حذف الخدمة"))

# ------------------------------------------------------------------ doctors
def doctor_edit(ctx, did):
    user = need_admin(ctx)
    conn = ctx.conn
    d = db.row(conn, "SELECT * FROM doctors WHERE id=?", (int(did),))
    if not d:
        raise Redirect(go("/settings/doctors", "الطبيبة غير موجودة"))
    days = (("7", "السبت"), ("1", "الأحد"), ("2", "الاثنين"), ("3", "الثلاثاء"), ("4", "الأربعاء"), ("5", "الخميس"), ("6", "الجمعة"))
    if ctx.h.command == "POST":
        f = ctx.form
        chosen = [k for k, _ in days if f.get("day_" + k)]
        db.run(conn, "UPDATE doctors SET name=?, specialtyKey=?, phone=?, commissionPercent=?, workingDaysCsv=?, "
               "workStartHour=?, workEndHour=?, isActive=? WHERE id=?",
               (f.get("name", "").strip(), f.get("specialtyKey") or d["specialtyKey"], f.get("phone", ""),
                float(f.get("commissionPercent") or 0), ",".join(chosen) or d["workingDaysCsv"],
                int(f.get("workStartHour") or 10), int(f.get("workEndHour") or 21),
                1 if f.get("isActive") else 0, int(did)))
        log(ctx, "SETTINGS", "تعديل طبيبة", f.get("name", ""), "")
        raise Redirect(go("/doctor/%d" % int(did), "تم حفظ بيانات الطبيبة"))
    working = set(x.strip() for x in d["workingDaysCsv"].split(",") if x.strip())
    body = '<div class="formgrid">' + \
        _field("اسم الطبيبة *", _input("name", d["name"])) + \
        _field("القسم", _select("specialtyKey", SPECS, d["specialtyKey"])) + \
        _field("الهاتف", _input("phone", d["phone"])) + \
        _field("نسبة الطبيبة", _input("commissionPercent", d["commissionPercent"], "number", 'step="0.5"')) + \
        _field("من ساعة", _input("workStartHour", d["workStartHour"], "number")) + \
        _field("إلى ساعة", _input("workEndHour", d["workEndHour"], "number")) + \
        '</div><div class="field"><label class="f">أيام العمل</label><div class="row">' + \
        "".join('<label class="switch"><input type="checkbox" name="day_%s" value="1" %s> %s</label>' % (
            k, "checked" if k in working else "", lbl) for k, lbl in days) + \
        '</div></div><label class="switch"><input type="checkbox" name="isActive" value="1" %s> مفعّلة</label>' % (
            "checked" if d["isActive"] else "")
    html = _form("تعديل بيانات الطبيبة", "/settings/doctors/%d/edit" % d["id"], body, "/doctor/%d" % d["id"])
    html += ('<div class="card"><h3>حذف الطبيبة</h3><p class="small muted">الحذف يزيلها من القوائم؛ جلساتها ومواعيدها تفضل زي ما هي.</p>'
             '<form method="post" action="/settings/doctors/delete" data-confirm="حذف الطبيبة؟">'
             '<input type="hidden" name="id" value="%d"><button class="btn danger" type="submit">حذف الطبيبة</button>'
             '</form></div>' % d["id"])
    return page(ctx, "إعدادات", html, "SETTINGS")

def doctor_toggle(ctx):
    need_admin(ctx)
    did = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "UPDATE doctors SET isActive = 1 - isActive WHERE id=?", (did,))
    log(ctx, "SETTINGS", "تغيير حالة طبيبة", "#%d" % did, "")
    raise Redirect(go(ctx.form.get("back") or "/settings/doctors", "تم التحديث"))

def doctor_delete(ctx):
    need_admin(ctx)
    did = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "DELETE FROM doctor_services WHERE doctorId=?", (did,))
    db.run(ctx.conn, "UPDATE user_accounts SET linkedDoctorId=NULL WHERE linkedDoctorId=?", (did,))
    db.run(ctx.conn, "DELETE FROM doctors WHERE id=?", (did,))
    log(ctx, "SETTINGS", "حذف طبيبة", "#%d" % did, "")
    raise Redirect(go("/settings/doctors", "تم حذف الطبيبة"))

# ------------------------------------------------------------------ departments
def department_edit(ctx, did):
    user = need_admin(ctx)
    conn = ctx.conn
    d = db.row(conn, "SELECT * FROM clinic_specialties WHERE id=?", (int(did),))
    if not d:
        raise Redirect(go("/settings/departments", "القسم غير موجود"))
    if ctx.h.command == "POST":
        f = ctx.form
        db.run(conn, "UPDATE clinic_specialties SET labelAr=?, defaultDoctorName=?, isActive=? WHERE id=?",
               (f.get("labelAr", "").strip(), f.get("defaultDoctorName", ""),
                1 if f.get("isActive") else 0, int(did)))
        log(ctx, "SETTINGS", "تعديل قسم", f.get("labelAr", ""), "")
        raise Redirect(go("/settings/departments", "تم حفظ القسم"))
    body = '<div class="formgrid">' + \
        _field("اسم القسم *", _input("labelAr", d["labelAr"])) + \
        _field("الطبيبة الافتراضية", _input("defaultDoctorName", d["defaultDoctorName"])) + \
        '</div><label class="switch"><input type="checkbox" name="isActive" value="1" %s> مفعّل</label>' % (
            "checked" if d["isActive"] else "")
    html = _form("تعديل قسم", "/settings/departments/%d/edit" % d["id"], body, "/settings/departments")
    if not d["isBuiltIn"]:
        html += ('<div class="card"><h3>حذف القسم</h3><form method="post" action="/settings/departments/delete" '
                 'data-confirm="حذف القسم؟"><input type="hidden" name="id" value="%d">'
                 '<button class="btn danger" type="submit">حذف القسم</button></form></div>' % d["id"])
    return page(ctx, "إعدادات", html, "SETTINGS")

def department_delete(ctx):
    need_admin(ctx)
    did = int(ctx.form.get("id") or 0)
    row = db.row(ctx.conn, "SELECT * FROM clinic_specialties WHERE id=?", (did,))
    if row and row["isBuiltIn"]:
        raise Redirect(go("/settings/departments", "أقسام التطبيق الأساسية لا تُحذف"))
    db.run(ctx.conn, "DELETE FROM clinic_specialties WHERE id=? AND isBuiltIn=0", (did,))
    log(ctx, "SETTINGS", "حذف قسم", row["labelAr"] if row else "#%d" % did, "")
    raise Redirect(go("/settings/departments", "تم حذف القسم"))

# ------------------------------------------------------------------ inventory
def inventory_edit(ctx, iid):
    user = need_admin(ctx)
    conn = ctx.conn
    it = db.row(conn, "SELECT * FROM inventory_items WHERE id=?", (int(iid),))
    if not it:
        raise Redirect(go("/settings/inventory", "الصنف غير موجود"))
    if ctx.h.command == "POST":
        f = ctx.form
        db.run(conn, "UPDATE inventory_items SET name=?, category=?, unit=?, stockQuantity=?, minStockAlert=?, "
               "unitCost=? WHERE id=?",
               (f.get("name", "").strip(), f.get("category") or it["category"], f.get("unit") or it["unit"],
                float(f.get("stockQuantity") or 0), float(f.get("minStockAlert") or 0),
                float(f.get("unitCost") or 0), int(iid)))
        log(ctx, "INVENTORY", "تعديل صنف", f.get("name", ""), "")
        raise Redirect(go("/settings/inventory", "تم حفظ الصنف"))
    body = '<div class="formgrid">' + \
        _field("اسم الصنف *", _input("name", it["name"])) + \
        _field("التصنيف", _input("category", it["category"])) + \
        _field("الوحدة", _input("unit", it["unit"])) + \
        _field("الكمية", _input("stockQuantity", it["stockQuantity"], "number", 'step="0.5"')) + \
        _field("حد التنبيه", _input("minStockAlert", it["minStockAlert"], "number", 'step="0.5"')) + \
        _field("تكلفة الوحدة", _input("unitCost", it["unitCost"], "number", 'step="0.01"')) + '</div>'
    html = _form("تعديل صنف", "/settings/inventory/%d/edit" % it["id"], body, "/settings/inventory")
    html += ('<div class="card"><h3>حذف الصنف</h3><form method="post" action="/settings/inventory/delete" '
             'data-confirm="حذف الصنف؟"><input type="hidden" name="id" value="%d">'
             '<button class="btn danger" type="submit">حذف الصنف</button></form></div>' % it["id"])
    return page(ctx, "إعدادات", html, "SETTINGS")

def inventory_delete(ctx):
    need_admin(ctx)
    iid = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "DELETE FROM inventory_items WHERE id=?", (iid,))
    log(ctx, "INVENTORY", "حذف صنف", "#%d" % iid, "")
    raise Redirect(go("/settings/inventory", "تم حذف الصنف"))

# ------------------------------------------------------------------ users
def user_edit(ctx, uid):
    user = need_admin(ctx)
    conn = ctx.conn
    u = db.row(conn, "SELECT * FROM user_accounts WHERE id=?", (int(uid),))
    if not u:
        raise Redirect(go("/settings/roles", "المستخدم غير موجود"))
    if ctx.h.command == "POST":
        f = ctx.form
        pw = f.get("password") or ""
        if pw:
            salt = auth.new_salt()
            db.run(conn, "UPDATE user_accounts SET passwordHash=?, passwordSalt=? WHERE id=?",
                   (auth.hash_password(pw, salt), salt, int(uid)))
        db.run(conn, "UPDATE user_accounts SET displayName=?, roleKey=?, linkedDoctorId=?, isActive=? WHERE id=?",
               (f.get("displayName", "").strip(), f.get("roleKey") or u["roleKey"],
                int(f.get("linkedDoctorId") or 0) or None, 1 if f.get("isActive") else 0, int(uid)))
        log(ctx, "SETTINGS", "تعديل مستخدم", f.get("displayName", ""), "")
        raise Redirect(go("/settings/roles", "تم حفظ المستخدم"))
    doctors = db.rows(conn, "SELECT id, name FROM doctors ORDER BY id")
    body = '<div class="formgrid">' + \
        _field("الاسم المعروض", _input("displayName", u["displayName"])) + \
        _field("اسم المستخدم", '<input type="text" value="%s" disabled>' % ui.esc(u["username"])) + \
        _field("الدور", _select("roleKey", list(auth.ROLES.items()), u["roleKey"])) + \
        _field("ربط بطبيبة", _select("linkedDoctorId", [("", "—")] + [(d["id"], d["name"]) for d in doctors], u["linkedDoctorId"])) + \
        _field("كلمة مرور جديدة", _input("password", "", "password", 'placeholder="اتركها فاضية لعدم التغيير"')) + \
        '</div><label class="switch"><input type="checkbox" name="isActive" value="1" %s> نشط</label>' % (
            "checked" if u["isActive"] else "")
    html = _form("تعديل مستخدم", "/settings/roles/%d/edit" % u["id"], body, "/settings/roles")
    if u["id"] != user["id"]:
        html += ('<div class="card"><h3>حذف المستخدم</h3><form method="post" action="/settings/roles/delete" '
                 'data-confirm="حذف المستخدم؟"><input type="hidden" name="id" value="%d">'
                 '<button class="btn danger" type="submit">حذف المستخدم</button></form></div>' % u["id"])
    return page(ctx, "إعدادات", html, "SETTINGS")

def user_delete(ctx):
    user = need_admin(ctx)
    uid = int(ctx.form.get("id") or 0)
    if uid == user["id"]:
        raise Redirect(go("/settings/roles", "لا يمكن حذف حسابك الحالي"))
    target = db.row(ctx.conn, "SELECT * FROM user_accounts WHERE id=?", (uid,))
    if target and target["roleKey"] == "ADMIN":
        if (db.one(ctx.conn, "SELECT count(*) FROM user_accounts WHERE roleKey='ADMIN'") or 0) <= 1:
            raise Redirect(go("/settings/roles", "لازم يفضل مدير نظام واحد على الأقل"))
    db.run(ctx.conn, "DELETE FROM user_accounts WHERE id=?", (uid,))
    log(ctx, "SETTINGS", "حذف مستخدم", target["displayName"] if target else "#%d" % uid, "")
    raise Redirect(go("/settings/roles", "تم حذف المستخدم"))

# ------------------------------------------------------------------ offers / occasions / patients
def offer_edit(ctx, oid):
    user = need_admin(ctx)
    conn = ctx.conn
    o = db.row(conn, "SELECT * FROM offers WHERE id=?", (int(oid),))
    if not o:
        raise Redirect(go("/offers", "العرض غير موجود"))
    if ctx.h.command == "POST":
        f = ctx.form
        def ms(key, fallback):
            v = f.get(key)
            d = datetime.date.fromisoformat(v) if v else datetime.date.today() + datetime.timedelta(days=fallback)
            return int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
        pid = int(f.get("patientId") or 0) or None
        db.run(conn, "UPDATE offers SET title=?, rangeStart=?, rangeEnd=?, details=?, isVisible=?, appliesToAll=?, "
               "patientId=?, ageMin=?, ageMax=?, birthMonth=? WHERE id=?",
               (f.get("title", "").strip(), ms("rangeStart", 0), ms("rangeEnd", 14), f.get("details", ""),
                1 if f.get("isVisible") else 0, 0 if pid else 1, pid, int(f.get("ageMin") or 0) or None,
                int(f.get("ageMax") or 0) or None, int(f.get("birthMonth") or 0) or None, int(oid)))
        log(ctx, "OFFER", "تعديل عرض", f.get("title", ""), "")
        raise Redirect(go("/offers", "تم حفظ العرض"))
    patients = db.rows(conn, "SELECT id, fullName FROM patients ORDER BY fullName LIMIT 300")
    body = '<div class="formgrid">' + \
        _field("عنوان العرض *", _input("title", o["title"])) + \
        _field("من تاريخ", _input("rangeStart", ui.dt(o["rangeStart"]).date().isoformat(), "date")) + \
        _field("إلى تاريخ", _input("rangeEnd", ui.dt(o["rangeEnd"]).date().isoformat(), "date")) + \
        _field("لمريضة بعينها", _select("patientId", [("", "الكل")] + [(p["id"], p["fullName"]) for p in patients], o["patientId"])) + \
        _field("من سن", _input("ageMin", o["ageMin"] or "", "number")) + \
        _field("إلى سن", _input("ageMax", o["ageMax"] or "", "number")) + \
        _field("شهر الميلاد", _select("birthMonth", [("", "—")] + [(i, m) for i, m in enumerate(ui.AR_MONTHS, start=1)], o["birthMonth"])) + \
        '</div>' + _field("تفاصيل العرض", _area("details", o["details"])) + \
        '<label class="switch"><input type="checkbox" name="isVisible" value="1" %s> ظاهر للمريضات</label>' % (
            "checked" if o["isVisible"] else "")
    return page(ctx, "تعديل عرض", _form("تعديل العرض", "/offers/%d/edit" % o["id"], body, "/offers"), "SETTINGS")

def offer_visible(ctx):
    need_admin(ctx)
    oid = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "UPDATE offers SET isVisible = 1 - isVisible WHERE id=?", (oid,))
    log(ctx, "OFFER", "تغيير ظهور عرض", "#%d" % oid, "")
    raise Redirect(go("/offers", "تم التحديث"))

def occasion_delete(ctx):
    need_admin(ctx)
    oid = int(ctx.form.get("id") or 0)
    row = db.row(ctx.conn, "SELECT * FROM occasions WHERE id=?", (oid,))
    if row and row["isBuiltIn"]:
        raise Redirect(go("/settings/themes", "مناسبات التطبيق الأساسية لا تُحذف"))
    db.run(ctx.conn, "DELETE FROM occasions WHERE id=? AND isBuiltIn=0", (oid,))
    log(ctx, "SETTINGS", "حذف مناسبة", row["name"] if row else "#%d" % oid, "")
    raise Redirect(go("/settings/themes", "تم حذف المناسبة"))

def patient_delete(ctx):
    user = need_admin(ctx)
    pid = int(ctx.form.get("id") or 0)
    p = db.row(ctx.conn, "SELECT * FROM patients WHERE id=?", (pid,))
    db.run(ctx.conn, "DELETE FROM session_ratings WHERE patientId=?", (pid,))
    db.run(ctx.conn, "DELETE FROM patient_accounts WHERE patientId=?", (pid,))
    db.run(ctx.conn, "DELETE FROM appointments WHERE patientId=?", (pid,))
    db.run(ctx.conn, "DELETE FROM session_records WHERE patientId=?", (pid,))
    db.run(ctx.conn, "DELETE FROM patients WHERE id=?", (pid,))
    log(ctx, "PATIENT", "حذف ملف مريضة", p["fullName"] if p else "#%d" % pid, "")
    raise Redirect(go("/patients", "تم حذف الملف"))
