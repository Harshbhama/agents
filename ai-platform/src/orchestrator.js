// ── Orchestrator — the agentic loop that drives multi-step workflows ─
//    Mirrors the LangGraph pattern: LLM decides → tool call → loop.
import { chatCompletion } from "./models.js";
import { toolSchemas, executeTool } from "./tools.js";
import { validateInput, validateOutput } from "./guardrails.js";
import {
  createThread,
  getMessages,
  addMessage,
  addMessages,
} from "./context.js";
import { retrieve, buildRAGPrompt } from "./rag.js";
import logger from "./logger.js";

const SYSTEM_PROMPT = `You are an AI enterprise assistant. You can search the web, send push notifications, tell the time, and do arithmetic. Be concise, accurate, and helpful. If you are unsure, say so.`;

const MAX_TOOL_ROUNDS = 8; // safety limit for agentic loops

/**
 * Run a single user turn through the agentic loop.
 *
 * @param {object}  opts
 * @param {string}  opts.threadId     – existing thread (omit to create)
 * @param {string}  opts.userMessage  – the user's input text
 * @param {string}  [opts.route]      – model routing hint
 * @param {boolean} [opts.useRAG]     – prepend retrieved context
 * @param {boolean} [opts.useTools]   – allow tool calling (default true)
 * @returns {Promise<{ threadId, reply, toolCalls }>}
 */
export async function runAgent(opts) {
  const {
    userMessage,
    route = "balanced",
    useRAG = false,
    useTools = true,
  } = opts;

  // ── Guardrail: validate input ──────────────────────────────────
  const inputCheck = validateInput(userMessage);
  if (!inputCheck.ok) {
    return { threadId: opts.threadId, reply: inputCheck.reason, toolCalls: [] };
  }

  // ── Thread / context setup ─────────────────────────────────────
  const threadId = opts.threadId || createThread();
  const history = getMessages(threadId);

  // Inject system prompt if thread is new
  if (history.length === 0) {
    const systemContent = SYSTEM_PROMPT;
    addMessage(threadId, { role: "system", content: systemContent });
  }

  // ── Optional RAG augmentation ──────────────────────────────────
  if (useRAG) {
    const docs = await retrieve(userMessage);
    const ragCtx = buildRAGPrompt(docs);
    if (ragCtx) {
      addMessage(threadId, { role: "system", content: ragCtx });
    }
  }

  // Add user message
  addMessage(threadId, { role: "user", content: userMessage });

  // ── Agentic loop ───────────────────────────────────────────────
  const allToolCalls = [];
  let rounds = 0;

  while (rounds < MAX_TOOL_ROUNDS) {
    rounds++;
    const messages = getMessages(threadId);

    const response = await chatCompletion({
      messages,
      tools: useTools ? toolSchemas : undefined,
      route,
    });

    const choice = response.choices[0];
    const assistantMsg = choice.message;

    // Persist assistant message
    addMessage(threadId, assistantMsg);

    // ── If no tool calls, we are done ────────────────────────────
    if (!assistantMsg.tool_calls || assistantMsg.tool_calls.length === 0) {
      const outCheck = validateOutput(assistantMsg.content);
      return {
        threadId,
        reply: outCheck.text,
        toolCalls: allToolCalls,
        usage: response.usage,
      };
    }

    // ── Execute every tool call in parallel ──────────────────────
    const toolResults = await Promise.all(
      assistantMsg.tool_calls.map(async (tc) => {
        allToolCalls.push({ name: tc.function.name, args: tc.function.arguments });
        const result = await executeTool(tc);
        return {
          role: "tool",
          tool_call_id: tc.id,
          content: result,
        };
      })
    );

    addMessages(threadId, toolResults);
    logger.info({ msg: "agent_loop", round: rounds, tools: toolResults.length });
  }

  // Safety: if we hit the cap
  return {
    threadId,
    reply: "I reached the maximum number of steps. Please try a simpler request.",
    toolCalls: allToolCalls,
  };
}
