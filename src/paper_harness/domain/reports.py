"""Structured, evidence-aware report domain models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from paper_harness.domain.analysis import ModelUsage, VerificationStatus
from paper_harness.domain.errors import DomainInvariantError
from paper_harness.domain.models import PaperStage, RunStatus


class ReportType(StrEnum):
    """Persisted report scopes.

    ``ANALYSIS`` preserves the M2 per-run publication record. M4 product
    publication uses ``DAILY`` and may create ``WEEKLY`` or ``MONTHLY`` only
    after the deterministic eligibility checks succeed.
    """

    ANALYSIS = "ANALYSIS"
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"


class ReportNarrativeMode(StrEnum):
    STRUCTURED_ONLY = "STRUCTURED_ONLY"
    DEEPSEEK = "DEEPSEEK"


class ReportSectionKind(StrEnum):
    OVERVIEW = "OVERVIEW"
    TRENDS = "TRENDS"
    COMPARISONS = "COMPARISONS"
    LINEAGE = "LINEAGE"
    LIMITATIONS = "LIMITATIONS"


class EnrichmentStage(StrEnum):
    GRAPH_EXTRACTION = "GRAPH_EXTRACTION"
    TREND_AGGREGATION = "TREND_AGGREGATION"
    LINEAGE_GENERATION = "LINEAGE_GENERATION"


def _require_text(value: str, name: str, *, maximum: int) -> None:
    if not value.strip():
        raise DomainInvariantError(f"{name} must not be empty")
    if "\x00" in value or len(value) > maximum:
        raise DomainInvariantError(f"{name} must be concise valid text")


@dataclass(frozen=True, slots=True)
class ReportFailure:
    id: UUID
    report_id: UUID
    paper_id: UUID
    paper_version_id: UUID
    failed_stage: PaperStage
    error_code: str
    retryable: bool
    error_detail: str
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ReportEnrichmentFailure:
    """An unsuccessful optional computation, distinct from missing corpus data."""

    id: UUID
    report_id: UUID
    failed_stage: EnrichmentStage
    paper_id: UUID | None
    paper_version_id: UUID | None
    error_code: str
    retryable: bool
    error_detail: str
    schema_version: int
    created_at: datetime


def product_item_ready_for_publication(
    stage: PaperStage,
    paper_version_id: UUID,
    enrichment_failures: tuple[ReportEnrichmentFailure, ...],
) -> bool:
    """Require successful work or a recorded optional failure before publication."""

    if stage is PaperStage.TREND_SNAPSHOTS_GENERATED:
        return True
    if stage is PaperStage.GRAPH_UPDATED:
        return any(
            failure.failed_stage is EnrichmentStage.TREND_AGGREGATION
            for failure in enrichment_failures
        )
    if stage in (PaperStage.EVIDENCE_EXTRACTED, PaperStage.COMPARED):
        return any(
            failure.failed_stage is EnrichmentStage.GRAPH_EXTRACTION
            and failure.paper_version_id == paper_version_id
            for failure in enrichment_failures
        )
    return False


@dataclass(frozen=True, slots=True)
class ReportCounts:
    retrieved: int
    selected: int
    processed: int
    completed: int
    failed: int


@dataclass(frozen=True, slots=True)
class ReportPaperHighlight:
    paper_id: UUID
    paper_version_id: UUID
    title: str
    reason: str
    evidence_ids: tuple[UUID, ...] = ()

    def __post_init__(self) -> None:
        _require_text(self.title, "highlighted paper title", maximum=4000)
        _require_text(self.reason, "highlighted paper reason", maximum=2000)


@dataclass(frozen=True, slots=True)
class ReportEntityHighlight:
    graph_entity_id: UUID
    entity_type: str
    label: str
    distinct_paper_count: int


@dataclass(frozen=True, slots=True)
class ReportComparisonHighlight:
    comparison_id: UUID
    source_paper_id: UUID
    source_paper_version_id: UUID
    target_paper_id: UUID
    target_paper_version_id: UUID
    summary: str
    comparability_status: str
    evidence_ids: tuple[UUID, ...]

    def __post_init__(self) -> None:
        _require_text(self.summary, "comparison highlight", maximum=8000)


@dataclass(frozen=True, slots=True)
class ReportLineageHighlight:
    lineage_snapshot_id: UUID
    root_paper_id: UUID
    summary: str
    uncertain: bool

    def __post_init__(self) -> None:
        _require_text(self.summary, "lineage highlight", maximum=4000)


@dataclass(frozen=True, slots=True)
class ReportEvidenceReference:
    id: UUID
    paper_id: UUID
    paper_version_id: UUID
    section: str
    excerpt: str
    evidence_type: str
    verification_status: VerificationStatus


@dataclass(frozen=True, slots=True)
class ReportGraphChanges:
    entity_count: int
    edge_count: int
    new_entity_count: int
    inferred_edge_count: int


@dataclass(frozen=True, slots=True)
class ReportNarrativeRequest:
    report_type: ReportType
    period_start: date
    period_end: date
    status: RunStatus
    counts: ReportCounts
    highlighted_papers: tuple[ReportPaperHighlight, ...]
    major_entities: tuple[ReportEntityHighlight, ...]
    notable_comparisons: tuple[ReportComparisonHighlight, ...]
    graph_changes: ReportGraphChanges
    trend_summaries: tuple[str, ...]
    lineage_highlights: tuple[ReportLineageHighlight, ...]
    failures: tuple[ReportFailure, ...]
    limitations: tuple[str, ...]
    evidence: tuple[ReportEvidenceReference, ...]
    missing_sections: tuple[str, ...] = ()
    enrichment_failures: tuple[ReportEnrichmentFailure, ...] = ()

    def __post_init__(self) -> None:
        for value in self.trend_summaries:
            _require_text(value, "trend summary", maximum=4000)
        for value in self.limitations:
            _require_text(value, "report limitation", maximum=2000)
        for value in self.missing_sections:
            _require_text(value, "missing report section", maximum=200)


def report_section_evidence_allowlist(
    *,
    highlighted_papers: tuple[ReportPaperHighlight, ...],
    notable_comparisons: tuple[ReportComparisonHighlight, ...],
) -> dict[ReportSectionKind, frozenset[UUID]]:
    """Return the only evidence roles each fixed report section may cite."""

    overview = frozenset(
        evidence_id for item in highlighted_papers for evidence_id in item.evidence_ids
    )
    comparisons = frozenset(
        evidence_id for item in notable_comparisons for evidence_id in item.evidence_ids
    )
    return {
        ReportSectionKind.OVERVIEW: overview,
        ReportSectionKind.TRENDS: frozenset(),
        ReportSectionKind.COMPARISONS: comparisons,
        ReportSectionKind.LINEAGE: frozenset(),
        ReportSectionKind.LIMITATIONS: frozenset(),
    }


@dataclass(frozen=True, slots=True)
class GeneratedReportSection:
    kind: ReportSectionKind
    narrative: str
    evidence_ids: tuple[UUID, ...]

    def __post_init__(self) -> None:
        _require_text(self.narrative, "generated report section", maximum=8000)
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise DomainInvariantError("generated report evidence IDs must be unique")


@dataclass(frozen=True, slots=True)
class GeneratedReportNarrative:
    provider: str
    configured_model: str
    model_version: str
    prompt_version: str
    generated_at: datetime
    summary: str
    sections: tuple[GeneratedReportSection, ...]
    usage: ModelUsage

    def __post_init__(self) -> None:
        for value, name, maximum in (
            (self.provider, "report provider", 100),
            (self.configured_model, "configured report model", 200),
            (self.model_version, "report model version", 200),
            (self.prompt_version, "report prompt version", 100),
            (self.summary, "report summary", 8000),
        ):
            _require_text(value, name, maximum=maximum)
        kinds = tuple(section.kind for section in self.sections)
        if len(set(kinds)) != len(kinds) or kinds != tuple(
            sorted(kinds, key=tuple(ReportSectionKind).index)
        ):
            raise DomainInvariantError(
                "generated report sections must be unique and canonically ordered"
            )


@dataclass(frozen=True, slots=True)
class ReportSection:
    id: UUID
    report_id: UUID
    kind: ReportSectionKind
    narrative: str
    evidence_ids: tuple[UUID, ...]
    schema_version: int
    created_at: datetime

    def __post_init__(self) -> None:
        _require_text(self.narrative, "report section", maximum=8000)


@dataclass(frozen=True, slots=True)
class Report:
    id: UUID
    run_id: UUID | None
    topic_id: UUID
    logical_date: date
    status: RunStatus
    title: str
    summary: str
    source: str
    generated_at: datetime
    schema_version: int
    created_at: datetime
    failures: tuple[ReportFailure, ...] = ()
    sections: tuple[ReportSection, ...] = ()
    report_type: ReportType = ReportType.ANALYSIS
    period_start: date | None = None
    period_end: date | None = None
    counts: ReportCounts = ReportCounts(0, 0, 0, 0, 0)
    highlighted_papers: tuple[ReportPaperHighlight, ...] = ()
    major_entities: tuple[ReportEntityHighlight, ...] = ()
    notable_comparisons: tuple[ReportComparisonHighlight, ...] = ()
    graph_changes: ReportGraphChanges = ReportGraphChanges(0, 0, 0, 0)
    trend_snapshot_ids: tuple[UUID, ...] = ()
    lineage_highlights: tuple[ReportLineageHighlight, ...] = ()
    evidence_ids: tuple[UUID, ...] = ()
    limitations: tuple[str, ...] = ()
    missing_sections: tuple[str, ...] = ()
    narrative_mode: ReportNarrativeMode = ReportNarrativeMode.STRUCTURED_ONLY
    provider: str | None = None
    configured_model: str | None = None
    model_version: str | None = None
    prompt_version: str | None = None
    usage: ModelUsage | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    enrichment_failures: tuple[ReportEnrichmentFailure, ...] = ()

    def __post_init__(self) -> None:
        _require_text(self.title, "report title", maximum=4000)
        _require_text(self.summary, "report summary", maximum=8000)


def aggregate_report_eligible(
    report_type: ReportType,
    *,
    distinct_daily_dates: int,
    included_paper_count: int,
) -> bool:
    """Return the explicit M4 weekly/monthly eligibility decision.

    Weekly synthesis requires all seven daily periods and at least three papers.
    Monthly synthesis requires at least twenty daily periods and ten papers. The
    thresholds intentionally prevent confident narrative from tiny samples.
    """

    if report_type is ReportType.WEEKLY:
        return distinct_daily_dates >= 7 and included_paper_count >= 3
    if report_type is ReportType.MONTHLY:
        return distinct_daily_dates >= 20 and included_paper_count >= 10
    raise DomainInvariantError("aggregate eligibility applies only to weekly or monthly reports")
