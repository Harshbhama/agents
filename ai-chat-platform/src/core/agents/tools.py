from typing import Any, Dict, List

class Tool:
    def __init__(self, name: str, func: callable, description: str):
        self.name = name
        self.func = func
        self.description = description

class SearchTool(Tool):
    def __init__(self):
        super().__init__(
            name="search",
            func=self.run,
            description="Useful for when you need more information from an online search"
        )

    def run(self, query: str) -> List[Dict[str, Any]]:
        # Implement search logic here
        pass

class PushNotificationTool(Tool):
    def __init__(self, pushover_token: str, pushover_user: str):
        super().__init__(
            name="send_push_notification",
            func=self.send_push,
            description="Useful for when you want to send a push notification"
        )
        self.pushover_token = pushover_token
        self.pushover_user = pushover_user

    def send_push(self, message: str) -> None:
        # Implement push notification logic here
        pass

def create_tools(pushover_token: str, pushover_user: str) -> List[Tool]:
    return [
        SearchTool(),
        PushNotificationTool(pushover_token, pushover_user)
    ]