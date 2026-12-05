from datetime import date, timedelta

from lifedesk.database import get_db
from lifedesk import create_app
from lifedesk.reminders import days_until, priority_for


def test_application_starts_and_database_is_created(client, app):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Your life" in response.data
    with app.app_context():
        tables = get_db().execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    assert "reminders" in [row["name"] for row in tables]


def test_empty_dashboard_uses_database_counts(client):
    response = client.get("/")
    assert b">0</div>" in response.data
    assert b"Your schedule is clear" in response.data
    assert b"No urgent deadlines right now" in response.data


def test_create_detail_and_persist_reminder(client, app):
    due = (date.today() + timedelta(days=4)).isoformat()
    response = client.post(
        "/reminders/new",
        data={
            "title": "Submit application",
            "category": "Education",
            "description": "Include transcripts",
            "due_date": due,
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Reminder created." in response.data
    assert b"Submit application" in response.data
    with app.app_context():
        row = get_db().execute(
            "SELECT * FROM reminders WHERE title = ?", ("Submit application",)
        ).fetchone()
    assert row["description"] == "Include transcripts"
    assert row["due_date"] == due
    assert row["completed"] == 0


def test_reminders_survive_application_restart(client, app):
    client.post(
        "/reminders/new",
        data={
            "title": "Keep after restart",
            "category": "Other",
            "description": "",
            "due_date": "2099-01-15",
        },
    )
    restarted_app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-key",
            "DATABASE": app.config["DATABASE"],
        }
    )
    response = restarted_app.test_client().get("/reminders")
    assert response.status_code == 200
    assert b"Keep after restart" in response.data


def test_csrf_protects_mutating_forms(tmp_path):
    csrf_app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": True,
            "SECRET_KEY": "test-key",
            "DATABASE": str(tmp_path / "csrf-test.sqlite"),
        }
    )
    response = csrf_app.test_client().post(
        "/reminders/new",
        data={
            "title": "Blocked without token",
            "category": "Other",
            "due_date": "2099-01-15",
        },
    )
    assert response.status_code == 400


def test_edit_updates_existing_record(client, app, add_reminder):
    add_reminder("Old title")
    response = client.get("/reminders")
    assert response.status_code == 200
    with app.app_context():
        reminder_id = get_db().execute(
            "SELECT id FROM reminders WHERE title = ?", ("Old title",)
        ).fetchone()["id"]
    response = client.post(
        f"/reminders/{reminder_id}/edit",
        data={
            "title": "Updated title",
            "category": "Warranties",
            "description": "Keep the receipt",
            "due_date": "2099-02-20",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"Updated title" in response.data
    with app.app_context():
        rows = get_db().execute("SELECT * FROM reminders").fetchall()
    assert len(rows) == 1
    assert rows[0]["category"] == "Warranties"


def test_complete_and_reopen_reminder(client, app, add_reminder):
    add_reminder("Finish project")
    with app.app_context():
        reminder_id = get_db().execute(
            "SELECT id FROM reminders WHERE title = ?", ("Finish project",)
        ).fetchone()["id"]
    response = client.post(
        f"/reminders/{reminder_id}/toggle", follow_redirects=True
    )
    assert response.status_code == 200
    with app.app_context():
        assert get_db().execute(
            "SELECT completed FROM reminders WHERE id = ?", (reminder_id,)
        ).fetchone()["completed"] == 1
    client.post(f"/reminders/{reminder_id}/toggle", follow_redirects=True)
    with app.app_context():
        assert get_db().execute(
            "SELECT completed FROM reminders WHERE id = ?", (reminder_id,)
        ).fetchone()["completed"] == 0


def test_delete_removes_selected_reminder(client, app, add_reminder):
    add_reminder("Remove this")
    add_reminder("Keep this")
    with app.app_context():
        reminder_id = get_db().execute(
            "SELECT id FROM reminders WHERE title = ?", ("Remove this",)
        ).fetchone()["id"]
    response = client.post(
        f"/reminders/{reminder_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert b"Reminder deleted." in response.data
    with app.app_context():
        titles = [
            row["title"] for row in get_db().execute("SELECT title FROM reminders")
        ]
    assert titles == ["Keep this"]


def test_priority_boundaries_and_days_remaining():
    today = date(2026, 12, 5)
    assert priority_for("2026-12-04", today=today) == "Overdue"
    assert priority_for("2026-12-05", today=today) == "Critical"
    assert priority_for("2026-12-06", today=today) == "Critical"
    assert priority_for("2026-12-08", today=today) == "High"
    assert priority_for("2026-12-12", today=today) == "Medium"
    assert priority_for("2026-12-13", today=today) == "Low"
    assert priority_for("2026-12-05", completed=True, today=today) == "Completed"
    assert days_until("2026-12-04", today=today) == -1
    assert days_until("2026-12-05", today=today) == 0
    assert days_until("2026-12-06", today=today) == 1


def test_search_category_priority_and_status_filters_combine(client, add_reminder):
    today = date.today()
    add_reminder("Passport renewal", "Personal Documents", (today + timedelta(days=1)).isoformat())
    add_reminder("Math exam", "Education", (today + timedelta(days=15)).isoformat())
    add_reminder("Passport appointment", "Personal Documents", (today - timedelta(days=1)).isoformat())
    response = client.get(
        "/reminders?q=Passport&category=Personal+Documents&priority=Critical&status=active"
    )
    assert response.status_code == 200
    assert b"Passport renewal" in response.data
    assert b"Passport appointment" not in response.data
    assert b"Math exam" not in response.data


def test_timeline_filters_and_creation_sort(client, app, add_reminder):
    today = date.today()
    add_reminder("Late", "Education", (today - timedelta(days=2)).isoformat())
    add_reminder("Soon", "Education", (today + timedelta(days=2)).isoformat())
    response = client.get("/reminders?time=overdue")
    assert b"Late" in response.data
    assert b"Soon" not in response.data
    response = client.get("/reminders?time=upcoming")
    assert b"Soon" in response.data
    assert b"Late" not in response.data
    response = client.get("/reminders?sort=created_at")
    assert response.status_code == 200


def test_invalid_form_data_is_rejected(client, app):
    response = client.post(
        "/reminders/new",
        data={
            "title": "  ",
            "category": "Not a category",
            "description": "Description",
            "due_date": "not-a-date",
        },
    )
    assert response.status_code == 400
    assert b"Title is required" in response.data
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM reminders").fetchone()[0] == 0


def test_category_and_about_pages(client, add_reminder):
    add_reminder("Doctor visit", "Health Appointments")
    response = client.get("/categories")
    assert response.status_code == 200
    assert b"Health Appointments" in response.data
    assert client.get("/about").status_code == 200
