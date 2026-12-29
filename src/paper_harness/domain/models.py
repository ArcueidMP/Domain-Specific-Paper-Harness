"""Framework-independent M1 domain models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from paper_harness.domain.analysis import AnalysisScope

MAX_REPRESENTATIVE_FULL_TEXT_COUNT = 200


class PaperStage(StrEnum):
    DISCOVERED = "DISCOVERED"
    NORMALIZED = "NORMALIZED"
    ENRICHED = "ENRICHED"
    RELEVANCE_SCORED = "RELEVANCE_SCORED"
    SELECTED = "SELECTED"
    PDF_DOWNLOADED = "PDF_DOWNLOADED"
    PARSED = "PARSED"
    ANALYZED = "ANALYZED"
    EVIDENCE_EXTRACTED = "EVIDENCE_EXTRACTED"
    PRIOR_WORK_RETRIEVED = "PRIOR_WORK_RETRIEVED"
    COMPARED = "COMPARED"
    GRAPH_UPDATED = "GRAPH_UPDATED"
    TREND_SNAPSHOTS_GENERATED = "TREND_SNAPSHOTS_GENERATED"
    REPORT_GENERATED = "REPORT_GENERATED"
    PUBLISHED = "PUBLISHED"


class RunStatus(StrEnum):
    RUNNING = "RUNNING"
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class RunItemStatus(StrEnum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class RunOperation(StrEnum):
    ARXIV_INGESTION = "ARXIV_INGESTION"
    STRUCTURED_ANALYSIS = "STRUCTURED_ANALYSIS"
    HISTORICAL_ANALYSIS = "HISTORICAL_ANALYSIS"
    PRODUCT_PUBLICATION = "PRODUCT_PUBLICATION"


class PipelineExecutionMode(StrEnum):
    """Preselected execution policy for an operator command or full Daily pipeline."""

    STANDALONE = "STANDALONE"
    NORMAL = "NORMAL"
    REPROCESS = "REPROCESS"
    SMOKE = "SMOKE"


@dataclass(frozen=True, slots=True)
class PipelineExecutionContract:
    narrative_mode: str
    llm_provider: str
    llm_configured_model: str
    analysis_prompt_version: str
    parser_name: str | None
    parser_version: str | None
    backfill_max_queries: int
    backfill_per_query_limit: int
    backfill_timeout_seconds: float
    search_max_steps: int
    search_max_queries: int
    search_max_queue_size: int
    search_max_citation_depth: int
    search_max_candidates: int
    search_max_selected_candidates: int
    search_per_operation_timeout_seconds: float
    search_overall_timeout_seconds: float
    max_comparisons_per_paper: int
    pipeline_timeout_seconds: int
    crawler_prompt_version: str
    selector_prompt_version: str
    comparison_prompt_version: str
    report_prompt_version: str
    daily_selection_policy_version: str
    pipeline_orchestration_version: str
    embedding_model_identifier: str
    embedding_model_revision: str
    embedding_tokenizer_identifier: str
    embedding_tokenizer_revision: str
    embedding_dimension: int
    embedding_preprocessing_contract: str
    embedding_model_provenance: str
    embedding_source: str
    topic_categories: tuple[str, ...]
    topic_include_terms: tuple[str, ...]
    topic_exclude_terms: tuple[str, ...]
    topic_overlap_hours: int
    topic_initial_lookback_days: int
    topic_max_results: int
    topic_representative_full_text_count: int


@dataclass(frozen=True, slots=True)
class PipelineExecution:
    """Durable owner and terminal outcome for one full Daily pipeline."""

    id: UUID
    topic_id: UUID
    logical_date: date
    execution_mode: PipelineExecutionMode
    analysis_scope: AnalysisScope
    selection_limit: int
    contract: PipelineExecutionContract
    status: RunStatus
    deadline_at: datetime
    started_at: datetime
    completed_at: datetime | None
    error_code: str | None
    error_detail: str | None
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class TopicConfig:
    id: UUID
    slug: str
    name: str
    description: str
    categories: tuple[str, ...]
    include_terms: tuple[str, ...]
    exclude_terms: tuple[str, ...]
    overlap_hours: int
    initial_lookback_days: int
    max_results: int
    representative_full_text_count: int
    schema_version: int = 1


@dataclass(frozen=True, slots=True)
class Author:
    id: UUID
    name: str
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Paper:
    id: UUID
    canonical_arxiv_id: str
    title: str
    abstract: str
    current_version: int
    first_submitted_at: datetime
    latest_updated_at: datetime
    primary_category: str
    categories: tuple[str, ...]
    authors: tuple[str, ...]
    pdf_url: str
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PaperVersion:
    id: UUID
    paper_id: UUID
    canonical_arxiv_id: str
    version: int
    title: str
    abstract: str
    submitted_at: datetime
    updated_at: datetime
    primary_category: str
    categories: tuple[str, ...]
    authors: tuple[str, ...]
    pdf_url: str
    source_url: str
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PaperSourceIdentity:
    id: UUID
    paper_id: UUID
    paper_version_id: UUID
    source: str
    external_id: str
    source_version: str
    source_url: str
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class IngestionCursor:
    topic_id: UUID
    watermark: datetime
    schema_version: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class DailyRun:
    id: UUID
    topic_id: UUID
    logical_date: date
    operation: RunOperation
    analysis_scope: AnalysisScope | None
    status: RunStatus
    started_at: datetime
    completed_at: datetime | None
    cursor_from: datetime | None
    cursor_to: datetime | None
    discovered_count: int
    normalized_count: int
    selected_count: int
    completed_count: int
    failed_count: int
    error_code: str | None
    error_detail: str | None
    schema_version: int
    created_at: datetime
    source_run_id: UUID | None = None
    pipeline_execution_mode: PipelineExecutionMode = PipelineExecutionMode.STANDALONE
    pipeline_selection_limit: int | None = None
    pipeline_execution_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class RunItem:
    id: UUID
    run_id: UUID
    paper_id: UUID
    paper_version_id: UUID
    stage: PaperStage
    status: RunItemStatus
    failed_stage: PaperStage | None
    error_code: str | None
    retryable: bool | None
    error_detail: str | None
    schema_version: int
    created_at: datetime
    updated_at: datetime
