from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def create_chat_completion(payload: ChatRequest) -> ChatResponse:
    # Fail closed until a real model + verified retrieval provider is configured.
    if not (settings.model_provider and settings.model_api_key and settings.model_name):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "The SiddhaGPT answer engine is not configured yet. "
                "Connect a model provider and verified knowledge corpus to enable answers."
            ),
        )

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="The selected model provider adapter has not been implemented yet.",
    )
