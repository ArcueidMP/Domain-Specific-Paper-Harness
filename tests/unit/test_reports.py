from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import UUID

import pytest

from paper_harness.domain.analysis import ModelUsage
from paper_harness.domain.errors import DomainInvariantError
from paper_harness.domain.identity import stable_periodic_report_id
from paper_harness.domain.reports import (
    GeneratedReportNarrative,
    GeneratedReportSection,
    ReportSectionKind,
    ReportType,
    aggregate_report_eligible,
)

NOW = datetime(2026, 8, 10, 5, tzinfo=UTC)
TOPIC_ID = UUID("d5f3f010-5f08-4f25-bd82-d7d3a21fdce0")


def test_generated_narrative_accepts_partial_outline_but_requires_canonical_order() -> None:
    sections = tuple(
        GeneratedReportSection(
            kind=kind, narrative=f"Grounded {kind.value} section.", evidence_ids=()
        )
        for kind in ReportSectionKind
    )
    narrative = GeneratedReportNarrative(
        provider="deepseek",
        configured_model="deepseek-v4-flash",
        model_version="DeepSeek-V4-Flash-2026-08-01",
        prompt_version="m4-report-v1",
        generated_at=NOW,
        summary="A bounded synthesis over persisted product data.",
        sections=sections,
        usage=ModelUsage(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            call_count=1,
            duration_ms=500,
            estimated_cost_usd=None,
        ),
    )
    assert tuple(section.kind for section in narrative.sections) == tuple(ReportSectionKind)

    partial = replace(narrative, sections=(sections[0], sections[-1]))
    assert tuple(section.kind for section in partial.sections) == (
        ReportSectionKind.OVERVIEW,
        ReportSectionKind.LIMITATIONS,
    )

    with pytest.raises(DomainInvariantError, match="unique and canonically ordered"):
        GeneratedReportNarrative(
            provider=narrative.provider,
            configured_model=narrative.configured_model,
            model_version=narrative.model_version,
            prompt_version=narrative.prompt_version,
            generated_at=NOW,
            summary=narrative.summary,
            sections=tuple(reversed(sections)),
            usage=narrative.usage,
        )


@pytest.mark.parametrize(
    ("report_type", "daily_dates", "paper_count", "eligible"),
    [
        (ReportType.WEEKLY, 7, 3, True),
        (ReportType.WEEKLY, 6, 20, False),
        (ReportType.MONTHLY, 20, 10, True),
        (ReportType.MONTHLY, 19, 100, False),
    ],
)
def test_aggregate_report_eligibility_is_explicit(
    report_type: ReportType, daily_dates: int, paper_count: int, eligible: bool
) -> None:
    assert (
        aggregate_report_eligible(
            report_type,
            distinct_daily_dates=daily_dates,
            included_paper_count=paper_count,
        )
        is eligible
    )


def test_periodic_report_identity_is_stable_and_scope_specific() -> None:
    weekly = stable_periodic_report_id(
        TOPIC_ID,
        ReportType.WEEKLY.value,
        date(2026, 8, 3),
        date(2026, 8, 9),
    )
    assert weekly == stable_periodic_report_id(
        TOPIC_ID,
        ReportType.WEEKLY.value,
        date(2026, 8, 3),
        date(2026, 8, 9),
    )
    assert weekly != stable_periodic_report_id(
        TOPIC_ID,
        ReportType.MONTHLY.value,
        date(2026, 8, 1),
        date(2026, 8, 31),
    )
