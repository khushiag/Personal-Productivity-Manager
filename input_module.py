from datetime import datetime
from db import insert_task

def get_input(prompt, required=True):
    while True:         #keep looping until a valid entry is input
        value = input(prompt).strip() #remove white spaces
        if value:
            return value        #if the entry is non empty, return it
        if not required:
            return None
        print("  This field is required. Please enter a value")
        
def get_deadline():
    while True:         #keep looping until a valid deadline is input ie a future date
        raw = input("Deadline (YYYY-MM-DD): ").strip()
        try:
            deadline = datetime.strptime(raw, "%Y-%m-%d").date()     #convert string to a date 
            if deadline <= datetime.today().date(): #deadline must be in the future
                print("Deadline must be in the future")
                continue
            return str(deadline) #convert back to string and return to store to sqlite
        except ValueError:
            print("Invalid format. Use YYYY-MM-DD, eg 2026-03-28")
            

def get_effort():
    while True:
        raw = input("Estimated effort in hours (press Enter to skip): ").strip()
        if not raw:
            return None
        try:
            effort=float(raw)
            if effort <= 0:
                print("Must be a positive number")
                continue
            return effort
        except ValueError:
            print("Please enter a number")
            

def add_goal():
    print("Add a new goal: ")
    
    title = get_input("Goal title: ")
    deadline = get_deadline()
    effort = get_effort()
    
    task_id = insert_task(
        title=title,
        deadline=deadline,
        effort_hrs=effort,
        priority=2          #default priority is medium, 1=high, 3=low
    )
    
    print(f"\nSaved. Goal ID: {task_id}")
    print(f"    Title : {title}")
    print(f"    Deadline: {deadline}")
    print(f"    Effort: {effort if effort else 'not specified'}")
    print("\n\n")
    return task_id

if __name__ == "__main__":       #only run the code below if this file is called directly
    add_goal()