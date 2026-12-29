import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { interpretGatewayHealth } from "../gateway-health.mjs";

const goodIdentity = { service: "fusion-gateway", engine: "Fusion Core" };

test("pending significa gateway conectado e inferencia pendiente", () => {
  const result = interpretGatewayHealth(
    { ok: true, status: 200 },
    { ...goodIdentity, status: "pending", detail: "La inferencia está desactivada." },
  );
  assert.deepEqual(result, {
    connected: true,
    ready: false,
    detail: "La inferencia está desactivada.",
  });
});

test("ready significa gateway conectado y motor listo", () => {
  const result = interpretGatewayHealth(
    { ok: true, status: 200 },
    { ...goodIdentity, status: "ready", detail: "Motor listo." },
  );
  assert.equal(result.connected, true);
  assert.equal(result.ready, true);
  assert.equal(result.detail, "Motor listo.");
});

test("un error HTTP no se presenta como una conexión correcta", () => {
  const result = interpretGatewayHealth(
    { ok: false, status: 403 },
    { ...goodIdentity, status: "pending" },
  );
  assert.equal(result.connected, false);
  assert.equal(result.ready, false);
  assert.match(result.detail, /403/);
});

test("una respuesta de otro servicio no se acepta como Fusion Gateway", () => {
  const result = interpretGatewayHealth(
    { ok: true, status: 200 },
    { service: "otro-servicio", engine: "Fusion Core", status: "ready" },
  );
  assert.equal(result.connected, false);
  assert.equal(result.ready, false);
});

test("un estado desconocido no se acepta como conectado", () => {
  const result = interpretGatewayHealth(
    { ok: true, status: 200 },
    { ...goodIdentity, status: "warming" },
  );
  assert.equal(result.connected, false);
  assert.equal(result.ready, false);
});

test("el módulo de GitHub Pages importa el intérprete de salud", () => {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const opening = '<script type="module">';
  const start = html.indexOf(opening);
  assert.notEqual(start, -1, "Falta el módulo JavaScript principal.");
  const end = html.indexOf("</script>", start);
  assert.ok(end > start, "El módulo JavaScript no está cerrado.");
  const source = html.slice(start + opening.length, end);
  assert.ok(source.includes("import { interpretGatewayHealth } from './gateway-health.mjs';"));
  assert.ok(source.includes("gatewayConnected"));
  assert.ok(source.includes("gatewayDetail"));
  assert.ok(source.includes("let accessKey='';"), "La clave debe mantenerse solo en memoria.");
  assert.ok(!source.includes("sessionStorage"), "La clave no debe persistirse en sessionStorage.");
  assert.ok(!source.includes("$('accessKey').value=accessKey"), "No precargar la credencial en el DOM.");
  assert.ok(source.includes("function closeSettings(){$('accessKey').value='';"), "Limpiar el campo al cerrar ajustes.");
  assert.ok(source.includes("if(k)accessKey=k;"), "Un campo vacío no debe borrar una clave ya activa.");
});
