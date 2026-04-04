from datetime import date, timedelta  # to work with dates and calculate offsets
from db import get_all_pending_tasks, insert_schedule_slot  # read tasks, write schedule


def get_subtasks_for_goal(goal_id):
    # get all pending tasks that belong to a specific goal
    tasks = get_all_pending_tasks()
    # filter to only subtasks of this goal using parent_id
    return [t for t in tasks if t["parent_id"] == goal_id]


def plan_goal(goal_id):
    subtasks = get_subtasks_for_goal(goal_id)

    if not subtasks:  # nothing to schedule
        print("No pending subtasks found for this goal.")
        return

    print(f"\nScheduling {len(subtasks)} subtasks...\n")

    today = date.today()

    for index, task in enumerate(subtasks):
        # schedule each subtask one day apart starting from tomorrow
        # index 0 → tomorrow, index 1 → day after, etc.
        scheduled_date = today + timedelta(days=index + 1)

        insert_schedule_slot(
            task_id=task["id"],
            scheduled_date=str(scheduled_date),
            slot_effort_hrs=task["effort_hrs"],  # carry over the effort estimate
            order_in_day=index                   # position in the day's task list
        )

        print(f"  {scheduled_date} → {task['title']}")

    print(f"\nSchedule created. Run the tracker to start logging progress.")


if __name__ == "__main__":
    # ask which goal to plan for
    goal_id = input("Enter the goal ID to plan: ").strip()

    try:
        plan_goal(int(goal_id))  # convert to int, goal IDs are integers in the DB
    except ValueError:
        print("Please enter a valid numeric ID.")