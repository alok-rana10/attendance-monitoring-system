import pytest

from app.analytics import calculate_attendance_analysis


def test_shortage_calculation_uses_ceiling_for_consecutive_recovery():
    result = calculate_attendance_analysis(
        attended_classes=3,
        missed_classes=2,
        total_classes=5,
        remaining_classes=4,
        threshold=75,
    )
    assert result["attendance_percentage"] == 60.0
    assert result["is_shortage"] is True
    assert result["classes_needed_consecutively"] == 3
    assert result["required_future_attendance"] == 4
    assert result["target_achievable"] is True
    assert result["predicted_final_percentage"] == 60.0


def test_no_history_does_not_report_zero_percent_and_uses_future_schedule():
    result = calculate_attendance_analysis(
        attended_classes=0,
        missed_classes=0,
        total_classes=0,
        remaining_classes=4,
        threshold=75,
    )
    assert result["attendance_percentage"] is None
    assert result["is_shortage"] is False
    assert result["classes_needed_consecutively"] == 0
    assert result["required_future_attendance"] == 3
    assert result["target_achievable"] is True
    assert result["risk_category"] == "high"
    assert result["predicted_final_percentage"] == 75.0


def test_no_history_and_no_future_classes_is_unknown_not_zero():
    result = calculate_attendance_analysis(0, 0, 0, remaining_classes=0)
    assert result["attendance_percentage"] is None
    assert result["required_future_attendance"] is None
    assert result["target_achievable"] is False
    assert result["risk_category"] == "unknown"
    assert result["predicted_final_percentage"] is None


def test_excused_classes_are_outside_attendance_denominator():
    result = calculate_attendance_analysis(
        attended_classes=2,
        missed_classes=0,
        excused_classes=1,
        total_classes=3,
        remaining_classes=0,
    )
    assert result["attendance_percentage"] == 100.0
    assert result["effective_classes"] == 2
    assert result["total_classes"] == 3
    assert result["is_shortage"] is False


def test_unmarked_conducted_classes_count_as_missed():
    result = calculate_attendance_analysis(
        attended_classes=1,
        missed_classes=2,
        total_classes=3,
        remaining_classes=3,
        threshold=75,
    )
    assert result["attendance_percentage"] == pytest.approx(33.3)
    assert result["missed_classes"] == 2
    assert result["classes_needed_consecutively"] == 5


def test_changing_threshold_recalculates_shortage_and_required_future():
    lower = calculate_attendance_analysis(3, 1, 4, remaining_classes=0, threshold=70)
    higher = calculate_attendance_analysis(3, 1, 4, remaining_classes=0, threshold=76)
    assert lower["is_shortage"] is False
    assert lower["required_future_attendance"] == 0
    assert higher["is_shortage"] is True
    assert higher["classes_needed_consecutively"] == 1
    assert higher["required_future_attendance"] == 1
    assert higher["target_achievable"] is False


def test_perfect_attendance_with_full_attendance_target():
    result = calculate_attendance_analysis(
        attended_classes=4,
        missed_classes=0,
        total_classes=4,
        remaining_classes=3,
        threshold=100,
    )
    assert result["classes_needed_consecutively"] == 0
    assert result["required_future_attendance"] == 3
    assert result["target_achievable"] is True
    assert result["risk_category"] == "high"


def test_full_attendance_target_is_impossible_after_an_absence():
    result = calculate_attendance_analysis(
        attended_classes=4,
        missed_classes=1,
        total_classes=5,
        remaining_classes=3,
        threshold=100,
    )
    assert result["classes_needed_consecutively"] is None
    assert result["required_future_attendance"] == 4
    assert result["target_achievable"] is False
    assert result["risk_category"] == "critical"


def test_target_above_one_hundred_is_impossible_and_zero_target_is_valid():
    impossible = calculate_attendance_analysis(
        1, 1, 2, remaining_classes=5, threshold=101
    )
    zero_target = calculate_attendance_analysis(
        1, 1, 2, remaining_classes=0, threshold=0
    )
    assert impossible["target_valid"] is False
    assert impossible["required_future_attendance"] is None
    assert impossible["target_achievable"] is False
    assert zero_target["target_valid"] is True
    assert zero_target["is_shortage"] is False
    assert zero_target["required_future_attendance"] == 0
    assert zero_target["target_achievable"] is True


@pytest.mark.parametrize(
    "values",
    [
        {"attended_classes": -1, "missed_classes": 1, "total_classes": 0},
        {"attended_classes": 2, "missed_classes": 0, "total_classes": 1},
        {"attended_classes": 1.5, "missed_classes": 0, "total_classes": 2},
    ],
)
def test_invalid_class_counts_are_rejected(values):
    with pytest.raises(ValueError):
        calculate_attendance_analysis(**values)


@pytest.mark.parametrize("threshold", [-0.1, 100.1, float("nan"), float("inf")])
def test_invalid_thresholds_are_not_silently_accepted(threshold):
    result = calculate_attendance_analysis(1, 0, 1, threshold=threshold)
    assert result["target_valid"] is False
    assert result["risk_category"] == "unknown"


def test_recovery_and_future_requirements_are_minimal_for_small_count_ranges():
    for attended in range(5):
        for missed in range(5):
            effective = attended + missed
            for remaining in range(5):
                for threshold in (1, 50, 70, 75, 90, 100):
                    result = calculate_attendance_analysis(
                        attended,
                        missed,
                        effective,
                        remaining_classes=remaining,
                        threshold=threshold,
                    )

                    recovery = result["classes_needed_consecutively"]
                    if effective and attended / effective < threshold / 100:
                        if threshold == 100:
                            assert recovery is None
                        else:
                            assert (attended + recovery) / (effective + recovery) >= threshold / 100
                            if recovery:
                                assert (attended + recovery - 1) / (effective + recovery - 1) < threshold / 100

                    future_needed = result["required_future_attendance"]
                    if effective + remaining == 0:
                        assert future_needed is None
                        continue
                    assert future_needed is not None
                    assert (attended + future_needed) / (effective + remaining) >= threshold / 100
                    if future_needed:
                        assert (attended + future_needed - 1) / (effective + remaining) < threshold / 100
                    assert result["target_achievable"] is (future_needed <= remaining)
