import pytest
from src.services.chat_service import ChatService

@pytest.fixture
def chat_service():
    return ChatService()

def test_send_message(chat_service):
    response = chat_service.send_message("Hello, how are you?")
    assert response is not None
    assert "response" in response

def test_receive_message(chat_service):
    chat_service.send_message("Hello!")
    response = chat_service.receive_message()
    assert response is not None
    assert "message" in response

def test_chat_history(chat_service):
    chat_service.send_message("First message")
    chat_service.send_message("Second message")
    history = chat_service.get_chat_history()
    assert len(history) == 2
    assert history[0]["content"] == "First message"
    assert history[1]["content"] == "Second message"