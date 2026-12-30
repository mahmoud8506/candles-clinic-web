"""Passwords, sessions and role rules - the same PBKDF2 scheme the app uses."""
import hashlib, hmac, os, base64, secrets, time

ITERATIONS = 120_000

def new_salt():
    return base64.b64encode(secrets.token_bytes(16)).decode()

def hash_password(password, salt):
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.b64decode(salt), ITERATIONS)
    return base64.b64encode(dk).decode()

def verify(password, salt, expected):
    return hmac.compare_digest(hash_password(password, salt), expected)

# ---- role rules (the app's own: admin / doctor / secretary) ----
ROLES = {
    "ADMIN": "مدير النظام",
    "DOCTOR": "طبيب",
    "SECRETARY": "الاستقبال والسكرتارية",
}

PERMISSION_PAGES = [
    ("APPOINTMENTS", "المواعيد والتقويم", "جدول المواعيد، الحجز، التعديل، والتنبيهات"),
    ("PATIENTS", "ملفات المرضى", "قائمة المرضى، الملف الطبي، والتاريخ العلاجي"),
    ("PATIENT_FILE", "صفحة المريضة", "فتح ملف المريضة وتبويباته: الجلسات، التدوين، المواعيد، والملف الطبي"),
    ("SESSIONS", "الجلسات العلاجية", "سجل الجلسات، تسجيل جلسة جديدة، وتعديلها"),
    ("DOCTOR_CHARTING", "تدوين الطبيب والوصفات", "فتح تبويب التدوين في ملف المريضة، تسجيل جلسة، وكتابة وصفة طبية"),
    ("INVENTORY", "المخزون والمستهلكات", "أصناف المخزون، الأرصدة، وتنبيهات النقص"),
    ("FINANCIAL_REPORTS", "التقارير المالية والأرباح", "أرباح العيادة، تقرير نهاية اليوم، والإيرادات"),
    ("SERVICES_DEPARTMENTS", "الخدمات والأقسام", "تخصيص خدمات التجميل والأسعار والأقسام"),
    ("DOCTORS", "الأطباء والعمولات", "الأطباء، جداول الدوام، النسب، وكشف المستحقات"),
    ("DOCTOR_PAGE", "صفحة الطبيب", "فتح صفحة الطبيب، إضافة طبيب جديد، وتعديل بياناته وجدوله"),
    ("ROLES", "الأدوار والصلاحيات", "حسابات المستخدمين ومصفوفة الصلاحيات"),
    ("ACTIVITY_LOG", "سجل النشاط", "متابعة كل عمليات الإضافة والتعديل والحذف"),
    ("BACKUP", "النسخ الاحتياطي", "أخذ نسخة احتياطية واستعادتها"),
]

def parse_permissions(serialized):
    """pagePermissionsSerialized looks like 'APPOINTMENTS:1|PATIENTS:1|...' - absent means allowed."""
    out = {}
    for part in (serialized or "").split("|"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip() == "1"
    return out

def serialize_permissions(d):
    return "|".join(f"{k}:{'1' if v else '0'}" for k, v in d.items())

# What each role may open when the account has no explicit line for that page.
# The secretary only handles appointments, patient files and reception; the doctor
# only charts. Money, stock, services, doctors and settings belong to the admin.
DEFAULTS = {
    "DOCTOR": {"APPOINTMENTS": True, "PATIENTS": False, "PATIENT_FILE": True, "SESSIONS": True,
               "DOCTOR_CHARTING": True, "INVENTORY": False, "FINANCIAL_REPORTS": False,
               "SERVICES_DEPARTMENTS": False, "DOCTORS": False, "DOCTOR_PAGE": False,
               "ROLES": False, "ACTIVITY_LOG": False, "BACKUP": False},
    "SECRETARY": {"APPOINTMENTS": True, "PATIENTS": True, "PATIENT_FILE": True, "SESSIONS": False,
                  "DOCTOR_CHARTING": False, "INVENTORY": False, "FINANCIAL_REPORTS": False,
                  "SERVICES_DEPARTMENTS": False, "DOCTORS": False, "DOCTOR_PAGE": False,
                  "ROLES": False, "ACTIVITY_LOG": False, "BACKUP": False},
}

def can(user, page):
    if not user:
        return False
    if user["roleKey"] == "ADMIN":
        return True
    perms = parse_permissions(user.get("pagePermissionsSerialized"))
    if page in perms:
        return perms[page]
    return DEFAULTS.get(user["roleKey"], {}).get(page, False)

def can_see_money(user):
    if not user:
        return False
    return user["roleKey"] == "ADMIN" or can(user, "FINANCIAL_REPORTS")

class Sessions:
    """Cookie -> signed-in identity. Lives in memory: closing the program signs everyone out."""
    def __init__(self):
        self.data = {}

    def create(self, kind, payload, ttl=60 * 60 * 12):
        sid = secrets.token_urlsafe(24)
        self.data[sid] = {"kind": kind, "payload": payload, "expires": time.time() + ttl}
        return sid

    def get(self, sid):
        rec = self.data.get(sid)
        if not rec:
            return None
        if rec["expires"] < time.time():
            self.data.pop(sid, None)
            return None
        return rec

    def drop(self, sid):
        self.data.pop(sid, None)
