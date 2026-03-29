import sqlite3
import os
from config import DB_PATH

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory=sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    
    cursor.executescript("""
        create table if not exists tasks(
            id                  integer primary key autoincrement,
            parent_id           integer references tasks(id) on delete cascade,
            title               text not null,
            description         text,
            deadline            date not null,
            effort_hrs          real,  -- estimated hours to complete
            priority            integer default 2, -- 1 high, 2 medium, 3 low
            status              text default 'pending' check(status in('pending', 'in_progress', 'completed', 'missed')),
            created_at          datetime default current_timestamp            
        );
        
        create table if not exists daily_schedule(
            id                  integer primary key autoincrement,
            task_id             integer not null references tasks(id) on delete cascade,
            scheduled_date      date not null,
            time_slot           text,  -- eg 09:00-11:00
            slot_effort_hrs     real,  -- hours allocated for this session
            order_in_day        integer default 0,
            created_at          datetime default current_timestamp,
            unique(task_id, scheduled_date) -- one slot per task per day
        );
        
        create table if not exists activity_log (
            id                  integer primary key autoincrement, 
            task_id             integer not null references tasks(id) on delete cascade,
            log_date            date not null default(date('now')),
            outcome             text not null check(outcome in ('completed', 'missed', 'partial')),
            time_taken_hrs      real, -- shows the actual time spent
            notes               text, -- optional user notes
            logged at           datetime default current_timestamp
        );
        
        create table if not exists agent_decisions(
            id                  integer primary key autoincrement,
            decision_type       text not null, --eg 'reschedule' or 'priority-boost'
            reason              text, -- human-readable explanation
            affected_task_id    integer references tasks(id),
            decided_at          datetime default current_timestamp
        );                 
    """)
    
    conn.commit()
    conn.close()
    print(f"database initialised at: {DB_PATH}")




#-----Tasks------

def insert_task(title, deadline, effort_hrs=None, priority=2, description=None, parent_id = None):
    conn = get_connection()
    cursor = conn.execute(
        """INSERT INTO tasks(title, description, deadline, effort_hrs, priority, parent_id) values(?,?,?,?,?,?)""",
        (title, description, deadline, effort_hrs, priority, parent_id)
    )
    task_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return task_id


def get_task(task_id):
    conn = get_connection()
    row = conn.execute("select * from tasks where id = ?", (task_id)).fetchone()
    conn.close()
    return dict(row) if row else None

def get_all_pending_tasks():
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM tasks where status = 'pending' ORDER BY deadline, priority"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def update_task_status():
    conn = get_connection()
    conn.execute("update tasks set status = ? where id = ?", (status, task_id))
    conn.commit()
    conn.close()
    
    
#-----schedule-----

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
