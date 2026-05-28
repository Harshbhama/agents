from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List
from src.services.chat_service import ChatService

router = APIRouter()
chat_service = ChatService()

class UserMessage(BaseModel):
    content: str

class ChatResponse(BaseModel):
    response: str

@router.post("/chat", response_model=ChatResponse)
async def send_message(message: UserMessage):
    try:
        response = await chat_service.handle_message(message.content)
        return ChatResponse(response=response)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/chat/history", response_model=List[ChatResponse])
async def get_chat_history():
    try:
        history = await chat_service.get_chat_history()
        return history
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))