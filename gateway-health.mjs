export function interpretGatewayHealth(response, data) {
  if (!response || response.ok !== true) {
    const status = Number.isInteger(response?.status) ? response.status : null;
    return {
      connected: false,
      ready: false,
      detail: status
        ? `El servidor respondió con HTTP ${status}.`
        : "No se recibió una respuesta HTTP válida.",
    };
  }

  if (data?.service !== "fusion-gateway" || data?.engine !== "Fusion Core") {
    return {
      connected: false,
      ready: false,
      detail: "El endpoint respondió, pero no se identificó como el Fusion Gateway esperado.",
    };
  }

  if (data.status !== "pending" && data.status !== "ready") {
    return {
      connected: false,
      ready: false,
      detail: "El gateway respondió, pero devolvió un estado de salud desconocido.",
    };
  }

  const detail = typeof data.detail === "string" && data.detail.trim()
    ? data.detail.trim()
    : data.status === "ready"
      ? "Fusion Core está listo."
      : "El gateway está conectado, pero Fusion Core todavía no está listo.";

  return {
    connected: true,
    ready: data.status === "ready",
    detail,
  };
}
