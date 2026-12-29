"""Read projections exposed by application and API boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from paper_harness.domain.analysis import (
    AnalysisClaim,
    AnalysisScope,
    Evidence,
    EvidenceType,
    PaperAnalysis,
    VerificationStatus,
)
from paper_harness.domain.historical import (
    Comparison,
    ComparisonBundle,
    ExternalPaperStub,
    HistoricalCorpusEntry,
    PaperRelation,
    SearchAction,
    SearchCandidate,
    SearchCandidateDiscovery,
    SearchSession,
)
from paper_harness.domain.knowledge import (
    GraphEdge,
    GraphEntity,
    GraphEntityMention,
    GraphEntityType,
    LineageSnapshot,
    TrendPaperRecord,
    TrendSnapshot,
    TrendWindow,
)
from paper_harness.domain.models import (
    DailyRun,
    Paper,
    PaperSourceIdentity,
    PaperVersion,
    RunItem,
    TopicConfig,
)
from paper_harness.domain.reports import Report, ReportEvidenceReference

AnalysisAvailabilityStatus = Literal["AVAILABLE", "ANALYSIS_UNAVAILABLE"]
RelatedWorkAvailabilityStatus = Literal["AVAILABLE", "RELATED_WORK_UNAVAILABLE"]
ComparisonAvailabilityStatus = Literal[
    "AVAILABLE", "LIMITED_COMPARABILITY", "COMPARISON_UNAVAILABLE"
]
TrendAvailabilityStatus = Literal["AVAILABLE", "INSUFFICIENT_DATA"]


@dataclass(frozen=True, slots=True)
class StoredTopic:
    config: TopicConfig
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PaperDetail:
    paper: Paper
    versions: tuple[PaperVersion, ...]
    source_identities: tuple[PaperSourceIdentity, ...]
    topic_slugs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AnalysisTarget:
    paper: Paper
    version: PaperVersion


@dataclass(frozen=True, slots=True)
class AnalysisDetail:
    analysis: PaperAnalysis
    arxiv_version: int
    claims: tuple[AnalysisClaim, ...]
    evidence: tuple[Evidence, ...]
    parser_name: str | None = None
    parser_version: str | None = None


@dataclass(frozen=True, slots=True)
class RunItemDetail:
    item: RunItem
    canonical_arxiv_id: str
    paper_title: str
    paper_abstract: str | None = None
    source_url: str | None = None
    analysis_status: AnalysisAvailabilityStatus | None = None
    related_work_status: RelatedWorkAvailabilityStatus | None = None
    related_work_reason: str | None = None
    comparison_status: ComparisonAvailabilityStatus | None = None
    comparison_reason: str | None = None
    trend_status: TrendAvailabilityStatus | None = None


@dataclass(frozen=True, slots=True)
class RunDetail:
    run: DailyRun
    items: tuple[RunItemDetail, ...]
    report: Report | None = None


@dataclass(frozen=True, slots=True)
class ReportDetail:
    report: Report
    evidence: tuple[ReportEvidenceReference, ...]


@dataclass(frozen=True, slots=True)
class ProductRunDetail:
    run: DailyRun
    items: tuple[RunItemDetail, ...]
    report: ReportDetail | None


@dataclass(frozen=True, slots=True)
class PublicationTrendArtifact:
    snapshot_id: UUID
    window: TrendWindow


@dataclass(frozen=True, slots=True)
class PublicationArtifactSummary:
    """Exact run-owned product artifacts used by deployment verification."""

    publication_run_id: UUID
    pipeline_execution_id: UUID
    graph_entity_count: int
    graph_edge_count: int
    inferred_graph_edge_count: int
    trend_snapshots: tuple[PublicationTrendArtifact, ...]
    lineage_snapshot_ids: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class GraphNodeMatch:
    id: UUID
    entity_type: GraphEntityType
    display_label: str
    paper_id: UUID | None


@dataclass(frozen=True, slots=True)
class GraphNodeDetail:
    entity: GraphEntity
    mentions: tuple[GraphEntityMention, ...]
    total_mentions: int


class GraphEvidenceRole(StrEnum):
    SOURCE = "SOURCE"
    TARGET = "TARGET"
    RELATION = "RELATION"


@dataclass(frozen=True, slots=True)
class GraphEdgeEvidenceReference:
    edge_id: UUID
    evidence_id: UUID
    paper_id: UUID
    paper_version_id: UUID
    role: GraphEvidenceRole


@dataclass(frozen=True, slots=True)
class GraphEdgeDetail:
    edge: GraphEdge
    evidence: tuple[GraphEdgeEvidenceReference, ...]


@dataclass(frozen=True, slots=True)
class GraphView:
    topic_id: UUID
    as_of: date | None
    nodes: tuple[GraphNodeDetail, ...]
    edges: tuple[GraphEdgeDetail, ...]
    total_nodes: int
    total_edges: int
    total_mentions: int
    truncated: bool


@dataclass(frozen=True, slots=True)
class LineageDetail:
    snapshot: LineageSnapshot
    evidence: tuple[GraphEdgeEvidenceReference, ...]


@dataclass(frozen=True, slots=True)
class TrendDetail:
    snapshot: TrendSnapshot
    representative_papers: tuple[TrendPaperRecord, ...]
    total_entities: int
    truncated: bool


@dataclass(frozen=True, slots=True)
class HistoricalRetrievalMatch:
    external_paper: ExternalPaperStub
    corpus_entry: HistoricalCorpusEntry
    score: float


@dataclass(frozen=True, slots=True)
class SearchSessionDetail:
    session: SearchSession
    actions: tuple[SearchAction, ...]
    candidates: tuple[SearchCandidate, ...]
    discoveries: tuple[SearchCandidateDiscovery, ...]


@dataclass(frozen=True, slots=True)
class RelatedWorkItem:
    candidate: SearchCandidate
    external_paper: ExternalPaperStub
    discoveries: tuple[SearchCandidateDiscovery, ...]
    relations: tuple[PaperRelation, ...]
    comparison_id: UUID | None


@dataclass(frozen=True, slots=True)
class RelatedWorkDetail:
    session: SearchSession
    actions: tuple[SearchAction, ...]
    items: tuple[RelatedWorkItem, ...]
    comparisons: tuple[ComparisonBundle, ...]


@dataclass(frozen=True, slots=True)
class ComparisonEvidenceReference:
    id: UUID
    analysis_id: UUID
    paper_id: UUID
    paper_version_id: UUID
    analysis_scope: AnalysisScope
    section: str
    excerpt: str
    evidence_type: EvidenceType
    verification_status: VerificationStatus


@dataclass(frozen=True, slots=True)
class ComparisonDetail:
    comparison: Comparison
    relations: tuple[PaperRelation, ...]
    evidence: tuple[ComparisonEvidenceReference, ...]
