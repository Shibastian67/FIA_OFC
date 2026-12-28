/**
 * Runtime-safe structural and provenance validator for temporary summaries.
 * It verifies schema and exact source quotes; it does not prove entailment.
 */
const CLAIM_FIELDS = [
  "entities", "decisions", "constraints", "open_tasks", "exact_values", "uncertainties",
];
const ALLOWED_FIELDS = new Set([...CLAIM_FIELDS, "covered_turns", "evidence"]);
const ALLOWED_ROLES = new Set(["user", "assistant", "tool", "system"]);
export const MAX_SUMMARY_CHARS = 6000;

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function canonical(value) {
  if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
  if (isObject(value)) {
    return "{" + Object.keys(value).sort()
      .map(key => JSON.stringify(key) + ":" + canonical(value[key])).join(",") + "}";
  }
  return JSON.stringify(value);
}

function validDecision(value) {
  return isObject(value) &&
    Object.keys(value).length === 3 &&
    Object.keys(value).every(key => ["topic", "status", "value"].includes(key)) &&
    ["topic", "status", "value"].every(key =>
      typeof value[key] === "string" && value[key].trim().length > 0
    );
}

export function validateSummaryCandidate(summary, sourceTurns, maxChars = MAX_SUMMARY_CHARS) {
  const errors = [];
  if (!Number.isInteger(maxChars) || maxChars < 1 || maxChars > MAX_SUMMARY_CHARS) {
    return { valid: false, errors: ["maxChars fuera de rango"] };
  }
  if (!isObject(summary)) return { valid: false, errors: ["summary debe ser un objeto"] };
  if (!Array.isArray(sourceTurns) || sourceTurns.length === 0) {
    return { valid: false, errors: ["sourceTurns debe ser una lista no vacía"] };
  }
  sourceTurns.forEach((turn, index) => {
    if (!isObject(turn) || Object.keys(turn).length !== 2 ||
        !Object.hasOwn(turn, "role") || !Object.hasOwn(turn, "content") ||
        typeof turn.role !== "string" || !ALLOWED_ROLES.has(turn.role) ||
        typeof turn.content !== "string") {
      errors.push(`sourceTurns[${index}] inválido`);
    }
  });

  for (const field of Object.keys(summary)) {
    if (!ALLOWED_FIELDS.has(field)) errors.push(`campo no permitido: ${field}`);
  }
  for (const field of ALLOWED_FIELDS) {
    if (!Object.hasOwn(summary, field)) errors.push(`falta campo: ${field}`);
  }

  for (const field of CLAIM_FIELDS) {
    const values = summary[field];
    if (!Array.isArray(values)) {
      errors.push(`${field} debe ser una lista`);
      continue;
    }
    if (field === "decisions") {
      values.forEach((value, index) => {
        if (!validDecision(value)) errors.push(`decisions[${index}] inválida`);
      });
    } else {
      values.forEach((value, index) => {
        if (typeof value !== "string" || !value.trim()) {
          errors.push(`${field}[${index}] debe ser texto no vacío`);
        }
      });
    }
  }

  const covered = summary.covered_turns;
  const coveredValid = isObject(covered) &&
    Object.keys(covered).length === 2 &&
    Number.isInteger(covered.start) &&
    Number.isInteger(covered.end) &&
    covered.start >= 1 &&
    covered.end >= covered.start &&
    covered.end <= sourceTurns.length;
  if (!coveredValid) errors.push("covered_turns inválido o fuera del historial");

  const evidence = summary.evidence;
  const verifiedEvidence = new Set();
  if (!Array.isArray(evidence)) {
    errors.push("evidence debe ser una lista");
  } else {
    evidence.forEach((item, index) => {
      if (!isObject(item) || Object.keys(item).length !== 3 ||
          !Object.hasOwn(item, "field") || !Object.hasOwn(item, "value") ||
          !Object.hasOwn(item, "quotes")) {
        errors.push(`evidence[${index}] requiere field, value y quotes`);
        return;
      }
      const field = item.field;
      if (typeof field !== "string" || !CLAIM_FIELDS.includes(field)) {
        errors.push(`evidence[${index}].field no permitido`);
        return;
      }
      const valueValid = field === "decisions" ? validDecision(item.value) :
        typeof item.value === "string" && item.value.trim().length > 0;
      if (!valueValid) {
        errors.push(`evidence[${index}].value inválido`);
        return;
      }
      const claims = summary[field];
      if (!Array.isArray(claims) || !claims.some(claim => canonical(claim) === canonical(item.value))) {
        errors.push(`evidence[${index}] no corresponde a una afirmación del resumen`);
        return;
      }
      if (!Array.isArray(item.quotes) || item.quotes.length === 0) {
        errors.push(`evidence[${index}].quotes debe ser una lista no vacía`);
        return;
      }
      let quotesValid = true;
      item.quotes.forEach((quote, quoteIndex) => {
        if (!isObject(quote) || Object.keys(quote).length !== 2 ||
            !Number.isInteger(quote.turn) || typeof quote.text !== "string" ||
            !quote.text.trim()) {
          errors.push(`evidence[${index}].quotes[${quoteIndex}] inválida`);
          quotesValid = false;
          return;
        }
        if (quote.turn < 1 || quote.turn > sourceTurns.length) {
          errors.push(`evidence[${index}].quotes[${quoteIndex}] fuera de rango`);
          quotesValid = false;
          return;
        }
        if (coveredValid && (quote.turn < covered.start || quote.turn > covered.end)) {
          errors.push(`evidence[${index}].quotes[${quoteIndex}] fuera de covered_turns`);
          quotesValid = false;
          return;
        }
        const turn = sourceTurns[quote.turn - 1];
        if (!isObject(turn) || typeof turn.content !== "string" || !turn.content.includes(quote.text)) {
          errors.push(`evidence[${index}].quotes[${quoteIndex}] no coincide con el origen`);
          quotesValid = false;
        }
      });
      if (quotesValid) verifiedEvidence.add(field + ":" + canonical(item.value));
    });
  }

  for (const field of CLAIM_FIELDS) {
    if (!Array.isArray(summary[field])) continue;
    summary[field].forEach((claim, index) => {
      if (field === "decisions" ? !validDecision(claim) :
          typeof claim !== "string" || !claim.trim()) return;
      if (!verifiedEvidence.has(field + ":" + canonical(claim))) {
        errors.push(`falta evidencia válida para ${field}[${index}]`);
      }
    });
  }

  try {
    if (JSON.stringify(summary).length > maxChars) errors.push(`summary supera ${maxChars} caracteres`);
  } catch {
    errors.push("summary no se puede serializar como JSON");
  }
  return { valid: errors.length === 0, errors };
}
