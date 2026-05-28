from typing import Any, Dict, Callable

class Node:
    def __init__(self, name: str, process: Callable[[Dict[str, Any]], Dict[str, Any]]):
        self.name = name
        self.process = process

    def run(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        return self.process(input_data)

class ChatNode(Node):
    def __init__(self, name: str, llm: Any):
        super().__init__(name, self.chat_process)
        self.llm = llm

    def chat_process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        user_message = input_data.get("message")
        response = self.llm.generate_response(user_message)
        return {"response": response}

class DocumentNode(Node):
    def __init__(self, name: str, document_service: Any):
        super().__init__(name, self.document_process)
        self.document_service = document_service

    def document_process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        action = input_data.get("action")
        if action == "upload":
            document = input_data.get("document")
            self.document_service.upload_document(document)
            return {"status": "Document uploaded successfully"}
        elif action == "retrieve":
            document_id = input_data.get("document_id")
            document = self.document_service.retrieve_document(document_id)
            return {"document": document}
        return {"error": "Invalid action"}

class WorkflowNode(Node):
    def __init__(self, name: str, workflow_service: Any):
        super().__init__(name, self.workflow_process)
        self.workflow_service = workflow_service

    def workflow_process(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        workflow_id = input_data.get("workflow_id")
        result = self.workflow_service.execute_workflow(workflow_id)
        return {"result": result}