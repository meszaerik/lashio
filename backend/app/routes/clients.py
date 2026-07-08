from fastapi import APIRouter, HTTPException, Query, status

from app.clients import (
    create_client,
    get_client,
    list_client_photos,
    list_clients,
    update_client,
)
from app.database import connect
from app.models import Client, ClientCreate, ClientPhoto, ClientUpdate


router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=list[Client])
def get_clients(
    workspace_id: int | None = Query(default=None, ge=1),
) -> list[Client]:
    connection = connect()
    try:
        return list_clients(connection, workspace_id=workspace_id)
    finally:
        connection.close()


@router.get("/{client_id}", response_model=Client)
def get_client_detail(
    client_id: int,
    workspace_id: int | None = Query(default=None, ge=1),
) -> Client:
    connection = connect()
    try:
        try:
            return get_client(connection, client_id, workspace_id=workspace_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.get("/{client_id}/photos", response_model=list[ClientPhoto])
def get_client_photos(
    client_id: int,
    workspace_id: int = Query(ge=1),
    limit: int = Query(default=60, ge=1, le=200),
) -> list[ClientPhoto]:
    connection = connect()
    try:
        try:
            return list_client_photos(
                connection,
                workspace_id=workspace_id,
                client_id=client_id,
                limit=limit,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        connection.close()


@router.post("", response_model=Client, status_code=status.HTTP_201_CREATED)
def post_client(payload: ClientCreate) -> Client:
    connection = connect()
    try:
        try:
            return create_client(connection, payload)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        connection.close()


@router.patch("/{client_id}", response_model=Client)
def patch_client(
    client_id: int,
    payload: ClientUpdate,
    workspace_id: int | None = Query(default=None, ge=1),
) -> Client:
    connection = connect()
    try:
        try:
            return update_client(
                connection,
                client_id,
                payload,
                workspace_id=workspace_id,
            )
        except ValueError as exc:
            detail = str(exc)
            status_code = 404 if "does not exist" in detail else 422
            raise HTTPException(status_code=status_code, detail=detail) from exc
    finally:
        connection.close()
