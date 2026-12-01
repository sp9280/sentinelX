import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useAuthStore } from "../auth/useAuthStore";

const WS_BASE =
  import.meta.env.VITE_WS_BASE_URL ||
  `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws/v1`;

export function useWebSocketStream(channel, queryKeysToInvalidate = []) {
  const token = useAuthStore((s) => s.accessToken);
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!token) return;
    let ws;
    let reconnectTimer;
    let closedByCleanup = false;

    const connect = () => {
      ws = new WebSocket(`${WS_BASE}/${channel}?token=${encodeURIComponent(token)}`);
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type && !["connection.established", "pong", "heartbeat"].includes(msg.type)) {
            queryKeysToInvalidate.forEach((key) => {
              queryClient.invalidateQueries({ queryKey: [key] });
            });
          }
        } catch {
          // ignore malformed messages
        }
      };
      ws.onclose = () => {
        if (!closedByCleanup) {
          reconnectTimer = setTimeout(connect, 4000);
        }
      };
    };

    connect();
    return () => {
      closedByCleanup = true;
      clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, [token, channel]);
}
