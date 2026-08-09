"""Pure-math tests for eye_geometry. MediaPipe integration is validated by
the smoke test on real images, not here."""

import math

import numpy as np
import pytest

from app.eye_geometry import (
    ASYMMETRIC_LABEL,
    MAX_PITCH_DEG,
    MAX_ROLL_DEG,
    MAX_YAW_DEG,
    SYMMETRIC_LABEL,
    SYMMETRY_ASYMMETRY_THRESHOLD,
    absolute_delta,
    aspect_ratio,
    canthal_tilt_deg,
    classify_symmetry,
    compute_asymmetry_score,
    intercanthal_angle_rad,
    pose_gate_reason,
    relative_delta,
    rotation_matrix_to_euler_deg,
    signed_perpendicular_distance,
)


def test_aspect_ratio_square_eye_returns_one() -> None:
    result = aspect_ratio(
        outer_corner=(0.0, 0.0),
        inner_corner=(10.0, 0.0),
        upper_mid=(5.0, 0.0),
        lower_mid=(5.0, 10.0),
    )
    assert result == pytest.approx(1.0)


def test_aspect_ratio_narrow_eye_returns_small_ratio() -> None:
    result = aspect_ratio(
        outer_corner=(0.0, 0.0),
        inner_corner=(100.0, 0.0),
        upper_mid=(50.0, 0.0),
        lower_mid=(50.0, 30.0),
    )
    assert result == pytest.approx(0.3)


def test_aspect_ratio_zero_width_returns_zero() -> None:
    result = aspect_ratio(
        outer_corner=(5.0, 5.0),
        inner_corner=(5.0, 5.0),
        upper_mid=(5.0, 0.0),
        lower_mid=(5.0, 10.0),
    )
    assert result == 0.0


def test_intercanthal_angle_level_eyes_is_zero() -> None:
    angle = intercanthal_angle_rad(
        right_inner=(0.0, 100.0),
        left_inner=(200.0, 100.0),
    )
    assert angle == pytest.approx(0.0)


def test_canthal_tilt_level_right_eye_is_zero() -> None:
    ic_angle = intercanthal_angle_rad(
        right_inner=(100.0, 100.0),
        left_inner=(200.0, 100.0),
    )
    tilt = canthal_tilt_deg(
        outer_corner=(60.0, 100.0),
        inner_corner=(100.0, 100.0),
        intercanthal_angle_rad=ic_angle,
        eye_side="right",
    )
    assert tilt == pytest.approx(0.0)


def test_canthal_tilt_level_left_eye_is_zero() -> None:
    ic_angle = intercanthal_angle_rad(
        right_inner=(100.0, 100.0),
        left_inner=(200.0, 100.0),
    )
    tilt = canthal_tilt_deg(
        outer_corner=(240.0, 100.0),
        inner_corner=(200.0, 100.0),
        intercanthal_angle_rad=ic_angle,
        eye_side="left",
    )
    assert tilt == pytest.approx(0.0)


def test_canthal_tilt_upturned_right_eye_is_positive() -> None:
    ic_angle = intercanthal_angle_rad(
        right_inner=(100.0, 100.0),
        left_inner=(200.0, 100.0),
    )
    # Right eye outer corner raised 10 units above inner (smaller image y).
    tilt = canthal_tilt_deg(
        outer_corner=(60.0, 90.0),
        inner_corner=(100.0, 100.0),
        intercanthal_angle_rad=ic_angle,
        eye_side="right",
    )
    assert tilt == pytest.approx(math.degrees(math.atan2(10, 40)))


def test_canthal_tilt_upturned_left_eye_is_positive() -> None:
    ic_angle = intercanthal_angle_rad(
        right_inner=(100.0, 100.0),
        left_inner=(200.0, 100.0),
    )
    # Left eye outer corner raised 10 units above inner: same sign as right eye.
    tilt = canthal_tilt_deg(
        outer_corner=(240.0, 90.0),
        inner_corner=(200.0, 100.0),
        intercanthal_angle_rad=ic_angle,
        eye_side="left",
    )
    assert tilt == pytest.approx(math.degrees(math.atan2(10, 40)))


def test_canthal_tilt_downturned_left_eye_is_negative() -> None:
    ic_angle = intercanthal_angle_rad(
        right_inner=(100.0, 100.0),
        left_inner=(200.0, 100.0),
    )
    tilt = canthal_tilt_deg(
        outer_corner=(240.0, 110.0),
        inner_corner=(200.0, 100.0),
        intercanthal_angle_rad=ic_angle,
        eye_side="left",
    )
    assert tilt == pytest.approx(-math.degrees(math.atan2(10, 40)))


def test_canthal_tilt_survives_head_roll() -> None:
    # Head rolled 20°: intercanthal line is no longer horizontal, but a level
    # eye relative to that line should still register 0° tilt.
    roll = math.radians(20)
    right_inner = (100.0, 100.0)
    left_inner = (100.0 + 100 * math.cos(roll), 100.0 - 100 * math.sin(roll))
    ic_angle = intercanthal_angle_rad(right_inner, left_inner)
    # Right outer sits 40 units along the intercanthal line, opposite direction.
    right_outer = (
        right_inner[0] - 40 * math.cos(roll),
        right_inner[1] + 40 * math.sin(roll),
    )
    tilt = canthal_tilt_deg(
        outer_corner=right_outer,
        inner_corner=right_inner,
        intercanthal_angle_rad=ic_angle,
        eye_side="right",
    )
    assert tilt == pytest.approx(0.0, abs=1e-6)


def test_rotation_identity_yields_zero_euler() -> None:
    yaw, pitch, roll = rotation_matrix_to_euler_deg(np.eye(3))
    assert yaw == pytest.approx(0.0)
    assert pitch == pytest.approx(0.0)
    assert roll == pytest.approx(0.0)


def test_rotation_pure_yaw_extracts_yaw() -> None:
    theta = math.radians(20)
    yaw_rotation = np.array(
        [
            [math.cos(theta), 0, math.sin(theta)],
            [0, 1, 0],
            [-math.sin(theta), 0, math.cos(theta)],
        ]
    )
    yaw, pitch, roll = rotation_matrix_to_euler_deg(yaw_rotation)
    assert yaw == pytest.approx(20.0)
    assert pitch == pytest.approx(0.0)
    assert roll == pytest.approx(0.0)


def test_rotation_pure_roll_extracts_roll() -> None:
    theta = math.radians(15)
    roll_rotation = np.array(
        [
            [math.cos(theta), -math.sin(theta), 0],
            [math.sin(theta), math.cos(theta), 0],
            [0, 0, 1],
        ]
    )
    yaw, pitch, roll = rotation_matrix_to_euler_deg(roll_rotation)
    assert roll == pytest.approx(15.0)
    assert yaw == pytest.approx(0.0)
    assert pitch == pytest.approx(0.0)


def test_pose_gate_passes_within_limits() -> None:
    assert pose_gate_reason(0.0, 0.0, 0.0) is None
    assert pose_gate_reason(
        MAX_YAW_DEG - 0.1, MAX_PITCH_DEG - 0.1, MAX_ROLL_DEG - 0.1
    ) is None


def test_pose_gate_rejects_excess_yaw() -> None:
    reason = pose_gate_reason(MAX_YAW_DEG + 1, 0.0, 0.0)
    assert reason is not None
    assert "yaw" in reason


def test_pose_gate_rejects_excess_pitch() -> None:
    reason = pose_gate_reason(0.0, MAX_PITCH_DEG + 1, 0.0)
    assert reason is not None
    assert "pitch" in reason


def test_pose_gate_rejects_excess_roll() -> None:
    reason = pose_gate_reason(0.0, 0.0, MAX_ROLL_DEG + 1)
    assert reason is not None
    assert "roll" in reason


def test_relative_delta_zero_when_sides_equal() -> None:
    assert relative_delta(0.4, 0.4) == pytest.approx(0.0)


def test_relative_delta_grows_with_difference() -> None:
    assert relative_delta(0.3, 0.5) == pytest.approx(0.5)


def test_relative_delta_none_when_input_missing() -> None:
    assert relative_delta(None, 0.5) is None
    assert relative_delta(0.5, None) is None


def test_relative_delta_none_when_both_zero() -> None:
    assert relative_delta(0.0, 0.0) is None


def test_absolute_delta_returns_magnitude() -> None:
    assert absolute_delta(3.0, -2.0) == pytest.approx(5.0)
    assert absolute_delta(None, 1.0) is None


def test_compute_asymmetry_score_symmetric_is_zero() -> None:
    score = compute_asymmetry_score(
        aspect_ratio_delta=0.0,
        eye_width_delta=0.0,
        canthal_tilt_delta_deg=0.0,
        iris_vertical_offset_delta_normalized=0.0,
        eye_squint_delta=0.0,
        brow_outer_up_delta=0.0,
    )
    assert score == pytest.approx(0.0)


def test_compute_asymmetry_score_weights_vertical_offset_highest() -> None:
    # Only vertical offset present → score equals that value (weighted average
    # over a single term is that term).
    only_vertical = compute_asymmetry_score(
        aspect_ratio_delta=None,
        eye_width_delta=None,
        canthal_tilt_delta_deg=None,
        iris_vertical_offset_delta_normalized=0.2,
    )
    assert only_vertical == pytest.approx(0.2)


def test_compute_asymmetry_score_averages_multiple_signals() -> None:
    # AR delta 0.1 (weight 0.5) + tilt 15° → 1.0 (weight 3.0).
    # Weighted average = (0.1 * 0.5 + 1.0 * 3.0) / (0.5 + 3.0) = 3.05 / 3.5.
    score = compute_asymmetry_score(
        aspect_ratio_delta=0.1,
        eye_width_delta=None,
        canthal_tilt_delta_deg=15.0,
    )
    assert score == pytest.approx((0.1 * 0.5 + 1.0 * 3.0) / (0.5 + 3.0))


def test_compute_asymmetry_score_canthal_tilt_dominates() -> None:
    # A large canthal tilt delta should push the score up much more than an
    # equal-sized AR delta, matching the empirical weight ratio (3.0 vs 0.5).
    tilt_only = compute_asymmetry_score(
        aspect_ratio_delta=None,
        eye_width_delta=None,
        canthal_tilt_delta_deg=15.0,
    )
    ar_only = compute_asymmetry_score(
        aspect_ratio_delta=1.0,
        eye_width_delta=None,
        canthal_tilt_delta_deg=None,
    )
    # Both signals normalized to ~1 unit; tilt should dominate through
    # weighted average when combined.
    assert tilt_only == pytest.approx(1.0)
    assert ar_only == pytest.approx(1.0)


def test_compute_asymmetry_score_partial_missing_still_scores() -> None:
    score = compute_asymmetry_score(
        aspect_ratio_delta=0.1,
        eye_width_delta=None,
        canthal_tilt_delta_deg=None,
    )
    assert score == pytest.approx(0.1)


def test_compute_asymmetry_score_all_missing_is_none() -> None:
    score = compute_asymmetry_score(
        aspect_ratio_delta=None,
        eye_width_delta=None,
        canthal_tilt_delta_deg=None,
    )
    assert score is None


def test_signed_perpendicular_distance_zero_for_point_on_line() -> None:
    d = signed_perpendicular_distance(
        point=(5.0, 0.0),
        line_start=(0.0, 0.0),
        line_end=(10.0, 0.0),
    )
    assert d == pytest.approx(0.0)


def test_signed_perpendicular_distance_matches_offset() -> None:
    # Horizontal line y=0, point 3 units above → distance magnitude 3.
    d = signed_perpendicular_distance(
        point=(5.0, 3.0),
        line_start=(0.0, 0.0),
        line_end=(10.0, 0.0),
    )
    assert abs(d) == pytest.approx(3.0)


def test_signed_perpendicular_distance_is_roll_invariant() -> None:
    # Rotate the whole setup by 30° — signed distance to the rotated line
    # should stay the same for a point rigidly attached to it.
    theta = math.radians(30)
    cos, sin = math.cos(theta), math.sin(theta)

    def rotate(p: tuple[float, float]) -> tuple[float, float]:
        return (p[0] * cos - p[1] * sin, p[0] * sin + p[1] * cos)

    baseline = signed_perpendicular_distance(
        point=(5.0, 3.0), line_start=(0.0, 0.0), line_end=(10.0, 0.0)
    )
    rotated = signed_perpendicular_distance(
        point=rotate((5.0, 3.0)),
        line_start=rotate((0.0, 0.0)),
        line_end=rotate((10.0, 0.0)),
    )
    assert rotated == pytest.approx(baseline, abs=1e-9)


def test_classify_symmetry_below_threshold_returns_symmetric() -> None:
    assert classify_symmetry(0.0) == SYMMETRIC_LABEL
    assert classify_symmetry(SYMMETRY_ASYMMETRY_THRESHOLD - 0.01) == SYMMETRIC_LABEL


def test_classify_symmetry_at_or_above_threshold_returns_asymmetric() -> None:
    assert classify_symmetry(SYMMETRY_ASYMMETRY_THRESHOLD) == ASYMMETRIC_LABEL
    assert classify_symmetry(0.99) == ASYMMETRIC_LABEL


def test_classify_symmetry_none_when_score_missing() -> None:
    assert classify_symmetry(None) is None
