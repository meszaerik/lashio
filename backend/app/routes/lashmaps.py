from fastapi import APIRouter, HTTPException, Query, status

from app.database import connect
from app.lashmaps import create_lashmap, get_lashmap, list_lashmaps, update_lashmap
from app.models import Lashmap, LashmapCreate, LashmapSource, LashmapUpdate, StylingType


router = APIRouter(prefix="/lashmaps", tags=["lashmaps"])


@router.get("", response_model=list[Lashmap])
def get_lashmaps(
    workspace_id: int | None = Query(default=None, ge=1),
    client_id: int | None = Query(default=None, ge=1),
    source: LashmapSource | None = Query(default=None),
    styling_type: StylingType | None = Query(default=None),
) -> list[Lashmap]:
    connection = connect()
    try:
        return list_lashmaps(
            connection,
            workspace_id=workspace_id,
            client_id=client_id,
            source=source,
            styling_type=styling_type,
        )
    finally:
        connection.close()


@router.get("/{lashmap_id}", response_model=Lashmap)
def get_lashmap_detail(lashmap_id: int) -> Lashmap:
    connection = connect()
    try:
        try:
            return get_lashmap(connection, lashmap_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.post("", response_model=Lashmap, status_code=status.HTTP_201_CREATED)
def post_lashmap(payload: LashmapCreate) -> Lashmap:
    connection = connect()
    try:
        try:
            return create_lashmap(connection, payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        connection.close()


@router.patch("/{lashmap_id}", response_model=Lashmap)
def patch_lashmap(lashmap_id: int, payload: LashmapUpdate) -> Lashmap:
    connection = connect()
    try:
        try:
            return update_lashmap(connection, lashmap_id, payload)
        except ValueError as exc:
            detail = str(exc)
            status_code = 404 if "does not exist" in detail else 422
            raise HTTPException(status_code=status_code, detail=detail) from exc
    finally:
        connection.close()
