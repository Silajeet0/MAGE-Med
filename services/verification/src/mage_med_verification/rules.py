"""Conservative contradiction hooks; findings are potential conflicts, never adjudications."""

import re
from collections import defaultdict
from typing import Protocol

from mage_med_contracts.retrieval import RetrievedEvidence
from mage_med_contracts.verification import VerificationIssue, VerificationOptions

from mage_med_verification.sources import canonical


class ContradictionRule(Protocol):
    rule_id: str
    version: str

    def evaluate(
        self, evidence: list[RetrievedEvidence], options: VerificationOptions
    ) -> list[VerificationIssue]: ...


class SameMeasurementRule:
    rule_id = "same_measurement_disagreement"
    version = "1.0.0"

    def evaluate(
        self, evidence: list[RetrievedEvidence], options: VerificationOptions
    ) -> list[VerificationIssue]:
        groups: dict[bytes, list[RetrievedEvidence]] = defaultdict(list)
        for item in evidence:
            fact = item.structured_fact or {}
            code = fact.get("code") or {}
            unit = fact.get("value_unit")
            if (
                item.source.record_type != "observation"
                or item.timestamp is None
                or not unit
                or not code.get("system")
                or not code.get("code")
            ):
                continue
            if fact.get("status") in {"entered-in-error", "cancelled"} or (
                fact.get("value_quantity") is None and fact.get("value_text") is None
            ):
                continue
            key = canonical(
                [
                    str(item.patient_id),
                    code["system"],
                    code["code"],
                    unit,
                    item.timestamp.isoformat(),
                ]
            )
            groups[key].append(item)
        findings = []
        for values in groups.values():
            measurements = {
                canonical(
                    [
                        (item.structured_fact or {}).get("value_quantity"),
                        (item.structured_fact or {}).get("value_text"),
                    ]
                )
                for item in values
            }
            if len(measurements) > 1:
                findings.append(
                    VerificationIssue(
                        code="potential_measurement_conflict",
                        severity="warning",
                        evidence_ids=sorted({item.evidence_id for item in values}, key=str),
                        rule_id=self.rule_id,
                    )
                )
        return findings


class OpposedNotePolarityRule:
    rule_id = "opposed_note_polarity"
    version = "1.0.0"

    def evaluate(
        self, evidence: list[RetrievedEvidence], options: VerificationOptions
    ) -> list[VerificationIssue]:
        groups: dict[tuple[str, str, tuple[str, ...]], dict[bool, list[RetrievedEvidence]]] = (
            defaultdict(lambda: defaultdict(list))
        )
        ignored = frozenset("patient reports report denies deny has have is are a an the".split())
        negative = frozenset({"denies", "deny", "no", "not", "without"})
        for item in evidence:
            if item.content is None or item.timestamp is None:
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", item.content):
                words = re.findall(r"[^\W_]+", sentence.casefold())
                negated = bool(set(words) & negative)
                substance = tuple(word for word in words if word not in ignored | negative)
                if len(substance) >= 2:
                    key = (str(item.patient_id), item.timestamp.isoformat(), substance)
                    groups[key][negated].append(item)
        findings = []
        for polarities in groups.values():
            if True in polarities and False in polarities:
                ids = {item.evidence_id for items in polarities.values() for item in items}
                if len(ids) > 1:
                    findings.append(
                        VerificationIssue(
                            code="potential_text_conflict",
                            severity="warning",
                            evidence_ids=sorted(ids, key=str),
                            rule_id=self.rule_id,
                        )
                    )
        return findings
