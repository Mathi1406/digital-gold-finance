import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { LayoutGrid, List, Pencil, Plus, Trash2 } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useAuth } from '@/contexts/AuthContext';
import { useToast } from '@/contexts/ToastContext';
import type { PaginatedResponse, Product } from '@/types';
import { PageHeader } from '@/components/ui/PageHeader';
import { FilterPanel } from '@/components/ui/FilterPanel';
import { SearchInput } from '@/components/ui/SearchInput';
import { StatusBadge } from '@/components/ui/StatusBadge';
import { ExportMenu } from '@/components/ui/ExportMenu';
import { FormDialog } from '@/components/ui/FormDialog';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { LoadingSkeleton } from '@/components/ui/LoadingSkeleton';
import { Pagination } from '@/components/ui/Pagination';
import { formatGrams, formatINR, getApiErrorMessage } from '@/utils/format';

const CATEGORIES = ['Gold Rings', 'Gold Chains', 'Gold Earrings', 'Gold Bangles', 'Gold Necklaces', 'Gold Coins', 'Silver Items'];

function ProductImage({ product, compact = false }: { product: Product; compact?: boolean }) {
  const legacySeedImage = product.image_url?.startsWith('data:image/svg+xml;base64,') ?? false;
  const hasUploadedImage = Boolean(product.image_url && !legacySeedImage);
  const category = (product.category + ' ' + product.name).toLowerCase();
  const metalColor = product.metal_type.toLowerCase() === 'silver' || product.purity === 'Silver' ? '#CBD5E1' : '#C6A15B';
  const isRing = category.includes('ring');
  const isNecklace = category.includes('necklace') || category.includes('haram');
  const isChain = category.includes('chain');
  const isEarring = category.includes('earring') || category.includes('jhumka');
  const isBangle = category.includes('bangle') || category.includes('kada');
  const isCoin = category.includes('coin') || category.includes('bullion');
  const isSilverItem = product.metal_type.toLowerCase() === 'silver' || product.purity === 'Silver';

  return (
    <div className={compact ? 'h-12 w-12 shrink-0 overflow-hidden rounded-lg bg-navy' : 'h-36 w-full overflow-hidden bg-navy'}>
      {hasUploadedImage ? (
        <img src={product.image_url} alt={product.name} className="h-full w-full object-cover" />
      ) : (
        <svg viewBox="0 0 320 220" role="img" aria-label={product.name} className="h-full w-full">
          <defs>
            <linearGradient id={'metal-' + product.id} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#F8E7B0" />
              <stop offset="50%" stopColor={metalColor} />
              <stop offset="100%" stopColor="#8B6A32" />
            </linearGradient>
          </defs>
          <rect width="320" height="220" fill="#101B2D" />
          <circle cx="160" cy="96" r="76" fill="#FFFFFF" opacity="0.035" />
          <g stroke={'url(#metal-' + product.id + ')'} fill="none" strokeLinecap="round" strokeLinejoin="round">
            {isRing && (
              <g>
                <ellipse cx="160" cy="104" rx="39" ry="27" strokeWidth="12" transform="rotate(-18 160 104)" />
                <path d="M145 66 L160 42 L175 66 L160 78 Z" fill={metalColor} strokeWidth="3" />
                <path d="M151 65 L160 53 L169 65" stroke="#FFF4D6" strokeWidth="2" />
              </g>
            )}
            {isNecklace && (
              <g>
                <path d="M91 48 C93 119 119 139 160 151 C201 139 227 119 229 48" strokeWidth="8" />
                <path d="M146 143 L160 166 L174 143 L160 127 Z" fill={metalColor} strokeWidth="3" />
                <circle cx="160" cy="174" r="5" fill="#FFF4D6" stroke="none" />
              </g>
            )}
            {isChain && !isNecklace && (
              <g>
                <path d="M90 58 C105 137 133 151 160 151 C187 151 215 137 230 58" strokeWidth="7" />
                <path d="M103 74 C122 112 138 126 160 126 C182 126 198 112 217 74" strokeWidth="4" />
                <circle cx="160" cy="151" r="8" fill={metalColor} strokeWidth="2" />
              </g>
            )}
            {isEarring && (
              <g>
                <path d="M115 53 L115 76 M205 53 L205 76" strokeWidth="5" />
                <circle cx="115" cy="91" r="13" strokeWidth="6" />
                <circle cx="205" cy="91" r="13" strokeWidth="6" />
                <path d="M115 106 L115 132 L128 145 L141 132 L141 106" strokeWidth="5" />
                <path d="M179 106 L179 132 L192 145 L205 132 L205 106" strokeWidth="5" />
              </g>
            )}
            {isBangle && (
              <g>
                <ellipse cx="142" cy="100" rx="35" ry="51" strokeWidth="10" transform="rotate(-18 142 100)" />
                <ellipse cx="181" cy="100" rx="35" ry="51" strokeWidth="10" transform="rotate(18 181 100)" />
              </g>
            )}
            {isCoin && (
              <g>
                <circle cx="160" cy="98" r="54" strokeWidth="10" />
                <circle cx="160" cy="98" r="42" strokeWidth="3" />
                <path d="M160 64 L169 88 L194 89 L174 104 L181 128 L160 114 L139 128 L146 104 L126 89 L151 88 Z" fill={metalColor} strokeWidth="2" />
              </g>
            )}
            {isSilverItem && !isCoin && (
              <g>
                <path d="M98 82 L222 82 L209 139 L111 139 Z" fill={metalColor} fillOpacity="0.25" strokeWidth="7" />
                <path d="M111 94 L209 94 M116 127 L204 127" strokeWidth="3" />
                <path d="M142 105 L160 96 L178 105 L160 119 Z" fill={metalColor} strokeWidth="2" />
              </g>
            )}
            {!isRing && !isNecklace && !isChain && !isEarring && !isBangle && !isCoin && !isSilverItem && (
              <g>
                <path d="M160 47 L190 83 L160 132 L130 83 Z" fill={metalColor} fillOpacity="0.35" strokeWidth="6" />
                <path d="M130 83 L190 83 M160 47 L160 132" strokeWidth="3" />
              </g>
            )}
          </g>
          {!compact && <text x="160" y="190" textAnchor="middle" fill="#F7F6F2" fontFamily="Georgia,serif" fontSize="13">{product.category}</text>}
        </svg>
      )}
    </div>
  );
}

export function ProductsPage() {
  const { hasPermission } = useAuth();
  const { toast } = useToast();
  const qc = useQueryClient();

  const [view, setView] = useState<'gallery' | 'table'>('gallery');
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const [purity, setPurity] = useState('');
  const [page, setPage] = useState(1);

  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Product | null>(null);

  const [form, setForm] = useState({
    name: '',
    category: 'Gold Rings',
    metal_type: 'Gold',
    purity: '22K',
    gross_weight: '5.0000',
    net_weight: '5.0000',
    stone_weight: '0.0000',
    making_charges: '3500.00',
    wastage_percentage: '6.00',
    availability_status: 'In Stock',
    description: '',
  });

  const canWrite = hasPermission('products:write');
  const canDelete = hasPermission('products:delete');

  const { data, isLoading } = useQuery({
    queryKey: ['products', search, category, purity, page],
    queryFn: async () => {
      const params = new URLSearchParams({ page: String(page), page_size: '16' });
      if (search) params.set('search', search);
      if (category) params.set('category', category);
      if (purity) params.set('purity', purity);
      return (await apiClient.get<PaginatedResponse<Product>>(`/products?${params.toString()}`)).data;
    },
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      editing ? apiClient.put(`/products/${editing.id}`, form) : apiClient.post('/products', form),
    onSuccess: () => {
      toast(editing ? 'Product updated' : 'Product added', 'success');
      setOpen(false);
      qc.invalidateQueries({ queryKey: ['products'] });
    },
    onError: (err) => toast('Save failed', 'error', getApiErrorMessage(err)),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => apiClient.delete(`/products/${id}`),
    onSuccess: () => {
      toast('Product removed', 'success');
      setDeleteTarget(null);
      qc.invalidateQueries({ queryKey: ['products'] });
    },
  });

  const openCreate = () => {
    setEditing(null);
    setForm({
      name: '',
      category: 'Gold Rings',
      metal_type: 'Gold',
      purity: '22K',
      gross_weight: '5.0000',
      net_weight: '5.0000',
      stone_weight: '0.0000',
      making_charges: '3500.00',
      wastage_percentage: '6.00',
      availability_status: 'In Stock',
      description: '',
    });
    setOpen(true);
  };

  const openEdit = (p: Product) => {
    setEditing(p);
    setForm({
      name: p.name,
      category: p.category,
      metal_type: p.metal_type,
      purity: p.purity,
      gross_weight: String(p.gross_weight),
      net_weight: String(p.net_weight),
      stone_weight: String(p.stone_weight),
      making_charges: String(p.making_charges),
      wastage_percentage: String(p.wastage_percentage),
      availability_status: p.availability_status,
      description: p.description || '',
    });
    setOpen(true);
  };

  return (
    <div>
      <PageHeader
        title="Jewellery Product Catalogue"
        subtitle="Browse curated gold & silver jewellery items with live demo-rate valuations"
        breadcrumbs={[{ label: 'Products' }]}
        actions={
          <>
            <ExportMenu csvPath="/products/export/csv" filenamePrefix="products" />
            <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
              <button type="button" onClick={() => setView('gallery')} className={`rounded-md p-1.5 ${view === 'gallery' ? 'bg-navy text-white' : 'text-slate-500'}`}>
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button type="button" onClick={() => setView('table')} className={`rounded-md p-1.5 ${view === 'table' ? 'bg-navy text-white' : 'text-slate-500'}`}>
                <List className="h-4 w-4" />
              </button>
            </div>
            {canWrite && (
              <button type="button" onClick={openCreate} className="inline-flex items-center gap-1.5 rounded-lg bg-navy px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-700">
                <Plus className="h-4 w-4" /> Add Product
              </button>
            )}
          </>
        }
      />

      <FilterPanel>
        <SearchInput value={search} onChange={(v) => { setSearch(v); setPage(1); }} placeholder="Search product name or code..." className="w-full sm:w-72" />
        <select value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Categories</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select value={purity} onChange={(e) => { setPurity(e.target.value); setPage(1); }} className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs">
          <option value="">All Purities</option>
          <option value="24K">24K</option>
          <option value="22K">22K</option>
          <option value="18K">18K</option>
          <option value="Silver">Silver</option>
        </select>
      </FilterPanel>

      {isLoading ? (
        <LoadingSkeleton rows={6} />
      ) : view === 'gallery' ? (
        <div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {(data?.items ?? []).map((p) => (
              <div key={p.id} className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs flex flex-col">
                <ProductImage product={p} />
                <div className="p-4 flex-1 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[11px] font-semibold text-slate-500">{p.product_code}</span>
                      <StatusBadge status={p.availability_status} />
                    </div>
                    <h3 className="mt-1 text-sm font-semibold text-navy line-clamp-1">{p.name}</h3>
                    <p className="text-xs text-slate-500">{p.category} • {p.metal_type} • {p.purity}</p>
                    <div className="mt-2 grid grid-cols-2 gap-x-2 gap-y-1 text-[11px] text-slate-500">
                      <span>Net weight: <strong className="text-charcoal">{formatGrams(p.net_weight, 2)}</strong></span>
                      <span>Making: <strong className="text-charcoal">{formatINR(p.making_charges)}</strong></span>
                      <span>Wastage: <strong className="text-charcoal">{p.wastage_percentage}%</strong></span>
                    </div>
                    <div className="mt-2 flex items-center justify-between text-xs">
                      <span className="text-slate-500">Estimated price</span>
                      <span className="font-bold text-gold-700">{formatINR(p.estimated_price)}</span>
                    </div>
                  </div>
                  {(canWrite || canDelete) && (
                    <div className="mt-3 flex justify-end gap-1.5 border-t border-slate-100 pt-2.5">
                      {canWrite && (
                        <button type="button" onClick={() => openEdit(p)} className="rounded border border-slate-200 px-2.5 py-1 text-xs hover:bg-slate-50">
                          Edit
                        </button>
                      )}
                      {canDelete && (
                        <button type="button" onClick={() => setDeleteTarget(p)} className="rounded border border-red-200 px-2.5 py-1 text-xs text-red-600 hover:bg-red-50">
                          Delete
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
          <div className="mt-4 rounded-xl border border-slate-200 overflow-hidden">
            <Pagination page={data?.page ?? 1} totalPages={data?.total_pages ?? 1} total={data?.total ?? 0} onPageChange={setPage} />
          </div>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-ivory border-b border-slate-200 uppercase text-slate-600 font-semibold">
                <tr>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Purity</th>
                  <th className="px-4 py-3 text-right">Net Wt</th>
                  <th className="px-4 py-3 text-right">Making</th>
                  <th className="px-4 py-3 text-right">Wastage</th>
                  <th className="px-4 py-3 text-right">Est. Price</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data?.items ?? []).map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-2.5 font-mono font-semibold text-navy">{p.product_code}</td>
                    <td className="px-4 py-2.5"><div className="flex items-center gap-2.5"><ProductImage product={p} compact /><span className="font-medium">{p.name}</span></div></td>
                    <td className="px-4 py-2.5">{p.category}</td>
                    <td className="px-4 py-2.5">{p.purity}</td>
                    <td className="px-4 py-2.5 text-right">{formatGrams(p.net_weight, 2)}</td>
                    <td className="px-4 py-2.5 text-right">{formatINR(p.making_charges)}</td>
                    <td className="px-4 py-2.5 text-right">{p.wastage_percentage}%</td>
                    <td className="px-4 py-2.5 text-right font-bold text-navy">{formatINR(p.estimated_price)}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={p.availability_status} /></td>
                    <td className="px-4 py-2.5 text-right">
                      {canWrite && <button onClick={() => openEdit(p)} className="p-1 text-slate-500 hover:text-navy"><Pencil className="h-3.5 w-3.5" /></button>}
                      {canDelete && <button onClick={() => setDeleteTarget(p)} className="p-1 text-slate-500 hover:text-red-600"><Trash2 className="h-3.5 w-3.5" /></button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={data?.page ?? 1} totalPages={data?.total_pages ?? 1} total={data?.total ?? 0} onPageChange={setPage} />
        </div>
      )}

      <FormDialog open={open} title={editing ? `Edit ${editing.product_code}` : 'Add Jewellery Product'} onClose={() => setOpen(false)} maxWidth="max-w-xl">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMutation.mutate();
          }}
          className="grid grid-cols-1 gap-3 sm:grid-cols-2"
        >
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold mb-1">Product Name *</label>
            <input required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Category *</label>
            <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Purity *</label>
            <select value={form.purity} onChange={(e) => setForm({ ...form, purity: e.target.value, metal_type: e.target.value === 'Silver' ? 'Silver' : 'Gold' })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="22K">22K</option>
              <option value="24K">24K</option>
              <option value="18K">18K</option>
              <option value="Silver">Silver</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Gross Weight (g) *</label>
            <input type="number" step="0.0001" required value={form.gross_weight} onChange={(e) => setForm({ ...form, gross_weight: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Net Weight (g) *</label>
            <input type="number" step="0.0001" required value={form.net_weight} onChange={(e) => setForm({ ...form, net_weight: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Making Charges (INR)</label>
            <input type="number" step="0.01" value={form.making_charges} onChange={(e) => setForm({ ...form, making_charges: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Wastage %</label>
            <input type="number" step="0.01" value={form.wastage_percentage} onChange={(e) => setForm({ ...form, wastage_percentage: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs" />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Availability</label>
            <select value={form.availability_status} onChange={(e) => setForm({ ...form, availability_status: e.target.value })} className="w-full rounded-lg border border-slate-200 px-3 py-2 text-xs">
              <option value="In Stock">In Stock</option>
              <option value="Low Stock">Low Stock</option>
              <option value="Out of Stock">Out of Stock</option>
            </select>
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setOpen(false)} className="rounded-lg border border-slate-200 px-4 py-2 text-xs">Cancel</button>
            <button type="submit" disabled={saveMutation.isPending} className="rounded-lg bg-navy px-4 py-2 text-xs font-semibold text-white">
              {saveMutation.isPending ? 'Saving...' : 'Save Product'}
            </button>
          </div>
        </form>
      </FormDialog>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Product"
        description={`Remove ${deleteTarget?.name} (${deleteTarget?.product_code}) from catalogue?`}
        confirmLabel="Delete"
        danger
        loading={deleteMutation.isPending}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
