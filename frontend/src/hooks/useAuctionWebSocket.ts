import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { WS_BASE_URL } from '@/services/api';
import { AuctionDetail, Bid } from '@/types/api';

interface WSBidAcceptedEvent {
  type: 'bid_accepted';
  auction_id: string;
  bid: Bid;
  current_price: number;
  next_minimum_bid: number;
  bid_count: number;
  reserve_met: boolean;
  ends_at: string;
  anti_snipe_extended: boolean;
  server_time: string;
}

interface WSAuctionClosedEvent {
  type: 'auction_closed';
  auction_id: string;
  status: AuctionDetail['status'];
  winner_id?: string | null;
  final_price: number;
  server_time: string;
}

export function useAuctionWebSocket(auctionId: string | undefined) {
  const queryClient = useQueryClient();
  const [connected, setConnected] = useState(false);
  const [antiSnipeNotice, setAntiSnipeNotice] = useState(false);
  const retryRef = useRef(0);

  useEffect(() => {
    if (!auctionId) return;

    let ws: WebSocket | null = null;
    let pingInterval: number | undefined;
    let reconnectTimer: number | undefined;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      const url = `${WS_BASE_URL}/ws/auctions/${auctionId}`;
      ws = new WebSocket(url);

      ws.onopen = () => {
        setConnected(true);
        retryRef.current = 0;
        // Re-sync latest state on reconnect
        queryClient.invalidateQueries({ queryKey: ['auction', auctionId] });
        pingInterval = window.setInterval(() => {
          if (ws?.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 20000);
      };

      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data) as WSBidAcceptedEvent | WSAuctionClosedEvent | { type: string };
          if (data.type === 'bid_accepted') {
            const bidEvt = data as WSBidAcceptedEvent;
            if (bidEvt.anti_snipe_extended) {
              setAntiSnipeNotice(true);
              window.setTimeout(() => setAntiSnipeNotice(false), 6000);
            }
            queryClient.setQueryData<AuctionDetail>(['auction', auctionId], (prev) => {
              if (!prev) return prev;
              const dedupedBids = [bidEvt.bid, ...prev.bids.filter((b) => b.id !== bidEvt.bid.id).map((b) => ({ ...b, is_winning: false }))];
              return {
                ...prev,
                current_price: bidEvt.current_price,
                next_minimum_bid: bidEvt.next_minimum_bid,
                bid_count: bidEvt.bid_count,
                reserve_met: bidEvt.reserve_met,
                ends_at: bidEvt.ends_at,
                server_time: bidEvt.server_time,
                winner_id: bidEvt.bid.bidder_id,
                bids: dedupedBids,
              };
            });
            queryClient.invalidateQueries({ queryKey: ['auctions'] });
          } else if (data.type === 'auction_closed') {
            const closedEvt = data as WSAuctionClosedEvent;
            queryClient.setQueryData<AuctionDetail>(['auction', auctionId], (prev) =>
              prev ? { ...prev, status: closedEvt.status, winner_id: closedEvt.winner_id } : prev
            );
            queryClient.invalidateQueries({ queryKey: ['auctions'] });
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
  }, [auctionId, queryClient]);

  return { connected, antiSnipeNotice };
}
