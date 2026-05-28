from pydantic import BaseModel, ValidationError
from typing import Any, Dict, Optional

class OutputValidator:
    def __init__(self, expected_schema: Dict[str, Any]):
        self.expected_schema = expected_schema

    def validate(self, output: Dict[str, Any]) -> Optional[str]:
        try:
            # Validate the output against the expected schema
            validated_output = OutputModel(**output)
            return None  # No errors, validation successful
        except ValidationError as e:
            return str(e)  # Return the validation error message

class OutputModel(BaseModel):
    # Define the expected output schema here
    content: str
    status: str
    # Add more fields as necessary based on the expected output structure

# Example usage:
# validator = OutputValidator(expected_schema={"content": str, "status": str})
# error_message = validator.validate({"content": "Hello, world!", "status": "success"})
# if error_message:
#     print("Validation error:", error_message)