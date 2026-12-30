"""SQLite layer for the Candles Clinics local program.

The tables and column names are the Android app's own (Room v24), so a .db copied
from the phone opens here unchanged.
"""
import os, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "data", "candles.db")

SCHEMA = [
"""CREATE TABLE IF NOT EXISTS patients(
 id INTEGER PRIMARY KEY AUTOINCREMENT, fullName TEXT NOT NULL, phone TEXT NOT NULL,
 age INTEGER NOT NULL DEFAULT 28, gender TEXT NOT NULL DEFAULT 'أنثى', fileNumber TEXT NOT NULL DEFAULT '',
 address TEXT NOT NULL DEFAULT '', emergencyContact TEXT NOT NULL DEFAULT '',
 skinType TEXT NOT NULL DEFAULT 'مختلطة', fitzpatrickPhototype TEXT NOT NULL DEFAULT '',
 allergies TEXT NOT NULL DEFAULT '', chronicConditions TEXT NOT NULL DEFAULT '',
 currentMedications TEXT NOT NULL DEFAULT '', previousCosmeticProcedures TEXT NOT NULL DEFAULT '',
 weightKg REAL, heightCm REAL, birthDate INTEGER, notes TEXT NOT NULL DEFAULT '',
 createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS doctors(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, specialtyKey TEXT NOT NULL DEFAULT 'DERMATOLOGY',
 phone TEXT NOT NULL DEFAULT '', photoUri TEXT NOT NULL DEFAULT '', commissionPercent REAL NOT NULL DEFAULT 40.0,
 isActive INTEGER NOT NULL DEFAULT 1, workingDaysCsv TEXT NOT NULL DEFAULT '7,1,2,3,4,5',
 workStartHour INTEGER NOT NULL DEFAULT 10, workEndHour INTEGER NOT NULL DEFAULT 21,
 daySchedulesSerialized TEXT NOT NULL DEFAULT '', createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS user_accounts(
 id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE, displayName TEXT NOT NULL,
 passwordHash TEXT NOT NULL, passwordSalt TEXT NOT NULL, roleKey TEXT NOT NULL DEFAULT 'SECRETARY',
 linkedDoctorId INTEGER, canManageAppointments INTEGER NOT NULL DEFAULT 1,
 canManagePatients INTEGER NOT NULL DEFAULT 1, canRecordSessions INTEGER NOT NULL DEFAULT 0,
 canManageInventory INTEGER NOT NULL DEFAULT 0, canViewFinancials INTEGER NOT NULL DEFAULT 0,
 canManageSettings INTEGER NOT NULL DEFAULT 0, pagePermissionsSerialized TEXT NOT NULL DEFAULT '',
 isActive INTEGER NOT NULL DEFAULT 1, createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS inventory_items(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL DEFAULT 'مستهلكات طبية',
 unit TEXT NOT NULL DEFAULT 'وحدة', stockQuantity REAL NOT NULL DEFAULT 0, minStockAlert REAL NOT NULL DEFAULT 5,
 unitCost REAL NOT NULL DEFAULT 0, createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS clinic_services(
 id INTEGER PRIMARY KEY AUTOINCREMENT, specialtyKey TEXT NOT NULL DEFAULT 'DERMATOLOGY', title TEXT NOT NULL,
 defaultPrice REAL NOT NULL DEFAULT 0, defaultConsumablesCost REAL NOT NULL DEFAULT 0,
 consumablesBreakdown TEXT NOT NULL DEFAULT '', durationMinutes INTEGER NOT NULL DEFAULT 30,
 isActive INTEGER NOT NULL DEFAULT 1, createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS clinic_specialties(
 id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, labelAr TEXT NOT NULL,
 defaultDoctorName TEXT NOT NULL DEFAULT '', colorHex INTEGER NOT NULL DEFAULT 0xFF6D2849,
 iconKey TEXT NOT NULL DEFAULT 'SPA', isBuiltIn INTEGER NOT NULL DEFAULT 0,
 isActive INTEGER NOT NULL DEFAULT 1, createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS appointments(
 id INTEGER PRIMARY KEY AUTOINCREMENT, patientId INTEGER NOT NULL, specialtyKey TEXT NOT NULL,
 serviceName TEXT NOT NULL, doctorName TEXT NOT NULL, doctorId INTEGER,
 appointmentDate INTEGER NOT NULL, timeSlot TEXT NOT NULL, statusKey TEXT NOT NULL DEFAULT 'CONFIRMED',
 price REAL NOT NULL DEFAULT 0, paidAmount REAL NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '',
 offerId INTEGER, reminder24hSent INTEGER NOT NULL DEFAULT 0, reminder2hSent INTEGER NOT NULL DEFAULT 0,
 autoRemindersScheduled INTEGER NOT NULL DEFAULT 1, createdAt INTEGER NOT NULL DEFAULT 0,
 FOREIGN KEY(patientId) REFERENCES patients(id) ON DELETE CASCADE)""",
"""CREATE TABLE IF NOT EXISTS session_records(
 id INTEGER PRIMARY KEY AUTOINCREMENT, patientId INTEGER NOT NULL, appointmentId INTEGER, doctorId INTEGER,
 specialtyKey TEXT NOT NULL, procedureTitle TEXT NOT NULL, doctorName TEXT NOT NULL,
 sessionDate INTEGER NOT NULL DEFAULT 0, laserDevice TEXT NOT NULL DEFAULT '', laserArea TEXT NOT NULL DEFAULT '',
 laserFluence TEXT NOT NULL DEFAULT '', laserPulses TEXT NOT NULL DEFAULT '', fillerMaterial TEXT NOT NULL DEFAULT '',
 fillerVolumeMl TEXT NOT NULL DEFAULT '', injectionAreas TEXT NOT NULL DEFAULT '',
 fillerLotNumber TEXT NOT NULL DEFAULT '', diagnosis TEXT NOT NULL DEFAULT '', prescription TEXT NOT NULL DEFAULT '',
 measuredWeightKg REAL, bodyFatPercent REAL, muscleMassKg REAL, dietPlanSummary TEXT NOT NULL DEFAULT '',
 clinicalNotes TEXT NOT NULL DEFAULT '', nextFollowUpDate INTEGER, cost REAL NOT NULL DEFAULT 0,
 paid REAL NOT NULL DEFAULT 0, consumablesCost REAL NOT NULL DEFAULT 0, consumablesSummary TEXT NOT NULL DEFAULT '',
 doctorCommissionPercent REAL NOT NULL DEFAULT 0, doctorShareAmount REAL NOT NULL DEFAULT 0,
 grossCost REAL NOT NULL DEFAULT 0, discountPercent REAL NOT NULL DEFAULT 0, discountAmount REAL NOT NULL DEFAULT 0,
 offerId INTEGER, createdAt INTEGER NOT NULL DEFAULT 0,
 FOREIGN KEY(patientId) REFERENCES patients(id) ON DELETE CASCADE)""",
"""CREATE TABLE IF NOT EXISTS user_activity_logs(
 id INTEGER PRIMARY KEY AUTOINCREMENT, actorUserId INTEGER NOT NULL DEFAULT 0, actorUsername TEXT NOT NULL,
 actorDisplayName TEXT NOT NULL, actorRoleKey TEXT NOT NULL, categoryKey TEXT NOT NULL,
 actionType TEXT NOT NULL, targetTitle TEXT NOT NULL DEFAULT '', details TEXT NOT NULL DEFAULT '',
 timestamp INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS clinic_expenses(
 id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, categoryKey TEXT NOT NULL DEFAULT 'OTHER',
 amount REAL NOT NULL DEFAULT 0, expenseDate INTEGER NOT NULL, recordedByName TEXT NOT NULL DEFAULT '',
 notes TEXT NOT NULL DEFAULT '', createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS quick_prescriptions(
 id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, sortOrder INTEGER NOT NULL DEFAULT 0,
 createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS occasions(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, copyLine TEXT NOT NULL DEFAULT '', themeKey TEXT,
 bannerImage BLOB, pageBackgroundImage BLOB, fromDay INTEGER NOT NULL DEFAULT 0, toDay INTEGER NOT NULL DEFAULT 0,
 hijriMonth INTEGER, hijriFromDay INTEGER, hijriToDay INTEGER, isActive INTEGER NOT NULL DEFAULT 0,
 isBuiltIn INTEGER NOT NULL DEFAULT 0, sortOrder INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS birthday_banners(month INTEGER PRIMARY KEY, overrideImage BLOB, updatedAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS custom_banner(id INTEGER PRIMARY KEY, image BLOB, isEnabled INTEGER NOT NULL DEFAULT 0, updatedAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS offers(
 id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, rangeStart INTEGER NOT NULL, rangeEnd INTEGER NOT NULL,
 isVisible INTEGER NOT NULL DEFAULT 1, details TEXT NOT NULL DEFAULT '', appliesToAll INTEGER NOT NULL DEFAULT 1,
 scopeNote TEXT NOT NULL DEFAULT '', sortOrder INTEGER NOT NULL DEFAULT 0, patientId INTEGER,
 ageMin INTEGER, ageMax INTEGER, birthMonth INTEGER, themeKey TEXT, bannerImage BLOB, createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS offer_services(offerId INTEGER NOT NULL, serviceName TEXT NOT NULL, PRIMARY KEY(offerId, serviceName))""",
"""CREATE TABLE IF NOT EXISTS patient_accounts(
 id INTEGER PRIMARY KEY AUTOINCREMENT, patientId INTEGER NOT NULL UNIQUE, phoneKey TEXT NOT NULL UNIQUE,
 passwordHash TEXT NOT NULL, passwordSalt TEXT NOT NULL, failedAttempts INTEGER NOT NULL DEFAULT 0,
 lockedUntil INTEGER NOT NULL DEFAULT 0, isActive INTEGER NOT NULL DEFAULT 1, createdAt INTEGER NOT NULL DEFAULT 0,
 lastLoginAt INTEGER NOT NULL DEFAULT 0, FOREIGN KEY(patientId) REFERENCES patients(id) ON DELETE CASCADE)""",
"""CREATE TABLE IF NOT EXISTS session_ratings(
 id INTEGER PRIMARY KEY AUTOINCREMENT, appointmentId INTEGER NOT NULL UNIQUE, patientId INTEGER NOT NULL,
 stars INTEGER NOT NULL, comment TEXT NOT NULL DEFAULT '', createdAt INTEGER NOT NULL DEFAULT 0,
 updatedAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS theme_dated_banners(
 id INTEGER PRIMARY KEY AUTOINCREMENT, themeKey TEXT NOT NULL, startDay INTEGER NOT NULL, endDay INTEGER NOT NULL,
 calendarKey TEXT NOT NULL DEFAULT 'gregorian', image BLOB NOT NULL, createdAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS theme_settings(
 id INTEGER PRIMARY KEY, activeThemeKey TEXT NOT NULL DEFAULT '', bannerImage BLOB,
 bannerWidth INTEGER NOT NULL DEFAULT 0, bannerHeight INTEGER NOT NULL DEFAULT 0, bannerUpdatedAt INTEGER NOT NULL DEFAULT 0)""",
"""CREATE TABLE IF NOT EXISTS theme_variants(
 id INTEGER PRIMARY KEY AUTOINCREMENT, variantKey TEXT NOT NULL, label TEXT NOT NULL, baseKey TEXT NOT NULL,
 heroStart INTEGER NOT NULL, heroMid INTEGER NOT NULL, heroEnd INTEGER NOT NULL, accent INTEGER NOT NULL,
 accentSoft INTEGER NOT NULL, onAccentSoft INTEGER NOT NULL, gold INTEGER NOT NULL, onHero INTEGER NOT NULL,
 ambientStart INTEGER NOT NULL, ambientEnd INTEGER NOT NULL, createdAt INTEGER NOT NULL, updatedAt INTEGER NOT NULL)""",
"""CREATE TABLE IF NOT EXISTS doctor_services(doctorId INTEGER NOT NULL, serviceId INTEGER NOT NULL, PRIMARY KEY(doctorId, serviceId))""",
"""CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')""",
]

INDEXES = [
 "CREATE INDEX IF NOT EXISTS idx_appt_patient ON appointments(patientId)",
 "CREATE INDEX IF NOT EXISTS idx_appt_date ON appointments(appointmentDate)",
 "CREATE INDEX IF NOT EXISTS idx_appt_doctor ON appointments(doctorId)",
 "CREATE INDEX IF NOT EXISTS idx_sess_patient ON session_records(patientId)",
 "CREATE INDEX IF NOT EXISTS idx_sess_date ON session_records(sessionDate)",
 "CREATE INDEX IF NOT EXISTS idx_logs_ts ON user_activity_logs(timestamp)",
 "CREATE INDEX IF NOT EXISTS idx_logs_actor ON user_activity_logs(actorUsername)",
 "CREATE INDEX IF NOT EXISTS idx_logs_cat ON user_activity_logs(categoryKey)",
 "CREATE INDEX IF NOT EXISTS idx_exp_date ON clinic_expenses(expenseDate)",
 "CREATE INDEX IF NOT EXISTS idx_occ_active ON occasions(isActive, fromDay, toDay)",
 "CREATE INDEX IF NOT EXISTS idx_rating_patient ON session_ratings(patientId)",
 "CREATE INDEX IF NOT EXISTS idx_ds_service ON doctor_services(serviceId)",
]

# the phone app makes these unique; created separately so an old file with duplicates
# never stops the program from opening
UNIQUE_INDEXES = [
 "CREATE UNIQUE INDEX IF NOT EXISTS idx_user_username ON user_accounts(username)",
 "CREATE UNIQUE INDEX IF NOT EXISTS idx_spec_key ON clinic_specialties(key)",
 "CREATE UNIQUE INDEX IF NOT EXISTS idx_pacct_patient ON patient_accounts(patientId)",
 "CREATE UNIQUE INDEX IF NOT EXISTS idx_pacct_phone ON patient_accounts(phoneKey)",
 "CREATE UNIQUE INDEX IF NOT EXISTS idx_rating_appt ON session_ratings(appointmentId)",
 "CREATE UNIQUE INDEX IF NOT EXISTS idx_tdb_key ON theme_dated_banners(themeKey, startDay, endDay)",
 "CREATE UNIQUE INDEX IF NOT EXISTS index_theme_variants_variantKey ON theme_variants(variantKey)",
]

def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init():
    fresh = not os.path.exists(DB_PATH)
    conn = connect()
    for stmt in SCHEMA + INDEXES:
        conn.execute(stmt)
    for stmt in UNIQUE_INDEXES:
        try:
            conn.execute(stmt)
        except sqlite3.IntegrityError:
            pass  # an older file has duplicates; keep working, report nothing
    conn.commit()
    if fresh:
        import seed
        seed.fill(conn)
        conn.commit()
    conn.close()
    return fresh

def rows(conn, sql, args=()):
    return [dict(r) for r in conn.execute(sql, args).fetchall()]

def row(conn, sql, args=()):
    r = conn.execute(sql, args).fetchone()
    return dict(r) if r else None

def one(conn, sql, args=()):
    r = conn.execute(sql, args).fetchone()
    return r[0] if r else None

def run(conn, sql, args=()):
    cur = conn.execute(sql, args)
    conn.commit()
    return cur.lastrowid

def setting(conn, key, default=""):
    v = one(conn, "SELECT value FROM app_settings WHERE key=?", (key,))
    return default if v is None else v

def set_setting(conn, key, value):
    run(conn, "INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
