from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class LoginBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    id: int
    email: str


class SessionOut(BaseModel):
    user: UserOut
    csrf_token: str
