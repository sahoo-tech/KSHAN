import { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { paymentsApi, transactionsApi } from '@/services/api/endpoints';
import {
  TransactionWebSocketClient,
  type WsConnectionState,
  type WsTransactionMessage,
} from '@/services/websocket/transactionWs';
import { kshanDb, type QueuedOfflineOp } from '@/services/storage/kshanDb';
import { useAuthStore } from '@/stores/authStore';
import { useNetworkStatus } from '@/hooks/useNetworkStatus';
import { formatINR } from '@/utils/format';
import type { PaymentMethod, PaymentRead, TransactionRead } from '@/types/api';

/**
 * Shared real-time + offline-safe hook for a transaction lifecycle.
 * Used by both ShopkeeperTransactionWorkbench and CustomerCart / Checkout / OrderDetails
 * so domain sync, optimistic concurrency (409), WebSocket replay, and IndexedDB queuing
 * share one authoritative path.
 */
export function useTransactionSync(transactionId: string | undefined) {
  const qc = useQueryClient();
  const deviceId = useAuthStore((s) => s.deviceId);
  const { online } = useNetworkStatus();

  const [wsState, setWsState] = useState<WsConnectionState>('DISCONNECTED');
  const [liveEvents, setLiveEvents] = useState<WsTransactionMessage[]>([]);
  const wsRef = useRef<TransactionWebSocketClient | null>(null);
  const [offlineOps, setOfflineOps] = useState<QueuedOfflineOp[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const txQuery = useQuery({
    queryKey: ['transaction', transactionId],
    queryFn: async (): Promise<TransactionRead> => {
      const tx = await transactionsApi.get(transactionId!);
      await kshanDb.indexEntity({
        kind: 'transaction',
        id: tx.id,
        shopId: tx.shop_id,
        label: `${tx.fulfillment_type} · ${formatINR(tx.total_amount, tx.currency)}`,
        status: tx.state,
      });
      return tx;
    },
    enabled: Boolean(transactionId),
    retry: 1,
  });

  const tx = txQuery.data;

  const paymentQuery = useQuery({
    queryKey: ['transaction-payment', transactionId],
    queryFn: async (): Promise<PaymentRead | null> => {
      try {
        return await paymentsApi.getForTransaction(transactionId!);
      } catch (err: any) {
        if (err?.status === 404) return null;
        throw err;
      }
    },
    enabled: Boolean(transactionId && tx),
    retry: false,
  });

  useEffect(() => {
    if (!transactionId) return;
    kshanDb.listOfflineOps(transactionId).then(setOfflineOps);
  }, [transactionId]);

  useEffect(() => {
    if (!transactionId || !tx || !online) return;
    const client = new TransactionWebSocketClient(
      transactionId,
      tx.last_event_seq || 0,
      (msg) => {
        setLiveEvents((prev) => [msg, ...prev].slice(0, 30));
        qc.invalidateQueries({ queryKey: ['transaction', transactionId] });
        qc.invalidateQueries({ queryKey: ['transaction-events', transactionId] });
        qc.invalidateQueries({ queryKey: ['transaction-payment', transactionId] });
        qc.invalidateQueries({ queryKey: ['customer-orders'] });
        qc.invalidateQueries({ queryKey: ['shop-transactions'] });
      },
      setWsState
    );
    wsRef.current = client;
    client.connect();
    return () => {
      client.disconnect();
      wsRef.current = null;
    };
  }, [transactionId, online, Boolean(tx), qc]);

  const refreshAll = async () => {
    if (!transactionId) return;
    setError(null);
    await Promise.all([
      qc.invalidateQueries({ queryKey: ['transaction', transactionId] }),
      qc.invalidateQueries({ queryKey: ['transaction-events', transactionId] }),
      qc.invalidateQueries({ queryKey: ['transaction-payment', transactionId] }),
      qc.invalidateQueries({ queryKey: ['customer-orders'] }),
      qc.invalidateQueries({ queryKey: ['customer-order-summary', transactionId] }),
      qc.invalidateQueries({ queryKey: ['delivery-track-customer'] }),
    ]);
  };

  const runAction = async (fn: () => Promise<void>) => {
    setError(null);
    setNotice(null);
    setBusy(true);
    try {
      await fn();
      await refreshAll();
    } catch (err: any) {
      if (err?.status === 409) {
        setError(`Basket updated elsewhere (${err.message}). Synced latest state from server.`);
        await refreshAll();
      } else {
        setError(err?.message || 'Operation failed.');
      }
    } finally {
      setBusy(false);
    }
  };

  const addItem = async (productId: string, quantity: string) => {
    if (!tx) return;
    if (!online) {
      const nextSeq = (offlineOps[offlineOps.length - 1]?.sequence_num || 0) + 1;
      await kshanDb.enqueueOfflineOp({
        operation_id: `op-${crypto.randomUUID().slice(0, 12)}`,
        transaction_id: tx.id,
        sequence_num: nextSeq,
        op_type: 'ADD_ITEM',
        expected_version: tx.current_version,
        payload: { product_id: productId, quantity },
      });
      setOfflineOps(await kshanDb.listOfflineOps(tx.id));
      setNotice('Saved offline. Will sync when connection returns.');
      return;
    }

    await runAction(async () => {
      await transactionsApi.addItem(tx.id, {
        expected_version: tx.current_version,
        product_id: productId,
        quantity,
        device_id: deviceId,
      });
      setNotice('Basket updated.');
    });
  };

  const updateItemQty = async (itemId: string, nextQty: number) => {
    if (!tx || nextQty <= 0) return;
    await runAction(async () => {
      await transactionsApi.updateItem(tx.id, itemId, {
        expected_version: tx.current_version,
        quantity: nextQty.toFixed(3),
        device_id: deviceId,
      });
    });
  };

  const syncOfflineQueue = async () => {
    if (!tx) return;
    const pending = offlineOps.filter((o) => o.sync_state !== 'SYNCED');
    if (pending.length === 0) return;
    await runAction(async () => {
      const res = await transactionsApi.syncOffline(tx.id, {
        device_id: deviceId,
        operations: pending.map((op) => ({
          operation_id: op.operation_id,
          sequence_num: op.sequence_num,
          op_type: op.op_type,
          expected_version: op.expected_version,
          payload: op.payload,
        })),
      });
      for (const r of res.results) {
        await kshanDb.updateOfflineOpState(
          r.operation_id,
          r.status === 'CONFLICT' ? 'CONFLICT' : 'SYNCED',
          r.detail
        );
      }
      setOfflineOps(await kshanDb.listOfflineOps(tx.id));
      setNotice(`Synchronized ${res.results.length} queued operation(s).`);
    });
  };

  const initiatePayment = async (components: Array<{ method: PaymentMethod; amount: string }>) => {
    if (!tx || components.length === 0) return null;
    let created: PaymentRead | null = null;
    await runAction(async () => {
      created = await paymentsApi.initiate({
        transaction_id: tx.id,
        components,
      });
      await kshanDb.indexEntity({
        kind: 'payment',
        id: created.id,
        shopId: tx.shop_id,
        label: `Pay ${formatINR(created.total_due, created.currency)}`,
        status: created.status,
      });
    });
    return created;
  };

  return {
    tx,
    txQuery,
    payment: paymentQuery.data || null,
    paymentQuery,
    deviceId,
    online,
    wsState,
    liveEvents,
    offlineOps,
    notice,
    setNotice,
    error,
    setError,
    busy,
    refreshAll,
    runAction,
    addItem,
    updateItemQty,
    syncOfflineQueue,
    initiatePayment,
  };
}
