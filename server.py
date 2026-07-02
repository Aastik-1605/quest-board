from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import random
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("QUESTBOARD_DB", BASE_DIR / "questboard.db")).resolve()
XP_PER_LEVEL = 100
UNLOCK_SESSIONS: dict[str, bool] = {}
DEFAULT_USER_ID: int | None = None


REWARDS = [
    ("Creative", "Sketch something", 5, "standard"),
    ("Creative", "Write something", 5, "standard"),
    ("Creative", "Learn a new recipe and cook", 10, "standard"),
    ("Creative", "Photography walk", 20, "standard"),
    ("Creative", "Build something small", 40, "standard"),
    ("Creative", "Buy art supplies", 250, "standard"),
    ("Creative", "Start a new creative project", 400, "standard"),
    ("Relaxing", "Sit outside with coffee or tea", 15, "standard"),
    ("Relaxing", "Long walk", 30, "standard"),
    ("Relaxing", "Listen to rain or music for 20 min", 20, "standard"),
    ("Relaxing", "Guided meditation", 15, "standard"),
    ("Relaxing", "Watch sunset or sunrise", 25, "standard"),
    ("Relaxing", "Visit a quiet cafe", 150, "standard"),
    ("Relaxing", "Spa or self-care evening", 300, "standard"),
    ("Gaming", "Chess - 1 game", 25, "standard"),
    ("Gaming", "Chess - 3 games", 50, "standard"),
    ("Gaming", "FIFA Mobile - 1 match", 100, "standard"),
    ("Gaming", "PC game - 30 min", 200, "standard"),
    ("Gaming", "PC game - 90 min", 500, "standard"),
    ("Gaming", "Buy a new game", 1200, "standard"),
    ("Food", "Ice cream", 100, "standard"),
    ("Food", "Favorite coffee", 120, "standard"),
    ("Food", "Milkshake", 150, "standard"),
    ("Food", "Dessert", 180, "standard"),
    ("Food", "Burger or pizza", 300, "standard"),
    ("Food", "Treat meal", 600, "standard"),
    ("Food", "Junk food day", 1000, "standard"),
    ("Entertainment", "Podcast", 200, "standard"),
    ("Entertainment", "YouTube - 30 min", 200, "standard"),
    ("Entertainment", "YouTube - 1 hour", 400, "standard"),
    ("Entertainment", "Watch one TV episode", 250, "standard"),
    ("Entertainment", "Watch a movie", 450, "standard"),
    ("Entertainment", "Movie and snacks", 600, "standard"),
    ("Entertainment", "Netflix binge night", 900, "standard"),
    ("Shopping", "Buy Rs 100 worth of something", 200, "standard"),
    ("Shopping", "Buy a book", 400, "standard"),
    ("Shopping", "Buy gym accessory", 500, "standard"),
    ("Shopping", "Buy gadget accessory", 700, "standard"),
    ("Shopping", "Buy Amazon voucher", 1000, "standard"),
    ("Shopping", "Buy clothing", 1500, "standard"),
    ("Experiences", "Cafe visit", 200, "standard"),
    ("Experiences", "Museum or art gallery", 300, "standard"),
    ("Experiences", "Bowling", 450, "standard"),
    ("Experiences", "Go-karting", 700, "standard"),
    ("Experiences", "Trip unlocked", 800, "standard"),
    ("Experiences", "Weekend getaway", 2000, "standard"),
    ("Sports", "Football with friends", 250, "standard"),
    ("Sports", "Swimming", 250, "standard"),
    ("Sports", "Badminton", 200, "standard"),
    ("Sports", "Cricket", 250, "standard"),
    ("Sports", "Cycling adventure", 250, "standard"),
    ("Sports", "Hiking", 600, "standard"),
    ("Learning", "Buy a new book", 500, "standard"),
    ("Learning", "Buy a course", 1200, "standard"),
    ("Learning", "Visit a bookstore", 250, "standard"),
    ("Learning", "Try a new AI tool", 150, "standard"),
    ("Learning", "Read fiction for 45 min", 120, "standard"),
    ("Mystery", "Mystery reward box", 250, "mystery_box"),
    ("Mystery", "Spin reward wheel", 300, "reward_wheel"),
    ("Mystery", "Lucky draw", 500, "lucky_draw"),
    ("Mystery", "Double XP day token", 700, "double_xp"),
    ("Permanent Perks", "Skip one household chore", 250, "standard"),
    ("Permanent Perks", "One guilt-free rest evening", 500, "standard"),
    ("Permanent Perks", "Tomorrow at 80 percent intensity", 1000, "standard"),
    ("Permanent Perks", "Buy something under monthly budget", 1500, "standard"),
    ("Permanent Perks", "Plan a day trip", 3000, "standard"),
    ("Permanent Perks", "Weekend getaway", 5000, "standard"),
    ("Premium", "Take the entire evening off", 1200, "standard"),
    ("Premium", "Buy something you have wanted", 1800, "standard"),
    ("Premium", "Day trip", 2500, "standard"),
    ("Premium", "Weekend vacation", 5000, "standard"),
]

MYSTERY_PRIZES = [
    "Favorite dessert",
    "Movie night",
    "Rs 200 shopping budget",
    "Free gaming session",
    "Cafe visit",
    "Ice cream",
    "75 bonus XP",
    "Rest evening",
]

WHEEL_PRIZES = [
    "Bank 100 bonus XP",
    "Reduce weekly boss HP by 20",
    "Unlock a 20 minute guilt-free break",
    "Get 50 coins",
    "Discount your next reward by 100 XP",
]


def today_key() -> str:
    return date.today().isoformat()


def week_key() -> str:
    year, week, _ = date.today().isocalendar()
    return f"{year}-W{week:02d}"


def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def execute(sql: str, params: tuple = ()) -> sqlite3.Cursor:
    con = db()
    try:
        cur = con.execute(sql, params)
        con.commit()
        return cur
    finally:
        con.close()


def hash_password(password: str, salt: bytes | None = None) -> tuple[str, str]:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 180_000)
    return base64.b64encode(salt).decode("ascii"), base64.b64encode(digest).decode("ascii")


def verify_password(password: str, salt_b64: str, expected_b64: str) -> bool:
    salt = base64.b64decode(salt_b64.encode("ascii"))
    _, actual_b64 = hash_password(password, salt)
    return hmac.compare_digest(actual_b64, expected_b64)


def init_db() -> None:
    con = db()
    con.executescript(
        """
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            theme TEXT NOT NULL DEFAULT 'light',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS profile (
            user_id INTEGER PRIMARY KEY,
            lifetime_xp INTEGER NOT NULL DEFAULT 70,
            spendable_xp INTEGER NOT NULL DEFAULT 70,
            coins INTEGER NOT NULL DEFAULT 18,
            boss_week TEXT NOT NULL,
            boss_hp INTEGER NOT NULL DEFAULT 100,
            boss_max INTEGER NOT NULL DEFAULT 100,
            boss_defeated INTEGER NOT NULL DEFAULT 0,
            defeated_count INTEGER NOT NULL DEFAULT 0,
            double_xp_until TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            area TEXT NOT NULL,
            target INTEGER NOT NULL,
            created_on TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            goal_id INTEGER,
            difficulty INTEGER NOT NULL,
            priority INTEGER NOT NULL,
            estimate INTEGER NOT NULL,
            created_on TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0,
            completed_on TEXT,
            earned_xp INTEGER NOT NULL DEFAULT 0,
            boss_damage INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(goal_id) REFERENCES goals(id)
        );
        CREATE TABLE IF NOT EXISTS rewards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            cost INTEGER NOT NULL,
            kind TEXT NOT NULL DEFAULT 'standard',
            active INTEGER NOT NULL DEFAULT 1,
            UNIQUE(category, title)
        );
        CREATE TABLE IF NOT EXISTS purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            reward_id INTEGER,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            cost INTEGER NOT NULL,
            purchased_at TEXT NOT NULL,
            note TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(reward_id) REFERENCES rewards(id)
        );
        CREATE TABLE IF NOT EXISTS lock_settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            pin_hash TEXT,
            salt TEXT,
            updated_at TEXT
        );
        """
    )
    con.executemany(
        "INSERT OR IGNORE INTO rewards (category, title, cost, kind) VALUES (?, ?, ?, ?)",
        REWARDS,
    )
    con.execute(
        "INSERT OR IGNORE INTO lock_settings (id, pin_hash, salt, updated_at) VALUES (1, NULL, NULL, NULL)"
    )
    con.commit()
    con.close()


def pin_is_configured() -> bool:
    con = db()
    row = con.execute("SELECT pin_hash FROM lock_settings WHERE id = 1").fetchone()
    con.close()
    return bool(row and row["pin_hash"])


def has_profile(user_id: int) -> bool:
    con = db()
    row = con.execute("SELECT 1 FROM profile WHERE user_id = ?", (user_id,)).fetchone()
    con.close()
    return row is not None


def ensure_default_user() -> int:
    """Quest Board is a single-player local app. Reuse the first user row
    (created by an older version of this app) or create one silently so the
    rest of the schema (profile, goals, tasks) keeps working without anyone
    having to sign up or log in."""
    con = db()
    row = con.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()
    if row:
        user_id = row["id"]
        con.close()
    else:
        salt, hashed = hash_password(secrets.token_urlsafe(16))
        cur = con.execute(
            "INSERT INTO users (username, password_hash, salt, created_at) VALUES (?, ?, ?, ?)",
            ("player", hashed, salt, datetime.now().isoformat(timespec="seconds")),
        )
        user_id = cur.lastrowid
        con.commit()
        con.close()
    if not has_profile(user_id):
        create_profile(user_id)
    return user_id


def create_profile(user_id: int) -> None:
    con = db()
    con.execute(
        """
        INSERT INTO profile (user_id, lifetime_xp, spendable_xp, coins, boss_week, boss_hp, boss_max)
        VALUES (?, 70, 70, 18, ?, 100, 100)
        """,
        (user_id, week_key()),
    )
    goals = [
        (user_id, "Build a healthier daily routine", "Health", 24, today_key()),
        (user_id, "Ship a portfolio project", "Career", 18, today_key()),
    ]
    con.executemany(
        "INSERT INTO goals (user_id, title, area, target, created_on) VALUES (?, ?, ?, ?, ?)",
        goals,
    )
    health = con.execute("SELECT id FROM goals WHERE user_id = ? AND area = 'Health'", (user_id,)).fetchone()[0]
    career = con.execute("SELECT id FROM goals WHERE user_id = ? AND area = 'Career'", (user_id,)).fetchone()[0]
    con.executemany(
        """
        INSERT INTO tasks
        (user_id, title, goal_id, difficulty, priority, estimate, created_on, done, completed_on, earned_xp, boss_damage)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            (user_id, "Take a 25 minute walk", health, 1, 1, 25, today_key(), 1, today_key(), 35, 14),
            (user_id, "Outline the next portfolio feature", career, 2, 2, 45, today_key(), 0, None, 0, 0),
            (user_id, "Read for 20 minutes", None, 1, 0, 20, today_key(), 0, None, 0, 0),
        ],
    )
    con.execute("UPDATE profile SET boss_hp = MAX(0, boss_hp - 14) WHERE user_id = ?", (user_id,))
    con.commit()
    con.close()


def ensure_boss(user_id: int) -> None:
    con = db()
    profile = con.execute("SELECT * FROM profile WHERE user_id = ?", (user_id,)).fetchone()
    current_week = week_key()
    if profile and profile["boss_week"] != current_week:
        level = profile["lifetime_xp"] // XP_PER_LEVEL + 1
        boss_max = min(300, 90 + level * 12)
        con.execute(
            """
            UPDATE profile
            SET boss_week = ?, boss_hp = ?, boss_max = ?, boss_defeated = 0
            WHERE user_id = ?
            """,
            (current_week, boss_max, boss_max, user_id),
        )
        con.commit()
    con.close()


def task_reward(task: dict, profile: sqlite3.Row | dict | None = None) -> int:
    base = int(task["difficulty"]) * 25 + int(task["priority"]) * 10
    if profile and profile["double_xp_until"] and profile["double_xp_until"] >= today_key():
        return base * 2
    return base


def task_damage(task: dict) -> int:
    return 8 + int(task["difficulty"]) * 7 + int(task["priority"]) * 3


def complete_task(user_id: int, task_id: int) -> None:
    con = db()
    task = con.execute("SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)).fetchone()
    profile = con.execute("SELECT * FROM profile WHERE user_id = ?", (user_id,)).fetchone()
    if not task or task["done"]:
        con.close()
        return
    reward = task_reward(task, profile)
    damage = task_damage(task)
    con.execute(
        """
        UPDATE tasks
        SET done = 1, completed_on = ?, earned_xp = ?, boss_damage = ?
        WHERE id = ? AND user_id = ?
        """,
        (today_key(), reward, damage, task_id, user_id),
    )
    boss_hp = max(0, int(profile["boss_hp"]) - damage)
    defeated_now = boss_hp == 0 and not profile["boss_defeated"]
    bonus_xp = 120 if defeated_now else 0
    bonus_coins = 40 if defeated_now else 0
    con.execute(
        """
        UPDATE profile
        SET lifetime_xp = lifetime_xp + ?,
            spendable_xp = spendable_xp + ?,
            coins = coins + ?,
            boss_hp = ?,
            boss_defeated = CASE WHEN ? THEN 1 ELSE boss_defeated END,
            defeated_count = defeated_count + CASE WHEN ? THEN 1 ELSE 0 END
        WHERE user_id = ?
        """,
        (reward + bonus_xp, reward + bonus_xp, int(task["difficulty"]) * 5 + bonus_coins, boss_hp, defeated_now, defeated_now, user_id),
    )
    if defeated_now:
        con.execute(
            """
            INSERT INTO purchases (user_id, reward_id, title, category, cost, purchased_at, note)
            VALUES (?, NULL, 'Weekly boss victory chest', 'Bonus', 0, ?, 'Boss defeated: +120 XP and +40 coins')
            """,
            (user_id, datetime.now().isoformat(timespec="seconds")),
        )
    con.commit()
    con.close()


def reopen_task(user_id: int, task_id: int) -> None:
    con = db()
    task = con.execute("SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)).fetchone()
    if not task or not task["done"]:
        con.close()
        return
    con.execute(
        """
        UPDATE profile
        SET lifetime_xp = MAX(0, lifetime_xp - ?),
            spendable_xp = MAX(0, spendable_xp - ?),
            coins = MAX(0, coins - ?),
            boss_hp = MIN(boss_max, boss_hp + ?)
        WHERE user_id = ?
        """,
        (task["earned_xp"], task["earned_xp"], int(task["difficulty"]) * 5, task["boss_damage"], user_id),
    )
    con.execute(
        """
        UPDATE tasks
        SET done = 0, completed_on = NULL, earned_xp = 0, boss_damage = 0
        WHERE id = ? AND user_id = ?
        """,
        (task_id, user_id),
    )
    con.commit()
    con.close()


def cleanup_old_purchases(user_id: int) -> None:
    """Recent Loot only shows what was claimed today. Anything claimed on a
    previous day is cleared out automatically the next time state is read."""
    execute(
        "DELETE FROM purchases WHERE user_id = ? AND substr(purchased_at, 1, 10) != ?",
        (user_id, today_key()),
    )


def get_state(user_id: int) -> dict:
    ensure_boss(user_id)
    cleanup_old_purchases(user_id)
    con = db()
    user = con.execute("SELECT id, username, theme FROM users WHERE id = ?", (user_id,)).fetchone()
    profile = con.execute("SELECT * FROM profile WHERE user_id = ?", (user_id,)).fetchone()
    goals = [dict(row) for row in con.execute("SELECT * FROM goals WHERE user_id = ? ORDER BY id DESC", (user_id,))]
    tasks = [dict(row) for row in con.execute("SELECT * FROM tasks WHERE user_id = ? ORDER BY done ASC, priority DESC, difficulty DESC, id DESC", (user_id,))]
    rewards = [dict(row) for row in con.execute("SELECT * FROM rewards WHERE active = 1 ORDER BY category, cost, title")]
    purchases = [
        dict(row)
        for row in con.execute(
            "SELECT * FROM purchases WHERE user_id = ? ORDER BY id DESC LIMIT 12",
            (user_id,),
        )
    ]
    con.close()

    completed_dates: dict[str, int] = {}
    for task in tasks:
        if task["done"] and task["completed_on"]:
            completed_dates[task["completed_on"]] = completed_dates.get(task["completed_on"], 0) + 1

    streak = 0
    cursor = date.today()
    while completed_dates.get(cursor.isoformat(), 0) > 0:
        streak += 1
        cursor -= timedelta(days=1)

    week_start = date.today() - timedelta(days=date.today().weekday())
    weekly_done = sum(
        1
        for task in tasks
        if task["done"] and task["completed_on"] and date.fromisoformat(task["completed_on"]) >= week_start
    )
    today_done = completed_dates.get(today_key(), 0)
    today_total = sum(1 for task in tasks if task["created_on"] == today_key()) or today_done + sum(1 for task in tasks if not task["done"])
    focus_score = round((today_done / today_total) * 100) if today_total else 0

    progress = {}
    for goal in goals:
        done = sum(1 for task in tasks if task["goal_id"] == goal["id"] and task["done"])
        progress[str(goal["id"])] = {
            "done": done,
            "target": goal["target"],
            "percent": min(100, round((done / goal["target"]) * 100)),
        }

    boss_percent = round(((profile["boss_max"] - profile["boss_hp"]) / profile["boss_max"]) * 100)
    state = {
        "user": dict(user),
        "profile": dict(profile),
        "stats": {
            "level": profile["lifetime_xp"] // XP_PER_LEVEL + 1,
            "levelXp": profile["lifetime_xp"] % XP_PER_LEVEL,
            "nextLevel": XP_PER_LEVEL - (profile["lifetime_xp"] % XP_PER_LEVEL),
            "streak": streak,
            "todayDone": today_done,
            "focusScore": focus_score,
            "weeklyDone": weekly_done,
            "completedDates": completed_dates,
        },
        "boss": {
            "name": "The Drift",
            "subtitle": "A weekly boss that feeds on skipped tasks.",
            "hp": profile["boss_hp"],
            "max": profile["boss_max"],
            "percent": boss_percent,
            "defeated": bool(profile["boss_defeated"]),
            "week": profile["boss_week"],
        },
        "goals": goals,
        "goalProgress": progress,
        "tasks": tasks,
        "rewards": rewards,
        "purchases": purchases,
        "today": today_key(),
    }
    return state


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE_DIR), **kwargs)

    def log_message(self, format: str, *args) -> None:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {format % args}")

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def send_json(self, data: dict, status: int = 200) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def current_unlock_token(self) -> str | None:
        cookie = self.headers.get("Cookie", "")
        for part in cookie.split(";"):
            name, _, value = part.strip().partition("=")
            if name == "qb_unlock":
                return value
        return None

    def is_unlocked(self) -> bool:
        token = self.current_unlock_token()
        return token is not None and UNLOCK_SESSIONS.get(token, False)

    def require_unlocked(self) -> bool:
        if not self.is_unlocked():
            self.send_json({"error": "Locked"}, HTTPStatus.UNAUTHORIZED)
            return False
        return True

    def is_https(self) -> bool:
        # Render (and most PaaS hosts) terminate TLS at a proxy and forward
        # plain HTTP internally, flagging the original protocol in this header.
        return self.headers.get("X-Forwarded-Proto", "").lower() == "https"

    def cookie_security_flags(self) -> str:
        return "; Secure" if self.is_https() else ""

    def set_unlock_session(self) -> None:
        token = secrets.token_urlsafe(32)
        UNLOCK_SESSIONS[token] = True
        self.send_header(
            "Set-Cookie",
            f"qb_unlock={token}; HttpOnly; SameSite=Lax; Path=/{self.cookie_security_flags()}",
        )

    def clear_unlock_session(self) -> None:
        token = self.current_unlock_token()
        if token:
            UNLOCK_SESSIONS.pop(token, None)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/status":
            self.send_json({"pinConfigured": pin_is_configured(), "unlocked": self.is_unlocked()})
            return
        if path == "/api/state":
            if not self.require_unlocked():
                return
            self.send_json(get_state(DEFAULT_USER_ID))
            return
        if path.startswith("/api/"):
            self.send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            return
        return super().do_GET()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        data = self.read_json()
        if path == "/api/setup-pin":
            if pin_is_configured():
                self.send_json({"error": "A PIN is already set"}, HTTPStatus.CONFLICT)
                return
            pin = str(data.get("pin", ""))
            if len(pin) < 4:
                self.send_json({"error": "Use a PIN or password with at least 4 characters"}, HTTPStatus.BAD_REQUEST)
                return
            salt, hashed = hash_password(pin)
            execute(
                "UPDATE lock_settings SET pin_hash = ?, salt = ?, updated_at = ? WHERE id = 1",
                (hashed, salt, datetime.now().isoformat(timespec="seconds")),
            )
            body = json.dumps({"ok": True}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.set_unlock_session()
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/unlock":
            pin = str(data.get("pin", ""))
            con = db()
            row = con.execute("SELECT pin_hash, salt FROM lock_settings WHERE id = 1").fetchone()
            con.close()
            if not row or not row["pin_hash"] or not verify_password(pin, row["salt"], row["pin_hash"]):
                self.send_json({"error": "Incorrect PIN"}, HTTPStatus.UNAUTHORIZED)
                return
            body = json.dumps({"ok": True}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.set_unlock_session()
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/lock":
            self.clear_unlock_session()
            self.send_response(200)
            self.send_header(
                "Set-Cookie",
                f"qb_unlock=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0{self.cookie_security_flags()}",
            )
            self.send_header("Content-Type", "application/json; charset=utf-8")
            body = b'{"ok": true}'
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if not self.require_unlocked():
            return
        user_id = DEFAULT_USER_ID

        if path == "/api/goals":
            title = str(data.get("title", "")).strip()
            area = str(data.get("area", "Personal")).strip()
            target = max(1, min(100, int(data.get("target", 20))))
            if not title:
                self.send_json({"error": "Goal title is required"}, HTTPStatus.BAD_REQUEST)
                return
            execute(
                "INSERT INTO goals (user_id, title, area, target, created_on) VALUES (?, ?, ?, ?, ?)",
                (user_id, title, area, target, today_key()),
            )
            self.send_json(get_state(user_id))
            return
        if path == "/api/tasks":
            title = str(data.get("title", "")).strip()
            if not title:
                self.send_json({"error": "Task title is required"}, HTTPStatus.BAD_REQUEST)
                return
            goal_id = data.get("goal_id") or None
            execute(
                """
                INSERT INTO tasks (user_id, title, goal_id, difficulty, priority, estimate, created_on)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    title,
                    goal_id,
                    max(1, min(3, int(data.get("difficulty", 1)))),
                    max(0, min(2, int(data.get("priority", 1)))),
                    max(5, min(240, int(data.get("estimate", 25)))),
                    today_key(),
                ),
            )
            self.send_json(get_state(user_id))
            return
        if path.startswith("/api/tasks/") and path.endswith("/toggle"):
            task_id = int(path.split("/")[3])
            con = db()
            task = con.execute("SELECT done FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)).fetchone()
            con.close()
            if task and task["done"]:
                reopen_task(user_id, task_id)
            else:
                complete_task(user_id, task_id)
            self.send_json(get_state(user_id))
            return
        if path.startswith("/api/rewards/") and path.endswith("/buy"):
            reward_id = int(path.split("/")[3])
            self.buy_reward(user_id, reward_id)
            return
        if path == "/api/settings/theme":
            theme = "dark" if data.get("theme") == "dark" else "light"
            execute("UPDATE users SET theme = ? WHERE id = ?", (theme, user_id))
            self.send_json(get_state(user_id))
            return
        self.send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    def buy_reward(self, user_id: int, reward_id: int) -> None:
        con = db()
        reward = con.execute("SELECT * FROM rewards WHERE id = ? AND active = 1", (reward_id,)).fetchone()
        profile = con.execute("SELECT * FROM profile WHERE user_id = ?", (user_id,)).fetchone()
        if not reward:
            con.close()
            self.send_json({"error": "Reward not found"}, HTTPStatus.NOT_FOUND)
            return
        if profile["spendable_xp"] < reward["cost"]:
            con.close()
            self.send_json({"error": "Not enough spendable XP"}, HTTPStatus.BAD_REQUEST)
            return

        note = "Purchased"
        bonus_xp = 0
        bonus_coins = 0
        boss_damage = 0
        double_until = None
        if reward["kind"] == "mystery_box":
            prize = random.choice(MYSTERY_PRIZES)
            note = f"Mystery prize: {prize}"
            if prize == "75 bonus XP":
                bonus_xp = 75
        elif reward["kind"] == "reward_wheel":
            prize = random.choice(WHEEL_PRIZES)
            note = f"Wheel result: {prize}"
            if "100 bonus XP" in prize:
                bonus_xp = 100
            elif "boss HP" in prize:
                boss_damage = 20
            elif "50 coins" in prize:
                bonus_coins = 50
        elif reward["kind"] == "lucky_draw":
            prize = random.choice(MYSTERY_PRIZES + WHEEL_PRIZES)
            note = f"Lucky draw: {prize}"
            if "bonus XP" in prize:
                bonus_xp = 125
            if "coins" in prize:
                bonus_coins = 75
            if "boss HP" in prize:
                boss_damage = 30
        elif reward["kind"] == "double_xp":
            double_until = (date.today() + timedelta(days=1)).isoformat()
            note = f"Double XP active through {double_until}"

        new_hp = max(0, profile["boss_hp"] - boss_damage)
        con.execute(
            """
            UPDATE profile
            SET spendable_xp = spendable_xp - ? + ?,
                lifetime_xp = lifetime_xp + ?,
                coins = coins + ?,
                boss_hp = ?,
                double_xp_until = COALESCE(?, double_xp_until)
            WHERE user_id = ?
            """,
            (reward["cost"], bonus_xp, bonus_xp, bonus_coins, new_hp, double_until, user_id),
        )
        con.execute(
            """
            INSERT INTO purchases (user_id, reward_id, title, category, cost, purchased_at, note)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                reward["id"],
                reward["title"],
                reward["category"],
                reward["cost"],
                datetime.now().isoformat(timespec="seconds"),
                note,
            ),
        )
        con.commit()
        con.close()
        self.send_json(get_state(user_id))

    def do_DELETE(self) -> None:
        if not self.require_unlocked():
            return
        user_id = DEFAULT_USER_ID
        path = urlparse(self.path).path
        if path.startswith("/api/tasks/"):
            task_id = int(path.split("/")[3])
            reopen_task(user_id, task_id)
            execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
            self.send_json(get_state(user_id))
            return
        if path.startswith("/api/goals/"):
            goal_id = int(path.split("/")[3])
            execute("UPDATE tasks SET goal_id = NULL WHERE goal_id = ? AND user_id = ?", (goal_id, user_id))
            execute("DELETE FROM goals WHERE id = ? AND user_id = ?", (goal_id, user_id))
            self.send_json(get_state(user_id))
            return
        self.send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)


def main() -> None:
    global DEFAULT_USER_ID
    init_db()
    DEFAULT_USER_ID = ensure_default_user()

    # Render (and most PaaS hosts) inject PORT and expect the app to listen
    # on 0.0.0.0. Running locally, there's no PORT env var, so we keep
    # binding to loopback only, which is safer for a personal local app.
    hosted = "PORT" in os.environ
    port = int(os.environ.get("PORT", os.environ.get("QUESTBOARD_PORT", "8766")))
    host = os.environ.get("QUESTBOARD_HOST", "0.0.0.0" if hosted else "127.0.0.1")

    server = ThreadingHTTPServer((host, port), Handler)
    display_host = "127.0.0.1" if host == "0.0.0.0" else host
    print(f"Quest Board running at http://{display_host}:{port}/")
    print(f"SQLite database: {DB_PATH}")
    server.serve_forever()


if __name__ == "__main__":
    main()
