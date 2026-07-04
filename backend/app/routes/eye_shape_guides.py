from fastapi import APIRouter, HTTPException, Query, Response, status

from app.database import connect
from app.eye_shape_guides import (
    add_eye_shape_guide_knowledge_link,
    create_eye_shape_guide,
    delete_eye_shape_guide,
    get_eye_shape_guide,
    list_eye_shape_guides,
    remove_eye_shape_guide_knowledge_link,
    update_eye_shape_guide,
)
from app.models import (
    EyeShapeGuide,
    EyeShapeGuideCreate,
    EyeShapeGuideKnowledgeLinkCreate,
    EyeShapeGuideStatus,
    EyeShapeGuideSummary,
    EyeShapeGuideUpdate,
)


router = APIRouter(prefix="/eye-shape-guides", tags=["eye-shape-guides"])


@router.get("", response_model=list[EyeShapeGuideSummary])
def get_eye_shape_guides(
    status: EyeShapeGuideStatus | None = None,
    q: str | None = Query(default=None, max_length=200),
) -> list[EyeShapeGuideSummary]:
    connection = connect()
    try:
        return list_eye_shape_guides(connection, status=status, q=q)
    finally:
        connection.close()


@router.post("", response_model=EyeShapeGuide, status_code=status.HTTP_201_CREATED)
def post_eye_shape_guide(payload: EyeShapeGuideCreate) -> EyeShapeGuide:
    connection = connect()
    try:
        try:
            return create_eye_shape_guide(connection, payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        connection.close()


@router.get("/{guide_id}", response_model=EyeShapeGuide)
def get_eye_shape_guide_detail(guide_id: int) -> EyeShapeGuide:
    connection = connect()
    try:
        try:
            return get_eye_shape_guide(connection, guide_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.patch("/{guide_id}", response_model=EyeShapeGuide)
def patch_eye_shape_guide(
    guide_id: int,
    payload: EyeShapeGuideUpdate,
) -> EyeShapeGuide:
    connection = connect()
    try:
        try:
            return update_eye_shape_guide(connection, guide_id, payload)
        except ValueError as exc:
            detail = str(exc)
            status_code = 404 if "does not exist" in detail else 422
            raise HTTPException(status_code=status_code, detail=detail) from exc
    finally:
        connection.close()


@router.delete("/{guide_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_eye_shape_guide_endpoint(guide_id: int) -> Response:
    connection = connect()
    try:
        try:
            delete_eye_shape_guide(connection, guide_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{guide_id}/knowledge-links", response_model=EyeShapeGuide)
def post_eye_shape_guide_knowledge_link(
    guide_id: int,
    payload: EyeShapeGuideKnowledgeLinkCreate,
) -> EyeShapeGuide:
    connection = connect()
    try:
        try:
            return add_eye_shape_guide_knowledge_link(
                connection,
                guide_id,
                payload.knowledge_item_id,
            )
        except ValueError as exc:
            detail = str(exc)
            status_code = 404 if "does not exist" in detail else 422
            raise HTTPException(status_code=status_code, detail=detail) from exc
    finally:
        connection.close()


@router.delete("/{guide_id}/knowledge-links/{knowledge_item_id}", response_model=EyeShapeGuide)
def delete_eye_shape_guide_knowledge_link(
    guide_id: int,
    knowledge_item_id: int,
) -> EyeShapeGuide:
    connection = connect()
    try:
        try:
            return remove_eye_shape_guide_knowledge_link(
                connection,
                guide_id,
                knowledge_item_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()
