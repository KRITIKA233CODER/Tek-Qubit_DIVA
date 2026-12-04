'use client';
import React, { createContext, useContext, useEffect, useRef, useState, useCallback } from 'react';

const WS_URL = (process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000')
  .replace('http://', 'ws://')
  .replace('https://', 'wss://') + '/ws/events';

export type RealtimeEvent = {
  type: string;
  data: Record<string, unknown>;
  role?: string;
  timestamp: string;
};

type RealtimeContextType = {
  connected: boolean;
  lastEvent: RealtimeEvent | null;
  events: RealtimeEvent[];
  subscribe: (types: string[], cb: (e: RealtimeEvent) => void) => () => void;
};

const RealtimeContext = createContext<RealtimeContextType>({
  connected: false,
  lastEvent: null,
  events: [],
  subscribe: () => () => {},
});

export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const [connected, setConnected] = useState(false);
  const [lastEvent, setLastEvent] = useState<RealtimeEvent | null>(null);
  const [events, setEvents] = useState<RealtimeEvent[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const listenersRef = useRef<Map<string, Set<(e: RealtimeEvent) => void>>>(new Map());
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) return;

    try {
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      };

      ws.onmessage = (msg) => {
        try {
          const event: RealtimeEvent = JSON.parse(msg.data as string);
          setLastEvent(event);
          setEvents(prev => [event, ...prev].slice(0, 100));

          // Dispatch to type-specific subscribers
          const listeners = listenersRef.current.get(event.type);
          if (listeners) listeners.forEach(cb => cb(event));

          // Wildcard subscribers
          const wildcards = listenersRef.current.get('*');
          if (wildcards) wildcards.forEach(cb => cb(event));
        } catch {
          // ignore parse errors
        }
      };

      ws.onclose = () => {
        setConnected(false);
        // Reconnect after 3s
        reconnectTimer.current = setTimeout(connect, 3000);
      };

      ws.onerror = () => {
        ws.close();
      };
    } catch {
      reconnectTimer.current = setTimeout(connect, 3000);
    }
  }, []);

  useEffect(() => {
    connect();
    return () => {
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  const subscribe = useCallback((types: string[], cb: (e: RealtimeEvent) => void) => {
    types.forEach(type => {
      if (!listenersRef.current.has(type)) {
        listenersRef.current.set(type, new Set());
      }
      listenersRef.current.get(type)!.add(cb);
    });
    return () => {
      types.forEach(type => listenersRef.current.get(type)?.delete(cb));
    };
  }, []);

  return (
    <RealtimeContext.Provider value={{ connected, lastEvent, events, subscribe }}>
      {children}
    </RealtimeContext.Provider>
  );
}

export function useRealtime() {
  return useContext(RealtimeContext);
}

export function useRealtimeEvent(types: string[], cb: (e: RealtimeEvent) => void) {
  const { subscribe } = useRealtime();
  const cbRef = useRef(cb);
  cbRef.current = cb;

  useEffect(() => {
    return subscribe(types, (e) => cbRef.current(e));
  }, [subscribe, types.join(',')]); // eslint-disable-line
}
