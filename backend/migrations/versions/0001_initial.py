"""Schéma initial : versions de modèles, prévisions, valeurs réelles, erreurs, alertes, exécutions.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-16
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_versions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("family", sa.String(64), nullable=False),
        sa.Column("registered_name", sa.String(128), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("run_id", sa.String(64)),
        sa.Column("role", sa.String(32)),
        sa.Column("validation_mape", sa.Float()),
        sa.Column("validation_rmse", sa.Float()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("activated_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("registered_name", "version", name="uq_model_version"),
    )
    op.create_table(
        "predictions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("target_period", sa.String(8), nullable=False),
        sa.Column("origin_period", sa.String(8)),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("model_family", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("run_id", sa.String(64)),
        sa.Column("dataset_sha256", sa.String(64)),
        sa.Column("serving_source", sa.String(16), nullable=False),
    )
    op.create_index("ix_predictions_target_period", "predictions", ["target_period"])
    op.create_table(
        "actual_values",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("period", sa.String(8), nullable=False, unique=True),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "forecast_errors",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("prediction_id", sa.Integer(), sa.ForeignKey("predictions.id"), nullable=False, unique=True),
        sa.Column("period", sa.String(8), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("model_family", sa.String(64), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("predicted", sa.Float(), nullable=False),
        sa.Column("actual", sa.Float(), nullable=False),
        sa.Column("error", sa.Float(), nullable=False),
        sa.Column("ape", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_forecast_errors_period", "forecast_errors", ["period"])
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("level", sa.String(16), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("period", sa.String(8)),
        sa.Column("resolved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
    )
    op.create_table(
        "pipeline_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("flow_run_id", sa.String(64)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("force_retrain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("decision", sa.String(32)),
        sa.Column("error", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("pipeline_runs")
    op.drop_table("alerts")
    op.drop_index("ix_forecast_errors_period", table_name="forecast_errors")
    op.drop_table("forecast_errors")
    op.drop_table("actual_values")
    op.drop_index("ix_predictions_target_period", table_name="predictions")
    op.drop_table("predictions")
    op.drop_table("model_versions")
