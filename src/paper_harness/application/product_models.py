"""Validated database projections used by the M4 batch publication pipeline."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from paper_harness.application.read_models import ReportDetail, RunDetail
from paper_harness.domain.analysis import AnalysisBundle
from paper_harness.domain.historical import ComparisonBundle
from paper_harness.domain.knowledge import (
    GraphEdge,
    GraphEntity,
    GraphEntityMention,
    LineagePaper,
    TrendPaperRecord,
    TrendSnapshot,
)
from paper_harness.domain.models import PaperStage
from paper_harness.domain.reports import ReportEvidenceReference, ReportGraphChanges, ReportType


@dataclass(frozen=True, slots=True)
class ComparisonGraphInput:
    bundle: ComparisonBundle
    source_paper_title: str
    target_paper_title: str


@dataclass(frozen=True, slots=True)
class PublicationPaperCardInput:
    """Persisted source metadata that remains publishable without analysis enrichment."""

    paper_id: UUID
    paper_version_id: UUID
    canonical_arxiv_id: str
    title: str
    abstract: str | None
    source_url: str


@dataclass(frozen=True, slots=True)
class ProductPaperInput:
    paper_id: UUID
    paper_version_id: UUID
    paper_title: str
    analysis: AnalysisBundle
    comparisons: tuple[ComparisonGraphInput, ...]
    evidence: tuple[ReportEvidenceReference, ...]
    retrieved_candidate_count: int
    related_work_available: bool | None = None
    related_work_reason: str | None = None


@dataclass(frozen=True, slots=True)
class ProductFailureInput:
    """Frozen upstream item failure that must remain visible in product publication."""

    paper_id: UUID
    paper_version_id: UUID
    stage: PaperStage
    failed_stage: PaperStage
    error_code: str
    retryable: bool
    error_detail: str


@dataclass(frozen=True, slots=True)
class ProductPublicationInput:
    source_run: RunDetail
    papers: tuple[ProductPaperInput, ...]
    cards: tuple[PublicationPaperCardInput, ...]
    input_failures: tuple[ProductFailureInput, ...] = ()


@dataclass(frozen=True, slots=True)
class GraphCorpusInput:
    topic_id: UUID
    papers: tuple[TrendPaperRecord, ...]
    lineage_papers: tuple[LineagePaper, ...]
    entities: tuple[GraphEntity, ...]
    mentions: tuple[GraphEntityMention, ...]
    edges: tuple[GraphEdge, ...]
    mention_activity_dates: Mapping[UUID, date]
    edge_activity_dates: Mapping[UUID, date]


@dataclass(frozen=True, slots=True)
class GraphWriteResult:
    entity_ids: tuple[UUID, ...]
    edge_ids: tuple[UUID, ...]
    new_entity_ids: tuple[UUID, ...]
    inferred_edge_ids: tuple[UUID, ...]

    def __post_init__(self) -> None:
        for field_name in (
            "entity_ids",
            "edge_ids",
            "new_entity_ids",
            "inferred_edge_ids",
        ):
            values = getattr(self, field_name)
            object.__setattr__(self, field_name, tuple(sorted(set(values), key=str)))

    @property
    def entity_count(self) -> int:
        return len(self.entity_ids)

    @property
    def edge_count(self) -> int:
        return len(self.edge_ids)

    @property
    def new_entity_count(self) -> int:
        return len(self.new_entity_ids)

    @property
    def inferred_edge_count(self) -> int:
        return len(self.inferred_edge_ids)


@dataclass(frozen=True, slots=True)
class PeriodicReportInput:
    topic_id: UUID
    report_type: ReportType
    period_start: date
    period_end: date
    daily_reports: tuple[ReportDetail, ...]
    included_paper_ids: tuple[UUID, ...]
    graph_changes: ReportGraphChanges
    trends: tuple[TrendSnapshot, ...]
