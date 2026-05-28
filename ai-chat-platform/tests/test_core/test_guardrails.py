import pytest
from src.core.guardrails.input_validator import InputValidator
from src.core.guardrails.output_validator import OutputValidator
from src.core.guardrails.content_filter import ContentFilter

@pytest.fixture
def input_validator():
    return InputValidator()

@pytest.fixture
def output_validator():
    return OutputValidator()

@pytest.fixture
def content_filter():
    return ContentFilter()

def test_input_validation_valid(input_validator):
    valid_input = "This is a valid input."
    assert input_validator.validate(valid_input) is True

def test_input_validation_invalid(input_validator):
    invalid_input = ""
    assert input_validator.validate(invalid_input) is False

def test_output_validation_valid(output_validator):
    valid_output = "This is a valid output."
    assert output_validator.validate(valid_output) is True

def test_output_validation_invalid(output_validator):
    invalid_output = "Inappropriate content."
    assert output_validator.validate(invalid_output) is False

def test_content_filter_allows_appropriate_content(content_filter):
    content = "This is safe content."
    assert content_filter.filter(content) == content

def test_content_filter_blocks_inappropriate_content(content_filter):
    content = "This is inappropriate content."
    assert content_filter.filter(content) == "Content filtered."