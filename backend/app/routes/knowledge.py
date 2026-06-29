from fastapi import APIRouter, Query

from app.database import connect
from app.knowledge import list_extracted_knowledge_items
from app.models import ExtractedKnowledgeItem, KnowledgeItemStatus, KnowledgeItemType


router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.get("/extracted-items", response_model=list[ExtractedKnowledgeItem])
def get_extracted_knowledge_items(
    status: KnowledgeItemStatus | None = None,
    item_type: KnowledgeItemType | None = None,
    source_document_id: int | None = Query(default=None, ge=1),
) -> list[ExtractedKnowledgeItem]:
    connection = connect()
    try:
        return list_extracted_knowledge_items(
            connection,
            status=status,
            item_type=item_type,
            source_document_id=source_document_id,
        )
    finally:
        connection.close()
