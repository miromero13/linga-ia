"""Text-only training job contracts; audio metadata is optional and unused."""
from typing import Literal
from pydantic import BaseModel, Field


class TrainingRow(BaseModel):
    id: str = Field(min_length=1, max_length=200)
    source_language: Literal["quy"]
    source_text: str = Field(min_length=1, max_length=2000)
    target_language: Literal["es"]
    target_text: str = Field(min_length=1, max_length=2000)
    audio_path: str | None = Field(default=None, max_length=2000)


class TrainingRequest(BaseModel):
    rows: list[TrainingRow] = Field(min_length=1, max_length=5000)


class TrainingMismatch(BaseModel):
    id: str
    expected: str
    generated: str


class TrainingQuality(BaseModel):
    matched: int
    total: int
    accuracy: float
    mismatches: list[TrainingMismatch]


class DatasetSummary(BaseModel):
    received: int
    cleaned: int
    duplicates_removed: int
    groups: int
    train: int
    validation: int
    test: int


class EvaluationExample(BaseModel):
    id: str
    source_text: str
    expected: str
    generated: str
    chrf: float


class SplitMetrics(BaseModel):
    chrf: float
    exact_match: float
    matched: int
    total: int
    examples: list[EvaluationExample]


class ModelEvaluation(BaseModel):
    validation: SplitMetrics | None = None
    test: SplitMetrics | None = None


class ActivationResult(BaseModel):
    accepted: bool
    reason: str


class TrainingEvaluation(BaseModel):
    version: Literal[2]
    dataset: DatasetSummary
    split_ids: dict[str, list[str]]
    grouping_rule: str
    selection_metric: str
    selected_epoch: int | None = None
    test_used_for_selection: bool
    phase: str
    baseline: ModelEvaluation
    candidate: ModelEvaluation
    activation: ActivationResult | None = None


class TrainingJob(BaseModel):
    id: str
    status: Literal["queued", "training", "completed", "failed"]
    progress: int = Field(ge=0, le=100)
    rows: int
    base_model: str
    error: str | None
    loss: float | None
    epoch: int
    quality: TrainingQuality | None = None
    evaluation: TrainingEvaluation | None = None
    activated: bool | None = None
    activation_reason: str | None = None


class ActiveModel(BaseModel):
    id: str
    base_model: str


class TrainingStatus(BaseModel):
    job: TrainingJob | None
    active_model: ActiveModel | None
