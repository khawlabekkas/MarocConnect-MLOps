"""Connexion SQLAlchemy et tables persistantes (prévisions, versions, alertes, historique)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from backend.config import DATABASE_URL


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class ModelVersion(Base):
    """Version de modèle servable ; une seule est active (servie) à la fois."""

    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("registered_name", "version", name="uq_model_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    family: Mapped[str] = mapped_column(String(64))
    registered_name: Mapped[str] = mapped_column(String(128))
    version: Mapped[str] = mapped_column(String(32))
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    role: Mapped[str | None] = mapped_column(String(32), nullable=True)  # champion / challenger
    validation_mape: Mapped[float | None] = mapped_column(Float, nullable=True)
    validation_rmse: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Prediction(Base):
    """Historique des prévisions servies par l'API."""

    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    target_period: Mapped[str] = mapped_column(String(8), index=True)
    origin_period: Mapped[str | None] = mapped_column(String(8), nullable=True)
    horizon: Mapped[int] = mapped_column(Integer)
    value: Mapped[float] = mapped_column(Float)
    model_family: Mapped[str] = mapped_column(String(64))
    model_version: Mapped[str] = mapped_column(String(32))
    run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    dataset_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    serving_source: Mapped[str] = mapped_column(String(16))  # mlflow / portable / report / simulation


class ActualValue(Base):
    """Valeurs réelles du parc total (Q) reçues après publication ANRT."""

    __tablename__ = "actual_values"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    period: Mapped[str] = mapped_column(String(8), unique=True)
    value: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(32), default="manual")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ForecastError(Base):
    """Erreur d'une prévision, calculée lorsque la valeur réelle arrive."""

    __tablename__ = "forecast_errors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    prediction_id: Mapped[int] = mapped_column(ForeignKey("predictions.id"), unique=True)
    period: Mapped[str] = mapped_column(String(8), index=True)
    horizon: Mapped[int] = mapped_column(Integer)
    model_family: Mapped[str] = mapped_column(String(64))
    model_version: Mapped[str] = mapped_column(String(32))
    predicted: Mapped[float] = mapped_column(Float)
    actual: Mapped[float] = mapped_column(Float)
    error: Mapped[float] = mapped_column(Float)
    ape: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    level: Mapped[str] = mapped_column(String(16))  # info / warning / critical
    kind: Mapped[str] = mapped_column(String(32))  # forecast_error / pipeline / serving / rollback
    message: Mapped[str] = mapped_column(Text)
    period: Mapped[str | None] = mapped_column(String(8), nullable=True)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PipelineRun(Base):
    """Exécutions du pipeline Prefect déclenchées depuis l'API."""

    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    flow_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16))  # PENDING / RUNNING / COMPLETED / FAILED
    force_retrain: Mapped[bool] = mapped_column(Boolean, default=False)
    decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_migrations() -> None:
    """Applique les migrations Alembic jusqu'à head (appelé au démarrage)."""
    from alembic import command
    from alembic.config import Config

    backend_dir = Path(__file__).resolve().parent
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    cfg.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))
    command.upgrade(cfg, "head")
