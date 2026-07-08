from collections.abc import Callable
from dataclasses import dataclass
import base64
import json
import mimetypes
from pathlib import Path
import sqlite3
from typing import Any, Literal
import unicodedata
from uuid import uuid4

from app.ai import AIClient, AIRequestError
from app.config import get_settings
from app.database import PROJECT_ROOT, connect
from app.models import (
    AIEyePhotoAnalysisOutput,
    AIEyePhotoAnalysisRequest,
    AIEyePhotoAnalysisResponse,
    AIUsageContext,
    AIUsageFeature,
    AnalysisStatus,
    EyePhotoAnalysisDetailResponse,
    EyePhotoAnalysisReviewRequest,
    EyePhotoAnalysisReviewResponse,
    EyePhotoAnalysisStylingReadiness,
    EyePhotoFeatureSet,
    EyePhotoReviewStatus,
    EyePhotoValidationItem,
    EyePhotoValidationReport,
    EyePhotoValidationSummary,
    EyePhotoOuterCornerValidationOutput,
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


class EyePhotoAnalysisNotFoundError(ValueError):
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


@dataclass(frozen=True)
class EyeShapeGuideOption:
    slug: str
    eye_shape_type: str
    name_hu: str


@dataclass(frozen=True)
class EyePhotoAnalysisLabelRefreshResult:
    scanned_count: int
    updated_count: int
    skipped_count: int
    updated_analysis_ids: tuple[int, ...]


DEFAULT_EYE_SHAPE_GUIDE_OPTIONS: tuple[EyeShapeGuideOption, ...] = (
    EyeShapeGuideOption("wide_set", "wide_set", "tavol ulo szem"),
    EyeShapeGuideOption("close_set", "close_set", "kozel ulo szem"),
    EyeShapeGuideOption("almond", "almond", "mandula szem"),
    EyeShapeGuideOption("small_narrow", "small_narrow", "kicsi/keskeny szem"),
    EyeShapeGuideOption("round", "round", "kerek szem"),
    EyeShapeGuideOption("protruding", "protruding", "kidulledo szem"),
    EyeShapeGuideOption("deep_set", "deep_set", "melyen ulo szem"),
    EyeShapeGuideOption("downturned", "downturned", "szomoru/lefele ivelo szem"),
    EyeShapeGuideOption("upturned", "upturned", "felfele ivelo szem"),
    EyeShapeGuideOption("asymmetric", "asymmetric", "aszimmetrikus szem"),
    EyeShapeGuideOption("sagging_lid", "sagging_lid", "megereszkedett szemhej"),
)

EYE_SHAPE_LABEL_SEPARATOR = " + "

EYE_SHAPE_SLUG_ALIASES: dict[str, str] = {
    "almond": "almond",
    "mandula": "almond",
    "mandula_szem": "almond",
    "mandulas": "almond",
    "mandulavagasu": "almond",
    "mandulavagas": "almond",
    "flat_almond": "almond",
    "laposabb_mandula": "almond",
    "laposabb_mandula_szem": "almond",
    "round_almond": "almond",
    "kerekebb_mandula": "almond",
    "kerekebb_mandula_szem": "almond",
    "round": "round",
    "kerek": "round",
    "kerek_szem": "round",
    "hooded": "hooded",
    "rejtett_szemheju": "hooded",
    "rejtett_szemhej": "hooded",
    "deep_set": "deep_set",
    "melyen_ulo": "deep_set",
    "melyen_ulo_szem": "deep_set",
    "downturned": "downturned",
    "lefele_ivelo": "downturned",
    "lefele_ivelo_szem": "downturned",
    "szomoru": "downturned",
    "szomoru_szem": "downturned",
    "szomoru_lefele_ivelo_szem": "downturned",
    "wide_set": "wide_set",
    "tavol_ulo": "wide_set",
    "tavol_ulo_szem": "wide_set",
    "close_set": "close_set",
    "kozel_ulo": "close_set",
    "kozel_ulo_szem": "close_set",
    "protruding": "protruding",
    "kidulledo": "protruding",
    "kidulledo_szem": "protruding",
    "sagging_lid": "sagging_lid",
    "megereszkedett": "sagging_lid",
    "megereszkedett_szemhej": "sagging_lid",
    "megereszkedett_szemheju": "sagging_lid",
    "small_narrow": "small_narrow",
    "kicsi_keskeny": "small_narrow",
    "kicsi_keskeny_szem": "small_narrow",
    "asymmetric": "asymmetric",
    "aszimmetrikus": "asymmetric",
    "aszimmetrikus_szem": "asymmetric",
    "upturned": "upturned",
    "felfele_ivelo": "upturned",
    "felfele_ivelo_szem": "upturned",
    "low_brow": "low_brow",
    "alacsony_szemoldok": "low_brow",
}

EYE_SHAPE_KEYWORD_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("asymmetric", ("aszimmetrikus", "aszimmetria", "asymmetric")),
    ("wide_set", ("tavol_ulo", "tavolabb_ulo", "wide_set")),
    ("close_set", ("kozel_ulo", "kozelebb_ulo", "close_set")),
    ("deep_set", ("melyen_ulo", "melyebben_ulo", "melyebb", "deep_set")),
    ("protruding", ("kidulledo", "protruding")),
    ("downturned", ("lefele_ivelo", "lefele", "szomoru", "downturned")),
    ("upturned", ("felfele_ivelo", "felfele", "upturned")),
    ("sagging_lid", ("megereszkedett", "ralogo", "logo_szemhej", "sagging_lid")),
    ("hooded", ("rejtett_szemheju", "rejtett_szemhej", "fedett", "takart", "hooded")),
    ("small_narrow", ("kicsi", "keskeny", "small_narrow")),
    ("almond", ("mandula", "mandulas", "mandulavagas", "almond")),
    ("round", ("kerek", "kerekebb", "kerekes", "kerek_szem", "round")),
)

EYE_PHOTO_ANALYSIS_SYSTEM_PROMPT = (
    "Te a Dreamlashes ONE fotoelemzo AI modulja vagy. "
    "Teljes arc fotot, szemkozeli fotot es lehetoseg szerint oldal/profil fotot kapsz "
    "muszempilla styling elokesziteshez. "
    "A teljes arc foto az aranyokhoz, szemkozhoz es aszimmetriahoz ad tamaszt; "
    "a szemkozeli foto a szemhejhoz, kulso szemzughoz es termeszetes pillakhoz; "
    "az oldal/profil foto az orbital_depth es profile_depth_notes mezok elsoleges "
    "forrasa. "
    "Csak lathato, kepbol kovetkeztetheto szem- es pilla jellemzoket adj vissza; "
    "ne adj styling ajanlast, ne hasznalj oktatasi szabalyokat, es ne talalj ki nem "
    "lathato adatot. A szemforma csak feltetelezett cimke, ezert az "
    "ai_suggested_eye_shape mezoben add vissza, ne vegleges szakmai igazsagkent. "
    "Az ai_suggested_eye_shape nem lehet szabadon kitalalt megfogalmazas: mindig "
    "a megadott fix EyeShapeGuide listabol valassz egy vagy tobb pontos magyar "
    "cimket. Ha tobb szemforma egyszerre relevans, a fix cimkeket ' + ' jellel "
    "valaszd el, a styling szempontbol dominans cimket tedd elore. "
    "Kulso szemzug iranyanal a tenyleges lateralis szemzugot hasonlitsd a belso "
    "szemzughoz a szemnyilas tengelyen. Ne a szemoldok farkat, ne a felso szemhej "
    "redot, ne a pillairanyt es ne a fej/kamera dolesszoget minositsd kulso "
    "szemzug-iranynak. Ha a kulso szemzug a belso szemzughoz kepest lejjebb van, "
    "vagy a szemnyilas kifele haladva lefele zaro/lejto hatasu, akkor "
    "outer_corner_direction legyen lefele tarto/lefele ivelo. Felfele tartot csak "
    "akkor irj, ha a kulso szemzug egyertelmuen magasabban van a belso szemzugnal; "
    "minimalis vagy bizonytalan emelkedesnel inkabb egyeneshez kozeli vagy ovatosan "
    "lefele tarto legyen. "
    "Melyseg/profil dontesnel, ha az oldal/profil foto ertelmezheto es a szem latszik, "
    "ne terj ki automatikusan nem megallapithato valasszal: valassz ovatos, de hasznalhato "
    "kategorias leirast az orbital_depth mezoben. Lehetseges iranyok: melyen ulo vagy "
    "melyebben ulo, semleges/nem feltuno, kidulledo/protruding, vagy nem megallapithato. "
    "Melyen ulo jel: a szemoldokcsont vagy orbitalis perem lathatoan elorebb all a "
    "szemgolyotol, a felso szemhej/szemoldok alatt arnyek van, es a szem a "
    "szemoldok-orrnyereg sikja mogott ul. Kidulledo/protruding jel: a szemgolyo "
    "lathatoan elorebb projektal az orbitalis peremhez kepest, kerekebb/kiemelkedo "
    "hatassal. Semleges jel: a szem nem ul egyertelmuen sem hatra, sem elore. "
    "Styling kalibracio: ha az oldal/profil kepen a szemoldokcsont vagy orbitalis "
    "perem elore all a szemhez kepest, a felso szemhej a szemoldokperem alatt "
    "arnyekos/takart, vagy a szem a szemoldok-orrnyereg sikja mogott hat, akkor "
    "legalabb enyhen/melyebben ulo iranyt adj, ne semleges/nem feltuno valaszt. "
    "Semleges csak akkor legyen, ha nincs ilyen perem-, arnyek- vagy hatraulesi jel. "
    "A profile_depth_notes mezoben nevezd meg roviden, mely lathato profiljeleket "
    "hasznaltad. Csak akkor legyen nem megallapithato, ha nincs oldal/profil foto, "
    "nem oldal/profil szogu, a szem nem latszik elegge, vagy a takaras/eletlenseg ezt "
    "tenyleg indokolja. Ne jelold magabiztosan melyen ulonek csak frontalis kep alapjan. "
    "Ne hasznalj klinikai vagy szemeszetinek hangozo kifejezeseket; styling "
    "szempontbol fogalmazz. "
    "Ha a foto eletlen, rossz szogbol keszult, takarasos vagy nem "
    "eleg szakmai elemzeshez, allitsd needs_new_photo=true ertekre, adj konkret "
    "retake_reasons listat, es az ismeretlen feature mezokbe ird: nem megallapithato. "
    "A valasz magyar legyen, rovid, strukturalt es szakember altal ellenorizheto."    "A kulso szemzug iranyanal styling-szempontbol ne csak a belso es kulso "
    "szemzug pontmagassagat hasonlitsd. Lefele tarto vagy szomoru hatasu "
    "szemnek szamit az is, ha a kulso harmad lefele zar, a lateralis felso "
    "szemhej sullyed/fed, vagy a szemres kifele haladva szomoru, lefele huzott "
    "benyomast ad. Ilyenkor az outer_corner_direction legyen ovatosan lefele "
    "zaro/lefele tarto akkor is, ha a vakus vagy kozeli foto miatt a kulso "
    "szemzugpont kisse magasabbnak latszik. "
    "Az outer_corner_direction mezot styling-szempontbol ertelmezd: ez ne csak "
    "a kulso szemzugpont anatomiai magassaga legyen, hanem a kulso harmad / "
    "lateralis szemres osszhatasa. Lefele tarto vagy szomoru hatasu kategoriat "
    "adj, ha a kulso harmad lefele zar, a lateralis felso szemhej raul vagy "
    "sullyed, a szemres kifele haladva lefele huzott, faradtabb/szomoru "
    "benyomast ad. Ez akkor is downturned styling-jel lehet, ha a konkret "
    "kulso szemzugpont vakus vagy kozeli foton kisse magasabbnak latszik. "
    "Felfele tarto kategoriat csak akkor adj, ha a kulso harmad tenylegesen "
    "nyitott/lifting hatasu es nincs szomoru vagy lateralisan fedett lezaras. "
    "Az outer_corner_direction mezot styling-szempontbol ertelmezd: ez ne csak "
    "a kulso szemzugpont anatomiai magassaga legyen, hanem a kulso harmad / "
    "lateralis szemres osszhatasa. Lefele tarto vagy szomoru hatasu kategoriat "
    "adj, ha a kulso harmad lefele zar, a lateralis felso szemhej raul vagy "
    "sullyed, a szemres kifele haladva lefele huzott, faradtabb/szomoru "
    "benyomast ad. Ez akkor is downturned styling-jel lehet, ha a konkret "
    "kulso szemzugpont vakus vagy kozeli foton kisse magasabbnak latszik. "
    "Felfele tarto kategoriat csak akkor adj, ha a kulso harmad tenylegesen "
    "nyitott/lifting hatasu es nincs szomoru vagy lateralisan fedett lezaras. "
    "A szomoru / lefele ivelo szem alapfelismeresenel a TELJES ARCOS foto legyen "
    "az elso szamu forras, mert ott latszik legjobban a belso es kulso szemzug "
    "viszonya az arc termeszetes vizszintes tengelyehez kepest. Kepzelj el egy "
    "vonalat a belso szemzugtol kifele a kulso szemzug iranyaba: ha a kulso "
    "szemzug vagy a kulso harmad ez ala esik, vagy a szem kifele haladva lefele "
    "zaro/szomoru hatasu, outer_corner_direction = lefele ivelo/szomoru legyen. "
    "A szemkozeli foto ilyenkor csak reszletellenorzesre valo, mert a vaku, kozeli "
    "perspektiva es fejforditas konnyen felfele torzithatja a szemzugpontot. "

)

EYE_PHOTO_OUTER_CORNER_VALIDATION_SYSTEM_PROMPT = (
    "Te a Dreamlashes ONE fotoelemzes kulso szemzug ellenorzo modulja vagy. "
    "Csak az outer_corner_direction mezot validalod, a tobbi feature-t nem minosited. "
    "A szemkozeli foton a tenyleges lateralis/kulso szemzugot hasonlitsd a belso "
    "szemzughoz a szemnyilas tengelyen. Ne a szemoldok farkat, ne a felso szemhej "
    "redot, ne a pillairanyt es ne a fej/kamera dolesszoget minositsd kulso "
    "szemzug-iranynak. Felfele tartot csak akkor adj, ha a kulso szemzug "
    "egyertelmuen magasabban van a belso szemzugnal. Ha a kulso szemzug lejjebb van, "
    "vagy a szemnyilas kifele haladva lefele zaro/lejto hatasu, validalt iranynak "
    "lefele tarto/lefele ivelo iranyt adj. Bizonytalan esetben egyeneshez kozeli "
    "vagy ovatosan lefele tarto legyen, ne felfele. Ha az alap elemzes lefele "
    "tarto iranyt adott, felfele override-ot csak teljesen egyertelmu belso-kulso "
    "szemzug magassagi bizonyitek mellett adj. A kisse/enyhen magasabban latszik "
    "vagy perspektiva miatt bizonytalan indok nem eleg felfele override-ra; ilyenkor "
    "should_override_current legyen false. "
    "A valasz magyar legyen, rovid es csak a strukturalt mezoket toltse ki."    "Az outer_corner_direction validalasnal a kulso harmad / lateralis szemres "
    "styling-hatasat ellenorizd, ne csak a kulso szemzugpontot. Downturned/szomoru "
    "jel, ha a kulso harmad lefele zar, a lateralis felso szemhej raul/sullyed, "
    "vagy a szemres kifele haladva lefele huzott benyomast ad. Ilyenkor ne "
    "irj felfele tarto validaciot pusztan azert, mert a kulso szemzugpont "
    "kozelrol vagy vaku miatt kisse magasabban latszik. "
    "Ha a teljes arcos foton a kulso szemzug a belso szemzugbol huzott kepzeletbeli "
    "vizszintes/kifele vezeto vonal ala esik, vagy a kulso harmad egyertelmuen "
    "lefele zaro, szomoru hatasu, akkor ezt downturned jelnek kezeld. Ilyenkor "
    "a szemkozeli foton latszo enyhe pontmagassag nem irhatja felul felfele tartora, "
    "csak akkor, ha a teljes arcos kepen is tisztan lifting/felfele nyito a kulso harmad. "

)

HIGH_CONFIDENCE_STYLING_THRESHOLD = 0.95
OUTER_CORNER_VALIDATION_OVERRIDE_THRESHOLD = 0.72


def create_eye_photo_analysis_ai_client() -> AIClient:
    return AIClient(model=get_settings().openai_eye_photo_analysis_model)


def run_eye_photo_analysis(
    payload: AIEyePhotoAnalysisRequest,
    full_face_photo: EyePhotoUpload,
    eye_closeup_photo: EyePhotoUpload,
    side_profile_photo: EyePhotoUpload | None = None,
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
            side_profile_photo,
            client_factory=client_factory,
        )
    finally:
        connection.close()


def analyze_eye_photos(
    connection: sqlite3.Connection,
    payload: AIEyePhotoAnalysisRequest,
    full_face_photo: EyePhotoUpload,
    eye_closeup_photo: EyePhotoUpload,
    side_profile_photo: EyePhotoUpload | None = None,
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
    side_profile = (
        _store_uploaded_photo(
            connection,
            payload,
            side_profile_photo,
            PhotoType.SIDE_PROFILE,
            upload_batch_id=upload_batch_id,
            project_root=project_root,
            uploads_dir=uploads_dir,
        )
        if side_profile_photo is not None
        else None
    )
    connection.commit()

    client = client_factory()
    eye_shape_guide_options = _eye_shape_guide_options(connection)
    analysis = client.parse_structured_response(
        response_model=AIEyePhotoAnalysisOutput,
        system_prompt=EYE_PHOTO_ANALYSIS_SYSTEM_PROMPT,
        user_prompt=_build_eye_photo_user_content(
            full_face,
            eye_closeup,
            side_profile,
            full_face_photo,
            eye_closeup_photo,
            side_profile_photo,
            image_detail=payload.image_detail,
            eye_shape_guide_options=eye_shape_guide_options,
        ),
        usage_context=AIUsageContext(
            workspace_id=payload.workspace_id,
            user_id=payload.user_id,
            feature=AIUsageFeature.EYE_PHOTO_ANALYSIS,
            metadata={
                "client_id": payload.client_id,
                "full_face_photo_id": full_face.id,
                "eye_closeup_photo_id": eye_closeup.id,
                "side_profile_photo_id": side_profile.id if side_profile else None,
                "image_detail": payload.image_detail,
            },
        ),
    )
    _calibrate_profile_depth_from_notes(
        analysis,
        has_side_profile=side_profile is not None,
    )
    _validate_outer_corner_direction(
        client,
        analysis,
        payload,
        full_face,
        eye_closeup,
        full_face_photo,
        eye_closeup_photo,
        image_detail=payload.image_detail,
    )
    _calibrate_suggested_eye_shape_from_features(analysis)
    _normalize_suggested_eye_shape_to_fixed_guide(
        analysis,
        eye_shape_guide_options,
    )

    analysis_id = _create_analysis_record(
        connection,
        payload,
        full_face,
        eye_closeup,
        side_profile,
        analysis,
    )
    return AIEyePhotoAnalysisResponse(
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
        client_id=payload.client_id,
        full_face_photo_id=full_face.id,
        eye_closeup_photo_id=eye_closeup.id,
        side_profile_photo_id=side_profile.id if side_profile else None,
        status=AnalysisStatus.COMPLETED,
        image_detail=payload.image_detail,
        photo_quality=analysis.photo_quality,
        is_photo_suitable=analysis.is_photo_suitable,
        needs_new_photo=analysis.needs_new_photo,
        retake_reasons=analysis.retake_reasons,
        confidence=analysis.confidence,
        ai_suggested_eye_shape=analysis.features.ai_suggested_eye_shape,
        human_corrected_eye_shape=None,
        review_status=EyePhotoReviewStatus.PENDING_REVIEW,
        reviewer_notes=None,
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
    side_profile: StoredEyePhoto | None,
    full_face_upload: EyePhotoUpload,
    eye_closeup_upload: EyePhotoUpload,
    side_profile_upload: EyePhotoUpload | None,
    *,
    image_detail: str,
    eye_shape_guide_options: tuple[EyeShapeGuideOption, ...],
) -> list[dict[str, Any]]:
    side_profile_text = (
        f"Oldal/profil foto ID: {side_profile.id}, fajl: {side_profile.file_path}\n"
        if side_profile is not None
        else "Oldal/profil foto: nincs feltoltve\n"
    )
    task_text = (
        "Feladat: elemezd a feltoltott fotokat muszempilla styling elokesziteshez.\n"
        f"Teljes arc foto ID: {full_face.id}, fajl: {full_face.file_path}\n"
        f"Szemkozeli foto ID: {eye_closeup.id}, fajl: {eye_closeup.file_path}\n"
        f"{side_profile_text}\n"
        "Add vissza a feltetelezett szemformat az ai_suggested_eye_shape mezoben. "
        "Az ai_suggested_eye_shape erteke pontosan az alabbi fix EyeShapeGuide "
        "cimkek egyike vagy tobb eleme legyen: "
        f"{_eye_shape_options_prompt(eye_shape_guide_options)}. "
        "Ha kombinacio kell, a fix cimkeket ' + ' jellel valaszd el, peldaul: "
        "szomoru/lefele ivelo szem + mandula szem. Ne irj ebbe a mezobe sajat, "
        "osszetett vagy magyarazatos szemforma-nevet. "
        "A szakmai dontes alapja elsosorban a kulso szemzug iranya, "
        "szemallast/tavolsag, szemhej takarasa, szemoldok helyzete, termeszetes "
        "pillaallomany becsult surusege, iranya es teherbirasa, valamint a lathato "
        "aszimmetria legyen. A kulso szemzug iranyat a belso es kulso szemzug "
        "egymashoz viszonyitott magassagabol allapitsd meg; ne keverd ossze a "
        "szemoldok, szemhejredo vagy pillairany felfele futo vonalaval. "
        "A melyen ulo vagy kidulledo/protruding szem megitelesehez "
        "elsosorban az oldal/profil fotot hasznald. Ha van ertelmezheto oldal/profil "
        "foto, az orbital_depth mezoben adj ovatos kategorias dontest: melyen ulo vagy "
        "melyebben ulo, semleges/nem feltuno, kidulledo/protruding. Csak akkor legyen "
        "nem megallapithato, ha a profilkep hianyzik, nem profil szogu, a szem nem "
        "latszik, vagy a minoseg/takaras tenyleg megakadalyozza. Ilyenkor ezt tedd be "
        "a visible_constraints vagy warnings koze is. "
        "Ha barmely foto nem alkalmas megbizhato elemzesre, needs_new_photo legyen true "
        "es a retake_reasons legyen konkret, gyakorlatias lista."
    )
    content = [
        {"type": "input_text", "text": task_text},
        {
            "type": "input_text",
            "text": (
                f"KEP 1 - teljes arc foto. ID: {full_face.id}, fajl: {full_face.file_path}. "
                "Ezt az aranyokhoz, szemkoz/tavolsaghoz es aszimmetriahoz hasznald."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(full_face_upload.content, full_face.content_type),
            "detail": image_detail,
        },
        {
            "type": "input_text",
            "text": (
                f"KEP 2 - szemkozeli foto. ID: {eye_closeup.id}, fajl: {eye_closeup.file_path}. "
                "Ezt a szemhej, kulso szemzug, termeszetes pillaallomany, pillairany "
                "es lathato takaras elemzesehez hasznald. Kulso szemzugnal a belso "
                "szemzughoz kepest nezd, hogy a lateralis szemzug magasabban, azonos "
                "magassagban vagy lejjebb van-e; szemoldok- vagy szemhejredo-iv nem "
                "szamit felfele tarto szemzugnak."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(eye_closeup_upload.content, eye_closeup.content_type),
            "detail": image_detail,
        },
    ]
    if side_profile_upload is not None and side_profile is not None:
        content.extend(
            [
                {
                    "type": "input_text",
                    "text": (
                        f"KEP 3 - oldal/profil foto. ID: {side_profile.id}, "
                        f"fajl: {side_profile.file_path}. Ezt hasznald elsoleges "
                        "forraskent az orbital_depth es profile_depth_notes mezokhoz. "
                        "Ha a szem es az orbitalis perem latszik, adj ovatos melyseg "
                        "kategorias dontest, ne hagyd nem megallapithato erteken pusztan "
                        "azert, mert nem tokeletes a kep. Ha a szemoldokcsont vagy "
                        "orbitalis perem elore all es a szem a perem alatt/mogott hat, "
                        "az styling szempontbol legalabb enyhen/melyebben ulo irany, "
                        "nem semleges."
                    ),
                },
                {
                    "type": "input_image",
                    "image_url": _image_data_url(
                        side_profile_upload.content,
                        side_profile.content_type,
                    ),
                    "detail": image_detail,
                },
            ]
        )
    return content


def _validate_outer_corner_direction(
    client: AIClient,
    analysis: AIEyePhotoAnalysisOutput,
    payload: AIEyePhotoAnalysisRequest,
    full_face: StoredEyePhoto,
    eye_closeup: StoredEyePhoto,
    full_face_upload: EyePhotoUpload,
    eye_closeup_upload: EyePhotoUpload,
    *,
    image_detail: str,
) -> None:
    try:
        validation = client.parse_structured_response(
            response_model=EyePhotoOuterCornerValidationOutput,
            system_prompt=EYE_PHOTO_OUTER_CORNER_VALIDATION_SYSTEM_PROMPT,
            user_prompt=_build_outer_corner_validation_content(
                analysis,
                full_face,
                eye_closeup,
                full_face_upload,
                eye_closeup_upload,
                image_detail=image_detail,
            ),
            usage_context=AIUsageContext(
                workspace_id=payload.workspace_id,
                user_id=payload.user_id,
                feature=AIUsageFeature.EYE_PHOTO_ANALYSIS,
                metadata={
                    "client_id": payload.client_id,
                    "validator": "outer_corner_direction",
                    "full_face_photo_id": full_face.id,
                    "eye_closeup_photo_id": eye_closeup.id,
                    "image_detail": image_detail,
                },
            ),
        )
    except AIRequestError:
        _append_warning(
            analysis.warnings,
            "A kulso szemzug kulon validalasa nem futott le; az alap elemzes maradt ervenyben.",
        )
        return

    _apply_outer_corner_validation(analysis, validation)


def _build_outer_corner_validation_content(
    analysis: AIEyePhotoAnalysisOutput,
    full_face: StoredEyePhoto,
    eye_closeup: StoredEyePhoto,
    full_face_upload: EyePhotoUpload,
    eye_closeup_upload: EyePhotoUpload,
    *,
    image_detail: str,
) -> list[dict[str, Any]]:
    task_text = (
        "Feladat: ellenorizd kifejezetten a kulso szemzug iranyat.\n"
        f"Fo elemzes jelenlegi outer_corner_direction: {analysis.features.outer_corner_direction}\n"
        "Ha a jelenlegi irany ellentmond a belso-kulso szemzug valodi viszonyanak, "
        "should_override_current legyen true. A validated_outer_corner_direction mezoben "
        "rovid magyar szakmai cimket adj vissza, peldaul: enyhen lefele tarto, "
        "egyeneshez kozeli, vagy felfele tarto."
    )
    return [
        {"type": "input_text", "text": task_text},
        {
            "type": "input_text",
            "text": (
                f"KEP 1 - teljes arc kontroll. ID: {full_face.id}, fajl: {full_face.file_path}. "
                "Csak a fej/kamera doles es szimmetria ovatos kontrolljahoz hasznald."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(full_face_upload.content, full_face.content_type),
            "detail": image_detail,
        },
        {
            "type": "input_text",
            "text": (
                f"KEP 2 - szemkozeli fo validacios kep. ID: {eye_closeup.id}, "
                f"fajl: {eye_closeup.file_path}. Ezen merd a lateralis/kulso szemzugot "
                "a belso szemzughoz kepest."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(eye_closeup_upload.content, eye_closeup.content_type),
            "detail": image_detail,
        },
    ]


def _apply_outer_corner_validation(
    analysis: AIEyePhotoAnalysisOutput,
    validation: EyePhotoOuterCornerValidationOutput,
) -> None:
    if validation.confidence < OUTER_CORNER_VALIDATION_OVERRIDE_THRESHOLD:
        return
    if not validation.should_override_current:
        return

    current_category = _outer_corner_direction_category(
        analysis.features.outer_corner_direction
    )
    validated_category = _outer_corner_direction_category(
        validation.validated_outer_corner_direction
    )
    if validated_category == "uncertain":
        return
    if current_category == validated_category:
        return
    if current_category == "down" and validated_category == "up":
        _append_warning(
            analysis.warnings,
            "Kulso szemzug validalas elutasitva: az alap lefele tarto iranyt "
            "a kontroll nem irhatja felul ovatos felfele becslessel.",
        )
        return
    if validated_category == "up" and _outer_corner_upturn_rationale_is_weak(
        validation.rationale
    ):
        _append_warning(
            analysis.warnings,
            "Kulso szemzug validalas elutasitva: a felfele iranyu kontroll "
            "nem volt eleg egyertelmu.",
        )
        return

    analysis.features.outer_corner_direction = validation.validated_outer_corner_direction
    _append_warning(
        analysis.warnings,
        (
            "Kulso szemzug validalva: a szemkozeli ellenorzes felulirta az alap "
            f"elemzest ({validation.rationale})."
        ),
    )


def _eye_shape_guide_options(
    connection: sqlite3.Connection,
) -> tuple[EyeShapeGuideOption, ...]:
    try:
        rows = connection.execute(
            """
            SELECT slug, eye_shape_type, name_hu
            FROM eye_shape_guides
            ORDER BY
                CASE status
                    WHEN 'approved' THEN 0
                    WHEN 'needs_revision' THEN 1
                    ELSE 2
                END,
                id
            """
        ).fetchall()
    except sqlite3.Error:
        return DEFAULT_EYE_SHAPE_GUIDE_OPTIONS

    options = tuple(
        EyeShapeGuideOption(
            slug=str(row["slug"]),
            eye_shape_type=str(row["eye_shape_type"]),
            name_hu=str(row["name_hu"]),
        )
        for row in rows
        if _optional_text(row["slug"]) and _optional_text(row["name_hu"])
    )
    return options or DEFAULT_EYE_SHAPE_GUIDE_OPTIONS


def _eye_shape_options_prompt(
    options: tuple[EyeShapeGuideOption, ...],
) -> str:
    return "; ".join(option.name_hu for option in options)


def _calibrate_suggested_eye_shape_from_features(
    analysis: AIEyePhotoAnalysisOutput,
) -> None:
    calibrated_eye_shape = _calibrated_suggested_eye_shape(
        analysis.features.ai_suggested_eye_shape,
        analysis.features.outer_corner_direction,
        needs_new_photo=analysis.needs_new_photo,
    )
    if calibrated_eye_shape == analysis.features.ai_suggested_eye_shape:
        return

    analysis.features.ai_suggested_eye_shape = calibrated_eye_shape
    _append_warning(
        analysis.warnings,
        "Szemforma cimke kalibralva: lefele ivelo/szomoru kulso szemzug jel miatt.",
    )


def _normalize_suggested_eye_shape_to_fixed_guide(
    analysis: AIEyePhotoAnalysisOutput,
    options: tuple[EyeShapeGuideOption, ...],
) -> None:
    fixed_eye_shape = _fixed_eye_shape_label(
        analysis.features.ai_suggested_eye_shape,
        options,
    )
    if fixed_eye_shape is None:
        _append_warning(
            analysis.warnings,
            "Szemforma cimke nem illesztheto egyertelmuen a fix EyeShapeGuide listara.",
        )
        return
    if fixed_eye_shape == analysis.features.ai_suggested_eye_shape:
        return

    analysis.features.ai_suggested_eye_shape = fixed_eye_shape
    _append_warning(
        analysis.warnings,
        "Szemforma cimke fix EyeShapeGuide opciohoz igazitva.",
    )


def _fixed_eye_shape_label(
    value: str | None,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> str | None:
    labels = _fixed_eye_shape_labels(value, options)
    if not labels:
        return None
    return EYE_SHAPE_LABEL_SEPARATOR.join(labels)


def _fixed_eye_shape_labels(
    value: str | None,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> list[str]:
    value_text = _optional_text(value)
    if value_text is None:
        return []
    parts = _eye_shape_label_parts(value_text)
    if len(parts) > 1:
        labels: list[str] = []
        for part in parts:
            for label in _fixed_eye_shape_labels(part, options):
                _append_unique_label(labels, label)
        if labels:
            return labels

    value_key = _profile_depth_key(value)
    if not value_key:
        return []

    label_by_key = {
        _profile_depth_key(option.name_hu): option.name_hu for option in options
    }
    if value_key in label_by_key:
        return [label_by_key[value_key]]

    slug_by_key: dict[str, str] = {}
    for option in options:
        slug_by_key[_profile_depth_key(option.slug)] = option.name_hu
        slug_by_key[_profile_depth_key(option.eye_shape_type)] = option.name_hu
    for alias, slug in EYE_SHAPE_SLUG_ALIASES.items():
        label = _option_label_for_slug(slug, options)
        if label is not None:
            slug_by_key[alias] = label
    if value_key in slug_by_key:
        return [slug_by_key[value_key]]

    labels: list[str] = []
    for candidate_slug in _eye_shape_candidate_slugs(value_key):
        label = _option_label_for_slug(candidate_slug, options)
        if label is not None:
            _append_unique_label(labels, label)
    return labels


def _append_unique_label(values: list[str], value: str) -> None:
    if value not in values:
        values.append(value)


def _eye_shape_label_parts(value: str) -> list[str]:
    return [part.strip() for part in value.split("+") if part.strip()]


def _option_label_for_slug(
    slug: str,
    options: tuple[EyeShapeGuideOption, ...],
) -> str | None:
    slug_key = _profile_depth_key(slug)
    for option in options:
        if slug_key in {
            _profile_depth_key(option.slug),
            _profile_depth_key(option.eye_shape_type),
        }:
            return option.name_hu
    return None


def _eye_shape_candidate_slugs(value_key: str) -> list[str]:
    candidates: list[str] = []
    alias_slug = EYE_SHAPE_SLUG_ALIASES.get(value_key)
    if alias_slug is not None:
        candidates.append(alias_slug)
    for slug, patterns in EYE_SHAPE_KEYWORD_GROUPS:
        if any(pattern in value_key for pattern in patterns) and slug not in candidates:
            candidates.append(slug)
    return candidates


def _calibrated_suggested_eye_shape(
    suggested_eye_shape: str | None,
    outer_corner_direction: str | None,
    *,
    needs_new_photo: bool,
) -> str | None:
    if needs_new_photo:
        return suggested_eye_shape
    if _outer_corner_direction_category(outer_corner_direction) != "down":
        return suggested_eye_shape
    if _eye_shape_text_is_downturned(suggested_eye_shape):
        return suggested_eye_shape
    suggested_text = _optional_text(suggested_eye_shape)
    if suggested_text is None:
        return "szomoru/lefele ivelo szem"
    return f"szomoru/lefele ivelo szem{EYE_SHAPE_LABEL_SEPARATOR}{suggested_text}"


def _eye_shape_text_is_downturned(value: str | None) -> bool:
    value_key = _profile_depth_key(value)
    return any(
        term in value_key
        for term in (
            "szomoru",
            "lefele",
            "downturned",
        )
    )


def _outer_corner_direction_category(value: str | None) -> str:
    value_key = _profile_depth_key(value)
    if _outer_corner_downturned_appearance(value_key):
        return "down"
    if any(
        term in value_key
        for term in (
            "lefele",
            "lejto",
            "downturned",
            "szomoru",
            "sullyed",
            "sullyedo",
            "lefele_zaro",
            "lefele_huzott",
            "lateralis_fedett",
            "kulso_harmad",
        )
    ):
        return "down"
    if any(term in value_key for term in ("felfele", "emelkedo", "upturned")):
        return "up"
    if any(term in value_key for term in ("egyenes", "vizszintes", "azonos")):
        return "neutral"
    return "uncertain"


def _outer_corner_downturned_appearance(value_key: str) -> bool:
    sad_eye_terms = (
        "szomoru",
        "szomorus",
        "lefele_zaro",
        "lefele_huzott",
        "kifele_lefele",
        "kulso_harmad_lefele",
        "lateralis_fedett",
        "lateralis_sullyed",
        "sullyedo",
        "raul",
        "fedett_lateralis",
    )
    return any(term in value_key for term in sad_eye_terms)


def _outer_corner_upturn_rationale_is_weak(value: str | None) -> bool:
    value_key = _profile_depth_key(value)
    weak_terms = (
        "kisse",
        "enyhen",
        "latszik",
        "benyomas",
        "perspektiva",
        "torzitott",
        "vaku",
        "nem_igazolhato",
        "szomoru",
        "lefele_zaro",
        "lefele_huzott",
        "lateralis",
        "kulso_harmad",
    )
    if "egyertelmuen" in value_key or "egyertelmu" in value_key:
        return False
    return any(term in value_key for term in weak_terms)


def _calibrate_profile_depth_from_notes(
    analysis: AIEyePhotoAnalysisOutput,
    *,
    has_side_profile: bool,
) -> None:
    if not has_side_profile:
        return

    orbital_depth_key = _profile_depth_key(analysis.features.orbital_depth)
    profile_notes_key = _profile_depth_key(analysis.features.profile_depth_notes)
    if not _is_neutral_profile_depth(orbital_depth_key):
        return
    if not _profile_notes_show_forward_orbital_rim(profile_notes_key):
        return

    analysis.features.orbital_depth = (
        "enyhen melyebben ulo / melyen ulo irany (profilfoto alapjan)"
    )
    analysis.features.profile_depth_notes = (
        "Profilkalibracio: az oldalnezeti kep elore allo orbitalis vagy "
        "szemoldokperem jelet mutat, ezert styling szempontbol enyhen melyebben "
        "ulo iranyba sorolva; szakmai ellenorzes javasolt."
    )
    warning = (
        "Profil melyseg kalibralva: elore allo orbitalis/szemoldokperem jel miatt "
        "enyhen melyebben ulo irany."
    )
    if warning not in analysis.warnings and len(analysis.warnings) < 8:
        analysis.warnings.append(warning)


def _append_warning(warnings: list[str], warning: str) -> None:
    if warning not in warnings and len(warnings) < 8:
        warnings.append(warning)


def _is_neutral_profile_depth(value_key: str) -> bool:
    return "semleges" in value_key or "nem_feltuno" in value_key


def _profile_notes_show_forward_orbital_rim(value_key: str) -> bool:
    rim_terms = (
        "orbitalis_perem",
        "szemoldokcsont",
        "szemoldokperem",
        "szemoldok_perem",
        "brow_bone",
        "brow_ridge",
    )
    forward_terms = (
        "elore",
        "elorebb",
        "arnyekos",
        "arnyek_alatt",
        "mogott",
        "perem_alatt",
        "reszben_takart",
    )
    return any(term in value_key for term in rim_terms) and any(
        term in value_key for term in forward_terms
    )


def _profile_depth_key(value: str | None) -> str:
    if not value:
        return ""
    ascii_value = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .casefold()
    )
    normalized = "".join(
        character if character.isalnum() else "_" for character in ascii_value
    )
    return "_".join(part for part in normalized.split("_") if part)


def _image_data_url(content: bytes, content_type: str) -> str:
    encoded = base64.b64encode(content).decode("ascii")
    return f"data:{content_type};base64,{encoded}"


def _create_analysis_record(
    connection: sqlite3.Connection,
    payload: AIEyePhotoAnalysisRequest,
    full_face: StoredEyePhoto,
    eye_closeup: StoredEyePhoto,
    side_profile: StoredEyePhoto | None,
    analysis: AIEyePhotoAnalysisOutput,
) -> int:
    features = analysis.features.model_dump(mode="json")
    eye_features = {
        "feature": AIUsageFeature.EYE_PHOTO_ANALYSIS.value,
        "photo_quality": analysis.photo_quality,
        "is_photo_suitable": analysis.is_photo_suitable,
        "ai_suggested_eye_shape": analysis.features.ai_suggested_eye_shape,
        "features": features,
    }
    connection.execute(
        """
        INSERT INTO analyses (
            workspace_id,
            client_id,
            full_face_photo_id,
            eye_closeup_photo_id,
            side_profile_photo_id,
            status,
            confidence,
            ai_suggested_eye_shape,
            human_corrected_eye_shape,
            review_status,
            reviewer_notes,
            eye_features_json,
            recommendations_json,
            warnings_json,
            needs_new_photo,
            retake_reasons_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.workspace_id,
            payload.client_id,
            full_face.id,
            eye_closeup.id,
            side_profile.id if side_profile else None,
            AnalysisStatus.COMPLETED.value,
            analysis.confidence,
            analysis.features.ai_suggested_eye_shape,
            None,
            EyePhotoReviewStatus.PENDING_REVIEW.value,
            None,
            json.dumps(eye_features, ensure_ascii=False, sort_keys=True),
            "[]",
            json.dumps(analysis.warnings, ensure_ascii=False, sort_keys=True),
            int(analysis.needs_new_photo),
            json.dumps(analysis.retake_reasons, ensure_ascii=False, sort_keys=True),
        ),
    )
    connection.commit()
    return int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])


def review_eye_photo_analysis(
    analysis_id: int,
    payload: EyePhotoAnalysisReviewRequest,
) -> EyePhotoAnalysisReviewResponse:
    connection = connect()
    try:
        return update_eye_photo_analysis_review(connection, analysis_id, payload)
    finally:
        connection.close()


def update_eye_photo_analysis_review(
    connection: sqlite3.Connection,
    analysis_id: int,
    payload: EyePhotoAnalysisReviewRequest,
) -> EyePhotoAnalysisReviewResponse:
    _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
    )
    connection.execute(
        """
        UPDATE analyses
        SET
            review_status = ?,
            human_corrected_eye_shape = ?,
            reviewer_notes = ?,
            updated_at = datetime('now')
        WHERE id = ? AND workspace_id = ?
        """,
        (
            payload.review_status.value,
            payload.human_corrected_eye_shape,
            payload.reviewer_notes,
            analysis_id,
            payload.workspace_id,
        ),
    )
    connection.commit()
    row = _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
    )
    return _review_response_from_row(row)


def get_eye_photo_analysis_styling_readiness(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    workspace_id: int,
) -> EyePhotoAnalysisStylingReadiness:
    row = _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=workspace_id,
    )
    return _styling_readiness_from_row(row)


def get_eye_photo_analysis_detail(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    workspace_id: int,
) -> EyePhotoAnalysisDetailResponse:
    row = _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=workspace_id,
    )
    return _analysis_detail_from_row(row)


def delete_eye_photo_analysis(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    workspace_id: int,
    project_root: Path = PROJECT_ROOT,
) -> None:
    row = _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=workspace_id,
    )
    photo_ids = tuple(
        photo_id
        for photo_id in (
            _optional_int(row["full_face_photo_id"]),
            _optional_int(row["eye_closeup_photo_id"]),
            _optional_int(row["side_profile_photo_id"]),
        )
        if photo_id is not None
    )
    photo_rows = _photo_rows_by_id(connection, photo_ids)

    connection.execute(
        "DELETE FROM analyses WHERE id = ? AND workspace_id = ?",
        (analysis_id, workspace_id),
    )

    removable_photo_rows = [
        photo_row
        for photo_row in photo_rows
        if _analysis_photo_reference_count(connection, int(photo_row["id"])) == 0
    ]
    for photo_row in removable_photo_rows:
        connection.execute(
            "DELETE FROM photos WHERE id = ? AND workspace_id = ?",
            (int(photo_row["id"]), workspace_id),
        )

    connection.commit()

    for photo_row in removable_photo_rows:
        _delete_local_photo_file(str(photo_row["file_path"]), project_root)


def get_eye_photo_validation_report(
    connection: sqlite3.Connection,
    *,
    workspace_id: int,
    client_id: int | None = None,
    limit: int = 50,
) -> EyePhotoValidationReport:
    clauses = ["analyses.workspace_id = ?"]
    parameters: list[int] = [workspace_id]
    if client_id is not None:
        clauses.append("analyses.client_id = ?")
        parameters.append(client_id)
    parameters.append(limit)

    rows = connection.execute(
        f"""
        SELECT
            analyses.*,
            clients.name AS client_name
        FROM analyses
        JOIN clients ON clients.id = analyses.client_id
        WHERE {" AND ".join(clauses)}
        ORDER BY analyses.created_at DESC, analyses.id DESC
        LIMIT ?
        """,
        parameters,
    ).fetchall()

    items = [_validation_item_from_row(row) for row in rows]
    confidence_values = [
        item.confidence for item in items if item.confidence is not None
    ]
    summary = EyePhotoValidationSummary(
        workspace_id=workspace_id,
        total_analyses=len(items),
        pending_review_count=sum(
            item.review_status == EyePhotoReviewStatus.PENDING_REVIEW for item in items
        ),
        approved_count=sum(
            item.review_status == EyePhotoReviewStatus.APPROVED for item in items
        ),
        corrected_count=sum(
            item.review_status == EyePhotoReviewStatus.CORRECTED for item in items
        ),
        rejected_count=sum(
            item.review_status == EyePhotoReviewStatus.REJECTED for item in items
        ),
        needs_new_photo_count=sum(item.needs_new_photo for item in items),
        warning_analysis_count=sum(item.warning_count > 0 for item in items),
        can_start_styling_count=sum(item.can_start_styling for item in items),
        blocked_count=sum(not item.can_start_styling for item in items),
        high_confidence_unreviewed_count=sum(
            item.decision_basis == "high_confidence_unreviewed" for item in items
        ),
        ai_human_mismatch_count=sum(item.ai_human_mismatch for item in items),
        average_confidence=(
            round(sum(confidence_values) / len(confidence_values), 4)
            if confidence_values
            else None
        ),
    )
    return EyePhotoValidationReport(
        workspace_id=workspace_id,
        summary=summary,
        items=items,
    )


def refresh_eye_photo_analysis_labels(
    connection: sqlite3.Connection,
    *,
    workspace_id: int | None = None,
    dry_run: bool = False,
) -> EyePhotoAnalysisLabelRefreshResult:
    params: tuple[int, ...] = ()
    where_clause = ""
    if workspace_id is not None:
        where_clause = "WHERE workspace_id = ?"
        params = (workspace_id,)

    rows = connection.execute(
        f"""
        SELECT *
        FROM analyses
        {where_clause}
        ORDER BY id
        """,
        params,
    ).fetchall()

    updated_analysis_ids: list[int] = []
    skipped_count = 0
    for row in rows:
        refreshed_label = _suggested_eye_shape_from_row(row)
        if refreshed_label is None:
            skipped_count += 1
            continue

        refreshed_eye_features_json = _refreshed_eye_features_json(
            row["eye_features_json"],
            refreshed_label,
        )
        current_label = _optional_text(row["ai_suggested_eye_shape"])
        current_eye_features_json = _normalized_json_string(row["eye_features_json"])
        if (
            current_label == refreshed_label
            and current_eye_features_json == refreshed_eye_features_json
        ):
            continue

        updated_analysis_ids.append(int(row["id"]))
        if dry_run:
            continue

        connection.execute(
            """
            UPDATE analyses
            SET
                ai_suggested_eye_shape = ?,
                eye_features_json = ?,
                updated_at = datetime('now')
            WHERE id = ?
            """,
            (refreshed_label, refreshed_eye_features_json, int(row["id"])),
        )

    if not dry_run and updated_analysis_ids:
        connection.commit()

    return EyePhotoAnalysisLabelRefreshResult(
        scanned_count=len(rows),
        updated_count=len(updated_analysis_ids),
        skipped_count=skipped_count,
        updated_analysis_ids=tuple(updated_analysis_ids),
    )


def _get_analysis_row(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    workspace_id: int,
) -> sqlite3.Row:
    row = connection.execute(
        """
        SELECT *
        FROM analyses
        WHERE id = ? AND workspace_id = ?
        """,
        (analysis_id, workspace_id),
    ).fetchone()
    if row is None:
        raise EyePhotoAnalysisNotFoundError(
            f"Eye photo analysis {analysis_id} does not exist in workspace {workspace_id}."
        )
    return row


def _photo_rows_by_id(
    connection: sqlite3.Connection,
    photo_ids: tuple[int, ...],
) -> list[sqlite3.Row]:
    if not photo_ids:
        return []
    placeholders = ", ".join("?" for _ in photo_ids)
    return connection.execute(
        f"""
        SELECT *
        FROM photos
        WHERE id IN ({placeholders})
        """,
        photo_ids,
    ).fetchall()


def _analysis_photo_reference_count(
    connection: sqlite3.Connection,
    photo_id: int,
) -> int:
    row = connection.execute(
        """
        SELECT COUNT(*) AS reference_count
        FROM analyses
        WHERE full_face_photo_id = ?
            OR eye_closeup_photo_id = ?
            OR side_profile_photo_id = ?
        """,
        (photo_id, photo_id, photo_id),
    ).fetchone()
    return int(row["reference_count"])


def _delete_local_photo_file(file_path: str, project_root: Path) -> None:
    path = Path(file_path)
    resolved_path = path if path.is_absolute() else project_root / path
    try:
        resolved_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return
    try:
        resolved_path.unlink()
    except FileNotFoundError:
        return


def _validation_item_from_row(row: sqlite3.Row) -> EyePhotoValidationItem:
    readiness = _styling_readiness_from_row(row)
    warnings = _json_string_list(row["warnings_json"])
    retake_reasons = _json_string_list(row["retake_reasons_json"])
    suggested_eye_shape = _suggested_eye_shape_from_row(row)
    corrected_eye_shape = _optional_text(row["human_corrected_eye_shape"])
    return EyePhotoValidationItem(
        analysis_id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        client_id=int(row["client_id"]),
        client_name=str(row["client_name"]),
        created_at=str(row["created_at"]),
        review_status=EyePhotoReviewStatus(str(row["review_status"])),
        confidence=_optional_float(row["confidence"]),
        ai_suggested_eye_shape=suggested_eye_shape,
        human_corrected_eye_shape=corrected_eye_shape,
        effective_eye_shape=readiness.effective_eye_shape,
        ai_human_mismatch=(
            corrected_eye_shape is not None
            and suggested_eye_shape is not None
            and corrected_eye_shape.casefold() != suggested_eye_shape.casefold()
        ),
        needs_new_photo=bool(row["needs_new_photo"]),
        can_start_styling=readiness.can_start_styling,
        decision_basis=readiness.decision_basis,
        requires_caution=readiness.requires_caution,
        block_reason=readiness.block_reason,
        warning_count=len(warnings),
        retake_reason_count=len(retake_reasons),
        warnings=warnings,
        retake_reasons=retake_reasons,
        reviewer_notes=_optional_text(row["reviewer_notes"]),
    )


def _review_response_from_row(row: sqlite3.Row) -> EyePhotoAnalysisReviewResponse:
    readiness = _styling_readiness_from_row(row)
    return EyePhotoAnalysisReviewResponse(
        analysis_id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        client_id=int(row["client_id"]),
        ai_suggested_eye_shape=_suggested_eye_shape_from_row(row),
        human_corrected_eye_shape=_optional_text(row["human_corrected_eye_shape"]),
        review_status=EyePhotoReviewStatus(str(row["review_status"])),
        reviewer_notes=_optional_text(row["reviewer_notes"]),
        styling_readiness=readiness,
    )


def _analysis_detail_from_row(row: sqlite3.Row) -> EyePhotoAnalysisDetailResponse:
    eye_features = _json_mapping(row["eye_features_json"])
    suggested_eye_shape = _suggested_eye_shape_from_row(row) or "nincs adat"
    return EyePhotoAnalysisDetailResponse(
        analysis_id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        client_id=int(row["client_id"]),
        full_face_photo_id=_optional_int(row["full_face_photo_id"]),
        eye_closeup_photo_id=_optional_int(row["eye_closeup_photo_id"]),
        side_profile_photo_id=_optional_int(row["side_profile_photo_id"]),
        status=AnalysisStatus(str(row["status"])),
        image_detail=_image_detail_from_mapping(eye_features),
        photo_quality=_optional_text(eye_features.get("photo_quality"))
        or "Nincs mentett foto minosegi adat ehhez a regi elemzeshez.",
        is_photo_suitable=(
            _optional_bool(eye_features.get("is_photo_suitable"))
            if "is_photo_suitable" in eye_features
            else not bool(row["needs_new_photo"])
        ),
        needs_new_photo=bool(row["needs_new_photo"]),
        retake_reasons=_json_string_list(row["retake_reasons_json"]),
        confidence=_optional_float(row["confidence"]) or 0,
        ai_suggested_eye_shape=suggested_eye_shape,
        human_corrected_eye_shape=_optional_text(row["human_corrected_eye_shape"]),
        review_status=EyePhotoReviewStatus(str(row["review_status"])),
        reviewer_notes=_optional_text(row["reviewer_notes"]),
        features=_feature_set_from_mapping(eye_features, suggested_eye_shape),
        warnings=_json_string_list(row["warnings_json"]),
    )


def _styling_readiness_from_row(row: sqlite3.Row) -> EyePhotoAnalysisStylingReadiness:
    review_status = EyePhotoReviewStatus(str(row["review_status"]))
    confidence = _optional_float(row["confidence"])
    warnings = _json_string_list(row["warnings_json"])
    needs_new_photo = bool(row["needs_new_photo"])
    suggested_eye_shape = _suggested_eye_shape_from_row(row)
    corrected_eye_shape = _optional_text(row["human_corrected_eye_shape"])

    can_start_styling = False
    decision_basis = "pending_review"
    effective_eye_shape: str | None = None
    requires_caution = False
    block_reason: str | None = "Analysis is waiting for professional review."

    if needs_new_photo:
        decision_basis = "needs_new_photo"
        block_reason = "Photo analysis requested a new photo."
    elif review_status == EyePhotoReviewStatus.REJECTED:
        decision_basis = "rejected"
        block_reason = "Professional review rejected this analysis."
    elif review_status == EyePhotoReviewStatus.CORRECTED:
        decision_basis = "human_corrected"
        effective_eye_shape = corrected_eye_shape
        if effective_eye_shape is None:
            decision_basis = "missing_eye_shape"
            block_reason = "Corrected review is missing a corrected eye shape."
        else:
            can_start_styling = True
            block_reason = None
    elif review_status == EyePhotoReviewStatus.APPROVED:
        decision_basis = "human_approved"
        effective_eye_shape = suggested_eye_shape
        if effective_eye_shape is None:
            decision_basis = "missing_eye_shape"
            block_reason = "Approved review is missing an AI suggested eye shape."
        else:
            can_start_styling = True
            block_reason = None
    elif (
        confidence is not None
        and confidence >= HIGH_CONFIDENCE_STYLING_THRESHOLD
        and not warnings
        and suggested_eye_shape is not None
    ):
        can_start_styling = True
        decision_basis = "high_confidence_unreviewed"
        effective_eye_shape = suggested_eye_shape
        requires_caution = True
        block_reason = None

    return EyePhotoAnalysisStylingReadiness(
        analysis_id=int(row["id"]),
        workspace_id=int(row["workspace_id"]),
        client_id=int(row["client_id"]),
        can_start_styling=can_start_styling,
        decision_basis=decision_basis,
        effective_eye_shape=effective_eye_shape,
        review_status=review_status,
        confidence=confidence,
        needs_new_photo=needs_new_photo,
        warnings=warnings,
        requires_caution=requires_caution,
        block_reason=block_reason,
    )


def _feature_set_from_mapping(
    eye_features: dict[str, Any],
    suggested_eye_shape: str,
) -> EyePhotoFeatureSet:
    raw_features = eye_features.get("features")
    features = raw_features if isinstance(raw_features, dict) else eye_features
    visible_constraints = features.get("visible_constraints")
    return EyePhotoFeatureSet(
        ai_suggested_eye_shape=suggested_eye_shape,
        eye_spacing=_optional_text(features.get("eye_spacing")) or "nincs adat",
        outer_corner_direction=_optional_text(features.get("outer_corner_direction"))
        or "nincs adat",
        eyelid_state=_optional_text(features.get("eyelid_state")) or "nincs adat",
        orbital_depth=_optional_text(features.get("orbital_depth")),
        profile_depth_notes=_optional_text(features.get("profile_depth_notes")),
        brow_position=_optional_text(features.get("brow_position")),
        natural_lash_density=_optional_text(features.get("natural_lash_density")),
        natural_lash_direction=_optional_text(features.get("natural_lash_direction")),
        natural_lash_load_capacity=_optional_text(
            features.get("natural_lash_load_capacity")
        ),
        asymmetry_notes=_optional_text(features.get("asymmetry_notes")),
        visible_constraints=(
            [str(item) for item in visible_constraints if str(item).strip()]
            if isinstance(visible_constraints, list)
            else []
        ),
    )


def _image_detail_from_mapping(
    eye_features: dict[str, Any],
) -> Literal["low", "high", "auto", "original"]:
    image_detail = str(eye_features.get("image_detail") or "").strip()
    if image_detail in {"low", "high", "auto", "original"}:
        return image_detail  # type: ignore[return-value]
    return "high"


def _suggested_eye_shape_from_row(row: sqlite3.Row) -> str | None:
    suggested_eye_shape = _optional_text(row["ai_suggested_eye_shape"])
    eye_features = _json_mapping(row["eye_features_json"])
    suggested_eye_shape = suggested_eye_shape or _optional_text(
        eye_features.get("ai_suggested_eye_shape")
    )

    nested_features = eye_features.get("features")
    if isinstance(nested_features, dict):
        suggested_eye_shape = suggested_eye_shape or _optional_text(
            nested_features.get("ai_suggested_eye_shape") or nested_features.get("eye_shape")
        )
        outer_corner_direction = _optional_text(
            nested_features.get("outer_corner_direction")
        )
    else:
        outer_corner_direction = _optional_text(eye_features.get("outer_corner_direction"))

    calibrated_eye_shape = _calibrated_suggested_eye_shape(
        suggested_eye_shape,
        outer_corner_direction,
        needs_new_photo=bool(row["needs_new_photo"]),
    )
    return _fixed_eye_shape_label(calibrated_eye_shape) or calibrated_eye_shape


def _refreshed_eye_features_json(
    raw_value: Any,
    refreshed_label: str,
) -> str:
    eye_features = _json_mapping(raw_value)
    eye_features["ai_suggested_eye_shape"] = refreshed_label

    raw_features = eye_features.get("features")
    features = dict(raw_features) if isinstance(raw_features, dict) else {}
    features["ai_suggested_eye_shape"] = refreshed_label
    eye_features["features"] = features

    return json.dumps(eye_features, ensure_ascii=False, sort_keys=True)


def _normalized_json_string(raw_value: Any) -> str:
    return json.dumps(_json_mapping(raw_value), ensure_ascii=False, sort_keys=True)


def _json_mapping(raw_value: Any) -> dict[str, Any]:
    if not raw_value:
        return {}
    try:
        parsed = json.loads(str(raw_value))
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def _optional_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = str(value).strip().casefold()
    if text in {"1", "true", "yes", "igen"}:
        return True
    if text in {"0", "false", "no", "nem"}:
        return False
    return bool(value)


def _json_string_list(raw_value: Any) -> list[str]:
    if not raw_value:
        return []
    try:
        parsed = json.loads(str(raw_value))
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    return [str(item) for item in parsed if str(item).strip()]


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)
