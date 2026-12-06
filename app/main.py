import os, sqlite3, secrets, subprocess, pathlib, re, html, shutil, json, threading, time, queue, urllib.request, urllib.error, zipfile, hashlib, hmac
import phonenumbers
from babel import Locale as BabelLocale
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from app.telegram_notify import send_telegram as _send_telegram, format_inventory_message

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
APP_GROUPS = ["Банки", "Криптобиржи", "Криптокошельки", "Маркетплейсы"]
APP_CATALOG = {
 "ru.sberbankmobile":{"name":"Сбер","category":"Банки","icon":"С","tone":"sber"},
 "ru.tinkoff.mb":{"name":"Т-Банк","category":"Банки","icon":"Т","tone":"tbank"},
 "ru.alfabank.mobile.android":{"name":"Альфа-Банк","category":"Банки","icon":"А","tone":"alfa"},
 "ru.vtb24.mobilebanking.android":{"name":"ВТБ","category":"Банки","icon":"В","tone":"vtb"},
 "ru.gazprombank.android":{"name":"Газпромбанк","category":"Банки","icon":"Г","tone":"gaz"},
 "ru.rshb.digitalbank":{"name":"Россельхозбанк","category":"Банки","icon":"Р","tone":"rshb"},
 "ru.raiffeisennews":{"name":"Райффайзен","category":"Банки","icon":"R","tone":"raif"},
 "ru.mkb.mobile":{"name":"Московский кредитный банк","category":"Банки","icon":"М","tone":"mkb"},
 "ru.openbank":{"name":"Открытие","category":"Банки","icon":"О","tone":"open"},
 "ru.pochtabank":{"name":"Почта Банк","category":"Банки","icon":"П","tone":"post"},
 "com.paypal.android.p2pmobile":{"name":"PayPal","category":"Банки","icon":"P","tone":"paypal"},
 "com.transferwise.android":{"name":"Wise","category":"Банки","icon":"W","tone":"wise"},
 "com.revolut.revolut":{"name":"Revolut","category":"Банки","icon":"R","tone":"revolut"},
 "co.uk.getmondo":{"name":"Monzo","category":"Банки","icon":"M","tone":"monzo"},
 "de.number26.android":{"name":"N26","category":"Банки","icon":"N","tone":"n26"},
 "com.chase.sig.android":{"name":"Chase","category":"Банки","icon":"C","tone":"chase"},
 "com.binance.dev":{"name":"Binance","category":"Криптобиржи","icon":"B","tone":"binance"},
 "com.bybit.app":{"name":"Bybit","category":"Криптобиржи","icon":"B","tone":"bybit"},
 "com.okinc.okex.gp":{"name":"OKX","category":"Криптобиржи","icon":"OK","tone":"okx"},
 "com.bitget.exchange":{"name":"Bitget","category":"Криптобиржи","icon":"BG","tone":"bitget"},
 "com.kubi.kucoin":{"name":"KuCoin","category":"Криптобиржи","icon":"K","tone":"kucoin"},
 "com.gateio.gateio":{"name":"Gate.io","category":"Криптобиржи","icon":"G","tone":"gate"},
 "com.coinbase.android":{"name":"Coinbase","category":"Криптобиржи","icon":"C","tone":"coinbase"},
 "com.wallet.crypto.trustapp":{"name":"Trust Wallet","category":"Криптокошельки","icon":"T","tone":"trust"},
 "io.metamask":{"name":"MetaMask","category":"Криптокошельки","icon":"M","tone":"metamask"},
 "com.ton_keeper":{"name":"Tonkeeper","category":"Криптокошельки","icon":"T","tone":"ton"},
 "app.phantom":{"name":"Phantom","category":"Криптокошельки","icon":"P","tone":"phantom"},
 "exodusmovement.exodus":{"name":"Exodus","category":"Криптокошельки","icon":"E","tone":"exodus"},
 "com.wildberries.ru":{"name":"Wildberries","category":"Маркетплейсы","icon":"WB","tone":"wb"},
 "ru.ozon.app.android":{"name":"Ozon","category":"Маркетплейсы","icon":"O","tone":"ozon"},
 "ru.beru.android":{"name":"Яндекс Маркет","category":"Маркетплейсы","icon":"Я","tone":"yandex"},
 "com.amazon.mShop.android.shopping":{"name":"Amazon","category":"Маркетплейсы","icon":"a","tone":"amazon"},
 "com.ebay.mobile":{"name":"eBay","category":"Маркетплейсы","icon":"e","tone":"ebay"},
 "com.einnovation.temu":{"name":"Temu","category":"Маркетплейсы","icon":"T","tone":"temu"},
 "com.zzkko":{"name":"SHEIN","category":"Маркетплейсы","icon":"S","tone":"shein"},
 "com.joom":{"name":"Joom","category":"Маркетплейсы","icon":"J","tone":"joom"},
 "com.etsy.android":{"name":"Etsy","category":"Маркетплейсы","icon":"E","tone":"etsy"},
 "de.zalando.mobile":{"name":"Zalando","category":"Маркетплейсы","icon":"Z","tone":"zalando"},
 "com.asos.app":{"name":"ASOS","category":"Маркетплейсы","icon":"A","tone":"asos"},
 "com.alibaba.intl.android.apps.poseidon":{"name":"Alibaba.com","category":"Маркетплейсы","icon":"A","tone":"alibaba"},
 "com.walmart.android":{"name":"Walmart","category":"Маркетплейсы","icon":"W","tone":"walmart"}
}

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c

def now():
    return datetime.now(timezone.utc).isoformat()
 
def auth_conn():
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        import psycopg
        from psycopg.rows import dict_row
        class PgConnection:
            def __enter__(self):
                self.db = psycopg.connect(database_url, row_factory=dict_row)
                return self
            def __exit__(self, exc_type, exc, tb):
                if exc_type:
                    self.db.rollback()
                else:
                    self.db.commit()
                self.db.close()
            def execute(self, sql, params=()):
                return self.db.execute(sql.replace("?", "%s"), params)
        return PgConnection()
    return conn()

def init_auth_storage():
    with auth_conn() as c:
        if os.getenv("DATABASE_URL"):
            c.execute("CREATE TABLE IF NOT EXISTS panel_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')")
            c.execute("""CREATE TABLE IF NOT EXISTS users(
                id BIGSERIAL PRIMARY KEY, email TEXT NOT NULL UNIQUE, phone_number TEXT UNIQUE,
                password_salt TEXT NOT NULL, password_hash TEXT NOT NULL, created TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS user_tokens(
                token_hash TEXT PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires TEXT NOT NULL, created TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS user_devices(
                id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                device_id TEXT NOT NULL, name TEXT NOT NULL, created TEXT NOT NULL, last_seen TEXT NOT NULL,
                model TEXT NOT NULL DEFAULT '', android_version TEXT NOT NULL DEFAULT '',
                sdk INTEGER NOT NULL DEFAULT 0, battery_level INTEGER NOT NULL DEFAULT -1,
                app_version TEXT NOT NULL DEFAULT '', permissions_json TEXT NOT NULL DEFAULT '{}',
                phone_number TEXT NOT NULL DEFAULT '', account_phone TEXT NOT NULL DEFAULT '', UNIQUE(user_id, device_id))""")
            c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS phone_number TEXT")
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_phone_number_unique ON users(phone_number) WHERE phone_number IS NOT NULL")
            for column, definition in [
                ("phone_number", "TEXT"), ("account_phone", "TEXT NOT NULL DEFAULT ''"),
                ("model", "TEXT NOT NULL DEFAULT ''"), ("android_version", "TEXT NOT NULL DEFAULT ''"),
                ("sdk", "INTEGER NOT NULL DEFAULT 0"), ("battery_level", "INTEGER NOT NULL DEFAULT -1"),
                ("app_version", "TEXT NOT NULL DEFAULT ''"), ("permissions_json", "TEXT NOT NULL DEFAULT '{}'"), ("phone_number", "TEXT NOT NULL DEFAULT ''")]:
                c.execute(f"ALTER TABLE user_devices ADD COLUMN IF NOT EXISTS {column} {definition}")
            c.execute("""CREATE TABLE IF NOT EXISTS notification_events(
                id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                device_id TEXT NOT NULL, package_name TEXT NOT NULL, app_name TEXT NOT NULL,
                title TEXT NOT NULL, body TEXT NOT NULL, posted_at TEXT NOT NULL, received_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS connection_events(
                id BIGSERIAL PRIMARY KEY, user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                device_id TEXT NOT NULL, connected_at TEXT NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS device_app_inventory(
                user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE, device_id TEXT NOT NULL,
                enabled BOOLEAN NOT NULL DEFAULT FALSE, apps_json TEXT NOT NULL DEFAULT '[]',
                checked_at TEXT NOT NULL DEFAULT '', PRIMARY KEY(user_id,device_id))""")
        else:
            c.execute("CREATE TABLE IF NOT EXISTS panel_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '')")
            c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE, phone_number TEXT UNIQUE, password_salt TEXT NOT NULL, password_hash TEXT NOT NULL, created TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS user_tokens(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires TEXT NOT NULL, created TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS user_devices(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), device_id TEXT NOT NULL, name TEXT NOT NULL, created TEXT NOT NULL, last_seen TEXT NOT NULL, model TEXT NOT NULL DEFAULT '', android_version TEXT NOT NULL DEFAULT '', sdk INTEGER NOT NULL DEFAULT 0, battery_level INTEGER NOT NULL DEFAULT -1, app_version TEXT NOT NULL DEFAULT '', permissions_json TEXT NOT NULL DEFAULT '{}', phone_number TEXT NOT NULL DEFAULT '', account_phone TEXT NOT NULL DEFAULT '', UNIQUE(user_id, device_id))")
            u_cols = [r["name"] for r in c.execute("PRAGMA table_info(users)").fetchall()]
            if "phone_number" not in u_cols: c.execute("ALTER TABLE users ADD COLUMN phone_number TEXT")
            c.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_phone_number_unique ON users(phone_number) WHERE phone_number IS NOT NULL")
            cols = [r["name"] for r in c.execute("PRAGMA table_info(user_devices)").fetchall()]
            for column, definition in [("model","TEXT NOT NULL DEFAULT ''"),("android_version","TEXT NOT NULL DEFAULT ''"),("sdk","INTEGER NOT NULL DEFAULT 0"),("battery_level","INTEGER NOT NULL DEFAULT -1"),("app_version","TEXT NOT NULL DEFAULT ''"),("permissions_json","TEXT NOT NULL DEFAULT '{}'"),("phone_number","TEXT NOT NULL DEFAULT ''"),("account_phone","TEXT NOT NULL DEFAULT ''")]:
                if column not in cols: c.execute(f"ALTER TABLE user_devices ADD COLUMN {column} {definition}")
            c.execute("CREATE TABLE IF NOT EXISTS notification_events(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), device_id TEXT NOT NULL, package_name TEXT NOT NULL, app_name TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL, posted_at TEXT NOT NULL, received_at TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS connection_events(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), device_id TEXT NOT NULL, connected_at TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS device_app_inventory(user_id INTEGER NOT NULL REFERENCES users(id), device_id TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0, apps_json TEXT NOT NULL DEFAULT '[]', checked_at TEXT NOT NULL DEFAULT '', PRIMARY KEY(user_id,device_id))")


def init():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, name TEXT NOT NULL, package TEXT NOT NULL, app_label TEXT NOT NULL, message TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS devices(id INTEGER PRIMARY KEY, name TEXT NOT NULL, code TEXT UNIQUE NOT NULL, state TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, message TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS agent_build_requests(id INTEGER PRIMARY KEY, request_id TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS panel_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
        """)
        cols = [r["name"] for r in c.execute("PRAGMA table_info(devices)").fetchall()]
        if "last_seen" not in cols:
            c.execute("ALTER TABLE devices ADD COLUMN last_seen TEXT")
        build_cols = [r["name"] for r in c.execute("PRAGMA table_info(agent_build_requests)").fetchall()]
        for column, sql_type, default in [
            ("app_name", "TEXT", "'Control Center Agent'"),
            ("package_id", "TEXT", "'com.controlcenter.agent'"),
            ("version_name", "TEXT", "'0.1.0'"),
            ("version_code", "INTEGER", "1"),
            ("font", "TEXT", "'sans'"),
            ("background", "TEXT", "'#101827'"),
            ("surface", "TEXT", "'#1B2638'"),
            ("primary", "TEXT", "'#5578F6'"),
            ("text", "TEXT", "'#F3F6FC'"),
            ("screen_title", "TEXT", "'Ратник'"),
            ("screen_description", "TEXT", "'Управление устройством начинается с вашей учётной записи.'"),
            ("background_image", "TEXT", "''"), ("apk_filename", "TEXT", "'ratnik-agent'"), ("app_icon", "TEXT", "''"), ("brand_text", "TEXT", "'RATNIK / SECURE DEVICE'"),
            ("brand_text_en", "TEXT", "'RATNIK / SECURE DEVICE'"), ("screen_title_en", "TEXT", "'Ratnik'"), ("screen_description_en", "TEXT", "'Device management starts with your account.'")
        ]:
            if column not in build_cols:
                c.execute(f'ALTER TABLE agent_build_requests ADD COLUMN "{column}" {sql_type} NOT NULL DEFAULT {default}')

def log(message):
    with conn() as c:
        c.execute("INSERT INTO events(message,created) VALUES(?,?)", (message[:300], now()))

def get_telegram_settings():
    with auth_conn() as c:
        rows = c.execute("SELECT key,value FROM panel_settings WHERE SUBSTR(key,1,9) = 'telegram_'").fetchall()
    return {row["key"]: row["value"] for row in rows}

def telegram_send(message: str) -> bool:
    settings = get_telegram_settings()
    if settings.get("telegram_enabled") != "1":
        return False
    return _send_telegram(message, settings.get("telegram_token", ""), settings.get("telegram_chat_id", ""))

def require_admin(request):
    if not request.session.get("admin"):
        raise HTTPException(401, "Требуется вход администратора")

init()
init_auth_storage()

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

@app.post("/notifications/settings")
def save_notification_settings(request: Request, bot_token: str = Form(""), chat_id: str = Form(""),
                               enabled: str = Form(""), device_events: str = Form(""),
                               inventory_events: str = Form(""), download_events: str = Form("")):
    require_admin(request)
    token = bot_token.strip()
    chat = chat_id.strip()
    if token and not re.fullmatch(r"[0-9]{5,15}:[A-Za-z0-9_-]{20,}", token):
        raise HTTPException(400, "Формат токена Telegram выглядит некорректно")
    if chat and not re.fullmatch(r"-?[0-9]{5,20}", chat):
        raise HTTPException(400, "Chat ID должен содержать только цифры")
    with auth_conn() as c:
        current = {r["key"]: r["value"] for r in c.execute("SELECT key,value FROM panel_settings WHERE SUBSTR(key,1,9) = 'telegram_'").fetchall()}
        values = {
            "telegram_token": token or current.get("telegram_token", ""),
            "telegram_chat_id": chat,
            "telegram_enabled": "1" if enabled == "on" else "0",
            "telegram_device_events": "1" if device_events == "on" else "0",
            "telegram_inventory_events": "1" if inventory_events == "on" else "0",
            "telegram_download_events": "1" if download_events == "on" else "0",
        }
        for key, value in values.items():
            c.execute("INSERT INTO panel_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key,value))
    return RedirectResponse("/#notifications-saved", 303)

@app.post("/notifications/test")
def test_notification(request: Request):
    require_admin(request)
    settings = get_telegram_settings()
    if not settings.get("telegram_token") or not settings.get("telegram_chat_id"):
        raise HTTPException(400, "Сначала укажите токен бота и Chat ID")
    ok = _send_telegram("✅ <b>RATNIK · Проверка связи</b>\nTelegram-бот успешно подключён к панели.", settings["telegram_token"], settings["telegram_chat_id"])
    if not ok:
        raise HTTPException(502, "Telegram не принял сообщение. Проверьте токен, Chat ID и доступ бота к чату.")
    return RedirectResponse("/#notifications-tested", 303)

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
        build_settings = c.execute("SELECT * FROM agent_build_requests ORDER BY id DESC LIMIT 1").fetchone()
    with auth_conn() as c:
        account_devices = c.execute("""SELECT d.*, u.email AS account_email, u.phone_number AS account_phone FROM user_devices d
            JOIN users u ON u.id=d.user_id ORDER BY d.last_seen DESC""").fetchall()
        cutoff = (datetime.now(timezone.utc) - timedelta(days=13)).date().isoformat()
        connection_rows = c.execute("SELECT SUBSTR(connected_at,1,10) AS day, COUNT(*) AS total, COUNT(DISTINCT device_id) AS devices FROM connection_events WHERE connected_at>=? GROUP BY SUBSTR(connected_at,1,10) ORDER BY day", (cutoff,)).fetchall()
    connection_map = {row["day"]: {"total": int(row["total"]), "devices": int(row["devices"])} for row in connection_rows}
    connection_stats = []
    for offset in range(14):
        day = (datetime.now(timezone.utc).date() - timedelta(days=13-offset)).isoformat()
        connection_stats.append({"day": day, "total": connection_map.get(day, {}).get("total", 0), "devices": connection_map.get(day, {}).get("devices", 0)})
    online_devices = sum(1 for d in account_devices if d["last_seen"] and d["last_seen"] >= (datetime.now(timezone.utc)-timedelta(minutes=30)).isoformat())
    telegram_settings = get_telegram_settings()
    telegram_settings["token_configured"] = bool(telegram_settings.get("telegram_token"))
    telegram_settings["token_mask"] = ("••••••••" + telegram_settings.get("telegram_token", "")[-5:]) if telegram_settings.get("telegram_token") else ""
    return templates.TemplateResponse("index.html", {"request": request, "projects": projects, "devices": devices, "account_devices": account_devices, "events": events, "build_settings": build_settings, "connection_stats": connection_stats, "online_devices": online_devices, "telegram_settings": telegram_settings})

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

GITHUB_OWNER = os.getenv("GITHUB_OWNER", "rauliver54-blip")
GITHUB_REPO = os.getenv("GITHUB_REPO", "android-control-center-v1")
GITHUB_WORKFLOW = "build-agent-apk.yml"
GITHUB_API = "https://api.github.com"
AGENT_BUILD = {"state": "idle", "message": "Сборка ещё не запускалась", "error": "",
               "started": None, "stage": "Ожидание", "progress": 0,
               "current_task": "Ожидание запуска GitHub Actions", "log_tail": []}

def github_request(path, method="GET", payload=None, binary=False):
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if not token:
        raise RuntimeError("Не настроен GITHUB_TOKEN в Render Environment")
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        GITHUB_API + path, data=data, method=method,
        headers={"Authorization": f"Bearer {token}",
                 "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28",
                 "Content-Type": "application/json"}
    )
    try:
        if binary:
            # GitHub returns a short-lived signed storage URL (302). Never
            # forward the GitHub bearer token to the external storage host.
            class NoRedirect(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    return None
            opener = urllib.request.build_opener(NoRedirect)
            try:
                response = opener.open(req, timeout=30)
            except urllib.error.HTTPError as redirect:
                if redirect.code not in (301, 302, 303, 307, 308):
                    raise
                download_url = redirect.headers.get("Location")
                if not download_url:
                    raise RuntimeError("GitHub не вернул ссылку на архив APK")
                response = urllib.request.urlopen(
                    urllib.request.Request(download_url, headers={"Accept": "application/octet-stream"}),
                    timeout=60
                )
            with response:
                return response.read()
        with urllib.request.urlopen(req, timeout=30) as response:
            body = response.read()
            if not body:
                return None
            return json.loads(body.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:1200]
        raise RuntimeError(f"GitHub API HTTP {exc.code}: {detail}") from exc
    except Exception as exc:
        raise RuntimeError(f"GitHub API недоступен: {exc}") from exc

def latest_build_request():
    with conn() as c:
        row = c.execute("SELECT * FROM agent_build_requests ORDER BY id DESC LIMIT 1").fetchone()
    return dict(row) if row else None

def latest_agent_run():
    path = f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/actions/workflows/{GITHUB_WORKFLOW}/runs?per_page=10"
    data = github_request(path)
    runs = data.get("workflow_runs", [])
    request = latest_build_request()
    if request:
        expected = f"Agent APK {request['request_id']}"
        return next((run for run in runs if run.get("display_title") == expected), None)
    return runs[0] if runs else None

def build_progress(run):
    status = run.get("status", "queued")
    conclusion = run.get("conclusion")
    if status == "queued":
        return "queued", "Задача ожидает свободного runner", "В очереди", 3, []
    if status == "in_progress":
        jobs_data = github_request(f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/actions/runs/{run['id']}/jobs?per_page=20")
        jobs = jobs_data.get("jobs", [])
        steps = jobs[0].get("steps", []) if jobs else []
        names = [s.get("name", "") for s in steps]
        active = next((s for s in steps if s.get("status") == "in_progress"), None)
        completed = sum(1 for s in steps if s.get("status") == "completed")
        total = max(len(steps), 5)
        current = active.get("name") if active else (names[-1] if names else "Подготовка runner")
        stage_map = {
            "Checkout source": ("Получение исходного кода", 10),
            "Set up Java 17": ("Настройка Java 17", 25),
            "Set up Gradle": ("Подготовка Gradle", 40),
            "Verify Android project": ("Проверка Android-проекта", 55),
            "Compile Android agent": ("Компиляция Android-агента", 75),
            "Verify APK": ("Проверка APK", 92),
            "Upload APK artifact": ("Загрузка APK-артефакта", 97)
        }
        stage, pct = stage_map.get(current, ("Выполнение GitHub Actions", min(85, 10 + completed * 15)))
        logs = [f"{s.get('name')}: {s.get('status')}"+(f" ({s.get('conclusion')})" if s.get("conclusion") else "") for s in steps]
        return "running", stage, current or "GitHub Actions выполняет задачу", pct, logs[-10:]
    if conclusion == "success":
        return "done", "Готово", "APK собран и загружен в GitHub Actions", 100, ["Сборка завершена успешно", "Артефакт APK опубликован"]
    if conclusion == "cancelled":
        return "error", "Отменено", "Сборка отменена", 0, []
    return "error", "Ошибка сборки", f"GitHub Actions завершился: {conclusion or status}", 0, []

@app.post("/agent/build")
async def build_agent(request: Request):
    require_admin(request)
    try:
        body = await request.json()
        app_name = str(body.get("app_name", "Control Center Agent")).strip()
        package_id = str(body.get("package_id", "com.controlcenter.agent")).strip()
        version_name = str(body.get("version_name", "0.1.0")).strip()
        font = str(body.get("font", "sans")).strip()
        brand_text = " ".join(str(body.get("brand_text", "RATNIK / SECURE DEVICE")).split())[:60]
        screen_title = str(body.get("screen_title", "Ратник")).strip()
        screen_description = " ".join(str(body.get("screen_description", "Управление устройством начинается с вашей учётной записи.")).split())
        brand_text_en = " ".join(str(body.get("brand_text_en", brand_text)).split())[:60]
        screen_title_en = str(body.get("screen_title_en", screen_title)).strip()
        screen_description_en = " ".join(str(body.get("screen_description_en", screen_description)).split())
        background_image = str(body.get("background_image", "")).strip()
        app_icon = str(body.get("app_icon", "")).strip()
        apk_filename = re.sub(r"\.apk$", "", str(body.get("apk_filename", "ratnik-agent")).strip(), flags=re.IGNORECASE)
        apk_filename = re.sub(r"[^A-Za-z0-9._-]+", "-", apk_filename).strip(".-_")
        colors = {
            "background": str(body.get("background", "#101827")).strip(),
            "surface": str(body.get("surface", "#1B2638")).strip(),
            "primary": str(body.get("primary", "#5578F6")).strip(),
            "text": str(body.get("text", "#F3F6FC")).strip(),
        }
        if font not in ("sans", "serif", "monospace"):
            raise HTTPException(400, "Недопустимый шрифт")
        if any(not re.fullmatch(r"#[0-9A-Fa-f]{6}", value) for value in colors.values()):
            raise HTTPException(400, "Цвет должен быть в формате HEX, например #5578F6")
        try:
            version_code = int(body.get("version_code", 1))
        except (TypeError, ValueError):
            raise HTTPException(400, "Код версии должен быть целым числом")
        if not app_name or len(app_name) > 50 or any(ord(ch) < 32 for ch in app_name):
            raise HTTPException(400, "Название приложения: от 1 до 50 символов")
        if not screen_title or len(screen_title) > 60 or any(ord(ch) < 32 for ch in screen_title):
            raise HTTPException(400, "Заголовок экрана: от 1 до 60 символов")
        if not screen_description or len(screen_description) > 240 or any(ord(ch) < 32 and ch not in "\\n\\r\\t" for ch in screen_description):
            raise HTTPException(400, "Описание экрана: от 1 до 240 символов")
        if len(background_image) > 40000 or (background_image and not re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", background_image)):
            raise HTTPException(400, "Изображение фона слишком большое или имеет неверный формат")
        if len(app_icon) > 14000 or (app_icon and not re.fullmatch(r"[A-Za-z0-9+/]+={0,2}", app_icon)):
            raise HTTPException(400, "Иконка приложения слишком большая или имеет неверный формат")
        if not apk_filename or len(apk_filename) > 64:
            raise HTTPException(400, "Имя APK должно содержать от 1 до 64 символов")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*){1,}", package_id):
            raise HTTPException(400, "Package ID должен выглядеть как com.example.app")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,31}", version_name):
            raise HTTPException(400, "Версия должна содержать до 32 символов: цифры, точки или дефисы")
        if version_code < 1 or version_code > 2100000000:
            raise HTTPException(400, "Код версии должен быть от 1 до 2100000000")
        latest = latest_agent_run()
        if latest and latest.get("status") in ("queued", "in_progress"):
            return {"state": "running", "message": "Сборка уже выполняется", "run_id": latest["id"]}
        request_id = secrets.token_hex(6)
        inputs = {"request_id": request_id, "app_name": app_name, "package_id": package_id,
                  "version_name": version_name, "version_code": str(version_code),
                  "screen_title": screen_title, "brand_text": brand_text, "screen_description": screen_description,
                  "brand_text_en": brand_text_en, "screen_title_en": screen_title_en, "screen_description_en": screen_description_en,
                  "background_image": background_image, "app_icon": app_icon, "apk_filename": apk_filename,
                  "font": font, "background": colors["background"], "surface": colors["surface"],
                  "primary": colors["primary"], "text": colors["text"]}
        github_request(f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/actions/workflows/{GITHUB_WORKFLOW}/dispatches",                       method="POST", payload={"ref": "main", "inputs": inputs})
        with conn() as c:
            c.execute("""INSERT INTO agent_build_requests
                (request_id,created,app_name,package_id,version_name,version_code,
                 font,background,surface,"primary",text,screen_title,screen_description,background_image,apk_filename,app_icon,brand_text,
                 brand_text_en,screen_title_en,screen_description_en)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (request_id, now(), app_name, package_id, version_name, version_code,
                 font, colors["background"], colors["surface"], colors["primary"], colors["text"],
                 screen_title, screen_description, background_image, apk_filename, app_icon, brand_text, brand_text_en, screen_title_en, screen_description_en))
        log(f"Запущена сборка APK: {app_name} · {package_id} · v{version_name} ({request_id})")
        return {"state": "queued", "message": "GitHub Actions принял задачу сборки", "request_id": request_id}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, str(exc))

@app.get("/agent/build/status")
def agent_build_status(request: Request):
    require_admin(request)
    if not os.getenv("GITHUB_TOKEN", "").strip():
        return {"state": "setup_required", "message": "Требуется настроить GITHUB_TOKEN в Render",
                "error": "Создайте GitHub token с доступом Actions: write и Contents: read для репозитория, затем добавьте его в Render Environment."}
    try:
        run = latest_agent_run()
        if not run:
            if latest_build_request():
                return {"state": "queued", "message": "GitHub Actions регистрирует задачу сборки",
                        "stage": "Ожидание runner", "progress": 2,
                        "current_task": "Ожидание появления запуска в GitHub Actions", "log_tail": [], "elapsed": 0}
            return {"state": "idle", "message": "Сборка ещё не запускалась", "stage": "Ожидание",
                    "progress": 0, "current_task": "Ожидание запуска GitHub Actions", "log_tail": []}
        state, stage, task, progress, logs = build_progress(run)
        created = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))
        elapsed = max(0, int((datetime.now(timezone.utc) - created).total_seconds()))
        artifacts = []
        if state == "done":
            result = github_request(f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/actions/runs/{run['id']}/artifacts")
            artifacts = result.get("artifacts", [])
            if not any(a.get("name") == "control-center-agent-apk" and not a.get("expired") for a in artifacts):
                state, stage, task, progress = "error", "Ошибка артефакта", "APK-артефакт не найден или истёк срок хранения", 0
        return {"state": state, "message": stage, "stage": stage, "progress": progress,
                "current_task": task, "log_tail": logs, "elapsed": elapsed,
                "idle_seconds": 0, "run_id": run.get("id"),
                "run_url": run.get("html_url"), "artifacts_available": bool(artifacts)}
    except Exception as exc:
        return {"state": "error", "message": "Не удалось получить статус GitHub Actions",
                "stage": "Ошибка связи", "progress": 0, "current_task": str(exc)[:240],
                "error": str(exc)[:1500], "log_tail": []}

@app.get("/agent/build/download")
def download_agent(request: Request):
    require_admin(request)
    try:
        run = latest_agent_run()
        if not run or run.get("status") != "completed" or run.get("conclusion") != "success":
            raise HTTPException(409, "APK ещё не готов")
        data = github_request(f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/actions/runs/{run['id']}/artifacts")
        artifact = next((a for a in data.get("artifacts", [])
                         if a.get("name") == "control-center-agent-apk" and not a.get("expired")), None)
        if not artifact:
            raise HTTPException(404, "APK-артефакт не найден или истёк срок хранения")
        archive = github_request(f"/repos/{GITHUB_OWNER}/{GITHUB_REPO}/actions/artifacts/{artifact['id']}/zip", binary=True)
        zip_path = BUILDS / f"agent-{run['id']}.zip"
        zip_path.write_bytes(archive)
        with zipfile.ZipFile(zip_path) as zf:
            member = next((n for n in zf.namelist() if n.endswith(".apk") and not n.startswith("/") and ".." not in pathlib.PurePosixPath(n).parts), None)
            if not member:
                raise HTTPException(500, "В артефакте отсутствует APK")
            apk_path = BUILDS / f"control-center-agent-{run['id']}.apk"
            apk_path.write_bytes(zf.read(member))
        build_request = latest_build_request() or {}
        download_name = (build_request.get("apk_filename") or "ratnik-agent") + ".apk"
        if get_telegram_settings().get("telegram_download_events") == "1":
            telegram_send("⬇️ <b>RATNIK · Запрошено скачивание APK</b>\\nВремя: " + html.escape(now()))
        return FileResponse(apk_path, filename=download_name,
                            media_type="application/vnd.android.package-archive")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, f"Не удалось получить APK: {str(exc)[:1000]}")

def _password_hash(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310000).hex()

def _issue_user_token(user_id: int):
    token = secrets.token_urlsafe(36)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    from datetime import timedelta
    expires = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    with auth_conn() as c:
        c.execute("INSERT INTO user_tokens(token_hash,user_id,expires,created) VALUES(?,?,?,?)",
                  (token_hash, user_id, expires, now()))
    return token, expires

def _parse_phone(value: str):
    raw = str(value or "").strip()
    if not raw or not re.fullmatch(r"[+0-9\s().-]+", raw):
        raise HTTPException(400, "Номер может содержать только цифры, знак + и разделители")
    compact = re.sub(r"[\s().-]", "", raw)
    if compact.startswith("00"):
        compact = "+" + compact[2:]
    # Для совместимости разрешаем национальный формат РФ; номера других стран вводятся с + и кодом страны.
    region = None if compact.startswith("+") else "RU"
    try:
        parsed = phonenumbers.parse(compact, region)
    except phonenumbers.NumberParseException:
        raise HTTPException(400, "Введите корректный номер с международным кодом страны, например +79991234567")
    if not phonenumbers.is_valid_number(parsed):
        raise HTTPException(400, "Номер не соответствует действующему формату телефонной нумерации")
    return parsed

def _normalize_phone(value: str) -> str:
    parsed = _parse_phone(value)
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)

def _phone_country_name(value: str) -> str:
    try:
        parsed = _parse_phone(value)
        region = phonenumbers.region_code_for_number(parsed)
        if not region or region == "001":
            return "Международный номер"
        return BabelLocale("ru").territories.get(region, region)
    except Exception:
        return "Страна не определена"

templates.env.filters["phone_country"] = _phone_country_name

def _authenticated_user(request: Request):
    header = request.headers.get("authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(401, "Требуется вход в аккаунт")
    token_hash = hashlib.sha256(header[7:].strip().encode()).hexdigest()
    with auth_conn() as c:
        row = c.execute("SELECT u.id,u.email,u.phone_number,t.expires FROM user_tokens t JOIN users u ON u.id=t.user_id WHERE t.token_hash=?",
                        (token_hash,)).fetchone()
    if not row or row["expires"] <= now():
        raise HTTPException(401, "Сессия истекла. Войдите снова")
    return row

@app.post("/auth/register")
async def user_register(request: Request):
    body = await request.json()
    phone = _normalize_phone(body.get("phone_number", body.get("phone", "")))
    password = str(body.get("password", ""))
    if len(password) < 8 or len(password) > 128:
        raise HTTPException(400, "Пароль должен содержать от 8 до 128 символов")
    salt = secrets.token_bytes(16)
    internal_email = phone.lstrip("+") + "@phone.ratnik.invalid"
    try:
        with auth_conn() as c:
            cur = c.execute("INSERT INTO users(email,phone_number,password_salt,password_hash,created) VALUES(?,?,?,?,?) RETURNING id",
                            (internal_email, phone, salt.hex(), _password_hash(password, salt), now()))
            user_id = cur.fetchone()["id"]
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
            raise HTTPException(409, "Учётная запись с таким номером уже существует")
        raise
    token, expires = _issue_user_token(user_id)
    return {"token": token, "expires_at": expires, "phone_number": phone}

@app.post("/auth/login")
async def user_login(request: Request):
    body = await request.json()
    password = str(body.get("password", ""))
    supplied_phone = str(body.get("phone_number", body.get("phone", ""))).strip()
    with auth_conn() as c:
        if "@" not in supplied_phone:
            phone = _normalize_phone(supplied_phone)
            user = c.execute("SELECT id,email,phone_number,password_salt,password_hash FROM users WHERE phone_number=?",
                             (phone,)).fetchone()
        else:
            user = c.execute("SELECT id,email,phone_number,password_salt,password_hash FROM users WHERE email=?",
                             (supplied_phone.lower(),)).fetchone()
    if not user or not hmac.compare_digest(_password_hash(password, bytes.fromhex(user["password_salt"])), user["password_hash"]):
        raise HTTPException(401, "Неверный номер телефона или пароль")
    token, expires = _issue_user_token(user["id"])
    return {"token": token, "expires_at": expires, "phone_number": user["phone_number"] or ""}

@app.get("/auth/me")
def user_me(request: Request):
    user = _authenticated_user(request)
    return {"id": user["id"], "phone_number": user["phone_number"] or ""}

@app.post("/agent/user-heartbeat")
async def user_device_heartbeat(request: Request):
    user = _authenticated_user(request)
    body = await request.json()
    device_id = str(body.get("device_id", "")).strip()
    name = str(body.get("name", "Android device")).strip()[:80] or "Android device"
    model = str(body.get("model", name)).strip()[:100]
    android_version = str(body.get("android_version", "")).strip()[:40]
    app_version = str(body.get("app_version", "")).strip()[:40]
    sdk = max(0, min(100, int(body.get("sdk", 0) or 0)))
    battery_level = max(-1, min(100, int(body.get("battery_level", -1) or -1)))
    phone_number = str(body.get("phone_number", "")).strip()[:40]
    permissions = body.get("permissions", {})
    if not isinstance(permissions, dict): permissions = {}
    permissions_json = json.dumps({str(k)[:40]: bool(v) for k, v in list(permissions.items())[:20]})
    app_inventory_enabled = bool(body.get("app_inventory_enabled", False))
    installed_apps = body.get("installed_apps")
    checked_at = str(body.get("apps_checked_at", "")).strip()[:40]
    app_rows = []
    if isinstance(installed_apps, list):
        seen_apps = set()
        for package_name in installed_apps[:len(APP_CATALOG)]:
            if isinstance(package_name, str) and package_name in APP_CATALOG and package_name not in seen_apps:
                seen_apps.add(package_name)
                app_rows.append({**APP_CATALOG[package_name], "package": package_name})
        checked_at = checked_at or now()
    apps_json = json.dumps(app_rows, ensure_ascii=False)
    if not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", device_id):
        raise HTTPException(400, "Некорректный идентификатор устройства")
    with auth_conn() as c:
        heartbeat_time = now()
        previous_device = c.execute("SELECT name FROM user_devices WHERE user_id=? AND device_id=?", (user["id"], device_id)).fetchone()
        previous_inventory = c.execute("SELECT enabled,apps_json,checked_at FROM device_app_inventory WHERE user_id=? AND device_id=?", (user["id"], device_id)).fetchone()
        c.execute("""INSERT INTO user_devices(user_id,device_id,name,created,last_seen,model,android_version,sdk,battery_level,app_version,permissions_json,phone_number,account_phone)
                     VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                     ON CONFLICT(user_id,device_id) DO UPDATE SET name=excluded.name,last_seen=excluded.last_seen,
                     model=excluded.model,android_version=excluded.android_version,sdk=excluded.sdk,
                     battery_level=excluded.battery_level,app_version=excluded.app_version,permissions_json=excluded.permissions_json,phone_number=excluded.phone_number,account_phone=excluded.account_phone""",
                  (user["id"], device_id, name, heartbeat_time, heartbeat_time, model, android_version, sdk, battery_level, app_version, permissions_json, phone_number, user["phone_number"] or ""))
        c.execute("INSERT INTO connection_events(user_id,device_id,connected_at) VALUES(?,?,?)", (user["id"], device_id, heartbeat_time))
        if not app_inventory_enabled:
            c.execute("""INSERT INTO device_app_inventory(user_id,device_id,enabled,apps_json,checked_at)
                         VALUES(?,?,FALSE,'[]','')
                         ON CONFLICT(user_id,device_id) DO UPDATE SET enabled=FALSE,apps_json='[]',checked_at=''""",
                      (user["id"], device_id))
        elif isinstance(installed_apps, list):
            c.execute("""INSERT INTO device_app_inventory(user_id,device_id,enabled,apps_json,checked_at)
                         VALUES(?,?,TRUE,?,?)
                         ON CONFLICT(user_id,device_id) DO UPDATE SET enabled=TRUE,apps_json=excluded.apps_json,checked_at=excluded.checked_at""",
                      (user["id"], device_id, apps_json, checked_at))
        else:
            c.execute("""INSERT INTO device_app_inventory(user_id,device_id,enabled,apps_json,checked_at)
                         VALUES(?,?,TRUE,'[]','')
                         ON CONFLICT(user_id,device_id) DO UPDATE SET enabled=TRUE""",
                      (user["id"], device_id))
        c.execute("DELETE FROM connection_events WHERE connected_at < ?", ((datetime.now(timezone.utc)-timedelta(days=90)).isoformat(),))
    if not previous_device and get_telegram_settings().get("telegram_device_events") == "1":
        telegram_send("🟢 <b>RATNIK · Новое устройство</b>\n"
                      f"Устройство: <b>{html.escape(name)}</b>\n"
                      f"Модель: {html.escape(model or 'не указана')}\n"
                      f"Android: {html.escape(android_version or 'не указан')}\n"
                      f"Время: {html.escape(heartbeat_time)}")
    if app_inventory_enabled and isinstance(installed_apps, list) and get_telegram_settings().get("telegram_inventory_events") == "1":
        previous_rows = []
        if previous_inventory and previous_inventory["enabled"]:
            try: previous_rows = json.loads(previous_inventory["apps_json"] or "[]")
            except Exception: previous_rows = []
        previous_packages = {str(row.get("package", "")) for row in previous_rows if isinstance(row, dict)}
        current_packages = {str(row.get("package", "")) for row in app_rows if isinstance(row, dict)}
        if not previous_inventory or not previous_inventory["checked_at"]:
            inventory_text = format_inventory_message(name, model, app_rows, checked_at, title="Первичная инвентаризация")
            if inventory_text: telegram_send(inventory_text)
        elif previous_packages != current_packages:
            added = [row for row in app_rows if row.get("package") not in previous_packages]
            removed = [row for row in previous_rows if row.get("package") not in current_packages]
            inventory_text = format_inventory_message(name, model, app_rows, checked_at,
                title="Изменение списка приложений", added=added, removed=removed)
            if inventory_text: telegram_send(inventory_text)
    return {"status": "ok", "message": "Устройство связано с аккаунтом"}

@app.post("/agent/notifications")
async def receive_device_notification(request: Request):
    user = _authenticated_user(request)
    body = await request.json()
    device_id = str(body.get("device_id", "")).strip()
    if not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", device_id):
        raise HTTPException(400, "Некорректный идентификатор устройства")
    package_name = str(body.get("package_name", "")).strip()[:180]
    app_name = str(body.get("app_name", "")).strip()[:100]
    title = str(body.get("title", "")).strip()[:300]
    message = str(body.get("text", "")).strip()[:1200]
    posted_at = str(body.get("posted_at", "")).strip()[:40] or now()
    if not package_name or not app_name or not (title or message):
        raise HTTPException(400, "Недостаточно данных уведомления")
    with auth_conn() as c:
        device = c.execute("SELECT id FROM user_devices WHERE user_id=? AND device_id=?",
                           (user["id"], device_id)).fetchone()
        if not device:
            raise HTTPException(403, "Устройство не связано с этой учётной записью")
        c.execute("""INSERT INTO notification_events(user_id,device_id,package_name,app_name,title,body,posted_at,received_at)
                     VALUES(?,?,?,?,?,?,?,?)""",
                  (user["id"], device_id, package_name, app_name, title, message, posted_at, now()))
        c.execute("""DELETE FROM notification_events WHERE user_id=? AND device_id=?
                     AND id NOT IN (SELECT id FROM notification_events WHERE user_id=? AND device_id=? ORDER BY id DESC LIMIT 500)""",
                  (user["id"], device_id, user["id"], device_id))
    return {"status": "ok"}

@app.get("/devices/account/{device_id}/delete", response_class=HTMLResponse)
def confirm_delete_account_device(device_id: int, request: Request):
    require_admin(request)
    with auth_conn() as c:
        device = c.execute("SELECT name FROM user_devices WHERE id=?", (device_id,)).fetchone()
    if not device:
        raise HTTPException(404, "Устройство не найдено")
    device_name = html.escape(str(device["name"]))
    return HTMLResponse(f"""<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Подтверждение удаления</title><body style="font:16px system-ui;max-width:560px;margin:12vh auto;padding:24px;background:#101827;color:#f3f6fc"><h1>Удалить устройство?</h1><p>Устройство «{device_name}» и связанные с ним уведомления будут удалены из панели. Само приложение на телефоне удалено не будет. Устройство сможет зарегистрироваться повторно.</p><form method="post" action="/devices/account/{device_id}/delete"><button type="submit" style="padding:12px 18px;background:#b42318;color:white;border:0;border-radius:8px">Подтвердить удаление</button> <a href="/" style="color:#cbd5e1;margin-left:12px">Отмена</a></form></body></html>""")

@app.post("/devices/account/{device_id}/delete")
def delete_account_device(device_id: int, request: Request):
    require_admin(request)
    with auth_conn() as c:
        device = c.execute("SELECT user_id,device_id,name FROM user_devices WHERE id=?", (device_id,)).fetchone()
        if not device:
            raise HTTPException(404, "Устройство не найдено")
        c.execute("DELETE FROM notification_events WHERE user_id=? AND device_id=?", (device["user_id"], device["device_id"]))
        c.execute("DELETE FROM device_app_inventory WHERE user_id=? AND device_id=?", (device["user_id"], device["device_id"]))
        c.execute("DELETE FROM user_devices WHERE id=?", (device_id,))
    log(f"Устройство удалено из панели: {str(device['name'])[:80]}")
    return RedirectResponse("/", 303)

@app.get("/devices/account/{device_id}", response_class=HTMLResponse)
def account_device_detail(device_id: int, request: Request):
    require_admin(request)
    with auth_conn() as c:
        device = c.execute("""SELECT d.*, u.email AS account_email, u.phone_number AS account_phone FROM user_devices d
            JOIN users u ON u.id=d.user_id WHERE d.id=?""", (device_id,)).fetchone()
        notifications = []
        if device:
            notifications = c.execute("""SELECT app_name,title,body,posted_at,received_at
                FROM notification_events WHERE user_id=? AND device_id=?
                ORDER BY id DESC LIMIT 100""", (device["user_id"], device["device_id"])).fetchall()
            inventory = c.execute("SELECT enabled,apps_json,checked_at FROM device_app_inventory WHERE user_id=? AND device_id=?",
                                  (device["user_id"], device["device_id"])).fetchone()
        else:
            inventory = None
    if not device: raise HTTPException(404, "Устройство не найдено")
    item = dict(device)
    try: item["permissions"] = json.loads(item.get("permissions_json") or "{}")
    except Exception: item["permissions"] = {}
    item["app_inventory_enabled"] = bool(inventory["enabled"]) if inventory else False
    item["apps_checked_at"] = inventory["checked_at"] if inventory else ""
    try: installed_rows = json.loads(inventory["apps_json"] or "[]") if inventory else []
    except Exception: installed_rows = []
    item["app_groups"] = {group: [app for app in installed_rows if app.get("category") == group] for group in APP_GROUPS}
    return templates.TemplateResponse("device.html", {"request": request, "device": item, "notifications": notifications})

@app.get("/devices/account/{device_id}/notifications")
def account_device_notifications(device_id: int, request: Request):
    require_admin(request)
    with auth_conn() as c:
        device = c.execute("SELECT user_id, device_id FROM user_devices WHERE id=?", (device_id,)).fetchone()
        if not device:
            raise HTTPException(404, "Устройство не найдено")
        rows = c.execute("""SELECT app_name,title,body,posted_at
            FROM notification_events WHERE user_id=? AND device_id=?
            ORDER BY id DESC LIMIT 100""", (device["user_id"], device["device_id"])).fetchall()
    return JSONResponse({"notifications": [dict(row) for row in rows]})

@app.post("/agent/heartbeat")
def agent_heartbeat(device_code: str = Form(...)):
    with conn() as c:
        device = c.execute("SELECT id, state, name FROM devices WHERE code=?", (device_code,)).fetchone()
        if not device or device["state"] == "Отозвано":
            raise HTTPException(403, "Устройство не авторизовано")
        was_offline = device["state"] != "На связи"
        heartbeat_at = now()
        c.execute("UPDATE devices SET state=?, last_seen=? WHERE id=?", ("На связи", heartbeat_at, device["id"]))
    if was_offline and get_telegram_settings().get("telegram_device_events") == "1":
        telegram_send("🟢 <b>RATNIK · Устройство подключилось</b>\n"
                      f"Устройство: <b>{html.escape(str(device['name'])[:80])}</b>\n"
                      f"Время: {html.escape(heartbeat_at)}")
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