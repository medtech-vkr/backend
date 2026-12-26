from fastapi import HTTPException

from app.main import app, require_role


def matching(path):
    return [route for route in app.routes if route.path == path]


def test_routes_have_semantic_openapi_tags():
    expected = {
        "/health": "Health",
        "/api/v1/auth/login": "Auth",
        "/api/v1/auth/refresh": "Auth",
        "/api/v1/auth/logout": "Auth",
        "/api/v1/me": "Auth",
        "/api/v1/users": "Users",
        "/api/v1/users/{user_id}": "Users",
        "/api/v1/uploads": "Uploads",
        "/api/v1/uploads/{i}": "Uploads",
        "/api/v1/uploads/{i}/complete": "Uploads",
    }
    for path, tag in expected.items():
        routes = matching(path)
        assert routes, path
        assert any(tag in route.tags for route in routes), path


def test_admin_routes_have_role_dependency():
    for path in ("/api/v1/users", "/api/v1/users/{user_id}"):
        for route in matching(path):
            assert any(dep.call.__name__ == "dependency" for dep in route.dependant.dependencies)


def test_upload_routes_have_role_dependency():
    for path in ("/api/v1/uploads", "/api/v1/uploads/{i}", "/api/v1/uploads/{i}/complete"):
        for route in matching(path):
            assert any(dep.call.__name__ == "dependency" for dep in route.dependant.dependencies)


def test_unknown_role_is_rejected():
    class UserStub:
        role = "researcher"

    dependency = require_role("doctor", "admin")
    try:
        dependency(UserStub())
    except HTTPException as error:
        assert error.status_code == 403
    else:
        raise AssertionError("unknown role was accepted")


def test_openapi_contains_expected_groups():
    schema = app.openapi()
    tags = {
        tag
        for operations in schema["paths"].values()
        for operation in operations.values()
        for tag in operation.get("tags", [])
    }
    assert {"Health", "Auth", "Users", "Uploads"}.issubset(tags)
