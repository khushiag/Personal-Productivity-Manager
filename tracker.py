from datetime import date                          # to get today's date
from db import (
    get_schedule_for_date,                         # read today's planned tasks
    log_activity,                                  # write outcome to activity_log
    update_task_status,                            # update the task's status field
    get_connection                                 # for the show_history query
)


def show_today():
    today = str(date.today())
    schedule = get_schedule_for_date(today)        # fetch today's slots from daily_schedule

    if not schedule:
        print("\nNo tasks scheduled for today.")
        return []

    print(f"\n── Today's schedule ({today}) ──────────────────")
    for i, slot in enumerate(schedule):
        status = slot["status"].upper()            # PENDING, COMPLETED, MISSED etc.
        effort = f"{slot['effort_hrs']}h" if slot["effort_hrs"] else "?"
        # print index so user can refer to tasks by number
        print(f"  [{i}] {slot['title']} ({effort}) — {status}")
        if slot["description"]:
            print(f"       {slot['description']}")
    print("────────────────────────────────────────────\n")

    return schedule                                # return the list for use in other functions


def mark_task(schedule):
    if not schedule:
        return

    # ask user which task they're logging
    try:
        index = int(input("Enter task number to log: ").strip())
        if index < 0 or index >= len(schedule):   # make sure index is valid
            print("Invalid task number.")
            return
    except ValueError:
        print("Please enter a number.")
        return

    task = schedule[index]                         # grab the chosen task from the list
    task_id = task["task_id"]
    title = task["title"]

    print(f"\nLogging: {title}")
    print("  1 — Completed")
    print("  2 — Missed")
    print("  3 — Partial")

    choice = input("Outcome: ").strip()

    # map the user's choice to the outcome string the DB expects
    outcome_map = {"1": "completed", "2": "missed", "3": "partial"}
    outcome = outcome_map.get(choice)

    if not outcome:                                # they typed something other than 1, 2, 3
        print("Invalid choice. Please enter 1, 2, or 3.")
        return

    # ask for time taken — optional
    time_input = input("Time taken in hours (press Enter to skip): ").strip()
    try:
        time_taken = float(time_input) if time_input else None
    except ValueError:
        print("Invalid number for time taken — skipping.")
        time_taken = None

    notes = input("Any notes? (press Enter to skip): ").strip() or None

    # write to activity_log
    log_activity(
        task_id=task_id,
        outcome=outcome,
        time_taken_hrs=time_taken,
        notes=notes
    )

    # update the task's status in the tasks table to match
    update_task_status(task_id, outcome)

    print(f"\nLogged '{title}' as {outcome}.")
    if time_taken:
        estimated = task["effort_hrs"]
        if estimated:
            diff = round(time_taken - estimated, 1)
            # positive diff means it took longer than expected
            # negative means faster — useful data for the agent
            if diff > 0:
                print(f"  Took {diff}h longer than estimated.")
            elif diff < 0:
                print(f"  Finished {abs(diff)}h faster than estimated.")
            else:
                print("  Right on time.")


def show_history(days=7):
    # show a summary of the last N days of activity
    from db import get_recent_logs, get_completion_rate

    logs = get_recent_logs(days)
    rate = get_completion_rate(days)

    print(f"\n── Last {days} days ─────────────────────────────")
    if not logs:
        print("  No activity logged yet.")
    else:
        for log in logs:
            symbol = "✓" if log["outcome"] == "completed" else "✗"
            time_str = f"{log['time_taken_hrs']}h" if log["time_taken_hrs"] else "—"
            print(f"  {symbol} {log['title']} | {log['log_date']} | {time_str}")

    if rate is not None:
        print(f"\n  Completion rate: {rate}%")
    print("────────────────────────────────────────────\n")


if __name__ == "__main__":
    print("\nWhat would you like to do?")
    print("  1 — View and log today's tasks")
    print("  2 — View activity history")

    choice = input("\nChoice: ").strip()

    if choice == "1":
        schedule = show_today()
        if schedule:
            log_choice = input("Log a task? (y/n): ").strip().lower()
            if log_choice == "y":
                mark_task(schedule)
    elif choice == "2":
        show_history()
    else:
        print("Invalid choice.")