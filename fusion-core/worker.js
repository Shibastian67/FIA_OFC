const ALLOWED_ORIGIN = "https://shibastian67.github.io";
const BASE_MODEL = "@cf/mistral/mistral-7b-instruct-v0.2-lora";
const MAX_MESSAGES = 20;
const MAX_MESSAGE_CHARS = 10000;
const MAX_INPUT_CHARS = 200000;
const MAX_BODY_BYTES = 1300000;
// Character budget, not a tokenizer-derived token budget. Includes the injected prompt.
const MAX_CONTEXT_CHARS = 18000;
const MAX_OUTPUT_TOKENS = 256;

const SYSTEM_PROMPT = (
  "Eres Fusion Core, un asistente de IA. Responde principalmente en español, " +
  "con claridad, precisión y honestidad. No inventes hechos ni afirmes que hiciste " +
  "acciones que no realizaste. Distingue hechos, inferencias y opiniones. " +
  "Explica las limitaciones cuando sean relevantes."
);

const EFFORT_PRESETS = {
  low: {
    max_tokens: 96,
    instruction: "Responde de forma breve y directa. Prioriza la respuesta principal y evita detalles secundarios."
  },
  medium: {
    max_tokens: 160,
    instruction: "Da una respuesta equilibrada: explica los puntos importantes con claridad y añade los pasos necesarios."
  },
  high: {
    max_tokens: 256,
    instruction: "Dedica más capacidad a comprobar supuestos, cálculos y posibles errores. Expón una conclusión clara y una explicación resumida, sin revelar razonamiento interno privado."
  },
};

function corsHeaders() {
  return {
    "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Access-Control-Expose-Headers": "X-Fusion-Request-Id, Server-Timing",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
    "Cache-Control": "no-store",
  };
}

function json(data, status = 200, extraHeaders = {}) {
  return Response.json(data, {
    status,
    headers: { ...corsHeaders(), ...extraHeaders },
  });
}

function diagnosticHeaders(requestId, inferenceMs, totalMs) {
  const serverTiming = [];
  if (Number.isFinite(inferenceMs)) {
    serverTiming.push(`inference;dur=${inferenceMs.toFixed(1)}`);
  }
  if (Number.isFinite(totalMs)) {
    serverTiming.push(`total;dur=${totalMs.toFixed(1)}`);
  }
  return {
    "X-Fusion-Request-Id": requestId,
    ...(serverTiming.length ? { "Server-Timing": serverTiming.join(", ") } : {}),
  };
}

async function safeEqual(left, right) {
  const encoder = new TextEncoder();
  const [a, b] = await Promise.all([
    crypto.subtle.digest("SHA-256", encoder.encode(String(left))),
    crypto.subtle.digest("SHA-256", encoder.encode(String(right))),
  ]);

  // Cloudflare Workers provides timingSafeEqual. The fixed-size fallback keeps
  // the Node.js unit tests portable without comparing variable-length secrets.
  if (typeof crypto.subtle.timingSafeEqual === "function") {
    return crypto.subtle.timingSafeEqual(a, b);
  }

  const x = new Uint8Array(a);
  const y = new Uint8Array(b);
  let diff = 0;
  for (let i = 0; i < x.length; i++) diff |= x[i] ^ y[i];
  return diff === 0;
}

function ready(env) {
  return env.FUSION_AI_ENABLED === "true" &&
    !!env.FUSION_CLIENT_KEY &&
    !!env.FUSION_LORA_ID &&
    !!env.AI;
}

async function readJsonBody(request) {
  if (!request.body) return { ok: false, status: 400 };

  const reader = request.body.getReader();
  const chunks = [];
  let totalBytes = 0;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      totalBytes += value.byteLength;
      if (totalBytes > MAX_BODY_BYTES) {
        await reader.cancel().catch(() => {});
        return { ok: false, status: 413 };
      }
      chunks.push(value);
    }
  } catch {
    return { ok: false, status: 400 };
  }

  const bytes = new Uint8Array(totalBytes);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }

  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    return { ok: true, value: JSON.parse(text) };
  } catch {
    return { ok: false, status: 400 };
  }
}

function selectRecentContext(messages, preset) {
  // Each user message begins a turn; following assistant messages belong to it.
  // Keep a contiguous suffix of complete turns so old context is never cut mid-turn.
  const firstUserIndex = messages.findIndex(item => item.role === "user");
  const turns = [];
  for (const message of messages.slice(firstUserIndex)) {
    if (message.role === "user") turns.push([message]);
    else if (turns.length) turns[turns.length - 1].push(message);
  }

  const injectedPrefix = SYSTEM_PROMPT + "\n\n" + preset.instruction + "\n\n";
  let usedChars = injectedPrefix.length;
  const retainedTurns = [];

  for (let index = turns.length - 1; index >= 0; index--) {
    const turnChars = turns[index].reduce((sum, item) => sum + item.content.length, 0);
    if (usedChars + turnChars > MAX_CONTEXT_CHARS) break;
    retainedTurns.unshift(turns[index]);
    usedChars += turnChars;
  }

  if (!retainedTurns.length) return null;

  const conversation = retainedTurns.flat().map(item => ({ ...item }));
  conversation[0] = {
    role: "user",
    content: injectedPrefix + conversation[0].content,
  };
  return {
    messages: conversation,
    chars: usedChars,
    droppedMessages: messages.length - conversation.length,
  };
}

function normalizeUsage(usage) {
  if (!usage || typeof usage !== "object" || Array.isArray(usage)) return null;
  const normalized = {};
  for (const field of ["prompt_tokens", "completion_tokens", "total_tokens"]) {
    const value = usage[field];
    if (typeof value === "number" && Number.isSafeInteger(value) && value >= 0) {
      normalized[field] = value;
    }
  }
  return Object.keys(normalized).length ? normalized : null;
}

function readinessDetail(env) {
  if (!env.AI) return "Falta configurar el binding de Workers AI.";
  if (!env.FUSION_LORA_ID) return "Falta configurar el identificador del adaptador LoRA.";
  if (!env.FUSION_CLIENT_KEY) return "Falta configurar la clave privada del servidor.";
  if (env.FUSION_AI_ENABLED !== "true") {
    return "El servidor y el adaptador están configurados; la inferencia permanece desactivada hasta la activación manual.";
  }
  return "El motor personalizado está configurado.";
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin");
    if (origin !== ALLOWED_ORIGIN)
      return new Response("Origin not allowed", { status: 403 });

    if (request.method === "OPTIONS")
      return new Response(null, { status: 204, headers: corsHeaders() });

    const url = new URL(request.url);
    if (url.pathname === "/api/health" && request.method === "GET") {
      return json({
        service: "fusion-gateway",
        engine: "Fusion Core",
        status: ready(env) ? "ready" : "pending",
        capabilities: {
          effort_levels: ["low", "medium", "high"],
          model_selection: false,
        },
        detail: readinessDetail(env),
      });
    }

    if (url.pathname !== "/api/chat") return json({ error: "Not found" }, 404);
    if (request.method !== "POST") return json({ error: "Method not allowed" }, 405);

    if (!ready(env))
      return json({ error: "Fusion Core todavía no está activado. No se ha ejecutado ninguna inferencia." }, 503);

    const authorization = request.headers.get("Authorization") || "";
    if (!(await safeEqual(authorization, "Bearer " + env.FUSION_CLIENT_KEY)))
      return json({ error: "Acceso no autorizado." }, 401);

    const contentLengthHeader = request.headers.get("Content-Length");
    if (contentLengthHeader !== null) {
      const contentLength = Number(contentLengthHeader);
      if (!Number.isFinite(contentLength) || contentLength < 0)
        return json({ error: "La longitud de la solicitud no es válida." }, 400);
      if (contentLength > MAX_BODY_BYTES)
        return json({ error: "La solicitud supera el tamaño permitido." }, 413);
    }

    const parsedBody = await readJsonBody(request);
    if (!parsedBody.ok) {
      const status = parsedBody.status;
      return json({
        error: status === 413
          ? "La solicitud supera el tamaño permitido."
          : "El cuerpo de la solicitud no es JSON válido.",
      }, status);
    }
    const body = parsedBody.value;
    if (!body || typeof body !== "object" || Array.isArray(body)) {
      return json({ error: "El cuerpo JSON debe ser un objeto." }, 400);
    }

    if (!Array.isArray(body.messages) ||
        body.messages.length < 1 ||
        body.messages.length > MAX_MESSAGES) {
      return json({ error: "La conversación debe contener entre 1 y 20 mensajes." }, 400);
    }

    const effort = body.effort === undefined ? "medium" : body.effort;
    if (!Object.prototype.hasOwnProperty.call(EFFORT_PRESETS, effort))
      return json({ error: "Nivel de esfuerzo no válido. Usa low, medium o high." }, 400);

    let totalChars = 0;
    const messages = [];
    for (const item of body.messages) {
      if (!item || !["user", "assistant"].includes(item.role) ||
          typeof item.content !== "string" || item.content.length < 1 ||
          item.content.length > MAX_MESSAGE_CHARS) {
        return json({ error: "Formato o tamaño de mensaje no válido." }, 400);
      }
      totalChars += item.content.length;
      messages.push({ role: item.role, content: item.content });
    }

    if (totalChars > MAX_INPUT_CHARS)
      return json({ error: "La conversación supera el tamaño permitido." }, 413);

    // The request must end with the current user turn.
    if (!messages.some(item => item.role === "user"))
      return json({ error: "La conversación debe incluir al menos un mensaje del usuario." }, 400);
    if (messages[messages.length - 1].role !== "user")
      return json({ error: "El último mensaje debe ser del usuario." }, 400);

    const preset = EFFORT_PRESETS[effort];
    const context = selectRecentContext(messages, preset);
    if (!context)
      return json({ error: "El mensaje actual supera el presupuesto de contexto permitido." }, 413);
    const conversation = context.messages;

    const maxTokens = Math.min(preset.max_tokens, MAX_OUTPUT_TOKENS);
    const requestId = crypto.randomUUID();
    const requestStartedAt = performance.now();
    let inferenceMs = null;
    try {
      const inferenceStartedAt = performance.now();
      const result = await env.AI.run(BASE_MODEL, {
        messages: conversation,
        max_tokens: maxTokens,
        temperature: 0.7,
        lora: env.FUSION_LORA_ID,
      });
      inferenceMs = performance.now() - inferenceStartedAt;

      const answer = typeof result?.response === "string"
        ? result.response
        : typeof result?.result === "string" ? result.result : "";

      const totalMs = performance.now() - requestStartedAt;
      const headers = diagnosticHeaders(requestId, inferenceMs, totalMs);
      if (!answer.trim()) {
        return json({
          error: "Fusion Core no devolvió una respuesta válida.",
          request_id: requestId,
          timing_ms: { inference: inferenceMs, total: Number(totalMs.toFixed(1)) },
        }, 502, headers);
      }

      const usage = normalizeUsage(result?.usage);
      return json({
        id: "fusion-core-" + requestId,
        object: "chat.completion",
        model: "fusion-core-custom-lora",
        effort,
        request_id: requestId,
        timing_ms: {
          inference: Number(inferenceMs.toFixed(1)),
          total: Number(totalMs.toFixed(1)),
        },
        ...(usage ? { usage } : {}),
        context: {
          input_messages: messages.length,
          retained_messages: conversation.length,
          dropped_messages: context.droppedMessages,
          content_characters: context.chars,
          character_budget: MAX_CONTEXT_CHARS,
        },
        choices: [{
          index: 0,
          message: { role: "assistant", content: answer.trim() },
        }],
      }, 200, headers);
    } catch {
      const totalMs = performance.now() - requestStartedAt;
      return json({
        error: "No se pudo ejecutar el adaptador personalizado de Fusion Core.",
        detail: "Comprueba que el ID LoRA sea válido y compatible con el modelo base.",
        request_id: requestId,
        timing_ms: {
          inference: Number.isFinite(inferenceMs) ? Number(inferenceMs.toFixed(1)) : null,
          total: Number(totalMs.toFixed(1)),
        },
      }, 502, diagnosticHeaders(requestId, inferenceMs, totalMs));
    }
  },
};
