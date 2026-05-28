# AI Chat Platform

This project is an AI-enabled chat application built with FastAPI, incorporating Retrieval-Augmented Generation (RAG) techniques, guardrails for input and output validation, and a scalable architecture for enterprise workflows.

## Features

- **FastAPI**: A modern web framework for building APIs with Python 3.6+ based on standard Python type hints.
- **RAG**: Combines retrieval and generation to enhance the quality of responses.
- **Guardrails**: Ensures safe and appropriate interactions with the AI model through input validation, output validation, and content filtering.
- **Scalable Architecture**: Designed to support enterprise-level applications with RESTful APIs.

## Project Structure

```
ai-chat-platform
├── src
│   ├── main.py                # Entry point of the FastAPI application
│   ├── config                 # Configuration settings
│   ├── api                    # API endpoints and dependencies
│   ├── core                   # Core functionalities including LLM, agents, RAG, and guardrails
│   ├── db                     # Database models and repositories
│   ├── services               # Business logic for chat, documents, and workflows
│   └── utils                  # Utility functions and logging
├── tests                      # Unit tests for the application
├── alembic                    # Database migration scripts
├── alembic.ini               # Alembic configuration file
├── pyproject.toml            # Project dependencies and settings
├── requirements.txt           # Python dependencies
├── Dockerfile                 # Docker image instructions
├── docker-compose.yml         # Docker configurations
├── .env.example               # Example environment variables
├── .gitignore                 # Git ignore file
└── README.md                  # Project documentation
```

## Installation

1. Clone the repository:
   ```
   git clone <repository-url>
   cd ai-chat-platform
   ```

2. Create a virtual environment:
   ```
   python -m venv venv
   source venv/bin/activate  # On Windows use `venv\Scripts\activate`
   ```

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

4. Set up environment variables:
   Copy `.env.example` to `.env` and fill in the required values.

## Running the Application

To start the FastAPI application, run:
```
uvicorn src.main:app --reload
```

Visit `http://127.0.0.1:8000/docs` for the interactive API documentation.

## Testing

To run the tests, use:
```
pytest
```

## Contributing

Contributions are welcome! Please open an issue or submit a pull request for any enhancements or bug fixes.

## License

This project is licensed under the MIT License. See the LICENSE file for details.