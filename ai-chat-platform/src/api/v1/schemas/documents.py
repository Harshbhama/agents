from pydantic import BaseModel
from typing import List, Optional

class DocumentBase(BaseModel):
    title: str
    content: str

class DocumentCreate(DocumentBase):
    pass

class Document(DocumentBase):
    id: int

    class Config:
        orm_mode = True

class DocumentList(BaseModel):
    documents: List[Document]