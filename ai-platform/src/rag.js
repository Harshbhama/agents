// ── RAG module — retrieval-augmented generation (in-memory demo) ─────
//    Uses cosine similarity over OpenAI embeddings.
//    Swap the vector store for Pinecone / pgvector in production.
import { createEmbedding } from "./models.js";
import logger from "./logger.js";

// ── Simple in-memory vector store ────────────────────────────────────
const documents = []; // { id, text, embedding, metadata }

function cosineSim(a, b) {
  let dot = 0, magA = 0, magB = 0;
  for (let i = 0; i < a.length; i++) {
    dot += a[i] * b[i];
    magA += a[i] * a[i];
    magB += b[i] * b[i];
  }
  return dot / (Math.sqrt(magA) * Math.sqrt(magB));
}

/**
 * Ingest a document chunk into the vector store.
 */
export async function ingestDocument(id, text, metadata = {}) {
  const embedding = await createEmbedding(text);
  documents.push({ id, text, embedding, metadata });
  logger.info({ msg: "rag_ingest", id, chars: text.length });
}

/**
 * Retrieve top-k most relevant chunks for a query.
 */
export async function retrieve(query, topK = 3) {
  if (documents.length === 0) return [];
  const queryEmb = await createEmbedding(query);
  const scored = documents.map((doc) => ({
    ...doc,
    score: cosineSim(queryEmb, doc.embedding),
  }));
  scored.sort((a, b) => b.score - a.score);
  const results = scored.slice(0, topK).map(({ id, text, score, metadata }) => ({
    id,
    text,
    score: Math.round(score * 1000) / 1000,
    metadata,
  }));
  logger.debug({ msg: "rag_retrieve", query, results: results.length });
  return results;
}

/**
 * Build a context-augmented system prompt from retrieved docs.
 */
export function buildRAGPrompt(retrievedDocs) {
  if (!retrievedDocs.length) return "";
  const context = retrievedDocs
    .map((d, i) => `[${i + 1}] (score ${d.score}) ${d.text}`)
    .join("\n\n");
  return `Use the following retrieved context to answer the user's question. If the context is insufficient, say so.\n\n---\n${context}\n---`;
}

export function getDocumentCount() {
  return documents.length;
}
