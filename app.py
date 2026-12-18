from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from pathlib import Path
app = Flask(__name__)
# Db loc
BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "instance" / "todo.db"
# Connect to db
def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection
# Createdb tables
def initialize_database():
    connection = get_db_connection()
    connection.execute("""
        CREATE TABLE IF NOT EXISTS todo_lists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS todo_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            list_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            completed INTEGER DEFAULT 0,
            FOREIGN KEY (list_id)
                REFERENCES todo_lists(id)
                ON DELETE CASCADE
        )
    """)
    columns = connection.execute(
        "PRAGMA table_info(todo_items)"
    ).fetchall()
    if "description" not in [column["name"] for column in columns]:
        connection.execute(
            "ALTER TABLE todo_items ADD COLUMN description TEXT"
        )
    connection.commit()
    connection.close()
# Home 
@app.route("/")
def home():
    connection = get_db_connection()
    lists = connection.execute(
        "SELECT * FROM todo_lists"
    ).fetchall()
    connection.close()
    return render_template("index.html", lists=lists)
# Create  List
@app.route("/lists", methods=["POST"])
def create_list():
    list_name = request.form.get("name")
    if not list_name or not list_name.strip():
        return "List name cannot be empty!", 400
    connection = get_db_connection()
    connection.execute(
        "INSERT INTO todo_lists (name) VALUES (?)",
        (list_name.strip(),)
    )
    connection.commit()
    connection.close()
    return redirect(url_for("home"))
# View List
@app.route("/lists/<int:list_id>")
def view_list(list_id):
    connection = get_db_connection()
    todo_list = connection.execute(
        "SELECT * FROM todo_lists WHERE id = ?",
        (list_id,)
    ).fetchone()
    if todo_list is None:
        connection.close()
        return "Todo List not found!", 404
    tasks = connection.execute(
        "SELECT * FROM todo_items WHERE list_id = ?",
        (list_id,)
    ).fetchall()
    connection.close()
    return render_template(
        "list.html",
        todo_list=todo_list,
        tasks=tasks
    )
# Add puthu task
@app.route("/lists/<int:list_id>/tasks", methods=["POST"])
def add_task(list_id):
    task_title = request.form.get("title")
    task_description = request.form.get("description")
    if not task_title or not task_title.strip():
        return "Task name cannot be empty!", 400
    connection = get_db_connection()
    todo_list = connection.execute(
        "SELECT * FROM todo_lists WHERE id = ?",
        (list_id,)
    ).fetchone()
    if todo_list is None:
        connection.close()
        return "Todo List not found!", 404
    connection.execute(
        """
        INSERT INTO todo_items (list_id, title, description)
        VALUES (?, ?, ?)
        """,
        (
            list_id,
            task_title.strip(),
            (task_description or "").strip()
        )
    )
    connection.commit()
    connection.close()
    return redirect(url_for("view_list", list_id=list_id))
# tas completed or not
@app.route("/tasks/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):
    connection = get_db_connection()
    task = connection.execute(
        "SELECT * FROM todo_items WHERE id = ?",
        (task_id,)
    ).fetchone()
    if task is None:
        connection.close()
        return "Task not found!", 404
    new_status = 0 if task["completed"] else 1
    connection.execute(
        "UPDATE todo_items SET completed = ? WHERE id = ?",
        (new_status, task_id)
    )
    list_id = task["list_id"]
    connection.commit()
    connection.close()
    return redirect(url_for("view_list", list_id=list_id))
# Delete 
@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id):
    connection = get_db_connection()
    task = connection.execute(
        "SELECT * FROM todo_items WHERE id = ?",
        (task_id,)
    ).fetchone()
    if task is None:
        connection.close()
        return "Task not found!", 404
    list_id = task["list_id"]
    connection.execute(
        "DELETE FROM todo_items WHERE id = ?",
        (task_id,)
    )
    connection.commit()
    connection.close()
    return redirect(url_for("view_list", list_id=list_id))
# About 
@app.route("/about")
def about():
    return render_template("about.html")
# Contact 
@app.route("/contact")
def contact():
    return render_template("contact.html")
# Run 
if __name__ == "__main__":
    initialize_database()
    app.run(debug=True, port=5004)
