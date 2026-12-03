import React, { useEffect, useState } from "react";
import { Edit2, Plus, Search, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import type { PurchaseOrder, Vendor } from "../types/api";

interface POFormItem {
  sku: string;
  description: string;
  ordered_quantity: string;
  unit_price: string;
  tax_rate: string;
  discount_amount: string;
}

export function PurchaseOrdersPage() {
  const [pos, setPos] = useState<PurchaseOrder[]>([]);
  const [vendors, setVendors] = useState<Vendor[]>([]);
  const [search, setSearch] = useState("");
  const [selectedPo, setSelectedPo] = useState<PurchaseOrder | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [editingPo, setEditingPo] = useState<PurchaseOrder | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [poNumber, setPoNumber] = useState("");
  const [vendorId, setVendorId] = useState<string>("");
  const [poDate, setPoDate] = useState("2026-11-25");
  const [currency, setCurrency] = useState("USD");
  const [taxRate, setTaxRate] = useState("0.08");
  const [discountAmount, setDiscountAmount] = useState("0.00");
  const [notes, setNotes] = useState("");
  const [items, setItems] = useState<POFormItem[]>([
    { sku: "", description: "", ordered_quantity: "1", unit_price: "0.00", tax_rate: "0.08", discount_amount: "0.00" },
  ]);

  const load = () => {
    Promise.all([api.listPurchaseOrders({ search }), api.listVendors()])
      .then(([p, v]) => {
        setPos(p);
        setVendors(v);
        if (p.length > 0 && !selectedPo) setSelectedPo(p[0]);
      })
      .catch((e) => setError(e.message));
  };

  useEffect(() => {
    load();
  }, [search]);

  const openCreate = () => {
    setEditingPo(null);
    setPoNumber(`PO-2026-${Math.floor(5000 + Math.random() * 4000)}`);
    setVendorId(vendors[0] ? String(vendors[0].id) : "");
    setPoDate("2026-11-25");
    setCurrency("USD");
    setTaxRate("0.08");
    setDiscountAmount("0.00");
    setNotes("");
    setItems([
      { sku: "SKU-NEW-01", description: "Enterprise Component", ordered_quantity: "5", unit_price: "100.00", tax_rate: "0.08", discount_amount: "0.00" },
    ]);
    setShowModal(true);
  };

  const openEdit = (po: PurchaseOrder) => {
    setEditingPo(po);
    setPoNumber(po.po_number);
    setVendorId(String(po.vendor_id));
    setPoDate(po.po_date);
    setCurrency(po.currency);
    setTaxRate(String(po.tax_rate));
    setDiscountAmount(String(po.discount_amount));
    setNotes(po.notes || "");
    setItems(
      po.items.map((it) => ({
        sku: it.sku || "",
        description: it.description,
        ordered_quantity: String(it.ordered_quantity),
        unit_price: String(it.unit_price),
        tax_rate: String(it.tax_rate),
        discount_amount: String(it.discount_amount),
      }))
    );
    setShowModal(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const payload = {
      po_number: poNumber.trim(),
      vendor_id: Number(vendorId),
      po_date: poDate,
      currency,
      tax_rate: taxRate,
      discount_amount: discountAmount,
      notes,
      items: items.map((it) => ({
        sku: it.sku || null,
        description: it.description,
        ordered_quantity: it.ordered_quantity,
        unit_price: it.unit_price,
        tax_rate: it.tax_rate,
        discount_amount: it.discount_amount,
      })),
    };
    try {
      if (editingPo) {
        const updated = await api.updatePurchaseOrder(editingPo.id, payload);
        setSelectedPo(updated);
      } else {
        const created = await api.createPurchaseOrder(payload);
        setSelectedPo(created);
      }
      setShowModal(false);
      load();
    } catch (err: any) {
      setError(err.message || "Failed to save Purchase Order");
    }
  };

  const handleDelete = async (po: PurchaseOrder) => {
    if (!window.confirm(`Delete Purchase Order ${po.po_number}?`)) return;
    try {
      await api.deletePurchaseOrder(po.id);
      if (selectedPo?.id === po.id) setSelectedPo(null);
      load();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="workspace-title">Purchase orders</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Manage authoritative Purchase Orders used by the autonomous agent during verification.
          </p>
        </div>
        <button
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-[#00B386] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#009E76]"
        >
          <Plus className="h-4 w-4" /> Create Purchase Order
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
          {error}
        </div>
      )}

      <div className="relative max-w-md">
        <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search PO number, vendor, or notes..."
          className="w-full rounded-lg border border-slate-300 bg-white pl-9 pr-3 py-2 text-sm"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">PO Number</th>
                  <th className="px-4 py-3">Vendor</th>
                  <th className="px-4 py-3 text-right">Expected Total</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {pos.map((po) => (
                  <tr
                    key={po.id}
                    onClick={() => setSelectedPo(po)}
                    className={`cursor-pointer ${
                      selectedPo?.id === po.id ? "bg-emerald-50/50" : "hover:bg-slate-50"
                    }`}
                  >
                    <td className="px-4 py-3 font-mono font-semibold text-slate-900">{po.po_number}</td>
                    <td className="px-4 py-3 text-slate-700">{po.vendor?.name}</td>
                    <td className="px-4 py-3 text-right tabular-nums font-semibold">
                      {po.currency} {po.expected_total}
                    </td>
                    <td className="px-4 py-3 text-right space-x-2" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => openEdit(po)}
                        className="text-slate-500 hover:text-[#14532D]"
                        title="Edit PO"
                      >
                        <Edit2 className="h-4 w-4 inline" />
                      </button>
                      <button
                        onClick={() => handleDelete(po)}
                        className="text-slate-500 hover:text-red-600"
                        title="Delete PO"
                      >
                        <Trash2 className="h-4 w-4 inline" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* PO Details */}
        <div className="lg:col-span-6 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          {!selectedPo ? (
            <div className="text-sm text-slate-500 text-center py-8">Select a Purchase Order to view details.</div>
          ) : (
            <div className="space-y-4">
              <div className="flex justify-between items-start border-b border-slate-200 pb-3">
                <div>
                  <h2 className="text-lg font-bold text-slate-900 font-mono">{selectedPo.po_number}</h2>
                  <p className="text-xs text-slate-600">
                    {selectedPo.vendor?.name} • Tax ID: {selectedPo.vendor?.tax_id || "N/A"}
                  </p>
                </div>
                <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 border border-emerald-200">
                  {selectedPo.status}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-3 text-xs">
                <div>
                  <span className="text-slate-500">PO Date</span>
                  <div className="font-semibold text-slate-900">{selectedPo.po_date}</div>
                </div>
                <div>
                  <span className="text-slate-500">Tax Rate</span>
                  <div className="font-semibold text-slate-900">
                    {(Number(selectedPo.tax_rate) * 100).toFixed(2)}%
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Discount</span>
                  <div className="font-semibold text-slate-900">
                    {selectedPo.currency} {selectedPo.discount_amount}
                  </div>
                </div>
              </div>

              <table className="w-full text-xs">
                <thead className="bg-slate-50 text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="py-2 px-2 text-left">SKU / Item</th>
                    <th className="py-2 px-2 text-right">Qty</th>
                    <th className="py-2 px-2 text-right">Unit Price</th>
                    <th className="py-2 px-2 text-right">Line Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {selectedPo.items.map((it) => (
                    <tr key={it.id}>
                      <td className="py-2 px-2">
                        <div className="font-medium text-slate-900">{it.description}</div>
                        <div className="font-mono text-[11px] text-slate-500">{it.sku}</div>
                      </td>
                      <td className="py-2 px-2 text-right">{it.ordered_quantity}</td>
                      <td className="py-2 px-2 text-right">{it.unit_price}</td>
                      <td className="py-2 px-2 text-right font-semibold">{it.line_total}</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="border-t border-slate-200 pt-3 text-xs space-y-1 text-right tabular-nums">
                <div>Subtotal: {selectedPo.currency} {selectedPo.expected_subtotal}</div>
                <div>Tax: {selectedPo.currency} {selectedPo.expected_tax}</div>
                <div className="text-sm font-bold text-[#14532D]">
                  Expected Total: {selectedPo.currency} {selectedPo.expected_total}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Create/Edit Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-2xl w-full p-6 shadow-xl max-h-[90vh] overflow-y-auto space-y-4">
            <div className="flex items-center justify-between border-b border-slate-200 pb-3">
              <h2 className="text-lg font-bold text-slate-900">
                {editingPo ? `Edit ${editingPo.po_number}` : "Create Purchase Order"}
              </h2>
              <button onClick={() => setShowModal(false)}>
                <X className="h-5 w-5 text-slate-400" />
              </button>
            </div>

            <form onSubmit={handleSave} className="space-y-4 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">PO Number</label>
                  <input
                    required
                    value={poNumber}
                    onChange={(e) => setPoNumber(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Vendor</label>
                  <select
                    required
                    value={vendorId}
                    onChange={(e) => setVendorId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 bg-white"
                  >
                    {vendors.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">PO Date</label>
                  <input
                    required
                    value={poDate}
                    onChange={(e) => setPoDate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Currency</label>
                  <select
                    value={currency}
                    onChange={(e) => setCurrency(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 bg-white"
                  >
                    {["USD", "INR", "EUR", "GBP", "CAD", "AUD"].map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Tax Rate (decimal, e.g. 0.08)</label>
                  <input
                    required
                    value={taxRate}
                    onChange={(e) => setTaxRate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600 mb-1">Discount Amount</label>
                  <input
                    required
                    value={discountAmount}
                    onChange={(e) => setDiscountAmount(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold text-slate-700">Line Items</span>
                  <button
                    type="button"
                    onClick={() =>
                      setItems([
                        ...items,
                        { sku: "", description: "", ordered_quantity: "1", unit_price: "0.00", tax_rate: taxRate, discount_amount: "0.00" },
                      ])
                    }
                    className="text-xs font-semibold text-[#14532D] hover:underline"
                  >
                    + Add Item
                  </button>
                </div>
                <div className="space-y-2">
                  {items.map((it, idx) => (
                    <div key={idx} className="grid grid-cols-12 gap-2 items-center">
                      <input
                        placeholder="SKU"
                        value={it.sku}
                        onChange={(e) => {
                          const copy = [...items];
                          copy[idx].sku = e.target.value;
                          setItems(copy);
                        }}
                        className="col-span-3 rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                      <input
                        required
                        placeholder="Description"
                        value={it.description}
                        onChange={(e) => {
                          const copy = [...items];
                          copy[idx].description = e.target.value;
                          setItems(copy);
                        }}
                        className="col-span-4 rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                      <input
                        required
                        placeholder="Qty"
                        value={it.ordered_quantity}
                        onChange={(e) => {
                          const copy = [...items];
                          copy[idx].ordered_quantity = e.target.value;
                          setItems(copy);
                        }}
                        className="col-span-2 rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                      <input
                        required
                        placeholder="Price"
                        value={it.unit_price}
                        onChange={(e) => {
                          const copy = [...items];
                          copy[idx].unit_price = e.target.value;
                          setItems(copy);
                        }}
                        className="col-span-2 rounded border border-slate-300 px-2 py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        disabled={items.length <= 1}
                        onClick={() => setItems(items.filter((_, i) => i !== idx))}
                        className="col-span-1 text-red-500 text-xs disabled:opacity-30"
                      >
                        ✕
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#14532D] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0f3f22]"
                >
                  Save Purchase Order
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
