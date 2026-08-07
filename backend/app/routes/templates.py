from fastapi import APIRouter, HTTPException

from app.database import connect
from app.models import (
    EyeDistanceType,
    EyeShapeType,
    LashmapTemplate,
    LashmapTemplateUpdate,
    StylingType,
)
from app.templates import (
    get_lashmap_template,
    list_lashmap_templates,
    update_lashmap_template,
)


router = APIRouter(prefix="/templates", tags=["templates"])


@router.get("/lashmaps", response_model=list[LashmapTemplate])
def get_lashmap_templates(
    styling_type: StylingType | None = None,
    eye_shape_type: EyeShapeType | None = None,
    eye_distance_type: EyeDistanceType | None = None,
) -> list[LashmapTemplate]:
    connection = connect()
    try:
        return list_lashmap_templates(
            connection,
            styling_type=styling_type,
            eye_shape_type=eye_shape_type,
            eye_distance_type=eye_distance_type,
        )
    finally:
        connection.close()


@router.get("/lashmaps/{template_id}", response_model=LashmapTemplate)
def get_lashmap_template_detail(template_id: int) -> LashmapTemplate:
    connection = connect()
    try:
        return get_lashmap_template(connection, template_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.patch("/lashmaps/{template_id}", response_model=LashmapTemplate)
def patch_lashmap_template(
    template_id: int,
    payload: LashmapTemplateUpdate,
) -> LashmapTemplate:
    connection = connect()
    try:
        return update_lashmap_template(connection, template_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()
