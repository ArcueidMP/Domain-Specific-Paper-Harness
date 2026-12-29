"""Framework-independent M3 historical-search and comparison models."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID

from paper_harness.domain.analysis import AnalysisScope, ModelUsage, VerificationStatus
from paper_harness.domain.errors import DomainInvariantError

M3_CRAWLER_PROMPT_VERSION = "m3-crawler-v2"
M3_SELECTOR_PROMPT_VERSION = "m3-selector-v1"
M3_COMPARISON_PROMPT_VERSION = "m3-comparison-v1"
MAX_SELECTOR_CANDIDATES = 300
MAX_HISTORICAL_QUERIES = 40
MAX_HISTORICAL_RESULTS_PER_QUERY = 500


def _require_text(value: str, name: str, *, maximum: int) -> None:
    if not value.strip():
        raise DomainInvariantError(f"{name} must not be empty")
    if "\x00" in value or len(value) > maximum:
        raise DomainInvariantError(f"{name} is invalid or exceeds {maximum} characters")


def _require_unit_score(value: float, name: str) -> None:
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise DomainInvariantError(f"{name} must be a finite score between zero and one")


class SearchSessionStatus(StrEnum):
    RUNNING = "RUNNING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"


class SearchStopReason(StrEnum):
    QUEUE_EXHAUSTED = "QUEUE_EXHAUSTED"
    MAX_STEPS = "MAX_STEPS"
    MAX_QUERIES = "MAX_QUERIES"
    MAX_QUEUE_SIZE = "MAX_QUEUE_SIZE"
    MAX_CANDIDATES = "MAX_CANDIDATES"
    MAX_SELECTED_CANDIDATES = "MAX_SELECTED_CANDIDATES"
    OVERALL_TIMEOUT = "OVERALL_TIMEOUT"
    FAILED = "FAILED"


class SearchActionStatus(StrEnum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class SearchTool(StrEnum):
    SEARCH_PAPERS = "search_papers"
    GET_PAPER = "get_paper"
    GET_REFERENCES = "get_references"
    GET_CITATIONS = "get_citations"
    GET_RECOMMENDATIONS = "get_recommendations"
    READ_ARXIV_PAPER = "read_arxiv_paper"


class CandidateOrigin(StrEnum):
    SEARCH = "SEARCH"
    REFERENCES = "REFERENCES"
    CITATIONS = "CITATIONS"
    RECOMMENDATIONS = "RECOMMENDATIONS"
    LOCAL_LEXICAL = "LOCAL_LEXICAL"
    LOCAL_VECTOR = "LOCAL_VECTOR"


class SelectionDecision(StrEnum):
    PENDING = "PENDING"
    SELECTED = "SELECTED"
    REJECTED = "REJECTED"


class ComparisonTargetDecision(StrEnum):
    TARGET = "TARGET"
    NOT_TARGET = "NOT_TARGET"
    INELIGIBLE = "INELIGIBLE"


class BackfillStatus(StrEnum):
    RUNNING = "RUNNING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"


class ComparabilityStatus(StrEnum):
    DIRECTLY_COMPARABLE = "DIRECTLY_COMPARABLE"
    PARTIALLY_COMPARABLE = "PARTIALLY_COMPARABLE"
    NOT_DIRECTLY_COMPARABLE = "NOT_DIRECTLY_COMPARABLE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ComparisonDimensionName(StrEnum):
    RESEARCH_PROBLEM = "RESEARCH_PROBLEM"
    TASK = "TASK"
    METHOD = "METHOD"
    ARCHITECTURE = "ARCHITECTURE"
    DATASETS = "DATASETS"
    BENCHMARKS = "BENCHMARKS"
    BASELINES = "BASELINES"
    METRICS = "METRICS"
    REPORTED_RESULTS = "REPORTED_RESULTS"
    COMPUTE_OR_INFERENCE_BUDGET = "COMPUTE_OR_INFERENCE_BUDGET"
    CLAIMED_NOVELTY = "CLAIMED_NOVELTY"
    LIMITATIONS = "LIMITATIONS"
    CODE_AVAILABILITY = "CODE_AVAILABILITY"
    RESULT_COMPARABILITY = "RESULT_COMPARABILITY"


COMPARISON_DIMENSION_ORDER = tuple(ComparisonDimensionName)


class PaperRelationType(StrEnum):
    CITES = "CITES"
    SIMILAR_TO = "SIMILAR_TO"
    EXTENDS = "EXTENDS"
    COMPARES_WITH = "COMPARES_WITH"
    CONTRADICTS = "CONTRADICTS"
    IMPROVES_ON = "IMPROVES_ON"


class RelationProvenance(StrEnum):
    METADATA_EXPLICIT = "METADATA_EXPLICIT"
    TEXT_EXPLICIT = "TEXT_EXPLICIT"
    DETERMINISTICALLY_DERIVED = "DETERMINISTICALLY_DERIVED"
    LLM_INFERRED = "LLM_INFERRED"
    HUMAN_VERIFIED = "HUMAN_VERIFIED"


@dataclass(frozen=True, slots=True)
class SearchLimits:
    max_steps: int = 24
    max_queries: int = 8
    max_queue_size: int = 200
    max_citation_depth: int = 2
    max_candidates: int = 300
    max_selected_candidates: int = 20
    per_operation_timeout_seconds: float = 60.0
    overall_timeout_seconds: float = 600.0

    def __post_init__(self) -> None:
        bounds = (
            (self.max_steps, 1, 100, "max_steps"),
            (self.max_queries, 1, 40, "max_queries"),
            (self.max_queue_size, 1, 2000, "max_queue_size"),
            (self.max_citation_depth, 0, 5, "max_citation_depth"),
            (self.max_candidates, 1, 5000, "max_candidates"),
            (self.max_selected_candidates, 1, 100, "max_selected_candidates"),
        )
        for value, minimum, maximum, name in bounds:
            if not minimum <= value <= maximum:
                raise DomainInvariantError(f"{name} must be between {minimum} and {maximum}")
        if self.max_selected_candidates > self.max_candidates:
            raise DomainInvariantError("selected-candidate limit cannot exceed candidate limit")
        if self.max_selected_candidates > self.max_queue_size:
            raise DomainInvariantError("selected-candidate limit cannot exceed queue limit")
        if min(self.max_queue_size, self.max_candidates) > MAX_SELECTOR_CANDIDATES:
            raise DomainInvariantError(
                f"effective candidate bound cannot exceed {MAX_SELECTOR_CANDIDATES}"
            )
        if not 1 <= self.per_operation_timeout_seconds <= 600:
            raise DomainInvariantError("per-operation timeout must be between 1 and 600 seconds")
        if not self.per_operation_timeout_seconds <= self.overall_timeout_seconds <= 3600:
            raise DomainInvariantError(
                "overall timeout must be bounded and at least the per-operation timeout"
            )


@dataclass(frozen=True, slots=True)
class ExternalPaperStub:
    id: UUID
    semantic_scholar_id: str
    title: str
    abstract: str | None
    year: int | None
    publication_date: date | None
    venue: str | None
    authors: tuple[str, ...]
    external_ids: tuple[tuple[str, str], ...]
    arxiv_id: str | None
    doi: str | None
    citation_count: int
    influential_citation_count: int
    full_text_available: bool
    source: str
    schema_version: int
    created_at: datetime
    updated_at: datetime

    def __post_init__(self) -> None:
        _require_text(self.title, "external paper title", maximum=4000)
        if self.abstract is not None:
            _require_text(self.abstract, "external paper abstract", maximum=100_000)


@dataclass(frozen=True, slots=True)
class CandidateScoreComponents:
    semantic_scholar: float = 0.0
    lexical: float = 0.0
    vector: float = 0.0
    entity_overlap: float = 0.0
    citation: float = 0.0
    recommendation: float = 0.0
    final: float = 0.0

    def __post_init__(self) -> None:
        for name, value in (
            ("semantic_scholar", self.semantic_scholar),
            ("lexical", self.lexical),
            ("vector", self.vector),
            ("entity_overlap", self.entity_overlap),
            ("citation", self.citation),
            ("recommendation", self.recommendation),
            ("final", self.final),
        ):
            _require_unit_score(value, name)


@dataclass(frozen=True, slots=True)
class SearchSession:
    id: UUID
    topic_id: UUID
    source_paper_id: UUID
    source_paper_version_id: UUID
    source_analysis_id: UUID
    source_analysis_scope: AnalysisScope
    requested_year_from: int
    effective_year_to: int
    objective: str
    status: SearchSessionStatus
    limits: SearchLimits
    started_at: datetime
    completed_at: datetime | None
    stop_reason: SearchStopReason | None
    error_code: str | None
    error_detail: str | None
    provider: str | None
    configured_model: str | None
    model_version: str | None
    prompt_version: str | None
    usage: ModelUsage | None
    schema_version: int
    created_at: datetime
    crawler_queries: tuple[str, ...] | None = None
    crawler_use_recommendations: bool | None = None
    crawler_expand_references: bool | None = None
    crawler_expand_citations: bool | None = None
    crawler_decision_reason: str | None = None
    crawler_generated_at: datetime | None = None
    pipeline_execution_id: UUID | None = None

    def __post_init__(self) -> None:
        _require_text(self.objective, "search objective", maximum=8000)


@dataclass(frozen=True, slots=True)
class SearchModelProvenance:
    provider: str
    configured_model: str
    model_version: str
    prompt_version: str
    usage: ModelUsage

    def __post_init__(self) -> None:
        for value, name, maximum in (
            (self.provider, "search provider", 100),
            (self.configured_model, "configured search model", 200),
            (self.model_version, "search model version", 200),
            (self.prompt_version, "search prompt version", 100),
        ):
            _require_text(value, name, maximum=maximum)


@dataclass(frozen=True, slots=True)
class SearchAction:
    id: UUID
    session_id: UUID
    step: int
    tool: SearchTool
    status: SearchActionStatus
    query: str | None
    target_semantic_scholar_id: str | None
    target_arxiv_id: str | None
    positive_paper_ids: tuple[str, ...]
    year_from: int | None
    year_to: int | None
    requested_limit: int
    result_count: int
    relation_depth: int
    decision_reason: str
    error_code: str | None
    retryable: bool | None
    error_detail: str | None
    duration_ms: int
    created_at: datetime
    completed_at: datetime | None
    schema_version: int = 1


@dataclass(frozen=True, slots=True)
class SearchCandidate:
    id: UUID
    session_id: UUID
    external_paper_id: UUID
    semantic_scholar_id: str
    local_paper_id: UUID | None
    local_paper_version_id: UUID | None
    discovered_by_action_id: UUID | None
    origins: tuple[CandidateOrigin, ...]
    relation_depth: int
    scores: CandidateScoreComponents
    rank: int
    decision: SelectionDecision
    decision_reason: str
    provider: str | None
    configured_model: str | None
    model_version: str | None
    prompt_version: str | None
    generated_at: datetime | None
    verification_status: VerificationStatus
    schema_version: int
    created_at: datetime
    comparison_target_decision: ComparisonTargetDecision | None = None
    comparison_target_reason: str | None = None


@dataclass(frozen=True, slots=True)
class SearchCandidateDiscovery:
    id: UUID
    candidate_id: UUID
    action_id: UUID | None
    origin: CandidateOrigin
    relation_depth: int
    discovered_at: datetime


@dataclass(frozen=True, slots=True)
class HistoricalBackfillRun:
    id: UUID
    topic_id: UUID
    window_from: date
    window_to: date
    query_plan: tuple[str, ...]
    max_results_per_query: int
    overall_timeout_seconds: float
    embedding_model_identifier: str
    embedding_model_revision: str
    embedding_tokenizer_identifier: str
    embedding_tokenizer_revision: str
    embedding_dimension: int
    embedding_preprocessing_contract: str
    embedding_model_provenance: str
    embedding_source: str
    status: BackfillStatus
    next_query_index: int
    discovered_count: int
    persisted_count: int
    representative_count: int
    started_at: datetime
    completed_at: datetime | None
    error_code: str | None
    error_detail: str | None
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class HistoricalCorpusEntry:
    id: UUID
    topic_id: UUID
    external_paper_id: UUID
    local_paper_id: UUID | None
    local_paper_version_id: UUID | None
    representative_rank: int | None
    first_seen_at: datetime
    last_seen_at: datetime
    schema_version: int


@dataclass(frozen=True, slots=True)
class ScientificEmbedding:
    id: UUID
    paper_version_id: UUID | None
    external_paper_id: UUID | None
    model_identifier: str
    model_revision: str
    tokenizer_identifier: str
    tokenizer_revision: str
    dimension: int
    preprocessing_contract: str
    model_provenance: str
    vector: tuple[float, ...]
    generated_at: datetime
    source: str
    schema_version: int
    created_at: datetime

    def __post_init__(self) -> None:
        if self.dimension != len(self.vector) or self.dimension < 1:
            raise DomainInvariantError("embedding dimension must match its vector")
        if any(not math.isfinite(value) for value in self.vector):
            raise DomainInvariantError("embedding vector values must be finite")
        if not any(value != 0 for value in self.vector):
            raise DomainInvariantError("embedding vector must be non-zero for cosine retrieval")


@dataclass(frozen=True, slots=True)
class ComparisonEvidenceInput:
    id: UUID
    analysis_id: UUID
    paper_id: UUID
    paper_version_id: UUID
    section: str
    excerpt: str

    def __post_init__(self) -> None:
        _require_text(self.section, "comparison evidence section", maximum=500)
        _require_text(self.excerpt, "comparison evidence excerpt", maximum=600)


@dataclass(frozen=True, slots=True)
class ComparisonPaperInput:
    paper_id: UUID
    paper_version_id: UUID
    analysis_id: UUID
    analysis_scope: AnalysisScope
    title: str
    summary: str
    research_problem: str
    method_summary: str
    limitations: tuple[str, ...]
    evidence: tuple[ComparisonEvidenceInput, ...]

    def __post_init__(self) -> None:
        _require_text(self.title, "comparison paper title", maximum=4000)
        _require_text(self.summary, "comparison paper summary", maximum=8000)
        _require_text(self.research_problem, "comparison research problem", maximum=4000)
        _require_text(self.method_summary, "comparison method summary", maximum=4000)


@dataclass(frozen=True, slots=True)
class ComparisonRequest:
    source: ComparisonPaperInput
    target: ComparisonPaperInput

    def __post_init__(self) -> None:
        if self.source.paper_version_id == self.target.paper_version_id:
            raise DomainInvariantError("comparison requires two different paper versions")


@dataclass(frozen=True, slots=True)
class GeneratedComparisonDimension:
    name: ComparisonDimensionName
    source_value: str
    target_value: str
    assessment: str
    source_evidence_ids: tuple[UUID, ...]
    target_evidence_ids: tuple[UUID, ...]

    def __post_init__(self) -> None:
        for value, name in (
            (self.source_value, "source comparison value"),
            (self.target_value, "target comparison value"),
            (self.assessment, "comparison assessment"),
        ):
            _require_text(value, name, maximum=4000)
        if len(set(self.source_evidence_ids)) != len(self.source_evidence_ids) or len(
            set(self.target_evidence_ids)
        ) != len(self.target_evidence_ids):
            raise DomainInvariantError("comparison evidence references must be unique")


@dataclass(frozen=True, slots=True)
class GeneratedRelation:
    relation_type: PaperRelationType
    justification: str
    evidence_ids: tuple[UUID, ...]
    confidence: float

    def __post_init__(self) -> None:
        if self.relation_type is PaperRelationType.CITES:
            raise DomainInvariantError("citation relations must come from explicit metadata")
        _require_text(self.justification, "relation justification", maximum=2000)
        if not self.evidence_ids or len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise DomainInvariantError("inferred relation requires unique evidence references")
        _require_unit_score(self.confidence, "relation confidence")


@dataclass(frozen=True, slots=True)
class GeneratedComparison:
    provider: str
    configured_model: str
    model_version: str
    prompt_version: str
    generated_at: datetime
    comparability_status: ComparabilityStatus
    comparability_reason: str
    summary: str
    dimensions: tuple[GeneratedComparisonDimension, ...]
    relations: tuple[GeneratedRelation, ...]
    usage: ModelUsage

    def __post_init__(self) -> None:
        for value, name, maximum in (
            (self.provider, "comparison provider", 100),
            (self.configured_model, "configured comparison model", 200),
            (self.model_version, "comparison model version", 200),
            (self.prompt_version, "comparison prompt version", 100),
            (self.comparability_reason, "comparability reason", 4000),
            (self.summary, "comparison summary", 8000),
        ):
            _require_text(value, name, maximum=maximum)
        names = tuple(item.name for item in self.dimensions)
        if len(set(names)) != len(names) or names != tuple(
            sorted(names, key=COMPARISON_DIMENSION_ORDER.index)
        ):
            raise DomainInvariantError(
                "comparison dimensions must be unique and canonically ordered"
            )
        relation_types = tuple(item.relation_type for item in self.relations)
        if len(set(relation_types)) != len(relation_types):
            raise DomainInvariantError("generated comparison relation types must be unique")
        if (
            PaperRelationType.IMPROVES_ON in relation_types
            and self.comparability_status is not ComparabilityStatus.DIRECTLY_COMPARABLE
        ):
            raise DomainInvariantError(
                "improves_on requires directly comparable evidence and evaluation setup"
            )
        if self.comparability_status is ComparabilityStatus.DIRECTLY_COMPARABLE:
            required = {
                ComparisonDimensionName.BENCHMARKS,
                ComparisonDimensionName.METRICS,
                ComparisonDimensionName.REPORTED_RESULTS,
                ComparisonDimensionName.RESULT_COMPARABILITY,
            }
            by_name = {item.name: item for item in self.dimensions}
            if any(
                name not in by_name
                or not by_name[name].source_evidence_ids
                or not by_name[name].target_evidence_ids
                for name in required
            ):
                raise DomainInvariantError(
                    "direct comparability requires bilateral benchmark, metric, result, and "
                    "comparability evidence"
                )


@dataclass(frozen=True, slots=True)
class CrawlerPlanRequest:
    objective: str
    source_title: str
    source_research_problem: str
    source_method: str
    topic_name: str
    topic_description: str
    topic_include_terms: tuple[str, ...]
    topic_exclude_terms: tuple[str, ...]
    year_from: int
    year_to: int
    max_queries: int

    def __post_init__(self) -> None:
        for value, name, maximum in (
            (self.objective, "crawler objective", 8000),
            (self.source_title, "crawler source title", 4000),
            (self.source_research_problem, "crawler source problem", 4000),
            (self.source_method, "crawler source method", 4000),
            (self.topic_name, "crawler topic name", 200),
            (self.topic_description, "crawler topic description", 2000),
        ):
            _require_text(value, name, maximum=maximum)


@dataclass(frozen=True, slots=True)
class GeneratedCrawlerPlan:
    provider: str
    configured_model: str
    model_version: str
    prompt_version: str
    generated_at: datetime
    queries: tuple[str, ...]
    use_recommendations: bool
    expand_references: bool
    expand_citations: bool
    decision_reason: str
    usage: ModelUsage

    def __post_init__(self) -> None:
        for value, name, maximum in (
            (self.provider, "crawler provider", 100),
            (self.configured_model, "configured crawler model", 200),
            (self.model_version, "crawler model version", 200),
            (self.prompt_version, "crawler prompt version", 100),
            (self.decision_reason, "crawler decision reason", 1000),
        ):
            _require_text(value, name, maximum=maximum)
        if not 1 <= len(self.queries) <= 40:
            raise DomainInvariantError("crawler query plan must contain 1 to 40 queries")
        normalized = tuple(" ".join(query.split()) for query in self.queries)
        if len(set(normalized)) != len(normalized):
            raise DomainInvariantError("crawler queries must be unique")
        for query in normalized:
            _require_text(query, "crawler query", maximum=500)


@dataclass(frozen=True, slots=True)
class CandidateSelectionInput:
    semantic_scholar_id: str
    title: str
    abstract: str | None
    year: int | None
    venue: str | None
    scores: CandidateScoreComponents

    def __post_init__(self) -> None:
        _require_text(self.semantic_scholar_id, "selection candidate ID", maximum=128)
        _require_text(self.title, "selection candidate title", maximum=4000)
        if self.abstract is not None:
            _require_text(self.abstract, "selection candidate abstract", maximum=100_000)


@dataclass(frozen=True, slots=True)
class CandidateSelectionRequest:
    objective: str
    source_title: str
    source_research_problem: str
    source_method: str
    candidates: tuple[CandidateSelectionInput, ...]
    max_selected_candidates: int

    def __post_init__(self) -> None:
        for value, name, maximum in (
            (self.objective, "selection objective", 8000),
            (self.source_title, "selection source title", 4000),
            (self.source_research_problem, "selection source problem", 4000),
            (self.source_method, "selection source method", 4000),
        ):
            _require_text(value, name, maximum=maximum)


@dataclass(frozen=True, slots=True)
class GeneratedCandidateDecision:
    semantic_scholar_id: str
    decision: SelectionDecision
    reason: str

    def __post_init__(self) -> None:
        _require_text(self.semantic_scholar_id, "selection decision paper ID", maximum=128)
        if self.decision is SelectionDecision.PENDING:
            raise DomainInvariantError("generated selection decision must be terminal")
        _require_text(self.reason, "selection decision reason", maximum=1000)


@dataclass(frozen=True, slots=True)
class GeneratedCandidateSelection:
    provider: str
    configured_model: str
    model_version: str
    prompt_version: str
    generated_at: datetime
    decisions: tuple[GeneratedCandidateDecision, ...]
    usage: ModelUsage

    def __post_init__(self) -> None:
        for value, name, maximum in (
            (self.provider, "selector provider", 100),
            (self.configured_model, "configured selector model", 200),
            (self.model_version, "selector model version", 200),
            (self.prompt_version, "selector prompt version", 100),
        ):
            _require_text(value, name, maximum=maximum)
        if not self.decisions or len({item.semantic_scholar_id for item in self.decisions}) != len(
            self.decisions
        ):
            raise DomainInvariantError("selector decisions must be non-empty and unique")


@dataclass(frozen=True, slots=True)
class ComparisonDimension:
    id: UUID
    comparison_id: UUID
    name: ComparisonDimensionName
    position: int
    source_value: str
    target_value: str
    assessment: str
    source_evidence_ids: tuple[UUID, ...]
    target_evidence_ids: tuple[UUID, ...]
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Comparison:
    id: UUID
    search_session_id: UUID
    source_paper_id: UUID
    source_paper_version_id: UUID
    source_analysis_id: UUID
    source_analysis_scope: AnalysisScope
    target_paper_id: UUID
    target_paper_version_id: UUID
    target_analysis_id: UUID
    target_analysis_scope: AnalysisScope
    comparability_status: ComparabilityStatus
    comparability_reason: str
    summary: str
    dimensions: tuple[ComparisonDimension, ...]
    provider: str
    configured_model: str
    model_version: str
    prompt_version: str
    generated_at: datetime
    source: str
    verification_status: VerificationStatus
    usage: ModelUsage
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class PaperRelation:
    id: UUID
    source_paper_id: UUID
    source_paper_version_id: UUID
    target_paper_id: UUID
    target_paper_version_id: UUID
    relation_type: PaperRelationType
    provenance: RelationProvenance
    evidence_ids: tuple[UUID, ...]
    justification: str
    provider: str | None
    model_version: str | None
    prompt_version: str | None
    confidence: float | None
    verification_status: VerificationStatus
    generated_at: datetime
    schema_version: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ComparisonBundle:
    comparison: Comparison
    relations: tuple[PaperRelation, ...]
