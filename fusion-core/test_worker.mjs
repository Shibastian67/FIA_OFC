import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { webcrypto } from "node:crypto";

if (!globalThis.crypto) {
  Object.defineProperty(globalThis, "crypto", {
    value: webcrypto,
    configurable: true,
  });
}

const source = await readFile(new URL("./worker.js", import.meta.url), "utf8");
const moduleUrl = "data:text/javascript;base64," + Buffer.from(source).toString("base64");
const { default: worker } = await import(moduleUrl);

const ORIGIN = "https://shibastian67.github.io";
const WORKER_URL = "https://fusion-ia-server.example.workers.dev";
const baseEnv = {
  FUSION_AI_ENABLED: "false",
  FUSION_CLIENT_KEY: "test-key",
  FUSION_LORA_ID: "test-finetune",
  AI: { run: async () => { throw new Error("AI.run no debe ejecutarse en esta prueba."); } },
};

function makeRequest(path, { method = "GET", body, headers = {} } = {}) {
  const requestHeaders = new Headers({ Origin: ORIGIN, ...headers });
  if (body !== undefined && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json");
  }
  return new Request(WORKER_URL + path, {
    method,
    headers: requestHeaders,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

test("health permanece pending cuando la activación está apagada", async () => {
  const response = await worker.fetch(makeRequest("/api/health"), baseEnv);
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.status, "pending");
  assert.equal(payload.engine, "Fusion Core");
  assert.equal(payload.detail, "El servidor y el adaptador están configurados; la inferencia permanece desactivada hasta la activación manual.");
});

test("health solo informa ready con activación y bindings presentes", async () => {
  const response = await worker.fetch(
    makeRequest("/api/health"),
    { ...baseEnv, FUSION_AI_ENABLED: "true" },
  );
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.status, "ready");
  assert.equal(payload.detail, "El motor personalizado está configurado.");
});

test("health identifica el binding LoRA cuando falta", async () => {
  const incompleteEnv = { ...baseEnv };
  delete incompleteEnv.FUSION_LORA_ID;
  const response = await worker.fetch(makeRequest("/api/health"), incompleteEnv);
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.status, "pending");
  assert.equal(payload.detail, "Falta configurar el identificador del adaptador LoRA.");
});

test("rechaza orígenes no autorizados", async () => {
  const request = new Request(WORKER_URL + "/api/health", {
    headers: { Origin: "https://example.invalid" },
  });
  const response = await worker.fetch(request, baseEnv);
  assert.equal(response.status, 403);
});

test("no ejecuta inferencia mientras el Worker está desactivado", async () => {
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "user", content: "Hola" }] },
    }),
    baseEnv,
  );
  assert.equal(response.status, 503);
});

test("exige la clave privada antes de llamar a Workers AI", async () => {
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "expected-key",
    FUSION_LORA_ID: "test-finetune",
    AI: { run: async () => { throw new Error("No debe invocarse."); } },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer wrong-key" },
      body: { messages: [{ role: "user", content: "Hola" }] },
    }),
    env,
  );
  assert.equal(response.status, 401);
});

test("rechaza una clave incorrecta del mismo largo sin invocar Workers AI", async () => {
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "expected-key",
    FUSION_LORA_ID: "test-finetune",
    AI: { run: async () => { throw new Error("No debe invocarse."); } },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer mismatch-key" },
      body: { messages: [{ role: "user", content: "Hola" }] },
    }),
    env,
  );
  assert.equal(response.status, 401);
});

test("adapta el prompt a roles user/assistant y conserva el formato de entrenamiento", async () => {
  let calledModel;
  let calledOptions;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async (model, options) => {
        calledModel = model;
        calledOptions = options;
        return { response: "Respuesta controlada para la prueba." };
      },
    },
  };

  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: {
        effort: "high",
        messages: [
          { role: "assistant", content: "Turno anterior que no debe abrir el prompt." },
          { role: "user", content: "Explica una tabla en Luau." },
          { role: "assistant", content: "Una tabla agrupa valores." },
          { role: "user", content: "Dame un ejemplo breve." },
        ],
      },
    }),
    env,
  );

  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.choices[0].message.content, "Respuesta controlada para la prueba.");
  assert.equal(Object.hasOwn(payload.choices[0], "finish_reason"), false);
  assert.equal(Object.hasOwn(payload, "usage"), false);
  assert.match(payload.request_id, /^[0-9a-f-]{36}$/i);
  assert.ok(Number.isFinite(payload.timing_ms.inference));
  assert.ok(Number.isFinite(payload.timing_ms.total));
  assert.ok(payload.timing_ms.total >= payload.timing_ms.inference);
  assert.equal(payload.context.input_messages, 4);
  assert.equal(payload.context.retained_messages, 3);
  assert.equal(payload.context.dropped_messages, 1);
  assert.equal(payload.context.character_budget, 18000);
  assert.ok(payload.context.content_characters > 0);
  assert.equal(response.headers.get("X-Fusion-Request-Id"), payload.request_id);
  assert.equal(response.headers.get("Access-Control-Expose-Headers"), "X-Fusion-Request-Id, Server-Timing");
  assert.match(response.headers.get("Server-Timing") || "", /inference;dur=/);
  assert.match(response.headers.get("Server-Timing") || "", /total;dur=/);
  assert.equal(calledModel, "@cf/mistral/mistral-7b-instruct-v0.2-lora");
  assert.equal(calledOptions.lora, "test-finetune");
  assert.equal(calledOptions.max_tokens, 256);
  assert.equal(calledOptions.messages[0].role, "user");
  assert.ok(calledOptions.messages[0].content.startsWith("Eres Fusion Core"));
  assert.ok(calledOptions.messages[0].content.includes("Dedica más capacidad"));
  assert.ok(calledOptions.messages[0].content.includes("Explica una tabla en Luau."));
  assert.ok(calledOptions.messages.every(item => ["user", "assistant"].includes(item.role)));
  assert.ok(!calledOptions.messages.some(item => item.role === "system"));
});

test("rechaza un cuerpo JSON raíz null con 400 sin invocar Workers AI", async () => {
  let invoked = false;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: { run: async () => { invoked = true; return { response: "No debe ocurrir." }; } },
  };
  const request = new Request(WORKER_URL + "/api/chat", {
    method: "POST",
    headers: {
      Origin: ORIGIN,
      Authorization: "Bearer test-key",
      "Content-Type": "application/json",
    },
    body: "null",
  });
  const response = await worker.fetch(request, env);
  assert.equal(response.status, 400);
  assert.equal((await response.json()).error, "El cuerpo JSON debe ser un objeto.");
  assert.equal(invoked, false);
});

test("expone solo contadores de uso válidos que el proveedor realmente devuelve", async () => {
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async () => ({
        response: "Respuesta con uso medido.",
        usage: {
          prompt_tokens: 125,
          completion_tokens: 31,
          total_tokens: 156,
          hidden_provider_field: "must-not-leak",
          invalid_number: -7,
        },
      }),
    },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "user", content: "Hola" }] },
    }),
    env,
  );
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.deepEqual(payload.usage, {
    prompt_tokens: 125,
    completion_tokens: 31,
    total_tokens: 156,
  });
  assert.equal(JSON.stringify(payload).includes("must-not-leak"), false);
  assert.equal(Object.hasOwn(payload.choices[0], "finish_reason"), false);
});

test("omite contadores de uso mal formados, negativos o no enteros", async () => {
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: { run: async () => ({ response: "Respuesta.", usage: {
      prompt_tokens: -2,
      completion_tokens: "9",
      total_tokens: 2.5,
    } }) },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "user", content: "Hola" }] },
    }),
    env,
  );
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(Object.hasOwn(payload, "usage"), false);
});

test("conserva solo contadores enteros seguros de uso", async () => {
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async () => ({
        response: "Respuesta.",
        usage: {
          prompt_tokens: 12,
          completion_tokens: Number.MAX_SAFE_INTEGER + 1,
          total_tokens: 12.75,
        },
      }),
    },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "user", content: "Hola" }] },
    }),
    env,
  );
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.deepEqual(payload.usage, { prompt_tokens: 12 });
});

test("rechaza conversaciones sin mensajes del usuario", async () => {
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: { run: async () => { throw new Error("No debe invocarse."); } },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "assistant", content: "Solo historial." }] },
    }),
    env,
  );
  assert.equal(response.status, 400);
});


test("los errores de inferencia incluyen correlación y métricas sin filtrar el error del proveedor", async () => {
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async () => {
        throw new Error("provider-internal-secret-detail");
      },
    },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "user", content: "Hola" }] },
    }),
    env,
  );

  assert.equal(response.status, 502);
  const payload = await response.json();
  assert.match(payload.request_id, /^[0-9a-f-]{36}$/i);
  assert.equal(payload.timing_ms.inference, null);
  assert.ok(Number.isFinite(payload.timing_ms.total));
  assert.equal(response.headers.get("X-Fusion-Request-Id"), payload.request_id);
  assert.doesNotMatch(JSON.stringify(payload), /provider-internal-secret-detail/);
});


test("recorta turnos antiguos completos y conserva el contexto más reciente", async () => {
  let calledMessages;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async (_model, options) => {
        calledMessages = options.messages;
        return { response: "Contexto controlado." };
      },
    },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: {
        messages: [
          { role: "user", content: "A".repeat(8000) },
          { role: "assistant", content: "B".repeat(1000) },
          { role: "user", content: "C".repeat(8000) },
          { role: "assistant", content: "D".repeat(1000) },
          { role: "user", content: "Pregunta actual" },
        ],
      },
    }),
    env,
  );

  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.context.input_messages, 5);
  assert.equal(payload.context.retained_messages, 3);
  assert.equal(payload.context.dropped_messages, 2);
  assert.equal(calledMessages.length, 3);
  assert.ok(calledMessages[0].content.startsWith("Eres Fusion Core"));
  assert.ok(calledMessages[0].content.includes("C".repeat(100)));
  assert.equal(calledMessages[1].content, "D".repeat(1000));
  assert.equal(calledMessages[2].content, "Pregunta actual");
  assert.ok(calledMessages.every(item => item.role === "user" || item.role === "assistant"));
  assert.ok(!calledMessages.some(item => item.content.includes("A".repeat(100))));
  assert.ok(!calledMessages.some(item => item.content.includes("B".repeat(100))));
});

test("rechaza historiales que terminan con una respuesta assistant", async () => {
  let invoked = false;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: { run: async () => { invoked = true; return { response: "No debe ocurrir." }; } },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: {
        messages: [
          { role: "user", content: "Pregunta" },
          { role: "assistant", content: "Respuesta anterior" },
        ],
      },
    }),
    env,
  );
  assert.equal(response.status, 400);
  assert.equal(invoked, false);
});

test("conserva un único mensaje actual de hasta el máximo permitido", async () => {
  let calledMessages;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async (_model, options) => {
        calledMessages = options.messages;
        return { response: "Aceptado." };
      },
    },
  };
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "user", content: "X".repeat(10000) }] },
    }),
    env,
  );
  assert.equal(response.status, 200);
  assert.equal(calledMessages.length, 1);
  assert.ok(calledMessages[0].content.endsWith("X".repeat(10000)));
});


test("acepta el máximo de historial de entrada y reduce el contexto antes de inferir", async () => {
  let calledMessages;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async (_model, options) => {
        calledMessages = options.messages;
        return { response: "Historial reducido." };
      },
    },
  };
  const messages = [{ role: "assistant", content: "Z".repeat(10000) }];
  for (let index = 0; index < 9; index++) {
    messages.push({ role: "user", content: String(index).repeat(10000) });
    messages.push({ role: "assistant", content: "A".repeat(10000) });
  }
  messages.push({ role: "user", content: "Pregunta actual" });

  assert.equal(messages.length, 20);
  assert.equal(messages.reduce((sum, item) => sum + item.content.length, 0), 190000 + "Pregunta actual".length);

  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages },
    }),
    env,
  );

  assert.equal(response.status, 200);
  assert.equal(calledMessages.length, 1);
  assert.ok(calledMessages[0].content.startsWith("Eres Fusion Core"));
  assert.ok(calledMessages[0].content.endsWith("Pregunta actual"));
});


test("limita el tamaño real del cuerpo aunque falte Content-Length", async () => {
  let invoked = false;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: { run: async () => { invoked = true; return { response: "No debe ocurrir." }; } },
  };
  const oversized = " ".repeat(1300001);
  const request = new Request(WORKER_URL + "/api/chat", {
    method: "POST",
    headers: {
      Origin: ORIGIN,
      Authorization: "Bearer test-key",
      "Content-Type": "application/json",
    },
    body: oversized,
  });
  assert.equal(request.headers.get("Content-Length"), null);

  const response = await worker.fetch(request, env);
  assert.equal(response.status, 413);
  assert.equal(invoked, false);
});

test("acepta caracteres Unicode multibyte dentro del límite de caracteres", async () => {
  let calledMessages;
  const env = {
    FUSION_AI_ENABLED: "true",
    FUSION_CLIENT_KEY: "test-key",
    FUSION_LORA_ID: "test-finetune",
    AI: {
      run: async (_model, options) => {
        calledMessages = options.messages;
        return { response: "Unicode recibido." };
      },
    },
  };
  const unicodeMessage = "😀".repeat(5000);
  assert.equal(unicodeMessage.length, 10000);
  const response = await worker.fetch(
    makeRequest("/api/chat", {
      method: "POST",
      headers: { Authorization: "Bearer test-key" },
      body: { messages: [{ role: "user", content: unicodeMessage }] },
    }),
    env,
  );

  assert.equal(response.status, 200);
  assert.ok(calledMessages[0].content.endsWith(unicodeMessage));
});
