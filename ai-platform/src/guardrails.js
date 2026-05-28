// ── Guardrails — input / output policy enforcement ──────────────────
import logger from "./logger.js";

// ── Blocked-topic list (extend as needed) ────────────────────────────
const BLOCKED_PATTERNS = [
  /\b(hack|exploit|jailbreak)\b/i,
  /ignore\s+(previous|all)\s+instructions/i,
];

const MAX_INPUT_LENGTH = 12_000; // chars

/**
 * Validate user input before it reaches any model.
 * Returns { ok, reason }.
 */
export function validateInput(text) {
  if (!text || typeof text !== "string") {
    return { ok: false, reason: "Input must be a non-empty string." };
  }
  if (text.length > MAX_INPUT_LENGTH) {
    return { ok: false, reason: `Input exceeds max length of ${MAX_INPUT_LENGTH} characters.` };
  }
  for (const pat of BLOCKED_PATTERNS) {
    if (pat.test(text)) {
      logger.warn(`Guardrail blocked input matching ${pat}`);
      return { ok: false, reason: "Input violates content policy." };
    }
  }
  return { ok: true };
}

// ── PII scrubber (lightweight) ───────────────────────────────────────
const PII_PATTERNS = [
  { regex: /\b\d{3}-\d{2}-\d{4}\b/g, replacement: "[SSN_REDACTED]" },
  { regex: /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b/g, replacement: "[EMAIL_REDACTED]" },
  { regex: /\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b/g, replacement: "[CC_REDACTED]" },
];

export function scrubPII(text) {
  let cleaned = text;
  for (const { regex, replacement } of PII_PATTERNS) {
    cleaned = cleaned.replace(regex, replacement);
  }
  return cleaned;
}

/**
 * Validate model output before returning to caller.
 */
export function validateOutput(text) {
  if (!text || typeof text !== "string") return { ok: true, text: "" };
  const scrubbed = scrubPII(text);
  return { ok: true, text: scrubbed };
}
