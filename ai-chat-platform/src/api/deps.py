from fastapi import Depends
from sqlalchemy.orm import Session
from ..db.session import get_db
from ..core.guardrails.input_validator import InputValidator
from ..core.guardrails.output_validator import OutputValidator

def get_db_session() -> Session:
    db = get_db()
    try:
        yield db
    finally:
        db.close()

def get_input_validator() -> InputValidator:
    return InputValidator()

def get_output_validator() -> OutputValidator:
    return OutputValidator()