# -*- coding: utf-8 -*-
"""Reports: the session log, the financial report, expenses and the printouts."""
import datetime, time
import db, ui
from common import need_staff, page, spec_label, log, q, go, Redirect, STATUS_LABEL

def register(route):
    route("/reports")(reports)
    route("/reports/expense/save", ("POST",))(expense_save)
    route("/reports/expense/delete", ("POST",))(expense_delete)
    route("/reports/print")(printout)
    route("/reports/csv")(csv_export)

EXPENSE_CATS = [("SALARIES", "رواتب"), ("RENT", "إيجار"), ("UTILITIES", "كهرباء ومياه"),
                ("SUPPLIES", "مستلزمات"), ("MAINTENANCE", "صيانة"), ("MARKETING", "دعاية"),
                ("OTHER", "أخرى")]

def period_bounds(period, start=None, end=None):
    today = datetime.date.today()
    if period == "week":
        s = today - datetime.timedelta(days=6)
        return (int(datetime.datetime(s.year, s.month, s.day).timestamp() * 1000),
                int(datetime.datetime(today.year, today.month, today.day).timestamp() * 1000) + 86400000, "هذا الأسبوع")
    if period == "month":
        s = datetime.datetime(today.year, today.month, 1)
        e = datetime.datetime(today.year + (today.month // 12), (today.month % 12) + 1, 1)
        return int(s.timestamp() * 1000), int(e.timestamp() * 1000), "هذا الشهر"
    if period == "custom" and start and end:
        s = datetime.date.fromisoformat(start)
        e = datetime.date.fromisoformat(end)
        return (int(datetime.datetime(s.year, s.month, s.day).timestamp() * 1000),
                int(datetime.datetime(e.year, e.month, e.day).timestamp() * 1000) + 86400000, "من %s إلى %s" % (start, end))
    return (int(datetime.datetime(today.year, today.month, today.day).timestamp() * 1000),
            int(datetime.datetime(today.year, today.month, today.day).timestamp() * 1000) + 86400000, "اليوم")

def summary(conn, start, end, doctor_id=None):
    sql = ("SELECT s.*, p.fullName FROM session_records s JOIN patients p ON p.id=s.patientId "
           "WHERE s.sessionDate >= ? AND s.sessionDate < ?")
    args = [start, end]
    if doctor_id:
        sql += " AND s.doctorId = ?"; args.append(doctor_id)
    sessions = db.rows(conn, sql + " ORDER BY s.sessionDate DESC", args)
    billed = sum((s["cost"] or 0) for s in sessions)
    paid = sum((s["paid"] or 0) for s in sessions)
    cons = sum((s["consumablesCost"] or 0) for s in sessions)
    shares = sum((s["doctorShareAmount"] or 0) for s in sessions)
    expenses = db.rows(conn, "SELECT * FROM clinic_expenses WHERE expenseDate >= ? AND expenseDate < ?", (start, end))
    exp_total = sum((e["amount"] or 0) for e in expenses)
    net = billed - cons - shares - exp_total
    return {"sessions": sessions, "billed": billed, "paid": paid, "outstanding": billed - paid,
            "consumables": cons, "shares": shares, "expenses": expenses, "expenses_total": exp_total, "net": net}

def reports(ctx):
    user = need_staff(ctx, "FINANCIAL_REPORTS")
    conn = ctx.conn
    tab = ctx.query.get("tab", "sessions")
    period = ctx.query.get("period", "today")
    start, end, label = period_bounds(period, ctx.query.get("from"), ctx.query.get("to"))
    doctor_id = user.get("linkedDoctorId") if user["roleKey"] == "DOCTOR" else None
    s = summary(conn, start, end, doctor_id)
    search = (ctx.query.get("q") or "").strip()
    sessions = s["sessions"]
    if search:
        sessions = [x for x in sessions if search in (x["procedureTitle"] or "") or search in (x["doctorName"] or "")]
    tabs = ('<div class="tabrow">'
            '<a class="tab %s" href="/reports?tab=sessions&period=%s">سجل الجلسات</a>'
            '<a class="tab %s" href="/reports?tab=finance&period=%s">التقارير المالية</a>'
            '</div>') % ("on" if tab == "sessions" else "", period, "on" if tab == "finance" else "", period)
    periods = ('<div class="row" style="margin-bottom:12px">%s</div>' % "".join(
        '<a class="btn sm %s" href="/reports?tab=%s&period=%s">%s</a>' % ("primary" if period == p else "", tab, p, lbl)
        for p, lbl in (("today", "اليوم"), ("week", "هذا الأسبوع"), ("month", "هذا الشهر"))))
    if tab == "finance":
        body = tabs + periods + _finance_card(ctx, s, start, end, label) + _expenses_card(ctx, s, label)
    else:
        rows = "".join("""<tr><td>%s</td><td><a href="/patients/%d">%s</a></td><td>%s</td><td>%s</td>
          <td class="num">%s</td><td class="num">%s</td><td class="num">%s</td>
          <td><a class="btn sm" href="/sessions/%d">تفاصيل</a></td></tr>""" % (
            ui.ar_date(x["sessionDate"]), x["patientId"], ui.esc(x["fullName"]), ui.esc(x["procedureTitle"]),
            ui.esc(x["doctorName"]), ui.money(x["cost"]), ui.money(x["paid"]),
            ui.money(max(0, (x["cost"] or 0) - (x["paid"] or 0))), x["id"]) for x in sessions)
        body = tabs + periods + """
<div class="grid g4" style="margin-bottom:14px">
  <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">إجمالي الجلسات</div></div></div>
  <div class="stat gold"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">المحصل فعلياً</div></div></div>
  <div class="stat rose"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">المتبقي</div></div></div>
  <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">%s</div></div></div>
</div>
<div class="card">
  <div class="row between"><h3>سجل الجلسات (%s)</h3>
    <form method="get" action="/reports" class="row">
      <input type="hidden" name="tab" value="sessions"><input type="hidden" name="period" value="%s">
      <input type="text" name="q" value="%s" placeholder="ابحث باسم المريض أو الإجراء أو الطبيب" style="width:260px">
      <button class="btn sm" type="submit">%s بحث</button>
    </form></div>
  <div class="tbl-wrap"><table><thead><tr><th>التاريخ</th><th>المريضة</th><th>الخدمة</th><th>الطبيبة</th>
  <th>السعر</th><th>المدفوع</th><th>المتبقي</th><th></th></tr></thead><tbody>%s</tbody></table></div>
  %s
</div>""" % (ui.icon("services", 18), ui.num(len(s["sessions"])), ui.icon("money", 18), ui.money(s["paid"]),
             ui.icon("clock", 18), ui.money(s["outstanding"]), ui.icon("reports", 18), ui.money(s["billed"]), label,
             ui.num(len(sessions)), period, ui.esc(search), ui.icon("search", 14),
             rows or '<tr><td colspan="8"><div class="empty">لا توجد جلسات مسجلة</div></td></tr>',
             '<p class="small muted" style="margin-top:8px">سجّل جلسات الجلدية والليزر والفيلر والتغذية هنا لحفظ التاريخ الطبي والمالي لكل مريض.</p>')
    return page(ctx, "التقارير", body, "SESSIONS", fab=("/sessions/new", "تسجيل جلسة"))

def _finance_card(ctx, s, start, end, label):
    surplus = s["net"] >= 0
    period = ctx.query.get("period", "today")
    print_url = "/reports/print?kind=daily&from=%s&to=%s" % (
        ui.dt(start).date().isoformat(), (ui.dt(end) - datetime.timedelta(days=1)).date().isoformat())
    return """
<div class="card">
  <div class="row between"><h3>التقرير المالي · %s</h3>
    <div class="row"><a class="btn sm" target="_blank" href="%s">%s طباعة التقرير</a>
      <a class="btn sm" href="/reports/csv?kind=daily&period=%s">%s تصدير CSV</a>
      <a class="btn sm" href="/settings/clinic-profits">%s أرباح العيادة</a></div></div>
  <p class="small muted">%s جلسات علاجية مسجلة</p>
  <div class="grid g4" style="margin:10px 0">
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">إجمالي الإيرادات</div></div></div>
    <div class="stat rose"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">إجمالي المصروفات</div></div></div>
    <div class="stat gold"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">%s</div></div></div>
    <div class="stat"><div class="icbox">%s</div><div><div class="v num">%s</div><div class="l">المتبقي على المرضى</div></div></div>
  </div>
  <div class="hint">المحصل نقداً: %s &nbsp;•&nbsp; المتبقي: %s</div>
  <div class="section-title">تفصيل المصروفات التشغيلية</div>
  <table><tbody>
    <tr><td>مستحقات ونسب الأطباء</td><td class="num">%s</td></tr>
    <tr><td>مصروفات العيادة المسجلة (رواتب / فواتير / أخرى)</td><td class="num">%s</td></tr>
    <tr><td>مستهلكات المخزون المستخدمة بالجلسات</td><td class="num">%s</td></tr>
    <tr><td><b>الإجمالي</b></td><td class="num"><b>%s</b></td></tr>
  </tbody></table>
</div>""" % (label, print_url, ui.icon("print", 14), period, ui.icon("backup", 14), ui.icon("money", 14), ui.num(len(s["sessions"])),
             ui.icon("money", 18), ui.money(s["billed"]), ui.icon("reports", 18), ui.money(s["expenses_total"] + s["consumables"] + s["shares"]),
             ui.icon("check", 18), ui.money(s["net"]), "فائض تشغيلي" if surplus else "عجز تشغيلي",
             ui.icon("clock", 18), ui.money(s["outstanding"]),
             ui.money(s["paid"]), ui.money(s["outstanding"]), ui.money(s["shares"]), ui.money(s["expenses_total"]),
             ui.money(s["consumables"]), ui.money(s["expenses_total"] + s["consumables"] + s["shares"]))

def _expenses_card(ctx, s, label):
    rows = "".join("""<tr><td>%s</td><td>%s</td><td class="num">%s</td><td>%s</td>
      <td><form method="post" action="/reports/expense/delete" style="display:inline" data-confirm="حذف بند المصروف؟">
      <input type="hidden" name="id" value="%d"><button class="btn sm danger" type="submit">حذف</button></form></td></tr>""" % (
        ui.esc(e["title"]), dict(EXPENSE_CATS).get(e["categoryKey"], e["categoryKey"]), ui.money(e["amount"]),
        ui.esc(e["recordedByName"]), e["id"]) for e in s["expenses"])
    return """
<div class="card">
  <div class="row between"><h3>مصروفات العيادة اليومية والتشغيلية</h3>
    <span class="pill gold">الإجمالي المسجل: %s</span></div>
  <div class="tbl-wrap"><table><thead><tr><th>البيان</th><th>التصنيف</th><th>المبلغ</th><th>بواسطة</th><th></th></tr></thead>
  <tbody>%s</tbody></table></div>
  <form method="post" action="/reports/expense/save" style="margin-top:12px">
    <div class="formgrid">
      <div class="field"><label class="f">بيان / وصف المصروف *</label><input type="text" name="title" placeholder="مثال: فاتورة كهرباء، مستلزمات تعقيم، رواتب..." required></div>
      <div class="field"><label class="f">تصنيف المصروف</label><select name="categoryKey">%s</select></div>
      <div class="field"><label class="f">المبلغ (ج.م) *</label><input type="number" step="0.01" name="amount" required></div>
      <div class="field"><label class="f">تاريخ المصروف</label><input type="date" lang="en-CA" name="date" value="%s"></div>
    </div>
    <div class="field"><label class="f">ملاحظات أو رقم الفاتورة</label><input type="text" name="notes"></div>
    <button class="btn primary" type="submit">%s حفظ المصروف</button>
  </form>
</div>""" % (ui.money(s["expenses_total"]), rows or '<tr><td colspan="5"><div class="empty">لا توجد مصروفات في هذا النطاق</div></td></tr>',
             "".join('<option value="%s">%s</option>' % (k, v) for k, v in EXPENSE_CATS),
             datetime.date.today().isoformat(), ui.icon("check", 15))

def expense_save(ctx):
    user = need_staff(ctx, "FINANCIAL_REPORTS")
    f = ctx.form
    d = datetime.date.fromisoformat(f.get("date") or datetime.date.today().isoformat())
    ms = int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
    db.run(ctx.conn, "INSERT INTO clinic_expenses(title,categoryKey,amount,expenseDate,recordedByName,notes,createdAt) VALUES(?,?,?,?,?,?,?)",
           (f.get("title", "").strip(), f.get("categoryKey") or "OTHER", float(f.get("amount") or 0), ms,
            user["displayName"], f.get("notes", ""), int(time.time() * 1000)))
    log(ctx, "FINANCE", "تسجيل مصروف", f.get("title", ""), f.get("amount", ""))
    raise Redirect(go("/reports?tab=finance", "تم حفظ المصروف"))

def expense_delete(ctx):
    user = need_staff(ctx, "FINANCIAL_REPORTS")
    eid = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "DELETE FROM clinic_expenses WHERE id=?", (eid,))
    log(ctx, "FINANCE", "حذف مصروف", "#%d" % eid, "")
    raise Redirect(go("/reports?tab=finance", "تم حذف المصروف"))

# ------------------------------------------------------------------ printouts
def printout(ctx):
    user = need_staff(ctx, "FINANCIAL_REPORTS")
    kind = ctx.query.get("kind", "daily")
    period = ctx.query.get("period", "today")
    start, end, label = period_bounds(period, ctx.query.get("from"), ctx.query.get("to"))
    s = summary(ctx.conn, start, end)
    if kind == "eod":
        day = ctx.query.get("day") or datetime.date.today().isoformat()
        d = datetime.date.fromisoformat(day)
        start = int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000)
        end = start + 86400000
        s = summary(ctx.conn, start, end)
        label = ui.ar_full_date(start)
        rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            ui.esc(x["procedureTitle"]), ui.esc(x["fullName"]), ui.esc(x["doctorName"]),
            ui.money(x["cost"]), ui.money(x["paid"])) for x in s["sessions"])
        inner = """
<h1 style="text-align:center">تقرير نهاية اليوم</h1>
<div class="small" style="text-align:center;margin-bottom:12px">%s</div>
<table><tbody>
<tr><td>الجلسات</td><td class="num">%s</td></tr>
<tr><td>الإيرادات</td><td class="num">%s</td></tr>
<tr><td>المحصل نقداً</td><td class="num">%s</td></tr>
<tr><td>المتبقي غير المحصل</td><td class="num">%s</td></tr>
<tr><td>مستحقات الأطباء</td><td class="num">%s</td></tr>
<tr><td>مصروفات العيادة اليومية</td><td class="num">%s</td></tr>
<tr><td><b>الصافي</b></td><td class="num"><b>%s</b></td></tr>
</tbody></table>
<div class="section-title">جلسات اليوم</div>
<table><thead><tr><th>الخدمة</th><th>المريضة</th><th>الطبيبة</th><th>السعر</th><th>المدفوع</th></tr></thead>
<tbody>%s</tbody></table>""" % (label, ui.num(len(s["sessions"])), ui.money(s["billed"]), ui.money(s["paid"]),
                                ui.money(s["outstanding"]), ui.money(s["shares"]), ui.money(s["expenses_total"]),
                                ui.money(s["net"]), rows or '<tr><td colspan="5">لا توجد جلسات</td></tr>')
    elif kind == "profits":
        by_spec = {}
        for x in s["sessions"]:
            by_spec.setdefault(x["specialtyKey"], [0, 0.0])
            by_spec[x["specialtyKey"]][0] += 1
            by_spec[x["specialtyKey"]][1] += x["cost"] or 0
        spec_rows = "".join('<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td></tr>' % (
            ui.esc(spec_label(k)), ui.num(v[0]), ui.money(v[1])) for k, v in by_spec.items())
        by_doc = {}
        for x in s["sessions"]:
            by_doc.setdefault(x["doctorName"] or "—", [0, 0.0, 0.0])
            by_doc[x["doctorName"] or "—"][0] += 1
            by_doc[x["doctorName"] or "—"][1] += x["cost"] or 0
            by_doc[x["doctorName"] or "—"][2] += x["doctorShareAmount"] or 0
        doc_rows = "".join('<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td></tr>' % (
            ui.esc(k), ui.num(v[0]), ui.money(v[1]), ui.money(v[2])) for k, v in by_doc.items())
        inner = """
<h1 style="text-align:center">أرباح الفترة</h1>
<div class="small" style="text-align:center;margin-bottom:12px">%s</div>
<table><tbody>
<tr><td>عدد الجلسات</td><td class="num">%s</td></tr>
<tr><td>إجمالي الإيرادات</td><td class="num">%s</td></tr>
<tr><td>المحصل</td><td class="num">%s</td></tr>
<tr><td>مستهلكات</td><td class="num">%s</td></tr>
<tr><td>مستحقات الأطباء</td><td class="num">%s</td></tr>
<tr><td>مصروفات</td><td class="num">%s</td></tr>
<tr><td><b>صافي الربح</b></td><td class="num"><b>%s</b></td></tr>
</tbody></table>
<div class="section-title">حسب القسم</div>
<table><thead><tr><th>القسم</th><th>جلسات</th><th>الإيراد</th></tr></thead><tbody>%s</tbody></table>
<div class="section-title">إنجاز الأطباء</div>
<table><thead><tr><th>الطبيبة</th><th>جلسات</th><th>الإيراد</th><th>حصة الطبيبة</th></tr></thead><tbody>%s</tbody></table>""" % (
            label, ui.num(len(s["sessions"])), ui.money(s["billed"]), ui.money(s["paid"]), ui.money(s["consumables"]),
            ui.money(s["shares"]), ui.money(s["expenses_total"]), ui.money(s["net"]), spec_rows, doc_rows)
    else:
        inner = """
<h1 style="text-align:center">التقرير المالي</h1>
<div class="small" style="text-align:center;margin-bottom:12px">%s</div>
<table><tbody>
<tr><td>عدد الجلسات</td><td class="num">%s</td></tr>
<tr><td>إجمالي الإيرادات</td><td class="num">%s</td></tr>
<tr><td>المحصل نقداً</td><td class="num">%s</td></tr>
<tr><td>المتبقي على المرضى</td><td class="num">%s</td></tr>
<tr><td>مستهلكات</td><td class="num">%s</td></tr>
<tr><td>مستحقات الأطباء</td><td class="num">%s</td></tr>
<tr><td>مصروفات مسجلة</td><td class="num">%s</td></tr>
<tr><td><b>الصافي</b></td><td class="num"><b>%s</b></td></tr>
</tbody></table>""" % (label, ui.num(len(s["sessions"])), ui.money(s["billed"]), ui.money(s["paid"]), ui.money(s["outstanding"]),
                    ui.money(s["consumables"]), ui.money(s["shares"]), ui.money(s["expenses_total"]), ui.money(s["net"]))
    import pages_staff
    return pages_staff._print_shell("تقرير", inner)


def csv_export(ctx):
    user = need_staff(ctx, "FINANCIAL_REPORTS")
    kind = ctx.query.get("kind", "daily")
    period = ctx.query.get("period", "today")
    start, end, label = period_bounds(period, ctx.query.get("from"), ctx.query.get("to"))
    s = summary(ctx.conn, start, end)
    import csv, io
    buf = io.StringIO()
    w = csv.writer(buf)
    if kind == "sessions":
        w.writerow(["التاريخ", "المريضة", "الخدمة", "الطبيبة", "السعر", "المدفوع", "المتبقي"])
        for x in s["sessions"]:
            w.writerow([ui.dt(x["sessionDate"]).strftime("%Y-%m-%d"), x["fullName"], x["procedureTitle"],
                        x["doctorName"], "%.2f" % (x["cost"] or 0), "%.2f" % (x["paid"] or 0),
                        "%.2f" % max(0, (x["cost"] or 0) - (x["paid"] or 0))])
    else:
        w.writerow(["البند", "القيمة"])
        w.writerow(["الفترة", label])
        w.writerow(["عدد الجلسات", len(s["sessions"])])
        w.writerow(["إجمالي الإيرادات", "%.2f" % s["billed"]])
        w.writerow(["المحصل", "%.2f" % s["paid"]])
        w.writerow(["المتبقي على المرضى", "%.2f" % s["outstanding"]])
        w.writerow(["المستهلكات", "%.2f" % s["consumables"]])
        w.writerow(["مستحقات الأطباء", "%.2f" % s["shares"]])
        w.writerow(["مصروفات مسجلة", "%.2f" % s["expenses_total"]])
        w.writerow(["الصافي", "%.2f" % s["net"]])
        w.writerow([])
        w.writerow(["المصروفات", "التصنيف", "المبلغ", "بواسطة"])
        for e in s["expenses"]:
            w.writerow([e["title"], e["categoryKey"], "%.2f" % (e["amount"] or 0), e["recordedByName"]])
    data = ("\ufeff" + buf.getvalue()).encode("utf-8")
    return ("blob", data, "text/csv; charset=utf-8", "candles-report-%s.csv" % kind)
