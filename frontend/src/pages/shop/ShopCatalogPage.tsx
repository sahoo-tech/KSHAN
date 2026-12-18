import React, { useEffect, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Camera, CheckCircle2, ImagePlus, Plus, Search, Sparkles, Tag } from 'lucide-react';
import { useShopWorkspace } from '@/hooks/useShopWorkspace';
import { productsApi } from '@/services/api/endpoints';
import { kshanDb } from '@/services/storage/kshanDb';
import { NoShopNotice } from '@/components/feedback/NoShopNotice';
import {
  ArchitecturalPanel,
  EmptyState,
  FieldLabel,
  KshanButton,
  StatusPill,
  inputClass,
} from '@/components/ui/Primitives';
import { formatINR } from '@/utils/format';
import type { ProductRead, ProductResolveResponse } from '@/types/api';

export const ShopCatalogPage: React.FC = () => {
  const { activeShopId } = useShopWorkspace();
  const qc = useQueryClient();

  const [searchQ, setSearchQ] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [cachedFallback, setCachedFallback] = useState<ProductRead[]>([]);

  // Create Product Form
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState('');
  const [brand, setBrand] = useState('');
  const [category, setCategory] = useState('grains');
  const [unit, setUnit] = useState('kg');
  const [isLoose, setIsLoose] = useState(true);
  const [sellingPrice, setSellingPrice] = useState('');
  const [purchaseCost, setPurchaseCost] = useState('');
  const [sku, setSku] = useState('');
  const [barcode, setBarcode] = useState('');
  const [aliasesText, setAliasesText] = useState('');
  const [initialStock, setInitialStock] = useState('10');
  const [createErr, setCreateErr] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  // Edit / Alias / Image modal state
  const [editingProd, setEditingProd] = useState<ProductRead | null>(null);
  const [newAlias, setNewAlias] = useState('');
  const [editPrice, setEditPrice] = useState('');
  const [actionMessage, setActionMessage] = useState<string | null>(null);

  // Resolution / Camera Recognition Lab
  const [resolveInput, setResolveInput] = useState('');
  const [resolveMode, setResolveMode] = useState<'spoken' | 'barcode' | 'query'>('spoken');
  const [resolveResult, setResolveResult] = useState<ProductResolveResponse | null>(null);
  const [resolving, setResolving] = useState(false);
  const [confirmedProductId, setConfirmedProductId] = useState<string | null>(null);

  useEffect(() => {
    if (activeShopId) {
      kshanDb.getCachedProducts(activeShopId).then(setCachedFallback).catch(() => {});
    }
  }, [activeShopId]);

  const productsQuery = useQuery({
    queryKey: ['shop-products', activeShopId, searchQ, categoryFilter],
    queryFn: async () => {
      const res = await productsApi.list(activeShopId!, {
        q: searchQ || undefined,
        category: categoryFilter || undefined,
        limit: 100,
      });
      await kshanDb.cacheProducts(res.items);
      return res;
    },
    enabled: Boolean(activeShopId),
  });

  if (!activeShopId) {
    return <NoShopNotice />;
  }

  const products = productsQuery.data?.items ?? cachedFallback;

  const handleCreateProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateErr(null);
    setCreating(true);
    try {
      await productsApi.create(activeShopId, {
        name: name.trim(),
        brand: brand.trim() || null,
        category: category.trim() || 'general',
        unit: unit.trim() || 'piece',
        is_loose: isLoose,
        selling_price: sellingPrice || '0.00',
        purchase_cost: purchaseCost || '0.00',
        sku: sku.trim() || null,
        barcode: barcode.trim() || null,
        aliases: aliasesText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        initial_stock: initialStock || '0',
      });
      setName('');
      setBrand('');
      setSellingPrice('');
      setPurchaseCost('');
      setSku('');
      setBarcode('');
      setAliasesText('');
      setShowCreate(false);
      await qc.invalidateQueries({ queryKey: ['shop-products', activeShopId] });
      await qc.invalidateQueries({ queryKey: ['shop-inventory', activeShopId] });
    } catch (err: any) {
      setCreateErr(err?.message || 'Failed to create product.');
    } finally {
      setCreating(false);
    }
  };

  const handleResolveText = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resolveInput.trim()) return;
    setResolving(true);
    setConfirmedProductId(null);
    try {
      const res = await productsApi.resolve({
        shop_id: activeShopId,
        spoken_text: resolveMode === 'spoken' ? resolveInput : undefined,
        barcode: resolveMode === 'barcode' ? resolveInput : undefined,
        query_text: resolveMode === 'query' ? resolveInput : undefined,
      });
      setResolveResult(res);
    } catch (err: any) {
      setActionMessage(err?.message || 'Product resolution failed.');
    } finally {
      setResolving(false);
    }
  };

  const handleRecogniseImage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setResolving(true);
    setConfirmedProductId(null);
    try {
      const res = await productsApi.recogniseImage(activeShopId, file, resolveInput || undefined);
      setResolveResult(res);
    } catch (err: any) {
      setActionMessage(err?.message || 'Image recognition failed.');
    } finally {
      setResolving(false);
      e.target.value = '';
    }
  };

  const handleAddAlias = async () => {
    if (!editingProd || !newAlias.trim()) return;
    try {
      await productsApi.addAlias(activeShopId, editingProd.id, newAlias.trim());
      setNewAlias('');
      setActionMessage(`Added alias to ${editingProd.name}.`);
      await qc.invalidateQueries({ queryKey: ['shop-products', activeShopId] });
    } catch (err: any) {
      setActionMessage(err?.message || 'Failed to add alias.');
    }
  };

  const handleUpdatePrice = async () => {
    if (!editingProd || !editPrice.trim()) return;
    try {
      await productsApi.update(activeShopId, editingProd.id, { selling_price: editPrice.trim() });
      setActionMessage(`Updated selling price for ${editingProd.name}.`);
      setEditingProd(null);
      await qc.invalidateQueries({ queryKey: ['shop-products', activeShopId] });
    } catch (err: any) {
      setActionMessage(err?.message || 'Failed to update product.');
    }
  };

  const handleUploadProductImage = async (prod: ProductRead, file: File) => {
    try {
      await productsApi.uploadImage(activeShopId, prod.id, file);
      setActionMessage(`Enrolled visual signature image for ${prod.name}.`);
      await qc.invalidateQueries({ queryKey: ['shop-products', activeShopId] });
    } catch (err: any) {
      setActionMessage(err?.message || 'Image upload failed.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#20211F]/14 pb-4">
        <div>
          <p className="font-mono-num text-[11px] uppercase tracking-[0.2em] text-[#526B91]">
            Catalog & Product Intelligence
          </p>
          <h1 className="font-display text-3xl sm:text-4xl mt-1">Product Catalogue</h1>
        </div>
        <KshanButton variant="accent" onClick={() => setShowCreate((v) => !v)}>
          <Plus className="w-4 h-4" /> {showCreate ? 'Close Form' : 'New Product'}
        </KshanButton>
      </div>

      {actionMessage && (
        <div className="p-3 bg-[#89947D]/18 border border-[#89947D]/45 text-xs text-[#2F3A26] flex justify-between">
          <span>{actionMessage}</span>
          <button type="button" onClick={() => setActionMessage(null)} className="underline">
            Dismiss
          </button>
        </div>
      )}

      {/* Create Product Drawer */}
      {showCreate && (
        <ArchitecturalPanel eyebrow="Catalog Entry" title="Add Product to Store">
          <form onSubmit={handleCreateProduct} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <FieldLabel label="Product Name">
              <input value={name} onChange={(e) => setName(e.target.value)} className={inputClass} required placeholder="India Gate Basmati Rice" />
            </FieldLabel>
            <FieldLabel label="Brand">
              <input value={brand} onChange={(e) => setBrand(e.target.value)} className={inputClass} placeholder="India Gate" />
            </FieldLabel>
            <FieldLabel label="Category">
              <input value={category} onChange={(e) => setCategory(e.target.value)} className={inputClass} placeholder="grains" />
            </FieldLabel>
            <FieldLabel label="Unit">
              <input value={unit} onChange={(e) => setUnit(e.target.value)} className={inputClass} placeholder="kg / packet / piece" />
            </FieldLabel>
            <FieldLabel label="Selling Price (INR)">
              <input type="number" step="0.01" value={sellingPrice} onChange={(e) => setSellingPrice(e.target.value)} className={inputClass} required placeholder="120.00" />
            </FieldLabel>
            <FieldLabel label="Purchase Cost (INR)">
              <input type="number" step="0.01" value={purchaseCost} onChange={(e) => setPurchaseCost(e.target.value)} className={inputClass} placeholder="95.00" />
            </FieldLabel>
            <FieldLabel label="Initial Stock">
              <input type="number" step="0.001" value={initialStock} onChange={(e) => setInitialStock(e.target.value)} className={inputClass} />
            </FieldLabel>
            <FieldLabel label="SKU / Barcode" hint="Optional">
              <div className="grid grid-cols-2 gap-2">
                <input value={sku} onChange={(e) => setSku(e.target.value)} className={inputClass} placeholder="SKU" />
                <input value={barcode} onChange={(e) => setBarcode(e.target.value)} className={inputClass} placeholder="Barcode" />
              </div>
            </FieldLabel>
            <FieldLabel label="Local Aliases" hint="Comma-separated">
              <input value={aliasesText} onChange={(e) => setAliasesText(e.target.value)} className={inputClass} placeholder="chawal, basmati chawal" />
            </FieldLabel>
            <div className="sm:col-span-2 lg:col-span-3 flex flex-wrap items-center justify-between gap-4 pt-2">
              <label className="inline-flex items-center gap-2 text-sm cursor-pointer">
                <input type="checkbox" checked={isLoose} onChange={(e) => setIsLoose(e.target.checked)} />
                Supports loose / fractional quantities (e.g. 0.5 kg)
              </label>
              <KshanButton type="submit" variant="primary" disabled={creating}>
                {creating ? 'Saving…' : 'Save Product'}
              </KshanButton>
            </div>
            {createErr && <p className="text-xs text-[#9E3F33] sm:col-span-3">{createErr}</p>}
          </form>
        </ArchitecturalPanel>
      )}

      {/* Intelligent Product Resolution & Camera Recognition */}
      <ArchitecturalPanel
        eyebrow="Multi-Input Product Resolution"
        title="Resolve by Spoken Hinglish, Barcode, or Camera"
      >
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <form onSubmit={handleResolveText} className="lg:col-span-7 space-y-3">
            <div className="flex flex-wrap gap-2">
              {(['spoken', 'query', 'barcode'] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setResolveMode(m)}
                  className={`px-3 py-1.5 text-xs font-mono-num uppercase border cursor-pointer ${
                    resolveMode === m
                      ? 'bg-[#20211F] text-[#F3F0E8] border-[#20211F]'
                      : 'bg-[#F3F0E8] border-[#20211F]/20'
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
            <div className="flex gap-2">
              <input
                value={resolveInput}
                onChange={(e) => setResolveInput(e.target.value)}
                placeholder={
                  resolveMode === 'spoken'
                    ? 'Try: "do kilo basmati chawal dena"'
                    : resolveMode === 'barcode'
                    ? 'Enter barcode / EAN'
                    : 'Search product text'
                }
                className={inputClass}
              />
              <KshanButton type="submit" variant="primary" disabled={resolving}>
                <Sparkles className="w-4 h-4" /> Resolve
              </KshanButton>
            </div>
          </form>

          <div className="lg:col-span-5 flex flex-col justify-end">
            <label className="block text-xs font-semibold uppercase tracking-wider text-[#30312E] mb-1.5">
              Camera / Photo Recognition
            </label>
            <label className="flex items-center justify-center gap-2 min-h-[44px] px-4 bg-[#F3F0E8] border border-dashed border-[#20211F]/35 hover:border-[#C56C45] cursor-pointer text-sm">
              <Camera className="w-4 h-4 text-[#C56C45]" />
              <span>Upload or Capture Product Photo</span>
              <input type="file" accept="image/*" capture="environment" className="hidden" onChange={handleRecogniseImage} />
            </label>
          </div>
        </div>

        {resolveResult && (
          <div className="mt-4 pt-4 border-t border-[#20211F]/12 space-y-3">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <StatusPill status={resolveResult.resolution_status} />
              {resolveResult.parsed_quantity != null && (
                <span className="font-mono-num px-2 py-0.5 bg-[#EAE5D9]">
                  Parsed Qty: {resolveResult.parsed_quantity} {resolveResult.parsed_unit || ''}
                </span>
              )}
              {resolveResult.requires_confirmation && (
                <span className="text-[#8B3E1E] font-medium">
                  Human confirmation required before committing to basket.
                </span>
              )}
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {resolveResult.candidates.map((cand) => (
                <div
                  key={cand.product_id}
                  className={`p-3 border flex items-center justify-between gap-3 ${
                    confirmedProductId === cand.product_id
                      ? 'bg-[#89947D]/18 border-[#89947D]'
                      : 'bg-[#F3F0E8] border-[#20211F]/14'
                  }`}
                >
                  <div>
                    <div className="text-sm font-semibold">{cand.name}</div>
                    <div className="font-mono-num text-[11px] text-[#30312E]/75">
                      {formatINR(cand.selling_price)} / {cand.unit} · conf {(cand.confidence * 100).toFixed(0)}%
                    </div>
                  </div>
                  <KshanButton
                    size="sm"
                    variant={confirmedProductId === cand.product_id ? 'primary' : 'secondary'}
                    onClick={() => setConfirmedProductId(cand.product_id)}
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    {confirmedProductId === cand.product_id ? 'Confirmed' : 'Confirm'}
                  </KshanButton>
                </div>
              ))}
            </div>
          </div>
        )}
      </ArchitecturalPanel>

      {/* Catalog Search & List */}
      <ArchitecturalPanel
        eyebrow="Store Inventory Catalogue"
        title={`Products (${products.length})`}
        action={
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search className="w-4 h-4 absolute left-3 top-3 text-[#30312E]/50" />
              <input
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="Search name, SKU, barcode"
                className={`${inputClass} pl-9 w-56`}
              />
            </div>
            <input
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              placeholder="Category filter"
              className={`${inputClass} w-36`}
            />
          </div>
        }
      >
        {products.length === 0 ? (
          <EmptyState
            title="No products in catalog yet"
            description="Create your first product with unit rules, aliases, and opening stock."
            action={
              <KshanButton variant="accent" onClick={() => setShowCreate(true)}>
                <Plus className="w-4 h-4" /> Add Product
              </KshanButton>
            }
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {products.map((prod) => (
              <div key={prod.id} className="bg-[#F3F0E8] border border-[#20211F]/14 p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="font-mono-num text-[10px] uppercase tracking-wider text-[#526B91]">
                        {prod.category} {prod.is_loose ? '· LOOSE' : ''}
                      </span>
                      <h3 className="text-base font-semibold text-[#20211F] mt-0.5">{prod.name}</h3>
                    </div>
                    <span className="font-mono-num text-sm font-semibold text-[#20211F]">
                      {formatINR(prod.selling_price)}/{prod.unit}
                    </span>
                  </div>
                  {(prod.sku || prod.barcode) && (
                    <p className="font-mono-num text-[11px] text-[#30312E]/70 mt-1">
                      {prod.sku ? `SKU: ${prod.sku} ` : ''}
                      {prod.barcode ? `BAR: ${prod.barcode}` : ''}
                    </p>
                  )}
                  {prod.aliases.length > 0 && (
                    <div className="flex flex-wrap gap-1 mt-2">
                      {prod.aliases.map((al) => (
                        <span key={al.id} className="px-2 py-0.5 bg-[#FAF8F3] border border-[#20211F]/12 text-[11px]">
                          {al.alias_text}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-3 border-t border-[#20211F]/10 flex items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setEditingProd(prod);
                      setEditPrice(prod.selling_price);
                    }}
                    className="text-xs font-medium text-[#526B91] hover:underline inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Tag className="w-3.5 h-3.5" /> Edit / Alias
                  </button>

                  <label className="text-xs font-medium text-[#C56C45] hover:underline inline-flex items-center gap-1 cursor-pointer">
                    <ImagePlus className="w-3.5 h-3.5" /> Enroll Photo
                    <input
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleUploadProductImage(prod, f);
                        e.target.value = '';
                      }}
                    />
                  </label>
                </div>
              </div>
            ))}
          </div>
        )}
      </ArchitecturalPanel>

      {/* Edit Price & Alias Drawer */}
      {editingProd && (
        <div className="fixed inset-0 z-50 bg-[#20211F]/55 flex items-center justify-center p-4">
          <div className="bg-[#FAF8F3] border border-[#20211F]/25 max-w-md w-full p-6 space-y-4">
            <h2 className="font-display text-2xl">{editingProd.name}</h2>
            <FieldLabel label="Update Selling Price (INR)">
              <div className="flex gap-2">
                <input value={editPrice} onChange={(e) => setEditPrice(e.target.value)} className={inputClass} />
                <KshanButton variant="primary" onClick={handleUpdatePrice}>
                  Save
                </KshanButton>
              </div>
            </FieldLabel>
            <FieldLabel label="Add Local Alias">
              <div className="flex gap-2">
                <input value={newAlias} onChange={(e) => setNewAlias(e.target.value)} placeholder="e.g. basmati" className={inputClass} />
                <KshanButton variant="secondary" onClick={handleAddAlias}>
                  Add
                </KshanButton>
              </div>
            </FieldLabel>
            <div className="flex justify-end pt-2">
              <KshanButton variant="ghost" onClick={() => setEditingProd(null)}>
                Close
              </KshanButton>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
