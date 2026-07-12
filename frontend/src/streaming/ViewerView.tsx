import { useEffect, useRef, useState } from "react";
import { useWebSocket } from "./useWebSocket";
import { viewerSocketUrl } from "./streamClient";
import type { ViewerMessage } from "./types";

interface ChatMsg {
  id: number;
  from: "you" | "bot";
  text: string;
  status?: string;
}

const STREAM_ID = "fifa-final";
const QUICK = [
  "It keeps buffering",
  "Audio is out of sync",
  "Black screen, nothing loads",
  "I can't log in",
];

let nextId = 0;

export function ViewerView() {
  const viewerId = useRef("viewer-" + Math.random().toString(36).slice(2, 8));
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const logRef = useRef<HTMLDivElement>(null);

  const { status, send } = useWebSocket<ViewerMessage>(
    viewerSocketUrl(viewerId.current),
    (msg) => {
      const text = msg.type === "resolution" ? `✅ Update: ${msg.incident.message}` : msg.message;
      const badge = msg.type === "resolution" ? "resolved" : msg.status;
      setMessages((m) => [...m, { id: nextId++, from: "bot", text, status: badge }]);
    },
  );

  useEffect(() => {
    logRef.current?.scrollTo(0, logRef.current.scrollHeight);
  }, [messages]);

  function report(text: string) {
    const trimmed = text.trim();
    if (!trimmed) return;
    setMessages((m) => [...m, { id: nextId++, from: "you", text: trimmed }]);
    send({ stream_id: STREAM_ID, text: trimmed });
    setInput("");
  }

  return (
    <div className="viewer">
      <section className="player" aria-label="live stream">
        <span className="player-badge">🔴 LIVE</span>
        <div className="player-title">FIFA World Cup Final</div>
        <div className="player-sub">MagentaTV · 1,240,591 watching</div>
      </section>

      <aside className="botpanel">
        <div className="bot-head">
          <span>💬 Support Bot</span>
          <span className={`dot dot-${status}`} title={status} />
        </div>

        <div className="bot-log" ref={logRef}>
          {messages.length === 0 && (
            <p className="bot-hint">Having trouble with the stream? Tell the bot below.</p>
          )}
          {messages.map((m) => (
            <div key={m.id} className={`bubble bubble-${m.from}`}>
              <span>{m.text}</span>
              {m.from === "bot" && m.status && (
                <span className={`badge badge-${m.status}`}>{m.status}</span>
              )}
            </div>
          ))}
        </div>

        <div className="quick">
          {QUICK.map((q) => (
            <button key={q} className="chip" onClick={() => report(q)}>
              {q}
            </button>
          ))}
        </div>

        <form
          className="bot-input"
          onSubmit={(e) => {
            e.preventDefault();
            report(input);
          }}
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Describe your issue…"
            aria-label="describe your issue"
          />
          <button type="submit" className="btn-primary">
            Send
          </button>
        </form>
      </aside>
    </div>
  );
}
