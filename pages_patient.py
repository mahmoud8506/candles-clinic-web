# -*- coding: utf-8 -*-
"""The patient's own pages: her account home and the booking wizard."""
import datetime, time, urllib.parse
import db, ui
from common import spec_label, q, go, Redirect

def register(route):
    route("/patient/home")(patient_home)
    route("/patient/rate", ("POST",))(patient_rate)
    route("/patient/logout")(patient_logout)
    route("/patient/notifications")(patient_notifications)
    route("/book")(booking)
    route("/book/submit", ("POST",))(booking_submit)

def _shell(ctx, body, title="Candles Clinics", nav="", show_logout=True):
    if show_logout:
        logout_html = '<a class="btn sm" href="/patient/logout" style="background:rgba(255,255,255,.16);color:#fff;border-color:rgba(255,255,255,.3)">خروج</a>'
    else:
        logout_html = '<a class="btn sm" href="/" style="background:rgba(255,255,255,.16);color:#fff;border-color:rgba(255,255,255,.3)">دخول</a>' 
    return f"""<!doctype html><html dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{ui.esc(title)}</title>
<link rel="icon" href="/static/ic_launcher_logo.png"><style>{ui.CSS}
body{{background:var(--bg)}}
.phead{{background:linear-gradient(120deg,var(--maroon),var(--rose));color:#fff;padding:16px 18px}}
.phead .in{{max-width:760px;margin:0 auto;display:flex;align-items:center;gap:12px}}
.phead img{{height:46px}}
.phead b{{font-size:16px}}
.pnav{{max-width:760px;margin:0 auto;display:flex;gap:6px;overflow-x:auto;padding:10px 12px 0}}
.pnav a{{white-space:nowrap;padding:8px 13px;border-radius:999px;background:var(--surface);border:1px solid var(--line);color:var(--muted);font-weight:700;font-size:12.5px}}
.pnav a.on{{background:var(--maroon);color:#fff;border-color:var(--maroon)}}
.pwrap{{max-width:760px;margin:0 auto;padding:14px 14px 70px}}
.step{{display:flex;flex-direction:row-reverse;gap:8px;margin-bottom:14px}}
.step span{{flex:1;height:5px;border-radius:99px;background:var(--subtle)}}
.step span.on{{background:var(--maroon)}}
.choice{{display:block;border:1px solid var(--line);border-radius:14px;padding:12px;margin-bottom:8px;background:var(--surface);color:var(--text)}}
.choice:hover{{border-color:var(--rose)}}
.choice b{{display:block}}
.choice .tiny{{color:var(--muted)}}
.day{{display:inline-block;text-align:center;border:1px solid var(--line);border-radius:12px;padding:7px 10px;margin:0 0 8px 6px;background:var(--surface);min-width:62px;color:var(--text)}}
.day.on{{background:var(--maroon);color:#fff;border-color:var(--maroon)}}
.slot{{display:inline-block;border:1px solid var(--line);border-radius:10px;padding:6px 11px;margin:0 0 6px 6px;background:var(--surface);font-size:12.5px;color:var(--text)}}
</style></head><body>
<div class="phead"><div class="in"><img src="/static/brand_lockup_dark.png" style="height:46px;width:auto">
<div class="tiny" style="opacity:.92;margin-inline-start:6px">عيادة التجميل والليزر</div>
<div style="margin-inline-start:14px">{logout_html}</div></div></div>
{nav}
<div class="pwrap">{body}</div>
{ui.toast(ctx.msg)}
</body></html>"""

def _nav(active):
    items = [("home", "مواعيدي", "/patient/home?tab=home"), ("file", "ملفي", "/patient/home?tab=file"),
             ("doctors", "الأطباء", "/patient/home?tab=doctors"), ("services", "الخدمات", "/patient/home?tab=services"),
             ("offers", "عروض Candles", "/patient/home?tab=offers")]
    return '<div class="pnav">' + "".join('<a class="%s" href="%s">%s</a>' % ("on" if active == k else "", href, label)
                                         for k, label, href in items) + '</div>'

def patient_home(ctx):
    if not ctx.patient:
        raise Redirect("/")
    p = ctx.patient
    conn = ctx.conn
    tab = ctx.query.get("tab", "home")
    appts = db.rows(conn, "SELECT * FROM appointments WHERE patientId=? ORDER BY appointmentDate DESC, timeSlot DESC", (p["id"],))
    sessions = db.rows(conn, "SELECT * FROM session_records WHERE patientId=? ORDER BY sessionDate DESC", (p["id"],))
    ratings = {r["appointmentId"]: r for r in db.rows(conn, "SELECT * FROM session_ratings WHERE patientId=?", (p["id"],))}
    today = ui.today_start()
    upcoming = [a for a in appts if a["appointmentDate"] >= today and a["statusKey"] in ("CONFIRMED", "WAITING")]
    upcoming.sort(key=lambda a: (a["appointmentDate"], a["timeSlot"]))
    offers = _active_offers(conn, p)
    notes = _notifications(conn, p)

    if tab == "file":
        rows = "".join("""<div class="card tight"><div class="row between"><b>%s</b><span class="pill gray">%s</span></div>
          <div class="tiny muted">%s • %s</div><div class="small" style="margin-top:4px">%s</div></div>"""
          % (ui.esc(s["procedureTitle"]), ui.esc(spec_label(s["specialtyKey"])), ui.ar_date(s["sessionDate"]),
             ui.esc(s["doctorName"]), ui.esc(s["clinicalNotes"] or s["diagnosis"] or "")) for s in sessions)
        body = ('<div class="card"><h3>ملفي</h3><dl class="kv">'
                '<dt>الاسم</dt><dd>%s</dd><dt>الهاتف</dt><dd>%s</dd><dt>السن</dt><dd>%s</dd>'
                '<dt>نوع البشرة</dt><dd>%s</dd><dt>الحساسية</dt><dd>%s</dd></dl></div>'
                '<div class="section-title">جلساتي</div>%s') % (
            ui.esc(p["fullName"]), ui.esc(p["phone"]), ui.num(ui.age_of(p["birthDate"], p["age"])),
            ui.esc(p["skinType"]), ui.esc(p["allergies"] or "—"), rows or '<div class="empty">لا توجد جلسات</div>')
    elif tab == "doctors":
        docs = db.rows(conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
        days = {"7": "السبت", "1": "الأحد", "2": "الاثنين", "3": "الثلاثاء", "4": "الأربعاء", "5": "الخميس", "6": "الجمعة"}
        body = '<div class="card"><h3>الأطباء</h3>' + "".join(
            '<a class="choice" href="/book?step=2&doctorId=%d"><b>%s</b><span class="tiny">%s</span>'
            '<div class="tiny" style="margin-top:4px">%s</div></a>' % (
                d["id"], ui.esc(d["name"]), ui.esc(spec_label(d["specialtyKey"])),
                "، ".join(days.get(x.strip(), "") for x in d["workingDaysCsv"].split(",") if x.strip()))
            for d in docs) + '</div>'
    elif tab == "services":
        rows = db.rows(conn, "SELECT * FROM clinic_services WHERE isActive=1 ORDER BY specialtyKey, id")
        body = '<div class="card"><h3>الخدمات</h3>' + "".join(
            '<a class="choice" href="/book?step=2&service=%s"><b>%s</b><span class="tiny">%s • %s دقيقة</span></a>'
            % (q(s["title"]), ui.esc(s["title"]), ui.esc(spec_label(s["specialtyKey"])), s["durationMinutes"]) for s in rows) + '</div>'
    elif tab == "offers":
        cards = "".join("""<div class="card">%s<b>%s</b><div class="small muted">%s</div>
          <div class="tiny" style="margin-top:6px">%s — %s</div>
          <a class="btn primary sm" href="/book?step=2&offerId=%d" style="margin-top:8px">احجزي الآن</a></div>"""
          % (('<img src="/banner/offer/%d" style="width:100%%;border-radius:12px;margin-bottom:8px;display:block">' % o["id"]) if o["bannerImage"] else "",
             ui.esc(o["title"]), ui.esc(o["details"] or ""), ui.ar_date(o["rangeStart"]), ui.ar_date(o["rangeEnd"]), o["id"])
          for o in offers)
        body = '<div class="card"><h3>عروض Candles</h3><p class="small muted">عروض سارية</p></div>' + (cards or '<div class="empty">لا توجد عروض حالياً</div>')
    else:
        cards = ""
        for a in upcoming[:4]:
            rate = ratings.get(a["id"])
            rate_html = ""
            if a["statusKey"] == "COMPLETED" and not rate:
                rate_html = """<form method="post" action="/patient/rate" class="row" style="margin-top:8px;gap:6px">
  <input type="hidden" name="appointmentId" value="%d">
  <select name="stars" style="width:110px;padding:6px 8px">%s</select>
  <input type="text" name="comment" placeholder="تعليق (اختياري)" style="flex:1;padding:6px 8px">
  <button class="btn sm primary" type="submit">حفظ</button></form>""" % (
                    a["id"], "".join('<option value="%d">%s</option>' % (i, "★" * i) for i in range(5, 0, -1)))
            elif rate:
                rate_html = '<div class="stars" style="margin-top:6px">%s <span class="tiny muted">تقييمك</span></div>' % ("★" * rate["stars"])
            cards += """<div class="card tight"><div class="row between"><b>%s</b>
              <span class="pill %s">%s</span></div>
              <div class="small muted">%s • %s • %s</div>%s</div>""" % (
                ui.esc(a["serviceName"]), {"CONFIRMED": "confirmed", "WAITING": "waiting", "COMPLETED": "completed",
                                           "CANCELLED": "cancelled"}.get(a["statusKey"], "gray"),
                {"CONFIRMED": "مؤكد", "WAITING": "قيد الانتظار", "COMPLETED": "مكتملة", "CANCELLED": "ملغي"}.get(a["statusKey"], ""),
                ui.ar_date(a["appointmentDate"]), ui.esc(a["timeSlot"]), ui.esc(a["doctorName"]), rate_html)
        body = """<div class="greet"><h1>أهلاً بك، %s</h1><div class="date">%s</div></div>
<div class="card"><div class="row between"><h3>مواعيدي</h3>
  <div class="row"><a class="btn sm" href="/patient/notifications">%s %s</a>
  <a class="btn primary sm" href="/book">احجزي الآن</a></div></div>
  %s</div>
<div class="card"><h3>مواعيدي السابقة</h3>%s</div>""" % (
            ui.esc(p["fullName"].split()[0]), ui.ar_full_date(time.time() * 1000), ui.icon("bell", 14), ui.num(len(notes)),
            cards or '<div class="empty">لا توجد مواعيد قادمة</div>',
            "".join('<div class="row between" style="padding:6px 0;border-bottom:1px solid var(--line-soft)"><span>%s</span><span class="tiny muted">%s • %s</span></div>'
                    % (ui.esc(a["serviceName"]), ui.ar_date(a["appointmentDate"]), ui.esc(a["timeSlot"]))
                    for a in appts if a not in upcoming) or '<div class="empty">—</div>')
    return _shell(ctx, body, "Candles Clinics", _nav(tab))

def _active_offers(conn, p):
    now = int(time.time() * 1000)
    rows = db.rows(conn, "SELECT * FROM offers WHERE isVisible=1 AND rangeStart<=? AND rangeEnd>=? ORDER BY sortOrder, id", (now, now))
    out = []
    for o in rows:
        if o["appliesToAll"]:
            out.append(o)
            continue
        if o["patientId"] and o["patientId"] == p["id"]:
            out.append(o); continue
        age = ui.age_of(p["birthDate"], p["age"])
        if o["ageMin"] and age < o["ageMin"]:
            continue
        if o["ageMax"] and age > o["ageMax"]:
            continue
        if o["birthMonth"] and p["birthDate"]:
            if ui.dt(p["birthDate"]).month != o["birthMonth"]:
                continue
        out.append(o)
    return out

def _notifications(conn, p):
    notes = []
    for a in db.rows(conn, "SELECT * FROM appointments WHERE patientId=? ORDER BY appointmentDate DESC LIMIT 6", (p["id"],)):
        label = {"CONFIRMED": "تم تأكيد موعدك", "WAITING": "طلبك قيد التنفيذ لحين رد العيادة",
                 "COMPLETED": "تم تنفيذ الجلسة", "CANCELLED": "تم إلغاء الموعد"}.get(a["statusKey"], "")
        notes.append("%s — %s %s" % (label, ui.ar_date(a["appointmentDate"]), a["timeSlot"]))
    return notes

def patient_rate(ctx):
    if not ctx.patient:
        raise Redirect("/")
    aid = int(ctx.form.get("appointmentId") or 0)
    stars = int(ctx.form.get("stars") or 5)
    comment = ctx.form.get("comment") or ""
    now = int(time.time() * 1000)
    existing = db.row(ctx.conn, "SELECT * FROM session_ratings WHERE appointmentId=?", (aid,))
    if existing:
        db.run(ctx.conn, "UPDATE session_ratings SET stars=?, comment=?, updatedAt=? WHERE id=?", (stars, comment, now, existing["id"]))
    else:
        db.run(ctx.conn, "INSERT INTO session_ratings(appointmentId,patientId,stars,comment,createdAt,updatedAt) VALUES(?,?,?,?,?,?)",
               (aid, ctx.patient["id"], stars, comment, now, now))
    raise Redirect(go("/patient/home", "تم حفظ تقييمك، شكراً لك"))

def patient_notifications(ctx):
    if not ctx.patient:
        raise Redirect("/")
    notes = _notifications(ctx.conn, ctx.patient)
    cards = "".join('<div class="card tight"><div class="row" style="gap:8px">%s<span>%s</span></div></div>'
                    % (ui.icon("bell", 16), ui.esc(n)) for n in notes)
    body = ('<div class="card"><div class="row between"><h3>التنبيهات</h3>'
            '<a class="btn sm" href="/patient/home">رجوع</a></div></div>' + (cards or '<div class="empty">لا توجد تنبيهات</div>'))
    return _shell(ctx, body, "التنبيهات", _nav("home"))

def patient_logout(ctx):
    ctx.logout()
    raise Redirect("/")

# ------------------------------------------------------------------ booking wizard
SLOTS = ["10:00 ص", "10:30 ص", "11:00 ص", "11:30 ص", "12:00 م", "12:30 م", "01:00 م", "01:30 م", "02:00 م",
         "02:30 م", "03:00 م", "03:30 م", "04:00 م", "04:30 م", "05:00 م", "05:30 م", "06:00 م", "06:30 م",
         "07:00 م", "07:30 م", "08:00 م"]

def booking(ctx):
    conn = ctx.conn
    step = int(ctx.query.get("step") or 1)
    name = ctx.query.get("name") or (ctx.patient["fullName"] if ctx.patient else "")
    phone = ctx.query.get("phone") or (ctx.patient["phone"] if ctx.patient else "")
    service = ctx.query.get("service") or ""
    doctor_id = ctx.query.get("doctorId") or ""
    day_ms = int(ctx.query.get("day") or ui.today_start())
    slot = ctx.query.get("slot") or ""
    offer_id = ctx.query.get("offerId") or ""
    if service and not doctor_id:
        step = max(step, 2)
    if service and not slot:
        step = max(step, 3)

    def stepbar(n):
        return '<div class="step">%s</div>' % "".join('<span class="%s"></span>' % ("on" if i <= n else "") for i in range(1, 4))

    head = '<div class="card"><h3>احجزي موعدك</h3><p class="small muted">اختاري الخدمة الأول، بعدها اختاري اليوم والوقت المتاح، والتأكيد بيوصلك على واتساب.</p></div>'
    if step == 1:
        body = head + stepbar(1) + """
<div class="card">
  <h3>اسمك ورقمك</h3>
  <form method="get" action="/book">
    <input type="hidden" name="step" value="2">
    <div class="field"><label class="f">الاسم بالكامل</label><input type="text" name="name" value="%s" required></div>
    <div class="field"><label class="f">رقم الهاتف</label><input type="tel" name="phone" value="%s" required></div>
    <button class="btn primary" style="width:100%%;justify-content:center" type="submit">متابعة</button>
  </form>
</div>""" % (ui.esc(name), ui.esc(phone))
    elif step == 2:
        rows = db.rows(conn, "SELECT * FROM clinic_services WHERE isActive=1 ORDER BY specialtyKey, id")
        cards = "".join('<a class="choice" href="/book?step=3&name=%s&phone=%s&service=%s%s"><b>%s</b>'
                        '<span class="tiny">%s • %s دقيقة</span></a>'
                        % (q(name), q(phone), q(s["title"]), ("&offerId=" + offer_id) if offer_id else "",
                           ui.esc(s["title"]), ui.esc(spec_label(s["specialtyKey"])), s["durationMinutes"]) for s in rows)
        body = head + stepbar(2) + '<div class="card"><h3>اختاري الخدمة</h3>%s</div>' % (cards or '<div class="empty">لا توجد خدمات متاحة للحجز الآن</div>')
    elif step == 3:
        docs = db.rows(conn, "SELECT * FROM doctors WHERE isActive=1 ORDER BY id")
        if not doctor_id and docs:
            doctor_id = str(docs[0]["id"])
        days = []
        for i in range(14):
            d = datetime.date.today() + datetime.timedelta(days=i)
            days.append((int(datetime.datetime(d.year, d.month, d.day).timestamp() * 1000), d))
        day_html = "".join('<a class="day %s" href="/book?step=3&name=%s&phone=%s&service=%s&doctorId=%s&day=%d%s">%s<div class="tiny">%s</div></a>'
                           % ("on" if ms == day_ms else "", q(name), q(phone), q(service), doctor_id, ms,
                              ("&offerId=" + offer_id) if offer_id else "", ui.AR_DAYS[d.weekday()][:3], d.day) for ms, d in days)
        booked = {a["timeSlot"] for a in db.rows(conn, "SELECT timeSlot FROM appointments WHERE appointmentDate=? AND statusKey!='CANCELLED'", (day_ms,))}
        slot_html = "".join('<a class="slot %s" href="/book?step=4&name=%s&phone=%s&service=%s&doctorId=%s&day=%d&slot=%s%s">%s</a>'
                            % ("on" if s == slot else "", q(name), q(phone), q(service), doctor_id, day_ms, q(s),
                               ("&offerId=" + offer_id) if offer_id else "", s) for s in SLOTS if s not in booked)
        doc_html = "".join('<a class="tab %s" href="/book?step=3&name=%s&phone=%s&service=%s&doctorId=%d&day=%d%s">%s</a>'
                           % ("on" if str(d["id"]) == str(doctor_id) else "", q(name), q(phone), q(service), d["id"], day_ms,
                              ("&offerId=" + offer_id) if offer_id else "", ui.esc(d["name"])) for d in docs)
        body = head + stepbar(3) + """
<div class="card"><h3>اختاري اليوم والوقت</h3>
  <div class="tabrow">%s</div>
  <div style="margin:10px 0">%s</div>
  <div class="section-title">الوقت</div>
  <div>%s</div>
  <p class="tiny muted" style="margin-top:10px">المواعيد المعروضة متاحة للحجز، والتأكيد النهائي من العيادة.</p>
</div>""" % (doc_html, day_html, slot_html or '<div class="empty">لا توجد أوقات متاحة في اليوم ده</div>')
    else:
        doc = db.row(conn, "SELECT * FROM doctors WHERE id=?", (int(doctor_id or 0),))
        svc = db.row(conn, "SELECT * FROM clinic_services WHERE title=?", (service,))
        price = svc["defaultPrice"] if svc else 0
        body = head + stepbar(3) + """
<div class="card">
  <h3>تأكيد الموعد</h3>
  <dl class="kv" style="margin:10px 0">
    <dt>الاسم</dt><dd>%s</dd><dt>الهاتف</dt><dd>%s</dd>
    <dt>الخدمة</dt><dd>%s</dd><dt>الطبيبة</dt><dd>%s</dd>
    <dt>التاريخ</dt><dd>%s</dd><dt>الوقت</dt><dd>%s</dd>
  </dl>
  <form method="post" action="/book/submit">
    <input type="hidden" name="name" value="%s"><input type="hidden" name="phone" value="%s">
    <input type="hidden" name="service" value="%s"><input type="hidden" name="doctorId" value="%s">
    <input type="hidden" name="day" value="%d"><input type="hidden" name="slot" value="%s">
    <input type="hidden" name="offerId" value="%s">
    <button class="btn primary" style="width:100%%;justify-content:center" type="submit">تأكيد الحجز</button>
  </form>
  <a class="btn ghost sm" href="/book?step=3&name=%s&phone=%s&service=%s&doctorId=%s&day=%d" style="margin-top:8px">تعديل</a>
</div>""" % (ui.esc(name), ui.esc(phone), ui.esc(service), ui.esc(doc["name"] if doc else ""),
             ui.ar_date(day_ms), ui.esc(slot), ui.esc(name), ui.esc(phone), ui.esc(service), ui.esc(doctor_id),
             day_ms, ui.esc(slot), ui.esc(offer_id), q(name), q(phone), q(service), doctor_id, day_ms)
    return _shell(ctx, body, "احجزي موعدك", show_logout=bool(ctx.patient))

def booking_submit(ctx):
    f = ctx.form
    name = (f.get("name") or "").strip()
    phone = (f.get("phone") or "").strip()
    service = f.get("service") or ""
    if not name or not phone:
        raise Redirect(go("/book", "يرجى إدخال الاسم ورقم الهاتف"))
    conn = ctx.conn
    svc = db.row(conn, "SELECT * FROM clinic_services WHERE title=?", (service,))
    spec = svc["specialtyKey"] if svc else "DERMATOLOGY"
    doc = db.row(conn, "SELECT * FROM doctors WHERE id=?", (int(f.get("doctorId") or 0),))
    patient = db.row(conn, "SELECT * FROM patients WHERE phone=?", (phone,))
    now = int(time.time() * 1000)
    if not patient:
        pid = db.run(conn, "INSERT INTO patients(fullName,phone,age,gender,fileNumber,address,emergencyContact,skinType,"
                     "fitzpatrickPhototype,allergies,chronicConditions,currentMedications,previousCosmeticProcedures,notes,createdAt)"
                     " VALUES(?,?,28,'أنثى','','','','مختلطة','','','','','','أُنشئ من تطبيق الحجز',?)", (name, phone, now))
    else:
        pid = patient["id"]
    db.run(conn, "INSERT INTO appointments(patientId,specialtyKey,serviceName,doctorName,doctorId,appointmentDate,timeSlot,"
           "statusKey,price,paidAmount,notes,offerId,reminder24hSent,reminder2hSent,autoRemindersScheduled,createdAt)"
           " VALUES(?,?,?,?,?,?,?,'WAITING',?,0,'طلب حجز من التطبيق',?,0,0,1,?)",
           (pid, spec, service, doc["name"] if doc else "", int(f.get("doctorId") or 0) or None,
            int(f.get("day") or ui.today_start()), f.get("slot") or "", svc["defaultPrice"] if svc else 0,
            int(f.get("offerId") or 0) or None, now))
    body = """
<div class="card" style="text-align:center">
  <div style="width:64px;height:64px;border-radius:22px;background:var(--green-bg);color:var(--green);display:grid;place-items:center;margin:6px auto 12px">%s</div>
  <h2>طلبك قيد التنفيذ لحين رد العيادة</h2>
  <p class="muted">هيتم تأكيد الموعد معاكي على واتساب.</p>
  <a class="btn primary" href="/book">حجز موعد آخر</a>
</div>""" % ui.icon("check", 30)
    return _shell(ctx, body, "تم إرسال طلب الحجز", show_logout=bool(ctx.patient))
