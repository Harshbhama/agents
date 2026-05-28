// ── Tool definitions — external capabilities the agent can invoke ────
//    Mirrors the pattern in week-4-lab-2-self.py (search + push).
import config from "./config.js";
import logger from "./logger.js";

// ─────────────────────────────────────────────────────────────────────
// 1. Web Search via Serper (Google)
// ─────────────────────────────────────────────────────────────────────
async function webSearch(query) {
  if (!config.serperApiKey) throw new Error("SERPER_API_KEY not configured");

  const res = await fetch("https://google.serper.dev/search", {
    method: "POST",
    headers: {
      "X-API-KEY": config.serperApiKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ q: query, num: 5 }),
  });

  if (!res.ok) throw new Error(`Serper error: ${res.status} ${await res.text()}`);

  const data = await res.json();
  // Return concise organic results
  const results = (data.organic ?? []).map((r) => ({
    title: r.title,
    link: r.link,
    snippet: r.snippet,
  }));
  return JSON.stringify(results, null, 2);
}

// ─────────────────────────────────────────────────────────────────────
// 2. Push Notification via Pushover
// ─────────────────────────────────────────────────────────────────────
async function sendPushNotification(message) {
  if (!config.pushoverToken || !config.pushoverUser) {
    throw new Error("Pushover credentials not configured");
  }

  const res = await fetch("https://api.pushover.net/1/messages.json", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      token: config.pushoverToken,
      user: config.pushoverUser,
      message,
    }),
  });

  if (!res.ok) throw new Error(`Pushover error: ${res.status}`);
  return "Push notification sent successfully.";
}

// ─────────────────────────────────────────────────────────────────────
// 3. Date / Time (lightweight built-in tool)
// ─────────────────────────────────────────────────────────────────────
async function getCurrentDateTime() {
  return new Date().toISOString();
}

// ─────────────────────────────────────────────────────────────────────
// 4. Calculator (sandboxed eval)
// ─────────────────────────────────────────────────────────────────────
async function calculate(expression) {
  // Very restricted: only digits, operators, parens, decimal
  if (!/^[\d+\-*/().% ]+$/.test(expression)) {
    throw new Error("Invalid expression — only arithmetic allowed.");
  }
  // eslint-disable-next-line no-eval
  const result = Function(`"use strict"; return (${expression})`)();
  return String(result);
}

// ─────────────────────────────────────────────────────────────────────
// Registry: OpenAI function-calling schema + handler map
// ─────────────────────────────────────────────────────────────────────

/** OpenAI-compatible tool definitions */
export const toolSchemas = [
  {
    type: "function",
    function: {
      name: "web_search",
      description: "Search the web for current information using Google.",
      parameters: {
        type: "object",
        properties: {
          query: { type: "string", description: "The search query." },
        },
        required: ["query"],
      },
    },
  },
  {
    type: "function",
    function: {
      name: "send_push_notification",
      description: "Send a push notification to the user's device.",
      parameters: {
        type: "object",
        properties: {
          message: { type: "string", description: "Notification message text." },
        },
        required: ["message"],
      },
    },
  },
  {
    type: "function",
    function: {
      name: "get_current_datetime",
      description: "Get the current date and time in ISO-8601 format.",
      parameters: { type: "object", properties: {} },
    },
  },
  {
    type: "function",
    function: {
      name: "calculate",
      description: "Evaluate a simple arithmetic expression (e.g. '2 + 3 * 4').",
      parameters: {
        type: "object",
        properties: {
          expression: { type: "string", description: "Arithmetic expression to evaluate." },
        },
        required: ["expression"],
      },
    },
  },
];

/** Map of tool name → async handler */
export const toolHandlers = {
  web_search: ({ query }) => webSearch(query),
  send_push_notification: ({ message }) => sendPushNotification(message),
  get_current_datetime: () => getCurrentDateTime(),
  calculate: ({ expression }) => calculate(expression),
};

/**
 * Execute a single tool call returned by the model.
 * Returns the result string (or an error string on failure).
 */
export async function executeTool(toolCall) {
  const name = toolCall.function.name;
  const args = JSON.parse(toolCall.function.arguments);
  const handler = toolHandlers[name];

  if (!handler) {
    logger.error(`Unknown tool requested: ${name}`);
    return `Error: unknown tool "${name}"`;
  }

  try {
    logger.info({ msg: "tool_exec", tool: name, args });
    const result = await handler(args);
    return result;
  } catch (err) {
    logger.error({ msg: "tool_error", tool: name, error: err.message });
    return `Error executing ${name}: ${err.message}`;
  }
}
