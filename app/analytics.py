from pathlib import Path
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP

from sqlalchemy import text

from app.extensions import db
from app.sql_queries import load_queries

_ANALYTICS_QUERY_FILE = (
    Path(__file__).resolve().parent.parent / "sql" / "analytics_queries.sql"
)
ANALYTICS_QUERIES = load_queries(_ANALYTICS_QUERY_FILE)


def _count(value, name):
    try:
        numeric_value = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a non-negative integer.") from error
    if not numeric_value.is_finite() or numeric_value < 0:
        raise ValueError(f"{name} must be a non-negative integer.")
    integral_value = numeric_value.to_integral_value()
    if numeric_value != integral_value:
        raise ValueError(f"{name} must be a non-negative integer.")
    return int(integral_value)


def _percentage(attended, denominator):
    if denominator == 0:
        return None
    return float(
        (Decimal(attended) * Decimal(100) / Decimal(denominator)).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP
        )
    )


def _ceil(value):
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def calculate_attendance_analysis(
    attended_classes,
    missed_classes,
    total_classes,
    excused_classes=0,
    remaining_classes=0,
    threshold=75,
):
    """Return attendance status and non-guaranteed future scenarios for one enrollment."""
    attended = _count(attended_classes, "attended_classes")
    missed = _count(missed_classes, "missed_classes")
    total = _count(total_classes, "total_classes")
    excused = _count(excused_classes, "excused_classes")
    remaining = _count(remaining_classes, "remaining_classes")
    if attended + missed + excused > total:
        raise ValueError("Attendance counts cannot exceed total conducted classes.")

    try:
        target = Decimal(str(threshold))
    except (InvalidOperation, ValueError) as error:
        raise ValueError("threshold must be a number from 0 to 100.") from error
    if not target.is_finite() or target < 0 or target > 100:
        valid_target = False
        target_ratio = None
    else:
        valid_target = True
        target_ratio = target / Decimal(100)

    effective = attended + missed
    current_ratio = Decimal(attended) / Decimal(effective) if effective else None
    current_percentage = _percentage(attended, effective)
    current_shortage = (
        current_ratio is not None
        and valid_target
        and current_ratio < target_ratio
    )

    consecutive_needed = None
    future_needed = None
    achievable = False
    if valid_target:
        if current_ratio is None or current_ratio >= target_ratio:
            consecutive_needed = 0
        elif target_ratio < 1:
            recovery_count = (
                target_ratio * effective - attended
            ) / (Decimal(1) - target_ratio)
            consecutive_needed = max(0, _ceil(recovery_count))

        future_total = effective + remaining
        if future_total > 0:
            future_needed = max(
                0,
                _ceil(target_ratio * future_total - attended),
            )
            achievable = future_needed <= remaining

    scenario_rates = {
        "attend_all": Decimal(1),
        "recent_pace": current_ratio if current_ratio is not None else (
            target_ratio if valid_target else Decimal(0)
        ),
        "miss_all": Decimal(0),
    }
    scenarios = {}
    future_total = effective + remaining
    for name, future_rate in scenario_rates.items():
        if future_total == 0:
            scenarios[name] = None
            continue
        projected_attended = Decimal(attended) + future_rate * remaining
        scenarios[name] = float(
            (projected_attended * Decimal(100) / future_total).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            )
        )

    if not valid_target or future_total == 0:
        risk = "unknown"
    elif not achievable:
        risk = "critical"
    elif remaining and future_needed / remaining >= 0.75:
        risk = "high"
    elif current_shortage or (remaining and future_needed / remaining >= 0.5):
        risk = "moderate"
    else:
        risk = "low"

    return {
        "attended_classes": attended,
        "missed_classes": missed,
        "total_classes": total,
        "excused_classes": excused,
        "effective_classes": effective,
        "remaining_classes": remaining,
        "attendance_percentage": current_percentage,
        "threshold": float(target) if valid_target else None,
        "is_shortage": current_shortage,
        "target_valid": valid_target,
        "classes_needed_consecutively": consecutive_needed,
        "required_future_attendance": future_needed,
        "target_achievable": achievable,
        "predicted_final_percentage": scenarios["recent_pace"],
        "predicted_scenarios": scenarios,
        "risk_category": risk,
    }


def _analytics_rows(query_name, parameters=None):
    try:
        query = ANALYTICS_QUERIES[query_name]
    except KeyError as error:
        raise ValueError(f"Unknown analytics query: {query_name}") from error
    result = db.session.execute(text(query), parameters or {})
    return [dict(row) for row in result.mappings().all()]


def _analytics_row(query_name, parameters=None):
    rows = _analytics_rows(query_name, parameters)
    return rows[0] if rows else None


def get_dashboard_analytics(threshold, student_id=None, faculty_user_id=None):
    filters = {
        "threshold": threshold,
        "student_id": student_id,
        "faculty_user_id": faculty_user_id,
    }
    summary = _analytics_row("analytics_shortage_summary", filters)
    enrollments = _analytics_rows("analytics_enrollment_rows", filters)
    for enrollment in enrollments:
        enrollment.update(
            calculate_attendance_analysis(
                attended_classes=enrollment["attended_classes"],
                missed_classes=enrollment["missed_classes"],
                total_classes=enrollment["total_classes"],
                excused_classes=enrollment["excused_classes"],
                remaining_classes=enrollment["remaining_classes"],
                threshold=threshold,
            )
        )

    subject_rows = _analytics_rows("analytics_subject_summary", filters)
    shortage_rows = _analytics_rows("analytics_shortage_list", filters)
    for shortage in shortage_rows:
        analysis = calculate_attendance_analysis(
            attended_classes=shortage["attended_classes"],
            missed_classes=shortage["missed_classes"],
            total_classes=shortage["total_classes"],
            excused_classes=shortage["excused_classes"],
            remaining_classes=shortage["remaining_classes"],
            threshold=threshold,
        )
        shortage.update(analysis)

    trends = _analytics_rows("analytics_attendance_trend", filters)
    trends.reverse()
    result = {
        "threshold": float(threshold),
        "summary": summary or {
            "active_enrollments": 0,
            "enrollments_with_data": 0,
            "enrollments_without_data": 0,
            "shortage_count": 0,
            "total_attended": 0,
            "total_missed": 0,
            "average_attendance": 0,
        },
        "enrollments": enrollments,
        "shortages": shortage_rows,
        "subjects": subject_rows,
        "distribution": _analytics_rows("analytics_attendance_distribution", filters),
        "trend": trends,
    }
    if student_id is None and faculty_user_id is None:
        result["students"] = _analytics_rows(
            "analytics_student_summary", {"threshold": threshold}
        )
        result["faculty_statistics"] = _analytics_rows(
            "analytics_faculty_statistics", {"threshold": threshold}
        )
    return result
