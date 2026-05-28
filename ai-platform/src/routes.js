// ── REST API routes ──────────────────────────────────────────────────
import { Router } from "express";
import { runAgent } from "./orchestrator.js";
import {
  createThread,
  getMessages,
  deleteThread,
  listThreads,
} from "./context.js";
import { ingestDocument, retrieve, getDocumentCount } from "./rag.js";
import { clearCache } from "./cache.js";
import { toolSchemas } from "./tools.js";
import logger from "./logger.js";

const router = Router();

// ─────────────────────────────────────────────────────────────────────
// Health
// ─────────────────────────────────────────────────────────────────────
router.get("/health", (_req, res) => {
  res.json({ status: "ok", timestamp: new Date().toISOString() });
});

// ─────────────────────────────────────────────────────────────────────
// Chat / Agent  (POST /api/chat)
// ─────────────────────────────────────────────────────────────────────
router.post("/api/chat", async (req, res, next) => {
  try {
    const { threadId, message, route, useRAG, useTools } = req.body;

    if (!message) {
      return res.status(400).json({ error: "message is required" });
    }

    const result = await runAgent({
      threadId,
      userMessage: message,
      route,
      useRAG: Boolean(useRAG),
      useTools: useTools !== false, // default true
    });

    res.json(result);
  } catch (err) {
    next(err);
  }
});

// ─────────────────────────────────────────────────────────────────────
// Threads  (CRUD)
// ─────────────────────────────────────────────────────────────────────
router.post("/api/threads", (_req, res) => {
  const id = createThread();
  res.status(201).json({ threadId: id });
});

router.get("/api/threads", (_req, res) => {
  res.json({ threads: listThreads() });
});

router.get("/api/threads/:id/messages", (req, res) => {
  const msgs = getMessages(req.params.id);
  res.json({ threadId: req.params.id, messages: msgs });
});

router.delete("/api/threads/:id", (req, res) => {
  deleteThread(req.params.id);
  res.json({ deleted: true });
});

// ─────────────────────────────────────────────────────────────────────
// RAG  (ingest + search)
// ─────────────────────────────────────────────────────────────────────
router.post("/api/rag/ingest", async (req, res, next) => {
  try {
    const { id, text, metadata } = req.body;
    if (!id || !text) {
      return res.status(400).json({ error: "id and text are required" });
    }
    await ingestDocument(id, text, metadata);
    res.status(201).json({ ingested: true, totalDocuments: getDocumentCount() });
  } catch (err) {
    next(err);
  }
});

router.post("/api/rag/search", async (req, res, next) => {
  try {
    const { query, topK } = req.body;
    if (!query) return res.status(400).json({ error: "query is required" });
    const results = await retrieve(query, topK);
    res.json({ results });
  } catch (err) {
    next(err);
  }
});

// ─────────────────────────────────────────────────────────────────────
// Tools — list available tools
// ─────────────────────────────────────────────────────────────────────
router.get("/api/tools", (_req, res) => {
  const tools = toolSchemas.map((t) => ({
    name: t.function.name,
    description: t.function.description,
    parameters: t.function.parameters,
  }));
  res.json({ tools });
});

// ─────────────────────────────────────────────────────────────────────
// Admin — cache management
// ─────────────────────────────────────────────────────────────────────
router.delete("/api/cache", (_req, res) => {
  clearCache();
  res.json({ cleared: true });
});

export default router;
