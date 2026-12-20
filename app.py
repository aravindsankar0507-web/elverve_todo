
from flask import Flask, render_template, request, redirect, url_for, jsonify
import sqlite3
from pathlib import Path

app = Flask(__name__)


# ==================================
# 1. DATABASE CONNECTION
# ==================================

DATABASE = Path(__file__).resolve().parent / "instance" / "todo.db"


def get_db_connection():

    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# ==================================
# 2. CREATE DATABASE TABLES
# ==================================

def initialize_database():

    connection = get_db_connection()

    # Todo Lists table
    connection.execute("""
        CREATE TABLE IF NOT EXISTS todo_lists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)

    # Todo Items table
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

    # Check existing columns
    columns = connection.execute(
        "PRAGMA table_info(todo_items)"
    ).fetchall()

    column_names = [column["name"] for column in columns]

    if "description" not in column_names:
        connection.execute(
            "ALTER TABLE todo_items ADD COLUMN description TEXT"
        )

    if "completed" not in column_names:
        connection.execute(
            "ALTER TABLE todo_items ADD COLUMN completed INTEGER DEFAULT 0"
        )

    connection.commit()
    connection.close()


# ==================================
# 3. WEBSITE ROUTES
# ==================================

# Home page
@app.route("/")
def home():

    connection = get_db_connection()

    # Get all Todo Lists
    todo_lists = connection.execute(
        "SELECT * FROM todo_lists ORDER BY id DESC"
    ).fetchall()

    # Get all tasks
    tasks = connection.execute(
        "SELECT * FROM todo_items ORDER BY id DESC"
    ).fetchall()

    # Calculate overall task progress
    progress = connection.execute("""
        SELECT
            COUNT(*) AS total_tasks,
            COALESCE(SUM(completed), 0) AS completed_tasks
        FROM todo_items
    """).fetchone()

    connection.close()

    # Put tasks inside their correct lists
    lists = []

    for todo in todo_lists:

        list_data = dict(todo)
        list_data["tasks"] = []

        for task in tasks:

            if task["list_id"] == todo["id"]:
                list_data["tasks"].append(dict(task))

        lists.append(list_data)

    return render_template(
        "index.html",
        lists=lists,
        total_tasks=progress["total_tasks"],
        completed_tasks=progress["completed_tasks"]
    )


# About page
@app.route("/about")
def about():

    return render_template("about.html")
# contact
@app.route("/contact")
def contact():

    return render_template("contact.html")


# Create a Todo List
@app.route("/lists", methods=["POST"])
def create_list():

    name = request.form.get("name", "").strip()

    if not name:
        return "List name cannot be empty!", 400

    connection = get_db_connection()

    connection.execute(
        "INSERT INTO todo_lists (name) VALUES (?)",
        (name,)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("home"))


# Edit a Todo List
@app.route("/lists/<int:list_id>/edit", methods=["POST"])
def edit_list(list_id):

    name = request.form.get("name", "").strip()

    if not name:
        return "List name cannot be empty!", 400

    connection = get_db_connection()

    result = connection.execute(
        "UPDATE todo_lists SET name = ? WHERE id = ?",
        (name, list_id)
    )

    connection.commit()
    connection.close()

    if result.rowcount == 0:
        return "Todo List not found!", 404

    return redirect(url_for("home"))


# Delete a Todo List
@app.route("/lists/<int:list_id>/delete", methods=["POST"])
def delete_list(list_id):

    connection = get_db_connection()

    result = connection.execute(
        "DELETE FROM todo_lists WHERE id = ?",
        (list_id,)
    )

    connection.commit()
    connection.close()

    if result.rowcount == 0:
        return "Todo List not found!", 404

    return redirect(url_for("home"))


# Add a task
@app.route("/lists/<int:list_id>/tasks", methods=["POST"])
def add_task(list_id):

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()

    if not title:
        return "Task name cannot be empty!", 400

    connection = get_db_connection()

    todo_list = connection.execute(
        "SELECT id FROM todo_lists WHERE id = ?",
        (list_id,)
    ).fetchone()

    if todo_list is None:
        connection.close()
        return "Todo List not found!", 404

    connection.execute("""
        INSERT INTO todo_items (list_id, title, description)
        VALUES (?, ?, ?)
    """, (list_id, title, description))

    connection.commit()
    connection.close()

    return redirect(url_for("home"))


# Complete or uncomplete a task
@app.route("/tasks/<int:task_id>/toggle", methods=["POST"])
def toggle_task(task_id):

    connection = get_db_connection()

    task = connection.execute(
        "SELECT completed FROM todo_items WHERE id = ?",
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

    connection.commit()
    connection.close()

    return redirect(url_for("home"))


# Edit a task
@app.route("/tasks/<int:task_id>/edit", methods=["POST"])
def edit_task(task_id):

    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()

    if not title:
        return "Task name cannot be empty!", 400

    connection = get_db_connection()

    result = connection.execute("""
        UPDATE todo_items
        SET title = ?, description = ?
        WHERE id = ?
    """, (title, description, task_id))

    connection.commit()
    connection.close()

    if result.rowcount == 0:
        return "Task not found!", 404

    return redirect(url_for("home"))


# Delete a task
@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_task(task_id):

    connection = get_db_connection()

    result = connection.execute(
        "DELETE FROM todo_items WHERE id = ?",
        (task_id,)
    )

    connection.commit()
    connection.close()

    if result.rowcount == 0:
        return "Task not found!", 404

    return redirect(url_for("home"))




# ==================================
# 4. API HELPER
# ==================================

def get_json_data():

    data = request.get_json(silent=True)

    if isinstance(data, dict):
        return data

    return None


# ==================================
# 5. TODO LIST REST API
# ==================================

# Get all lists with progress
@app.route("/api/lists", methods=["GET"])
def api_get_lists():

    connection = get_db_connection()

    lists = connection.execute("""
        SELECT
            todo_lists.id,
            todo_lists.name,
            COUNT(todo_items.id) AS total_items,
            COALESCE(SUM(todo_items.completed), 0) AS completed_items
        FROM todo_lists
        LEFT JOIN todo_items
        ON todo_lists.id = todo_items.list_id
        GROUP BY todo_lists.id, todo_lists.name
        ORDER BY todo_lists.id DESC
    """).fetchall()

    connection.close()

    return jsonify([dict(todo) for todo in lists]), 200


# Create a list
@app.route("/api/lists", methods=["POST"])
def api_create_list():

    data = get_json_data()

    if data is None:
        return jsonify({"error": "Valid JSON is required"}), 400

    name = data.get("name")

    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "List name is required"}), 400

    connection = get_db_connection()

    cursor = connection.execute(
        "INSERT INTO todo_lists (name) VALUES (?)",
        (name.strip(),)
    )

    new_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return jsonify({
        "message": "List created successfully",
        "id": new_id,
        "name": name.strip()
    }), 201


# Get one list with its tasks
@app.route("/api/lists/<int:list_id>", methods=["GET"])
def api_get_list(list_id):

    connection = get_db_connection()

    todo = connection.execute("""
        SELECT
            todo_lists.id,
            todo_lists.name,
            COUNT(todo_items.id) AS total_items,
            COALESCE(SUM(todo_items.completed), 0) AS completed_items
        FROM todo_lists
        LEFT JOIN todo_items
        ON todo_lists.id = todo_items.list_id
        WHERE todo_lists.id = ?
        GROUP BY todo_lists.id, todo_lists.name
    """, (list_id,)).fetchone()

    if todo is None:
        connection.close()
        return jsonify({"error": "List not found"}), 404

    tasks = connection.execute(
        "SELECT * FROM todo_items WHERE list_id = ?",
        (list_id,)
    ).fetchall()

    result = dict(todo)
    result["items"] = [dict(task) for task in tasks]

    connection.close()

    return jsonify(result), 200


# Update a list
@app.route("/api/lists/<int:list_id>", methods=["PUT", "PATCH"])
def api_update_list(list_id):

    data = get_json_data()

    if data is None:
        return jsonify({"error": "Valid JSON is required"}), 400

    connection = get_db_connection()

    todo = connection.execute(
        "SELECT * FROM todo_lists WHERE id = ?",
        (list_id,)
    ).fetchone()

    if todo is None:
        connection.close()
        return jsonify({"error": "List not found"}), 404

    name = data.get("name", todo["name"])

    if not isinstance(name, str) or not name.strip():
        connection.close()
        return jsonify({"error": "Valid list name is required"}), 400

    connection.execute(
        "UPDATE todo_lists SET name = ? WHERE id = ?",
        (name.strip(), list_id)
    )

    connection.commit()
    connection.close()

    return jsonify({"message": "List updated successfully"}), 200


# Delete a list
@app.route("/api/lists/<int:list_id>", methods=["DELETE"])
def api_delete_list(list_id):

    connection = get_db_connection()

    result = connection.execute(
        "DELETE FROM todo_lists WHERE id = ?",
        (list_id,)
    )

    connection.commit()
    connection.close()

    if result.rowcount == 0:
        return jsonify({"error": "List not found"}), 404

    return jsonify({"message": "List deleted successfully"}), 200


# ==================================
# 6. TASK REST API
# ==================================

# Get all tasks in a list
@app.route("/api/lists/<int:list_id>/items", methods=["GET"])
def api_get_items(list_id):

    connection = get_db_connection()

    todo = connection.execute(
        "SELECT id FROM todo_lists WHERE id = ?",
        (list_id,)
    ).fetchone()

    if todo is None:
        connection.close()
        return jsonify({"error": "List not found"}), 404

    tasks = connection.execute(
        "SELECT * FROM todo_items WHERE list_id = ?",
        (list_id,)
    ).fetchall()

    connection.close()

    return jsonify([dict(task) for task in tasks]), 200


# Create a task
@app.route("/api/lists/<int:list_id>/items", methods=["POST"])
def api_create_item(list_id):

    data = get_json_data()

    if data is None:
        return jsonify({"error": "Valid JSON is required"}), 400

    title = data.get("title")
    description = data.get("description", "")
    completed = data.get("completed", False)

    if not isinstance(title, str) or not title.strip():
        return jsonify({"error": "Task title is required"}), 400

    if not isinstance(description, str):
        return jsonify({"error": "Description must be text"}), 400

    if completed not in (True, False, 0, 1):
        return jsonify({"error": "Invalid completed value"}), 400

    connection = get_db_connection()

    todo = connection.execute(
        "SELECT id FROM todo_lists WHERE id = ?",
        (list_id,)
    ).fetchone()

    if todo is None:
        connection.close()
        return jsonify({"error": "List not found"}), 404

    cursor = connection.execute("""
        INSERT INTO todo_items
        (list_id, title, description, completed)
        VALUES (?, ?, ?, ?)
    """, (list_id, title.strip(), description, int(completed)))

    new_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return jsonify({
        "message": "Task created successfully",
        "id": new_id
    }), 201


# Get one task
@app.route("/api/items/<int:item_id>", methods=["GET"])
def api_get_item(item_id):

    connection = get_db_connection()

    task = connection.execute(
        "SELECT * FROM todo_items WHERE id = ?",
        (item_id,)
    ).fetchone()

    connection.close()

    if task is None:
        return jsonify({"error": "Task not found"}), 404

    return jsonify(dict(task)), 200


# Update a task
@app.route("/api/items/<int:item_id>", methods=["PUT", "PATCH"])
def api_update_item(item_id):

    data = get_json_data()

    if data is None:
        return jsonify({"error": "Valid JSON is required"}), 400

    connection = get_db_connection()

    task = connection.execute(
        "SELECT * FROM todo_items WHERE id = ?",
        (item_id,)
    ).fetchone()

    if task is None:
        connection.close()
        return jsonify({"error": "Task not found"}), 404

    title = data.get("title", task["title"])
    description = data.get(
        "description",
        task["description"] or ""
    )
    completed = data.get("completed", task["completed"])

    if not isinstance(title, str) or not title.strip():
        connection.close()
        return jsonify({"error": "Valid task title is required"}), 400

    if not isinstance(description, str):
        connection.close()
        return jsonify({"error": "Description must be text"}), 400

    if completed not in (True, False, 0, 1):
        connection.close()
        return jsonify({"error": "Invalid completed value"}), 400

    connection.execute("""
        UPDATE todo_items
        SET title = ?, description = ?, completed = ?
        WHERE id = ?
    """, (title.strip(), description, int(completed), item_id))

    connection.commit()
    connection.close()

    return jsonify({"message": "Task updated successfully"}), 200


# Delete a task
@app.route("/api/items/<int:item_id>", methods=["DELETE"])
def api_delete_item(item_id):

    connection = get_db_connection()

    result = connection.execute(
        "DELETE FROM todo_items WHERE id = ?",
        (item_id,)
    )

    connection.commit()
    connection.close()

    if result.rowcount == 0:
        return jsonify({"error": "Task not found"}), 404

    return jsonify({"message": "Task deleted successfully"}), 200


# ==================================
# 7. RUN FLASK APPLICATION
# ==================================

if __name__ == "__main__":

    initialize_database()

    app.run(debug=True, port=5002)
