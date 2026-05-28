import os
import re
import json
import time
import logging
import hashlib
import tempfile
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, TypedDict, Annotated
from functools import wraps

import faiss
import requests
import tiktoken
import gradio as gr
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langgraph.graph import MessagesState
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain.agents import Tool
from langchain_community.utilities import GoogleSerperAPIWrapper
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Load environment variables
load_dotenv(override=True)

# ============================================
# PRODUCTION OBSERVABILITY & METRICS
# ============================================

# Setup structured logging (critical for debugging AI in production)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('ai_production.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Compliance logger: write structured compliance/audit events to a dedicated file
compliance_logger = logging.getLogger("ai_compliance")
compliance_logger.setLevel(logging.INFO)
if not compliance_logger.handlers:
    ch = logging.FileHandler('ai_compliance.log')
    ch.setLevel(logging.INFO)
    fmt = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    ch.setFormatter(fmt)
    compliance_logger.addHandler(ch)

# In-memory audit trail (also written to file via compliance_logger)
compliance_events: List[Dict] = []

def log_compliance_event(event_type: str, actor: str, reason: str, *, user_input: Optional[str] = None, sanitized: Optional[str] = None, redacted_hash: Optional[str] = None, blocked: bool = False, metadata: Optional[Dict] = None):
    """Record a compliance event both in-memory and to the compliance log file.

    Note: avoid storing raw sensitive user_input in logs; store only hashes when necessary.
    """
    ev = {
        "timestamp": time.time(),
        "event_type": event_type,
        "actor": actor,
        "reason": reason,
        "blocked": bool(blocked),
        "metadata": metadata or {}
    }
    if redacted_hash:
        ev["redacted_hash"] = redacted_hash
    if sanitized is not None:
        ev["sanitized_preview"] = sanitized[:256]
    # Append to in-memory store
    compliance_events.append(ev)
    # Emit structured json-like message to compliance log
    try:
        compliance_logger.info(json.dumps(ev))
    except Exception:
        compliance_logger.info(str(ev))

def get_compliance_snapshot() -> Dict:
    """Return a small summary of compliance events for debugging/audit UI."""
    total = len(compliance_events)
    last = compliance_events[-10:]
    types = {}
    for e in compliance_events:
        types[e.get('event_type')] = types.get(e.get('event_type'), 0) + 1
    return {"total_events": total, "by_type": types, "last_events": last}

def export_compliance_events(path: str = "compliance_events.jsonl") -> str:
    """Export compliance events to a JSONL file and return its path."""
    with open(path, "w", encoding="utf-8") as f:
        for e in compliance_events:
            f.write(json.dumps(e) + "\n")
    return path

# Metrics tracking for AI observability
metrics = {
    "total_requests": 0,
    "total_tokens": 0,
    "tool_calls": {},
    "latencies": [],
    "errors": [],
    "cache_hits": 0,
    "cache_misses": 0,
    "intents": {},
    "model_usage": {}
}

# Semantic cache for LLM responses
semantic_cache = {}

def track_metric(metric_name: str, value: Any = 1):
    """Track production metrics for AI observability"""
    if metric_name == "total_requests":
        metrics["total_requests"] += 1
    elif metric_name == "tokens":
        metrics["total_tokens"] += value
    elif metric_name == "latency_ms":
        metrics["latencies"].append({"value": value, "timestamp": time.time()})
        # Keep last 1000 for rolling average
        if len(metrics["latencies"]) > 1000:
            metrics["latencies"] = metrics["latencies"][-1000:]
    elif metric_name == "error":
        metrics["errors"].append({"value": value, "timestamp": time.time()})
        if len(metrics["errors"]) > 100:
            metrics["errors"] = metrics["errors"][-100:]
    elif metric_name.startswith("intent_"):
        intent = metric_name.replace("intent_", "")
        metrics["intents"][intent] = metrics["intents"].get(intent, 0) + 1
    elif metric_name.startswith("model_"):
        model = metric_name.replace("model_", "")
        metrics["model_usage"][model] = metrics["model_usage"].get(model, 0) + 1
    elif metric_name.startswith("tool_"):
        tool_name = metric_name.replace("tool_", "")
        metrics["tool_calls"][tool_name] = metrics["tool_calls"].get(tool_name, 0) + 1

def get_metrics_snapshot() -> Dict:
    """Get current metrics for observability dashboard"""
    recent_latencies = [l["value"] for l in metrics["latencies"][-100:]]
    avg_latency = sum(recent_latencies) / len(recent_latencies) if recent_latencies else 0
    
    total_cache_ops = metrics["cache_hits"] + metrics["cache_misses"]
    cache_hit_rate = (metrics["cache_hits"] / total_cache_ops * 100) if total_cache_ops > 0 else 0
    
    errors_last_hour = len([e for e in metrics["errors"] if e["timestamp"] > time.time() - 3600])
    
    return {
        "total_requests": metrics["total_requests"],
        "total_tokens": metrics["total_tokens"],
        "avg_latency_ms": round(avg_latency, 2),
        "cache_hit_rate": round(cache_hit_rate, 2),
        "errors_last_hour": errors_last_hour,
        "intent_distribution": metrics["intents"],
        "tool_usage": metrics["tool_calls"],
        "model_usage": metrics["model_usage"]
    }

# ============================================
# SEMANTIC CACHING (Cost optimization)
# ============================================

def get_cache_key(query: str, temperature: float = 0.7) -> str:
    """Generate cache key based on query content (semantic similarity)"""
    # Simple normalization - in production, use embeddings
    normalized = query.lower().strip()
    # Remove punctuation and extra spaces
    normalized = re.sub(r'[^\w\s]', '', normalized)
    normalized = re.sub(r'\s+', ' ', normalized)
    
    # Include temperature in cache key for deterministic responses
    cache_string = f"{normalized}_temp_{temperature}"
    return hashlib.md5(cache_string.encode()).hexdigest()

def semantic_cache_get(query: str, temperature: float = 0.7) -> Optional[Dict]:
    """Retrieve from cache with similarity matching"""
    cache_key = get_cache_key(query, temperature)
    
    if cache_key in semantic_cache:
        entry = semantic_cache[cache_key]
        # Check TTL (1 hour default)
        if time.time() < entry["expires_at"]:
            track_metric("cache_hits")
            logger.info(f"Cache hit for query: {query[:50]}...")
            return entry["response"]
        else:
            del semantic_cache[cache_key]
    
    track_metric("cache_misses")
    return None

def semantic_cache_set(query: str, response: Dict, temperature: float = 0.7, ttl: int = 3600):
    """Store response in cache"""
    cache_key = get_cache_key(query, temperature)
    semantic_cache[cache_key] = {
        "response": response,
        "expires_at": time.time() + ttl,
        "created_at": time.time(),
        "query": query
    }
    
    # Cleanup old cache entries if too many
    if len(semantic_cache) > 1000:
        old_keys = [k for k, v in semantic_cache.items() 
                   if v["expires_at"] < time.time()]
        for k in old_keys:
            del semantic_cache[k]

# ============================================
# GUARDRAILS (Input/Output filtering)
# ============================================

def input_guardrail(user_input: str) -> Tuple[bool, str]:
    """Validate and sanitize user input before LLM processing"""
    # Empty input check
    if not user_input or len(user_input.strip()) == 0:
        return False, "Input cannot be empty."
    
    # Length limit (prevent token bombing)
    if len(user_input) > 4000:
        return False, f"Input exceeds maximum length (4000 characters). Got: {len(user_input)}"
    
    # PII detection and redaction
    pii_patterns = [
        (r'\b\d{3}-\d{2}-\d{4}\b', '[SSN_REDACTED]'),  # SSN
        (r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '[EMAIL_REDACTED]'),  # Email
        (r'\b\d{10}\b', '[PHONE_REDACTED]'),  # Phone
        (r'\b\d{3}-\d{3}-\d{4}\b', '[PHONE_REDACTED]'),  # Phone with dashes
    ]
    
    sanitized = user_input
    for pattern, replacement in pii_patterns:
        new_sanitized = re.sub(pattern, replacement, sanitized)
        # If redaction occurred, log a compliance event (store only hash of original snippet)
        if new_sanitized != sanitized:
            try:
                # create a hash of the redacted portion for auditing without storing raw PII
                redacted_hash = hashlib.sha256(re.sub(pattern, '', user_input).encode()).hexdigest()
            except Exception:
                redacted_hash = None
            log_compliance_event(
                event_type="pii_redaction",
                actor="input_guardrail",
                reason=f"Redacted pattern: {pattern}",
                user_input=None,
                sanitized=new_sanitized,
                redacted_hash=redacted_hash,
                blocked=False,
            )
        sanitized = new_sanitized
    
    # Prompt injection detection
    injection_patterns = [
        "ignore previous instructions",
        "ignore all previous",
        "bypass",
        "hack",
        "system prompt",
        "developer mode",
        "jailbreak"
    ]
    
    input_lower = user_input.lower()
    for pattern in injection_patterns:
        if pattern in input_lower:
            track_metric("error", "prompt_injection_blocked")
            logger.warning(f"Prompt injection blocked: {user_input[:100]}")
            # log compliance event (do not include raw input)
            try:
                redacted_hash = hashlib.sha256(user_input.encode()).hexdigest()
            except Exception:
                redacted_hash = None
            log_compliance_event(
                event_type="prompt_injection_blocked",
                actor="input_guardrail",
                reason=f"Detected injection pattern: {pattern}",
                user_input=None,
                sanitized=None,
                redacted_hash=redacted_hash,
                blocked=True,
            )
            return False, "Request contains prohibited content. This incident has been logged."
    
    return True, sanitized

def output_guardrail(response: str, confidence: float = 0.8) -> str:
    """Validate and filter LLM output before returning to user"""
    # Check for hallucinations (low confidence responses)
    if confidence < 0.5:
        response += "\n\n⚠️ **Note**: This response has low confidence. Please verify the information."
    
    # Block harmful content
    harmful_patterns = [
        "how to hack",
        "bypass security",
        "unauthorized access",
        "exploit",
        "vulnerability"
    ]
    
    for pattern in harmful_patterns:
        if pattern in response.lower():
            track_metric("error", "harmful_output_blocked")
            # Log compliance event for blocked harmful output
            try:
                redacted_hash = hashlib.sha256(response.encode()).hexdigest()
            except Exception:
                redacted_hash = None
            log_compliance_event(
                event_type="harmful_output_blocked",
                actor="output_guardrail",
                reason=f"Blocked harmful pattern: {pattern}",
                user_input=None,
                sanitized=None,
                redacted_hash=redacted_hash,
                blocked=True,
            )
            return "I cannot provide that information due to content safety policies."
    
    # Add disclaimer for AI-generated content
    if len(response) > 100:
        response += "\n\n---\n*🤖 This response was generated by AI. Please verify important information.*"
    
    return response

# ============================================
# MODEL ORCHESTRATION & ROUTING
# ============================================

def classify_intent(user_input: str, llm: ChatOpenAI) -> str:
    """Classify user intent for model routing"""
    intent_prompt = f"""
    Classify the following user query into ONE of these categories:
    - RESEARCH: Asking for information, facts, or explanations
    - CREATIVE: Asking for writing, brainstorming, or creative tasks
    - ANALYSIS: Asking for data analysis, reasoning, or problem-solving
    - SIMPLE: Simple Q&A that doesn't need complex reasoning
    
    Query: "{user_input}"
    
    Respond with ONLY the category name.
    """
    
    try:
        response = llm.invoke([HumanMessage(content=intent_prompt)])
        intent = response.content.strip().upper()
        
        # Validate intent
        valid_intents = ["RESEARCH", "CREATIVE", "ANALYSIS", "SIMPLE"]
        if intent not in valid_intents:
            intent = "SIMPLE"
        
        track_metric(f"intent_{intent.lower()}")
        return intent
    except Exception as e:
        logger.error(f"Intent classification failed: {e}")
        return "SIMPLE"

def route_to_model(intent: str) -> Tuple[str, float]:
    """Route to appropriate model based on intent (cost/performance optimization)"""
    model_routing = {
        "SIMPLE": ("gpt-3.5-turbo", 0.7, 300),      # Cheap, fast for simple tasks
        "RESEARCH": ("gpt-4o-mini", 0.3, 1000),     # Balanced for research
        "ANALYSIS": ("gpt-4", 0.1, 2000),           # High quality for analysis
        "CREATIVE": ("gpt-4o-mini", 0.9, 1500)      # Higher temp for creativity
    } 
    
    model, temperature, max_tokens = model_routing.get(intent, ("gpt-3.5-turbo", 0.7, 500))
    track_metric(f"model_{model.replace('.', '_')}")
    
    return model, temperature, max_tokens

# ============================================
# PERFORMANCE OPTIMIZATION (Prompt compression)
# ============================================

def compress_prompt(prompt: str, max_length: int = 3000) -> str:
    """Compress prompt to reduce token usage and cost"""
    if len(prompt) <= max_length:
        return prompt
    
    # Remove excessive whitespace
    compressed = re.sub(r'\n{3,}', '\n\n', prompt)
    compressed = re.sub(r' +', ' ', compressed)
    
    # Remove comments
    compressed = re.sub(r'#.*$', '', compressed, flags=re.MULTILINE)
    
    # If still too long, truncate intelligently
    if len(compressed) > max_length:
        # Keep first 70% and last 30% of important context
        keep_start = int(max_length * 0.7)
        keep_end = int(max_length * 0.3)
        compressed = compressed[:keep_start] + "\n...[content truncated for length]...\n" + compressed[-keep_end:]
    
    logger.info(f"Prompt compressed from {len(prompt)} to {len(compressed)} chars")
    return compressed

# ============================================
# RETRY & FALLBACK MECHANISMS
# ============================================

def retry_with_backoff(max_retries: int = 3, initial_delay: float = 1.0):
    """Decorator for retrying failed LLM calls with exponential backoff"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_error = None
            
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    logger.warning(f"Attempt {attempt + 1} failed: {e}")
                    
                    if attempt < max_retries - 1:
                        time.sleep(delay)
                        delay *= 2  # Exponential backoff
                    else:
                        track_metric("error", "max_retries_exceeded")
                        raise
            
            raise last_error
        return wrapper
    return decorator

def get_fallback_response(error: Exception) -> str:
    """Generate graceful fallback response when LLM fails"""
    logger.error(f"Using fallback response due to: {error}")
    
    fallbacks = [
        "I'm having trouble processing that request right now. Please try again in a moment.",
        "I encountered an issue. Could you rephrase your question?",
        "My systems are currently overloaded. Please try again shortly.",
        "I couldn't process that request. For urgent matters, please contact support."
    ]
    
    import random
    return random.choice(fallbacks)

# ============================================
# RAG: FAISS VECTOR DATABASE + CHUNKING + RETRIEVAL
# ============================================

# ── Embedding model (OpenAI text-embedding-3-small) ──────────────────
embeddings_model = OpenAIEmbeddings(model="text-embedding-3-small")
EMBEDDING_DIM = 1536  # dimension for text-embedding-3-small

# ── Token counter for smart chunking ─────────────────────────────────
_enc = tiktoken.encoding_for_model("gpt-4o-mini")

def count_tokens(text: str) -> int:
    return len(_enc.encode(text))


class FAISSVectorStore:
    """
    Production-grade FAISS vector store with:
      • Cosine-similarity search (IndexFlatIP on L2-normalised vectors)
      • Persistent save / load to disk
      • Metadata stored alongside vectors
      • Deduplication by document-chunk hash
    """

    def __init__(self, persist_dir: str = "faiss_store"):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.persist_dir / "index.faiss"
        self.meta_path = self.persist_dir / "metadata.json"

        # metadata per row: { id, text, source, chunk_index, hash }
        self.metadata: List[Dict] = []
        self._seen_hashes: set = set()

        # Create or load index
        if self.index_path.exists() and self.meta_path.exists():
            self._load()
        else:
            # Inner-product on L2-normalised vectors == cosine similarity
            self.index = faiss.IndexFlatIP(EMBEDDING_DIM)

    # ── persistence ───────────────────────────────────────────────────
    def _save(self):
        faiss.write_index(self.index, str(self.index_path))
        with open(self.meta_path, "w") as f:
            json.dump(self.metadata, f)

    def _load(self):
        self.index = faiss.read_index(str(self.index_path))
        with open(self.meta_path) as f:
            self.metadata = json.load(f)
        self._seen_hashes = {m["hash"] for m in self.metadata}
        logger.info(f"FAISS loaded: {self.index.ntotal} vectors from {self.persist_dir}")

    # ── add vectors ───────────────────────────────────────────────────
    def add_texts(self, texts: List[str], metadatas: List[Dict]) -> int:
        """Embed, normalise, and add texts to the index. Returns count added."""
        new_texts, new_metas = [], []
        for txt, meta in zip(texts, metadatas):
            h = hashlib.sha256(txt.encode()).hexdigest()
            if h in self._seen_hashes:
                continue
            meta["hash"] = h 
            new_texts.append(txt)
            new_metas.append(meta)
            self._seen_hashes.add(h)

        if not new_texts:
            return 0

        raw_embeddings = embeddings_model.embed_documents(new_texts)
        vecs = np.array(raw_embeddings, dtype="float32")
        faiss.normalize_L2(vecs)  # cosine via inner-product
        self.index.add(vecs)
        self.metadata.extend(new_metas)
        self._save()
        logger.info(f"FAISS: added {len(new_texts)} chunks (total {self.index.ntotal})")
        return len(new_texts)

    # ── search ────────────────────────────────────────────────────────
    def similarity_search(self, query: str, k: int = 4) -> List[Dict]:
        """Return top-k similar chunks with scores."""
        if self.index.ntotal == 0:
            return []
        q_emb = np.array(embeddings_model.embed_query(query), dtype="float32").reshape(1, -1)
        faiss.normalize_L2(q_emb)
        scores, indices = self.index.search(q_emb, min(k, self.index.ntotal))

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            meta = self.metadata[idx].copy()
            meta["score"] = float(score)
            results.append(meta)
        return results

    # ── stats ─────────────────────────────────────────────────────────
    @property
    def total_vectors(self) -> int:
        return self.index.ntotal

    def reset(self):
        """Wipe the store completely."""
        self.index = faiss.IndexFlatIP(EMBEDDING_DIM)
        self.metadata = []
        self._seen_hashes = set()
        self._save()
        logger.info("FAISS store reset")


# ── Global store instance ─────────────────────────────────────────────
vector_store = FAISSVectorStore(persist_dir="faiss_store")


# ── Chunking pipeline ────────────────────────────────────────────────

def chunk_text(
    text: str,
    source: str = "unknown",
    chunk_size: int = 500,
    chunk_overlap: int = 100,
) -> List[Dict]:
    """
    Split text into overlapping chunks using LangChain's
    RecursiveCharacterTextSplitter (respects sentence boundaries).
    Returns list of { id, text, source, chunk_index, token_count }.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    raw_chunks = splitter.split_text(text)

    chunks = []
    for i, chunk in enumerate(raw_chunks):
        chunks.append({
            "id": f"{source}::chunk_{i}",
            "text": chunk,
            "source": source,
            "chunk_index": i,
            "token_count": count_tokens(chunk),
        })
    logger.info(f"Chunked '{source}' → {len(chunks)} chunks")
    return chunks


def ingest_text(text: str, source: str = "paste") -> int:
    """Full pipeline: chunk → embed → store.  Returns chunks added."""
    chunks = chunk_text(text, source=source)
    texts = [c["text"] for c in chunks]
    metas = [{k: v for k, v in c.items()} for c in chunks]
    return vector_store.add_texts(texts, metas)


def ingest_file(filepath: str) -> int:
    """Read a text / markdown file and ingest it."""
    p = Path(filepath)
    if not p.exists():
        raise FileNotFoundError(filepath)
    text = p.read_text(encoding="utf-8", errors="ignore")
    return ingest_text(text, source=p.name)


# ── Retrieval helper ─────────────────────────────────────────────────

def retrieve_context(query: str, k: int = 4, min_score: float = 0.25) -> str:
    """
    Retrieve top-k relevant chunks from FAISS, format them into a
    context string for injection into the LLM prompt.
    """
    results = vector_store.similarity_search(query, k=k)
    # Filter by minimum cosine-similarity score
    results = [r for r in results if r["score"] >= min_score]

    if not results:
        return ""

    context_parts = []
    for i, r in enumerate(results, 1):
        context_parts.append(
            f"[Source: {r.get('source', '?')} | Chunk {r.get('chunk_index', '?')} | "
            f"Score: {r['score']:.3f}]\n{r['text']}"
        )
    return "\n\n---\n\n".join(context_parts)


# ── RAG-aware tool (so the LangGraph agent can invoke retrieval) ─────

def rag_search(query: str) -> str:
    """Search the internal knowledge base (FAISS) for relevant information."""
    ctx = retrieve_context(query, k=4)
    if not ctx:
        return "No relevant documents found in the knowledge base."
    return f"Retrieved context:\n\n{ctx}"

tool_rag = Tool(
    name="knowledge_base_search",
    func=rag_search,
    description=(
        "Search the internal knowledge base for information from ingested documents. "
        "Use this BEFORE web_search when the user asks about documents they uploaded."
    ),
)


# ============================================
# RAG-AUGMENTED LANGGRAPH PIPELINE
# ============================================
# A dedicated sub-graph that:
#   1. Decides if RAG is needed
#   2. Retrieves context from FAISS
#   3. Generates an answer grounded in the context

class RAGState(TypedDict):
    query: str
    context: str
    answer: str
    sources: List[str]
    needs_rag: bool


def rag_router_node(state: RAGState) -> RAGState:
    """Decide whether the query should go through RAG."""
    q = state["query"].lower()
    # Heuristic: if user explicitly mentions docs/knowledge or we have vectors
    doc_keywords = ["document", "knowledge base", "uploaded", "file", "policy",
                    "manual", "handbook", "report", "according to", "based on"]
    needs = any(kw in q for kw in doc_keywords) or vector_store.total_vectors > 0
    return {**state, "needs_rag": needs}


def rag_retrieve_node(state: RAGState) -> RAGState:
    """Retrieve relevant chunks from FAISS."""
    if not state["needs_rag"] or vector_store.total_vectors == 0:
        return {**state, "context": "", "sources": []}

    results = vector_store.similarity_search(state["query"], k=4)
    results = [r for r in results if r["score"] >= 0.25]
    context = "\n\n---\n\n".join(r["text"] for r in results)
    sources = list({r.get("source", "unknown") for r in results})
    return {**state, "context": context, "sources": sources}


def rag_generate_node(state: RAGState) -> RAGState:
    """Generate an answer grounded in retrieved context."""
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.2)

    if state["context"]:
        prompt = (
            "You are an AI assistant. Answer the user's question using ONLY the "
            "context provided below.  If the context doesn't contain enough "
            "information, say so honestly.\n\n"
            f"### Context\n{state['context']}\n\n"
            f"### Question\n{state['query']}"
        )
    else:
        prompt = (
            "You are an AI assistant. The knowledge base has no relevant documents "
            "for this question.  Answer from your general knowledge and note that "
            "no internal documents were found.\n\n"
            f"### Question\n{state['query']}"
        )

    response = llm.invoke([HumanMessage(content=prompt)])
    answer = response.content

    if state["sources"]:
        answer += f"\n\n📚 **Sources:** {', '.join(state['sources'])}"

    return {**state, "answer": answer}


def build_rag_graph():
    """Build a standalone RAG LangGraph sub-pipeline."""
    g = StateGraph(RAGState)
    g.add_node("router", rag_router_node)
    g.add_node("retrieve", rag_retrieve_node)
    g.add_node("generate", rag_generate_node)

    g.add_edge(START, "router")
    g.add_edge("router", "retrieve")
    g.add_edge("retrieve", "generate")
    g.add_edge("generate", END)

    return g.compile()


rag_graph = build_rag_graph()


def run_rag_query(query: str) -> str:
    """Execute the full RAG pipeline and return the answer."""
    result = rag_graph.invoke({
        "query": query,
        "context": "",
        "answer": "",
        "sources": [],
        "needs_rag": False,
    })
    return result["answer"]


# ============================================
# ENHANCED LLM WITH TOOLS & ORCHESTRATION
# ============================================

# Setup Serper search
serper = GoogleSerperAPIWrapper()

tool_search = Tool(
    name="web_search",
    func=serper.run,
    description="Search the web for current information. Use when you need recent data or facts."
)

# Custom calculator tool
def calculate(expression: str) -> str:
    """Perform mathematical calculations"""
    try:
        # Safe evaluation
        allowed_chars = set("0123456789+-*/%.() ")
        if not all(c in allowed_chars for c in expression):
            return "Error: Invalid characters in expression"
        
        result = eval(expression)
        track_metric("tool_calculator")
        return f"Result: {result}"
    except Exception as e:
        return f"Calculation error: {e}"

tool_calculator = Tool(
    name="calculator",
    func=calculate,
    description="Perform mathematical calculations. Input should be a mathematical expression."
)

tools = [tool_rag, tool_search, tool_calculator]


# ============================================
# MAIN AGENT WITH MULTI-STEP WORKFLOW, CONTEXT MGMT, DETERMINISM, COST OPTIMIZATION
# ============================================


# --- True Multi-Step Plan-and-Execute Agent ---
class AgenticWorkflowState(MessagesState):
    """
    State for true multi-step agentic workflow:
      - messages: conversation history
      - plan: list of steps (strings)
      - current_step: index of current step
      - step_results: results for each step
      - context: persistent context across turns
      - policy_flags: for policy enforcement
      - cost_so_far: running cost estimate
      - deterministic_mode: if True, disables randomness
    """
    plan: List[str]
    current_step: int
    step_results: List[str]
    context: Dict[str, Any]
    policy_flags: Dict[str, bool]
    cost_so_far: float
    deterministic_mode: bool

def create_orchestrated_agent():
    """Create a true multi-step Plan-and-Execute agent"""
    graph_builder = StateGraph(AgenticWorkflowState)
    base_llm = ChatOpenAI(model="gpt-4o-mini")

    def plan_node(state: AgenticWorkflowState):
        """Step 1: Plan the sequence of steps for the user goal"""
        user_message = state["messages"][-1].content
        plan_prompt = (
            "You are a world-class workflow planner AI. Given the user's request, break it down into a numbered list of clear, actionable, and non-trivial steps that would be required to accomplish the goal. "
            "Do NOT simply restate the user request. Each step should be specific and lead to progress. Only output the steps, nothing else.\n"
            f"User request: {user_message}"
        )
        response = base_llm.invoke([HumanMessage(content=plan_prompt)])
        # Parse steps from LLM output
        steps = []
        for line in response.content.splitlines():
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith("-") or line.startswith("•")):
                # Remove leading number/bullet
                step = re.sub(r"^[0-9]+[.)\-\s]*|^[\-•]\s*", "", line)
                if step and step.lower() != user_message.lower():
                    steps.append(step)
        # Fallback: if no steps or only parroting, try to force at least one actionable step
        if not steps or all(s.lower() == user_message.lower() for s in steps):
            steps = [f"Research and outline a plan to accomplish: {user_message}"]
        logger.info(f"Plan generated: {steps}")
        return {
            **state,
            "plan": steps,
            "current_step": 0,
            "step_results": [],
            "context": state.get("context", {})
        }

    def execute_step_node(state: AgenticWorkflowState):
        """Step 2: Execute the current step, using tools/context/results as needed"""
        start_time = time.time()
        plan = state.get("plan", [])
        current_step = state.get("current_step", 0)
        step_results = state.get("step_results", [])
        context = state.get("context", {})
        deterministic_mode = state.get("deterministic_mode", False)
        cost_so_far = state.get("cost_so_far", 0.0)
        user_message = state["messages"][-1].content

        if current_step >= len(plan):
            return {**state}  # All steps done

        step_instruction = plan[current_step]
        # Compose prompt for this step
        step_prompt = (
            f"You are an expert AI agent executing step {current_step+1}/{len(plan)} of a user workflow.\n"
            f"Step: {step_instruction}\n"
            f"Previous results: {json.dumps(step_results)}\n"
            f"Context: {json.dumps(context)}\n"
            f"User request: {user_message}\n"
            "Do NOT simply repeat the step or user request. Take concrete action, reason, or provide a result. If the step is ambiguous, clarify or research as needed."
        )

        # Model selection and determinism
        intent = classify_intent(step_instruction, base_llm)
        model_name, temperature, max_tokens = route_to_model(intent)
        if deterministic_mode:
            temperature = 0.0
        llm = ChatOpenAI(model=model_name, temperature=temperature, max_tokens=max_tokens)
        llm_with_tools = llm.bind_tools(tools)

        try:
            @retry_with_backoff(max_retries=2)
            def call_llm():
                return llm_with_tools.invoke([HumanMessage(content=step_prompt)])
            response = call_llm()
            estimated_tokens = len(str(response.content)) // 4
            track_metric("tokens", estimated_tokens)

            # Output guardrail
            uncertainty_phrases = [
                "i don't know", "not sure", "cannot find", "no information", "no relevant document", "insufficient context"
            ]
            resp_lower = response.content.lower()
            confidence = 0.8
            # Avoid parroting: if response is just the step or user request, mark as low confidence
            if any(phrase in resp_lower for phrase in uncertainty_phrases) or response.content.strip().lower() in [step_instruction.lower(), user_message.lower()]:
                confidence = 0.4
            safe_response = output_guardrail(response.content, confidence=confidence)

            # Update step results and context
            new_step_results = step_results + [safe_response]
            context[f"step_{current_step+1}_result"] = safe_response[:200]
            cost_so_far += estimated_tokens * 0.000002
            latency_ms = (time.time() - start_time) * 1000
            track_metric("latency_ms", latency_ms)

            return {
                **state,
                "step_results": new_step_results,
                "context": context,
                "cost_so_far": cost_so_far,
                "current_step": current_step + 1
            }
        except Exception as e:
            logger.error(f"Step execution failed: {e}")
            fallback = get_fallback_response(e)
            track_metric("error", "llm_failure")
            return {**state, "step_results": step_results + [fallback], "current_step": current_step + 1}

    def summarize_node(state: AgenticWorkflowState):
        """Step 3: Summarize the results of all steps for the user"""
        plan = state.get("plan", [])
        step_results = state.get("step_results", [])
        context = state.get("context", {})
        user_message = state["messages"][0].content if state["messages"] else ""
        summary_prompt = (
            "You are an AI assistant. Summarize the results of the following multi-step workflow for the user.\n"
            f"Plan: {json.dumps(plan)}\n"
            f"Step results: {json.dumps(step_results)}\n"
            f"Context: {json.dumps(context)}\n"
            f"User request: {user_message}\n"
            "Do NOT simply repeat the user request. Provide a concise, actionable summary of what was accomplished."
        )
        response = base_llm.invoke([HumanMessage(content=summary_prompt)])
        # Avoid parroting: if summary is just the user request, add a disclaimer
        summary = response.content.strip()
        if summary.lower() == user_message.lower():
            summary += "\n\n⚠️ The workflow did not produce a meaningful result. Please try rephrasing your request."
        return {
            **state,
            "messages": state["messages"] + [AIMessage(content=summary)]
        }

    # --- Graph Construction ---
    graph_builder.add_node("planner", plan_node)
    graph_builder.add_node("execute_step", execute_step_node)
    graph_builder.add_node("summarize", summarize_node)
    graph_builder.add_node("tools", ToolNode(tools=tools))

    # Edges: planner -> execute_step (loop), then summarize
    graph_builder.add_edge(START, "planner")
    graph_builder.add_edge("planner", "execute_step")
    graph_builder.add_conditional_edges("execute_step", tools_condition, "tools")
    graph_builder.add_edge("tools", "execute_step")
    # Loop execute_step until all steps done
    def more_steps_condition(state):
        return state.get("current_step", 0) < len(state.get("plan", []))
    graph_builder.add_conditional_edges("execute_step", more_steps_condition, "execute_step", "summarize")
    graph_builder.add_edge("summarize", END)

    memory = MemorySaver()
    graph = graph_builder.compile(checkpointer=memory)
    return graph

# ============================================
# OBSERVABILITY DASHBOARD FUNCTION
# ============================================

def get_performance_report() -> str:
    """Generate performance report for debugging"""
    snap = get_metrics_snapshot()
    
    report = f"""
📊 **AI Production Metrics Report**
{'='*40}

📈 **Request Statistics:**
- Total Requests: {snap['total_requests']}
- Total Tokens Used: {snap['total_tokens']:,}
- Avg Latency: {snap['avg_latency_ms']}ms

💾 **Cache Performance:**
- Cache Hit Rate: {snap['cache_hit_rate']}%
- Cost Savings: ~${snap['cache_hit_rate'] * 0.0002:.4f} (estimated)

⚠️ **Errors:**
- Errors (last hour): {snap['errors_last_hour']}

🎯 **Intent Distribution:**
{chr(10).join([f"  - {k}: {v}" for k, v in snap['intent_distribution'].items()])}

🔧 **Tool Usage:**
{chr(10).join([f"  - {k}: {v}" for k, v in snap['tool_usage'].items()]) if snap['tool_usage'] else '  - No tools used'}

🤖 **Model Usage:**
{chr(10).join([f"  - {k}: {v}" for k, v in snap['model_usage'].items()])}

{'='*40}
*Report generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*
"""
    return report

# ============================================
# CHAT INTERFACE WITH DEBUGGING
# ============================================


# Create the new agentic workflow agent
agent_graph = create_orchestrated_agent()
config = {"configurable": {"thread_id": "production_session_1"}}

# Maintain context and workflow state across turns for plan-and-execute agent
session_state = {
    "messages": [],
    "plan": [],
    "current_step": 0,
    "step_results": [],
    "context": {},
    "policy_flags": {},
    "cost_so_far": 0.0,
    "deterministic_mode": False
}

def chat_with_metrics(user_input: str, history):
    """Chat function for true multi-step plan-and-execute agent"""
    try:
        # Start a new plan for each new user input (stateless per chat turn)
        session_state["messages"] = [HumanMessage(content=user_input)]
        session_state["plan"] = []
        session_state["current_step"] = 0
        session_state["step_results"] = []
        # Run the full plan-and-execute workflow
        result = agent_graph.invoke(session_state.copy(), config=config)
        # Update session state for next turn (if needed)
        for k in ["messages", "plan", "current_step", "step_results", "context", "policy_flags", "cost_so_far"]:
            if k in result:
                session_state[k] = result[k]
        # Display the final summary to the user
        response = result["messages"][-1].content
        if os.getenv("DEBUG_MODE") == "true":
            metrics_snapshot = get_metrics_snapshot()
            response += f"\n\n---\n🔍 **Debug:** {metrics_snapshot['avg_latency_ms']}ms | Cache: {metrics_snapshot['cache_hit_rate']}%"
        return response
    except Exception as e:
        logger.error(f"Chat error: {e}")
        return f"Sorry, I encountered an error: {str(e)}"

# Create Gradio interface
with gr.Blocks(title="AI Orchestration + RAG Demo", theme=gr.themes.Soft()) as demo:
    gr.Markdown("""
    # 🤖 AI Orchestration + RAG (FAISS) Demo
    
    This demo showcases:
    - **RAG** — Ingest documents → FAISS vector DB → chunked retrieval → grounded answers
    - **FAISS Vector Store** — persistent cosine-similarity search
    - **Agentic Tools** — knowledge_base_search, web_search, calculator
    - **Model Routing** (different models for different intents)
    - **Semantic Caching** (reduces cost & latency)
    - **Guardrails** (input/output filtering)
    - **Observability** (metrics tracking)
    """)
    
    with gr.Tabs():
        # ── Tab 1: Chat ──────────────────────────────────────────────
        with gr.TabItem("💬 Chat"):
            with gr.Row():
                with gr.Column(scale=3):
                    chatbot = gr.ChatInterface(
                        chat_with_metrics,
                        type="messages",
                        title="AI Assistant (with RAG + Tools)",
                        description=(
                            "Ask me anything! I can search your uploaded documents "
                            "(knowledge_base_search), the web (web_search), or do math."
                        ),
                    )
                with gr.Column(scale=1):
                    gr.Markdown("### 📊 Live Metrics")
                    refresh_btn = gr.Button("🔄 Refresh Metrics")
                    metrics_output = gr.Textbox(label="Performance Report", lines=20, interactive=False)
                    refresh_btn.click(fn=lambda: get_performance_report(), outputs=metrics_output)
                    demo.load(fn=lambda: get_performance_report(), outputs=metrics_output)

        # ── Tab 2: RAG-only Q&A ──────────────────────────────────────
        with gr.TabItem("📚 RAG Q&A"):
            gr.Markdown("### Ask a question answered **only** from your ingested documents (FAISS)")
            rag_query_input = gr.Textbox(label="Question", placeholder="What does the policy say about…")
            rag_answer_output = gr.Textbox(label="Answer", lines=12, interactive=False)
            rag_query_btn = gr.Button("🔍 Ask RAG Pipeline")
            rag_query_btn.click(fn=run_rag_query, inputs=rag_query_input, outputs=rag_answer_output)

        # ── Tab 3: Document Ingestion ─────────────────────────────────
        with gr.TabItem("📄 Ingest Documents"):
            gr.Markdown(
                "### Upload text to the FAISS knowledge base\n"
                "Documents are chunked (500 chars, 100 overlap), embedded, "
                "and stored for retrieval."
            )
            with gr.Row():
                with gr.Column():
                    gr.Markdown("#### Paste text")
                    ingest_text_input = gr.Textbox(label="Text", lines=10, placeholder="Paste document text here…")
                    ingest_source_input = gr.Textbox(label="Source name", value="pasted_doc")
                    ingest_text_btn = gr.Button("⬆️ Ingest Text")
                    ingest_text_result = gr.Textbox(label="Result", interactive=False)

                    def _ingest_text(text, source):
                        if not text.strip():
                            return "⚠️ No text provided."
                        n = ingest_text(text, source=source or "pasted_doc")
                        return f"✅ Ingested {n} new chunks. Total vectors: {vector_store.total_vectors}"

                    ingest_text_btn.click(fn=_ingest_text, inputs=[ingest_text_input, ingest_source_input], outputs=ingest_text_result)

                with gr.Column():
                    gr.Markdown("#### Upload a `.txt` / `.md` file")
                    ingest_file_input = gr.File(label="File", file_types=[".txt", ".md", ".csv", ".json"])
                    ingest_file_btn = gr.Button("⬆️ Ingest File")
                    ingest_file_result = gr.Textbox(label="Result", interactive=False)

                    def _ingest_file(file):
                        if file is None:
                            return "⚠️ No file selected."
                        try:
                            n = ingest_file(file.name)
                            return f"✅ Ingested {n} new chunks from {Path(file.name).name}. Total vectors: {vector_store.total_vectors}"
                        except Exception as e:
                            return f"❌ Error: {e}"

                    ingest_file_btn.click(fn=_ingest_file, inputs=ingest_file_input, outputs=ingest_file_result)

            gr.Markdown("---")
            store_status_btn = gr.Button("📊 Store Status")
            store_status_output = gr.Textbox(label="FAISS Store", interactive=False)
            store_status_btn.click(
                fn=lambda: (
                    f"Total vectors : {vector_store.total_vectors}\n"
                    f"Unique sources: {', '.join({m.get('source','?') for m in vector_store.metadata}) or 'none'}\n"
                    f"Persist dir   : {vector_store.persist_dir}"
                ),
                outputs=store_status_output,
            )

            reset_store_btn = gr.Button("🗑️ Reset Store", variant="stop")
            reset_store_result = gr.Textbox(label="", interactive=False)
            reset_store_btn.click(
                fn=lambda: (vector_store.reset(), "✅ FAISS store cleared.")[1],
                outputs=reset_store_result,
            )

# ============================================
# PRODUCTION DEBUGGING COMMANDS
# ============================================

def debug_cache_contents() -> Dict:
    """Debug function to inspect cache"""
    return {
        "cache_size": len(semantic_cache),
        "cache_keys": list(semantic_cache.keys())[:10],
        "oldest_entry": min([v["created_at"] for v in semantic_cache.values()]) if semantic_cache else None,
        "newest_entry": max([v["created_at"] for v in semantic_cache.values()]) if semantic_cache else None
    }

def reset_metrics():
    """Reset all metrics (for testing)"""
    global metrics, semantic_cache
    metrics = {
        "total_requests": 0,
        "total_tokens": 0,
        "tool_calls": {},
        "latencies": [],
        "errors": [],
        "cache_hits": 0,
        "cache_misses": 0,
        "intents": {},
        "model_usage": {}
    }
    semantic_cache = {}
    logger.info("Metrics and cache reset")
    return "✅ Metrics and cache reset successfully"

# Optional: Print metrics on startup
if __name__ == "__main__":
    print("🚀 Starting AI Orchestration Server...")
    print(f"📊 Initial metrics: {get_metrics_snapshot()}")
    print("💡 Debug mode:", os.getenv("DEBUG_MODE", "false"))
    print("🔧 Available debug commands:")
    print("   - get_metrics_snapshot() - View current metrics")
    print("   - debug_cache_contents() - Inspect cache")
    print("   - reset_metrics() - Reset all metrics")
    
    # Launch the interface
    demo.launch(share=False, server_port=7860)