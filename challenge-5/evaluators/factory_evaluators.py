"""
Custom evaluators for the tire manufacturing predictive maintenance domain.

These evaluators extend the Azure AI Evaluation SDK with domain-specific
quality metrics tailored to the factory maintenance agents.
"""

import json
import re
from typing import Optional


class AlertAccuracyEvaluator:
    """
    Evaluates whether the Anomaly Classification Agent correctly identified
    threshold violations and assigned appropriate severity levels.

    Checks:
    - Were all true violations detected? (recall)
    - Were any false violations reported? (precision)
    - Were severity levels (normal/warning/critical) correct?
    """

    def __init__(self):
        self.name = "AlertAccuracyEvaluator"

    def __call__(self, *, response: str, ground_truth: str, **kwargs) -> dict:
        try:
            response_data = self._parse_response(response)
            truth_data = self._parse_ground_truth(ground_truth)
        except Exception:
            return {
                "alert_accuracy": 0.0,
                "alert_accuracy_reason": "Failed to parse response or ground truth."
            }

        # Extract violations from response
        response_violations = set()
        response_severity = {}
        if "alerts" in response_data:
            for alert in response_data["alerts"]:
                name = alert.get("name", "").lower()
                response_violations.add(name)
                response_severity[name] = alert.get("severity", "").lower()

        # Extract expected violations from ground truth
        expected_violations = set()
        expected_severity = {}
        for match in re.finditer(r'(\w+)\s+.*?(warning|critical)', ground_truth.lower()):
            metric = match.group(1)
            severity = match.group(2)
            expected_violations.add(metric)
            expected_severity[metric] = severity

        if not expected_violations:
            # No violations expected
            score = 1.0 if not response_violations else 0.0
            return {
                "alert_accuracy": score,
                "alert_accuracy_reason": "No violations expected. "
                    + ("Correctly reported none." if score == 1.0 else "False positives detected.")
            }

        # Calculate recall and precision
        true_positives = response_violations & expected_violations
        false_positives = response_violations - expected_violations
        false_negatives = expected_violations - response_violations

        recall = len(true_positives) / len(expected_violations) if expected_violations else 1.0
        precision = len(true_positives) / len(response_violations) if response_violations else 0.0

        # Check severity accuracy
        severity_correct = sum(
            1 for v in true_positives
            if response_severity.get(v) == expected_severity.get(v)
        )
        severity_accuracy = severity_correct / len(true_positives) if true_positives else 0.0

        # Composite score
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        score = round((f1 * 0.7 + severity_accuracy * 0.3), 2)

        reason_parts = []
        if false_negatives:
            reason_parts.append(f"Missed violations: {', '.join(false_negatives)}")
        if false_positives:
            reason_parts.append(f"False positives: {', '.join(false_positives)}")
        if severity_accuracy < 1.0:
            reason_parts.append(f"Severity accuracy: {severity_accuracy:.0%}")
        if not reason_parts:
            reason_parts.append("All violations correctly identified with correct severity.")

        return {
            "alert_accuracy": score,
            "alert_accuracy_recall": recall,
            "alert_accuracy_precision": precision,
            "alert_accuracy_severity": severity_accuracy,
            "alert_accuracy_reason": " ".join(reason_parts)
        }

    def _parse_response(self, response: str) -> dict:
        """Try to extract JSON from the response."""
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            return json.loads(json_match.group())
        return {}

    def _parse_ground_truth(self, ground_truth: str) -> dict:
        """Parse ground truth text."""
        return {"text": ground_truth}


class RepairPlanCompletenessEvaluator:
    """
    Evaluates whether a Repair Planner Agent's work order includes all
    required components for a valid maintenance action.

    Checks for:
    - Repair tasks are specified
    - Technician assignment
    - Parts requirements
    - Estimated duration
    - Priority/severity classification
    """

    REQUIRED_FIELDS = [
        "tasks",
        "assignedTo",
        "parts",
        "estimatedDuration",
        "priority"
    ]

    # Alternative field names that satisfy the same requirement
    FIELD_ALIASES = {
        "tasks": ["repairTasks", "repair_tasks", "steps"],
        "assignedTo": ["assigned_to", "technician", "technicianId"],
        "parts": ["requiredParts", "required_parts", "partsNeeded"],
        "estimatedDuration": ["estimated_duration", "duration", "estimatedTime"],
        "priority": ["severity", "urgency"]
    }

    def __init__(self):
        self.name = "RepairPlanCompletenessEvaluator"

    def __call__(self, *, response: str, **kwargs) -> dict:
        try:
            plan = self._parse_response(response)
        except Exception:
            return {
                "repair_plan_completeness": 0.0,
                "repair_plan_completeness_reason": "Failed to parse repair plan from response."
            }

        found_fields = []
        missing_fields = []

        for field in self.REQUIRED_FIELDS:
            aliases = [field] + self.FIELD_ALIASES.get(field, [])
            field_found = False
            for alias in aliases:
                if alias in plan and plan[alias]:
                    found_fields.append(field)
                    field_found = True
                    break
            if not field_found:
                missing_fields.append(field)

        score = len(found_fields) / len(self.REQUIRED_FIELDS)

        reason = f"Found {len(found_fields)}/{len(self.REQUIRED_FIELDS)} required fields."
        if missing_fields:
            reason += f" Missing: {', '.join(missing_fields)}."

        return {
            "repair_plan_completeness": round(score, 2),
            "repair_plan_completeness_reason": reason,
            "repair_plan_found_fields": found_fields,
            "repair_plan_missing_fields": missing_fields
        }

    def _parse_response(self, response: str) -> dict:
        """Try to extract JSON from the response."""
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            return json.loads(json_match.group())
        return {}


class DiagnosisQualityEvaluator:
    """
    Evaluates the quality of a Fault Diagnosis Agent's root cause analysis.

    Checks:
    - Root cause is identified
    - Multiple possible causes are considered
    - Recommended actions are provided
    - References knowledge base sources
    """

    def __init__(self):
        self.name = "DiagnosisQualityEvaluator"

    def __call__(self, *, response: str, ground_truth: Optional[str] = None, **kwargs) -> dict:
        try:
            diagnosis = self._parse_response(response)
        except Exception:
            return {
                "diagnosis_quality": 0.0,
                "diagnosis_quality_reason": "Failed to parse diagnosis from response."
            }

        score_components = {}

        # Check for root cause identification
        has_root_cause = bool(
            diagnosis.get("RootCause") or
            diagnosis.get("root_cause") or
            diagnosis.get("rootCause")
        )
        score_components["root_cause_identified"] = 1.0 if has_root_cause else 0.0

        # Check for multiple causes considered
        causes = (
            diagnosis.get("Metadata", {}).get("MostLikelyRootCauses", []) or
            diagnosis.get("possible_causes", []) or
            diagnosis.get("most_likely_root_causes", [])
        )
        if len(causes) >= 3:
            score_components["multiple_causes"] = 1.0
        elif len(causes) >= 1:
            score_components["multiple_causes"] = 0.5
        else:
            score_components["multiple_causes"] = 0.0

        # Check for severity assessment
        has_severity = bool(
            diagnosis.get("Severity") or
            diagnosis.get("severity")
        )
        score_components["severity_assessed"] = 1.0 if has_severity else 0.0

        # Check for KB reference
        metadata = diagnosis.get("Metadata", {})
        has_kb_ref = bool(
            metadata.get("KBReference") or
            metadata.get("KBArticleId") or
            diagnosis.get("kb_reference")
        )
        score_components["kb_referenced"] = 1.0 if has_kb_ref else 0.0

        # Weighted composite score
        weights = {
            "root_cause_identified": 0.4,
            "multiple_causes": 0.2,
            "severity_assessed": 0.2,
            "kb_referenced": 0.2
        }
        score = sum(score_components[k] * weights[k] for k in weights)

        reason_parts = []
        if not has_root_cause:
            reason_parts.append("No root cause identified.")
        if len(causes) < 1:
            reason_parts.append("No alternative causes considered.")
        if not has_severity:
            reason_parts.append("Missing severity assessment.")
        if not has_kb_ref:
            reason_parts.append("No knowledge base reference.")
        if not reason_parts:
            reason_parts.append("Comprehensive diagnosis with root cause, alternatives, severity, and KB reference.")

        return {
            "diagnosis_quality": round(score, 2),
            "diagnosis_quality_reason": " ".join(reason_parts),
            "diagnosis_quality_details": score_components
        }

    def _parse_response(self, response: str) -> dict:
        """Try to extract JSON from the response."""
        json_match = re.search(r'\{[\s\S]*\}', response)
        if json_match:
            return json.loads(json_match.group())
        return {}
