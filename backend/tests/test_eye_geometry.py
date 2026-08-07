"""Pure-math tests for eye_geometry. MediaPipe integration is validated by
the smoke test on real images, not here."""

import math

import numpy as np
import pytest

from app.eye_geometry import (
    MAX_PITCH_DEG,
    MAX_ROLL_DEG,
    MAX_YAW_DEG,
    aspect_ratio,
    canthal_tilt_deg,
    intercanthal_angle_rad,
    pose_gate_reason,
    rotation_matrix_to_euler_deg,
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
