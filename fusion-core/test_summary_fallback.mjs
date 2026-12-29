import assert from "node:assert/strict";
import { test } from "node:test";
import { buildContextWithFallback } from "./summary_fallback.mjs";
import { validateSummaryCandidate } from "./summary_fidelity.mjs";

const recentMessages = Object.freeze([
  Object.freeze({ role: "user", content: "Pregunta actual" }),
]);

test("usa el candidato solo cuando la validación devuelve true", async () => {
  const candidate = { decisions: [], covered_turns: { start: 1, end: 2 } };
  let calls = 0;
  const result = await buildContextWithFallback({
    recentMessages,
    summarize: async ({ messages, signal }) => {
      calls++;
      assert.equal(messages, recentMessages);
      assert.equal(signal.aborted, false);
      return candidate;
    },
    validateSummary: async (value, messages) => value === candidate && messages === recentMessages,
  });
  assert.equal(calls, 1);
  assert.equal(result.mode, "summary");
  assert.equal(result.summary, candidate);
  assert.equal(result.recentMessages, null);
  assert.equal(result.fallbackReason, null);
});

test("no intenta resumir cuando la función está deshabilitada", async () => {
  let calls = 0;
  const result = await buildContextWithFallback({
    recentMessages,
    enabled: false,
    summarize: async () => { calls++; return {}; },
    validateSummary: async () => true,
  });
  assert.equal(calls, 0);
  assert.equal(result.mode, "recent_history");
  assert.equal(result.recentMessages, recentMessages);
  assert.equal(result.fallbackReason, "summary_disabled");
});

test("cae al historial original cuando el proveedor falla", async () => {
  const result = await buildContextWithFallback({
    recentMessages,
    summarize: async () => { throw new Error("provider detail must not escape"); },
    validateSummary: async () => true,
  });
  assert.equal(result.mode, "recent_history");
  assert.equal(result.recentMessages, recentMessages);
  assert.equal(result.fallbackReason, "summary_error");
  assert.equal(JSON.stringify(result).includes("provider detail"), false);
});

test("rechaza salida vacía, nula o que no sea un objeto", async () => {
  for (const invalid of [null, "", [], 42]) {
    const result = await buildContextWithFallback({
      recentMessages,
      summarize: async () => invalid,
      validateSummary: async () => true,
    });
    assert.equal(result.mode, "recent_history");
    assert.equal(result.fallbackReason, "invalid_summary");
  }
});

test("descarta candidatos mayores que el límite serializado", async () => {
  const result = await buildContextWithFallback({
    recentMessages,
    maxSummaryChars: 20,
    summarize: async () => ({ text: "x".repeat(100) }),
    validateSummary: async () => true,
  });
  assert.equal(result.mode, "recent_history");
  assert.equal(result.fallbackReason, "summary_too_large");
});

test("descarta candidatos que no superan la validación estructural", async () => {
  const result = await buildContextWithFallback({
    recentMessages,
    summarize: async () => ({ unsupported: true }),
    validateSummary: async () => false,
  });
  assert.equal(result.mode, "recent_history");
  assert.equal(result.fallbackReason, "summary_validation_failed");
});

test("una cita inventada hace que el fallback conserve el historial sin resumir", async () => {
  const candidate = {
    entities: [],
    decisions: [],
    constraints: [],
    open_tasks: [],
    exact_values: ["version 9.9"],
    uncertainties: [],
    covered_turns: { start: 1, end: 1 },
    evidence: [{
      field: "exact_values",
      value: "version 9.9",
      quotes: [{ turn: 1, text: "version 9.9" }],
    }],
  };
  const result = await buildContextWithFallback({
    recentMessages,
    summarize: async () => candidate,
    validateSummary: async (value, messages) =>
      validateSummaryCandidate(value, messages).valid,
  });
  assert.equal(result.mode, "recent_history");
  assert.equal(result.recentMessages, recentMessages);
  assert.equal(result.fallbackReason, "summary_validation_failed");
});

test("el timeout activa AbortSignal y devuelve el historial original", async () => {
  let receivedSignal;
  const result = await buildContextWithFallback({
    recentMessages,
    timeoutMs: 10,
    summarize: ({ signal }) => {
      receivedSignal = signal;
      return new Promise(() => {});
    },
    validateSummary: async () => true,
  });
  assert.equal(result.mode, "recent_history");
  assert.equal(result.recentMessages, recentMessages);
  assert.equal(result.fallbackReason, "summary_timeout");
  assert.equal(receivedSignal.aborted, true);
});

test("rechaza límites temporales o de tamaño fuera de rango", async () => {
  await assert.rejects(
    buildContextWithFallback({ recentMessages, timeoutMs: 0 }),
    RangeError,
  );
  await assert.rejects(
    buildContextWithFallback({ recentMessages, maxSummaryChars: 9000 }),
    RangeError,
  );
});

test("nunca muta el historial reciente entregado", async () => {
  const before = JSON.stringify(recentMessages);
  await buildContextWithFallback({
    recentMessages,
    summarize: async () => null,
    validateSummary: async () => true,
  });
  assert.equal(JSON.stringify(recentMessages), before);
});
