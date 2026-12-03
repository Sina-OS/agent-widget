import { useEffect, useRef, useState } from "react";

import {
  enviarMensajeStream,
  type ContextoChat,
  type MetadatosRespuesta,
} from "@/lib/api/chat";

interface Msg {
  rol: "user" | "assistant";
  contenido: string;
  metadatos?: MetadatosRespuesta;
  detenido?: boolean;
}

interface Props {
  title?: string;
  placeholder?: string;
  tienda?: string;
  sucursal?: string;
}

function actualizarUltimo(msgs: Msg[], fn: (m: Msg) => Msg): Msg[] {
  if (!msgs.length) return msgs;
  const copia = msgs.slice();
  copia[copia.length - 1] = fn(copia[copia.length - 1]);
  return copia;
}

export function ChatWidget({
  title = "Asistente Comercial",
  placeholder = "Escribe tu consulta…",
  tienda,
  sucursal,
}: Props) {
  const [mensajes, setMensajes] = useState<Msg[]>([]);
  const [entrada, setEntrada] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [paso, setPaso] = useState<string | null>(null);
  const [conversacionId, setConversacionId] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const finRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    finRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [mensajes, paso]);

  async function enviar() {
    const texto = entrada.trim();
    if (!texto || enviando) return;
    setEntrada("");
    const historial = mensajes
      .slice(-8)
      .map((m) => ({ rol: m.rol, contenido: m.contenido }));
    setMensajes((prev) => [
      ...prev,
      { rol: "user", contenido: texto },
      { rol: "assistant", contenido: "" },
    ]);
    setEnviando(true);
    setPaso(null);

    const contexto: ContextoChat | undefined =
      tienda || sucursal ? { tienda, sucursal } : undefined;

    const ctrl = new AbortController();
    abortRef.current = ctrl;
    try {
      const r = await enviarMensajeStream({
        mensaje: texto,
        conversacionId,
        historial,
        contexto,
        signal: ctrl.signal,
        onToken: (t) =>
          setMensajes((prev) =>
            actualizarUltimo(prev, (m) => ({ ...m, contenido: m.contenido + t })),
          ),
        onPaso: (tool) => setPaso(tool),
        onError: (d) =>
          setMensajes((prev) =>
            actualizarUltimo(prev, (m) => ({
              ...m,
              contenido: m.contenido || `⚠ ${d}`,
            })),
          ),
      });
      if (r.conversacionId && r.conversacionId !== conversacionId) {
        setConversacionId(r.conversacionId);
      }
      if (r.metadatos) {
        setMensajes((prev) =>
          actualizarUltimo(prev, (m) => ({ ...m, metadatos: r.metadatos! })),
        );
      }
    } catch {
      if (ctrl.signal.aborted) {
        setMensajes((prev) =>
          actualizarUltimo(prev, (m) => ({ ...m, detenido: true })),
        );
      } else {
        setMensajes((prev) =>
          actualizarUltimo(prev, (m) => ({
            ...m,
            contenido: m.contenido || "⚠ No pude responder.",
          })),
        );
      }
    } finally {
      setEnviando(false);
      setPaso(null);
      abortRef.current = null;
    }
  }

  function pausar() {
    abortRef.current?.abort();
  }

  return (
    <section className="flex h-[560px] w-full flex-col rounded-2xl border border-sand-200 bg-surface shadow-[var(--shadow-card)]">
      <div className="flex items-center justify-between border-b border-sand-200 px-4 py-3">
        <span className="font-medium text-ink-900">{title}</span>
        {tienda && (
          <span className="rounded-full bg-sand-100 px-2.5 py-0.5 text-xs text-ink-700">
            {tienda}
          </span>
        )}
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
        {mensajes.length === 0 && (
          <div className="mx-auto mt-12 max-w-md text-center text-ink-500">
            <p className="text-base font-medium text-ink-900">{title}</p>
            <p className="mt-2 text-sm">
              Ejemplos: “¿Cuánto cuesta la leche deslactosada?”, “Cotiza esta
              lista: arroz, frijol y aceite”.
            </p>
          </div>
        )}

        {mensajes.map((m, i) => (
          <Burbuja key={i} msg={m} />
        ))}

        {paso && <p className="text-xs italic text-ink-500">Usando {paso}…</p>}
        <div ref={finRef} />
      </div>

      <div className="border-t border-sand-200 p-3">
        <div className="flex items-end gap-2">
          <textarea
            value={entrada}
            onChange={(e) => setEntrada(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                enviar();
              }
            }}
            rows={1}
            placeholder={placeholder}
            className="max-h-32 flex-1 resize-none rounded-2xl border border-sand-300 bg-sand-50 px-4 py-2.5 text-sm text-ink-900 outline-none focus:border-brand-500"
          />
          {enviando ? (
            <button
              onClick={pausar}
              className="rounded-full border border-sand-300 px-4 py-2.5 text-sm font-semibold text-ink-700 hover:bg-sand-100"
            >
              Pausar
            </button>
          ) : (
            <button
              onClick={enviar}
              disabled={!entrada.trim()}
              className="rounded-full bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-40"
            >
              Enviar
            </button>
          )}
        </div>
      </div>
    </section>
  );
}

function Burbuja({ msg }: { msg: Msg }) {
  const esUsuario = msg.rol === "user";
  const [verMeta, setVerMeta] = useState(false);
  return (
    <div className={esUsuario ? "flex justify-end" : "flex justify-start"}>
      <div
        className={[
          "max-w-[80%] rounded-2xl px-4 py-2.5 text-sm",
          esUsuario ? "bg-brand-600 text-white" : "bg-sand-100 text-ink-900",
        ].join(" ")}
      >
        <p className="whitespace-pre-wrap">
          {msg.contenido || (esUsuario ? "" : "…")}
          {msg.detenido && (
            <span className="ml-1 text-xs italic opacity-70">(detenido)</span>
          )}
        </p>
        {msg.metadatos && (
          <div className="mt-1.5 border-t border-ink-900/10 pt-1.5 text-[11px] opacity-70">
            <button
              onClick={() => setVerMeta((v) => !v)}
              className="hover:underline"
            >
              {msg.metadatos.modelo} · {msg.metadatos.output_tokens} tok
              {msg.metadatos.tokens_por_segundo
                ? ` · ${msg.metadatos.tokens_por_segundo} tok/s`
                : ""}
            </button>
            {verMeta && (
              <div className="mt-1 space-y-0.5">
                <div>
                  entrada: {msg.metadatos.input_tokens} tok · salida:{" "}
                  {msg.metadatos.output_tokens} tok
                </div>
                <div>
                  tiempo: {Math.round(msg.metadatos.duracion_ms)} ms ·
                  iteraciones: {msg.metadatos.phase_timings.iteraciones}
                </div>
                {msg.metadatos.tool_timings.length > 0 && (
                  <div>
                    tools:{" "}
                    {msg.metadatos.tool_timings
                      .map((t) => `${t.tool} (${t.ms}ms)`)
                      .join(", ")}
                  </div>
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
