from fastapi import APIRouter

from app.database import connect
from app.models import EyeShapeType, LashmapTemplate, StylingType
from app.templates import list_lashmap_templates


router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("/lashmaps", response_model=list[LashmapTemplate])
def get_lashmap_templates(
    styling_type: StylingType | None = None,
    eye_shape_type: EyeShapeType | None = None,
) -> list[LashmapTemplate]:
    connection = connect()
    try:
        return list_lashmap_templates(
            connection,
            styling_type=styling_type,
            eye_shape_type=eye_shape_type,
        )
    finally:
        connection.close()
