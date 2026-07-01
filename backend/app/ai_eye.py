from collections.abc import Callable
from dataclasses import dataclass
import base64
import json
import mimetypes
from pathlib import Path
import sqlite3
from typing import Any
from uuid import uuid4

from app.ai import AIClient
from app.config import get_settings
from app.database import PROJECT_ROOT, connect
from app.models import (
    AIEyePhotoAnalysisOutput,
    AIEyePhotoAnalysisRequest,
    AIEyePhotoAnalysisResponse,
    AIUsageContext,
    AIUsageFeature,
    AnalysisStatus,
    PhotoType,
)


AIClientFactory = Callable[[], AIClient]
MAX_EYE_PHOTO_UPLOAD_BYTES = 12 * 1024 * 1024
ALLOWED_EYE_PHOTO_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}


class EyePhotoAnalysisInputError(ValueError):
    pass


@dataclass(frozen=True)
class EyePhotoUpload:
    filename: str
    content_type: str | None
    content: bytes


@dataclass(frozen=True)
class StoredEyePhoto:
    id: int
    photo_type: PhotoType
    file_path: str
    content_type: str
    size_bytes: int


EYE_PHOTO_ANALYSIS_SYSTEM_PROMPT = (
    "Te a Dreamlashes ONE fotoelemzo AI modulja vagy. "
    "Teljes arc fotot es szemkozeli fotot kapsz muszempilla styling elokesziteshez. "
    "Csak lathato, kepbol kovetkeztetheto szem- es pilla jellemzoket adj vissza; "
    "ne adj styling ajanlast, ne hasznalj oktatasi szabalyokat, es ne talalj ki nem "
    "lathato adatot. Ha a foto eletlen, rossz szogbol keszult, takarasos vagy nem "
    "eleg szakmai elemzeshez, allitsd needs_new_photo=true ertekre, adj konkret "
    "retake_reasons listat, es az ismeretlen feature mezokbe ird: nem megallapithato. "
    "A valasz magyar legyen, rovid, strukturalt es szakember altal ellenorizheto."
)


def create_eye_photo_analysis_ai_client() -> AIClient:
    return AIClient(model=get_settings().openai_eye_photo_analysis_model)


def run_eye_photo_analysis(
    payload: AIEyePhotoAnalysisRequest,
    full_face_photo: EyePhotoUpload,
    eye_closeup_photo: EyePhotoUpload,
    *,
    client_factory: AIClientFactory = create_eye_photo_analysis_ai_client,
) -> AIEyePhotoAnalysisResponse:
    connection = connect()
    try:
        return analyze_eye_photos(
            connection,
            payload,
            full_face_photo,
            eye_closeup_photo,
            client_factory=client_factory,
        )
    finally:
        connection.close()


def analyze_eye_photos(
    connection: sqlite3.Connection,
    payload: AIEyePhotoAnalysisRequest,
    full_face_photo: EyePhotoUpload,
    eye_closeup_photo: EyePhotoUpload,
    *,
    client_factory: AIClientFactory = create_eye_photo_analysis_ai_client,
    project_root: Path = PROJECT_ROOT,
    uploads_dir: Path | None = None,
) -> AIEyePhotoAnalysisResponse:
    _ensure_client_belongs_to_workspace(
        connection,
        workspace_id=payload.workspace_id,
        client_id=payload.client_id,
    )
    upload_batch_id = uuid4().hex
    full_face = _store_uploaded_photo(
        connection,
        payload,
        full_face_photo,
        PhotoType.FULL_FACE,
        upload_batch_id=upload_batch_id,
        project_root=project_root,
        uploads_dir=uploads_dir,
    )
    eye_closeup = _store_uploaded_photo(
        connection,
        payload,
        eye_closeup_photo,
        PhotoType.EYE_CLOSEUP,
        upload_batch_id=upload_batch_id,
        project_root=project_root,
        uploads_dir=uploads_dir,
    )
    connection.commit()

    client = client_factory()
    analysis = client.parse_structured_response(
        response_model=AIEyePhotoAnalysisOutput,
        system_prompt=EYE_PHOTO_ANALYSIS_SYSTEM_PROMPT,
        user_prompt=_build_eye_photo_user_content(
            full_face,
            eye_closeup,
            full_face_photo,
            eye_closeup_photo,
            image_detail=payload.image_detail,
        ),
        usage_context=AIUsageContext(
            workspace_id=payload.workspace_id,
            user_id=payload.user_id,
            feature=AIUsageFeature.EYE_PHOTO_ANALYSIS,
            metadata={
                "client_id": payload.client_id,
                "full_face_photo_id": full_face.id,
                "eye_closeup_photo_id": eye_closeup.id,
                "image_detail": payload.image_detail,
            },
        ),
    )

    analysis_id = _create_analysis_record(
        connection,
        payload,
        full_face,
        eye_closeup,
        analysis,
    )
    return AIEyePhotoAnalysisResponse(
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
        client_id=payload.client_id,
        full_face_photo_id=full_face.id,
        eye_closeup_photo_id=eye_closeup.id,
        status=AnalysisStatus.COMPLETED,
        image_detail=payload.image_detail,
        photo_quality=analysis.photo_quality,
        is_photo_suitable=analysis.is_photo_suitable,
        needs_new_photo=analysis.needs_new_photo,
        retake_reasons=analysis.retake_reasons,
        confidence=analysis.confidence,
        features=analysis.features,
        warnings=analysis.warnings,
    )


def _ensure_client_belongs_to_workspace(
    connection: sqlite3.Connection,
    *,
    workspace_id: int,
    client_id: int,
) -> None:
    row = connection.execute(
        """
        SELECT id
        FROM clients
        WHERE id = ? AND workspace_id = ?
        """,
        (client_id, workspace_id),
    ).fetchone()
    if row is None:
        raise EyePhotoAnalysisInputError(
            f"Client {client_id} does not belong to workspace {workspace_id}."
        )


def _store_uploaded_photo(
    connection: sqlite3.Connection,
    payload: AIEyePhotoAnalysisRequest,
    upload: EyePhotoUpload,
    photo_type: PhotoType,
    *,
    upload_batch_id: str,
    project_root: Path,
    uploads_dir: Path | None,
) -> StoredEyePhoto:
    content_type = _validated_content_type(upload)
    upload_root = _resolved_upload_root(uploads_dir, project_root)
    target_dir = (
        upload_root
        / f"workspace-{payload.workspace_id}"
        / f"client-{payload.client_id}"
        / upload_batch_id
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{photo_type.value}{_extension_for_upload(upload, content_type)}"
    target_path.write_bytes(upload.content)
    relative_path = _project_relative_path(target_path, project_root)
    metadata = {
        "ai_feature": AIUsageFeature.EYE_PHOTO_ANALYSIS.value,
        "content_type": content_type,
        "original_filename": upload.filename,
        "size_bytes": len(upload.content),
        "upload_batch_id": upload_batch_id,
    }
    connection.execute(
        """
        INSERT INTO photos (
            workspace_id,
            client_id,
            file_path,
            photo_type,
            metadata_json
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            payload.workspace_id,
            payload.client_id,
            relative_path,
            photo_type.value,
            json.dumps(metadata, ensure_ascii=False, sort_keys=True),
        ),
    )
    photo_id = int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
    return StoredEyePhoto(
        id=photo_id,
        photo_type=photo_type,
        file_path=relative_path,
        content_type=content_type,
        size_bytes=len(upload.content),
    )


def _validated_content_type(upload: EyePhotoUpload) -> str:
    if not upload.content:
        raise EyePhotoAnalysisInputError(f"{upload.filename} is empty.")
    if len(upload.content) > MAX_EYE_PHOTO_UPLOAD_BYTES:
        raise EyePhotoAnalysisInputError(
            f"{upload.filename} is larger than the 12 MB local prototype limit."
        )

    content_type = upload.content_type or mimetypes.guess_type(upload.filename)[0]
    if content_type is None or content_type.lower() not in ALLOWED_EYE_PHOTO_CONTENT_TYPES:
        raise EyePhotoAnalysisInputError(
            f"{upload.filename} must be a JPEG, PNG, WebP, HEIC or HEIF image."
        )
    return content_type.lower()


def _extension_for_upload(upload: EyePhotoUpload, content_type: str) -> str:
    guessed_extension = mimetypes.guess_extension(content_type)
    if guessed_extension:
        return ".jpg" if guessed_extension == ".jpe" else guessed_extension

    suffix = Path(upload.filename).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}:
        return suffix
    return ".img"


def _resolved_upload_root(uploads_dir: Path | None, project_root: Path) -> Path:
    root = uploads_dir if uploads_dir is not None else get_settings().uploads_dir
    if root.is_absolute():
        return root
    return project_root / root


def _project_relative_path(path: Path, project_root: Path) -> str:
    resolved_path = path.resolve()
    resolved_root = project_root.resolve()
    try:
        return resolved_path.relative_to(resolved_root).as_posix()
    except ValueError:
        return resolved_path.as_posix()


def _build_eye_photo_user_content(
    full_face: StoredEyePhoto,
    eye_closeup: StoredEyePhoto,
    full_face_upload: EyePhotoUpload,
    eye_closeup_upload: EyePhotoUpload,
    *,
    image_detail: str,
) -> list[dict[str, Any]]:
    task_text = (
        "Feladat: elemezd a ket feltoltott fotot muszempilla styling elokesziteshez.\n"
        f"Teljes arc foto ID: {full_face.id}, fajl: {full_face.file_path}\n"
        f"Szemkozeli foto ID: {eye_closeup.id}, fajl: {eye_closeup.file_path}\n\n"
        "Add vissza a szemformat, szemallast/tavolsagot, kulso szemzug iranyat, "
        "szemhej allapotat, szemoldok helyzetet, termeszetes pillaallomany becsult "
        "suruseget, iranyat es teherbirasat, valamint a lathato aszimmetriakat. "
        "Ha barmely foto nem alkalmas megbizhato elemzesre, needs_new_photo legyen true "
        "es a retake_reasons legyen konkret, gyakorlatias lista."
    )
    return [
        {"type": "input_text", "text": task_text},
        {
            "type": "input_image",
            "image_url": _image_data_url(full_face_upload.content, full_face.content_type),
            "detail": image_detail,
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(eye_closeup_upload.content, eye_closeup.content_type),
            "detail": image_detail,
        },
    ]


def _image_data_url(content: bytes, content_type: str) -> str:
    encoded = base64.b64encode(content).decode("ascii")
    return f"data:{content_type};base64,{encoded}"


def _create_analysis_record(
    connection: sqlite3.Connection,
    payload: AIEyePhotoAnalysisRequest,
    full_face: StoredEyePhoto,
    eye_closeup: StoredEyePhoto,
    analysis: AIEyePhotoAnalysisOutput,
) -> int:
    eye_features = {
        "feature": AIUsageFeature.EYE_PHOTO_ANALYSIS.value,
        "photo_quality": analysis.photo_quality,
        "is_photo_suitable": analysis.is_photo_suitable,
        "features": analysis.features.model_dump(mode="json"),
    }
    connection.execute(
        """
        INSERT INTO analyses (
            workspace_id,
            client_id,
            full_face_photo_id,
            eye_closeup_photo_id,
            status,
            confidence,
            eye_features_json,
            recommendations_json,
            warnings_json,
            needs_new_photo,
            retake_reasons_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.workspace_id,
            payload.client_id,
            full_face.id,
            eye_closeup.id,
            AnalysisStatus.COMPLETED.value,
            analysis.confidence,
            json.dumps(eye_features, ensure_ascii=False, sort_keys=True),
            "[]",
            json.dumps(analysis.warnings, ensure_ascii=False, sort_keys=True),
            int(analysis.needs_new_photo),
            json.dumps(analysis.retake_reasons, ensure_ascii=False, sort_keys=True),
        ),
    )
    connection.commit()
    return int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
