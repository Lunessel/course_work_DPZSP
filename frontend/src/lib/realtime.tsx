"use client";

import { createContext, useContext, useEffect, useRef, useState } from "react";
import { useAuth } from "@/lib/auth";
import type { OrderStatus } from "@/lib/types";

export interface OrderStatusMessage {
  type: "order_status";
  order_id: number;
  status: OrderStatus;
  notification: { id: number; text: string } | null;
}

/** null means "the connection was (re)opened": data may have changed meanwhile, re-read it. */
type Listener = (message: OrderStatusMessage | null) => void;

interface Realtime {
  subscribe: (listener: Listener) => () => void;
}

const RealtimeContext = createContext<Realtime | null>(null);

// Next.js rewrites do not proxy WebSockets, so the browser talks to the API directly.
function socketUrl(): string {
  if (process.env.NEXT_PUBLIC_WS_URL) return process.env.NEXT_PUBLIC_WS_URL;
  const scheme = window.location.protocol === "https:" ? "wss" : "ws";
  return `${scheme}://${window.location.hostname}:8000/api/v1/ws`;
}

const MIN_DELAY_MS = 1_000;
const MAX_DELAY_MS = 30_000;

export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const listeners = useRef(new Set<Listener>());
  const [realtime] = useState<Realtime>(() => ({
    subscribe(listener) {
      listeners.current.add(listener);
      return () => listeners.current.delete(listener);
    },
  }));

  const userId = user?.id;
  useEffect(() => {
    if (userId === undefined) return;
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let delay = MIN_DELAY_MS;
    let stopped = false;
    let opened = false;

    const emit = (message: OrderStatusMessage | null) => listeners.current.forEach((listener) => listener(message));

    function connect() {
      socket = new WebSocket(socketUrl());
      socket.onopen = () => {
        delay = MIN_DELAY_MS;
        // The first connection needs no refresh: pages have just loaded their data.
        if (opened) emit(null);
        opened = true;
      };
      socket.onmessage = (event) => {
        try {
          emit(JSON.parse(event.data) as OrderStatusMessage);
        } catch {
          // ignore malformed messages
        }
      };
      socket.onclose = () => {
        if (stopped) return;
        timer = setTimeout(connect, delay);
        delay = Math.min(delay * 2, MAX_DELAY_MS);
      };
    }

    connect();
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket?.close();
    };
  }, [userId]);

  return <RealtimeContext.Provider value={realtime}>{children}</RealtimeContext.Provider>;
}

/** Calls `onChange` for every pushed order update and after every reconnect. */
export function useOrderUpdates(onChange: Listener) {
  const context = useContext(RealtimeContext);
  if (!context) throw new Error("useOrderUpdates must be used inside RealtimeProvider");
  const latest = useRef(onChange);
  useEffect(() => {
    latest.current = onChange;
  });
  useEffect(() => context.subscribe((message) => latest.current(message)), [context]);
}
