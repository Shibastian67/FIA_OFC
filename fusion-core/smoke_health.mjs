import assert from "node:assert/strict";

const endpoint = process.env.FUSION_HEALTH_URL ||
  "https://fusion-ia-server.drshibas31.workers.dev/api/health";
const origin = "https://shibastian67.github.io";

async function main() {
  const preflight = await fetch(endpoint, {
    method: "OPTIONS",
    headers: {
      Origin: origin,
      "Access-Control-Request-Method": "POST",
      "Access-Control-Request-Headers": "content-type,authorization",
    },
    signal: AbortSignal.timeout(15000),
    cache: "no-store",
  });

  assert.equal(preflight.status, 204, "El preflight CORS debe devolver HTTP 204.");
  assert.equal(
    preflight.headers.get("Access-Control-Allow-Origin"),
    origin,
    "El preflight debe permitir únicamente el origen de GitHub Pages.",
  );

  const allowedMethods = (preflight.headers.get("Access-Control-Allow-Methods") || "")
    .split(",").map(value => value.trim().toUpperCase());
  const allowedHeaders = (preflight.headers.get("Access-Control-Allow-Headers") || "")
    .split(",").map(value => value.trim().toLowerCase());

  assert.ok(allowedMethods.includes("POST"), "El preflight debe permitir POST.");
  assert.ok(allowedHeaders.includes("authorization"), "El preflight debe permitir Authorization.");
  assert.ok(allowedHeaders.includes("content-type"), "El preflight debe permitir Content-Type.");

  const response = await fetch(endpoint, {
    method: "GET",
    headers: { Origin: origin },
    signal: AbortSignal.timeout(15000),
    cache: "no-store",
  });

  assert.equal(response.status, 200, "El endpoint de salud debe responder HTTP 200.");
  assert.equal(
    response.headers.get("Access-Control-Allow-Origin"),
    origin,
    "La respuesta de salud debe incluir el origen permitido.",
  );

  const payload = await response.json();
  assert.equal(payload.service, "fusion-gateway");
  assert.equal(payload.engine, "Fusion Core");
  assert.ok(["pending", "ready"].includes(payload.status), "Estado de salud desconocido.");

  if (payload.status === "pending") {
    assert.equal(
      payload.detail,
      "El servidor y el adaptador están configurados; la inferencia permanece desactivada hasta la activación manual.",
      "El estado pendiente debe deberse únicamente a que la inferencia está desactivada.",
    );
  }

  console.log(JSON.stringify({
    result: "success",
    endpoint,
    corsPreflight: "passed",
    healthStatus: payload.status,
    inferenceExecuted: false,
  }));
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
