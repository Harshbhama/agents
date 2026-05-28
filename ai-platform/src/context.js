// ── Context Manager — per-session conversation memory ────────────────
//    In-memory store (swap for Redis / DB in production).
import { v4 as uuid } from "uuid";
import logger from "./logger.js";

const MAX_HISTORY = 40; // max messages per thread

/** threadId → messages[] */
const store = new Map();

export function createThread() {
  const id = uuid();
  store.set(id, []);
  logger.debug(`Thread created: ${id}`);
  return id;
}

export function getMessages(threadId) {
  return store.get(threadId) ?? [];
}

export function addMessage(threadId, message) {
  if (!store.has(threadId)) store.set(threadId, []);
  const history = store.get(threadId);
  history.push(message);
  // Sliding window: keep system message + last N
  if (history.length > MAX_HISTORY) {
    const system = history[0]?.role === "system" ? [history.shift()] : [];
    const trimmed = history.slice(-MAX_HISTORY);
    store.set(threadId, [...system, ...trimmed]);
  }
}

export function addMessages(threadId, messages) {
  for (const m of messages) addMessage(threadId, m);
}

export function deleteThread(threadId) {
  store.delete(threadId);
}

export function listThreads() {
  return [...store.keys()];
}
