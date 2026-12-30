"""First-run content: the clinic's sections, its service list, the stock list and a
small set of test records so the program opens with something to look at."""
import os, time, datetime

def ms(d):
    return int(datetime.datetime(d.year, d.month, d.day, 12, 0).timestamp() * 1000)

def day(offset=0):
    d = datetime.date.today() + datetime.timedelta(days=offset)
    return ms(d)

SPECIALTIES = [
    ("DERMATOLOGY", "جلدية", "د. سارة المنصور", 0xFF8B3E6E, "SPA"),
    ("LASER", "ليزر", "د. ريم الحسن", 0xFFC26480, "BOLT"),
    ("FILLER", "فيلر وتجميل", "د. سارة المنصور", 0xFFC88C5E, "FACE"),
    ("NUTRITION", "تغذية علاجية", "أ. كريم العلي", 0xFF6B2145, "ECO"),
]

SERVICES = {
    "DERMATOLOGY": [("كشف جلدية عام", 350, 20), ("علاج حب الشباب وآثاره", 600, 45), ("تقشير كيميائي / بارد", 900, 45),
                    ("جلسة ميزوثيرابي للشعر", 750, 40), ("فحص تصبغات وبشرة", 400, 30)],
    "LASER": [("ليزر إزالة شعر - جسم كامل", 1200, 60), ("ليزر إزالة شعر - مناطق محددة", 500, 30),
              ("ليزر فراكشنال للندبات", 1500, 45), ("ليزر كربوني للنضارة", 900, 40), ("إزالة تاتو وتصبغات", 1100, 40)],
    "FILLER": [("فيلر شفايف 1 مل", 3200, 45), ("فيلر خدود وكنتور الوجه", 3800, 45), ("فيلر تحت العين (تير تروف)", 2900, 30),
               ("حقن بوتوكس تعبيري", 2500, 30), ("إبر نضارة وبروفايلو", 2200, 40)],
    "NUTRITION": [("كشف تغذية أولي + InBody", 400, 40), ("متابعة أسبوعية لخسارة الوزن", 200, 20),
                  ("برنامج تغذية علاجية", 800, 45), ("تغذية رياضيين وبناء عضل", 700, 45), ("خطة تثبيت الوزن", 500, 30)],
}

INVENTORY = [
    ("قفازات لاتكس - علبة", "مستهلكات طبية", "علبة", 24, 6, 85),
    ("سرنجة 3 مل", "مستهلكات طبية", "قطعة", 180, 40, 3.5),
    ("فيلر هيالورونيك 1 مل", "مستحضرات", "أمبولة", 12, 4, 1400),
    ("بوتوكس 100 وحدة", "مستحضرات", "فيال", 5, 2, 4200),
    ("مخدر سطحي كريم", "مستهلكات طبية", "أنبوبة", 9, 3, 260),
    ("شاش طبي", "مستهلكات طبية", "لفة", 30, 10, 22),
    ("كحول 70%", "تعقيم", "زجاجة", 15, 5, 45),
    ("قناع وجه ورق", "مستحضرات", "قطعة", 60, 20, 8),
]

PRESCRIPTIONS = [
    "غسول لطيف مرتين يومياً", "واقي شمس SPF 50 صباحاً", "مرطب خالٍ من العطور مساءً",
    "مضاد حيوي موضعي 5 أيام", "فيتامين C سيروم صباحاً",
]

DEMO_PATIENTS = [
    ("نورهان سامي عبد الرحمن", "01000000101", 31, "ليزر", 170, 65),
    ("مي أحمد فتحي", "01000000102", 27, "جلدية", 162, 58),
    ("هبة مصطفى كامل", "01000000103", 38, "فيلر وتجميل", 165, 70),
    ("سلمى عادل رمضان", "01000000104", 24, "تغذية علاجية", 168, 82),
    ("أميرة حسام الدين", "01000000105", 34, "ليزر", 158, 60),
    ("دعاء إبراهيم السيد", "01000000106", 41, "جلدية", 172, 74),
]

def fill(conn):
    now = int(time.time() * 1000)
    c = conn
    for key, label, doc, color, icon in SPECIALTIES:
        c.execute("INSERT OR IGNORE INTO clinic_specialties(key,labelAr,defaultDoctorName,colorHex,iconKey,isBuiltIn,isActive,createdAt) VALUES(?,?,?,?,?,1,1,?)",
                  (key, label, doc, color, icon, now))
    for key, items in SERVICES.items():
        for title, price, mins in items:
            c.execute("INSERT INTO clinic_services(specialtyKey,title,defaultPrice,defaultConsumablesCost,consumablesBreakdown,durationMinutes,isActive,createdAt) VALUES(?,?,?,?,?,?,1,?)",
                      (key, title, price, 0, "", mins, now))
    for name, cat, unit, qty, minq, cost in INVENTORY:
        c.execute("INSERT INTO inventory_items(name,category,unit,stockQuantity,minStockAlert,unitCost,createdAt) VALUES(?,?,?,?,?,?,?)",
                  (name, cat, unit, qty, minq, cost, now))
    for i, text in enumerate(PRESCRIPTIONS):
        c.execute("INSERT INTO quick_prescriptions(text,sortOrder,createdAt) VALUES(?,?,?)", (text, i, now))

    doctors = [("د. سارة المنصور", "DERMATOLOGY", "01000000001", 40.0),
               ("د. ريم الحسن", "LASER", "01000000002", 45.0),
               ("أ. كريم العلي", "NUTRITION", "01000000003", 35.0)]
    doc_ids = []
    for name, spec, phone, pct in doctors:
        doc_ids.append(c.execute("INSERT INTO doctors(name,specialtyKey,phone,photoUri,commissionPercent,isActive,workingDaysCsv,workStartHour,workEndHour,daySchedulesSerialized,createdAt) VALUES(?,?,?,'',?,1,'7,1,2,3,4,5',10,21,'',?)",
                                 (name, spec, phone, pct, now)).lastrowid)
    for did in doc_ids:
        for sid in [r[0] for r in c.execute("SELECT id FROM clinic_services").fetchall()]:
            c.execute("INSERT OR IGNORE INTO doctor_services(doctorId,serviceId) VALUES(?,?)", (did, sid))

    c.execute("INSERT OR IGNORE INTO theme_settings(id,activeThemeKey,bannerWidth,bannerHeight,bannerUpdatedAt) VALUES(1,'',0,0,0)")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('clinic_name','Candles Clinics')")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('clinic_whatsapp','201000000000')")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('clinic_phone','01000000000')")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('clinic_address','المنصورة - شارع الجيش')")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('slot_minutes','30')")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('open_hour','10')")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('close_hour','21')")
    c.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('demo_data','1')")

    if os.environ.get("CANDLES_DEMO", "1").strip() == "0":
        c.execute("UPDATE app_settings SET value='0' WHERE key='demo_data'")
        return

    svc_rows = [(r[1], r[2]) for r in c.execute("SELECT id,title,defaultPrice FROM clinic_services ORDER BY id").fetchall()]
    pids = []
    for i, (name, phone, age, spec_label, h, w) in enumerate(DEMO_PATIENTS):
        pids.append(c.execute("INSERT INTO patients(fullName,phone,age,gender,fileNumber,address,emergencyContact,skinType,fitzpatrickPhototype,allergies,chronicConditions,currentMedications,previousCosmeticProcedures,weightKg,heightCm,birthDate,notes,createdAt) VALUES(?,?,?,'أنثى',?,'','','مختلطة','III','','','','',?,?,?,'',?)",
                              (name, phone, age, "C-%04d" % (101 + i), w, h, day(-age * 365), now)).lastrowid)

    doc_of = {"ليزر": "د. ريم الحسن", "جلدية": "د. سارة المنصور", "فيلر وتجميل": "د. سارة المنصور", "تغذية علاجية": "أ. كريم العلي"}
    docid_of = {"ليزر": doc_ids[1], "جلدية": doc_ids[0], "فيلر وتجميل": doc_ids[0], "تغذية علاجية": doc_ids[2]}
    key_of = {"ليزر": "LASER", "جلدية": "DERMATOLOGY", "فيلر وتجميل": "FILLER", "تغذية علاجية": "NUTRITION"}
    slots = ["10:00 ص", "11:00 ص", "12:00 م", "01:00 م", "02:00 م", "03:00 م", "04:00 م", "05:00 م"]
    plan = [(0, 0, "CONFIRMED", "10:00 ص"), (0, 1, "WAITING", "11:00 ص"), (0, 2, "COMPLETED", "12:00 م"),
            (0, 3, "CONFIRMED", "02:00 م"), (1, 4, "COMPLETED", "10:00 ص"), (1, 5, "COMPLETED", "01:00 م"),
            (-1, 0, "COMPLETED", "11:00 ص"), (-1, 2, "COMPLETED", "04:00 م"), (1, 1, "CONFIRMED", "12:00 م"),
            (2, 3, "CONFIRMED", "03:00 م"), (3, 4, "CONFIRMED", "05:00 م")]
    for offset, pi, status, slot in plan:
        name, phone, age, spec_label, h, w = DEMO_PATIENTS[pi]
        title, price = svc_rows[pi % len(svc_rows)]
        c.execute("INSERT INTO appointments(patientId,specialtyKey,serviceName,doctorName,doctorId,appointmentDate,timeSlot,statusKey,price,paidAmount,notes,offerId,reminder24hSent,reminder2hSent,autoRemindersScheduled,createdAt) VALUES(?,?,?,?,?,?,?,?,?,?,'',NULL,0,0,1,?)",
                  (pids[pi], key_of[spec_label], title, doc_of[spec_label], docid_of[spec_label], day(offset), slot,
                   status, price, price if status == "COMPLETED" else 0, now))
    for offset, pi in [(-1, 0), (-1, 2), (-2, 1), (-3, 3), (-4, 4)]:
        name, phone, age, spec_label, h, w = DEMO_PATIENTS[pi]
        title, price = svc_rows[pi % len(svc_rows)]
        c.execute(
            "INSERT INTO session_records(patientId,appointmentId,doctorId,specialtyKey,procedureTitle,doctorName,"
            "sessionDate,measuredWeightKg,nextFollowUpDate,cost,paid,consumablesCost,consumablesSummary,"
            "doctorCommissionPercent,doctorShareAmount,grossCost,createdAt) VALUES(?,NULL,?,?,?,?,?,?,?,?,?,?,'',?,?,?,?)",
            (pids[pi], docid_of[spec_label], key_of[spec_label], title, doc_of[spec_label], day(offset),
             w, day(offset + 30), price, price, 0, 40, price * 0.4, price, now))
    # one booking that came from the client side, waiting for the secretary
    name, phone, age, spec_label, h, w = DEMO_PATIENTS[5]
    c.execute("INSERT INTO patients(fullName,phone,age,gender,fileNumber,address,emergencyContact,skinType,fitzpatrickPhototype,allergies,chronicConditions,currentMedications,previousCosmeticProcedures,weightKg,heightCm,birthDate,notes,createdAt) VALUES(?,?,?,'أنثى','','','','مختلطة','','','','','',NULL,NULL,NULL,'أُنشئ من تطبيق الحجز',?)",
              ("رنا محمود الشرقاوي", "01000000107", 29, now))
    new_pid = c.execute("SELECT id FROM patients ORDER BY id DESC LIMIT 1").fetchone()[0]
    c.execute("INSERT INTO appointments(patientId,specialtyKey,serviceName,doctorName,doctorId,appointmentDate,timeSlot,statusKey,price,paidAmount,notes,offerId,reminder24hSent,reminder2hSent,autoRemindersScheduled,createdAt) VALUES(?,?,?,?,?,?,?,'WAITING',0,0,'طلب حجز من التطبيق',NULL,0,0,1,?)",
              (new_pid, "LASER", "ليزر إزالة شعر - جسم كامل", "د. ريم الحسن", doc_ids[1], day(1), "06:00 م", now))
