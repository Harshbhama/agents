from fastapi import HTTPException
from typing import List
from pydantic import BaseModel
from src.core.llm.client import LLMClient
from src.db.repositories.conversation_repo import ConversationRepo
from src.core.guardrails.input_validator import InputValidator
from src.core.guardrails.output_validator import OutputValidator

class ChatMessage(BaseModel):
    user_id: str
    content: str

class ChatResponse(BaseModel):
    response: str

class ChatService:
    def __init__(self, llm_client: LLMClient, conversation_repo: ConversationRepo):
        self.llm_client = llm_client
        self.conversation_repo = conversation_repo
        self.input_validator = InputValidator()
        self.output_validator = OutputValidator()

    def handle_chat(self, user_id: str, message: ChatMessage) -> ChatResponse:
        if not self.input_validator.validate(message.content):
            raise HTTPException(status_code=400, detail="Invalid input")

        # Save the user message to the conversation repository
        self.conversation_repo.save_message(user_id, message.content)

        # Get a response from the LLM
        response_content = self.llm_client.get_response(message.content)

        if not self.output_validator.validate(response_content):
            raise HTTPException(status_code=500, detail="Invalid output from LLM")

        # Save the response to the conversation repository
        self.conversation_repo.save_response(user_id, response_content)

        return ChatResponse(response=response_content)