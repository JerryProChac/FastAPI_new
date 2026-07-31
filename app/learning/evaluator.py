from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.learning.challenger import generate_challenger_prompt
from app.models import Playbook, PlaybookVersion
from app.services.crm import CRMService

MIN_SAMPLES = 5
PROMOTION_MARGIN = 0.10
RETIRE_MARGIN = 0.10
UNDERPERFORMANCE_THRESHOLD = 0.2


@dataclass
class PlaybookEvaluation:
    playbook_id: uuid.UUID
    playbook_name: str
    agent: str
    status: str
    detail: str
    active_version: int
    active_success_rate: float | None
    challenger_version: int | None = None
    challenger_success_rate: float | None = None


def success_rate(version: PlaybookVersion) -> float | None:
    total = version.success_count + version.failure_count
    if total == 0:
        return None
    return version.success_count / total


def run_learning_cycle(crm: CRMService) -> list[PlaybookEvaluation]:
    """The self-correcting loop, run per playbook:

    - A challenger under test with fewer than MIN_SAMPLES outcomes just
      keeps gathering data — no decision on a single (or a handful of)
      data point(s).
    - A challenger that has cleared MIN_SAMPLES and beats the active
      version's success rate by PROMOTION_MARGIN gets promoted.
    - One that's fallen RETIRE_MARGIN behind gets retired.
    - Otherwise it keeps running (still_testing).
    - A playbook with no challenger, enough samples, and a success rate
      under UNDERPERFORMANCE_THRESHOLD gets a new challenger spun up.
    """
    results: list[PlaybookEvaluation] = []

    for playbook in crm.playbooks.list(limit=1000):
        active = next((v for v in playbook.versions if v.is_active), None)
        if active is None:
            continue

        challenger = next((v for v in playbook.versions if v.is_challenger), None)
        active_rate = success_rate(active)

        if challenger is not None:
            results.append(_evaluate_challenger(crm, playbook, active, challenger, active_rate))
            continue

        active_total = active.success_count + active.failure_count
        if active_total < MIN_SAMPLES:
            results.append(
                _evaluation(
                    playbook,
                    active,
                    "insufficient_data",
                    f"v{active.version} has {active_total}/{MIN_SAMPLES} outcomes so far.",
                )
            )
        elif active_rate is not None and active_rate < UNDERPERFORMANCE_THRESHOLD:
            new_version = _spawn_challenger(crm, playbook, active)
            results.append(
                _evaluation(
                    playbook,
                    active,
                    "challenger_generated",
                    f"v{active.version} success rate {active_rate:.0%} is below the "
                    f"{UNDERPERFORMANCE_THRESHOLD:.0%} floor — spun up challenger v{new_version.version}.",
                    new_version,
                )
            )
        else:
            rate_text = f"{active_rate:.0%}" if active_rate is not None else "n/a"
            results.append(
                _evaluation(playbook, active, "healthy", f"v{active.version} success rate {rate_text} — no action needed.")
            )

    return results


def _evaluate_challenger(
    crm: CRMService,
    playbook: Playbook,
    active: PlaybookVersion,
    challenger: PlaybookVersion,
    active_rate: float | None,
) -> PlaybookEvaluation:
    challenger_total = challenger.success_count + challenger.failure_count
    if challenger_total < MIN_SAMPLES:
        return _evaluation(
            playbook,
            active,
            "gathering_challenger_data",
            f"Challenger v{challenger.version} has {challenger_total}/{MIN_SAMPLES} outcomes so far.",
            challenger,
        )

    challenger_rate = success_rate(challenger)
    assert challenger_rate is not None
    baseline = active_rate or 0.0

    if challenger_rate >= baseline + PROMOTION_MARGIN:
        _promote(crm, playbook, active, challenger)
        return _evaluation(
            playbook,
            challenger,
            "promoted",
            f"Challenger v{challenger.version} beat v{active.version} "
            f"({challenger_rate:.0%} vs {baseline:.0%}) — promoted to active.",
        )

    if challenger_rate <= baseline - RETIRE_MARGIN:
        _retire_challenger(crm, challenger)
        return _evaluation(
            playbook,
            active,
            "retired_challenger",
            f"Challenger v{challenger.version} underperformed v{active.version} "
            f"({challenger_rate:.0%} vs {baseline:.0%}) — retired.",
        )

    return _evaluation(
        playbook,
        active,
        "still_testing",
        f"Challenger v{challenger.version} ({challenger_rate:.0%}) hasn't cleared the "
        f"{PROMOTION_MARGIN:.0%} margin over v{active.version} ({baseline:.0%}) yet.",
        challenger,
    )


def _evaluation(
    playbook: Playbook,
    active: PlaybookVersion,
    status: str,
    detail: str,
    challenger: PlaybookVersion | None = None,
) -> PlaybookEvaluation:
    return PlaybookEvaluation(
        playbook_id=playbook.id,
        playbook_name=playbook.name,
        agent=playbook.agent,
        status=status,
        detail=detail,
        active_version=active.version,
        active_success_rate=success_rate(active),
        challenger_version=challenger.version if challenger else None,
        challenger_success_rate=success_rate(challenger) if challenger else None,
    )


def _promote(crm: CRMService, playbook: Playbook, incumbent: PlaybookVersion, challenger: PlaybookVersion) -> None:
    incumbent.is_active = False
    challenger.is_active = True
    challenger.is_challenger = False
    crm.db.commit()
    crm.record_decision(
        agent="learning",
        action="promote_playbook_version",
        autonomy_level="full_auto",
        input_snapshot={
            "playbook": playbook.name,
            "from_version": incumbent.version,
            "to_version": challenger.version,
        },
        outcome="promoted",
    )
    crm.log_event("playbook.promoted", {"playbook": playbook.name, "version": challenger.version})


def _retire_challenger(crm: CRMService, challenger: PlaybookVersion) -> None:
    challenger.is_challenger = False
    crm.db.commit()
    crm.record_decision(
        agent="learning",
        action="retire_challenger",
        autonomy_level="full_auto",
        input_snapshot={"version_id": str(challenger.id), "version": challenger.version},
        outcome="retired",
    )
    crm.log_event("playbook.challenger_retired", {"version_id": str(challenger.id)})


def _spawn_challenger(crm: CRMService, playbook: Playbook, incumbent: PlaybookVersion) -> PlaybookVersion:
    prompt = generate_challenger_prompt(incumbent.prompt)
    version = crm.playbook_versions.create(
        playbook_id=playbook.id,
        version=len(playbook.versions) + 1,
        prompt=prompt,
        is_active=False,
        is_challenger=True,
    )
    crm.record_decision(
        agent="learning",
        action="generate_challenger",
        autonomy_level="full_auto",
        input_snapshot={"playbook": playbook.name, "incumbent_version": incumbent.version},
        outcome="challenger_created",
    )
    crm.log_event("playbook.challenger_generated", {"playbook": playbook.name, "version": version.version})
    return version
