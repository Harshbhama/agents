from typing import List

class PromptTemplates:
    def __init__(self):
        self.templates = {
            "greeting": "Hello! How can I assist you today?",
            "farewell": "Thank you for chatting with us. Have a great day!",
            "chat": "User: {user_input}\nAI:",
            "document_query": "Please provide the details of the document you want to query.",
            "workflow_start": "Starting the workflow: {workflow_name}. Please provide the necessary inputs.",
        }

    def get_template(self, key: str) -> str:
        return self.templates.get(key, "Template not found.")

    def get_all_templates(self) -> List[str]:
        return list(self.templates.values())