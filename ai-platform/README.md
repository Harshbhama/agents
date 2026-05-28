# AI-Enabled Platform Architecture

A production-grade Node.js / Express platform that demonstrates every layer of an enterprise AI backend — **without training any models**. It wraps pre-trained OpenAI models behind a secure REST API and adds agentic workflows, RAG, tool use, guardrails, caching, and observability.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      REST API (Express)                     │
│  /api/chat  /api/threads  /api/rag  /api/tools  /health    │
├─────────────────────────────────────────────────────────────┤
│                     Orchestrator (Agentic Loop)             │
│  Multi-step LLM ↔ tool-call loop with safety limits        │
├──────────┬──────────┬──────────┬────────────────────────────┤
│ Guardrails│  Cache   │ Context  │   RAG (Vector Store)      │
│ input/out │ LRU+hash │ per-thrd │   embed → cosine sim      │
├──────────┴──────────┴──────────┴────────────────────────────┤
│                    Model Manager                            │
│  OpenAI SDK · routing · retries · telemetry                 │
├─────────────────────────────────────────────────────────────┤
│                    Tool Registry                            │
│  web_search · push_notification · datetime · calculator     │
└─────────────────────────────────────────────────────────────┘
```

## Features Mapped to Requirements

| Requirement | Implementation |
|---|---|
| **Scalable RESTful APIs** | Express + Helmet + CORS + rate-limiter; JSON body parsing; global error handler |
| **Pre-trained AI models in production** | OpenAI SDK (`gpt-4o-mini` / `gpt-4o`); no training, only inference |
| **Agentic AI workflows** | `orchestrator.js` — LLM↔tool loop (up to 8 rounds) with parallel tool execution |
| **Debug, tune & harden** | Structured Winston logging, per-call latency/token telemetry, configurable temperature/max_tokens |
| **Model optimization** | Prompt composition, LRU response cache (deterministic), model routing (`fast`/`balanced`/`precise`), guardrails |
| **AI orchestration layer** | Context manager (sliding-window memory), tool registry with policy enforcement |
| **RAG architecture** | `rag.js` — document ingestion → OpenAI embeddings → cosine-similarity retrieval → context injection |

## Quick Start

```bash
# 1. Install
cd ai-platform
npm install

# 2. Configure — copy and fill in your keys
cp .env.example .env

# 3. Run
npm run dev          # hot-reload (Node >=18.11)
# or
npm start            # production
```

The server starts at **http://localhost:4000**.

## API Reference

### Health
```
GET /health
→ { "status": "ok", "timestamp": "..." }
```

### Chat (Agentic)
```
POST /api/chat
Body: {
  "message":  "What's the weather in Tokyo?",
  "threadId": "optional-uuid",     // omit to auto-create
  "route":    "balanced",          // fast | balanced | precise
  "useRAG":   false,               // prepend retrieved docs
  "useTools": true                 // allow tool calling
}
→ { "threadId", "reply", "toolCalls", "usage" }
```

### Threads
```
POST   /api/threads               → create new thread
GET    /api/threads               → list all thread IDs
GET    /api/threads/:id/messages  → get conversation history
DELETE /api/threads/:id           → delete thread
```

### RAG
```
POST /api/rag/ingest
Body: { "id": "doc-1", "text": "...", "metadata": {} }
→ { "ingested": true, "totalDocuments": 1 }

POST /api/rag/search
Body: { "query": "...", "topK": 3 }
→ { "results": [...] }
```

### Tools
```
GET /api/tools
→ { "tools": [ { name, description, parameters } ] }
```

### Admin
```
DELETE /api/cache   → clear the response cache
```

## Project Structure

```
ai-platform/
├── src/
│   ├── index.js          # Express server entry point
│   ├── config.js          # Env var loading & validation
│   ├── logger.js          # Winston structured logger
│   ├── routes.js          # REST API route definitions
│   ├── orchestrator.js    # Agentic LLM↔tool loop
│   ├── models.js          # OpenAI wrapper (routing, retries, cache, telemetry)
│   ├── tools.js           # Tool definitions + execution engine
│   ├── guardrails.js      # Input/output validation, PII scrubbing
│   ├── context.js         # Per-thread conversation memory
│   ├── cache.js           # LRU prompt-level response cache
│   └── rag.js             # Retrieval-Augmented Generation module
├── .env.example
├── .gitignore
├── package.json
└── README.md
```

## Example `curl` Requests

```bash
# Simple chat
curl -s http://localhost:4000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message": "What time is it?"}' | jq

# Chat with web search
curl -s http://localhost:4000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message": "What are the latest AI news today?", "route": "fast"}' | jq

# Ingest a document for RAG
curl -s http://localhost:4000/api/rag/ingest \
  -H 'Content-Type: application/json' \
  -d '{"id":"policy-1","text":"Employees must submit expenses within 30 days of purchase."}' | jq

# Ask a question using RAG
curl -s http://localhost:4000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is the expense submission deadline?","useRAG":true,"useTools":false}' | jq
```

## Design Decisions

- **No database** — context & vectors are in-memory for zero-setup. Swap `context.js` for Redis and `rag.js` for Pinecone/pgvector in production.
- **No new model training** — only prompt engineering, routing, and RAG over pre-trained models.
- **Guardrails first** — every input is validated and every output is PII-scrubbed before leaving the server.
- **Deterministic caching** — only responses from `temperature=0` calls are cached (keyed by SHA-256 of model + messages + tools).

## License

MIT
