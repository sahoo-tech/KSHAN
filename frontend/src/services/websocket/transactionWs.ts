import { useAuthStore } from '@/stores/authStore';

export interface WsTransactionMessage {
  event_id?: string;
  transaction_id?: string;
  seq_num?: number;
  event_type?: string;
  payload?: Record<string, unknown>;
  replayed?: boolean;
  created_at?: string;
  type?: string;
}

export type WsConnectionState = 'CONNECTING' | 'CONNECTED' | 'RECONNECTING' | 'DISCONNECTED';

function resolveWsUrl(transactionId: string, token: string, lastSeq: number): string {
  const configured = (import.meta.env.VITE_WS_BASE_URL as string | undefined)?.replace(/\/+$/, '');
  if (configured) {
    return `${configured}/api/v1/ws/transactions/${transactionId}?token=${encodeURIComponent(token)}&last_seq=${lastSeq}`;
  }
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${proto}//${window.location.host}/api/v1/ws/transactions/${transactionId}?token=${encodeURIComponent(token)}&last_seq=${lastSeq}`;
}

export class TransactionWebSocketClient {
  private transactionId: string;
  private lastSeq = 0;
  private seenSeqs = new Set<number>();
  private ws: WebSocket | null = null;
  private closedManually = false;
  private reconnectAttempts = 0;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private onEvent: (msg: WsTransactionMessage) => void;
  private onStateChange: (state: WsConnectionState) => void;

  constructor(
    transactionId: string,
    initialSeq: number,
    onEvent: (msg: WsTransactionMessage) => void,
    onStateChange: (state: WsConnectionState) => void
  ) {
    this.transactionId = transactionId;
    this.lastSeq = initialSeq;
    this.onEvent = onEvent;
    this.onStateChange = onStateChange;
  }

  connect(): void {
    const token = useAuthStore.getState().accessToken;
    if (!token) {
      this.onStateChange('DISCONNECTED');
      return;
    }

    this.closedManually = false;
    this.onStateChange(this.reconnectAttempts > 0 ? 'RECONNECTING' : 'CONNECTING');
    const url = resolveWsUrl(this.transactionId, token, this.lastSeq);
    this.ws = new WebSocket(url);

    this.ws.onopen = () => {
      this.reconnectAttempts = 0;
      this.onStateChange('CONNECTED');
      this.pingTimer = window.setInterval(() => {
        if (this.ws?.readyState === WebSocket.OPEN) {
          this.ws.send('ping');
        }
      }, 20_000);
    };

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data) as WsTransactionMessage;
        if (msg.type === 'pong') return;
        if (typeof msg.seq_num === 'number') {
          if (this.seenSeqs.has(msg.seq_num)) return;
          this.seenSeqs.add(msg.seq_num);
          if (msg.seq_num > this.lastSeq) {
            this.lastSeq = msg.seq_num;
          }
        }
        this.onEvent(msg);
      } catch {
        // Ignore malformed frame
      }
    };

    this.ws.onclose = () => {
      if (this.pingTimer) {
        window.clearInterval(this.pingTimer);
        this.pingTimer = null;
      }
      if (this.closedManually) {
        this.onStateChange('DISCONNECTED');
        return;
      }
      this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  private scheduleReconnect(): void {
    this.onStateChange('RECONNECTING');
    const delay = Math.min(15_000, 1000 * 2 ** Math.min(this.reconnectAttempts, 4));
    this.reconnectAttempts += 1;
    this.reconnectTimer = window.setTimeout(() => {
      this.connect();
    }, delay);
  }

  disconnect(): void {
    this.closedManually = true;
    if (this.reconnectTimer) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.pingTimer) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
    this.ws?.close();
    this.ws = null;
    this.onStateChange('DISCONNECTED');
  }
}
