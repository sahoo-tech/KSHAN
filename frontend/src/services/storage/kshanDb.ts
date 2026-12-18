import { openDB, type DBSchema, type IDBPDatabase } from 'idb';
import type { ProductRead, ShopRead } from '@/types/api';

export type IndexedEntityKind =
  | 'transaction'
  | 'payment'
  | 'purchase_order'
  | 'shipment'
  | 'invoice'
  | 'delivery'
  | 'return';

export interface IndexedEntityRecord {
  key: string; // `${kind}:${id}`
  kind: IndexedEntityKind;
  id: string;
  shopId: string;
  label: string;
  status?: string;
  updatedAt: string;
  meta?: Record<string, unknown>;
}

export interface QueuedOfflineOp {
  operation_id: string;
  transaction_id: string;
  sequence_num: number;
  op_type: 'ADD_ITEM' | 'UPDATE_ITEM' | 'APPROVE' | 'ATTEST';
  expected_version: number;
  payload: Record<string, unknown>;
  created_at: string;
  sync_state: 'SAVED_LOCALLY' | 'PENDING_SYNC' | 'CONFLICT' | 'SYNCED';
  detail?: string;
}

interface KshanDBSchema extends DBSchema {
  shops: {
    key: string;
    value: ShopRead & { savedAt: string };
  };
  products: {
    key: string; // `${shop_id}:${id}`
    value: ProductRead & { cachedAt: string };
    indexes: { 'by-shop': string };
  };
  entityIndex: {
    key: string;
    value: IndexedEntityRecord;
    indexes: { 'by-kind': IndexedEntityKind; 'by-shop': string };
  };
  offlineOps: {
    key: string;
    value: QueuedOfflineOp;
    indexes: { 'by-tx': string };
  };
}

let dbPromise: Promise<IDBPDatabase<KshanDBSchema>> | null = null;

function getDb() {
  if (!dbPromise) {
    dbPromise = openDB<KshanDBSchema>('kshan-os-v1', 1, {
      upgrade(db) {
        db.createObjectStore('shops', { keyPath: 'id' });
        const prodStore = db.createObjectStore('products', { keyPath: 'id' });
        prodStore.createIndex('by-shop', 'shop_id');
        const idxStore = db.createObjectStore('entityIndex', { keyPath: 'key' });
        idxStore.createIndex('by-kind', 'kind');
        idxStore.createIndex('by-shop', 'shopId');
        const opsStore = db.createObjectStore('offlineOps', { keyPath: 'operation_id' });
        opsStore.createIndex('by-tx', 'transaction_id');
      },
    });
  }
  return dbPromise;
}

export const kshanDb = {
  async saveShop(shop: ShopRead): Promise<void> {
    const db = await getDb();
    await db.put('shops', { ...shop, savedAt: new Date().toISOString() });
  },

  async listShops(): Promise<ShopRead[]> {
    const db = await getDb();
    return db.getAll('shops');
  },

  async cacheProducts(products: ProductRead[]): Promise<void> {
    const db = await getDb();
    const tx = db.transaction('products', 'readwrite');
    const now = new Date().toISOString();
    for (const p of products) {
      await tx.store.put({ ...p, cachedAt: now });
    }
    await tx.done;
  },

  async getCachedProducts(shopId: string): Promise<ProductRead[]> {
    const db = await getDb();
    return db.getAllFromIndex('products', 'by-shop', shopId);
  },

  async indexEntity(record: Omit<IndexedEntityRecord, 'key' | 'updatedAt'>): Promise<void> {
    const db = await getDb();
    await db.put('entityIndex', {
      ...record,
      key: `${record.kind}:${record.id}`,
      updatedAt: new Date().toISOString(),
    });
  },

  async listEntities(kind: IndexedEntityKind, shopId?: string): Promise<IndexedEntityRecord[]> {
    const db = await getDb();
    const items = await db.getAllFromIndex('entityIndex', 'by-kind', kind);
    return items
      .filter((item) => (!shopId ? true : item.shopId === shopId))
      .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
  },

  async enqueueOfflineOp(op: Omit<QueuedOfflineOp, 'created_at' | 'sync_state'>): Promise<QueuedOfflineOp> {
    const db = await getDb();
    const record: QueuedOfflineOp = {
      ...op,
      created_at: new Date().toISOString(),
      sync_state: 'SAVED_LOCALLY',
    };
    await db.put('offlineOps', record);
    return record;
  },

  async listOfflineOps(transactionId?: string): Promise<QueuedOfflineOp[]> {
    const db = await getDb();
    const ops = transactionId
      ? await db.getAllFromIndex('offlineOps', 'by-tx', transactionId)
      : await db.getAll('offlineOps');
    return ops.sort((a, b) => a.sequence_num - b.sequence_num);
  },

  async updateOfflineOpState(
    operationId: string,
    syncState: QueuedOfflineOp['sync_state'],
    detail?: string
  ): Promise<void> {
    const db = await getDb();
    const existing = await db.get('offlineOps', operationId);
    if (!existing) return;
    await db.put('offlineOps', { ...existing, sync_state: syncState, detail });
  },

  async removeOfflineOp(operationId: string): Promise<void> {
    const db = await getDb();
    await db.delete('offlineOps', operationId);
  },
};
