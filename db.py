import sqlite3
import os
from config import DB_PATH


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row   # rows behave like dicts
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    # ── tasks ──────────────────────────────────────────────────────────────
    # Stores both top-level goals and their decomposed subtasks.
    # parent_id is NULL for goals, set to the goal's id for subtasks.
    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            parent_id       INTEGER REFERENCES tasks(id) ON DELETE CASCADE,
            title           TEXT    NOT NULL,
            description     TEXT,
            deadline        DATE    NOT NULL,
            effort_hrs      REAL,           -- estimated hours to complete
            priority        INTEGER DEFAULT 2,  -- 1=high, 2=medium, 3=low
            status          TEXT    DEFAULT 'pending'
                            CHECK(status IN ('pending', 'in_progress', 'completed', 'missed')),
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        -- ── daily_schedule ────────────────────────────────────────────────
        -- Maps tasks to specific dates and time slots.
        -- One task can appear on multiple days if it spans sessions.
        CREATE TABLE IF NOT EXISTS daily_schedule (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id         INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            scheduled_date  DATE    NOT NULL,
            time_slot       TEXT,           -- e.g. "09:00-11:00"
            slot_effort_hrs REAL,           -- hrs allocated for this session
            order_in_day    INTEGER DEFAULT 0,
            created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(task_id, scheduled_date) -- one slot per task per day
        );

        -- ── activity_log ──────────────────────────────────────────────────
        -- Written when a user marks a task done or missed.
        -- This is the raw data the agent loop reads to detect patterns.
        CREATE TABLE IF NOT EXISTS activity_log (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id         INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            log_date        DATE    NOT NULL DEFAULT (DATE('now')),
            outcome         TEXT    NOT NULL
                            CHECK(outcome IN ('completed', 'missed', 'partial')),
            time_taken_hrs  REAL,           -- actual time spent
            notes           TEXT,           -- optional user note
            logged_at       DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        -- ── agent_decisions ───────────────────────────────────────────────
        -- Audit trail of every autonomous action the agent takes.
        -- Useful for debugging and showing the user why things changed.
        CREATE TABLE IF NOT EXISTS agent_decisions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            decision_type   TEXT NOT NULL,  -- e.g. 'reschedule', 'priority_boost'
            reason          TEXT,           -- human-readable explanation
            affected_task_id INTEGER REFERENCES tasks(id),
            decided_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)

    conn.commit()
    conn.close()
    print(f"Database initialised at: {DB_PATH}")


# ── TASKS ──────────────────────────────────────────────────────────────────

def insert_task(title, deadline, effort_hrs=None, priority=2,
                description=None, parent_id=None):
    conn = get_connection()
    cursor = conn.execute(
        """INSERT INTO tasks (title, description, deadline, effort_hrs, priority, parent_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (title, description, deadline, effort_hrs, priority, parent_id)
    )
    task_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return task_id


def get_task(task_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_pending_tasks():
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM tasks WHERE status = 'pending' ORDER BY deadline, priority"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_task_status(task_id, status):
    conn = get_connection()
    conn.execute("UPDATE tasks SET status = ? WHERE id = ?", (status, task_id))
    conn.commit()
    conn.close()


# ── SCHEDULE ───────────────────────────────────────────────────────────────

def insert_schedule_slot(task_id, scheduled_date, time_slot=None,
                         slot_effort_hrs=None, order_in_day=0):
    conn = get_connection()
    conn.execute(
        """INSERT OR REPLACE INTO daily_schedule
           (task_id, scheduled_date, time_slot, slot_effort_hrs, order_in_day)
           VALUES (?, ?, ?, ?, ?)""",
        (task_id, scheduled_date, time_slot, slot_effort_hrs, order_in_day)
    )
    conn.commit()
    conn.close()


def get_schedule_for_date(date_str):
    """Returns all scheduled tasks for a given date, joined with task details."""
    conn = get_connection()
    rows = conn.execute(
        """SELECT ds.*, t.title, t.description, t.status, t.priority, t.effort_hrs
           FROM daily_schedule ds
           JOIN tasks t ON t.id = ds.task_id
           WHERE ds.scheduled_date = ?
           ORDER BY ds.order_in_day""",
        (date_str,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── ACTIVITY LOG ───────────────────────────────────────────────────────────

def log_activity(task_id, outcome, time_taken_hrs=None, notes=None):
    conn = get_connection()
    conn.execute(
        """INSERT INTO activity_log (task_id, outcome, time_taken_hrs, notes)
           VALUES (?, ?, ?, ?)""",
        (task_id, outcome, time_taken_hrs, notes)
    )
    conn.commit()
    conn.close()


def get_recent_logs(days=7):
    """Fetch activity logs from the last N days — used by the agent loop."""
    conn = get_connection()
    rows = conn.execute(
        """SELECT al.*, t.title, t.effort_hrs
           FROM activity_log al
           JOIN tasks t ON t.id = al.task_id
           WHERE al.log_date >= DATE('now', ?)
           ORDER BY al.logged_at DESC""",
        (f"-{days} days",)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_completion_rate(days=7):
    """Returns completion % over the last N days — agent uses this to adapt load."""
    conn = get_connection()
    row = conn.execute(
        """SELECT
               COUNT(*) as total,
               SUM(CASE WHEN outcome = 'completed' THEN 1 ELSE 0 END) as done
           FROM activity_log
           WHERE log_date >= DATE('now', ?)""",
        (f"-{days} days",)
    ).fetchone()
    conn.close()
    if row["total"] == 0:
        return None
    return round(row["done"] / row["total"] * 100, 1)


# ── AGENT DECISIONS ────────────────────────────────────────────────────────

def log_agent_decision(decision_type, reason=None, affected_task_id=None):
    conn = get_connection()
    conn.execute(
        """INSERT INTO agent_decisions (decision_type, reason, affected_task_id)
           VALUES (?, ?, ?)""",
        (decision_type, reason, affected_task_id)
    )
    conn.commit()
    conn.close()


# ── ENTRY POINT ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    init_db()