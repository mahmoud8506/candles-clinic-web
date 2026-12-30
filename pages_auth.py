# -*- coding: utf-8 -*-
"""Sign-in: the patient's own screen, the staff sign-in, and the first-run admin."""
import time
import db, ui, auth
from common import q, go, Redirect, log

def register(route):
    route("/")(landing)
    route("/patient/login", ("POST",))(patient_login)
    route("/patient/register", ("POST",))(patient_register)
    route("/login")(staff_login_page)
    route("/login", ("POST",))(staff_login_post)
    route("/setup")(setup_page)
    route("/setup", ("POST",))(setup_post)
    route("/logout")(logout)

def _patient_shell(ctx, body):
    return f"""<!doctype html><html dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Candles Clinics</title>
<link rel="icon" href="/static/ic_launcher_logo.png"><style>{ui.CSS}
body{{background:linear-gradient(180deg,#FDF9FA 0%,#FAEBEE 100%);min-height:100vh}}
.hero{{max-width:520px;margin:0 auto;padding:22px 16px 40px}}
.brandline{{display:flex;align-items:center;gap:10px;justify-content:center;margin-bottom:6px}}
.brandline img{{height:58px}}
.hero h1{{text-align:center;font-size:24px;margin:6px 0 2px}}
.hero .sub{{text-align:center;color:var(--muted);font-size:13px;margin-bottom:16px;letter-spacing:2px}}
.seg{{display:flex;background:var(--subtle);border-radius:14px;padding:4px;margin-bottom:14px}}
.seg button{{flex:1;border:none;background:transparent;padding:9px;border-radius:11px;font-weight:800;color:var(--muted);font-family:inherit;cursor:pointer;font-size:13px}}
.seg button.on{{background:var(--surface);color:var(--maroon);box-shadow:var(--shadow)}}
.ghostlink{{display:block;text-align:center;margin-top:12px;font-weight:800;color:var(--maroon);font-size:13px}}
.lock{{position:fixed;inset-inline-start:18px;top:18px;width:42px;height:42px;border-radius:13px;background:var(--surface);
 border:1px solid var(--line);display:grid;place-items:center;color:var(--maroon);box-shadow:var(--shadow)}}
</style></head><body>
<a class="lock" href="/login" title="دخول الفريق">{ui.icon("shield",20)}</a>
<div class="hero">{body}</div></body></html>"""

def landing(ctx):
    if ctx.patient:
        raise Redirect("/patient/home")
    if ctx.user:
        raise Redirect("/dashboard")
    setup_needed = (db.one(ctx.conn, "SELECT count(*) FROM user_accounts") or 0) == 0
    msg = ctx.msg
    reg = ctx.query.get("mode") == "register"
    body = f"""
<div class="brandline"><img src="/static/candles_clinic_emblem.png" alt="Candles Clinics"></div>
<h1>أهلاً بك في عيادات</h1>
<div class="sub">CANDLES CLINICS</div>
<div class="login-card">
  {f'<div class="err">{ui.esc(msg)}</div>' if msg else ''}
  <div class="seg">
    <button class="{'on' if not reg else ''}" onclick="location.href='/'">تسجيل الدخول</button>
    <button class="{'on' if reg else ''}" onclick="location.href='/?mode=register'">حساب جديد</button>
  </div>
  {'<form method="post" action="/patient/login">' if not reg else '<form method="post" action="/patient/register">'}
    {'' if not reg else '<div class="field"><label class="f">الاسم بالكامل</label><input type="text" name="fullName" required></div>'}
    <div class="field"><label class="f">رقم الموبايل</label><input type="tel" name="phone" inputmode="tel" required></div>
    <div class="field"><label class="f">كلمة السر</label><input type="password" name="password" required></div>
    {'' if not reg else '<div class="field"><label class="f">تأكيد كلمة السر</label><input type="password" name="password2" required></div>'}
    <button class="btn primary" style="width:100%;justify-content:center" type="submit">
      {'دخول' if not reg else 'إنشاء الحساب'}</button>
  </form>
  <a class="ghostlink" href="/book">احجزي من غير حساب</a>
</div>
{'' if not setup_needed else '<div class="hint" style="margin-top:14px">أول تشغيل: اضغط أيقونة القفل بالأعلى لتكوين حساب مدير النظام.</div>'}
"""
    return _patient_shell(ctx, body)

def patient_login(ctx):
    phone = (ctx.form.get("phone") or "").strip()
    pw = ctx.form.get("password") or ""
    key = _norm_phone(phone)
    acc = db.row(ctx.conn, "SELECT * FROM patient_accounts WHERE phoneKey=?", (key,))
    if not acc or not auth.verify(pw, acc["passwordSalt"], acc["passwordHash"]):
        raise Redirect(go("/", "رقم الموبايل أو كلمة السر غير صحيحة"))
    db.run(ctx.conn, "UPDATE patient_accounts SET lastLoginAt=?, failedAttempts=0 WHERE id=?",
           (int(time.time() * 1000), acc["id"]))
    ctx.login_patient(acc["patientId"])
    raise Redirect("/patient/home")

def patient_register(ctx):
    name = (ctx.form.get("fullName") or "").strip()
    phone = (ctx.form.get("phone") or "").strip()
    pw = ctx.form.get("password") or ""
    pw2 = ctx.form.get("password2") or ""
    if len(name) < 3:
        raise Redirect(go("/?mode=register", "اكتبي الاسم بالكامل"))
    if len(_norm_phone(phone)) < 10:
        raise Redirect(go("/?mode=register", "رقم الموبايل غير صحيح"))
    if len(pw) < 4:
        raise Redirect(go("/?mode=register", "كلمة السر قصيرة"))
    if pw != pw2:
        raise Redirect(go("/?mode=register", "كلمتا السر غير متطابقتين"))
    key = _norm_phone(phone)
    if db.one(ctx.conn, "SELECT count(*) FROM patient_accounts WHERE phoneKey=?", (key,)):
        raise Redirect(go("/", "فيه حساب بالرقم ده، سجلي الدخول"))
    patient = db.row(ctx.conn, "SELECT * FROM patients WHERE phone=?", (phone,)) or \
              db.row(ctx.conn, "SELECT * FROM patients WHERE phone LIKE ?", ("%" + phone[-9:],))
    now = int(time.time() * 1000)
    if not patient:
        pid = db.run(ctx.conn, "INSERT INTO patients(fullName,phone,age,gender,fileNumber,address,emergencyContact,skinType,"
                    "fitzpatrickPhototype,allergies,chronicConditions,currentMedications,previousCosmeticProcedures,notes,createdAt)"
                    " VALUES(?,?,28,'أنثى','','','','مختلطة','','','','','','أُنشئ من تطبيق الحجز',?)", (name, phone, now))
    else:
        pid = patient["id"]
    salt = auth.new_salt()
    db.run(ctx.conn, "INSERT INTO patient_accounts(patientId,phoneKey,passwordHash,passwordSalt,failedAttempts,lockedUntil,isActive,createdAt,lastLoginAt)"
           " VALUES(?,?,?,?,0,0,1,?,?)", (pid, key, auth.hash_password(pw, salt), salt, now, now))
    ctx.login_patient(pid)
    raise Redirect(go("/patient/home", "تم إنشاء الحساب"))

def _norm_phone(p):
    d = "".join(ch for ch in (p or "") if ch.isdigit())
    return d[-10:] if d.startswith("20") and len(d) > 10 else d

def _staff_shell(ctx, body, title="دخول إلى Candles Clinics"):
    return f"""<!doctype html><html dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{ui.esc(title)}</title>
<link rel="icon" href="/static/ic_launcher_logo.png"><style>{ui.CSS}</style></head>
<body><div class="login-wrap">{body}</div></body></html>"""

def staff_login_page(ctx):
    if ctx.user:
        raise Redirect("/dashboard")
    if (db.one(ctx.conn, "SELECT count(*) FROM user_accounts") or 0) == 0:
        raise Redirect("/setup")
    body = f"""
<div class="login-card" style="padding:0;overflow:hidden">
  <img class="login-banner" style="margin:0;border-radius:0" src="/static/login_banner.png" alt="Candles Clinics">
  <div style="padding:20px">
    <h1 style="text-align:center;margin-bottom:4px">دخول إلى Candles Clinics</h1>
    <p class="muted small" style="text-align:center;margin:0 0 16px">فريق العيادة: مدير النظام، الطبيبة، والاستقبال</p>
    {f'<div class="err">{ui.esc(ctx.msg)}</div>' if ctx.msg else ''}
    <form method="post" action="/login">
      <div class="field"><label class="f">اسم المستخدم</label><input type="text" name="username" required autofocus></div>
      <div class="field"><label class="f">كلمة المرور</label><input type="password" name="password" required></div>
      <button class="btn primary" style="width:100%;justify-content:center;padding:12px" type="submit">دخول</button>
    </form>
    <a class="ghostlink" href="/" style="margin-top:14px">رجوع لصفحة المريضات</a>
  </div>
</div>"""
    return _staff_shell(ctx, body)

def staff_login_post(ctx):
    username = (ctx.form.get("username") or "").strip()
    pw = ctx.form.get("password") or ""
    user = db.row(ctx.conn, "SELECT * FROM user_accounts WHERE username=? AND isActive=1", (username,))
    if not user or not auth.verify(pw, user["passwordSalt"], user["passwordHash"]):
        raise Redirect(go("/login", "اسم المستخدم أو كلمة المرور غير صحيحة"))
    ctx.login_staff(user)
    log(ctx, "AUTH", "دخول", user["displayName"], "")
    raise Redirect("/dashboard")

def setup_page(ctx):
    if (db.one(ctx.conn, "SELECT count(*) FROM user_accounts") or 0) > 0:
        raise Redirect("/login")
    body = f"""
<div class="login-card">
  <div style="text-align:center;margin-bottom:10px"><img src="/static/candles_clinic_emblem.png" style="height:78px"></div>
  <h1 style="text-align:center">تهيئة أول حساب</h1>
  <p class="muted small" style="text-align:center;margin:4px 0 16px">هذا الحساب هو مدير النظام، ويمكن تغيير اسمه وكلمة مروره من الإعدادات بعد ذلك.</p>
  {f'<div class="err">{ui.esc(ctx.msg)}</div>' if ctx.msg else ''}
  <form method="post" action="/setup">
    <div class="field"><label class="f">اسم المستخدم</label><input type="text" name="username" value="admin" required></div>
    <div class="field"><label class="f">اسم المدير المعروض</label><input type="text" name="displayName" placeholder="مدير النظام" required></div>
    <div class="field"><label class="f">كلمة المرور الجديدة *</label><input type="password" name="password" required></div>
    <div class="field"><label class="f">تأكيد كلمة المرور *</label><input type="password" name="password2" required></div>
    <button class="btn primary" style="width:100%;justify-content:center;padding:12px" type="submit">حفظ كلمة المرور والدخول</button>
  </form>
</div>"""
    return _staff_shell(ctx, body, "تهيئة أول حساب")

def setup_post(ctx):
    if (db.one(ctx.conn, "SELECT count(*) FROM user_accounts") or 0) > 0:
        raise Redirect("/login")
    username = (ctx.form.get("username") or "admin").strip()
    display = (ctx.form.get("displayName") or "مدير النظام").strip()
    pw = ctx.form.get("password") or ""
    pw2 = ctx.form.get("password2") or ""
    if len(pw) < 4:
        raise Redirect(go("/setup", "كلمة المرور قصيرة"))
    if pw != pw2:
        raise Redirect(go("/setup", "كلمتا المرور غير متطابقتين"))
    salt = auth.new_salt()
    uid = db.run(ctx.conn, "INSERT INTO user_accounts(username,displayName,passwordHash,passwordSalt,roleKey,canManageAppointments,"
                "canManagePatients,canRecordSessions,canManageInventory,canViewFinancials,canManageSettings,pagePermissionsSerialized,isActive,createdAt)"
                " VALUES(?,?,?,?,'ADMIN',1,1,1,1,1,1,'',1,?)",
                (username, display, auth.hash_password(pw, salt), salt, int(time.time() * 1000)))
    user = db.row(ctx.conn, "SELECT * FROM user_accounts WHERE id=?", (uid,))
    ctx.login_staff(user)
    log(ctx, "AUTH", "إنشاء حساب المدير", display, "")
    raise Redirect(go("/dashboard", "تم إنشاء حساب المدير"))

def logout(ctx):
    ctx.logout()
    raise Redirect("/login")
