from sqlalchemy.orm import Session
from src.db.models.conversation import Conversation
from typing import List, Optional

class ConversationRepo:
    def __init__(self, db: Session):
        self.db = db

    def create_conversation(self, user_id: int, content: str) -> Conversation:
        new_conversation = Conversation(user_id=user_id, content=content)
        self.db.add(new_conversation)
        self.db.commit()
        self.db.refresh(new_conversation)
        return new_conversation

    def get_conversation(self, conversation_id: int) -> Optional[Conversation]:
        return self.db.query(Conversation).filter(Conversation.id == conversation_id).first()

    def get_user_conversations(self, user_id: int) -> List[Conversation]:
        return self.db.query(Conversation).filter(Conversation.user_id == user_id).all()

    def delete_conversation(self, conversation_id: int) -> None:
        conversation = self.get_conversation(conversation_id)
        if conversation:
            self.db.delete(conversation)
            self.db.commit()