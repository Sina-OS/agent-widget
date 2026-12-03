import { API_BASE, csrfHeader } from "@/lib/api/client";

export interface ContextoChat {
  tienda?: string;
  sucursal?: string;
}

export interface MensajeHistorial {
  rol: "user" | "assistant";
  contenido: string;
}

export interface MetadatosRespuesta {
  modelo: string;
  input_tokens: number;
  output_tokens: number;
  cached_tokens: number | null;
  tokens_por_segundo: number | null;
  duracion_ms: number;
  fecha_pregunta: string;
  tool_timings: { tool: string; ms: number }[];
  phase_timings: {
    llm_ms: number;
    tools_ms: number;
    total_ms: number;
    iteraciones: number;
  };
}

interface EnviarArgs {
  mensaje: string;
  conversacionId?: string | null;
  historial?: MensajeHistorial[];
  contexto?: ContextoChat;
  signal?: AbortSignal;
  onPaso?: (tool: string) => void;
  onToken?: (texto: string) => void;
  onError?: (detalle: string) => void;
}

interface ResultadoChat {
  conversacionId: string | null;
  metadatos: MetadatosRespuesta | null;
}

/**
 * Streams an assistant response over Server-Sent Events (SSE).
 * Supports cancellation via `AbortSignal` without persisting partial exchanges.
 */
export async function enviarMensajeStream(
  args: EnviarArgs,
): Promise<ResultadoChat> {
  const res = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json", ...csrfHeader() },
    body: JSON.stringify({
      mensaje: args.mensaje,
      conversacion_id: args.conversacionId ?? undefined,
      historial: args.historial,
      contexto: args.contexto,
    }),
    signal: args.signal,
  });

  if (!res.ok || !res.body) {
    let detalle = `Error ${res.status}`;
    try {
      const d = await res.json();
      detalle = d.detail ?? d.error ?? detalle;
    } catch {
      /* empty body */
    }
    args.onError?.(detalle);
    return { conversacionId: args.conversacionId ?? null, metadatos: null };
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let resultado: ResultadoChat = {
    conversacionId: args.conversacionId ?? null,
    metadatos: null,
  };

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const bloques = buffer.split("\n\n");
    buffer = bloques.pop() ?? "";
    for (const bloque of bloques) {
      const evento = parseSse(bloque);
      if (!evento) continue;
      if (evento.tipo === "token")
        args.onToken?.(evento.dato.texto ?? evento.dato);
      else if (evento.tipo === "paso") args.onPaso?.(evento.dato.tool);
      else if (evento.tipo === "error")
        args.onError?.(evento.dato.detalle ?? "error");
      else if (evento.tipo === "done") {
        resultado = {
          conversacionId:
            evento.dato.conversacion_id ?? resultado.conversacionId,
          metadatos: evento.dato.metadatos ?? null,
        };
      }
    }
  }
  return resultado;
}

function parseSse(bloque: string): { tipo: string; dato: any } | null {
  let tipo = "message";
  const datos: string[] = [];
  for (const linea of bloque.split("\n")) {
    if (linea.startsWith("event:")) tipo = linea.slice(6).trim();
    else if (linea.startsWith("data:")) datos.push(linea.slice(5).trim());
  }
  if (!datos.length) return null;
  try {
    return { tipo, dato: JSON.parse(datos.join("\n")) };
  } catch {
    return { tipo, dato: datos.join("\n") };
  }
}
