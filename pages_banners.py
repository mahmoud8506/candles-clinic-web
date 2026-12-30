# -*- coding: utf-8 -*-
"""Theme banners, occasion banners, offer pictures and the doctor's photo."""
import datetime, mimetypes, os, time
import db, ui
from common import need_admin, log, go, Redirect, save_upload

def register(route):
    route("/settings/themes/theme", ("POST",))(theme_save)
    route("/settings/themes/banner", ("POST",))(theme_banner)
    route("/settings/themes/occasion", ("POST",))(occasion_save)
    route("/settings/themes/occasion/toggle", ("POST",))(occasion_toggle)
    route("/settings/themes/custom", ("POST",))(custom_banner)
    route("/settings/doctors/photo", ("POST",))(doctor_photo)
    route("/banner/theme")(banner_theme)
    route(r"/banner/occasion/(?P<oid>\d+)")(banner_occasion)
    route("/banner/custom")(banner_custom)
    route(r"/banner/offer/(?P<oid>\d+)")(banner_offer)

def _blob(data, name="image/png"):
    return ("blob", data, mimetypes.guess_type(name or "")[0] or "image/png")

def _stored_bytes(path):
    with open(os.path.join(os.path.dirname(db.DB_PATH), "media", os.path.basename(path)), "rb") as fh:
        return fh.read()

def banner_theme(ctx):
    row = db.row(ctx.conn, "SELECT bannerImage FROM theme_settings WHERE id=1")
    if not row or not row["bannerImage"]:
        raise Redirect("/static/img_beauty_hero_bg.jpg")
    return _blob(row["bannerImage"])

def banner_custom(ctx):
    row = db.row(ctx.conn, "SELECT image FROM custom_banner WHERE id=1")
    if not row or not row["image"]:
        raise Redirect("/static/img_beauty_hero_bg.jpg")
    return _blob(row["image"])

def banner_occasion(ctx, oid):
    row = db.row(ctx.conn, "SELECT bannerImage FROM occasions WHERE id=?", (int(oid),))
    if not row or not row["bannerImage"]:
        raise Redirect("/static/img_beauty_hero_bg.jpg")
    return _blob(row["bannerImage"])

def banner_offer(ctx, oid):
    row = db.row(ctx.conn, "SELECT bannerImage FROM offers WHERE id=?", (int(oid),))
    if not row or not row["bannerImage"]:
        raise Redirect("/static/img_beauty_hero_bg.jpg")
    return _blob(row["bannerImage"])

def theme_save(ctx):
    need_admin(ctx)
    key = (ctx.form.get("activeThemeKey") or "").strip()
    db.run(ctx.conn, "UPDATE theme_settings SET activeThemeKey=? WHERE id=1", (key,))
    log(ctx, "SETTINGS", "تغيير الثيم", key, "")
    raise Redirect(go("/settings/themes", "تم حفظ الثيم"))

def theme_banner(ctx):
    need_admin(ctx)
    path = save_upload(ctx, "banner", "theme")
    if path:
        db.run(ctx.conn, "UPDATE theme_settings SET bannerImage=?, bannerUpdatedAt=? WHERE id=1",
               (_stored_bytes(path), int(time.time() * 1000)))
        log(ctx, "SETTINGS", "بانر الثيم", "", "")
        raise Redirect(go("/settings/themes", "تم حفظ البانر"))
    raise Redirect(go("/settings/themes", "اختر صورة أولاً"))

def custom_banner(ctx):
    need_admin(ctx)
    enabled = 1 if ctx.form.get("isEnabled") else 0
    path = save_upload(ctx, "image", "custom")
    now = int(time.time() * 1000)
    if path:
        db.run(ctx.conn, "INSERT INTO custom_banner(id,image,isEnabled,updatedAt) VALUES(1,?,?,?) "
               "ON CONFLICT(id) DO UPDATE SET image=excluded.image, isEnabled=excluded.isEnabled, updatedAt=excluded.updatedAt",
               (_stored_bytes(path), enabled, now))
    else:
        db.run(ctx.conn, "INSERT INTO custom_banner(id,image,isEnabled,updatedAt) VALUES(1,NULL,?,?) "
               "ON CONFLICT(id) DO UPDATE SET isEnabled=excluded.isEnabled, updatedAt=excluded.updatedAt",
               (enabled, now))
    log(ctx, "SETTINGS", "البانر المخصص", "مفعّل" if enabled else "موقوف", "")
    raise Redirect(go("/settings/themes", "تم حفظ البانر المخصص"))

def occasion_save(ctx):
    need_admin(ctx)
    f = ctx.form
    path = save_upload(ctx, "banner", "occasion")
    data = _stored_bytes(path) if path else None
    def mmdd(key):
        v = f.get(key) or ""
        if not v:
            return 0
        try:
            d = datetime.date.fromisoformat(v)
            return d.month * 100 + d.day
        except ValueError:
            return 0
    oid = int(f.get("id") or 0)
    if oid:
        db.run(ctx.conn, "UPDATE occasions SET name=?, copyLine=?, themeKey=?, bannerImage=COALESCE(?, bannerImage), "
               "fromDay=?, toDay=?, isActive=? WHERE id=?",
               (f.get("name", "").strip(), f.get("copyLine", ""), f.get("themeKey") or None, data,
                mmdd("fromDate"), mmdd("toDate"), 1 if f.get("isActive") else 0, oid))
    else:
        db.run(ctx.conn, "INSERT INTO occasions(name,copyLine,themeKey,bannerImage,pageBackgroundImage,fromDay,toDay,"
               "hijriMonth,hijriFromDay,hijriToDay,isActive,isBuiltIn,sortOrder) VALUES(?,?,?,?,NULL,?,?,NULL,NULL,NULL,?,0,0)",
               (f.get("name", "").strip(), f.get("copyLine", ""), f.get("themeKey") or None, data,
                mmdd("fromDate"), mmdd("toDate"), 1 if f.get("isActive") else 0))
    log(ctx, "SETTINGS", "حفظ مناسبة", f.get("name", ""), "")
    raise Redirect(go("/settings/themes", "تم حفظ المناسبة"))

def occasion_toggle(ctx):
    need_admin(ctx)
    oid = int(ctx.form.get("id") or 0)
    db.run(ctx.conn, "UPDATE occasions SET isActive = 1 - isActive WHERE id=?", (oid,))
    raise Redirect(go("/settings/themes", "تم تحديث المناسبة"))

def doctor_photo(ctx):
    need_admin(ctx)
    did = int(ctx.form.get("id") or 0)
    path = save_upload(ctx, "photo", "doctor")
    if path:
        db.run(ctx.conn, "UPDATE doctors SET photoUri=? WHERE id=?", (path, did))
        log(ctx, "SETTINGS", "صورة الطبيبة", "#%d" % did, "")
        raise Redirect(go("/doctor/%d" % did, "تم حفظ الصورة"))
    raise Redirect(go("/doctor/%d" % did, "اختر صورة أولاً"))
