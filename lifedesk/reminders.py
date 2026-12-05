from datetime import date, datetime

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from .database import get_db

bp = Blueprint("lifedesk", __name__)

CATEGORIES = (
    "Personal Documents",
    "Education",
    "Bills and Payments",
    "Subscriptions",
    "Warranties",
    "Health Appointments",
    "Work and Career",
    "Other",
)


def priority_for(due_date, completed=False, today=None):
    if completed:
        return "Completed"
    today = today or date.today()
    days = (date.fromisoformat(due_date) - today).days
    if days < 0:
        return "Overdue"
    if days <= 1:
        return "Critical"
    if days <= 3:
        return "High"
    if days <= 7:
        return "Medium"
    return "Low"


def days_until(due_date, today=None):
    return (date.fromisoformat(due_date) - (today or date.today())).days


def _format_reminder(row):
    reminder = dict(row)
    reminder["priority"] = priority_for(reminder["due_date"], reminder["completed"])
    reminder["days_remaining"] = days_until(reminder["due_date"])
    return reminder


def _get_reminder(reminder_id):
    reminder = get_db().execute(
        "SELECT * FROM reminders WHERE id = ?", (reminder_id,)
    ).fetchone()
    if reminder is None:
        abort(404)
    return reminder


def _validate_form():
    title = request.form.get("title", "").strip()
    category = request.form.get("category", "")
    description = request.form.get("description", "").strip()
    due_date = request.form.get("due_date", "")
    errors = []
    if not title or len(title) > 120:
        errors.append("Title is required and must be 120 characters or fewer.")
    if category not in CATEGORIES:
        errors.append("Choose a valid category.")
    if len(description) > 2000:
        errors.append("Description must be 2,000 characters or fewer.")
    try:
        parsed_due_date = datetime.strptime(due_date, "%Y-%m-%d").date()
        if parsed_due_date.isoformat() != due_date:
            raise ValueError
    except ValueError:
        errors.append("Enter a valid due date.")
    return {
        "title": title,
        "category": category,
        "description": description,
        "due_date": due_date,
    }, errors


@bp.app_context_processor
def inject_helpers():
    return {
        "priority_for": priority_for,
        "days_until": days_until,
        "today_label": date.today().strftime("%A, %B %d, %Y").replace(" 0", " "),
    }


@bp.route("/")
def dashboard():
    db = get_db()
    today = date.today().isoformat()
    counts = db.execute(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN completed = 0 AND due_date >= ? THEN 1 ELSE 0 END) AS upcoming,
               SUM(CASE WHEN completed = 0 AND due_date < ? THEN 1 ELSE 0 END) AS overdue,
               SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) AS completed,
               SUM(CASE WHEN completed = 0 AND due_date = ? THEN 1 ELSE 0 END) AS due_today
        FROM reminders
        """,
        (today, today, today),
    ).fetchone()
    upcoming = db.execute(
        "SELECT * FROM reminders WHERE completed = 0 AND due_date >= ? ORDER BY due_date, id LIMIT 5",
        (today,),
    ).fetchall()
    notifications = db.execute(
        """
        SELECT * FROM reminders
        WHERE completed = 0 AND due_date <= date(?, '+3 days')
        ORDER BY due_date, id LIMIT 8
        """,
        (today,),
    ).fetchall()
    category_stats = db.execute(
        """
        SELECT category, COUNT(*) AS count
        FROM reminders WHERE completed = 0 GROUP BY category
        ORDER BY count DESC, category
        """
    ).fetchall()
    return render_template(
        "index.html",
        counts={key: counts[key] or 0 for key in counts.keys()},
        upcoming=[_format_reminder(row) for row in upcoming],
        notifications=[_format_reminder(row) for row in notifications],
        browser_alerts=[
            {
                "id": row["id"],
                "title": row["title"],
                "due_date": row["due_date"],
                "priority": priority_for(row["due_date"], row["completed"]),
            }
            for row in notifications
        ],
        category_stats=category_stats,
    )


@bp.route("/reminders")
def reminders():
    db = get_db()
    search = request.args.get("q", "").strip()[:120]
    category = request.args.get("category", "")
    priority = request.args.get("priority", "")
    status = request.args.get("status", "active")
    sort = request.args.get("sort", "due_date")
    time_filter = request.args.get("time", "")
    conditions, params = [], []

    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        conditions.append("title LIKE ? ESCAPE '\\'")
        params.append(f"%{escaped}%")
    if category in CATEGORIES:
        conditions.append("category = ?")
        params.append(category)
    if status == "active":
        conditions.append("completed = 0")
    elif status == "completed":
        conditions.append("completed = 1")
    elif status != "all":
        status = "active"
        conditions.append("completed = 0")

    today = date.today().isoformat()
    if time_filter == "overdue":
        conditions.append("completed = 0 AND due_date < ?")
        params.append(today)
    elif time_filter == "upcoming":
        conditions.append("completed = 0 AND due_date >= ?")
        params.append(today)

    if priority in ("Overdue", "Critical", "High", "Medium", "Low", "Completed"):
        priority_expr = """
            CASE WHEN completed = 1 THEN 'Completed'
                 WHEN due_date < date(?) THEN 'Overdue'
                 WHEN due_date <= date(?, '+1 day') THEN 'Critical'
                 WHEN due_date <= date(?, '+3 days') THEN 'High'
                 WHEN due_date <= date(?, '+7 days') THEN 'Medium'
                 ELSE 'Low' END
        """
        conditions.append(f"({priority_expr}) = ?")
        params.extend([today, today, today, today, priority])

    order_by = "created_at DESC, id DESC" if sort == "created_at" else "due_date ASC, id ASC"
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = db.execute(
        f"SELECT * FROM reminders {where} ORDER BY {order_by}", params
    ).fetchall()
    return render_template(
        "reminders.html",
        reminders=[_format_reminder(row) for row in rows],
        filters={
            "q": search,
            "category": category,
            "priority": priority,
            "status": status,
            "sort": sort,
            "time": time_filter,
        },
    )


@bp.route("/reminders/new", methods=("GET", "POST"))
def create_reminder():
    if request.method == "POST":
        values, errors = _validate_form()
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("add_reminder.html", values=values), 400
        db = get_db()
        cursor = db.execute(
            """INSERT INTO reminders (title, category, description, due_date)
               VALUES (?, ?, ?, ?)""",
            tuple(values[key] for key in ("title", "category", "description", "due_date")),
        )
        db.commit()
        flash("Reminder created.", "success")
        return redirect(url_for("lifedesk.reminder_detail", reminder_id=cursor.lastrowid))
    return render_template("add_reminder.html", values={})


@bp.route("/reminders/<int:reminder_id>")
def reminder_detail(reminder_id):
    reminder = _format_reminder(_get_reminder(reminder_id))
    return render_template("reminder_detail.html", reminder=reminder)


@bp.route("/reminders/<int:reminder_id>/edit", methods=("GET", "POST"))
def edit_reminder(reminder_id):
    existing = _get_reminder(reminder_id)
    if existing["completed"]:
        flash("Reopen this reminder before editing it.", "error")
        return redirect(url_for("lifedesk.reminder_detail", reminder_id=reminder_id))
    if request.method == "POST":
        values, errors = _validate_form()
        if errors:
            for error in errors:
                flash(error, "error")
            return render_template(
                "edit_reminder.html", reminder=dict(existing), values=values
            ), 400
        db = get_db()
        db.execute(
            """UPDATE reminders
               SET title = ?, category = ?, description = ?, due_date = ?
               WHERE id = ?""",
            (
                values["title"],
                values["category"],
                values["description"],
                values["due_date"],
                reminder_id,
            ),
        )
        db.commit()
        flash("Reminder updated.", "success")
        return redirect(url_for("lifedesk.reminder_detail", reminder_id=reminder_id))
    return render_template(
        "edit_reminder.html", reminder=dict(existing), values=dict(existing)
    )


@bp.route("/reminders/<int:reminder_id>/delete", methods=("POST",))
def delete_reminder(reminder_id):
    db = get_db()
    cursor = db.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
    if cursor.rowcount == 0:
        abort(404)
    db.commit()
    flash("Reminder deleted.", "success")
    return redirect(url_for("lifedesk.reminders"))


@bp.route("/reminders/<int:reminder_id>/toggle", methods=("POST",))
def toggle_reminder(reminder_id):
    db = get_db()
    cursor = db.execute(
        "UPDATE reminders SET completed = CASE completed WHEN 1 THEN 0 ELSE 1 END WHERE id = ?",
        (reminder_id,),
    )
    if cursor.rowcount == 0:
        abort(404)
    db.commit()
    flash("Reminder status updated.", "success")
    return redirect(request.referrer or url_for("lifedesk.reminders"))


@bp.route("/categories")
def categories():
    rows = get_db().execute(
        """
        SELECT category,
               COUNT(*) AS total,
               SUM(CASE WHEN completed = 0 THEN 1 ELSE 0 END) AS active
        FROM reminders GROUP BY category
        """
    ).fetchall()
    stats = {row["category"]: dict(row) for row in rows}
    return render_template("categories.html", stats=stats)


@bp.route("/about")
def about():
    return render_template("about.html")
