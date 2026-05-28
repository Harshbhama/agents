from sqlalchemy import Column, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class Document(Base):
    __tablename__ = 'documents'

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    content = Column(Text)
    created_at = Column(Integer)  # You might want to use DateTime for actual timestamps
    updated_at = Column(Integer)  # Same as above

    def __repr__(self):
        return f"<Document(id={self.id}, title={self.title})>"