from typing import Any, Dict, List

class WorkflowService:
    def __init__(self):
        self.workflows = {}

    def create_workflow(self, workflow_id: str, steps: List[str]) -> Dict[str, Any]:
        if workflow_id in self.workflows:
            raise ValueError("Workflow already exists.")
        self.workflows[workflow_id] = steps
        return {"workflow_id": workflow_id, "steps": steps}

    def get_workflow(self, workflow_id: str) -> Dict[str, Any]:
        if workflow_id not in self.workflows:
            raise ValueError("Workflow not found.")
        return {"workflow_id": workflow_id, "steps": self.workflows[workflow_id]}

    def update_workflow(self, workflow_id: str, steps: List[str]) -> Dict[str, Any]:
        if workflow_id not in self.workflows:
            raise ValueError("Workflow not found.")
        self.workflows[workflow_id] = steps
        return {"workflow_id": workflow_id, "steps": steps}

    def delete_workflow(self, workflow_id: str) -> Dict[str, Any]:
        if workflow_id not in self.workflows:
            raise ValueError("Workflow not found.")
        del self.workflows[workflow_id]
        return {"message": "Workflow deleted successfully."}