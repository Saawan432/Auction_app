import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { WS_BASE_URL } from '@/services/api';
import { useAuthStore } from '@/store/useAuthStore';

export function useMarketplaceWebSocket() {
  const queryClient = useQueryClient();
  const [connected, setConnected] = useState(false);
  const retryRef = useRef(0);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let pingInterval: number | undefined;
    let reconnectTimer: number | undefined;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      ws = new WebSocket(`${WS_BASE_URL}/ws/marketplace`);

      ws.onopen = () => {
        setConnected(true);
        retryRef.current = 0;
        pingInterval = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 20000);
      };

      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data) as { type: string; auction_id?: string };
          if (data.type === 'bid_accepted' || data.type === 'auction_closed') {
            queryClient.invalidateQueries({ queryKey: ['auctions'] });
            if (data.auction_id) {
              queryClient.invalidateQueries({ queryKey: ['auction', data.auction_id] });
            }
          }
        } catch {
          // Ignore malformed frames
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (pingInterval) window.clearInterval(pingInterval);
        if (!disposed) {
          const delay = Math.min(10000, 1000 * Math.pow(2, retryRef.current));
          retryRef.current += 1;
          reconnectTimer = window.setTimeout(connect, delay);
        }
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      disposed = true;
      if (pingInterval) window.clearInterval(pingInterval);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [queryClient]);

  return { connected };
}

export function useNotificationsWebSocket() {
  const queryClient = useQueryClient();
  const accessToken = useAuthStore((s) => s.accessToken);
  const retryRef = useRef(0);

  useEffect(() => {
    if (!accessToken) return;

    let ws: WebSocket | null = null;
    let pingInterval: number | undefined;
    let reconnectTimer: number | undefined;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      ws = new WebSocket(`${WS_BASE_URL}/ws/notifications?token=${encodeURIComponent(accessToken)}`);

      ws.onopen = () => {
        retryRef.current = 0;
        pingInterval = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 20000);
      };

      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data) as { type: string };
          if (data.type === 'notification_created') {
            queryClient.invalidateQueries({ queryKey: ['notifications'] });
            queryClient.invalidateQueries({ queryKey: ['orders'] });
          }
        } catch {
          // Ignore malformed frames
        }
      };

      ws.onclose = (evt) => {
        if (pingInterval) window.clearInterval(pingInterval);
        if (!disposed && evt.code !== 4001) {
          const delay = Math.min(10000, 1000 * Math.pow(2, retryRef.current));
          retryRef.current += 1;
          reconnectTimer = window.setTimeout(connect, delay);
        }
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      disposed = true;
      if (pingInterval) window.clearInterval(pingInterval);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [accessToken, queryClient]);
}
