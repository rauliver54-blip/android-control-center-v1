import os, sqlite3, secrets, subprocess, pathlib, re, html, shutil, json, threading, time
from datetime import datetime, timezone
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

BASE = pathlib.Path(__file__).resolve().parent.parent
DATA = pathlib.Path(os.getenv("DATA_DIR", str(BASE / "data")))
BUILDS = BASE / "builds"
DATA.mkdir(parents=True, exist_ok=True)
BUILDS.mkdir(exist_ok=True)
DB = DATA / "control.db"
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
app = FastAPI(title="Android Control Center")
app.add_middleware(SessionMiddleware, secret_key=os.getenv("SESSION_SECRET") or secrets.token_hex(32), https_only=os.getenv("COOKIE_SECURE", "true").lower() == "true", same_site="lax")
app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE / "templates"))

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def now():
    return datetime.now(timezone.utc).isoformat()

def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, name TEXT NOT NULL, package TEXT NOT NULL, app_label TEXT NOT NULL, message TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS devices(id INTEGER PRIMARY KEY, name TEXT NOT NULL, code TEXT UNIQUE NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, message TEXT NOT NULL, created TEXT NOT NULL);
        """)
        cols = [r["name"] for r in c.execute("PRAGMA table_info(devices)").fetchall()]
        if "last_seen" not in cols:
            c.execute("ALTER TABLE devices ADD COLUMN last_seen TEXT")

def log(message):
    with conn() as c:
        c.execute("INSERT INTO events(message,created) VALUES(?,?)", (message[:300], now()))

def require_admin(request):
    if not request.session.get("admin"):
        raise HTTPException(401, "Требуется вход администратора")

init()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/login", response_class=HTMLResponse)
def login(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": ""})

@app.post("/login")
def login_post(request: Request, password: str = Form(...)):
    if not ADMIN_PASSWORD:
        raise HTTPException(503, "Не задан ADMIN_PASSWORD")
    if not secrets.compare_digest(password, ADMIN_PASSWORD):
        return templates.TemplateResponse("login.html", {"request": request, "error": "Неверный пароль"}, status_code=401)
    request.session.clear()
    request.session["admin"] = True
    return RedirectResponse("/", 303)

@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", 303)

@app.api_route("/", methods=["GET", "HEAD"], response_class=HTMLResponse)
def home(request: Request):
    if not request.session.get("admin"):
        return RedirectResponse("/login", 303)
    with conn() as c:
        projects = c.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()
        devices = c.execute("SELECT * FROM devices ORDER BY id DESC").fetchall()
        events = c.execute("SELECT * FROM events ORDER BY id DESC LIMIT 20").fetchall()
    return templates.TemplateResponse("index.html", {"request": request, "projects": projects, "devices": devices, "events": events})

@app.post("/projects")
def create_project(request: Request, name: str = Form(...), package: str = Form(...), app_label: str = Form(...), message: str = Form(...)):
    require_admin(request)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*){1,}", package):
        raise HTTPException(400, "Package ID должен выглядеть как com.example.app")
    name, app_label, message = name.strip()[:80], app_label.strip()[:50], message.strip()[:300]
    if not name or not app_label or not message:
        raise HTTPException(400, "Все поля обязательны")
    with conn() as c:
        c.execute("INSERT INTO projects(name,package,app_label,message,created) VALUES(?,?,?,?,?)", (name, package, app_label, message, now()))
        pid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    log(f"Создан проект #{pid}: {name}")
    return RedirectResponse("/", 303)

@app.post("/projects/{pid}/update")
def update_project(pid: int, request: Request, name: str = Form(...), package: str = Form(...), app_label: str = Form(...), message: str = Form(...)):
    require_admin(request)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*){1,}", package):
        raise HTTPException(400, "Некорректный Package ID")
    values = (name.strip()[:80], package, app_label.strip()[:50], message.strip()[:300])
    if not all(values):
        raise HTTPException(400, "Все поля обязательны")
    with conn() as c:
        exists = c.execute("SELECT id FROM projects WHERE id=?", (pid,)).fetchone()
        if not exists:
            raise HTTPException(404, "Проект не найден")
        c.execute("UPDATE projects SET name=?, package=?, app_label=?, message=? WHERE id=?", (*values, pid))
    log(f"Обновлён проект #{pid}: {values[0]}")
    return RedirectResponse("/", 303)
@app.post("/projects/{pid}/delete")
def delete_project(pid: int, request: Request):
    require_admin(request)
    with conn() as c:
        c.execute("DELETE FROM projects WHERE id=?", (pid,))
    log(f"Удалён проект #{pid}")
    return RedirectResponse("/", 303)

def generate_android_project(folder, row):
    package = row["package"]
    label = html.escape(row["app_label"], quote=True)
    src = folder / "app/src/main/java" / pathlib.Path(*package.split("."))
    src.mkdir(parents=True, exist_ok=True)
    (folder / "settings.gradle").write_text("""pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }
rootProject.name = 'GeneratedApp'
include ':app'
""")
    (folder / "build.gradle").write_text("plugins { id 'com.android.application' version '8.7.3' apply false }\n")
    (folder / "gradle.properties").write_text("org.gradle.jvmargs=-Xmx384m -XX:MaxMetaspaceSize=192m -Dfile.encoding=UTF-8\norg.gradle.workers.max=1\norg.gradle.parallel=false\nandroid.useAndroidX=true\n")
    (folder / "app/build.gradle").write_text(f"""plugins {{ id 'com.android.application' }}
android {{
 namespace '{package}'
 compileSdk 35
 defaultConfig {{ applicationId '{package}'; minSdk 23; targetSdk 35; versionCode 1; versionName '1.0' }}
}}
""")
    (folder / "app/src/main/AndroidManifest.xml").write_text(f"""<manifest xmlns:android="http://schemas.android.com/apk/res/android">
<application android:theme="@android:style/Theme.Material.Light.NoActionBar" android:label="{label}">
<activity android:name=".MainActivity" android:exported="true"><intent-filter><action android:name="android.intent.action.MAIN"/><category android:name="android.intent.category.LAUNCHER"/></intent-filter></activity>
</application></manifest>""")
    msg = json.dumps(row["message"], ensure_ascii=True)
    (src / "MainActivity.java").write_text(f"""package {package};
import android.app.Activity; import android.os.Bundle; import android.view.Gravity; import android.widget.TextView;
public class MainActivity extends Activity {{
 public void onCreate(Bundle state) {{ super.onCreate(state); TextView view=new TextView(this); view.setText("{msg}"); view.setTextSize(24); view.setGravity(Gravity.CENTER); view.setPadding(32,32,32,32); setContentView(view); }}
}}
""")

@app.post("/projects/{pid}/build")
def build(pid: int, request: Request):
    require_admin(request)
    with conn() as c:
        row = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Проект не найден")
    if not pathlib.Path("/opt/android-sdk").exists():
        raise HTTPException(503, "Android SDK доступен только в Docker-образе")
    folder = BUILDS / f"project-{pid}"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    generate_android_project(folder, row)
    try:
        result = subprocess.run(["gradle", "--no-daemon", "assembleDebug"], cwd=folder, text=True, capture_output=True, timeout=900)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Сборка превысила лимит времени")
    if result.returncode:
        log(f"Ошибка сборки проекта #{pid}")
        raise HTTPException(500, (result.stderr or result.stdout)[-3500:])
    apk = folder / "app/build/outputs/apk/debug/app-debug.apk"
    if not apk.exists():
        raise HTTPException(500, "Gradle завершился без APK")
    log(f"Собран debug APK проекта #{pid}")
    return FileResponse(apk, filename=f"{row['package'].replace('.', '-')}-debug.apk", media_type="application/vnd.android.package-archive")

AGENT_BUILD = {"state": "idle", "message": "Сборка ещё не запускалась", "error": "", "started": None}
AGENT_BUILD_LOCK = threading.Lock()
AGENT_APK = BASE / "android-agent/app/build/outputs/apk/debug/app-debug.apk"

def run_agent_build():
    started = time.time()
    with AGENT_BUILD_LOCK:
        AGENT_BUILD.update(state="running", message="Подготовка Android-проекта и запуск Gradle…", error="", started=started)
    try:
        folder = BASE / "android-agent"
        AGENT_APK.parent.mkdir(parents=True, exist_ok=True)
        if AGENT_APK.exists():
            AGENT_APK.unlink()
        with AGENT_BUILD_LOCK:
            AGENT_BUILD["message"] = "Gradle собирает APK. Это может занять несколько минут…"
        result = subprocess.run(["gradle", "--no-daemon", "assembleDebug"], cwd=folder, text=True, capture_output=True, timeout=900)
        if result.returncode:
            detail = (result.stderr or result.stdout or "Gradle завершился с ошибкой")[-3500:]
            with AGENT_BUILD_LOCK:
                AGENT_BUILD.update(state="error", message="Сборка завершилась с ошибкой", error=detail)
            log("Ошибка сборки Android-агента")
            return
        if not AGENT_APK.exists():
            with AGENT_BUILD_LOCK:
                AGENT_BUILD.update(state="error", message="Gradle завершился, но APK не найден", error="Файл app-debug.apk не создан.")
            return
        with AGENT_BUILD_LOCK:
            AGENT_BUILD.update(state="done", message="APK успешно собран", error="")
        log("Собран APK Android-агента")
    except subprocess.TimeoutExpired:
        with AGENT_BUILD_LOCK:
            AGENT_BUILD.update(state="error", message="Превышен лимит времени сборки", error="Сборка превысила лимит 15 минут.")
        log("Тайм-аут сборки Android-агента")
    except Exception as exc:
        with AGENT_BUILD_LOCK:
            AGENT_BUILD.update(state="error", message="Не удалось выполнить сборку", error=str(exc)[-3500:])
        log("Не удалось выполнить сборку Android-агента")

@app.post("/agent/build")
def build_agent(request: Request):
    require_admin(request)
    with AGENT_BUILD_LOCK:
        if AGENT_BUILD["state"] == "running":
            return {"state": "running", "message": AGENT_BUILD["message"]}
        AGENT_BUILD.update(state="queued", message="Задача сборки поставлена в очередь", error="", started=time.time())
    threading.Thread(target=run_agent_build, daemon=True).start()
    return {"state": "queued", "message": "Задача сборки поставлена в очередь"}

@app.get("/agent/build/status")
def agent_build_status(request: Request):
    require_admin(request)
    with AGENT_BUILD_LOCK:
        data = dict(AGENT_BUILD)
    data["elapsed"] = int(time.time() - data["started"]) if data["started"] else 0
    data.pop("started", None)
    return data

@app.get("/agent/build/download")
def download_agent(request: Request):
    require_admin(request)
    with AGENT_BUILD_LOCK:
        if AGENT_BUILD["state"] != "done" or not AGENT_APK.exists():
            raise HTTPException(409, "APK ещё не готов")
    return FileResponse(AGENT_APK, filename="control-center-agent-debug.apk", media_type="application/vnd.android.package-archive")
@app.post("/agent/heartbeat")
def agent_heartbeat(device_code: str = Form(...)):
    with conn() as c:
        device = c.execute("SELECT id, state FROM devices WHERE code=?", (device_code,)).fetchone()
        if not device or device["state"] == "Отозвано":
            raise HTTPException(403, "Устройство не авторизовано")
        c.execute("UPDATE devices SET state=?, last_seen=? WHERE id=?", ("На связи", now(), device["id"]))
    return {"status": "ok"}
@app.post("/devices")
def add_device(request: Request, name: str = Form(...)):
    require_admin(request)
    name = name.strip()[:80]
    if not name:
        raise HTTPException(400, "Укажите название устройства")
    code = secrets.token_urlsafe(18)
    with conn() as c:
        c.execute("INSERT INTO devices(name,code,state,created) VALUES(?,?,?,?)", (name, code, "Ожидает установки агента", now()))
    log(f"Создана запись устройства: {name}")
    return RedirectResponse("/", 303)

@app.post("/devices/{device_id}/revoke")
def revoke_device(device_id: int, request: Request):
    require_admin(request)
    with conn() as c:
        c.execute("UPDATE devices SET state='Отозвано', code=? WHERE id=?", (secrets.token_urlsafe(24), device_id))
    log(f"Отозван доступ устройства #{device_id}")
    return RedirectResponse("/", 303)
