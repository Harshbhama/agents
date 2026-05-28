from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel
from typing import List
from src.services.document_service import DocumentService

router = APIRouter()
document_service = DocumentService()

class Document(BaseModel):
    id: int
    name: str
    content: str

@router.post("/documents/", response_model=Document)
async def upload_document(file: UploadFile = File(...)):
    try:
        document = await document_service.upload_document(file)
        return document
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/documents/", response_model=List[Document])
async def get_documents():
    try:
        documents = await document_service.get_all_documents()
        return documents
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/documents/{document_id}", response_model=Document)
async def get_document(document_id: int):
    try:
        document = await document_service.get_document_by_id(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")
        return document
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))