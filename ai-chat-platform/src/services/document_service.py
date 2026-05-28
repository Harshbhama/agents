from typing import List, Dict
from fastapi import HTTPException
from sqlalchemy.orm import Session
from ..db.models.document import Document
from ..db.repositories.document_repo import DocumentRepo

class DocumentService:
    def __init__(self, db: Session):
        self.db = db
        self.document_repo = DocumentRepo(db)

    def upload_document(self, file: bytes, metadata: Dict) -> Document:
        document = self.document_repo.create_document(file=file, metadata=metadata)
        if not document:
            raise HTTPException(status_code=400, detail="Document upload failed")
        return document

    def get_document(self, document_id: str) -> Document:
        document = self.document_repo.get_document_by_id(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        return document

    def list_documents(self) -> List[Document]:
        return self.document_repo.get_all_documents()

    def delete_document(self, document_id: str) -> None:
        success = self.document_repo.delete_document(document_id)
        if not success:
            raise HTTPException(status_code=404, detail="Document not found or could not be deleted")