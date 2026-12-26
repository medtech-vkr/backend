from app.main import app


def routes():
    return {(route.path, method) for route in app.routes for method in getattr(route, "methods", set())}


def test_health_and_auth_routes_exist():
    r = routes()
    assert ("/health", "GET") in r
    assert ("/api/v1/auth/login", "POST") in r
    assert ("/api/v1/auth/refresh", "POST") in r


def test_admin_user_routes_exist():
    r = routes()
    assert ("/api/v1/users", "GET") in r
    assert ("/api/v1/users", "POST") in r
    assert ("/api/v1/users/{user_id}", "GET") in r
    assert ("/api/v1/users/{user_id}", "PATCH") in r
    assert ("/api/v1/users/{user_id}", "DELETE") in r


def test_upload_routes_exist():
    r = routes()
    assert ("/api/v1/uploads", "POST") in r
    assert ("/api/v1/uploads", "GET") in r
    assert ("/api/v1/uploads/{i}/complete", "POST") in r
