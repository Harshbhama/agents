// ── Model Manager — wraps OpenAI SDK, routing, retries, telemetry ───
import OpenAI from "openai";
import pRetry from "p-retry";
import config from "./config.js";
import logger from "./logger.js";
import { cacheKey, getFromCache, setInCache } from "./cache.js";

const openai = new OpenAI({ apiKey: config.openaiApiKey });

// ── Model routing table ──────────────────────────────────────────────
//    Maps logical intents → concrete models + params.
const MODEL_ROUTES = {
  fast: { model: "gpt-4o-mini", temperature: 0.2, max_tokens: 1024 },
  balanced: { model: "gpt-4o-mini", temperature: 0.3, max_tokens: 2048 },
  precise: { model: "gpt-4o", temperature: 0, max_tokens: 4096 },
};

/**
 * Pick model params.  Accepts an optional `route` key ("fast" | "balanced" | "precise").
 * Falls back to env-configured defaults.
 */
function resolveParams(options = {}) {
  const route = MODEL_ROUTES[options.route] ?? {};
  return {
    model: options.model ?? route.model ?? config.defaultModel,
    temperature: options.temperature ?? route.temperature ?? config.defaultTemperature,
    max_tokens: options.max_tokens ?? route.max_tokens ?? config.defaultMaxTokens,
  };
}

/**
 * Core chat-completion with caching, retries and telemetry.
 *
 * @param {object} opts
 * @param {Array}  opts.messages   – OpenAI message array
 * @param {Array}  [opts.tools]    – function-calling tools (OpenAI schema)
 * @param {string} [opts.route]    – routing hint
 * @param {string} [opts.model]    – explicit model override
 * @param {number} [opts.temperature]
 * @param {number} [opts.max_tokens]
 * @returns {Promise<object>}      – OpenAI chat completion response
 */
export async function chatCompletion(opts) {
  const { messages, tools, route, ...overrides } = opts;
  const params = resolveParams({ route, ...overrides });

  // ── Cache check (deterministic only) ─────────────────────────────
  const isDeterministic = params.temperature === 0;
  const key = isDeterministic ? cacheKey(params.model, messages, tools) : null;
  if (key) {
    const cached = getFromCache(key);
    if (cached) return cached;
  }

  // ── Build request ────────────────────────────────────────────────
  const request = {
    ...params,
    messages,
  };
  if (tools && tools.length > 0) {
    request.tools = tools;
    request.tool_choice = "auto";
  }

  // ── Call with retries (exponential back-off) ─────────────────────
  const start = Date.now();
  const response = await pRetry(() => openai.chat.completions.create(request), {
    retries: 3,
    onFailedAttempt: (err) =>
      logger.warn(`OpenAI attempt ${err.attemptNumber} failed: ${err.message}`),
  });

  const latencyMs = Date.now() - start;

  // ── Telemetry ────────────────────────────────────────────────────
  const usage = response.usage ?? {};
  logger.info({
    msg: "llm_call",
    model: params.model,
    prompt_tokens: usage.prompt_tokens,
    completion_tokens: usage.completion_tokens,
    latency_ms: latencyMs,
  });

  // ── Cache store ──────────────────────────────────────────────────
  if (key) setInCache(key, response);

  return response;
}

/**
 * Simple embedding helper (used by RAG).
 */
export async function createEmbedding(text, model = "text-embedding-3-small") {
  const res = await openai.embeddings.create({ model, input: text });
  return res.data[0].embedding;
}

export { openai };
