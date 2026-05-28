// ── Configuration — single source of truth for env vars ──────────────
import dotenv from "dotenv";
import { fileURLToPath } from "node:url";
import path from "node:path";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.resolve(__dirname, "..", ".env") });

function required(key) {
  const v = process.env[key];
  if (!v) throw new Error(`Missing required env var: ${key}`);
  return v;
}

function optional(key, fallback) {
  return process.env[key] ?? fallback;
}

const config = Object.freeze({
  port: Number(optional("PORT", "4000")),
  nodeEnv: optional("NODE_ENV", "development"),

  // OpenAI
  openaiApiKey: required("OPENAI_API_KEY"),
  defaultModel: optional("DEFAULT_MODEL", "gpt-4o-mini"),
  defaultTemperature: Number(optional("DEFAULT_TEMPERATURE", "0.3")),
  defaultMaxTokens: Number(optional("DEFAULT_MAX_TOKENS", "2048")),

  // External services
  serperApiKey: optional("SERPER_API_KEY", ""),
  pushoverToken: optional("PUSHOVER_TOKEN", ""),
  pushoverUser: optional("PUSHOVER_USER", ""),

  // Rate limiting
  rateLimitWindowMs: Number(optional("RATE_LIMIT_WINDOW_MS", "60000")),
  rateLimitMax: Number(optional("RATE_LIMIT_MAX", "60")),

  // Cache
  cacheMaxSize: Number(optional("CACHE_MAX_SIZE", "500")),
  cacheTtlMs: Number(optional("CACHE_TTL_MS", "300000")),
});

export default config;
