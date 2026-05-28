// ── Prompt-level response cache (LRU) ────────────────────────────────
import { LRUCache } from "lru-cache";
import crypto from "node:crypto";
import config from "./config.js";
import logger from "./logger.js";

const cache = new LRUCache({
  max: config.cacheMaxSize,
  ttl: config.cacheTtlMs,
});

/**
 * Build a deterministic cache key from the model params.
 * Only caches when temperature === 0 (deterministic output).
 */
export function cacheKey(model, messages, tools) {
  const raw = JSON.stringify({ model, messages, tools: tools?.map((t) => t.name) });
  return crypto.createHash("sha256").update(raw).digest("hex");
}

export function getFromCache(key) {
  const hit = cache.get(key);
  if (hit) logger.debug(`Cache HIT  ${key.slice(0, 12)}…`);
  else logger.debug(`Cache MISS ${key.slice(0, 12)}…`);
  return hit ?? null;
}

export function setInCache(key, value) {
  cache.set(key, value);
}

export function clearCache() {
  cache.clear();
}
