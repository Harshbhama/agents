from typing import Any, Dict

class ContentFilter:
    def __init__(self, prohibited_keywords: set):
        self.prohibited_keywords = prohibited_keywords

    def filter_content(self, content: str) -> Dict[str, Any]:
        """Filter out inappropriate content based on prohibited keywords."""
        for keyword in self.prohibited_keywords:
            if keyword in content:
                return {"filtered": True, "message": "Content contains inappropriate material."}
        return {"filtered": False, "message": "Content is appropriate."}

# Example usage
if __name__ == "__main__":
    filter_instance = ContentFilter(prohibited_keywords={"badword1", "badword2"})
    result = filter_instance.filter_content("This is a test message with badword1.")
    print(result)  # Output: {'filtered': True, 'message': 'Content contains inappropriate material.'}