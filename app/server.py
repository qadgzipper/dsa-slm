"""DSA Tutor web app: accounts, saved chats, study profile, streaming answers.
No installs needed beyond numpy; Ollama must be running.

run:  python3 app/server.py      then open http://localhost:8000
Data (users, chats) is kept in app/tutor.db on this computer.
"""
import hashlib, hmac, json, os, re, secrets, sqlite3, sys, time, urllib.request
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tutor import core, planner  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", 8000))
HOST = os.environ.get("HOST", "127.0.0.1")          # 0.0.0.0 when hosted (e.g. Hugging Face Spaces)
# Strict on your own computer; "None" when the app is shown inside another site's frame (Hugging Face page)
SAMESITE = os.environ.get("COOKIE_SAMESITE", "Strict")
COOKIE_FLAGS = f"HttpOnly; SameSite={SAMESITE}; Path=/" + ("; Secure; Partitioned" if SAMESITE.lower() == "none" else "")
DB = os.environ.get("TUTOR_DB", os.path.join(HERE, "tutor.db"))
SESSION_DAYS = 30
LABEL = {"plan": "Planner · computed", "next": "Planner · computed", "progress": "Planner · computed",
         "concept": "Course notes + DSA model", "problem": "DSA model + code check"}
# new accounts start empty: no topics, no progress. Planner features wait until the student picks weak topics.
DEFAULT_PROFILE = {"goal_type": "product", "company": "", "days": 14, "hours": 2, "level": "beginner",
                   "weak": [], "strong": [], "solved": {}}
SETUP_MSG = ("I can build an exact plan once I know your situation. Open **Profile & Progress**, pick your weak topics, "
             "days left and level, then ask me again.")
TOGGLE_MSG = ("**Personalize with my profile** is switched off, so I can't use your profile for this. "
              "Turn it on below the message box and ask again.")


def ready(prof):
    return bool(prof and prof.get("weak"))


# ---------------- storage ----------------
def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def init_db():
    with db() as c:
        c.execute("PRAGMA journal_mode = WAL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE NOT NULL,
            name TEXT NOT NULL, pw_hash BLOB NOT NULL, salt BLOB NOT NULL, profile TEXT, created REAL);
        CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, created REAL);
        CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, title TEXT, created REAL, updated REAL);
        CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY,
            chat_id INTEGER NOT NULL REFERENCES chats(id) ON DELETE CASCADE, role TEXT, content TEXT, meta TEXT, created REAL);
        CREATE INDEX IF NOT EXISTS msg_chat ON messages(chat_id, id);
        CREATE INDEX IF NOT EXISTS chat_user ON chats(user_id, updated);
        """)


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 200_000)


def token_hash(tok):
    return hashlib.sha256(tok.encode()).hexdigest()


def user_json(u):
    prof = json.loads(u["profile"]) if u["profile"] else dict(DEFAULT_PROFILE)
    return {"id": u["id"], "username": u["username"], "name": u["name"], "profile": prof}


def title_from(q):
    line = q.strip().splitlines()[0] if q.strip() else "New chat"
    return (line[:57] + "…") if len(line) > 58 else line


# ---------------- http ----------------
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    # helpers
    def _send(self, code, body, ctype="application/json", headers=()):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self):
        n = int(self.headers.get("Content-Length", 0) or 0)
        if n > 1_000_000:
            raise ValueError("request too large")
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            return {}

    def _user(self):
        tok = SimpleCookie(self.headers.get("Cookie", "")).get("sid")
        if not tok:
            return None
        with db() as c:
            return c.execute("""SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id
                                WHERE s.token_hash = ? AND s.created > ?""",
                             (token_hash(tok.value), time.time() - SESSION_DAYS * 86400)).fetchone()

    def _login(self, user_id, body):
        tok = secrets.token_urlsafe(32)
        with db() as c:
            c.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token_hash(tok), user_id, time.time()))
            u = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        cookie = f"sid={tok}; {COOKIE_FLAGS}; Max-Age={SESSION_DAYS * 86400}"
        self._send(200, {"user": user_json(u), **body}, headers=[("Set-Cookie", cookie)])

    def _own_chat(self, c, user, chat_id):
        return c.execute("SELECT * FROM chats WHERE id = ? AND user_id = ?", (chat_id, user["id"])).fetchone()

    # routes
    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, open(os.path.join(HERE, "index.html"), "rb").read(), "text/html; charset=utf-8")
        if path.startswith("/static/"):   # images used by the page
            name = os.path.basename(path)
            fp = os.path.join(HERE, "static", name)
            types = {".jpg": "image/jpeg", ".png": "image/png", ".svg": "image/svg+xml", ".webp": "image/webp"}
            ext = os.path.splitext(name)[1].lower()
            if ext not in types or not os.path.isfile(fp):
                return self._send(404, {"error": "not found"})
            return self._send(200, open(fp, "rb").read(), types[ext])
        if path == "/api/meta":
            return self._send(200, {"topics": planner.TOPICS, "levels": planner.LEVELS, "goals": planner.GOALS, "model": core.MODEL})
        if path == "/api/health":   # is Ollama up and is our model installed? (does not load the model)
            try:
                with urllib.request.urlopen(f"{core.OLLAMA}/api/tags", timeout=2) as r:
                    names = [m["name"] for m in json.load(r).get("models", [])]
                return self._send(200, {"ollama": True, "model": core.MODEL,
                                        "installed": any(n.split(":")[0] == core.MODEL for n in names)})
            except Exception:
                return self._send(200, {"ollama": False, "model": core.MODEL, "installed": False})
        u = self._user()
        if not u:
            return self._send(401, {"error": "not logged in"})
        if path == "/api/me":
            with db() as c:
                st = c.execute("""SELECT COUNT(DISTINCT ch.id) chats, SUM(m.role = 'user') questions,
                                  SUM(m.role = 'assistant' AND json_extract(m.meta, '$.verified') = 1) verified
                                  FROM chats ch LEFT JOIN messages m ON m.chat_id = ch.id WHERE ch.user_id = ?""",
                               (u["id"],)).fetchone()
            return self._send(200, {"user": user_json(u), "stats": {k: st[k] or 0 for k in ("chats", "questions", "verified")}})
        if path == "/api/chats":
            with db() as c:
                rows = c.execute("SELECT id, title, updated FROM chats WHERE user_id = ? ORDER BY updated DESC LIMIT 300",
                                 (u["id"],)).fetchall()
            return self._send(200, {"chats": [dict(r) for r in rows]})
        m = re.fullmatch(r"/api/chats/(\d+)", path)
        if m:
            with db() as c:
                ch = self._own_chat(c, u, int(m.group(1)))
                if not ch:
                    return self._send(404, {"error": "chat not found"})
                msgs = c.execute("SELECT role, content, meta FROM messages WHERE chat_id = ? ORDER BY id", (ch["id"],)).fetchall()
            return self._send(200, {"chat": dict(ch), "messages": [
                {"role": r["role"], "content": r["content"], "meta": json.loads(r["meta"] or "{}")} for r in msgs]})
        self._send(404, {"error": "not found"})

    def do_PUT(self):
        u = self._user()
        if not u:
            return self._send(401, {"error": "not logged in"})
        body = self._json()
        if self.path == "/api/profile":
            prof, name = body.get("profile"), (body.get("name") or "").strip()[:40]
            if not isinstance(prof, dict):
                return self._send(400, {"error": "bad profile"})
            with db() as c:
                c.execute("UPDATE users SET profile = ?, name = COALESCE(NULLIF(?, ''), name) WHERE id = ?",
                          (json.dumps(prof), name, u["id"]))
            return self._send(200, {"ok": True})
        self._send(404, {"error": "not found"})

    def do_PATCH(self):
        u = self._user()
        if not u:
            return self._send(401, {"error": "not logged in"})
        m = re.fullmatch(r"/api/chats/(\d+)", self.path)
        title = (self._json().get("title") or "").strip()[:80]
        if not m or not title:
            return self._send(400, {"error": "bad request"})
        with db() as c:
            c.execute("UPDATE chats SET title = ? WHERE id = ? AND user_id = ?", (title, int(m.group(1)), u["id"]))
        self._send(200, {"ok": True})

    def do_DELETE(self):
        u = self._user()
        if not u:
            return self._send(401, {"error": "not logged in"})
        m = re.fullmatch(r"/api/chats/(\d+)", self.path)
        if not m:
            return self._send(404, {"error": "not found"})
        with db() as c:
            c.execute("DELETE FROM chats WHERE id = ? AND user_id = ?", (int(m.group(1)), u["id"]))
        self._send(200, {"ok": True})

    def do_POST(self):
        try:
            body = self._json()
        except ValueError as e:
            return self._send(413, {"error": str(e)})

        if self.path == "/api/signup":
            username, pw = (body.get("username") or "").strip(), body.get("password") or ""
            name = (body.get("name") or username).strip()[:40]
            if not re.fullmatch(r"[A-Za-z0-9_.-]{3,32}", username):
                return self._send(400, {"error": "Username: 3–32 letters, numbers, dots, dashes or underscores."})
            if len(pw) < 6:
                return self._send(400, {"error": "Password must be at least 6 characters."})
            salt = secrets.token_bytes(16)
            try:
                with db() as c:
                    cur = c.execute("INSERT INTO users (username, name, pw_hash, salt, profile, created) VALUES (?, ?, ?, ?, ?, ?)",
                                    (username, name or username, hash_pw(pw, salt), salt, json.dumps(DEFAULT_PROFILE), time.time()))
            except sqlite3.IntegrityError:
                return self._send(409, {"error": "That username is taken."})
            return self._login(cur.lastrowid, {})

        if self.path == "/api/login":
            username, pw = (body.get("username") or "").strip(), body.get("password") or ""
            with db() as c:
                u = c.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if not u or not hmac.compare_digest(hash_pw(pw, u["salt"]), u["pw_hash"]):
                time.sleep(0.4)
                return self._send(401, {"error": "Wrong username or password."})
            return self._login(u["id"], {})

        if self.path == "/api/logout":
            tok = SimpleCookie(self.headers.get("Cookie", "")).get("sid")
            if tok:
                with db() as c:
                    c.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(tok.value),))
            return self._send(200, {"ok": True}, headers=[("Set-Cookie", f"sid=; {COOKIE_FLAGS}; Max-Age=0")])

        if self.path in ("/api/plan", "/api/search"):
            u = self._user()
            if not u:
                return self._send(401, {"error": "not logged in"})
            if self.path == "/api/plan":   # instant: computed by code, no model
                prof = body.get("profile") or user_json(u)["profile"]
                if not ready(prof):
                    return self._send(200, {"needs_setup": True})
                p = planner.validate(prof | {"name": u["name"]})
                return self._send(200, {"plan": planner.plan(p), "next": planner.next_step(p),
                                        "progress": planner.progress(p), "profile": p})
            q = (body.get("query") or "").strip()[:500]
            if not q:
                return self._send(400, {"error": "empty query"})
            try:
                hits = core.retriever().search(q, k=6, min_score=0.25)
            except Exception as e:
                return self._send(503, {"error": f"Search needs Ollama and the notes index ({type(e).__name__})."})
            return self._send(200, {"hits": [{"source": h["source"], "text": h["text"][:1200], "score": round(h["score"], 3)}
                                             for h in hits]})

        if self.path != "/api/chat":
            return self._send(404, {"error": "not found"})
        u = self._user()
        if not u:
            return self._send(401, {"error": "not logged in"})
        q = (body.get("question") or "").strip()
        if not q:
            return self._send(400, {"error": "empty question"})

        now = time.time()
        with db() as c:
            chat = self._own_chat(c, u, int(body["chat_id"])) if body.get("chat_id") else None
            if not chat:
                cid = c.execute("INSERT INTO chats (user_id, title, created, updated) VALUES (?, ?, ?, ?)",
                                (u["id"], title_from(q), now, now)).lastrowid
                chat = c.execute("SELECT * FROM chats WHERE id = ?", (cid,)).fetchone()
            history = [{"role": r["role"], "content": r["content"]} for r in c.execute(
                "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id DESC LIMIT 4", (chat["id"],)).fetchall()][::-1]
            c.execute("INSERT INTO messages (chat_id, role, content, meta, created) VALUES (?, 'user', ?, '{}', ?)", (chat["id"], q, now))
            c.execute("UPDATE chats SET updated = ? WHERE id = ?", (now, chat["id"]))

        prof = user_json(u)["profile"]
        profile = prof | {"name": u["name"]} if body.get("use_profile", True) and ready(prof) else None
        wants_plan = profile is None and core.route(q, {"setup": False}) in ("plan", "next", "progress")

        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

        def emit(obj):
            self.wfile.write((json.dumps(obj) + "\n").encode())
            self.wfile.flush()

        full, meta, t0 = "", {}, time.time()
        try:
            emit({"type": "chat", "id": chat["id"], "title": chat["title"]})
            if wants_plan:   # planner questions need a profile: say so instead of guessing
                r = {"route": "plan", "text": TOGGLE_MSG if ready(prof) else SETUP_MSG, "sources": []}
            else:
                try:
                    r = core.answer(q, profile, history=history, stream=True, use_rag=body.get("rag", True))
                except (ValueError, KeyError, TypeError):   # saved profile incomplete -> answer without it
                    r = core.answer(q, None, history=history, stream=True, use_rag=body.get("rag", True))
            meta = {"route": r["route"], "label": "Planner · needs your profile" if wants_plan else LABEL[r["route"]],
                    "sources": r["sources"]}
            emit({"type": "meta", **meta})
            if "text" in r:
                full = r["text"]
                emit({"type": "token", "text": full})
            else:
                for tok in r["stream"]:
                    full += tok
                    emit({"type": "token", "text": tok})
            meta["first_seconds"] = None
            if r["route"] == "problem":
                emit({"type": "checking"})
                ck = core.check_and_fix(r["prompt"], full, system=r["system"])
                if ck and ck.get("report"):
                    meta["check"] = ck
                    rep, fix = ck["report"], ck.get("fixed_report")
                    meta["verified"] = int(rep["passed"] == rep["total"] or bool(fix and fix["passed"] == fix["total"]))
                    emit({"type": "check", **ck})
            emit({"type": "done"})
        except (BrokenPipeError, ConnectionResetError):
            meta["stopped"] = True
        except Exception as e:
            full = full or f"{type(e).__name__}: {e}. Is Ollama running and is the {core.MODEL} model created?"
            meta["error"] = True
            try:
                emit({"type": "error", "text": full})
            except Exception:
                pass
        finally:
            meta["seconds"] = round(time.time() - t0, 1)
            meta.pop("first_seconds", None)
            if full:
                with db() as c:
                    c.execute("INSERT INTO messages (chat_id, role, content, meta, created) VALUES (?, 'assistant', ?, ?, ?)",
                              (chat["id"], full, json.dumps(meta), time.time()))
                    c.execute("UPDATE chats SET updated = ? WHERE id = ?", (time.time(), chat["id"]))


if __name__ == "__main__":
    init_db()
    print(f"DSA Tutor running at http://localhost:{PORT}  (Ctrl+C to stop)", flush=True)
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
