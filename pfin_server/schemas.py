"""Strict request schemas for the authenticated API."""

from __future__ import annotations

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


Role = Literal["admin", "investigator", "viewer"]
CaseStatus = Literal["open", "in_progress", "on_hold", "closed"]
CasePriority = Literal["low", "normal", "high", "critical"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginInput(StrictModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address")
        return normalized


class PasswordChangeInput(StrictModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class UserCreateInput(StrictModel):
    email: str = Field(min_length=3, max_length=320)
    display_name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=12, max_length=128)
    role: Role = "investigator"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("Enter a valid email address")
        return normalized


class UserUpdateInput(StrictModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=100)
    role: Role | None = None
    is_active: bool | None = None


class UserPasswordResetInput(StrictModel):
    temporary_password: str = Field(min_length=12, max_length=128)


class CaseCreateInput(StrictModel):
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(default="", max_length=500)
    description: str = Field(default="", max_length=12000)
    status: CaseStatus = "open"
    priority: CasePriority = "normal"
    assigned_to: UUID | None = None


class CaseUpdateInput(StrictModel):
    title: str | None = Field(default=None, min_length=3, max_length=160)
    summary: str | None = Field(default=None, max_length=500)
    description: str | None = Field(default=None, max_length=12000)
    status: CaseStatus | None = None
    priority: CasePriority | None = None
    assigned_to: UUID | None = None
