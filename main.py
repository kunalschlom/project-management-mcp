from fastmcp import FastMCP
import sqlite3
import os
from datetime import datetime

# Initialize MCP
mcp = FastMCP(name="project management")

# Path to database (absolute path ensures consistency)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "database.db")

# --------------------------
# 1️⃣ Initialize database
# --------------------------
def initialise_db():
    """Create the tasks table if it does not exist"""
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            task_id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_name TEXT NOT NULL,
            due_date TEXT,
            priority TEXT,
            status TEXT DEFAULT 'pending'
        )
        """)
        conn.commit()

# Initialize database
initialise_db()

# --------------------------
# 2️⃣ Add Task
# --------------------------
@mcp.tool
def add_task(task_name: str, due_date: str = None, priority: str = None):
    """Add a new task to the database."""
    
    # Optional: validate due_date format
    if due_date:
        try:
            datetime.strptime(due_date, "%Y-%m-%d")
        except ValueError:
            return {'message': "Invalid due_date format. Use YYYY-MM-DD."}
    
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO tasks (task_name, due_date, priority, status)
            VALUES (?, ?, ?, ?)
        """, (task_name, due_date, priority, "pending"))
        conn.commit()
        
    return {'message': 'Task successfully inserted.'}

# --------------------------
# 3️⃣ List Tasks
# --------------------------
@mcp.tool
def list_tasks(filters: dict = {}):
    """
    List all tasks or filtered tasks based on optional filters:
    - priority (High/Medium/Low)
    - status (pending/completed)
    - due_date (YYYY-MM-DD)
    - due_start (YYYY-MM-DD) & due_end (YYYY-MM-DD) for range queries
    - keyword (search in task_name)
    """

    conditions = []
    values = []

    # Exact match filters
    if 'priority' in filters:
        conditions.append("priority=?")
        values.append(filters['priority'])
    if 'status' in filters:
        conditions.append("status=?")
        values.append(filters['status'])
    if 'due_date' in filters:
        conditions.append("due_date=?")
        values.append(filters['due_date'])

    # Date range filter
    if 'due_start' in filters:
        conditions.append("due_date >= ?")
        values.append(filters['due_start'])
    if 'due_end' in filters:
        conditions.append("due_date <= ?")
        values.append(filters['due_end'])

    # Keyword search in task_name
    if 'keyword' in filters:
        conditions.append("task_name LIKE ?")
        values.append(f"%{filters['keyword']}%")  # partial match

    # Build SQL query
    sql = "SELECT * FROM tasks WHERE 1=1"
    if conditions:
        sql += " AND " + " AND ".join(conditions)

    # Execute query
    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(sql, values)
        rows = cur.fetchall()

    return {
        'message': 'Tasks fetched successfully.',
        'rows': rows
    }


# --------------------------
# 4️⃣ Complete Task
# --------------------------
@mcp.tool
def complete_task(name: str, date: str = None):
    """
    Mark a task as completed by task_name, optionally filtering by due_date.
    """
    sql = "UPDATE tasks SET status='completed' WHERE task_name=?"
    params = [name]

    if date:
        sql += " AND due_date=?"
        params.append(date)

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()

        if cur.rowcount == 0:
            return {'message': 'No task found to update.'}
    
    return {'message': 'Task successfully marked as completed.'}

# --------------------------
# 5️⃣ Task Summary
# --------------------------

def list_tasks2(filters: dict = {}):
    """
    List all tasks or filtered tasks based on optional filters:
    - priority (High/Medium/Low)
    - status (pending/completed)
    - due_date (YYYY-MM-DD)
    """
    allowed_cols = ['priority', 'status', 'due_date']
    conditions = []
    values = []

    for col in allowed_cols:
        if col in filters:
            conditions.append(f"{col}=?")
            values.append(filters[col])

    sql = "SELECT * FROM tasks WHERE 1=1"
    if conditions:
        sql += " AND " + " AND ".join(conditions)

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(sql, values)
        rows = cur.fetchall()

    return {
        'message': 'Tasks fetched successfully.',
        'rows': rows
    }


@mcp.tool
def task_summary(filters: dict = {}):
    """
    Return a summary of tasks, including total, pending, completed, overdue.
    Optional filters: priority, status, due_date
    """
    result = list_tasks2(filters)
    rows = result.get('rows', [])

    total = len(rows)
    pending = 0
    completed = 0
    overdue = 0
    today = datetime.today().date()

    for row in rows:
        # Schema: (task_id, task_name, due_date, priority, status)
        _, _, due_date, _, status = row

        if status == 'pending':
            pending += 1
            if due_date:
                try:
                    due_dt = datetime.strptime(due_date, "%Y-%m-%d").date()
                    if due_dt < today:
                        overdue += 1
                except ValueError:
                    pass  # ignore invalid dates
        elif status == 'completed':
            completed += 1

    return {
        "total": total,
        "pending": pending,
        "completed": completed,
        "overdue": overdue
    }


# update task

@mcp.tool
def update_task(task_id: int, name: str = None, due_date: str = None, priority: str = None, status: str = None):
    """
    Update a task's details by task_id. 
    Only fields provided will be updated.
    """
    updates = []
    values = []

    if name:
        updates.append("task_name=?")
        values.append(name)
    if due_date:
        try:
            # validate date format
            datetime.strptime(due_date, "%Y-%m-%d")
            updates.append("due_date=?")
            values.append(due_date)
        except ValueError:
            return {"message": "Invalid due_date format. Use YYYY-MM-DD."}
    if priority:
        updates.append("priority=?")
        values.append(priority)
    if status:
        if status not in ["pending", "completed"]:
            return {"message": "Status must be 'pending' or 'completed'."}
        updates.append("status=?")
        values.append(status)

    if not updates:
        return {"message": "Nothing to update. Provide at least one field."}

    sql = f"UPDATE tasks SET {', '.join(updates)} WHERE task_id=?"
    values.append(task_id)

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(sql, values)
        conn.commit()
        if cur.rowcount == 0:
            return {"message": "No task found with the given task_id."}

    return {"message": "Task updated successfully."}

# delete tasks

@mcp.tool
def delete_task(task_id: int = None, name: str = None, due_date: str = None):
    """
    Delete a task by task_id or task_name.
    If using name, optional due_date can narrow down the deletion.
    """
    if task_id is None and name is None:
        return {"message": "Provide task_id or name to delete a task."}

    sql = "DELETE FROM tasks WHERE "
    values = []

    if task_id:
        sql += "task_id=?"
        values.append(task_id)
    elif name:
        sql += "task_name=?"
        values.append(name)
        if due_date:
            sql += " AND due_date=?"
            values.append(due_date)

    with sqlite3.connect(DB_PATH) as conn:
        cur = conn.cursor()
        cur.execute(sql, values)
        conn.commit()
        if cur.rowcount == 0:
            return {"message": "No task found to delete."}

    return {"message": "Task deleted successfully."}



# --------------------------
# Run MCP
# --------------------------
if __name__ == '__main__':
    mcp.run()
