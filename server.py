# -*- coding: utf-8 -*-
"""Candles Clinics - the local program. Runs on this computer only (127.0.0.1)."""
import http.server, socketserver, urllib.parse, os, re, mimetypes, sys, webbrowser, threading

import db, ui, auth
from common import Redirect
import pages_auth, pages_staff, pages_patient, pages_settings, pages_reports, pages_banners, pages_edits

PORT = int(os.environ.get("PORT", "8771"))
# Local run: only this computer (127.0.0.1). On a host, set HOST=0.0.0.0.
HOST = os.environ.get("HOST", "127.0.0.1")
HERE = os.path.dirname(os.path.abspath(__file__))
SESSIONS = auth.Sessions()

class Ctx:
    def __init__(self, handler):
        self.h = handler
        self.conn = db.connect()
        self.query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(handler.path).query, keep_blank_values=True))
        self.form = {}
        self.cookies = []
        self.files = {}
        self.sid = self._cookie("candles_sid")
        self.session = SESSIONS.get(self.sid) if self.sid else None
        self.user = None
        self.patient = None
        if self.session and self.session["kind"] == "staff":
            self.user = db.row(self.conn, "SELECT * FROM user_accounts WHERE id=? AND isActive=1",
                               (self.session["payload"]["id"],))
        if self.session and self.session["kind"] == "patient":
            self.patient = db.row(self.conn,
                "SELECT p.* FROM patient_accounts a JOIN patients p ON p.id=a.patientId WHERE a.patientId=? AND a.isActive=1",
                (self.session["payload"]["patientId"],))
        self.msg = self.query.get("msg", "")

    def _cookie(self, name):
        for part in (self.h.headers.get("Cookie") or "").split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                if k.strip() == name:
                    return v.strip()
        return None

    def close(self):
        try:
            self.conn.close()
        except Exception:
            pass

    def _emit(self, code, ctype, data, extra=None):
        self.h.send_response(code)
        self.h.send_header("Content-Type", ctype)
        self.h.send_header("Content-Length", str(len(data)))
        self.h.send_header("Cache-Control", "no-store")
        for c in self.cookies:
            self.h.send_header("Set-Cookie", c)
        for k, v in (extra or {}).items():
            self.h.send_header(k, v)
        self.h.end_headers()
        if data:
            self.h.wfile.write(data)

    def html(self, body, code=200):
        self._emit(code, "text/html; charset=utf-8", body.encode("utf-8"))

    def redirect(self, url):
        self._emit(303, "text/html; charset=utf-8", b"", {"Location": url})

    def file(self, path, ctype=None):
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            return self._emit(404, "text/plain", b"not found")
        self._emit(200, ctype or mimetypes.guess_type(path)[0] or "application/octet-stream", data)

    def set_cookie(self, name, value, max_age=None):
        c = f"{name}={value}; Path=/; HttpOnly; SameSite=Lax"
        if max_age:
            c += f"; Max-Age={max_age}"
        self.cookies.append(c)

    def login_staff(self, user_row):
        sid = SESSIONS.create("staff", {"id": user_row["id"]})
        self.set_cookie("candles_sid", sid)

    def login_patient(self, patient_id):
        sid = SESSIONS.create("patient", {"patientId": patient_id})
        self.set_cookie("candles_sid", sid)

    def logout(self):
        if self.sid:
            SESSIONS.drop(self.sid)
        self.cookies.append("candles_sid=; Path=/; Max-Age=0")

ROUTES = []
def route(pattern, methods=("GET",)):
    rx = re.compile("^" + pattern + "$")
    def deco(fn):
        ROUTES.append((rx, methods, fn))
        return fn
    return deco

def load_routes():
    for mod in (pages_auth, pages_staff, pages_patient, pages_settings, pages_reports, pages_banners, pages_edits):
        mod.register(route)

class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "CandlesClinics/1.0"

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def _static(self, path):
        safe = os.path.normpath(path.lstrip("/"))
        full = os.path.join(HERE, safe)
        roots = (os.path.join(HERE, "static"), os.path.join(HERE, "data", "media"))
        allowed = any(full.startswith(r + os.sep) for r in roots)
        if not os.path.isfile(full) and safe.startswith("static" + os.sep):
            # a copy that keeps the images next to the program instead of in static/
            alt = os.path.join(HERE, os.path.basename(safe))
            if os.path.isfile(alt):
                full, allowed = alt, True
        if allowed and os.path.isfile(full):
            try:
                with open(full, "rb") as f:
                    data = f.read()
            except OSError:
                self.send_response(404); self.end_headers(); return
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(full)[0] or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=600")
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_response(404); self.end_headers()

    def _handle(self, method):
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        if path.startswith("/static/"):
            return self._static(path)
        if path.startswith("/media/"):
            return self._static(path.replace("/media/", "/data/media/", 1))
        ctx = Ctx(self)
        try:
            if method == "POST":
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                ctype = self.headers.get("Content-Type") or ""
                if ctype.startswith("multipart/form-data"):
                    ctx.form, ctx.files = _parse_multipart(raw, ctype)
                else:
                    ctx.form = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode("utf-8"), keep_blank_values=True).items()}
            for rx, methods, fn in ROUTES:
                m = rx.match(path)
                if m and method in methods:
                    res = fn(ctx, **m.groupdict())
                    if isinstance(res, tuple) and res and res[0] == "file":
                        return ctx.file(res[1], res[2] if len(res) > 2 else None)
                    if isinstance(res, tuple) and res and res[0] == "blob":
                        extra = {"Content-Disposition": 'attachment; filename="%s"' % res[3]} if len(res) > 3 else None
                        return ctx._emit(200, res[2] if len(res) > 2 else "image/png", res[1], extra)
                    return ctx.html(res)
            ctx.html(ui.layout("غير موجود", '<div class="card"><p class="muted">الصفحة غير موجودة.</p></div>', ctx.user), 404)
        except Redirect as r:
            ctx.redirect(str(r))
        except Exception as e:
            import traceback
            traceback.print_exc()
            body = f'<div class="card"><h2>خطأ في الصفحة</h2><p class="muted">{ui.esc(e)}</p></div>'
            try:
                ctx.html(ui.layout("خطأ", body, ctx.user), 500)
            except Exception:
                pass
        finally:
            ctx.close()

def _parse_multipart(raw, ctype):
    import email.parser, email.policy
    msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(
        b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + raw)
    form, files = {}, {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        filename = part.get_filename()
        data = part.get_payload(decode=True) or b""
        if filename:
            files[name] = (filename, data)
        else:
            form[name] = data.decode("utf-8", "replace")
    return form, files


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def main():
    db.init()
    load_routes()
    try:
        srv = Server((HOST, PORT), Handler)
    except OSError:
        print("")
        print("  The program is already running, or port %d is taken." % PORT)
        print("  البرنامج شغال بالفعل، أو المنفذ محجوز.")
        print("  اقفل النافذة السوداء التانية، وبعدين شغّل الملف تاني.")
        print("")
        return
    url = "http://%s:%d" % (HOST, PORT)
    print("")
    print("  Candles Clinics is running:  " + url)
    print("  البرنامج شغال على:  " + url)
    print("")
    print("  Keep this black window open while you work. / سيب النافذة السوداء مفتوحة وانت شغال.")
    print("  Close it when you finish. / اقفلها لما تخلص.")
    print("")
    if "--open" in sys.argv:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    srv.serve_forever()

if __name__ == "__main__":
    main()
