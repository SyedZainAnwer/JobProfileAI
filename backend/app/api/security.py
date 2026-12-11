"""Session authentication, CSRF protection and security headers for /api/v1."""

from __future__ import annotations

import hmac
import secrets

from flask import Flask, Response, g, request, session

from app.api.responses import error_response
from app.extensions import db
from app.models import User

API_PREFIX = "/api/v1/"
PUBLIC_PATHS = {"/api/v1/health", "/api/v1/auth/login"}
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_HEADER = "X-CSRF-Token"


def login_user(user: User) -> str:
    session.clear()  # prevent session fixation
    session.permanent = True
    session["user_id"] = user.id
    session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def logout_user() -> None:
    session.clear()


def current_user() -> User | None:
    return g.get("current_user")


def register_security(app: Flask) -> None:
    @app.before_request
    def _authenticate():
        if not request.path.startswith(API_PREFIX) or request.method == "OPTIONS":
            return None
        user_id = session.get("user_id")
        user = db.session.get(User, user_id) if user_id else None
        g.current_user = user

        if request.path in PUBLIC_PATHS:
            return None
        if user is None:
            return error_response(401, "unauthorized", "Please log in.")
        if request.method in UNSAFE_METHODS:
            expected = session.get("csrf_token", "")
            provided = request.headers.get(CSRF_HEADER, "")
            if not expected or not hmac.compare_digest(expected, provided):
                return error_response(403, "csrf_failed", "Missing or invalid CSRF token.")
        return None

    @app.after_request
    def _security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith(API_PREFIX):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
