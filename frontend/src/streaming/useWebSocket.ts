import { useEffect, useRef, useState } from "react";

export type WsStatus = "connecting" | "open" | "closed";

/**
 * Typed WebSocket lifecycle hook. Opens on mount (and when `url` changes),
 * parses each frame as JSON into `T`, and closes on unmount. The message
 * callback is held in a ref so passing a fresh closure never reconnects.
 */
export function useWebSocket<T>(url: string, onMessage: (msg: T) => void) {
  const [status, setStatus] = useState<WsStatus>("connecting");
  const wsRef = useRef<WebSocket | null>(null);
  const onMessageRef = useRef(onMessage);
  onMessageRef.current = onMessage;

  useEffect(() => {
    const ws = new WebSocket(url);
    wsRef.current = ws;
    setStatus("connecting");
    ws.onopen = () => setStatus("open");
    ws.onclose = () => setStatus("closed");
    ws.onmessage = (event) => {
      try {
        onMessageRef.current(JSON.parse(event.data) as T);
      } catch {
        /* ignore malformed frames */
      }
    };
    return () => ws.close();
  }, [url]);

  function send(data: unknown): void {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data));
    }
  }

  return { status, send };
}
