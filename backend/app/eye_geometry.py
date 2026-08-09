"""MediaPipe-based geometric feature extraction for eye classification.

Offline calibration and, later, runtime pipeline share this module.
Only imports mediapipe when a function that needs it is called, so tests and
callers that don't touch geometry are unaffected by the heavy dependency.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from io import BytesIO
import math
from pathlib import Path
from typing import Any, Literal
import urllib.request

import numpy as np


EyeSide = Literal["left", "right"]


# --- Constants: canonical MediaPipe face-mesh landmark indices --------------
# Naming is subject-relative (as in the project brief). MediaPipe's canonical
# face looks toward the viewer, so subject's right eye is on the image's left.

RIGHT_EYE_OUTER = 33
RIGHT_EYE_INNER = 133
RIGHT_EYE_UPPER_MID = 159
RIGHT_EYE_LOWER_MID = 145
RIGHT_IRIS_CENTER = 468
RIGHT_IRIS_LEFT = 469
RIGHT_IRIS_TOP = 470
RIGHT_IRIS_RIGHT = 471
RIGHT_IRIS_BOTTOM = 472

LEFT_EYE_OUTER = 263
LEFT_EYE_INNER = 362
LEFT_EYE_UPPER_MID = 386
LEFT_EYE_LOWER_MID = 374
LEFT_IRIS_CENTER = 473
LEFT_IRIS_LEFT = 474
LEFT_IRIS_TOP = 475
LEFT_IRIS_RIGHT = 476
LEFT_IRIS_BOTTOM = 477


# --- Pose gate thresholds (frontal photo requirement) -----------------------

MAX_YAW_DEG = 15.0
MAX_PITCH_DEG = 15.0
MAX_ROLL_DEG = 25.0


# --- Model file management --------------------------------------------------

FACE_LANDMARKER_MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
    "face_landmarker/float16/latest/face_landmarker.task"
)
DEFAULT_MODEL_FILENAME = "face_landmarker.task"


def ensure_face_landmarker_model(target_dir: Path) -> Path:
    """Download the FaceLandmarker .task model on first use; return its path."""
    target_dir.mkdir(parents=True, exist_ok=True)
    model_path = target_dir / DEFAULT_MODEL_FILENAME
    if model_path.exists() and model_path.stat().st_size > 0:
        return model_path
    tmp_path = model_path.with_suffix(model_path.suffix + ".part")
    with urllib.request.urlopen(FACE_LANDMARKER_MODEL_URL) as response:
        tmp_path.write_bytes(response.read())
    tmp_path.rename(model_path)
    return model_path


# --- Feature dataclass ------------------------------------------------------


@dataclass(frozen=True)
class EyeGeometryFeatures:
    face_detected: bool
    pose_gate_ok: bool
    pose_gate_reason: str | None
    head_yaw_deg: float | None
    head_pitch_deg: float | None
    head_roll_deg: float | None
    iris_diameter_left_px: float | None
    iris_diameter_right_px: float | None
    iris_diameter_mean_px: float | None
    aspect_ratio_left: float | None
    aspect_ratio_right: float | None
    aspect_ratio_mean: float | None
    canthal_tilt_left_deg: float | None
    canthal_tilt_right_deg: float | None
    canthal_tilt_mean_deg: float | None
    eye_width_left_px: float | None
    eye_width_right_px: float | None
    intercanthal_distance_px: float | None
    spacing_ratio: float | None
    eye_squint_left: float | None
    eye_squint_right: float | None
    brow_inner_up: float | None
    brow_outer_up_left: float | None
    brow_outer_up_right: float | None
    aspect_ratio_delta: float | None
    canthal_tilt_delta_deg: float | None
    eye_width_delta: float | None
    iris_diameter_delta: float | None
    eye_squint_delta: float | None
    brow_outer_up_delta: float | None
    iris_vertical_offset_left_px: float | None
    iris_vertical_offset_right_px: float | None
    iris_vertical_offset_delta_normalized: float | None
    upper_lid_to_iris_top_left_px: float | None
    upper_lid_to_iris_top_right_px: float | None
    upper_lid_to_iris_top_delta_normalized: float | None
    asymmetry_score: float | None
    image_width_px: int | None
    image_height_px: int | None
    error: str | None

    def to_row(self) -> dict[str, Any]:
        return asdict(self)


_EMPTY_FLOAT_FIELDS = (
    "head_yaw_deg",
    "head_pitch_deg",
    "head_roll_deg",
    "iris_diameter_left_px",
    "iris_diameter_right_px",
    "iris_diameter_mean_px",
    "aspect_ratio_left",
    "aspect_ratio_right",
    "aspect_ratio_mean",
    "canthal_tilt_left_deg",
    "canthal_tilt_right_deg",
    "canthal_tilt_mean_deg",
    "eye_width_left_px",
    "eye_width_right_px",
    "intercanthal_distance_px",
    "spacing_ratio",
    "eye_squint_left",
    "eye_squint_right",
    "brow_inner_up",
    "brow_outer_up_left",
    "brow_outer_up_right",
    "aspect_ratio_delta",
    "canthal_tilt_delta_deg",
    "eye_width_delta",
    "iris_diameter_delta",
    "eye_squint_delta",
    "brow_outer_up_delta",
    "iris_vertical_offset_left_px",
    "iris_vertical_offset_right_px",
    "iris_vertical_offset_delta_normalized",
    "upper_lid_to_iris_top_left_px",
    "upper_lid_to_iris_top_right_px",
    "upper_lid_to_iris_top_delta_normalized",
    "asymmetry_score",
)


def _empty_features(
    *,
    error: str | None,
    face_detected: bool = False,
    image_width_px: int | None = None,
    image_height_px: int | None = None,
) -> EyeGeometryFeatures:
    kwargs: dict[str, Any] = {name: None for name in _EMPTY_FLOAT_FIELDS}
    return EyeGeometryFeatures(
        face_detected=face_detected,
        pose_gate_ok=False,
        pose_gate_reason=None,
        image_width_px=image_width_px,
        image_height_px=image_height_px,
        error=error,
        **kwargs,
    )


# --- FaceLandmarker factory -------------------------------------------------


def create_face_landmarker(model_path: Path):
    """Build a FaceLandmarker with iris + blendshapes + transformation matrix."""
    import mediapipe as mp

    base_options = mp.tasks.BaseOptions(model_asset_path=str(model_path))
    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=base_options,
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
        num_faces=1,
        output_face_blendshapes=True,
        output_facial_transformation_matrixes=True,
    )
    return mp.tasks.vision.FaceLandmarker.create_from_options(options)


# --- Pure geometry (unit-testable, no mediapipe required) -------------------


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def aspect_ratio(
    outer_corner: tuple[float, float],
    inner_corner: tuple[float, float],
    upper_mid: tuple[float, float],
    lower_mid: tuple[float, float],
) -> float:
    width = _distance(outer_corner, inner_corner)
    if width <= 0:
        return 0.0
    height = _distance(upper_mid, lower_mid)
    return height / width


def canthal_tilt_deg(
    outer_corner: tuple[float, float],
    inner_corner: tuple[float, float],
    intercanthal_angle_rad: float,
    *,
    eye_side: EyeSide,
) -> float:
    """Angle by which the outer canthus rises above the intercanthal line.

    Positive = upturned (outer higher than inner) for BOTH eyes. Negative =
    downturned. Rotates the (inner -> outer) vector into a frame where the
    intercanthal line is horizontal, then reflects x for the right eye so both
    sides use the same sign convention.
    """
    dx = outer_corner[0] - inner_corner[0]
    dy_math = -(outer_corner[1] - inner_corner[1])
    cos_ic = math.cos(intercanthal_angle_rad)
    sin_ic = math.sin(intercanthal_angle_rad)
    rot_x = dx * cos_ic + dy_math * sin_ic
    rot_y = -dx * sin_ic + dy_math * cos_ic
    if eye_side == "right":
        rot_x = -rot_x
    return math.degrees(math.atan2(rot_y, rot_x))


def intercanthal_angle_rad(
    right_inner: tuple[float, float],
    left_inner: tuple[float, float],
) -> float:
    """Angle of the line between the two inner canthi. y-axis flipped like above."""
    return math.atan2(
        -(left_inner[1] - right_inner[1]),
        left_inner[0] - right_inner[0],
    )


def rotation_matrix_to_euler_deg(rotation: np.ndarray) -> tuple[float, float, float]:
    """Return (yaw_deg, pitch_deg, roll_deg) from a 3x3 rotation matrix.

    Uses the intrinsic Y-X-Z convention matching MediaPipe's facial transform:
    yaw around Y, pitch around X, roll around Z. Gimbal lock case handled.
    """
    sy = math.sqrt(rotation[0, 0] ** 2 + rotation[1, 0] ** 2)
    if sy > 1e-6:
        pitch = math.atan2(rotation[2, 1], rotation[2, 2])
        yaw = math.atan2(-rotation[2, 0], sy)
        roll = math.atan2(rotation[1, 0], rotation[0, 0])
    else:
        pitch = math.atan2(-rotation[1, 2], rotation[1, 1])
        yaw = math.atan2(-rotation[2, 0], sy)
        roll = 0.0
    return math.degrees(yaw), math.degrees(pitch), math.degrees(roll)


def relative_delta(left: float | None, right: float | None) -> float | None:
    """|L - R| / mean, unitless. None if either side is missing or mean is zero."""
    if left is None or right is None:
        return None
    denom = (abs(left) + abs(right)) / 2
    if denom == 0:
        return None
    return abs(left - right) / denom


def absolute_delta(left: float | None, right: float | None) -> float | None:
    if left is None or right is None:
        return None
    return abs(left - right)


CANTHAL_TILT_NORMALIZATION_DEG = 15.0

# Threshold and formula are coupled — recalibrate on any composite change.
# 0.19 chosen from LOOCV against the 19-modell dataset run on ORIGINAL-
# resolution photos (matches production runtime, unlike stored 480px
# thumbnails). Combined canthal + brow_outer_up (equal weights) gives
# 79% LOOCV; canthal-only alone was 68% on originals despite scoring 84%
# on thumbnails — an artefact of low-res smoothing that doesn't reflect
# production behaviour.
SYMMETRY_ASYMMETRY_THRESHOLD = 0.19

SYMMETRIC_LABEL = "szimmetrikus"
ASYMMETRIC_LABEL = "aszimmetrikus"


def signed_perpendicular_distance(
    point: tuple[float, float],
    line_start: tuple[float, float],
    line_end: tuple[float, float],
) -> float:
    """Signed distance from a point to a line (positive = left of direction).

    Roll-invariant when the line is a facial reference like the intercanthal
    line: rotating the whole face rotates the line with it, so the signed
    distance to it stays the same.
    """
    dx = line_end[0] - line_start[0]
    dy = line_end[1] - line_start[1]
    line_length = math.hypot(dx, dy)
    if line_length == 0:
        return 0.0
    return (
        (point[0] - line_start[0]) * -dy + (point[1] - line_start[1]) * dx
    ) / line_length


def classify_symmetry(asymmetry_score: float | None) -> str | None:
    """Map a composite asymmetry score to a symmetry category label.

    Returns None when no score is available. Threshold is a starting guess
    to be tuned by cross-validation against reviewer labels.
    """
    if asymmetry_score is None:
        return None
    return (
        SYMMETRIC_LABEL
        if asymmetry_score < SYMMETRY_ASYMMETRY_THRESHOLD
        else ASYMMETRIC_LABEL
    )


def compute_asymmetry_score(
    *,
    aspect_ratio_delta: float | None,
    eye_width_delta: float | None,
    canthal_tilt_delta_deg: float | None,
    iris_vertical_offset_delta_normalized: float | None = None,
    eye_squint_delta: float | None = None,
    brow_outer_up_delta: float | None = None,
) -> float | None:
    """Canthal + brow_outer_up composite (equal weights, averaged).

    Empirical LOOCV on 19-modell dataset run on ORIGINAL-resolution photos
    (matches production runtime — earlier thumbnail results were an artefact):

        Composite                       LOOCV
        canthal + brow_outer_up (equal) 79%    ← chosen (robust to signal loss)
        brow_outer_up only              79%
        canthal + brow + AR             79%
        canthal only                    68%    (thumbnail: 84% — misleading)
        max(canthal, brow)              74%

    Both signals scale to ~0–1 range (canthal degrees / 15°; brow blendshape
    already 0-1). Averaging keeps the composite in the same range so the
    threshold is comparable. Other MediaPipe deltas (AR, eye width, iris
    vertical offset, iris diameter, eye_squint) have near-zero or negative
    per-signal separation on this dataset and are excluded — they remain
    exposed on the dataclass so the calibration CSV keeps their raw values
    for future experiments with a larger, more diverse dataset.

    Returns None if BOTH canthal_tilt_delta_deg and brow_outer_up_delta are
    missing; returns the single-signal value if only one is present.
    """
    _ = aspect_ratio_delta
    _ = eye_width_delta
    _ = iris_vertical_offset_delta_normalized
    _ = eye_squint_delta
    components: list[float] = []
    if canthal_tilt_delta_deg is not None:
        components.append(canthal_tilt_delta_deg / CANTHAL_TILT_NORMALIZATION_DEG)
    if brow_outer_up_delta is not None:
        components.append(brow_outer_up_delta)
    if not components:
        return None
    return sum(components) / len(components)


def pose_gate_reason(
    yaw_deg: float,
    pitch_deg: float,
    roll_deg: float,
    *,
    max_yaw: float = MAX_YAW_DEG,
    max_pitch: float = MAX_PITCH_DEG,
    max_roll: float = MAX_ROLL_DEG,
) -> str | None:
    if abs(yaw_deg) > max_yaw:
        return f"yaw {yaw_deg:+.1f}° exceeds ±{max_yaw:.0f}°"
    if abs(pitch_deg) > max_pitch:
        return f"pitch {pitch_deg:+.1f}° exceeds ±{max_pitch:.0f}°"
    if abs(roll_deg) > max_roll:
        return f"roll {roll_deg:+.1f}° exceeds ±{max_roll:.0f}°"
    return None


# --- Blendshape lookup -------------------------------------------------------


_BLENDSHAPE_NAMES_OF_INTEREST = (
    "eyeSquintLeft",
    "eyeSquintRight",
    "browInnerUp",
    "browOuterUpLeft",
    "browOuterUpRight",
)


def _blendshape_lookup(blendshapes_list: Any) -> dict[str, float]:
    if not blendshapes_list:
        return {}
    return {
        category.category_name: float(category.score)
        for category in blendshapes_list
        if category.category_name in _BLENDSHAPE_NAMES_OF_INTEREST
    }


# --- Main entry point --------------------------------------------------------


def extract_features_from_image_bytes(
    image_bytes: bytes,
    landmarker: Any,
) -> EyeGeometryFeatures:
    """Run FaceLandmarker on an in-memory image and compute eye geometry."""
    import mediapipe as mp
    from PIL import Image, ImageOps, UnidentifiedImageError

    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except ImportError:
        pass

    try:
        pil_image = Image.open(BytesIO(image_bytes))
        pil_image = ImageOps.exif_transpose(pil_image)
        if pil_image.mode != "RGB":
            pil_image = pil_image.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        return _empty_features(error=f"image_open_failed: {exc}")

    width_px, height_px = pil_image.size
    rgb_array = np.array(pil_image)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_array)

    result = landmarker.detect(mp_image)
    if not result.face_landmarks:
        return _empty_features(
            error="no_face_detected",
            image_width_px=width_px,
            image_height_px=height_px,
        )

    landmarks = result.face_landmarks[0]
    if len(landmarks) < 478:
        return _empty_features(
            error=f"landmark_count_unexpected: {len(landmarks)}",
            face_detected=True,
            image_width_px=width_px,
            image_height_px=height_px,
        )

    def pixel(index: int) -> tuple[float, float]:
        lm = landmarks[index]
        return (lm.x * width_px, lm.y * height_px)

    # Head pose from the facial transformation matrix.
    yaw_deg = pitch_deg = roll_deg = None
    if result.facial_transformation_matrixes:
        matrix = np.asarray(result.facial_transformation_matrixes[0])
        yaw_deg, pitch_deg, roll_deg = rotation_matrix_to_euler_deg(matrix[:3, :3])

    if yaw_deg is None:
        gate_reason: str | None = "no_pose_matrix"
        gate_ok = False
    else:
        gate_reason = pose_gate_reason(yaw_deg, pitch_deg or 0.0, roll_deg or 0.0)
        gate_ok = gate_reason is None

    right_outer = pixel(RIGHT_EYE_OUTER)
    right_inner = pixel(RIGHT_EYE_INNER)
    right_upper = pixel(RIGHT_EYE_UPPER_MID)
    right_lower = pixel(RIGHT_EYE_LOWER_MID)
    left_outer = pixel(LEFT_EYE_OUTER)
    left_inner = pixel(LEFT_EYE_INNER)
    left_upper = pixel(LEFT_EYE_UPPER_MID)
    left_lower = pixel(LEFT_EYE_LOWER_MID)

    eye_width_right = _distance(right_outer, right_inner)
    eye_width_left = _distance(left_outer, left_inner)
    ar_right = aspect_ratio(right_outer, right_inner, right_upper, right_lower)
    ar_left = aspect_ratio(left_outer, left_inner, left_upper, left_lower)
    ar_mean = (ar_left + ar_right) / 2 if ar_left and ar_right else None

    ic_angle = intercanthal_angle_rad(right_inner, left_inner)
    tilt_right = canthal_tilt_deg(right_outer, right_inner, ic_angle, eye_side="right")
    tilt_left = canthal_tilt_deg(left_outer, left_inner, ic_angle, eye_side="left")
    tilt_mean = (tilt_left + tilt_right) / 2

    intercanthal_px = _distance(right_inner, left_inner)
    eye_width_avg = (eye_width_left + eye_width_right) / 2 if (eye_width_left and eye_width_right) else 0.0
    spacing_ratio = intercanthal_px / eye_width_avg if eye_width_avg > 0 else None

    # Iris diameter = horizontal extent of iris landmarks (left <-> right point).
    iris_right_px = _distance(pixel(RIGHT_IRIS_LEFT), pixel(RIGHT_IRIS_RIGHT))
    iris_left_px = _distance(pixel(LEFT_IRIS_LEFT), pixel(LEFT_IRIS_RIGHT))
    iris_mean_px = (iris_left_px + iris_right_px) / 2 if (iris_left_px and iris_right_px) else None

    blendshapes = _blendshape_lookup(
        result.face_blendshapes[0] if result.face_blendshapes else None
    )
    eye_squint_left = blendshapes.get("eyeSquintLeft")
    eye_squint_right = blendshapes.get("eyeSquintRight")
    brow_outer_up_left = blendshapes.get("browOuterUpLeft")
    brow_outer_up_right = blendshapes.get("browOuterUpRight")

    ar_delta = relative_delta(ar_left or None, ar_right or None)
    width_delta = relative_delta(eye_width_left or None, eye_width_right or None)
    iris_delta = relative_delta(iris_left_px or None, iris_right_px or None)
    tilt_delta = absolute_delta(tilt_left, tilt_right)
    squint_delta = absolute_delta(eye_squint_left, eye_squint_right)
    brow_delta = absolute_delta(brow_outer_up_left, brow_outer_up_right)

    # Roll-invariant vertical asymmetry: how far each iris centre sits from
    # the intercanthal line, expressed in iris-diameter units. Symmetric eyes
    # have both irises the same distance below the intercanthal line.
    right_iris_center = pixel(RIGHT_IRIS_CENTER)
    left_iris_center = pixel(LEFT_IRIS_CENTER)
    iris_vertical_left_px = signed_perpendicular_distance(
        left_iris_center, right_inner, left_inner
    )
    iris_vertical_right_px = signed_perpendicular_distance(
        right_iris_center, right_inner, left_inner
    )
    iris_vertical_delta_norm = None
    if iris_mean_px and iris_mean_px > 0:
        iris_vertical_delta_norm = (
            abs(iris_vertical_left_px - iris_vertical_right_px) / iris_mean_px
        )

    # Eye-openness asymmetry: distance from the upper eyelid midpoint down to
    # the iris top. Bigger = more of the iris visible below the lid. If one
    # eye is more covered than the other, this delta reveals it. Image y grows
    # downward, so distance = iris_top_y - upper_lid_y (positive when lid is
    # above iris top, as expected for an open eye).
    right_iris_top = pixel(RIGHT_IRIS_TOP)
    left_iris_top = pixel(LEFT_IRIS_TOP)
    upper_lid_to_iris_right_px = right_iris_top[1] - right_upper[1]
    upper_lid_to_iris_left_px = left_iris_top[1] - left_upper[1]
    upper_lid_to_iris_delta_norm = None
    if iris_mean_px and iris_mean_px > 0:
        upper_lid_to_iris_delta_norm = (
            abs(upper_lid_to_iris_left_px - upper_lid_to_iris_right_px)
            / iris_mean_px
        )

    asymmetry = compute_asymmetry_score(
        aspect_ratio_delta=ar_delta,
        eye_width_delta=width_delta,
        canthal_tilt_delta_deg=tilt_delta,
        iris_vertical_offset_delta_normalized=iris_vertical_delta_norm,
        eye_squint_delta=squint_delta,
        brow_outer_up_delta=brow_delta,
    )

    return EyeGeometryFeatures(
        face_detected=True,
        pose_gate_ok=gate_ok,
        pose_gate_reason=gate_reason,
        head_yaw_deg=yaw_deg,
        head_pitch_deg=pitch_deg,
        head_roll_deg=roll_deg,
        iris_diameter_left_px=iris_left_px,
        iris_diameter_right_px=iris_right_px,
        iris_diameter_mean_px=iris_mean_px,
        aspect_ratio_left=ar_left,
        aspect_ratio_right=ar_right,
        aspect_ratio_mean=ar_mean,
        canthal_tilt_left_deg=tilt_left,
        canthal_tilt_right_deg=tilt_right,
        canthal_tilt_mean_deg=tilt_mean,
        eye_width_left_px=eye_width_left,
        eye_width_right_px=eye_width_right,
        intercanthal_distance_px=intercanthal_px,
        spacing_ratio=spacing_ratio,
        eye_squint_left=eye_squint_left,
        eye_squint_right=eye_squint_right,
        brow_inner_up=blendshapes.get("browInnerUp"),
        brow_outer_up_left=brow_outer_up_left,
        brow_outer_up_right=brow_outer_up_right,
        aspect_ratio_delta=ar_delta,
        canthal_tilt_delta_deg=tilt_delta,
        eye_width_delta=width_delta,
        iris_diameter_delta=iris_delta,
        eye_squint_delta=squint_delta,
        brow_outer_up_delta=brow_delta,
        iris_vertical_offset_left_px=iris_vertical_left_px,
        iris_vertical_offset_right_px=iris_vertical_right_px,
        iris_vertical_offset_delta_normalized=iris_vertical_delta_norm,
        upper_lid_to_iris_top_left_px=upper_lid_to_iris_left_px,
        upper_lid_to_iris_top_right_px=upper_lid_to_iris_right_px,
        upper_lid_to_iris_top_delta_normalized=upper_lid_to_iris_delta_norm,
        asymmetry_score=asymmetry,
        image_width_px=width_px,
        image_height_px=height_px,
        error=None,
    )


# --- Debug overlay -----------------------------------------------------------


_DEBUG_LANDMARKS = {
    "R.outer(33)": RIGHT_EYE_OUTER,
    "R.inner(133)": RIGHT_EYE_INNER,
    "R.up(159)": RIGHT_EYE_UPPER_MID,
    "R.low(145)": RIGHT_EYE_LOWER_MID,
    "R.iris(468)": RIGHT_IRIS_CENTER,
    "L.outer(263)": LEFT_EYE_OUTER,
    "L.inner(362)": LEFT_EYE_INNER,
    "L.up(386)": LEFT_EYE_UPPER_MID,
    "L.low(374)": LEFT_EYE_LOWER_MID,
    "L.iris(473)": LEFT_IRIS_CENTER,
}


def render_debug_overlay(
    image_bytes: bytes,
    landmarker: Any,
    output_path: Path,
    header_text: str | None = None,
) -> None:
    """Save the input image with measurement landmarks + feature summary drawn on top."""
    import mediapipe as mp
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
    except ImportError:
        pass

    pil_image = Image.open(BytesIO(image_bytes))
    pil_image = ImageOps.exif_transpose(pil_image).convert("RGB")
    width_px, height_px = pil_image.size
    rgb_array = np.array(pil_image)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_array)
    result = landmarker.detect(mp_image)

    draw = ImageDraw.Draw(pil_image)
    label_font_size = max(12, int(min(width_px, height_px) * 0.018))
    header_font_size = max(14, int(min(width_px, height_px) * 0.024))
    try:
        label_font = ImageFont.load_default(size=label_font_size)
        header_font = ImageFont.load_default(size=header_font_size)
    except (AttributeError, OSError):
        label_font = ImageFont.load_default()
        header_font = label_font

    if not result.face_landmarks:
        draw.text((10, 10), "no_face_detected", fill=(255, 0, 0), font=header_font)
    else:
        landmarks = result.face_landmarks[0]
        radius = max(3, int(min(width_px, height_px) * 0.006))
        for label, index in _DEBUG_LANDMARKS.items():
            if index >= len(landmarks):
                continue
            lm = landmarks[index]
            x = lm.x * width_px
            y = lm.y * height_px
            draw.ellipse(
                (x - radius, y - radius, x + radius, y + radius),
                fill=(0, 200, 255),
                outline=(0, 0, 0),
            )
            draw.text(
                (x + radius + 2, y - radius - 2),
                label,
                fill=(255, 255, 0),
                font=label_font,
            )

    if header_text:
        padding = 8
        for line_number, line in enumerate(header_text.splitlines()):
            y = padding + line_number * (header_font_size + 4)
            # Text shadow for readability over any background.
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                draw.text((padding + dx, y + dy), line, fill=(0, 0, 0), font=header_font)
            draw.text((padding, y), line, fill=(255, 255, 0), font=header_font)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pil_image.save(output_path, format="PNG")
