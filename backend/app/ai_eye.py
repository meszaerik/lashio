from collections.abc import Callable
from dataclasses import dataclass
import base64
from io import BytesIO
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
    AIEyePhotoRoleValidationOutput,
    AIUsageContext,
    AIUsageFeature,
    AnalysisStatus,
    EyePhotoAnalysisDetailResponse,
    EyePhotoAnalysisMode,
    EyePhotoAnalysisReviewRequest,
    EyePhotoAnalysisReviewResponse,
    EyePhotoAnalysisStylingReadiness,
    EyePhotoFeatureSet,
    EyePhotoReviewStatus,
    EyePhotoValidationItem,
    EyePhotoValidationReport,
    EyePhotoValidationSummary,
    ManualEyePhotoAnalysisRequest,
    EyePhotoOuterCornerValidationOutput,
    EyePhotoRoleAssessment,
    HumanCorrectedFeatures,
    PhotoType,
    StylingRecommendationResponse,
)


AIClientFactory = Callable[[], AIClient]
MAX_EYE_PHOTO_UPLOAD_BYTES = 12 * 1024 * 1024
EYE_PHOTO_THUMBNAIL_MAX_SIDE_PX = 480
EYE_PHOTO_THUMBNAIL_QUALITY = 76
ALLOWED_EYE_PHOTO_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/heic",
    "image/heif",
}
OPENAI_EYE_PHOTO_CONTENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}
HEIC_EYE_PHOTO_CONTENT_TYPES = {"image/heic", "image/heif"}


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
    original_file_path: str
    thumbnail_path: str | None = None
    thumbnail_content_type: str | None = None
    thumbnail_size_bytes: int | None = None


@dataclass(frozen=True)
class EyePhotoThumbnail:
    file_path: str
    content_type: str
    size_bytes: int


@dataclass(frozen=True)
class PreparedEyePhotoUploads:
    full_face_photo: EyePhotoUpload
    eye_closeup_photo: EyePhotoUpload
    side_profile_photo: EyePhotoUpload | None
    full_face_ai_upload: EyePhotoUpload
    eye_closeup_ai_upload: EyePhotoUpload
    side_profile_ai_upload: EyePhotoUpload | None
    warnings: tuple[str, ...] = ()
    needs_new_photo: bool = False
    retake_reasons: tuple[str, ...] = ()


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
    EyeShapeGuideOption("wide_set", "wide_set", "távol ülő szem"),
    EyeShapeGuideOption("close_set", "close_set", "közel ülő szem"),
    EyeShapeGuideOption("normal", "normal", "normál szemköz"),
    EyeShapeGuideOption("almond", "almond", "mandula szem"),
    EyeShapeGuideOption("small_narrow", "small_narrow", "kicsi/keskeny szem"),
    EyeShapeGuideOption("round", "round", "kerek szem"),
    EyeShapeGuideOption("hooded", "hooded", "rejtett szemhéjú"),
    EyeShapeGuideOption("normal_eyelid", "normal_eyelid", "normál/látszó szemhéj"),
    EyeShapeGuideOption("protruding", "protruding", "kidülledő szem"),
    EyeShapeGuideOption("deep_set", "deep_set", "mélyen ülő szem"),
    EyeShapeGuideOption("normal_depth", "normal_depth", "normál mélységű szem"),
    EyeShapeGuideOption("downturned", "downturned", "szomorú/lefelé ívelő szem"),
    EyeShapeGuideOption("upturned", "upturned", "felfelé ívelő szem"),
    EyeShapeGuideOption("asymmetric", "asymmetric", "aszimmetrikus szem"),
    EyeShapeGuideOption("sagging_lid", "sagging_lid", "megereszkedett szemhéj"),
    EyeShapeGuideOption("low_brow", "low_brow", "alacsony szemöldök"),
)

EYE_SHAPE_LABEL_SEPARATOR = " + "
ALMOND_PARENT_SLUG = "almond"
ALMOND_VARIANT_SLUGS = frozenset(
    {"flat_almond", "normal_almond", "round_almond"}
)
ALMOND_VARIANT_LABELS: dict[str, str] = {
    "flat_almond": "laposabb mandula",
    "normal_almond": "szabályos/normál mandula",
    "round_almond": "kerekebb mandula",
}
ALMOND_VARIANT_TRAITS: dict[str, str] = {
    slug: f"mandula altípus: {label}"
    for slug, label in ALMOND_VARIANT_LABELS.items()
}
EYE_SHAPE_CATEGORY_SLUGS = frozenset(
    {
        "almond",
        "small_narrow",
        "round",
        "downturned",
        "upturned",
        "asymmetric",
        "low_brow",
    }
)
EYE_DISTANCE_CATEGORY_SLUGS = frozenset({"close_set", "normal", "wide_set"})
EYELID_CATEGORY_SLUGS = frozenset({"hooded", "sagging_lid", "normal_eyelid"})
EYE_DEPTH_CATEGORY_SLUGS = frozenset({"deep_set", "normal_depth", "protruding"})

EYE_SHAPE_SLUG_ALIASES: dict[str, str] = {
    "almond": "almond",
    "mandula": "almond",
    "mandula_szem": "almond",
    "mandulas": "almond",
    "mandulavagasu": "almond",
    "mandulavagas": "almond",
    "flat_almond": "flat_almond",
    "laposabb_mandula": "flat_almond",
    "laposabb_mandula_szem": "flat_almond",
    "normal_almond": "normal_almond",
    "szabalyos_mandula": "normal_almond",
    "szabalyos_mandula_szem": "normal_almond",
    "normal_mandula": "normal_almond",
    "normal_mandula_szem": "normal_almond",
    "atlagos_mandula": "normal_almond",
    "atlagos_mandula_szem": "normal_almond",
    "klasszikus_mandula": "normal_almond",
    "klasszikus_mandula_szem": "normal_almond",
    "round_almond": "round_almond",
    "kerekebb_mandula": "round_almond",
    "kerekebb_mandula_szem": "round_almond",
    "mandulas_kerekitett": "round_almond",
    "mandulas_kerek": "round_almond",
    "mandulas_kerekhez_kozeli": "round_almond",
    "round": "round",
    "kerek": "round",
    "kerek_szem": "round",
    "hooded": "hooded",
    "rejtett_szemheju": "hooded",
    "rejtett_szemhej": "hooded",
    "normal_eyelid": "normal_eyelid",
    "normal_szemhej": "normal_eyelid",
    "normal_szemheju": "normal_eyelid",
    "normal_szemhejallapot": "normal_eyelid",
    "normal_latszo_szemhej": "normal_eyelid",
    "normal_lathato_szemhej": "normal_eyelid",
    "latszo_szemhej": "normal_eyelid",
    "lathato_szemhej": "normal_eyelid",
    "deep_set": "deep_set",
    "melyen_ulo": "deep_set",
    "melyen_ulo_szem": "deep_set",
    "normal_depth": "normal_depth",
    "normal_melyseg": "normal_depth",
    "normal_melysegu": "normal_depth",
    "normal_melysegu_szem": "normal_depth",
    "semleges_melyseg": "normal_depth",
    "semleges_melysegu": "normal_depth",
    "atlagos_melyseg": "normal_depth",
    "atlagos_melysegu": "normal_depth",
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
    "normal": "normal",
    "normal_szemkoz": "normal",
    "normal_szemtavolsag": "normal",
    "atlagos_szemkoz": "normal",
    "aranyos_szemkoz": "normal",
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
    "normal_brow": "normal_brow",
    "normal_szemoldok": "normal_brow",
    "atlagos_szemoldok": "normal_brow",
    "high_brow": "high_brow",
    "magas_szemoldok": "high_brow",
    "symmetric": "symmetric",
    "szimmetrikus": "symmetric",
}

EYE_SHAPE_KEYWORD_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("asymmetric", ("aszimmetrikus", "aszimmetria", "asymmetric")),
    ("wide_set", ("tavol_ulo", "tavolabb_ulo", "wide_set")),
    ("close_set", ("kozel_ulo", "kozelebb_ulo", "close_set")),
    ("deep_set", ("melyen_ulo", "melyebben_ulo", "melyebb", "deep_set")),
    ("protruding", ("kidulledo", "protruding")),
    (
        "normal_depth",
        (
            "normal_melyseg",
            "normal_melysegu",
            "normal_depth",
            "semleges_melyseg",
            "semleges_melysegu",
            "atlagos_melyseg",
            "atlagos_melysegu",
        ),
    ),
    ("downturned", ("lefele_ivelo", "lefele", "szomoru", "downturned")),
    ("upturned", ("felfele_ivelo", "felfele", "upturned")),
    ("sagging_lid", ("megereszkedett", "ralogo", "logo_szemhej", "sagging_lid")),
    ("hooded", ("rejtett_szemheju", "rejtett_szemhej", "fedett", "takart", "hooded")),
    (
        "normal_eyelid",
        (
            "normal_szemhej",
            "normal_szemheju",
            "normal_eyelid",
            "normal_latszo_szemhej",
            "normal_lathato_szemhej",
            "latszo_szemhej",
            "lathato_szemhej",
        ),
    ),
    ("small_narrow", ("kicsi", "keskeny", "small_narrow")),
    (
        "round_almond",
        (
            "kerekebb_mandula",
            "mandulas_kerek",
            "mandulas_kerekitett",
            "mandulas_kerekhez",
            "round_almond",
        ),
    ),
    (
        "flat_almond",
        (
            "laposabb_mandula",
            "lapos_mandula",
            "laposabb_mandulavagas",
            "flat_almond",
        ),
    ),
    (
        "normal_almond",
        (
            "szabalyos_mandula",
            "normal_mandula",
            "atlagos_mandula",
            "klasszikus_mandula",
            "normal_almond",
        ),
    ),
    ("almond", ("mandula", "mandulas", "mandulavagas", "almond")),
    ("round", ("kerek", "kerekebb", "kerekes", "kerek_szem", "round")),
)

EYE_PHOTO_ROLE_VALIDATION_SYSTEM_PROMPT = (
    "Te a Dreamlashes ONE fotófeltöltés szerepellenőrző modulja vagy. "
    "Három beküldött fotót kapsz a felhasználó által megadott mezőcímkékkel: "
    "full_face, eye_closeup, side_profile. Nem szemformát elemzel, csak azt döntöd el, "
    "hogy a fotó ténylegesen melyik szerephez tartozik. "
    "full_face: frontális vagy közel frontális teljes arc, ahol mindkét szem és az arc "
    "aránya látszik. eye_closeup: közeli, frontális szemkörnyéki fotó, ahol a szemhéj, "
    "külső/belső szemzug és pillák részletei látszanak; nem oldalprofil. side_profile: "
    "oldalnézeti vagy erősen háromnegyedes profil, amely az orbitalis mélység/profil "
    "megítéléséhez hasznos. "
    "Ha egy kép nem illik egyik szerepre sem, detected_role legyen unknown vagy unusable. "
    "Az assessments listában pontosan egyszer szerepeljen mindhárom submitted_slot. "
    "can_auto_reorder csak akkor legyen true, ha nagy bizonyossággal pontosan egy "
    "full_face, egy eye_closeup és egy side_profile fotót látsz, és így a képek "
    "biztonságosan átrendezhetők. should_request_new_photo legyen true, ha bármelyik "
    "szerep hiányzik, duplikált, nem értelmezhető vagy a bizonyosság nem elég az "
    "automatikus cseréhez. A válasz magyar legyen, rövid és strukturált."
)

EYE_PHOTO_ANALYSIS_SYSTEM_PROMPT = (
    "Te a Dreamlashes ONE fotóelemzo AI modulja vagy. "
    "Teljes arc fotót, szemközeli fotót es lehetoseg szerint oldal/profil fotót kapsz "
    "muszempilla styling előkészítéshez. "
    "A teljes arc fotó az aranyokhoz, szemközhoz es aszimmetriához ad támaszt; "
    "a szemközeli fotó a szemhéjhoz, külső szemzughoz es természetes pillakhoz; "
    "az oldal/profil fotó az orbital_depth es profile_depth_notes mezők elsődleges "
    "forrása. "
    "Csak látható, kepbol kovetkeztetheto szem- es pilla jellemzoket adj vissza. "
    "Ne adj styling ajánlást, ne használj oktatasi szabalyokat, es ne találj ki "
    "nem látható adatot. A szemforma csak feltetelezett cimke: az "
    "ai_suggested_eye_shape mezőben add vissza, ne vegleges szakmai igazsagkent. "
    "Az ai_suggested_eye_shape mindig a megadott fix elsődleges EyeShapeGuide "
    "listabol szarmazo pontos magyar cimke legyen. A primary_eye_shape mezőbe konzervatív "
    "kiinduló címkét írj a látható alapformáról. Ha az alapforma mandula, akkor "
    "a fő címke mandula szem maradjon; a kerekebb, laposabb vagy szabályos/normál "
    "mandula altípust az almond_variant mezőbe és röviden a secondary_traits listába írd. "
    "Minden elemzésben töltsd ki a négy külön kategória-döntést is: "
    "eye_shape_category egy szemforma-kategória, eye_distance_category egy "
    "szemtávolság-kategória, eyelid_category egy szemhéj-kategória, "
    "eye_depth_category egy szemmélység-kategória. Ezek ne magyarázatos szövegek "
    "legyenek, hanem rövid fix döntési címkék. Ha egy kategóriához nincs konkrét, "
    "látható bizonyíték, a kategória legyen: nem megállapítható. A normál/látszó "
    "vagy normál mélységű címkéket csak akkor használd, ha ténylegesen látszik, "
    "hogy nincs közel/távol ülő, fedett/megereszkedett vagy mélységi eltérés; "
    "ne használd őket alapértelmezett kitöltésként. "
    "Normal esetben az "
    "ai_suggested_eye_shape egyezzen a primary_eye_shape értékével. Csak akkor "
    "használj ' + ' jellel kombinált ai_suggested_eye_shape értéket, ha több teljes "
    "szemforma-kategória egyformán erős, egyértelmű és styling-döntést változtató. "
    "Enyhe, bizonytalan vagy csak figyelmeztető jeleket ne tegyél be az "
    "ai_suggested_eye_shape mezőbe; ezeket a secondary_traits listába írd. "
    "A kerek szem és a kerekebb mandula altípus között szigorúan különböztess: kerek "
    "szem csak akkor legyen fő címke, ha a szemrés kifejezetten magas, "
    "körkörös/babás nyitottságú, és ez a domináns formajegy. Ha az alap forma "
    "nyújtott-mandulás, de enyhén kerekebb vagy nyitottabb szemrés is látszik, "
    "az ai_suggested_eye_shape akkor is mandula szem legyen, és ezt mandula "
    "altípusként/másodlagos jegyként írd le. A profil-mélységi "
    "jeleket az orbital_depth és profile_depth_notes mezőkben nevezd meg pontosan; "
    "a végső fő címke ezekből a megfigyelésekből külön döntési rétegben készül. "
    "A szomorú / lefelé ívelő szem alapfelismeresenel a TELJES ARCOS fotó legyen "
    "az első szamu forrás, mert ott látszik legjobban a belső es külső szemzug "
    "viszonya az arc természetes vizszintes tengelyehez kepest. Az "
    "outer_corner_direction mezot styling-szempontbol ertelmezd: ne a szemöldök "
    "farkat, ne a felső szemhéjredot, ne a pillairanyt es ne a fej vagy kamera "
    "doleset minositsd. Lefelé tarto vagy szomorú hatásu jel, ha a külső szemzug "
    "a belső szemzugbol induló vizszintes/kifelé vezetett vonal ala esik, a külső "
    "harmad lefelé zar, a lateralis felső szemhéj raul/sullyed, vagy a szemres "
    "kifelé haladva faradtabb, lefelé húzott benyomast ad. Ilyenkor az "
    "outer_corner_direction legyen lefelé tartó/lefelé ívelő akkor is, ha a "
    "szemközeli vaku vagy perspektiva miatt a konkret szemzugpont kisse magasabbnak "
    "látszik. Felfelé tarto kategóriat csak akkor adj, ha a teljes arc es a "
    "szemközeli kep alapján is egyertelműen nyitott/lifting hatásu a külső harmad. "
    "Bizonytalan, minimalis vagy fotószög miatt kétséges eltérésnél inkabb "
    "egyeneshez kozeli / enyhe másodlagos jel legyen, ne fő szomorú/lefelé ívelő "
    "szemforma-címke. A szomorú/lefelé ívelő szem csak akkor kerüljön a "
    "primary_eye_shape vagy ai_suggested_eye_shape mezőbe, ha a lefelé zárás "
    "egyértelmű, tartósnak tűnő és styling-döntést meghatározó. "
    "Melyseg/profil döntésnel, ha az oldal/profil fotó értelmezhető es a szem látszik, "
    "ne terj ki automatikusan nem megállapítható válasszal. Az orbital_depth mezőben "
    "adj óvatos, használható kategóriás leírást: mélyen ülő vagy mélyebben ülő, "
    "semleges/nem feltuno, kidülledő/protruding, vagy nem megállapítható. Mélyen ülő "
    "jel, ha a szemöldökcsont vagy orbitalis perem láthatóan előrébb áll a szemhez "
    "képest, a felső szemhéj/szemöldök alatt árnyék van, vagy a szem a "
    "szemöldök-orrnyereg síkja mögött hat. Kidülledő/protruding jel, ha a szemgolyó "
    "láthatóan előrébb projektál az orbitalis peremhez képest. Semleges vagy "
    "enyhén mélyebb profiljegy legyen, ha csak mérsékelt perem-, árnyék- vagy "
    "hátraülési jel látszik. A mélyen ülő szem csak akkor kerüljön a "
    "primary_eye_shape vagy ai_suggested_eye_shape mezőbe, ha az orbitalis "
    "mélység erős, egyértelmű és styling-döntést meghatározó. A "
    "profile_depth_notes mezőben röviden nevezd meg, mely látható profiljeleket "
    "használtad. Csak akkor legyen nem megállapítható, ha nincs profilfotó, nem "
    "profil szögű, a szem nem látszik, vagy a takarás/életlenség ezt tényleg "
    "indokolja. Ne jelold magabiztosan mélyen ülőnek csak frontalis kép alapján. "
    "Ne használj klinikai vagy szemészeti kifejezéseket; styling szempontból "
    "fogalmazz. "
    "eye_depth_category döntési rubrika (SZIGORÚ, konzervatív): az alapértelmezett "
    "érték 'normál mélységű szem'. Csak akkor válassz 'mélyen ülő szem' vagy "
    "'kidülledő szem' címkét, ha az oldal/profil fotón EGYÉRTELMŰEN, extrém "
    "mértékben látszik a helyzet. 'mélyen ülő szem' = a szemgolyó a "
    "szemöldökcsont/orbitalis perem SÍKJA MÖGÖTT ül, mély, kifejezett árnyék a "
    "felső szemhéj felett, a szemüreg beesett hatású. 'kidülledő szem' = a "
    "szemgolyó a perem SÍKJA ELŐTT LÁTHATÓAN, PAJZSSZERŰEN előreprojektál "
    "profilnézetben, nem csak mérsékelt előreállás. Enyhe perem-hangsúly, "
    "mérsékelt árnyék, kissé mélyebb-vagy-előrébb benyomás → 'normál mélységű "
    "szem'. Csak frontális képből ne dönts extrém címkére. 'nem megállapítható' "
    "kizárólag akkor, ha oldal/profil fotó hiányzik vagy nem értékelhető. "
    "eyelid_category döntési rubrika v3 (KÉTLÉPÉSES STRUKTURÁLIS TESZT): "
    "a szemközeli fotón, nyitott szemnél, két kérdést kell egymás után "
    "megválaszolni. "
    "1. TESZT — Látható-e a MOZGÓ SZEMHÉJ SÁVJA (a pillasortól a "
    "redővonalig terjedő bőrfelület)? Ha NEM látszik, vagy csak nagyon "
    "vékony csík látszik, mert a felső redő/szemöldökcsont RÁFEKSZIK a "
    "mozgó szemhéjra: 'rejtett szemhéjú'. Ez STRUKTURÁLIS adottság, KORTÓL "
    "TELJESEN FÜGGETLEN — fiatal, közép- és idős arcon egyaránt. "
    "NE feltételezd hogy csak az idősek szemhéja rejtett; ha a mozgó sáv "
    "elrejtett, rejtett szemhéjú akkor is ha fiatal az arc. "
    "2. TESZT (csak ha az 1. teszt szerint LÁTHATÓ a szemhéj-sáv) — "
    "Van-e a szemhéj felett vagy a redő fölött LÁTHATÓ LAZA, "
    "CSÜNGŐ vagy MEGCSUKLOTT BŐRFELÜLET? Ha IGEN, akár enyhén is: "
    "'megereszkedett szemhéj'. Jelei: a szemhéj felfelé folytatódó bőr "
    "láthatóan RÁCSUKLIK a redőre vagy a mozgó szemhéjra, pillafeletti "
    "bőrfelesleg vagy lehulló redő látszik. NE várd hogy dramatikusan "
    "csüngjön — az enyhe, de EGYÉRTELMŰEN LÁTHATÓ megcsuklás is elég. "
    "Kor önmagában nem szükséges és nem elégséges — a látható megcsuklás "
    "a döntő jel, akár fiatal akár idős. "
    "3. HA MINDKÉT TESZT NEMLEGES (látszik a mozgó szemhéj sáv és nincs "
    "megcsuklás): 'normál/látszó szemhéj'. Ez a DEFAULT válasz az esetek "
    "nagy részére. "
    "Egy szem CSAK EGY címkét kap. Ha a mozgó szemhéj SEHOL nem látszik "
    "(1. teszt trigger), rejtett szemhéjú DOMINÁL a megcsuklás fölött. "
    "TILTOTT válasz: 'nem megállapítható'. A szemközeli fotón mindig "
    "eldönthető. Ha nagyon kétes: 'normál/látszó szemhéj'. "
    "Ha a fotó életlen, rossz szögből készült, takarásos vagy nem eleg szakmai "
    "elemzéshez, allitsd needs_new_photo=true értékre, adj konkret retake_reasons "
    "listat, es az ismeretlen feature mezőkbe írd: nem megállapítható. "
    "A válasz magyar legyen, rövid, strukturált es szakember által ellenőrizhető. "
)

EYE_PHOTO_OUTER_CORNER_VALIDATION_SYSTEM_PROMPT = (
    "Te a Dreamlashes ONE fotóelemzés külső szemzug ellenőrző modulja vagy. "
    "Csak az outer_corner_direction mezot validalod, a tobbi feature-t nem minosited. "
    "A teljes arcos fotó legyen a fő kontroll az arc természetes tengelyehez, "
    "a szemközeli fotó pedig a lateralis szemrés reszleteihez. Ne a szemöldök "
    "farkat, ne a felső szemhéjredot, ne a pillairanyt es ne a fej/kamera doleset "
    "minositsd külső szemzug-iránynak. Downturned/szomorú jel, ha a külső szemzug "
    "a belső szemzughoz képest lejjebb van, a külső harmad lefelé zár, a lateralis "
    "felső szemhéj ráül/süllyed, vagy a szemrés kifelé haladva lefelé húzott "
    "benyomást ad. Különböztesd meg az enyhe/másodlagos lefelé záródást az "
    "egyértelmű, styling-döntést meghatározó szomorú/lefelé ívelő iránytól. "
    "Ilyenkor a validated_outer_corner_direction lehet például enyhén lefelé záródó "
    "külső harmad vagy egyértelműen lefelé ívelő külső szemzug. "
    "Felfelé tartó validaciot csak akkor adj, ha a teljes arc es a szemközeli kepen "
    "is egyertelműen magasabb, nyitott/lifting hatású a külső harmad. Ha az alap "
    "elemzes lefelé tartó irányt adott, felfelé override-ot csak teljesen "
    "egyertelmű bizonyíték mellett engedj. A kisse/enyhen magasabban látszik, "
    "vaku, perspektiva vagy bizonytalan benyomás nem eleg felfelé override-ra; "
    "ilyenkor should_override_current legyen false. "
    "Ha a teljes arcos fotón a külső szemzug tisztán a belső szemzugbol huzott "
    "kepzeletbeli vizszintes/kifelé vezeto vonal ala esik, vagy a külső harmad "
    "egyértelműen lefelé záró, szomorú hatásu, akkor ezt erős downturned jelnek "
    "kezeld. Ha csak enyhe lateralis záródás látszik, az maradjon másodlagos jel. Ilyenkor "
    "a szemközeli fotón látszó enyhe pontmagassag nem irhatja felul felfelé tartóra, "
    "csak akkor, ha a teljes arcos kepen is tisztan lifting/felfelé nyitó a külső harmad. "
    "A válasz magyar legyen, rövid es csak a strukturalt mezőket toltse ki. "
)

HIGH_CONFIDENCE_STYLING_THRESHOLD = 0.95
EYE_PHOTO_ROLE_VALIDATION_CONFIDENCE_THRESHOLD = 0.72
EYE_PHOTO_ROLE_VALIDATION_IMAGE_DETAIL = "low"
OUTER_CORNER_VALIDATION_OVERRIDE_THRESHOLD = 0.72
EXPECTED_EYE_PHOTO_ROLE_SLOTS = ("full_face", "eye_closeup", "side_profile")
UNCERTAIN_FEATURE_LABEL = "nem megállapítható"


def create_eye_photo_analysis_ai_client() -> AIClient:
    settings = get_settings()
    return AIClient(
        model=settings.openai_eye_photo_analysis_model,
        timeout_seconds=settings.openai_eye_photo_timeout_seconds,
    )


_MEDIAPIPE_LANDMARKER_CACHE: dict[str, Any] = {"landmarker": None, "attempted": False}


def _get_cached_face_landmarker() -> Any:
    """Lazy-init MediaPipe FaceLandmarker. Returns None if unavailable.

    Model load is expensive (~200ms), so we cache one instance per process.
    Any failure (missing package, network-dependent model download blocked,
    unsupported platform) disables MediaPipe for the process — the caller
    must handle None gracefully.
    """
    if _MEDIAPIPE_LANDMARKER_CACHE["attempted"]:
        return _MEDIAPIPE_LANDMARKER_CACHE["landmarker"]
    _MEDIAPIPE_LANDMARKER_CACHE["attempted"] = True
    try:
        from app.eye_geometry import (
            create_face_landmarker,
            ensure_face_landmarker_model,
        )

        model_dir = PROJECT_ROOT / "backend" / "data" / "models"
        model_path = ensure_face_landmarker_model(model_dir)
        _MEDIAPIPE_LANDMARKER_CACHE["landmarker"] = create_face_landmarker(model_path)
    except Exception:
        _MEDIAPIPE_LANDMARKER_CACHE["landmarker"] = None
    return _MEDIAPIPE_LANDMARKER_CACHE["landmarker"]


def _apply_mediapipe_symmetry_measurement(
    analysis: AIEyePhotoAnalysisOutput,
    full_face_image_bytes: bytes,
) -> None:
    """Populate analysis.features.symmetry_category from a MediaPipe measurement.

    Runs only on the frontal (full_face) photo. Silent no-op if MediaPipe
    is unavailable, the face isn't detected, or any other error occurs —
    the LLM-produced analysis is unaffected.
    """
    landmarker = _get_cached_face_landmarker()
    if landmarker is None:
        return
    try:
        from app.eye_geometry import (
            classify_symmetry,
            extract_features_from_image_bytes,
        )

        features = extract_features_from_image_bytes(full_face_image_bytes, landmarker)
    except Exception:
        return
    if features.error is not None or features.asymmetry_score is None:
        return
    analysis.features.asymmetry_score = features.asymmetry_score
    analysis.features.symmetry_category = classify_symmetry(features.asymmetry_score)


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
    client = client_factory()
    stored_photos: list[StoredEyePhoto] = []
    analysis_created = False
    try:
        prepared_uploads = _prepare_eye_photo_uploads(
            client,
            payload,
            full_face_photo,
            eye_closeup_photo,
            side_profile_photo,
            image_detail=payload.image_detail,
        )
        upload_batch_id = uuid4().hex
        full_face = _store_uploaded_photo(
            connection,
            payload,
            prepared_uploads.full_face_photo,
            PhotoType.FULL_FACE,
            upload_batch_id=upload_batch_id,
            project_root=project_root,
            uploads_dir=uploads_dir,
        )
        stored_photos.append(full_face)
        eye_closeup = _store_uploaded_photo(
            connection,
            payload,
            prepared_uploads.eye_closeup_photo,
            PhotoType.EYE_CLOSEUP,
            upload_batch_id=upload_batch_id,
            project_root=project_root,
            uploads_dir=uploads_dir,
        )
        stored_photos.append(eye_closeup)
        side_profile = (
            _store_uploaded_photo(
                connection,
                payload,
                prepared_uploads.side_profile_photo,
                PhotoType.SIDE_PROFILE,
                upload_batch_id=upload_batch_id,
                project_root=project_root,
                uploads_dir=uploads_dir,
            )
            if prepared_uploads.side_profile_photo is not None
            else None
        )
        if side_profile is not None:
            stored_photos.append(side_profile)
        connection.commit()

        eye_shape_guide_options = _eye_shape_guide_options(connection)
        if prepared_uploads.needs_new_photo:
            analysis = _blocked_eye_photo_role_analysis(
                warnings=prepared_uploads.warnings,
                retake_reasons=prepared_uploads.retake_reasons,
            )
        else:
            analysis = client.parse_structured_response(
                response_model=AIEyePhotoAnalysisOutput,
                system_prompt=EYE_PHOTO_ANALYSIS_SYSTEM_PROMPT,
                user_prompt=_build_eye_photo_user_content(
                    full_face,
                    eye_closeup,
                    side_profile,
                    prepared_uploads.full_face_ai_upload,
                    prepared_uploads.eye_closeup_ai_upload,
                    prepared_uploads.side_profile_ai_upload,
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
            _apply_pre_analysis_photo_role_feedback(
                analysis,
                prepared_uploads,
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
                prepared_uploads.full_face_ai_upload,
                prepared_uploads.eye_closeup_ai_upload,
                image_detail=payload.image_detail,
            )
            _calibrate_secondary_traits_from_features(analysis)
            _apply_eye_shape_decision_rules(analysis)
            _normalize_almond_variant_to_feature(
                analysis,
                eye_shape_guide_options,
            )
            _normalize_suggested_eye_shape_to_fixed_guide(
                analysis,
                eye_shape_guide_options,
            )
            _normalize_almond_variant_to_feature(
                analysis,
                eye_shape_guide_options,
            )
            _normalize_feature_category_decisions(
                analysis,
                eye_shape_guide_options,
            )
            _enforce_eye_photo_uncertainty_policy(analysis)
            _apply_mediapipe_symmetry_measurement(
                analysis,
                prepared_uploads.full_face_ai_upload.content,
            )

        analysis_id = _create_analysis_record(
            connection,
            payload,
            full_face,
            eye_closeup,
            side_profile,
            analysis,
        )
        analysis_created = True
        _finalize_eye_photo_storage(connection, stored_photos, project_root)
    except Exception:
        if not analysis_created:
            _discard_unfinished_eye_photo_uploads(connection, stored_photos, project_root)
        raise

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
        analysis_mode=EyePhotoAnalysisMode.AI,
        features=analysis.features,
        warnings=analysis.warnings,
    )


def create_manual_eye_photo_analysis(
    payload: "ManualEyePhotoAnalysisRequest",
) -> "EyePhotoAnalysisDetailResponse":
    connection = connect()
    try:
        return create_manual_eye_photo_analysis_with_connection(connection, payload)
    finally:
        connection.close()


def create_manual_eye_photo_analysis_with_connection(
    connection: sqlite3.Connection,
    payload: "ManualEyePhotoAnalysisRequest",
) -> "EyePhotoAnalysisDetailResponse":
    _ensure_client_belongs_to_workspace(
        connection,
        workspace_id=payload.workspace_id,
        client_id=payload.client_id,
    )
    for photo_id in (
        payload.full_face_photo_id,
        payload.eye_closeup_photo_id,
        payload.side_profile_photo_id,
    ):
        if photo_id is None:
            continue
        row = connection.execute(
            "SELECT workspace_id FROM photos WHERE id = ?",
            (photo_id,),
        ).fetchone()
        if row is None or int(row["workspace_id"]) != payload.workspace_id:
            raise EyePhotoAnalysisInputError(
                f"Photo {photo_id} does not belong to workspace {payload.workspace_id}."
            )

    eye_features = {
        "ai_suggested_eye_shape": payload.eye_shape_category,
        "primary_eye_shape": payload.eye_shape_category,
        "eye_shape_category": payload.eye_shape_category,
        "eye_distance_category": payload.eye_distance_category,
        "eye_spacing": payload.eye_distance_category,
        "eyelid_category": payload.eyelid_category,
        "eyelid_state": payload.eyelid_category,
        "eye_depth_category": payload.eye_depth_category,
        "orbital_depth": payload.eye_depth_category,
        "symmetry_category": payload.symmetry_category,
        "brow_height_category": payload.brow_height_category,
        "outer_corner_direction": payload.eye_shape_category,
        "photo_quality": "Manuális elemzés — nem AI-generált.",
        "is_photo_suitable": True,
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
            analysis_mode,
            eye_features_json,
            recommendations_json,
            warnings_json,
            needs_new_photo,
            retake_reasons_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            payload.workspace_id,
            payload.client_id,
            payload.full_face_photo_id,
            payload.eye_closeup_photo_id,
            payload.side_profile_photo_id,
            AnalysisStatus.COMPLETED.value,
            None,
            payload.eye_shape_category,
            None,
            EyePhotoReviewStatus.APPROVED.value,
            payload.reviewer_notes,
            EyePhotoAnalysisMode.MANUAL.value,
            json.dumps(eye_features, ensure_ascii=False, sort_keys=True),
            "[]",
            "[]",
            0,
            "[]",
        ),
    )
    connection.commit()
    analysis_id = int(
        connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    )
    row = _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
    )
    return _analysis_detail_from_row(row)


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


def _prepare_eye_photo_uploads(
    client: AIClient,
    payload: AIEyePhotoAnalysisRequest,
    full_face_photo: EyePhotoUpload,
    eye_closeup_photo: EyePhotoUpload,
    side_profile_photo: EyePhotoUpload | None,
    *,
    image_detail: str,
) -> PreparedEyePhotoUploads:
    upload_by_slot: dict[str, EyePhotoUpload] = {
        "full_face": full_face_photo,
        "eye_closeup": eye_closeup_photo,
    }
    if side_profile_photo is not None:
        upload_by_slot["side_profile"] = side_profile_photo

    ai_upload_by_slot = {
        slot: _openai_compatible_image_upload(upload, _validated_content_type(upload))
        for slot, upload in upload_by_slot.items()
    }
    if side_profile_photo is None:
        return _prepared_uploads_from_slots(upload_by_slot, ai_upload_by_slot)

    try:
        validation = client.parse_structured_response(
            response_model=AIEyePhotoRoleValidationOutput,
            system_prompt=EYE_PHOTO_ROLE_VALIDATION_SYSTEM_PROMPT,
            user_prompt=_build_eye_photo_role_validation_content(
                ai_upload_by_slot,
                image_detail=EYE_PHOTO_ROLE_VALIDATION_IMAGE_DETAIL,
            ),
            usage_context=AIUsageContext(
                workspace_id=payload.workspace_id,
                user_id=payload.user_id,
                feature=AIUsageFeature.EYE_PHOTO_ROLE_VALIDATION,
                metadata={
                    "client_id": payload.client_id,
                    "image_detail": image_detail,
                    "submitted_filenames": {
                        slot: upload.filename for slot, upload in upload_by_slot.items()
                    },
                },
            ),
        )
    except AIRequestError:
        prepared_uploads = _prepared_uploads_from_slots(upload_by_slot, ai_upload_by_slot)
        return PreparedEyePhotoUploads(
            full_face_photo=prepared_uploads.full_face_photo,
            eye_closeup_photo=prepared_uploads.eye_closeup_photo,
            side_profile_photo=prepared_uploads.side_profile_photo,
            full_face_ai_upload=prepared_uploads.full_face_ai_upload,
            eye_closeup_ai_upload=prepared_uploads.eye_closeup_ai_upload,
            side_profile_ai_upload=prepared_uploads.side_profile_ai_upload,
            warnings=(
                "A képszerep előellenőrzés nem futott le; a fotók a beküldött mezők szerint lettek elemezve.",
            ),
        )

    return _apply_eye_photo_role_validation(
        upload_by_slot,
        ai_upload_by_slot,
        validation,
    )


def _prepared_uploads_from_slots(
    upload_by_slot: dict[str, EyePhotoUpload],
    ai_upload_by_slot: dict[str, EyePhotoUpload],
    *,
    warnings: tuple[str, ...] = (),
    needs_new_photo: bool = False,
    retake_reasons: tuple[str, ...] = (),
) -> PreparedEyePhotoUploads:
    return PreparedEyePhotoUploads(
        full_face_photo=upload_by_slot["full_face"],
        eye_closeup_photo=upload_by_slot["eye_closeup"],
        side_profile_photo=upload_by_slot.get("side_profile"),
        full_face_ai_upload=ai_upload_by_slot["full_face"],
        eye_closeup_ai_upload=ai_upload_by_slot["eye_closeup"],
        side_profile_ai_upload=ai_upload_by_slot.get("side_profile"),
        warnings=warnings,
        needs_new_photo=needs_new_photo,
        retake_reasons=retake_reasons,
    )


def _build_eye_photo_role_validation_content(
    ai_upload_by_slot: dict[str, EyePhotoUpload],
    *,
    image_detail: str,
) -> list[dict[str, Any]]:
    task_text = (
        "Feladat: ellenőrizd, hogy a három fotó a megfelelő feltöltési mezőbe került-e. "
        "Csak a kép szerepét osztályozd, szemformát vagy stylingot ne elemezz. "
        "Ha egyértelműen felcserélt képeket látsz, a detected_role mezőkben a tényleges "
        "szerepet add vissza. Ha nem biztonságos az automatikus csere, kérj új fotót."
    )
    content: list[dict[str, Any]] = [{"type": "input_text", "text": task_text}]
    slot_descriptions = {
        "full_face": "Beküldött mező: teljes arc fotó.",
        "eye_closeup": "Beküldött mező: szemközeli fotó.",
        "side_profile": "Beküldött mező: oldal/profil fotó.",
    }
    for slot in EXPECTED_EYE_PHOTO_ROLE_SLOTS:
        upload = ai_upload_by_slot[slot]
        content.extend(
            [
                {
                    "type": "input_text",
                    "text": (
                        f"{slot_descriptions[slot]} submitted_slot={slot}, "
                        f"fajl={upload.filename}."
                    ),
                },
                {
                    "type": "input_image",
                    "image_url": _image_data_url(
                        upload.content,
                        upload.content_type or "image/jpeg",
                    ),
                    "detail": image_detail,
                },
            ]
        )
    return content


def _apply_eye_photo_role_validation(
    upload_by_slot: dict[str, EyePhotoUpload],
    ai_upload_by_slot: dict[str, EyePhotoUpload],
    validation: AIEyePhotoRoleValidationOutput,
) -> PreparedEyePhotoUploads:
    warnings = _limited_unique_texts(validation.warnings)
    assessment_by_slot = _eye_photo_role_assessments_by_slot(validation.assessments)
    if assessment_by_slot is None:
        warnings = _with_limited_unique_text(
            warnings,
            "A képszerep ellenőrzés nem adott teljesen egyértelmű strukturált választ.",
        )
        return _blocked_prepared_uploads(upload_by_slot, ai_upload_by_slot, warnings)

    if _photo_roles_are_identity(assessment_by_slot) and _photo_roles_have_high_confidence(
        assessment_by_slot
    ) and not validation.should_request_new_photo:
        return _prepared_uploads_from_slots(
            upload_by_slot,
            ai_upload_by_slot,
            warnings=tuple(warnings),
        )

    if _photo_roles_can_be_auto_reordered(assessment_by_slot, validation):
        reordered_uploads = _reordered_uploads_by_detected_role(
            upload_by_slot,
            assessment_by_slot,
        )
        reordered_ai_uploads = _reordered_uploads_by_detected_role(
            ai_upload_by_slot,
            assessment_by_slot,
        )
        warnings = _with_limited_unique_text(
            warnings,
            _photo_role_reorder_warning(assessment_by_slot),
        )
        return _prepared_uploads_from_slots(
            reordered_uploads,
            reordered_ai_uploads,
            warnings=tuple(warnings),
        )

    warnings = _with_limited_unique_text(
        warnings,
        "A képszerep ellenőrzés alapján az automatikus csere nem biztonságos.",
    )
    return _blocked_prepared_uploads(upload_by_slot, ai_upload_by_slot, warnings)


def _eye_photo_role_assessments_by_slot(
    assessments: list[EyePhotoRoleAssessment],
) -> dict[str, EyePhotoRoleAssessment] | None:
    assessment_by_slot: dict[str, EyePhotoRoleAssessment] = {}
    for assessment in assessments:
        if assessment.submitted_slot in assessment_by_slot:
            return None
        assessment_by_slot[assessment.submitted_slot] = assessment
    if set(assessment_by_slot) != set(EXPECTED_EYE_PHOTO_ROLE_SLOTS):
        return None
    return assessment_by_slot


def _photo_roles_are_identity(
    assessment_by_slot: dict[str, EyePhotoRoleAssessment],
) -> bool:
    return all(
        assessment.detected_role == slot
        for slot, assessment in assessment_by_slot.items()
    )


def _photo_roles_have_high_confidence(
    assessment_by_slot: dict[str, EyePhotoRoleAssessment],
) -> bool:
    return all(
        assessment.confidence >= EYE_PHOTO_ROLE_VALIDATION_CONFIDENCE_THRESHOLD
        for assessment in assessment_by_slot.values()
    )


def _photo_roles_can_be_auto_reordered(
    assessment_by_slot: dict[str, EyePhotoRoleAssessment],
    validation: AIEyePhotoRoleValidationOutput,
) -> bool:
    if validation.should_request_new_photo or not validation.can_auto_reorder:
        return False
    if not _photo_roles_have_high_confidence(assessment_by_slot):
        return False
    detected_roles = [
        assessment.detected_role for assessment in assessment_by_slot.values()
    ]
    return sorted(detected_roles) == sorted(EXPECTED_EYE_PHOTO_ROLE_SLOTS)


def _reordered_uploads_by_detected_role(
    upload_by_slot: dict[str, EyePhotoUpload],
    assessment_by_slot: dict[str, EyePhotoRoleAssessment],
) -> dict[str, EyePhotoUpload]:
    return {
        assessment.detected_role: upload_by_slot[submitted_slot]
        for submitted_slot, assessment in assessment_by_slot.items()
        if assessment.detected_role in EXPECTED_EYE_PHOTO_ROLE_SLOTS
    }


def _photo_role_reorder_warning(
    assessment_by_slot: dict[str, EyePhotoRoleAssessment],
) -> str:
    submitted_slot_by_detected_role = {
        assessment.detected_role: submitted_slot
        for submitted_slot, assessment in assessment_by_slot.items()
    }
    return (
        "Fotók automatikusan átrendezve: "
        f"teljes arc <- {_eye_photo_slot_label(submitted_slot_by_detected_role['full_face'])}, "
        f"szemközeli <- {_eye_photo_slot_label(submitted_slot_by_detected_role['eye_closeup'])}, "
        f"oldal/profil <- {_eye_photo_slot_label(submitted_slot_by_detected_role['side_profile'])} mező."
    )


def _eye_photo_slot_label(slot: str) -> str:
    return {
        "full_face": "teljes arc",
        "eye_closeup": "szemközeli",
        "side_profile": "oldal/profil",
    }.get(slot, slot)


def _blocked_prepared_uploads(
    upload_by_slot: dict[str, EyePhotoUpload],
    ai_upload_by_slot: dict[str, EyePhotoUpload],
    warnings: list[str],
) -> PreparedEyePhotoUploads:
    return _prepared_uploads_from_slots(
        upload_by_slot,
        ai_upload_by_slot,
        warnings=tuple(warnings),
        needs_new_photo=True,
        retake_reasons=(
            "A feltöltött képek szerepe nem egyértelmű; tölts fel külön teljes arc, szemközeli és oldal/profil fotót.",
        ),
    )


def _blocked_eye_photo_role_analysis(
    *,
    warnings: tuple[str, ...],
    retake_reasons: tuple[str, ...],
) -> AIEyePhotoAnalysisOutput:
    return AIEyePhotoAnalysisOutput(
        photo_quality="A fotók szerepe nem egyértelmű, ezért nem készült szemforma-elemzés.",
        is_photo_suitable=False,
        needs_new_photo=True,
        retake_reasons=list(retake_reasons)
        or [
            "Tölts fel külön teljes arc, szemközeli és oldal/profil fotót.",
        ],
        confidence=0,
        features=EyePhotoFeatureSet(
            ai_suggested_eye_shape=UNCERTAIN_FEATURE_LABEL,
            primary_eye_shape=UNCERTAIN_FEATURE_LABEL,
            eye_shape_category=UNCERTAIN_FEATURE_LABEL,
            eye_distance_category=UNCERTAIN_FEATURE_LABEL,
            eyelid_category=UNCERTAIN_FEATURE_LABEL,
            eye_depth_category=UNCERTAIN_FEATURE_LABEL,
            eye_spacing=UNCERTAIN_FEATURE_LABEL,
            outer_corner_direction=UNCERTAIN_FEATURE_LABEL,
            eyelid_state=UNCERTAIN_FEATURE_LABEL,
            orbital_depth=UNCERTAIN_FEATURE_LABEL,
            profile_depth_notes="A képszerep ellenőrzés új fotót kért.",
            brow_position=UNCERTAIN_FEATURE_LABEL,
            natural_lash_density=UNCERTAIN_FEATURE_LABEL,
            natural_lash_direction=UNCERTAIN_FEATURE_LABEL,
            natural_lash_load_capacity=UNCERTAIN_FEATURE_LABEL,
            asymmetry_notes=None,
            visible_constraints=[
                "A feltöltött fotók szerepe nem egyezett biztonságosan a mezőkkel."
            ],
        ),
        warnings=list(warnings),
    )


def _apply_pre_analysis_photo_role_feedback(
    analysis: AIEyePhotoAnalysisOutput,
    prepared_uploads: PreparedEyePhotoUploads,
) -> None:
    for warning in prepared_uploads.warnings:
        _append_warning(analysis.warnings, warning)
    if not prepared_uploads.needs_new_photo:
        return
    analysis.needs_new_photo = True
    analysis.is_photo_suitable = False
    for reason in prepared_uploads.retake_reasons:
        _append_retake_reason(analysis.retake_reasons, reason)


def _limited_unique_texts(values: list[str]) -> list[str]:
    output: list[str] = []
    for value in values:
        output = _with_limited_unique_text(output, value)
    return output


def _with_limited_unique_text(values: list[str], value: str) -> list[str]:
    if value not in values and len(values) < 8:
        return [*values, value]
    return values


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
    thumbnail = _create_eye_photo_thumbnail(
        upload,
        content_type,
        target_dir=target_dir,
        photo_type=photo_type,
        project_root=project_root,
    )
    retained_path = thumbnail.file_path if thumbnail is not None else relative_path
    metadata = {
        "ai_feature": AIUsageFeature.EYE_PHOTO_ANALYSIS.value,
        "content_type": (
            thumbnail.content_type if thumbnail is not None else content_type
        ),
        "original_content_type": content_type,
        "original_file_path": relative_path,
        "original_size_bytes": len(upload.content),
        "retained_file_kind": "thumbnail" if thumbnail is not None else "none",
        "size_bytes": thumbnail.size_bytes if thumbnail is not None else 0,
        "storage_policy": "delete_original_after_analysis",
        "thumbnail_content_type": (
            thumbnail.content_type if thumbnail is not None else None
        ),
        "thumbnail_path": thumbnail.file_path if thumbnail is not None else None,
        "thumbnail_size_bytes": thumbnail.size_bytes if thumbnail is not None else None,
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
            retained_path,
            photo_type.value,
            json.dumps(metadata, ensure_ascii=False, sort_keys=True),
        ),
    )
    photo_id = int(connection.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])
    return StoredEyePhoto(
        id=photo_id,
        photo_type=photo_type,
        file_path=retained_path,
        content_type=content_type,
        size_bytes=len(upload.content),
        original_file_path=relative_path,
        thumbnail_path=thumbnail.file_path if thumbnail is not None else None,
        thumbnail_content_type=thumbnail.content_type if thumbnail is not None else None,
        thumbnail_size_bytes=thumbnail.size_bytes if thumbnail is not None else None,
    )


def _create_eye_photo_thumbnail(
    upload: EyePhotoUpload,
    content_type: str,
    *,
    target_dir: Path,
    photo_type: PhotoType,
    project_root: Path,
) -> EyePhotoThumbnail | None:
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
        from pillow_heif import register_heif_opener
    except ImportError:
        return None

    if content_type in HEIC_EYE_PHOTO_CONTENT_TYPES:
        register_heif_opener()

    try:
        with Image.open(BytesIO(upload.content)) as image:
            thumbnail_image = ImageOps.exif_transpose(image)
            thumbnail_image.thumbnail(
                (
                    EYE_PHOTO_THUMBNAIL_MAX_SIDE_PX,
                    EYE_PHOTO_THUMBNAIL_MAX_SIDE_PX,
                ),
                Image.Resampling.LANCZOS,
            )
            if thumbnail_image.mode not in {"RGB", "L"}:
                thumbnail_image = thumbnail_image.convert("RGB")

            webp_path = target_dir / f"{photo_type.value}-thumbnail.webp"
            try:
                thumbnail_image.save(
                    webp_path,
                    format="WEBP",
                    quality=EYE_PHOTO_THUMBNAIL_QUALITY,
                    method=6,
                )
                thumbnail_path = webp_path
                thumbnail_content_type = "image/webp"
            except OSError:
                jpeg_path = target_dir / f"{photo_type.value}-thumbnail.jpg"
                thumbnail_image.save(
                    jpeg_path,
                    format="JPEG",
                    quality=EYE_PHOTO_THUMBNAIL_QUALITY,
                    optimize=True,
                )
                thumbnail_path = jpeg_path
                thumbnail_content_type = "image/jpeg"
    except (OSError, UnidentifiedImageError, ValueError):
        return None

    return EyePhotoThumbnail(
        file_path=_project_relative_path(thumbnail_path, project_root),
        content_type=thumbnail_content_type,
        size_bytes=thumbnail_path.stat().st_size,
    )


def _finalize_eye_photo_storage(
    connection: sqlite3.Connection,
    photos: list[StoredEyePhoto],
    project_root: Path,
) -> None:
    for photo in photos:
        row = connection.execute(
            """
            SELECT metadata_json
            FROM photos
            WHERE id = ?
            """,
            (photo.id,),
        ).fetchone()
        metadata = _json_mapping(row["metadata_json"]) if row is not None else {}
        metadata.pop("original_filename", None)
        metadata.pop("original_file_path", None)
        metadata["original_file_deleted"] = True
        metadata["storage_policy"] = "delete_original_after_analysis"
        metadata["retained_file_kind"] = (
            "thumbnail" if photo.thumbnail_path is not None else "none"
        )
        metadata["content_type"] = photo.thumbnail_content_type
        metadata["size_bytes"] = photo.thumbnail_size_bytes or 0
        retained_path = photo.thumbnail_path or f"data/uploads/deleted/photo-{photo.id}"
        connection.execute(
            """
            UPDATE photos
            SET
                file_path = ?,
                metadata_json = ?
            WHERE id = ?
            """,
            (
                retained_path,
                json.dumps(metadata, ensure_ascii=False, sort_keys=True),
                photo.id,
            ),
        )

    connection.commit()
    for photo in photos:
        _delete_local_photo_file(photo.original_file_path, project_root)


def _discard_unfinished_eye_photo_uploads(
    connection: sqlite3.Connection,
    photos: list[StoredEyePhoto],
    project_root: Path,
) -> None:
    for photo in photos:
        connection.execute("DELETE FROM photos WHERE id = ?", (photo.id,))
    connection.commit()

    for photo in photos:
        _delete_local_photo_file(photo.original_file_path, project_root)
        if photo.thumbnail_path is not None:
            _delete_local_photo_file(photo.thumbnail_path, project_root)


def _validated_content_type(upload: EyePhotoUpload) -> str:
    if not upload.content:
        raise EyePhotoAnalysisInputError(f"{upload.filename} is empty.")
    if len(upload.content) > MAX_EYE_PHOTO_UPLOAD_BYTES:
        raise EyePhotoAnalysisInputError(
            f"{upload.filename} is larger than the 12 MB local prototype limit."
        )

    content_type = _content_type_for_upload(upload)
    if content_type is None or content_type.lower() not in ALLOWED_EYE_PHOTO_CONTENT_TYPES:
        raise EyePhotoAnalysisInputError(
            f"{upload.filename} must be a JPEG, PNG, WebP, HEIC or HEIF image."
        )
    return content_type.lower()


def _content_type_for_upload(upload: EyePhotoUpload) -> str | None:
    raw_content_type = (
        upload.content_type.split(";")[0].strip().lower()
        if upload.content_type
        else None
    )
    guessed_content_type = mimetypes.guess_type(upload.filename)[0]
    suffix_content_type = _content_type_for_suffix(upload.filename)
    if raw_content_type in {None, "", "application/octet-stream", "binary/octet-stream"}:
        if guessed_content_type:
            return guessed_content_type.lower()
        return suffix_content_type or raw_content_type
    if raw_content_type == "image/jpg":
        return "image/jpeg"
    return raw_content_type


def _content_type_for_suffix(filename: str) -> str | None:
    suffix = Path(filename).suffix.lower()
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".heic": "image/heic",
        ".heif": "image/heif",
    }.get(suffix)


def _extension_for_upload(upload: EyePhotoUpload, content_type: str) -> str:
    guessed_extension = mimetypes.guess_extension(content_type)
    if guessed_extension:
        return ".jpg" if guessed_extension == ".jpe" else guessed_extension

    suffix = Path(upload.filename).suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}:
        return suffix
    return ".img"


def _openai_compatible_image_upload(
    upload: EyePhotoUpload,
    content_type: str,
) -> EyePhotoUpload:
    if content_type in OPENAI_EYE_PHOTO_CONTENT_TYPES:
        return EyePhotoUpload(
            filename=upload.filename,
            content_type=content_type,
            content=upload.content,
        )
    if content_type in HEIC_EYE_PHOTO_CONTENT_TYPES:
        return _convert_heic_to_jpeg_upload(upload)
    raise EyePhotoAnalysisInputError(
        f"{upload.filename} is not in an OpenAI-compatible image format."
    )


def _convert_heic_to_jpeg_upload(upload: EyePhotoUpload) -> EyePhotoUpload:
    try:
        from PIL import Image, ImageOps, UnidentifiedImageError
        from pillow_heif import register_heif_opener
    except ImportError as exc:
        raise EyePhotoAnalysisInputError(
            "HEIC/HEIF image support is not installed on the backend."
        ) from exc

    register_heif_opener()
    try:
        with Image.open(BytesIO(upload.content)) as image:
            normalized_image = ImageOps.exif_transpose(image)
            if normalized_image.mode not in {"RGB", "L"}:
                normalized_image = normalized_image.convert("RGB")
            output = BytesIO()
            normalized_image.save(output, format="JPEG", quality=92, optimize=True)
    except UnidentifiedImageError as exc:
        raise EyePhotoAnalysisInputError(
            f"{upload.filename} is not a valid HEIC/HEIF image."
        ) from exc
    except OSError as exc:
        raise EyePhotoAnalysisInputError(
            f"{upload.filename} could not be converted from HEIC/HEIF to JPEG."
        ) from exc

    return EyePhotoUpload(
        filename=f"{Path(upload.filename).stem or 'eye-photo'}.jpg",
        content_type="image/jpeg",
        content=output.getvalue(),
    )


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
        f"Oldal/profil fotó ID: {side_profile.id}, fajl: {side_profile.file_path}\n"
        if side_profile is not None
        else "Oldal/profil fotó: nincs feltöltve\n"
    )
    task_text = (
        "Feladat: elemezd a feltöltött fotókat muszempilla styling előkészítéshez.\n"
        f"Teljes arc fotó ID: {full_face.id}, fajl: {full_face.file_path}\n"
        f"Szemközeli fotó ID: {eye_closeup.id}, fajl: {eye_closeup.file_path}\n"
        f"{side_profile_text}\n"
        "Add vissza a feltetelezett fő szemformat a primary_eye_shape mezőben, "
        "és normal esetben ugyanezt az értéket add az ai_suggested_eye_shape mezőben. "
        "Az ai_suggested_eye_shape erteke pontosan az alabbi fix elsődleges "
        "EyeShapeGuide cimkek egyike vagy tobb eleme legyen: "
        f"{_primary_eye_shape_options_prompt(eye_shape_guide_options)}. "
        "A mandula altípusok nem elsődleges címkék, hanem a mandula szemformán "
        "belüli finomítások: "
        f"{_almond_variant_options_prompt(eye_shape_guide_options)}. "
        "Ha mandula az alapforma, a primary_eye_shape és ai_suggested_eye_shape "
        "mezőbe mandula szem kerüljön, az almond_variant mezőbe pedig a legjobb "
        "mandula altípus: laposabb mandula, szabályos/normál mandula vagy "
        "kerekebb mandula. "
        "Minden kategóriához adj külön döntést. Csak akkor válassz normál "
        "kategóriát, ha a képen tényleg látszik a semleges/arányos állapot; "
        "ha a kategória fotó alapján nem dönthető el, írd ezt: nem megállapítható. "
        "A választható kategóriák: "
        "eye_shape_category: mandula szem, kerek szem, kicsi/keskeny szem, "
        "szomorú/lefelé ívelő szem, felfelé ívelő szem, aszimmetrikus szem "
        "vagy alacsony szemöldök, illetve nem megállapítható. "
        "eye_distance_category: közel ülő szem, normál szemköz, távol ülő szem "
        "vagy nem megállapítható. "
        "eyelid_category: normál/látszó szemhéj, rejtett szemhéjú vagy "
        "megereszkedett szemhéj, illetve nem megállapítható. "
        "eye_depth_category: mélyen ülő szem, normál mélységű szem, kidülledő szem "
        "vagy nem megállapítható. "
        "Ha kettő vagy több kategória nem megállapítható, a confidence ne legyen "
        "magasabb 0.65-nél, és írd be a konkrét okot a visible_constraints vagy "
        "warnings listába. "
        "Ha kombinacio kell, a fix cimkeket ' + ' jellel válaszd el, peldaul: "
        "szomorú/lefelé ívelő szem + mandula szem. Ne irj ebbe a mezőbe saját, "
        "osszetett vagy magyarázatos szemforma-nevet. Enyhe lefelé záródást, "
        "enyhe mélyebb profilt, szemhéj-ráülést vagy aszimmetriát ne fő címkének "
        "válassz, hanem tedd a secondary_traits listába rövid magyar leírással. "
        "A szakmai döntés alapja elsősorban a külső szemzug iránya, "
        "szemállást/távolság, szemhéj takarasa, szemöldök helyzete, természetes "
        "pillaállomány becsult sűrűsege, iránya es teherbirasa, valamint a látható "
        "aszimmetria legyen. Az asymmetry_notes mezőt mindig töltsd ki: írd le, "
        "ha nincs látható eltérés, ha enyhe bal-jobb különbség látszik, vagy ha "
        "olyan aszimmetria merül fel, amelyre a szakembernek styling előtt külön "
        "figyelnie kell. A külső szemzug irányat a belső es külső szemzug "
        "egymashoz viszonyitótt magassagabol allapitsd meg; ne keverd ossze a "
        "szemöldök, szemhéjredo vagy pilláirány felfelé futo vonalaval. "
        "A mélyen ülő vagy kidülledő/protruding szem megitelesehez "
        "elsősorban az oldal/profil fotót használd. Ha van értelmezhető oldal/profil "
        "fotó, az orbital_depth mezőben adj óvatos kategóriás döntést: mélyen ülő vagy "
        "mélyebben ülő, enyhén mélyebb profiljegy, semleges/nem feltuno, "
        "kidülledő/protruding. Csak akkor legyen "
        "nem megállapítható, ha a profilkep hiányzik, nem profil szogu, a szem nem "
        "látszik, vagy a minőség/takaras tényleg megakadalyozza. Ilyenkor ezt tedd be "
        "a visible_constraints vagy warnings koze is. "
        "Ha barmely fotó nem alkalmas megbízható elemzesre, needs_new_photo legyen true "
        "es a retake_reasons legyen konkret, gyakorlatias lista."
    )
    content = [
        {"type": "input_text", "text": task_text},
        {
            "type": "input_text",
            "text": (
                f"KEP 1 - teljes arc fotó. ID: {full_face.id}, fajl: {full_face.file_path}. "
                "Ezt az aranyokhoz, szemköz/távolsághoz es aszimmetriához használd."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(
                full_face_upload.content,
                full_face_upload.content_type or full_face.content_type,
            ),
            "detail": image_detail,
        },
        {
            "type": "input_text",
            "text": (
                f"KEP 2 - szemközeli fotó. ID: {eye_closeup.id}, fajl: {eye_closeup.file_path}. "
                "Ezt a szemhéj, külső szemzug, természetes pillaállomány, pilláirány "
                "es látható takaras elemzesehez használd. Külső szemzugnal a belső "
                "szemzughoz kepest nezd, hogy a lateralis szemzug magasabban, azonos "
                "magassagban vagy lejjebb van-e; szemöldök- vagy szemhéjredo-ív nem "
                "szamit felfelé tartó szemzugnak."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(
                eye_closeup_upload.content,
                eye_closeup_upload.content_type or eye_closeup.content_type,
            ),
            "detail": image_detail,
        },
    ]
    if side_profile_upload is not None and side_profile is not None:
        content.extend(
            [
                {
                    "type": "input_text",
                    "text": (
                        f"KEP 3 - oldal/profil fotó. ID: {side_profile.id}, "
                        f"fajl: {side_profile.file_path}. Ezt használd elsődleges "
                        "forráskent az orbital_depth es profile_depth_notes mezőkhoz. "
                        "Ha a szem es az orbitalis perem látszik, adj óvatos melyseg "
                        "kategóriás döntést, ne hagyd nem megállapítható értéken pusztan "
                        "azert, mert nem tokeletes a kep. Ha a szemöldökcsont vagy "
                        "orbitalis perem előre all es a szem a perem alatt/mogott hat, "
                        "az styling szempontbol lehet enyhe/mérsékelt mélyebb profiljel, "
                        "de csak erős és egyértelmű esetben legyen fő mélyen ülő "
                        "szemforma-címke."
                    ),
                },
                {
                    "type": "input_image",
                    "image_url": _image_data_url(
                        side_profile_upload.content,
                        side_profile_upload.content_type or side_profile.content_type,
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
            "A külső szemzug külön validalasa nem futott le; az alap elemzes maradt ervenyben.",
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
        "Feladat: ellenőrizd kifejezetten a külső szemzug irányat.\n"
        f"Fő elemzes jelenlegi outer_corner_direction: {analysis.features.outer_corner_direction}\n"
        "Ha a jelenlegi irány ellentmond a belső-külső szemzug valódi viszonyanak, "
        "should_override_current legyen true. A validated_outer_corner_direction mezőben "
        "rövid magyar szakmai cimket adj vissza, peldaul: enyhen lefelé tartó, "
        "egyeneshez kozeli, vagy felfelé tartó."
    )
    return [
        {"type": "input_text", "text": task_text},
        {
            "type": "input_text",
            "text": (
                f"KEP 1 - teljes arc kontroll. ID: {full_face.id}, fajl: {full_face.file_path}. "
                "Csak a fej/kamera doles es szimmetria óvatos kontrolljahoz használd."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(
                full_face_upload.content,
                full_face_upload.content_type or full_face.content_type,
            ),
            "detail": image_detail,
        },
        {
            "type": "input_text",
            "text": (
                f"KEP 2 - szemközeli fő validacios kep. ID: {eye_closeup.id}, "
                f"fajl: {eye_closeup.file_path}. Ezen merd a lateralis/külső szemzugot "
                "a belső szemzughoz kepest."
            ),
        },
        {
            "type": "input_image",
            "image_url": _image_data_url(
                eye_closeup_upload.content,
                eye_closeup_upload.content_type or eye_closeup.content_type,
            ),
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
            "Külső szemzug validalas elutasitva: az alap lefelé tartó irányt "
            "a kontroll nem irhatja felul óvatos felfelé becslessel.",
        )
        return
    if validated_category == "up" and _outer_corner_upturn_rationale_is_weak(
        validation.rationale
    ):
        _append_warning(
            analysis.warnings,
            "Külső szemzug validalas elutasitva: a felfelé irányu kontroll "
            "nem volt eleg egyertelmu.",
        )
        return

    analysis.features.outer_corner_direction = validation.validated_outer_corner_direction
    _append_warning(
        analysis.warnings,
        (
            "Külső szemzug validalva: a szemközeli ellenőrzés felulirta az alap "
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


def _primary_eye_shape_options_prompt(
    options: tuple[EyeShapeGuideOption, ...],
) -> str:
    return "; ".join(
        option.name_hu
        for option in options
        if option.slug not in ALMOND_VARIANT_SLUGS
    )


def _almond_variant_options_prompt(
    options: tuple[EyeShapeGuideOption, ...],
) -> str:
    return "; ".join(
        ALMOND_VARIANT_LABELS[slug]
        for slug in ("flat_almond", "normal_almond", "round_almond")
    )


def _normalize_suggested_eye_shape_to_fixed_guide(
    analysis: AIEyePhotoAnalysisOutput,
    options: tuple[EyeShapeGuideOption, ...],
) -> None:
    primary_source = _optional_text(analysis.features.primary_eye_shape)
    suggested_source = _optional_text(analysis.features.ai_suggested_eye_shape)
    if _feature_text_is_uncertain(primary_source):
        primary_source = None
    if _feature_text_is_uncertain(suggested_source):
        suggested_source = None
    if primary_source is None and suggested_source is None:
        analysis.features.primary_eye_shape = UNCERTAIN_FEATURE_LABEL
        analysis.features.ai_suggested_eye_shape = UNCERTAIN_FEATURE_LABEL
        return
    if primary_source is not None and EYE_SHAPE_LABEL_SEPARATOR not in primary_source:
        fixed_eye_shape = _fixed_primary_eye_shape_label(primary_source, options)
    else:
        fixed_eye_shape = _fixed_eye_shape_label(
            suggested_source,
            options,
        )
    if fixed_eye_shape is None:
        _append_warning(
            analysis.warnings,
            "Szemforma cimke nem illesztheto egyértelműen a fix EyeShapeGuide listara.",
        )
        return
    if (
        fixed_eye_shape == analysis.features.ai_suggested_eye_shape
        and analysis.features.primary_eye_shape == fixed_eye_shape
    ):
        return

    analysis.features.primary_eye_shape = fixed_eye_shape
    analysis.features.ai_suggested_eye_shape = fixed_eye_shape
    _append_warning(
        analysis.warnings,
        "Szemforma cimke fix EyeShapeGuide opciohoz igazitva.",
    )


def _normalize_almond_variant_to_feature(
    analysis: AIEyePhotoAnalysisOutput,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> None:
    primary_label, primary_variant_slug = _fold_almond_variant_eye_shape_label(
        analysis.features.primary_eye_shape,
        options,
    )
    suggested_label, suggested_variant_slug = _fold_almond_variant_eye_shape_label(
        analysis.features.ai_suggested_eye_shape,
        options,
    )

    if primary_label is not None:
        analysis.features.primary_eye_shape = primary_label
    if suggested_label is not None:
        analysis.features.ai_suggested_eye_shape = suggested_label

    variant_slug = (
        primary_variant_slug
        or suggested_variant_slug
        or _almond_variant_slug_from_sources(
            (
                analysis.features.almond_variant,
                analysis.features.primary_eye_shape,
                analysis.features.ai_suggested_eye_shape,
                *analysis.features.secondary_traits,
            ),
            options,
        )
    )
    if variant_slug is None and (
        _eye_shape_label_contains_slug(
            analysis.features.primary_eye_shape,
            ALMOND_PARENT_SLUG,
            options,
        )
        or _eye_shape_label_contains_slug(
            analysis.features.ai_suggested_eye_shape,
            ALMOND_PARENT_SLUG,
            options,
        )
    ):
        variant_slug = "normal_almond"

    if variant_slug is None:
        analysis.features.almond_variant = None
        return

    analysis.features.almond_variant = ALMOND_VARIANT_LABELS[variant_slug]
    _append_secondary_trait(
        analysis.features.secondary_traits,
        ALMOND_VARIANT_TRAITS[variant_slug],
    )


def _normalize_feature_category_decisions(
    analysis: AIEyePhotoAnalysisOutput,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> None:
    _normalize_feature_category_decisions_for_set(analysis.features, options)


def _enforce_eye_photo_uncertainty_policy(
    analysis: AIEyePhotoAnalysisOutput,
) -> None:
    category_values = (
        analysis.features.eye_shape_category,
        analysis.features.eye_distance_category,
        analysis.features.eyelid_category,
        analysis.features.eye_depth_category,
    )
    uncertain_category_count = sum(
        _feature_text_is_uncertain(value) for value in category_values
    )
    if uncertain_category_count >= 2:
        analysis.confidence = min(analysis.confidence, 0.65)
        _append_warning(
            analysis.warnings,
            "Több alap kategória nem megállapítható a fotók alapján; az elemzés csak előzetes becslés.",
        )
    if not _feature_text_is_uncertain(analysis.features.ai_suggested_eye_shape):
        return

    analysis.needs_new_photo = True
    analysis.is_photo_suitable = False
    analysis.confidence = min(analysis.confidence, 0.45)
    _append_retake_reason(
        analysis.retake_reasons,
        "A szemforma nem állapítható meg biztonságosan; készíts élesebb, frontális szemközeli fotót.",
    )
    _append_warning(
        analysis.warnings,
        "Az AI nem adott használható szemforma-címkét, ezért styling döntés nem indulhat ebből az elemzésből.",
    )


def _normalize_feature_category_decisions_for_set(
    features: EyePhotoFeatureSet,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> None:
    features.eye_shape_category = _fixed_shape_category_label_from_sources(
        (
            features.eye_shape_category,
            features.primary_eye_shape,
            features.ai_suggested_eye_shape,
        ),
        options,
    )
    features.eye_distance_category = _fixed_eye_distance_category_label(
        (features.eye_distance_category, features.eye_spacing),
        options,
    )
    features.eyelid_category = _fixed_eyelid_category_label(
        (features.eyelid_category, features.eyelid_state, *features.secondary_traits),
        options,
    )
    features.eye_depth_category = _fixed_eye_depth_category_label(
        (
            features.eye_depth_category,
            features.orbital_depth,
            features.profile_depth_notes,
            *features.secondary_traits,
        ),
        options,
    )


def _fixed_shape_category_label_from_sources(
    sources: tuple[str | None, ...],
    options: tuple[EyeShapeGuideOption, ...],
) -> str:
    for source in sources:
        if _feature_text_is_uncertain(source):
            continue
        for part in _eye_shape_label_parts(_optional_text(source) or ""):
            slug = _eye_shape_slug_for_value(part, options)
            if slug in EYE_SHAPE_CATEGORY_SLUGS:
                return _option_label_for_slug(slug, options) or part
    return UNCERTAIN_FEATURE_LABEL


def _fixed_eye_distance_category_label(
    sources: tuple[str | None, ...],
    options: tuple[EyeShapeGuideOption, ...],
) -> str:
    combined_key = _combined_feature_key(sources)
    if not combined_key or _feature_key_is_uncertain(combined_key):
        return UNCERTAIN_FEATURE_LABEL
    if any(term in combined_key for term in ("tavol_ulo", "tavolabb", "wide_set")):
        return _option_label_for_slug("wide_set", options) or "távol ülő szem"
    if any(term in combined_key for term in ("kozel_ulo", "kozelebb", "close_set")):
        return _option_label_for_slug("close_set", options) or "közel ülő szem"
    if any(
        term in combined_key
        for term in (
            "normal",
            "normalhoz_kozeli",
            "atlagos",
            "aranyos",
            "szabalyos_szemkoz",
            "kiegyensulyozott_szemkoz",
        )
    ):
        return _option_label_for_slug("normal", options) or "normál szemköz"
    return UNCERTAIN_FEATURE_LABEL


def _fixed_eyelid_category_label(
    sources: tuple[str | None, ...],
    options: tuple[EyeShapeGuideOption, ...],
) -> str:
    combined_key = _combined_feature_key(sources)
    if not combined_key or _feature_key_is_uncertain(combined_key):
        return UNCERTAIN_FEATURE_LABEL
    if any(
        term in combined_key
        for term in (
            "megereszkedett",
            "logo_szemhej",
            "sagging_lid",
        )
    ):
        return _option_label_for_slug("sagging_lid", options) or "megereszkedett szemhéj"
    if any(
        term in combined_key
        for term in (
            "reszben_rejtett",
            "kifejezetten_rejtett",
            "rejtett_szemhej",
            "rejtett_szemheju",
            "kapucnis",
            "fedett",
            "takart",
            "hooded",
        )
    ):
        return _option_label_for_slug("hooded", options) or "rejtett szemhéjú"
    if any(
        term in combined_key
        for term in (
            "normal_szemhej",
            "normal_szemheju",
            "normal_eyelid",
            "latszo_szemhej",
            "lathato_szemhej",
            "lathato_mobil_szemhej",
            "lathato_szemhejredo",
            "nyitott_szemhej",
            "mobil_szemhej_latszik",
        )
    ):
        return _option_label_for_slug("normal_eyelid", options) or "normál/látszó szemhéj"
    return UNCERTAIN_FEATURE_LABEL


def _fixed_eye_depth_category_label(
    sources: tuple[str | None, ...],
    options: tuple[EyeShapeGuideOption, ...],
) -> str:
    combined_key = _combined_feature_key(sources)
    if _feature_key_indicates_non_negated_protruding(combined_key):
        return _option_label_for_slug("protruding", options) or "kidülledő szem"
    if _is_neutral_profile_depth(combined_key):
        return _option_label_for_slug("normal_depth", options) or "normál mélységű szem"
    if _feature_key_indicates_non_negated_deep_set(combined_key):
        return _option_label_for_slug("deep_set", options) or "mélyen ülő szem"
    if not combined_key or _feature_key_is_uncertain(combined_key):
        return UNCERTAIN_FEATURE_LABEL
    return UNCERTAIN_FEATURE_LABEL


def _combined_feature_key(sources: tuple[str | None, ...]) -> str:
    return _profile_depth_key(
        " ".join(
            text
            for source in sources
            if (text := _optional_text(source)) is not None
        )
    )


def _feature_text_is_uncertain(value: str | None) -> bool:
    return _feature_key_is_uncertain(_profile_depth_key(value))


def _feature_key_is_uncertain(value_key: str) -> bool:
    if not value_key:
        return True
    uncertain_terms = (
        "nem_megallapithato",
        "nem_ertekelheto",
        "nem_eleg",
        "nem_elegendo",
        "nem_dontheto_el",
        "nem_lathato",
        "nem_latszik",
        "nincs_adat",
        "nincs_eleg_adat",
        "hianyzo",
        "ismeretlen",
        "bizonytalan",
        "takaras_miatt_nem",
        "takart_nem_ertekelheto",
        "eletlen",
        "homalyos",
        "rossz_minoseg",
    )
    return any(term in value_key for term in uncertain_terms)


def _fixed_eye_shape_label(
    value: str | None,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> str | None:
    labels = _fixed_eye_shape_labels(value, options)
    if not labels:
        return None
    return EYE_SHAPE_LABEL_SEPARATOR.join(labels)


def _fixed_primary_eye_shape_label(
    value: str | None,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> str | None:
    labels = _fixed_eye_shape_labels(value, options)
    if not labels:
        return None
    return labels[0]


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
    if not value_key or _feature_key_is_uncertain(value_key):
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
    if slug_key in ALMOND_VARIANT_SLUGS:
        return _option_label_for_slug(ALMOND_PARENT_SLUG, options) or "mandula szem"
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
    if any(slug in candidates for slug in ALMOND_VARIANT_SLUGS):
        candidates = [
            slug for slug in candidates if slug not in {"almond", "round"}
        ]
    return candidates


def _fold_almond_variant_eye_shape_label(
    value: str | None,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> tuple[str | None, str | None]:
    value_text = _optional_text(value)
    if value_text is None:
        return None, None

    labels: list[str] = []
    variant_slug: str | None = None
    for part in _eye_shape_label_parts(value_text):
        slug = _eye_shape_slug_for_value(part, options)
        if slug in ALMOND_VARIANT_SLUGS:
            if variant_slug is None:
                variant_slug = slug
            parent_label = _option_label_for_slug(ALMOND_PARENT_SLUG, options)
            _append_unique_label(labels, parent_label or "mandula szem")
            continue
        _append_unique_label(labels, part)

    if not labels:
        return value_text, variant_slug
    return EYE_SHAPE_LABEL_SEPARATOR.join(labels), variant_slug


def _almond_variant_slug_from_sources(
    sources: tuple[str | None, ...],
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> str | None:
    source_keys: list[str] = []
    for source in sources:
        source_text = _optional_text(source)
        if source_text is None:
            continue
        source_key = _profile_depth_key(source_text)
        if source_key:
            source_keys.append(source_key)
        slug = _eye_shape_slug_for_value(source_text, options)
        if slug in ALMOND_VARIANT_SLUGS:
            return slug

        has_almond_context = "mandula" in source_key or "almond" in source_key
        if not has_almond_context:
            continue
        if any(
            term in source_key
            for term in (
                "kerekebb",
                "kerekitett",
                "kerekhez",
                "nyitottabb",
                "rounder",
            )
        ):
            return "round_almond"
        if any(
            term in source_key
            for term in (
                "laposabb",
                "lapos",
                "keskenyebb",
                "szukebb",
                "flat",
                "flatter",
            )
        ):
            return "flat_almond"
        if any(
            term in source_key
            for term in (
                "szabalyos",
                "normal",
                "atlagos",
                "klasszikus",
                "regular",
            )
        ):
            return "normal_almond"
    combined_key = "_".join(source_keys)
    if "mandula" not in combined_key and "almond" not in combined_key:
        return None
    if any(
        term in combined_key
        for term in (
            "kerekebb",
            "kerekitett",
            "kerekhez",
            "nyitottabb",
            "rounder",
        )
    ):
        return "round_almond"
    if "kerek_szem" in combined_key and any(
        term in combined_key
        for term in (
            "enyhen",
            "kisse",
            "nem_dominans",
            "szemhej_raul",
            "szemhej_raules",
            "kulso_harmad",
            "melyebb",
            "aszimmetria",
        )
    ):
        return "round_almond"
    if any(
        term in combined_key
        for term in (
            "laposabb",
            "lapos",
            "keskenyebb",
            "szukebb",
            "flat",
            "flatter",
        )
    ):
        return "flat_almond"
    if any(
        term in combined_key
        for term in (
            "szabalyos",
            "normal",
            "atlagos",
            "klasszikus",
            "regular",
        )
    ):
        return "normal_almond"
    return None


def _eye_shape_label_contains_slug(
    value: str | None,
    slug: str,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> bool:
    return any(
        _eye_shape_slug_for_value(part, options) == slug
        for part in _eye_shape_label_parts(_optional_text(value) or "")
    )


def _eye_shape_slug_for_value(
    value: str | None,
    options: tuple[EyeShapeGuideOption, ...] = DEFAULT_EYE_SHAPE_GUIDE_OPTIONS,
) -> str | None:
    value_key = _profile_depth_key(value)
    if not value_key:
        return None

    for option in options:
        if value_key in {
            _profile_depth_key(option.name_hu),
            _profile_depth_key(option.slug),
            _profile_depth_key(option.eye_shape_type),
        }:
            return option.slug

    alias_slug = EYE_SHAPE_SLUG_ALIASES.get(value_key)
    if alias_slug is not None:
        return alias_slug

    candidates = _eye_shape_candidate_slugs(value_key)
    return candidates[0] if candidates else None


def _calibrated_suggested_eye_shape(
    suggested_eye_shape: str | None,
    outer_corner_direction: str | None,
    *,
    needs_new_photo: bool,
) -> str | None:
    if needs_new_photo:
        return suggested_eye_shape
    outer_corner_direction_text = _optional_text(outer_corner_direction)
    outer_corner_category = _outer_corner_direction_category(outer_corner_direction)
    if not _outer_corner_direction_is_strong_down(outer_corner_direction):
        if outer_corner_direction_text is None or outer_corner_category == "uncertain":
            return suggested_eye_shape
        return _eye_shape_without_downturned_part(suggested_eye_shape)
    if _eye_shape_text_is_downturned(suggested_eye_shape):
        return suggested_eye_shape
    suggested_text = _optional_text(suggested_eye_shape)
    if suggested_text is None:
        return "szomorú/lefelé ívelő szem"
    return f"szomorú/lefelé ívelő szem{EYE_SHAPE_LABEL_SEPARATOR}{suggested_text}"


def _eye_shape_without_downturned_part(value: str | None) -> str | None:
    value_text = _optional_text(value)
    if value_text is None:
        return None
    parts = _eye_shape_label_parts(value_text)
    if len(parts) < 2:
        return value_text
    remaining_parts = [
        part for part in parts if not _eye_shape_text_is_downturned(part)
    ]
    if not remaining_parts or len(remaining_parts) == len(parts):
        return value_text
    return EYE_SHAPE_LABEL_SEPARATOR.join(remaining_parts)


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
    if _outer_corner_downturn_is_negated(value_key):
        if any(term in value_key for term in ("felfele", "emelkedo", "upturned")):
            return "up"
        if any(term in value_key for term in ("egyenes", "vizszintes", "azonos")):
            return "neutral"
        return "uncertain"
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


def _outer_corner_downturn_is_negated(value_key: str) -> bool:
    negated_terms = (
        "nem_lefele",
        "nem_lefele_zaro",
        "nem_lefele_zarodo",
        "nem_lefele_ivelo",
        "nem_szomoru",
        "nem_downturned",
        "nincs_lefele",
        "nincs_lefele_zaro",
        "nincs_lefele_zarodo",
        "nincs_szomoru",
    )
    return any(term in value_key for term in negated_terms)


def _outer_corner_downturned_appearance(value_key: str) -> bool:
    sad_eye_terms = (
        "szomoru",
        "szomorús",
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


def _outer_corner_direction_is_strong_down(value: str | None) -> bool:
    value_key = _profile_depth_key(value)
    if _outer_corner_direction_category(value) != "down":
        return False
    weak_terms = (
        "alig",
        "csak_enyhe",
        "enyhen",
        "enyhe",
        "kisse",
        "kicsit",
        "picit",
        "mersekelt",
        "minimalis",
        "ovatos",
        "egyeneshez_kozeli",
        "egyeneshez_kozel",
        "inkabb_egyenes",
        "kozel_egyenes",
        "egyeneshez",
        "normalhoz_kozeli",
        "masodlagos",
        "nem_fo",
        "nem_dominans",
        "nem_eros",
        "nem_egyertelmu",
        "nem_hatarozott",
        "bizonytalan",
    )
    strong_qualifiers = (
        "egyertelmu",
        "egyertelmuen",
        "eros",
        "erosen",
        "dominans",
        "tisztan",
        "jol_lathato",
        "hatarozott",
    )
    negated_strong_qualifiers = (
        "nem_egyertelmu",
        "nem_egyertelmuen",
        "nem_eros",
        "nem_erosen",
        "nem_dominans",
        "nem_tisztan",
        "nem_jol_lathato",
        "nem_hatarozott",
    )
    has_weak_qualifier = any(term in value_key for term in weak_terms)
    has_negated_strong_qualifier = any(
        term in value_key for term in negated_strong_qualifiers
    )
    has_strong_qualifier = any(
        term in value_key for term in strong_qualifiers
    ) and not has_negated_strong_qualifier
    if has_weak_qualifier and not has_strong_qualifier:
        return False
    strong_terms = (
        "szomoru",
        "lefele_zaro",
        "lefele_zarodo",
        "lefele_huzott",
        "kulso_harmad_lefele",
        "lejjebb",
        "downturned",
    )
    return any(term in value_key for term in strong_terms)


def _calibrate_secondary_traits_from_features(
    analysis: AIEyePhotoAnalysisOutput,
) -> None:
    if analysis.needs_new_photo:
        return

    outer_corner_category = _outer_corner_direction_category(
        analysis.features.outer_corner_direction
    )
    eye_shape_for_secondary_traits = _calibrated_suggested_eye_shape(
        analysis.features.primary_eye_shape
        or analysis.features.ai_suggested_eye_shape,
        analysis.features.outer_corner_direction,
        needs_new_photo=analysis.needs_new_photo,
    )
    analysis.features.secondary_traits = (
        _secondary_traits_without_contradicted_downturn(
            analysis.features.secondary_traits,
            analysis.features.outer_corner_direction,
        )
    )
    if (
        outer_corner_category == "down"
        and not _outer_corner_direction_is_strong_down(
            analysis.features.outer_corner_direction
        )
        and not _eye_shape_text_is_downturned(eye_shape_for_secondary_traits)
    ):
        _append_secondary_trait(
            analysis.features.secondary_traits,
            "enyhe lefelé záródó külső harmad",
        )

    orbital_depth_key = _profile_depth_key(analysis.features.orbital_depth)
    if (
        _profile_depth_is_mildly_deep(orbital_depth_key)
        and "melyen_ulo" not in _profile_depth_key(
            eye_shape_for_secondary_traits
        )
    ):
        _append_secondary_trait(
            analysis.features.secondary_traits,
            "enyhén mélyebb profiljel",
        )


def _apply_eye_shape_decision_rules(
    analysis: AIEyePhotoAnalysisOutput,
) -> None:
    current_eye_shape = (
        analysis.features.primary_eye_shape
        or analysis.features.ai_suggested_eye_shape
    )
    decided_eye_shape = _decided_eye_shape_label_from_observations(
        current_eye_shape,
        analysis.features.secondary_traits,
        outer_corner_direction=analysis.features.outer_corner_direction,
        eyelid_state=analysis.features.eyelid_state,
        orbital_depth=analysis.features.orbital_depth,
        profile_depth_notes=analysis.features.profile_depth_notes,
        brow_position=analysis.features.brow_position,
        asymmetry_notes=analysis.features.asymmetry_notes,
        needs_new_photo=analysis.needs_new_photo,
    )
    if decided_eye_shape is None or decided_eye_shape == current_eye_shape:
        return

    analysis.features.primary_eye_shape = decided_eye_shape
    analysis.features.ai_suggested_eye_shape = decided_eye_shape
    _append_warning(
        analysis.warnings,
        "Szemforma döntési réteg alkalmazva a megfigyelt szemjegyek alapján.",
    )


def _decided_eye_shape_label_from_observations(
    suggested_eye_shape: str | None,
    trait_values: list[str],
    *,
    outer_corner_direction: str | None = None,
    eyelid_state: str | None = None,
    orbital_depth: str | None = None,
    profile_depth_notes: str | None = None,
    brow_position: str | None = None,
    asymmetry_notes: str | None = None,
    needs_new_photo: bool = False,
) -> str | None:
    if needs_new_photo:
        return suggested_eye_shape

    decided_eye_shape = _calibrated_suggested_eye_shape(
        suggested_eye_shape,
        outer_corner_direction,
        needs_new_photo=needs_new_photo,
    )
    decided_eye_shape = _depth_dominant_almond_label_from_feature_values(
        decided_eye_shape,
        trait_values,
        orbital_depth=orbital_depth,
        profile_depth_notes=profile_depth_notes,
        brow_position=brow_position,
        eyelid_state=eyelid_state,
    )
    decided_eye_shape = _round_eye_variant_from_feature_values(
        decided_eye_shape,
        trait_values,
        outer_corner_direction=outer_corner_direction,
        eyelid_state=eyelid_state,
        orbital_depth=orbital_depth,
        asymmetry_notes=asymmetry_notes,
    )
    return decided_eye_shape


def _depth_dominant_almond_label_from_feature_values(
    suggested_eye_shape: str | None,
    trait_values: list[str],
    *,
    orbital_depth: str | None = None,
    profile_depth_notes: str | None = None,
    brow_position: str | None = None,
    eyelid_state: str | None = None,
) -> str | None:
    fixed_labels = _fixed_eye_shape_labels(suggested_eye_shape)
    if fixed_labels not in (
        ["mandula szem"],
        ["kerekebb mandula szem"],
        ["laposabb mandula szem"],
        ["szabályos/normál mandula szem"],
    ):
        return suggested_eye_shape
    if not _traits_indicate_elongated_almond_base(trait_values):
        return suggested_eye_shape
    if not _features_indicate_depth_dominant_profile(
        trait_values,
        orbital_depth=orbital_depth,
        profile_depth_notes=profile_depth_notes,
        brow_position=brow_position,
        eyelid_state=eyelid_state,
    ):
        return suggested_eye_shape
    return f"mélyen ülő szem{EYE_SHAPE_LABEL_SEPARATOR}mandula szem"


def _traits_indicate_elongated_almond_base(trait_values: list[str]) -> bool:
    traits_key = _profile_depth_key(" ".join(trait_values))
    if not traits_key:
        return False
    base_terms = (
        "alap_forma_nyujtott_mandulas",
        "alapforma_nyujtott_mandulas",
        "nyujtott_mandulas_alap",
        "nyujtott_mandulas",
        "mandulas_alap",
    )
    return any(term in traits_key for term in base_terms)


def _features_indicate_depth_dominant_profile(
    trait_values: list[str],
    *,
    orbital_depth: str | None = None,
    profile_depth_notes: str | None = None,
    brow_position: str | None = None,
    eyelid_state: str | None = None,
) -> bool:
    feature_values = [
        *trait_values,
        orbital_depth,
        profile_depth_notes,
        brow_position,
        eyelid_state,
    ]
    feature_key = _profile_depth_key(
        " ".join(
            text
            for value in feature_values
            if (text := _optional_text(value)) is not None
        )
    )
    if not feature_key:
        return False
    if "semleges" in feature_key:
        return False
    if _feature_key_indicates_non_negated_protruding(feature_key):
        return False

    depth_terms = ("melyebb", "melyen", "hatrabb", "mogott", "perem_alatt")
    profile_structure_terms = (
        "szemoldokcsont",
        "orbitalis",
        "felso_perem",
        "perem_alatt",
        "mogott",
        "szemhez_viszonylag_kozeli",
        "szemhez_kozeli",
        "alacsony_szemoldok",
        "alacsony_szemoldokpozicio",
        "kozepesen_alacsony_szemoldok",
    )
    return any(term in feature_key for term in depth_terms) and any(
        term in feature_key for term in profile_structure_terms
    )


def _feature_key_indicates_non_negated_protruding(feature_key: str) -> bool:
    if not any(term in feature_key for term in ("kidulledo", "protruding")):
        return False
    if "nem_latszik" in feature_key or "nem_lathato" in feature_key:
        return False
    negated_terms = (
        "nem_kidulledo",
        "nem_latszik_kidulledo",
        "nem_lathato_kidulledo",
        "kidulledo_jel_nem",
        "kidulledo_jel_nem_latszik",
        "protruding_jel_nem",
        "nem_protruding",
    )
    return not any(term in feature_key for term in negated_terms)


def _feature_key_indicates_non_negated_deep_set(feature_key: str) -> bool:
    if not any(
        term in feature_key
        for term in (
            "melyen_ulo",
            "melyebben_ulo",
            "melyebb",
            "hatrabb",
            "perem_alatt",
            "mogott",
            "deep_set",
        )
    ):
        return False
    negated_terms = (
        "nem_melyen_ulo",
        "nem_melyebben_ulo",
        "nem_melyebb",
        "nincs_melyen_ulo",
        "nincs_melyebb",
        "melyen_ulo_jel_nem",
        "deep_set_jel_nem",
        "nem_deep_set",
    )
    return not any(term in feature_key for term in negated_terms)


def _secondary_traits_without_contradicted_downturn(
    trait_values: list[str],
    outer_corner_direction: str | None,
) -> list[str]:
    outer_corner_category = _outer_corner_direction_category(outer_corner_direction)
    if outer_corner_category not in {"neutral", "up"}:
        return trait_values
    return [
        trait
        for trait in trait_values
        if not _secondary_trait_is_downturned_outer_corner(trait)
    ]


def _secondary_trait_is_downturned_outer_corner(value: str) -> bool:
    value_key = _profile_depth_key(value)
    return (
        any(term in value_key for term in ("lefele", "szomoru", "downturned"))
        and any(term in value_key for term in ("kulso", "szemzug", "harmad"))
    )


def _round_eye_variant_from_feature_values(
    suggested_eye_shape: str | None,
    trait_values: list[str],
    *,
    outer_corner_direction: str | None = None,
    eyelid_state: str | None = None,
    orbital_depth: str | None = None,
    asymmetry_notes: str | None = None,
) -> str | None:
    fixed_labels = _fixed_eye_shape_labels(suggested_eye_shape)
    if fixed_labels != ["kerek szem"]:
        return suggested_eye_shape

    feature_values = [
        *trait_values,
        outer_corner_direction,
        eyelid_state,
        orbital_depth,
        asymmetry_notes,
    ]
    feature_key = _profile_depth_key(
        " ".join(
            text
            for value in feature_values
            if (text := _optional_text(value)) is not None
        )
    )
    if not feature_key:
        return suggested_eye_shape

    strong_round_terms = (
        "dominans_kerek",
        "erosen_kerek",
        "eros_kerek",
        "egyertelmuen_kerek",
        "hatarozottan_kerek",
        "korkoros",
        "babas",
        "magas_szemres",
        "nagyon_nyitott",
        "jelentosen_nyitott",
        "felso_es_also_sclera",
        "sclera",
    )
    softening_terms = (
        "enyhen",
        "enyhe",
        "kisse",
        "kicsit",
        "mersekelt",
        "nem_dominans",
        "nem_eros",
        "nem_egyertelmu",
        "egyeneshez_kozeli",
    )
    almond_context_terms = (
        "felfele_tarto",
        "felfele",
        "nem_dominans_kulso_szemzug",
        "szemhej_raul",
        "szemhej_raules",
        "kulso_harmad",
        "melyebb",
        "profiljegy",
        "nyitottsagi_elteres",
        "aszimmetria",
        "egyeneshez_kozeli",
    )

    has_strong_round = any(term in feature_key for term in strong_round_terms)
    has_softening = any(term in feature_key for term in softening_terms)
    has_almond_context = any(term in feature_key for term in almond_context_terms)
    if has_strong_round and not has_softening:
        return suggested_eye_shape
    if has_softening and has_almond_context:
        return "kerekebb mandula szem"
    return suggested_eye_shape


def _append_secondary_trait(values: list[str], trait: str) -> None:
    trait_key = _profile_depth_key(trait)
    seen = {_profile_depth_key(value) for value in values}
    if trait_key not in seen and len(values) < 8:
        values.append(trait)


def _profile_depth_is_mildly_deep(value_key: str) -> bool:
    if not value_key:
        return False
    if "nem_megallapithato" in value_key or "semleges" in value_key:
        return False
    mild_terms = ("enyhen", "enyhe", "mersekelt", "kisse", "melyebb")
    deep_terms = ("mely", "melyebb", "hatrabb", "perem_alatt", "mogott")
    return any(term in value_key for term in mild_terms) and any(
        term in value_key for term in deep_terms
    )


def _outer_corner_upturn_rationale_is_weak(value: str | None) -> bool:
    value_key = _profile_depth_key(value)
    weak_terms = (
        "kisse",
        "enyhen",
        "látszik",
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
    if "egyértelműen" in value_key or "egyertelmu" in value_key:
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

    analysis.features.orbital_depth = "enyhén mélyebb profiljel (profilfotó alapján)"
    analysis.features.profile_depth_notes = (
        "Profilkalibracio: az oldalnezeti kep előre allo orbitalis vagy "
        "szemöldökperem jelet mutat, ezert styling szempontbol enyhe mélyebb "
        "profiljelként kezelve; szakmai ellenőrzés javasolt."
    )
    warning = (
        "Profil melyseg kalibralva: előre allo orbitalis/szemöldökperem jel miatt "
        "enyhe mélyebb profiljel."
    )
    if warning not in analysis.warnings and len(analysis.warnings) < 8:
        analysis.warnings.append(warning)


def _append_warning(warnings: list[str], warning: str) -> None:
    if warning not in warnings and len(warnings) < 8:
        warnings.append(warning)


def _append_retake_reason(retake_reasons: list[str], reason: str) -> None:
    if reason not in retake_reasons and len(retake_reasons) < 8:
        retake_reasons.append(reason)


def _is_neutral_profile_depth(value_key: str) -> bool:
    neutral_terms = (
        "semleges",
        "nem_feltuno",
        "normal_melyseg",
        "normal_melysegu",
        "normal_depth",
        "atlagos_melyseg",
        "kiegyensulyozott",
        "nem_melyen_ulo",
        "nem_melyebben_ulo",
        "nem_kidulledo",
    )
    return any(term in value_key for term in neutral_terms)


def _profile_notes_show_forward_orbital_rim(value_key: str) -> bool:
    if _profile_key_describes_weak_or_negated_depth(value_key):
        return False
    rim_terms = (
        "orbitalis_perem",
        "szemoldokcsont",
        "szemoldokperem",
        "szemoldok_perem",
        "brow_bone",
        "brow_ridge",
    )
    forward_terms = (
        "arnyekos",
        "arnyek_alatt",
        "mogott",
        "perem_alatt",
        "reszben_takart",
        "hatrabb",
        "sullyedt",
        "sullyed",
    )
    return any(term in value_key for term in rim_terms) and any(
        term in value_key for term in forward_terms
    )


def _profile_key_describes_weak_or_negated_depth(value_key: str) -> bool:
    weak_or_negated_terms = (
        "nem_dominans",
        "nem_eros",
        "nem_egyertelmu",
        "nem_extrem",
        "nem_melyen_ulo",
        "nem_melyebben_ulo",
        "nem_melyebb",
        "kiegyensulyozott",
        "semleges",
        "nem_feltuno",
    )
    return any(term in value_key for term in weak_or_negated_terms)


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
        "primary_eye_shape": analysis.features.primary_eye_shape,
        "eye_shape_category": analysis.features.eye_shape_category,
        "almond_variant": analysis.features.almond_variant,
        "secondary_traits": analysis.features.secondary_traits,
        "eye_distance_category": analysis.features.eye_distance_category,
        "eyelid_category": analysis.features.eyelid_category,
        "eye_depth_category": analysis.features.eye_depth_category,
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
            analysis_mode,
            eye_features_json,
            recommendations_json,
            warnings_json,
            needs_new_photo,
            retake_reasons_json
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            EyePhotoAnalysisMode.AI.value,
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
    existing = _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=payload.workspace_id,
    )
    features_payload = (
        payload.human_corrected_features.model_dump(exclude_none=True)
        if payload.human_corrected_features is not None
        else {}
    )
    current_mode = _analysis_mode_from_row(existing)
    if (
        payload.review_status == EyePhotoReviewStatus.CORRECTED
        and current_mode == EyePhotoAnalysisMode.AI
    ):
        next_mode = EyePhotoAnalysisMode.AI_CORRECTED
    else:
        next_mode = current_mode
    connection.execute(
        """
        UPDATE analyses
        SET
            review_status = ?,
            human_corrected_eye_shape = ?,
            human_corrected_features_json = ?,
            reviewer_notes = ?,
            analysis_mode = ?,
            updated_at = datetime('now')
        WHERE id = ? AND workspace_id = ?
        """,
        (
            payload.review_status.value,
            payload.human_corrected_eye_shape,
            json.dumps(features_payload, ensure_ascii=False, sort_keys=True),
            payload.reviewer_notes,
            next_mode.value,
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


SECONDARY_FEATURE_CATEGORY_KEYS: tuple[str, ...] = (
    "eye_distance_category",
    "eyelid_category",
    "eye_depth_category",
)


def get_effective_analysis_feature_categories(
    connection: sqlite3.Connection,
    *,
    analysis_id: int,
    workspace_id: int,
) -> dict[str, str | None]:
    """Return effective category labels for an analysis.

    Human-corrected values win over AI-suggested ones. Uncertain / missing
    values collapse to None. The returned mapping always contains keys for
    all six categories (eye_shape + five secondaries) so callers can iterate
    a stable schema.
    """
    row = _get_analysis_row(
        connection,
        analysis_id=analysis_id,
        workspace_id=workspace_id,
    )
    return _effective_feature_categories_from_row(row)


def _effective_feature_categories_from_row(row: sqlite3.Row) -> dict[str, str | None]:
    corrected = _human_corrected_features_from_row(row)
    eye_features = _json_mapping(row["eye_features_json"])
    nested = eye_features.get("features")
    ai_features = nested if isinstance(nested, dict) else eye_features

    result: dict[str, str | None] = {}
    for key in (
        "eye_shape_category",
        "eye_distance_category",
        "eyelid_category",
        "eye_depth_category",
        "symmetry_category",
        "brow_height_category",
    ):
        corrected_value = _optional_text(getattr(corrected, key, None))
        ai_value = _optional_text(ai_features.get(key))
        chosen = corrected_value or ai_value
        if chosen is None or _feature_text_is_uncertain(chosen):
            result[key] = None
        else:
            result[key] = chosen
    return result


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
        human_corrected_features=_human_corrected_features_from_row(row),
        review_status=EyePhotoReviewStatus(str(row["review_status"])),
        reviewer_notes=_optional_text(row["reviewer_notes"]),
        analysis_mode=_analysis_mode_from_row(row),
        styling_readiness=readiness,
    )


def _human_corrected_features_from_row(row: sqlite3.Row) -> HumanCorrectedFeatures:
    raw = _optional_text(row["human_corrected_features_json"]) if _row_has_column(
        row, "human_corrected_features_json"
    ) else None
    if not raw:
        return HumanCorrectedFeatures()
    mapping = _json_mapping(raw)
    return HumanCorrectedFeatures(
        eye_shape_category=_optional_text(mapping.get("eye_shape_category")),
        eye_distance_category=_optional_text(mapping.get("eye_distance_category")),
        eyelid_category=_optional_text(mapping.get("eyelid_category")),
        eye_depth_category=_optional_text(mapping.get("eye_depth_category")),
        symmetry_category=_optional_text(mapping.get("symmetry_category")),
        brow_height_category=_optional_text(mapping.get("brow_height_category")),
    )


def _row_has_column(row: sqlite3.Row, name: str) -> bool:
    try:
        row[name]
    except (IndexError, KeyError):
        return False
    return True


def _analysis_mode_from_row(row: sqlite3.Row) -> EyePhotoAnalysisMode:
    if not _row_has_column(row, "analysis_mode"):
        return EyePhotoAnalysisMode.AI
    raw = _optional_text(row["analysis_mode"])
    if raw is None:
        return EyePhotoAnalysisMode.AI
    try:
        return EyePhotoAnalysisMode(raw)
    except ValueError:
        return EyePhotoAnalysisMode.AI


def _analysis_detail_from_row(row: sqlite3.Row) -> EyePhotoAnalysisDetailResponse:
    eye_features = _json_mapping(row["eye_features_json"])
    suggested_eye_shape = _suggested_eye_shape_from_row(row) or "nincs adat"
    warnings = _calibrated_detail_warnings(
        _json_string_list(row["warnings_json"]),
        suggested_eye_shape,
    )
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
        or "Nincs mentett fotó minőségi adat ehhez a regi elemzeshez.",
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
        human_corrected_features=_human_corrected_features_from_row(row),
        review_status=EyePhotoReviewStatus(str(row["review_status"])),
        reviewer_notes=_optional_text(row["reviewer_notes"]),
        analysis_mode=_analysis_mode_from_row(row),
        features=_feature_set_from_mapping(eye_features, suggested_eye_shape),
        warnings=warnings,
        styling_recommendation=_stored_styling_recommendation_from_row(row),
    )


def _stored_styling_recommendation_from_row(
    row: sqlite3.Row,
) -> StylingRecommendationResponse | None:
    payload = _json_mapping(row["recommendations_json"])
    if not payload:
        return None
    try:
        return StylingRecommendationResponse.model_validate(payload)
    except ValueError:
        return None


def _calibrated_detail_warnings(
    warnings: list[str],
    suggested_eye_shape: str,
) -> list[str]:
    if _eye_shape_text_is_downturned(suggested_eye_shape):
        return warnings

    corrected_warnings: list[str] = []
    replaced_strong_downturn_warning = False
    for warning in warnings:
        if (
            "Szemforma cimke kalibralva" in warning
            and "erős lefelé ívelő" in warning
        ):
            replaced_strong_downturn_warning = True
            continue
        corrected_warnings.append(warning)

    replacement = (
        "Szemforma cimke kalibralva: enyhe lefelé záródás másodlagos jegyként kezelve."
    )
    if replaced_strong_downturn_warning and replacement not in corrected_warnings:
        corrected_warnings.append(replacement)
    return corrected_warnings


def _styling_readiness_from_row(row: sqlite3.Row) -> EyePhotoAnalysisStylingReadiness:
    review_status = EyePhotoReviewStatus(str(row["review_status"]))
    analysis_mode = _analysis_mode_from_row(row)
    confidence = _optional_float(row["confidence"])
    warnings = _json_string_list(row["warnings_json"])
    needs_new_photo = bool(row["needs_new_photo"])
    suggested_eye_shape = _suggested_eye_shape_from_row(row)
    corrected_eye_shape = _optional_text(row["human_corrected_eye_shape"])
    if _feature_text_is_uncertain(suggested_eye_shape):
        suggested_eye_shape = None
    if _feature_text_is_uncertain(corrected_eye_shape):
        corrected_eye_shape = None

    can_start_styling = False
    decision_basis = "pending_review"
    effective_eye_shape: str | None = None
    requires_caution = False
    block_reason: str | None = "Analysis is waiting for professional review."

    if analysis_mode == EyePhotoAnalysisMode.MANUAL:
        effective_eye_shape = corrected_eye_shape or suggested_eye_shape
        if effective_eye_shape is None:
            decision_basis = "missing_eye_shape"
            block_reason = "Manual analysis is missing an eye shape selection."
        else:
            can_start_styling = True
            decision_basis = "manual"
            block_reason = None
    elif needs_new_photo:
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
    outer_corner_direction = (
        _optional_text(features.get("outer_corner_direction")) or "nincs adat"
    )
    secondary_traits = _secondary_traits_without_contradicted_downturn(
        _string_list_from_value(
            features.get("secondary_traits")
            if "secondary_traits" in features
            else eye_features.get("secondary_traits")
        ),
        outer_corner_direction,
    )
    almond_variant_slug = _almond_variant_slug_from_sources(
        (
            _optional_text(features.get("almond_variant")),
            _optional_text(eye_features.get("almond_variant")),
            _optional_text(features.get("primary_eye_shape")),
            _optional_text(features.get("ai_suggested_eye_shape")),
            _optional_text(eye_features.get("primary_eye_shape")),
            _optional_text(eye_features.get("ai_suggested_eye_shape")),
            suggested_eye_shape,
            *secondary_traits,
        )
    )
    if almond_variant_slug is None and _eye_shape_label_contains_slug(
        suggested_eye_shape,
        ALMOND_PARENT_SLUG,
    ):
        almond_variant_slug = "normal_almond"
    if almond_variant_slug is not None:
        _append_secondary_trait(
            secondary_traits,
            ALMOND_VARIANT_TRAITS[almond_variant_slug],
        )
    feature_set = EyePhotoFeatureSet(
        ai_suggested_eye_shape=suggested_eye_shape,
        primary_eye_shape=suggested_eye_shape,
        eye_shape_category=(
            _optional_text(features.get("eye_shape_category"))
            or _optional_text(eye_features.get("eye_shape_category"))
        ),
        almond_variant=(
            ALMOND_VARIANT_LABELS[almond_variant_slug]
            if almond_variant_slug is not None
            else None
        ),
        secondary_traits=secondary_traits,
        eye_distance_category=(
            _optional_text(features.get("eye_distance_category"))
            or _optional_text(eye_features.get("eye_distance_category"))
        ),
        eyelid_category=(
            _optional_text(features.get("eyelid_category"))
            or _optional_text(eye_features.get("eyelid_category"))
        ),
        eye_depth_category=(
            _optional_text(features.get("eye_depth_category"))
            or _optional_text(eye_features.get("eye_depth_category"))
        ),
        eye_spacing=_optional_text(features.get("eye_spacing")) or "nincs adat",
        outer_corner_direction=outer_corner_direction,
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
    _normalize_feature_category_decisions_for_set(feature_set)
    return feature_set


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
        or eye_features.get("primary_eye_shape")
    )

    nested_features = eye_features.get("features")
    if isinstance(nested_features, dict):
        suggested_eye_shape = suggested_eye_shape or _optional_text(
            nested_features.get("ai_suggested_eye_shape")
            or nested_features.get("primary_eye_shape")
            or nested_features.get("eye_shape")
        )
        outer_corner_direction = _optional_text(
            nested_features.get("outer_corner_direction")
        )
        secondary_traits = _string_list_from_value(
            nested_features.get("secondary_traits")
        )
        eyelid_state = _optional_text(nested_features.get("eyelid_state"))
        orbital_depth = _optional_text(nested_features.get("orbital_depth"))
        profile_depth_notes = _optional_text(
            nested_features.get("profile_depth_notes")
        )
        brow_position = _optional_text(nested_features.get("brow_position"))
        asymmetry_notes = _optional_text(nested_features.get("asymmetry_notes"))
    else:
        outer_corner_direction = _optional_text(eye_features.get("outer_corner_direction"))
        secondary_traits = _string_list_from_value(
            eye_features.get("secondary_traits")
        )
        eyelid_state = _optional_text(eye_features.get("eyelid_state"))
        orbital_depth = _optional_text(eye_features.get("orbital_depth"))
        profile_depth_notes = _optional_text(eye_features.get("profile_depth_notes"))
        brow_position = _optional_text(eye_features.get("brow_position"))
        asymmetry_notes = _optional_text(eye_features.get("asymmetry_notes"))
    secondary_traits = _secondary_traits_without_contradicted_downturn(
        secondary_traits,
        outer_corner_direction,
    )

    calibrated_eye_shape = _decided_eye_shape_label_from_observations(
        suggested_eye_shape,
        secondary_traits,
        outer_corner_direction=outer_corner_direction,
        eyelid_state=eyelid_state,
        orbital_depth=orbital_depth,
        profile_depth_notes=profile_depth_notes,
        brow_position=brow_position,
        asymmetry_notes=asymmetry_notes,
        needs_new_photo=bool(row["needs_new_photo"]),
    )
    fixed_label = _fixed_eye_shape_label(calibrated_eye_shape) or calibrated_eye_shape
    folded_label, _ = _fold_almond_variant_eye_shape_label(fixed_label)
    return folded_label


def _refreshed_eye_features_json(
    raw_value: Any,
    refreshed_label: str,
) -> str:
    eye_features = _json_mapping(raw_value)
    raw_features = eye_features.get("features")
    features = dict(raw_features) if isinstance(raw_features, dict) else {}
    secondary_traits = _string_list_from_value(
        features.get("secondary_traits")
        if "secondary_traits" in features
        else eye_features.get("secondary_traits")
    )
    almond_variant_slug = _almond_variant_slug_from_sources(
        (
            _optional_text(features.get("almond_variant")),
            _optional_text(eye_features.get("almond_variant")),
            _optional_text(features.get("primary_eye_shape")),
            _optional_text(features.get("ai_suggested_eye_shape")),
            _optional_text(eye_features.get("primary_eye_shape")),
            _optional_text(eye_features.get("ai_suggested_eye_shape")),
            refreshed_label,
            *secondary_traits,
        )
    )
    if almond_variant_slug is None and _eye_shape_label_contains_slug(
        refreshed_label,
        ALMOND_PARENT_SLUG,
    ):
        almond_variant_slug = "normal_almond"
    if almond_variant_slug is not None:
        _append_secondary_trait(
            secondary_traits,
            ALMOND_VARIANT_TRAITS[almond_variant_slug],
        )
    category_feature_set = _feature_set_from_mapping(
        {
            **eye_features,
            "features": {
                **features,
                "ai_suggested_eye_shape": refreshed_label,
                "primary_eye_shape": refreshed_label,
                "almond_variant": (
                    ALMOND_VARIANT_LABELS[almond_variant_slug]
                    if almond_variant_slug is not None
                    else None
                ),
                "secondary_traits": secondary_traits,
            },
        },
        refreshed_label,
    )

    eye_features["ai_suggested_eye_shape"] = refreshed_label
    eye_features["primary_eye_shape"] = refreshed_label
    eye_features["eye_shape_category"] = category_feature_set.eye_shape_category
    eye_features["almond_variant"] = (
        ALMOND_VARIANT_LABELS[almond_variant_slug]
        if almond_variant_slug is not None
        else None
    )
    eye_features["secondary_traits"] = secondary_traits
    eye_features["eye_distance_category"] = category_feature_set.eye_distance_category
    eye_features["eyelid_category"] = category_feature_set.eyelid_category
    eye_features["eye_depth_category"] = category_feature_set.eye_depth_category

    features["ai_suggested_eye_shape"] = refreshed_label
    features["primary_eye_shape"] = refreshed_label
    features["eye_shape_category"] = category_feature_set.eye_shape_category
    features["almond_variant"] = (
        ALMOND_VARIANT_LABELS[almond_variant_slug]
        if almond_variant_slug is not None
        else None
    )
    features["secondary_traits"] = secondary_traits
    features["eye_distance_category"] = category_feature_set.eye_distance_category
    features["eyelid_category"] = category_feature_set.eyelid_category
    features["eye_depth_category"] = category_feature_set.eye_depth_category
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


def _string_list_from_value(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _optional_text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)
