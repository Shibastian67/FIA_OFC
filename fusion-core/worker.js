const ALLOWED_ORIGIN = "https://shibastian67.github.io";
const MAX_MESSAGES = 20;
const MAX_MESSAGE_CHARS = 12000;
const MAX_TOTAL_CHARS = 40000;

function corsHeaders() {
  return {
    "Access-Control-Allow-Origin": ALLOWED_ORIGIN,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
    "Cache-Control": "no-store",
  };
}

function json(data, status = 200, headers = {}) {
  return Response.json(data, { status, headers: { ...corsHeaders(), ...headers } });
}

function safeEqual(left, right) {
  const a = new TextEncoder().encode(String(left));
  const b = new TextEncoder().encode(String(right));
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a[i] ^ b[i];
  return diff === 0;
}

async function requestWithTimeout(url, options, timeoutMs = 90000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

async function checkCore(env) {
  if (!env.FUSION_CLIENT_KEY || !env.FUSION_CORE_URL || !env.FUSION_CORE_TOKEN) {
    return { status: "pending", detail: "Fusion Core todavía no está configurado." };
  }
  try {
    const base = new URL(env.FUSION_CORE_URL);
    if (base.protocol !== "https:") {
      return { status: "pending", detail: "El servidor debe utilizar HTTPS." };
    }
    const healthUrl = new URL("/health", base);
    const response = await requestWithTimeout(healthUrl, {
      method: "GET",
      headers: { "Authorization": "Bearer " + env.FUSION_CORE_TOKEN },
    }, 7000);
    if (!response.ok) return { status: "pending", detail: "El servidor de inferencia no está listo." };
    const health = await response.json().catch(() => ({}));
    if (health.status !== "ready") return { status: "pending", detail: "El modelo todavía no está cargado." };
    return { status: "ready", detail: "Fusion Core está disponible." };
  } catch {
    return { status: "pending", detail: "No se pudo alcanzar el servidor de inferencia." };
  }
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get("Origin");
    if (origin !== ALLOWED_ORIGIN) {
      return new Response("Origin not allowed", { status: 403 });
    }

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders() });
    }

    const url = new URL(request.url);
    if (url.pathname === "/api/health" && request.method === "GET") {
      const health = await checkCore(env);
      return json({ service: "fusion-gateway", ...health });
    }

    if (url.pathname !== "/api/chat") {
      return json({ error: "Not found" }, 404);
    }
    if (request.method !== "POST") {
      return json({ error: "Method not allowed" }, 405);
    }

    if (!env.FUSION_CLIENT_KEY) {
      return json({ error: "El acceso privado de Fusion IA todavía no está configurado." }, 503);
    }
    const authorization = request.headers.get("Authorization") || "";
    if (!safeEqual(authorization, "Bearer " + env.FUSION_CLIENT_KEY)) {
      return json({ error: "Acceso no autorizado." }, 401);
    }

    if (!env.FUSION_CORE_URL || !env.FUSION_CORE_TOKEN) {
      return json({ error: "Fusion Core todavía no tiene un servidor de inferencia configurado." }, 503);
    }

    let body;
    try {
      body = await request.json();
    } catch {
      return json({ error: "El cuerpo de la solicitud no es JSON válido." }, 400);
    }

    if (!Array.isArray(body.messages) || body.messages.length < 1 || body.messages.length > MAX_MESSAGES) {
      return json({ error: "La conversación debe contener entre 1 y 20 mensajes." }, 400);
    }

    let totalChars = 0;
    const messages = [];
    for (const item of body.messages) {
      if (!item || !["system", "user", "assistant"].includes(item.role) ||
          typeof item.content !== "string" || item.content.length < 1 ||
          item.content.length > MAX_MESSAGE_CHARS) {
        return json({ error: "Formato o tamaño de mensaje no válido." }, 400);
      }
      totalChars += item.content.length;
      messages.push({ role: item.role, content: item.content });
    }
    if (totalChars > MAX_TOTAL_CHARS) {
      return json({ error: "La conversación supera el tamaño permitido." }, 413);
    }

    let coreUrl;
    try {
      const base = new URL(env.FUSION_CORE_URL);
      if (base.protocol !== "https:") throw new Error("HTTPS required");
      coreUrl = new URL("/v1/chat/completions", base);
    } catch {
      return json({ error: "La dirección del servidor de Fusion Core no es válida o no usa HTTPS." }, 500);
    }

    const maxTokens = Math.min(Math.max(Number(body.max_tokens) || 400, 1), 1000);
    const temperature = Math.min(Math.max(Number(body.temperature) || 0.7, 0), 1.5);

    try {
      const upstream = await requestWithTimeout(coreUrl, {
        method: "POST",
        headers: {
          "Authorization": "Bearer " + env.FUSION_CORE_TOKEN,
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: JSON.stringify({ messages, max_tokens: maxTokens, temperature }),
      });

      const data = await upstream.json().catch(() => null);
      if (!upstream.ok) {
        return json({
          error: "El servidor de Fusion Core respondió con un error.",
          detail: "HTTP " + upstream.status,
        }, 502);
      }
      if (!data || !Array.isArray(data.choices)) {
        return json({ error: "La respuesta de Fusion Core no tiene el formato esperado." }, 502);
      }
      return json(data, 200);
    } catch (error) {
      return json({
        error: "No se pudo establecer comunicación con Fusion Core.",
        detail: error?.name === "AbortError" ? "Tiempo de espera agotado." : "Servidor no disponible.",
      }, 502);
    }
  },
};
