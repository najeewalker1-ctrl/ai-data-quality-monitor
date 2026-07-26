"""Database models.

Uses plain SQLModel directly rather than the deprecated `rx.Model` (Reflex
deprecated it in 0.9.2 in favor of using the ORM layer directly -- confirmed
by reading reflex/model.py's `_warn_about_model_deprecation` call). Plain
SQLModel `table=True` classes still register into `SQLModel.metadata`, which
is what `reflex db makemigrations`/`migrate` and `rx.session()` operate
against, so nothing else about the Reflex database workflow changes.
"""

from datetime import datetime, timezone

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: str = Field(primary_key=True)  # Google "sub" claim -- stable, used directly as PK
    email: str
    name: str
    created_at: datetime = Field(default_factory=utcnow)


class Dataset(SQLModel, table=True):
    __tablename__ = "datasets"

    id: str = Field(primary_key=True)
    owner_id: str = Field(foreign_key="users.id", index=True)
    original_filename: str
    row_count: int
    column_count: int
    created_at: datetime = Field(default_factory=utcnow)


class QualityCheckRun(SQLModel, table=True):
    __tablename__ = "quality_check_runs"

    id: str = Field(primary_key=True)
    dataset_id: str = Field(foreign_key="datasets.id", index=True)
    status: str = Field(default="pending")  # pending / running / complete / failed
    summary_json: str = Field(default="{}")
    scatter_json: str = Field(default="[]")
    claude_explanation: str = Field(default="")
    error_message: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow)
