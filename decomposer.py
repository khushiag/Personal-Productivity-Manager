import os                        # to read environment variables
import json                      # to parse the JSON response from Claude
from datetime import datetime    # to calculate days remaining until deadline
from dotenv import load_dotenv   # to load your .env file
import anthropic                 # the official Anthropic Python SDK

from db import insert_task       # to save the generated subtasks to the database

load_dotenv()  # reads your .env file and loads ANTHROPIC_API_KEY into the environment

client = anthropic.Anthropic(
    api_key=os.getenv("ANTHROPIC_API_KEY")  # grab the key from environment
)


def calculate_days_remaining(deadline_str):
    # work out how many days between today and the deadline
    deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date()
    today = datetime.today().date()
    return (deadline - today).days  # returns an integer e.g. 7


def build_prompt(goal, deadline, effort_hrs, days_remaining):
    # this is the instruction we send to Claude
    # the more specific the prompt, the more reliable the output
    return f"""You are a study planner assistant. Break down the following goal into a day-by-day study plan.

Goal: {goal}
Deadline: {deadline} ({days_remaining} days from today)
Total estimated effort: {effort_hrs if effort_hrs else 'not specified'} hours

Return ONLY a JSON array. No explanation, no markdown, no code blocks — raw JSON only.
Each item in the array should have these exact keys:
- "title": short name for the subtask (string)
- "description": what to study or do that day (string)  
- "day_offset": how many days from today to schedule this (integer, starting from 1)
- "effort_hrs": estimated hours for this subtask (number)

Example format:
[
  {{"title": "Process Scheduling", "description": "Study CPU scheduling algorithms: FCFS, SJF, Round Robin", "day_offset": 1, "effort_hrs": 2.0}},
  {{"title": "Deadlocks", "description": "Cover deadlock conditions, prevention and avoidance strategies", "day_offset": 2, "effort_hrs": 2.5}}
]

Distribute the work evenly across {days_remaining} days. Be specific in descriptions."""


def decompose_goal(goal_id, goal, deadline, effort_hrs=None):
    days_remaining = calculate_days_remaining(deadline)

    if days_remaining <= 0:                        # sanity check before calling the API
        print("Error: deadline is in the past.")
        return []

    print(f"\nBreaking down '{goal}' into {days_remaining} daily subtasks...")
    print("Calling Claude API — this may take a few seconds...\n")

    prompt = build_prompt(goal, deadline, effort_hrs, days_remaining)

    try:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",  # the model to use
            max_tokens=1024,                   # maximum length of the response
            messages=[
                {"role": "user", "content": prompt}  # our prompt goes here
            ]
        )

        # message.content is a list of content blocks
        # we want the text from the first block
        raw_response = message.content[0].text
        print("Raw response from Claude:")
        print(raw_response)
        print()

        # parse the raw text as JSON
        # if Claude followed instructions, this should work cleanly
        subtasks = json.loads(raw_response)

    except json.JSONDecodeError:
        # Claude didn't return clean JSON — print what it said so we can debug
        print("Error: Claude returned something that isn't valid JSON.")
        print("Response was:", raw_response)
        return []

    except Exception as e:
        # catches API errors, network issues, auth failures etc.
        print(f"API call failed: {e}")
        return []

    # now save each subtask to the database
    saved = []
    for subtask in subtasks:
        task_id = insert_task(
            title=subtask["title"],
            description=subtask.get("description"),   # .get() returns None if key missing
            deadline=deadline,                         # same deadline as the parent goal
            effort_hrs=subtask.get("effort_hrs"),
            priority=1,                                # subtasks inherit high priority
            parent_id=goal_id                          # links back to the parent goal
        )
        saved.append(task_id)
        print(f"  Saved subtask: {subtask['title']} (ID: {task_id})")

    print(f"\nDone. {len(saved)} subtasks created.")
    return saved


if __name__ == "__main__":
    from input_module import get_input, get_deadline, get_effort

    # reuse the same input functions from Day 2
    print("\n── Decompose a goal into a study plan ──")
    goal     = get_input("Goal: ")
    deadline = get_deadline()
    effort   = get_effort()

    # first save the top-level goal
    goal_id = insert_task(
        title=goal,
        deadline=deadline,
        effort_hrs=effort,
        priority=1
    )
    print(f"Goal saved with ID: {goal_id}")

    # then decompose it into subtasks
    decompose_goal(goal_id, goal, deadline, effort)