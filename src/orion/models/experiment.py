import uuid
from datetime import datetime
from sqlalchemy import Boolean, String, DateTime, Float, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column
from orion.core.database import Base

class Experiment(Base):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id: Mapped[str] = mapped_column(String(36), ForeignKey("investigations.id"), nullable=False)
    hypothesis_id: Mapped[str] = mapped_column(String(36), ForeignKey("hypotheses.id"), nullable=False)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    baseline_config: Mapped[str] = mapped_column(Text, nullable=False)
    changed_variable: Mapped[str] = mapped_column(String(200), nullable=False)
    controlled_variables: Mapped[str] = mapped_column(Text, nullable=False)
    dataset_split: Mapped[str] = mapped_column(String(20), nullable=False)
    experiment_config: Mapped[str] = mapped_column(Text, nullable=False)
    expected_result: Mapped[str] = mapped_column(Text, nullable=False)
    success_criteria: Mapped[str] = mapped_column(Text, nullable=False)
    cost_limit_usd: Mapped[float] = mapped_column(Float, nullable=False)
    latency_limit_sec: Mapped[float] = mapped_column(Float, nullable=False)
    rollback_strategy: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="DESIGNED")

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    def __repr__(self) -> str:
        return f"<Experiment(name={self.name}, status={self.status})>"


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    experiment_id: Mapped[str] = mapped_column(String(36), ForeignKey("experiments.id"), nullable=False)

    status: Mapped[str] = mapped_column(String(50), default="RUNNING")
    result_metrics: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    avg_latency_sec: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Critic verdict (Phase 6)
    critique_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)

    # Hidden-set validation (Phase 7)
    hidden_metrics: Mapped[str | None] = mapped_column(Text, nullable=True)
    validation_status: Mapped[str | None] = mapped_column(String(50), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return f"<ExperimentRun(status={self.status}, approved={self.is_approved})>"
