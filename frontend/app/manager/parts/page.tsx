'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { api, type Part, type DisruptionEvent } from '@/lib/api';
import { useRealtimeEvent } from '@/lib/realtime';
import { LoadingSpinner, ErrorState } from '@/components/LoadingSpinner';
import { StatusBadge } from '@/components/StatusBadge';
import { formatTime, formatINR, formatIST } from '@/lib/utils';

export default function PartsAndDisruptionsPage() {
  const [parts, setParts] = useState<Part[]>([]);
  const [disruptions, setDisruptions] = useState<DisruptionEvent[]>([]);
  const [activeTab, setActiveTab] = useState<'parts' | 'disruptions'>('parts');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [partList, eventList] = await Promise.all([
        api.listParts(),
        api.listEvents(),
      ]);
      setParts(partList);
      setDisruptions(eventList);
    } catch (err: any) {
      setError(err.message || 'Failed to load parts and disruptions');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useRealtimeEvent(['part.status_changed', 'disruption.created', 'schedule.updated'], () => {
    loadData();
  });

  if (loading && parts.length === 0) {
    return <LoadingSpinner size="lg" label="Loading spare parts inventory..." />;
  }

  if (error && parts.length === 0) {
    return <ErrorState message={error} onRetry={loadData} />;
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Parts Inventory & Disruption Log</h1>
          <p className="text-xs text-slate-400 mt-1">
            Component SKU stock levels, vendor supply delays, and chronological event ledger
          </p>
        </div>

        {/* Tab Controls */}
        <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900/80 p-0.5 text-xs font-medium">
          <button
            onClick={() => setActiveTab('parts')}
            className={`px-4 py-1.5 rounded-md transition-colors ${
              activeTab === 'parts' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
            }`}
          >
            Inventory ({parts.length} SKUs)
          </button>
          <button
            onClick={() => setActiveTab('disruptions')}
            className={`px-4 py-1.5 rounded-md transition-colors ${
              activeTab === 'disruptions' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
            }`}
          >
            Disruption Log ({disruptions.length})
          </button>
        </div>
      </div>

      {activeTab === 'parts' ? (
        /* Parts Inventory Table */
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 font-mono">
                <tr>
                  <th className="p-3.5">SKU Code</th>
                  <th className="p-3.5">Part Name</th>
                  <th className="p-3.5">Category</th>
                  <th className="p-3.5">Stock on Hand</th>
                  <th className="p-3.5">Reserved</th>
                  <th className="p-3.5">Reorder Level</th>
                  <th className="p-3.5">Status</th>
                  <th className="p-3.5 text-right">Unit Price (INR)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {parts.map((p) => {
                  const isLow = p.quantity_on_hand <= p.reorder_level;

                  return (
                    <tr key={p.id} className="hover:bg-slate-800/20 transition-colors">
                      <td className="p-3.5 font-mono font-bold text-white">{p.sku}</td>
                      <td className="p-3.5 font-semibold text-slate-200">{p.name}</td>
                      <td className="p-3.5 capitalize text-slate-400 font-mono">{p.category.replace(/_/g, ' ')}</td>
                      <td className="p-3.5 font-mono font-bold">
                        <span className={isLow ? 'text-amber-400' : 'text-emerald-400'}>
                          {p.quantity_on_hand}
                        </span>
                      </td>
                      <td className="p-3.5 font-mono text-slate-300">{p.reserved_quantity}</td>
                      <td className="p-3.5 font-mono text-slate-400">{p.reorder_level}</td>
                      <td className="p-3.5">
                        <StatusBadge state={p.reported_state || p.planned_state || 'in_stock'} />
                      </td>
                      <td className="p-3.5 text-right font-mono font-bold text-emerald-400">
                        {formatINR(p.unit_price_inr)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        /* Disruption Log Table */
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 font-mono">
                <tr>
                  <th className="p-3.5">Event Type</th>
                  <th className="p-3.5">Channel / Source</th>
                  <th className="p-3.5">Original Shop-Floor Text</th>
                  <th className="p-3.5">Validation</th>
                  <th className="p-3.5">Confidence</th>
                  <th className="p-3.5 text-right">Recorded At (IST)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {disruptions.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-800/20 transition-colors">
                    <td className="p-3.5 font-mono font-bold text-white">{ev.event_type}</td>
                    <td className="p-3.5 font-mono text-slate-400">
                      <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                        {ev.source_channel}
                      </span>
                    </td>
                    <td className="p-3.5 text-slate-300 max-w-md truncate" title={ev.raw_text}>
                      {ev.raw_text}
                    </td>
                    <td className="p-3.5">
                      <StatusBadge state={ev.validation_status} />
                    </td>
                    <td className="p-3.5 font-mono text-slate-300">
                      {ev.extraction_confidence ? `${Math.round(ev.extraction_confidence * 100)}%` : '100%'}
                    </td>
                    <td className="p-3.5 text-right font-mono text-slate-400">
                      {formatIST(ev.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
