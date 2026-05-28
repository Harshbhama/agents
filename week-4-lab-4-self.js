#!/usr/bin/env node
/**
 * week-4-lab-4-self.js
 * Node.js translation of week-4-lab-4-self.py (plan/evaluate/execute loop)
 *
 * Requirements:
 *  - Node 18+
 *  - npm install openai playwright dotenv
 *
 * Usage (quick):
 *  1) npm install openai playwright dotenv
 *  2) export OPENAI_API_KEY=sk-...
 *  3) node week-4-lab-4-self.js "Write a 2-paragraph summary of X" "Two paragraphs, each <= 120 words"
 *
 * Notes:
 *  - This is a pragmatic translation. It uses OpenAI chat completions to mimic worker/evaluator LLMs.
 *  - The worker can optionally request a simple tool call (open_url) by returning a JSON object with {tool: 'open_url', url: '...'} in its message. The code will execute the tool and continue.
 */

import fs from 'fs';
import process from 'process';
import dotenv from 'dotenv';
import OpenAI from 'openai';
import { chromium } from 'playwright';
import { fileURLToPath } from 'url';

dotenv.config();

const OPENAI_KEY = process.env.OPENAI_API_KEY;
if (!OPENAI_KEY) {
  console.error('Missing OPENAI_API_KEY in env');
}

const openai = new OpenAI({ apiKey: OPENAI_KEY });

// --- Helpers -----------------------------------------------------------------
function systemMessage(content) {
  return { role: 'system', content };
}
function userMessage(content) {
  return { role: 'user', content };
}
function assistantMessage(content) {
  return { role: 'assistant', content };
}

async function callChatModel(messages, opts = {}) {
  // Simple wrapper; uses model name aligned with the Python version
  const model = opts.model || process.env.OPENAI_MODEL || 'gpt-4o-mini';
  const temperature = typeof opts.temperature === 'number' ? opts.temperature : 0.3;
  const max_tokens = opts.max_tokens || 1000;

  // Use OpenAI SDK chat completions
  const resp = await openai.chat.completions.create({
    model,
    messages,
    temperature,
    max_tokens
  });

  const content = resp.choices?.[0]?.message?.content || '';
  return content;
}

// --- Simple Playwright tool: open_url (screenshot) --------------------------------
async function openUrlTool(url) {
  // Returns a short summary and a saved screenshot path
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 20000 }).catch(() => null);
  const title = await page.title().catch(() => '');
  const screenshotPath = `playwright_screencap_${Date.now()}.png`;
  await page.screenshot({ path: screenshotPath, fullPage: false }).catch(() => null);
  await browser.close();
  return { title, screenshotPath };
}

// --- Worker (mimics the assistant that can use tools) -------------------------
async function worker(state) {
  // Build system message similar to the Python code
  let system = `You are a helpful assistant that can use tools to complete tasks.\n`;
  system += `You keep working on a task until either you have a question for the user, or the success criteria is met.\n`;
  system += `This is the success criteria:\n${state.success_criteria}\n`;
  system += `If you have a question for the user, prefix with 'Question:'; otherwise provide the final answer or a tool call in structured JSON.\n`;

  if (state.feedback_on_work) {
    system += `Previously you thought you completed the assignment but got feedback: ${state.feedback_on_work}\nUse that feedback and continue or ask a clarifying question.`;
  }

  // Pass through conversation messages, ensuring system appears first
  const messages = [systemMessage(system)];
  if (Array.isArray(state.messages)) {
    for (const m of state.messages) {
      if (m.role === 'user') messages.push(userMessage(m.content));
      else if (m.role === 'assistant') messages.push(assistantMessage(m.content));
    }
  } else {
    messages.push(userMessage(String(state.messages || '')));
  }

  // Call the model
  const reply = await callChatModel(messages, { temperature: 0.3 });

  // Detect if the assistant requested a tool by returning JSON like: {"tool":"open_url","url":"https://..."}
  let parsedTool = null;
  try {
    const possible = reply.trim();
    if (possible.startsWith('{') && possible.includes('"tool"')) {
      parsedTool = JSON.parse(possible);
    }
  } catch (e) {
    parsedTool = null;
  }

  if (parsedTool && parsedTool.tool === 'open_url' && parsedTool.url) {
    // Execute tool
    const toolResult = await openUrlTool(parsedTool.url).catch((e) => ({ error: String(e) }));
    const toolMessage = `TOOL_RESULT: ${JSON.stringify(toolResult)}`;
    return { messages: [{ role: 'assistant', content: toolMessage }] };
  }

  // Otherwise return the assistant's reply as-is
  return { messages: [{ role: 'assistant', content: reply }] };
}

// --- Evaluator ----------------------------------------------------------------
async function evaluator(state) {
  // Build evaluation prompt; ask the model to return JSON with fields: feedback, success_criteria_met, user_input_needed
  const conversation = (state.messages || []).map((m) => `${m.role === 'user' ? 'User' : 'Assistant'}: ${m.content}`).join('\n');
  const prompt = `You are an evaluator.\nConversation:\n${conversation}\n\nSuccess criteria:\n${state.success_criteria}\n\nAssess whether the assistant's last response meets the criteria. Return a JSON object with keys: feedback (string), success_criteria_met (true/false), user_input_needed (true/false).\n`;

  // Ask the model for a JSON response
  const resp = await callChatModel([systemMessage('You are an evaluator.'), userMessage(prompt)], { temperature: 0.0 });

  // Try to parse JSON from response
  let parsed = { feedback: resp, success_criteria_met: false, user_input_needed: false };
  try {
    const jsonText = resp.substring(resp.indexOf('{'));
    const obj = JSON.parse(jsonText);
    parsed = obj;
  } catch (e) {
    // fallback: put the raw response into feedback
    parsed.feedback = resp;
  }

  return {
    messages: [{ role: 'assistant', content: `Evaluator Feedback: ${parsed.feedback}` }],
    feedback_on_work: parsed.feedback,
    success_criteria_met: !!parsed.success_criteria_met,
    user_input_needed: !!parsed.user_input_needed
  };
}

// --- Router ------------------------------------------------------------------
function routeBasedOnEvaluation(state) {
  if (state.success_criteria_met || state.user_input_needed) return 'END';
  return 'worker';
}

// --- Process loop ------------------------------------------------------------
async function processMessage(message, success_criteria) {
  // state initial
  let state = {
    messages: Array.isArray(message) ? message : [{ role: 'user', content: message }],
    success_criteria,
    feedback_on_work: null,
    success_criteria_met: false,
    user_input_needed: false
  };

  // We'll run a bounded loop: worker -> maybe tools -> evaluator -> route
  const maxRounds = 6;
  for (let round = 0; round < maxRounds; round++) {
    // Worker
    const workerResult = await worker(state);
    // merge workerResult into state.messages
    state.messages = workerResult.messages.map((m) => ({ role: m.role || 'assistant', content: m.content }));

    // If last message indicates a tool result (TOOL_RESULT prefix) we append and continue to evaluator
    // Evaluator
    const evalState = { ...state, messages: state.messages };
    const evalResult = await evaluator(evalState);

    // Merge evaluator outputs
    state.messages.push(...evalResult.messages);
    state.feedback_on_work = evalResult.feedback_on_work;
    state.success_criteria_met = evalResult.success_criteria_met;
    state.user_input_needed = evalResult.user_input_needed;

    const route = routeBasedOnEvaluation(state);
    if (route === 'END') break;

    // Otherwise loop: prepare state for next worker iteration
    // For simplicity, append evaluator feedback and continue
  }

  return state.messages;
}

// --- CLI Entrypoint ----------------------------------------------------------
async function main() {
  const args = process.argv.slice(2);
  if (args.length < 2) {
    console.log('Usage: node week-4-lab-4-self.js "user request" "success criteria"');
    process.exit(1);
  }
  const [userReq, successCriteria] = args;
  const convo = await processMessage(userReq, successCriteria);
  console.log('Conversation:');
  for (const m of convo) {
    console.log(`${m.role.toUpperCase()}: ${m.content}\n`);
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().catch((e) => { console.error(e); process.exit(1); });
}
