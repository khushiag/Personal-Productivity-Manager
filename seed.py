from datetime import date, timedelta
from db import init_db, insert_task, insert_schedule_slot, log_activity

def seed():
    init_db()

    today = date.today()

    # A top-level goal
    goal_id = insert_task(
        title="Study Operating Systems for exam",
        deadline=str(today + timedelta(days=7)),
        effort_hrs=14,
        priority=1,
        description="Cover process scheduling, deadlocks, memory management"
    )

    # Decomposed subtasks (normally done by the LLM decomposer)
    subtasks = [
        ("Process Scheduling", 2.0, today),
        ("Deadlocks & Prevention", 2.0, today + timedelta(days=1)),
        ("Memory Management", 2.5, today + timedelta(days=2)),
        ("File Systems", 2.0, today + timedelta(days=3)),
        ("I/O & Storage", 1.5, today + timedelta(days=4)),
        ("Revision & Practice Questions", 2.0, today + timedelta(days=5)),
    ]

    for i, (title, effort, day) in enumerate(subtasks):
        task_id = insert_task(
            title=title,
            deadline=str(today + timedelta(days=7)),
            effort_hrs=effort,
            priority=1,
            parent_id=goal_id
        )
        insert_schedule_slot(
            task_id=task_id,
            scheduled_date=str(day),
            time_slot="10:00-12:00",
            slot_effort_hrs=effort,
            order_in_day=i
        )

    # Simulate a completed task and a missed one for the agent to read
    first_task_id = goal_id + 1
    log_activity(first_task_id, outcome="completed", time_taken_hrs=2.5)
    log_activity(first_task_id + 1, outcome="missed", notes="Got distracted")

    print("Seed data inserted successfully.")

if __name__ == "__main__":
    seed()
    