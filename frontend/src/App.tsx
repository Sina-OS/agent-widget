import { SinaMark } from "@/components/layout/SinaMark";
import { ThemeToggle } from "@/components/theme/ThemeProvider";
import { ChatWidget } from "@/features/chat/ChatWidget";

export function App() {
  return (
    <div className="flex min-h-dvh flex-col bg-sand-50">
      <header className="glass sticky top-0 z-30 border-b border-sand-200">
        <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4">
          <div className="flex items-center gap-2.5">
            <SinaMark className="size-8" />
            <span className="font-display text-lg font-semibold text-ink-900">
              Agent-Widget
            </span>
            <span className="rounded-full bg-sand-100 px-2 py-0.5 text-xs font-medium text-ink-500">
              Sina-OS
            </span>
          </div>
          <ThemeToggle />
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-4 py-8">
        <div>
          <h1 className="text-3xl">White-Label Catalog Assistant</h1>
          <p className="mt-1 text-sm text-ink-700">
            Embeddable SSE streaming chat widget for supermarkets and PyMEs.
          </p>
        </div>

        <ChatWidget title="Asistente Comercial" placeholder="Pregunta por un producto o cotiza tu lista…" />
      </main>
    </div>
  );
}
