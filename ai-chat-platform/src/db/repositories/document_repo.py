from sqlalchemy.orm import Session
from src.db.models.document import Document
from typing import List, Optional

class DocumentRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_document(self, document: Document) -> Document:
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        return document

    def get_document(self, document_id: int) -> Optional[Document]:
        return self.db.query(Document).filter(Document.id == document_id).first()

    def get_documents(self, skip: int = 0, limit: int = 100) -> List[Document]:
        return self.db.query(Document).offset(skip).limit(limit).all()

    def update_document(self, document_id: int, updated_document: Document) -> Optional[Document]:
        document = self.get_document(document_id)
        if document:
            for key, value in updated_document.dict().items():
                setattr(document, key, value)
            self.db.commit()
            self.db.refresh(document)
            return document
        return None

    def delete_document(self, document_id: int) -> Optional[Document]:
        document = self.get_document(document_id)
        if document:
            self.db.delete(document)
            self.db.commit()
            return document
        return None