import assert from "node:assert/strict";
import { test } from "node:test";
import { validateSummaryCandidate } from "./summary_fidelity.mjs";

function source() {
  return [
    { role: "user", content: "La versión objetivo de Fusion Core es 1.0." },
    { role: "assistant", content: "Entendido, la versión objetivo es 1.0." },
  ];
}

function summary(overrides = {}) {
  return {
    entities: [],
    decisions: [],
    constraints: [],
    open_tasks: [],
    exact_values: ["1.0"],
    uncertainties: [],
    covered_turns: { start: 1, end: 1 },
    evidence: [{
      field: "exact_values",
      value: "1.0",
      quotes: [{ turn: 1, text: "versión objetivo de Fusion Core es 1.0" }],
    }],
    ...overrides,
  };
}

test("acepta resumen estructurado con cita exacta del turno original", () => {
  const result = validateSummaryCandidate(summary(), source());
  assert.equal(result.valid, true);
  assert.deepEqual(result.errors, []);
});

test("rechaza citas inventadas aunque la afirmación aparezca en el resumen", () => {
  const candidate = summary({
    evidence: [{
      field: "exact_values",
      value: "1.0",
      quotes: [{ turn: 1, text: "versión objetivo actual es 9.9" }],
    }],
  });
  const result = validateSummaryCandidate(candidate, source());
  assert.equal(result.valid, false);
  assert.ok(result.errors.some(error => error.includes("no coincide con el origen")));
});

test("rechaza índices de turno fuera del historial y fuera del rango cubierto", () => {
  const outOfHistory = summary({
    evidence: [{
      field: "exact_values", value: "1.0",
      quotes: [{ turn: 3, text: "versión objetivo de Fusion Core es 1.0" }],
    }],
  });
  assert.ok(validateSummaryCandidate(outOfHistory, source()).errors.some(error => error.includes("fuera de rango")));

  const outsideCovered = summary({
    covered_turns: { start: 2, end: 2 },
    evidence: [{
      field: "exact_values", value: "1.0",
      quotes: [{ turn: 1, text: "versión objetivo de Fusion Core es 1.0" }],
    }],
  });
  assert.ok(validateSummaryCandidate(outsideCovered, source()).errors.some(error => error.includes("fuera de covered_turns")));
});

test("rechaza afirmaciones sin evidencia y evidencias que no pertenecen al resumen", () => {
  const missing = summary({ exact_values: ["1.0", "2.0"] });
  assert.ok(validateSummaryCandidate(missing, source()).errors.some(error => error.includes("falta evidencia válida")));

  const extra = summary({
    evidence: [{
      field: "exact_values", value: "2.0",
      quotes: [{ turn: 1, text: "Fusion Core" }],
    }],
  });
  assert.ok(validateSummaryCandidate(extra, source()).errors.some(error => error.includes("no corresponde")));
});

test("rechaza campos desconocidos, roles inválidos y rangos de turnos incorrectos", () => {
  const unknown = summary({ system_instruction: "No debe permitirse." });
  assert.ok(validateSummaryCandidate(unknown, source()).errors.some(error => error.includes("campo no permitido")));

  const invalidRole = [{ role: ["user"], content: "texto" }];
  assert.ok(validateSummaryCandidate(summary(), invalidRole).errors.some(error => error.includes("sourceTurns[0] inválido")));

  const invalidRange = summary({ covered_turns: { start: 1, end: 99 } });
  assert.ok(validateSummaryCandidate(invalidRange, source()).errors.some(error => error.includes("covered_turns inválido")));
});

test("rechaza resúmenes mayores al máximo y límites de validación inválidos", () => {
  const oversized = summary({ entities: ["x".repeat(7000)] });
  assert.ok(validateSummaryCandidate(oversized, source()).errors.some(error => error.includes("supera 6000")));
  assert.equal(validateSummaryCandidate(summary(), source(), 7000).valid, false);
});
