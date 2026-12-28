/**
 * Offline orchestration guard for a future temporary-summary experiment.
 *
 * This module does not call a model, persist data, or modify Worker requests.
 * The summarizer callback must honour the supplied AbortSignal for cancellation
 * to reach the underlying provider.
 */
export const DEFAULT_SUMMARY_TIMEOUT_MS = 1500;
export const DEFAULT_MAX_SUMMARY_CHARS = 6000;

function fallback(recentMessages, reason) {
  return {
    mode: "recent_history",
    recentMessages,
    summary: null,
    fallbackReason: reason,
  };
}

export async function buildContextWithFallback({
  recentMessages,
  summarize,
  validateSummary,
  enabled = true,
  timeoutMs = DEFAULT_SUMMARY_TIMEOUT_MS,
  maxSummaryChars = DEFAULT_MAX_SUMMARY_CHARS,
} = {}) {
  if (!Array.isArray(recentMessages) || recentMessages.length === 0) {
    throw new TypeError("recentMessages debe ser una lista no vacía");
  }
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 10000) {
    throw new RangeError("timeoutMs debe ser un entero entre 1 y 10000");
  }
  if (!Number.isInteger(maxSummaryChars) || maxSummaryChars < 1 ||
      maxSummaryChars > DEFAULT_MAX_SUMMARY_CHARS) {
    throw new RangeError(`maxSummaryChars debe estar entre 1 y ${DEFAULT_MAX_SUMMARY_CHARS}`);
  }
  if (!enabled) return fallback(recentMessages, "summary_disabled");
  if (typeof summarize !== "function") {
    return fallback(recentMessages, "summarizer_unavailable");
  }
  if (typeof validateSummary !== "function") {
    return fallback(recentMessages, "validator_unavailable");
  }

  const controller = new AbortController();
  let timeoutHandle;
  let timeoutReached = false;

  const operation = (async () => {
    const candidate = await summarize({
      messages: recentMessages,
      signal: controller.signal,
    });
    if (!candidate || typeof candidate !== "object" || Array.isArray(candidate)) {
      throw new Error("invalid_summary");
    }

    let serialized;
    try {
      serialized = JSON.stringify(candidate);
    } catch {
      throw new Error("invalid_summary");
    }
    if (typeof serialized !== "string" || serialized.length === 0) {
      throw new Error("invalid_summary");
    }
    if (serialized.length > maxSummaryChars) {
      throw new Error("summary_too_large");
    }

    const valid = await validateSummary(candidate, recentMessages);
    if (valid !== true) throw new Error("summary_validation_failed");
    return candidate;
  })();

  const timeout = new Promise((_, reject) => {
    timeoutHandle = setTimeout(() => {
      timeoutReached = true;
      controller.abort();
      reject(new Error("summary_timeout"));
    }, timeoutMs);
  });

  try {
    const summary = await Promise.race([operation, timeout]);
    return {
      mode: "summary",
      recentMessages: null,
      summary,
      fallbackReason: null,
    };
  } catch (error) {
    controller.abort();
    const reason = timeoutReached ? "summary_timeout" :
      ["invalid_summary", "summary_too_large", "summary_validation_failed"].includes(error?.message)
        ? error.message
        : "summary_error";
    return fallback(recentMessages, reason);
  } finally {
    clearTimeout(timeoutHandle);
  }
}
