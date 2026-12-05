import pytest

from lifedesk import create_app


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-key",
            "DATABASE": str(tmp_path / "lifedesk-test.sqlite"),
        }
    )
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def add_reminder(client):
    def _add(title, category="Education", due_date="2099-01-15", **extra):
        data = {
            "title": title,
            "category": category,
            "description": extra.get("description", ""),
            "due_date": due_date,
        }
        response = client.post("/reminders/new", data=data, follow_redirects=True)
        assert response.status_code == 200
        return response

    return _add
