from __future__ import annotations

import logging

from flask import request, session
from flask_openapi3 import APIBlueprint, Tag

from app.api.responses import ApiError, ok
from app.api.security import current_user, login_user, logout_user
from app.schemas.auth import LoginBody, SessionOut, UserOut
from app.services import auth_service

logger = logging.getLogger(__name__)

bp = APIBlueprint("auth", __name__, url_prefix="/api/v1/auth", abp_tags=[Tag(name="auth")])


@bp.post("/login", responses={200: SessionOut})
def login(body: LoginBody):
    client = request.remote_addr or "unknown"
    if auth_service.throttle.is_blocked(client):
        raise ApiError(429, "too_many_attempts", "Too many failed login attempts. Try again later.")
    user = auth_service.authenticate(body.email, body.password)
    if user is None:
        auth_service.throttle.record_failure(client)
        logger.info("Failed login attempt")  # no e-mail in logs
        raise ApiError(401, "invalid_credentials", "E-mail or password is incorrect.")
    auth_service.throttle.reset(client)
    csrf_token = login_user(user)
    return ok(SessionOut(user=UserOut(id=user.id, email=user.email), csrf_token=csrf_token))


@bp.post("/logout")
def logout():
    logout_user()
    return ok({"logged_out": True})


@bp.get("/me", responses={200: SessionOut})
def me():
    user = current_user()
    return ok(SessionOut(user=UserOut(id=user.id, email=user.email), csrf_token=session["csrf_token"]))
