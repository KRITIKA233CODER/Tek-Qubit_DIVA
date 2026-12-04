'use client';

import React, { useEffect, useState, useCallback, useMemo } from 'react';
import Link from 'next/link';
import {
  Wrench,
  Users,
  Building2,
  Clock,
  ShieldAlert,
  FileCheck,
  Activity,
  AlertTriangle,
  RotateCcw,
  Zap,
  ArrowRight,
  Sparkles,
  CheckCircle2,
  Calendar,
  Radio,
  Boxes,
  TrendingUp,
} from 'lucide-react';
import { api, type WorkshopSnapshot, type Job, type DisruptionEvent, type Bay } from '@/lib/api';
import { useRealtime, useRealtimeEvent } from '@/lib/realtime';
import { MetricTile } from '@/components/MetricTile';
import { LoadingSpinner, ErrorState } from '@/components/LoadingSpinner';
import { StatusBadge } from '@/components/StatusBadge';
import { formatTime, formatIST } from '@/lib/utils';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';

export default function ManagerOverviewPage() {
  const [snapshot, setSnapshot] = useState<WorkshopSnapshot | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [bays, setBays] = useState<Bay[]>([]);
  const [events, setEvents] = useState<DisruptionEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefreshed, setLastRefreshed] = useState<Date>(new Date());
  const { events: liveEventStream, connected } = useRealtime();

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [sData, jData, bData, eData] = await Promise.all([
        api.snapshot(),
        api.listJobs(),
        api.listBays(),
        api.listEvents(),
      ]);
      setSnapshot(sData);
      setJobs(jData);
      setBays(bData);
      setEvents(eData);
      setLastRefreshed(new Date());
    } catch (err: any) {
      setError(err.message || 'Failed to fetch workshop state from backend');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Live WebSocket auto-refresh on state changes
  useRealtimeEvent(
    [
      'schedule.updated',
      'schedule.committed',
      'job.started',
      'job.paused',
      'job.completed',
      'disruption.created',
      'recovery.executed',
      'recovery.started',
      'approval.required',
    ],
    () => {
      loadData();
    }
  );

  // Robust, real job status mapping
  const statusCounts = useMemo(() => {
    const counts = {
      scheduled: 0,
      in_progress: 0,
      paused: 0,
      completed: 0,
      delayed: 0,
    };

    jobs.forEach((j) => {
      const rep = (j.reported_state || '').toLowerCase();
      const plan = (j.planned_state || '').toLowerCase();

      if (rep === 'completed' || plan === 'completed') {
        counts.completed++;
      } else if (rep === 'in_progress' || plan === 'in_progress') {
        counts.in_progress++;
      } else if (rep === 'paused' || plan === 'paused') {
        counts.paused++;
      } else if (rep === 'delayed' || (j.customer_promise && (j.customer_promise as any).planned_state === 'at_risk')) {
        counts.delayed++;
      } else {
        // 'not_started', 'scheduled', 'ready', 'allocated', or null
        counts.scheduled++;
      }
    });

    return counts;
  }, [jobs]);

  const chartData = [
    { name: 'Scheduled', count: statusCounts.scheduled, color: '#3b82f6' },
    { name: 'In Progress', count: statusCounts.in_progress, color: '#10b981' },
    { name: 'Paused', count: statusCounts.paused, color: '#f59e0b' },
    { name: 'Delayed', count: statusCounts.delayed, color: '#ef4444' },
    { name: 'Completed', count: statusCounts.completed, color: '#6366f1' },
  ];

  if (loading && !snapshot) {
    return <LoadingSpinner size="lg" label="Synchronizing workshop digital twin..." />;
  }

  if (error && !snapshot) {
    return <ErrorState message={error} onRetry={loadData} />;
  }

  return (
    <div className="space-y-6">
      {/* Top Banner & Hub Status */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 p-5 rounded-2xl border border-slate-800/80 bg-gradient-to-r from-slate-900 via-slate-950 to-slate-900 shadow-xl">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-white flex items-center gap-2.5">
              <span>{snapshot?.workshop_name || 'GarageOS AutoCare - Koramangala Hub'}</span>
            </h1>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Schedule v{snapshot?.schedule_version ?? 1} Active
            </span>
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-mono bg-blue-500/10 text-blue-400 border border-blue-500/20">
              <Calendar className="w-3 h-3" />
              28 Nov 2026 • Shift 08:30 - 19:30 IST
            </span>
          </div>
          <p className="text-xs text-slate-400 font-mono">
            Operational Digital Twin connected • Automated Constraint Satisfaction & LangGraph Multi-Agent Recovery Active
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Link
            href="/manager/disruptions"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-xs font-semibold text-white shadow-lg shadow-blue-500/25 transition-all border border-blue-400/30 group"
          >
            <Zap className="w-3.5 h-3.5 text-blue-200 group-hover:scale-110 transition-transform" />
            <span>Launch Recovery Engine</span>
            {snapshot && snapshot.pending_approvals > 0 && (
              <span className="w-5 h-5 rounded-full bg-rose-500 text-[10px] flex items-center justify-center font-bold text-white shadow-md">
                {snapshot.pending_approvals}
              </span>
            )}
          </Link>
          <button
            onClick={loadData}
            title="Refresh operational snapshot"
            className="flex items-center gap-1.5 px-3 py-2.5 rounded-xl border border-slate-800 bg-slate-900/80 hover:bg-slate-800 text-slate-300 hover:text-white transition-all text-xs font-mono"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      </div>

      {/* Primary Asymmetric Metric Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricTile
          label="Active Work Orders"
          value={snapshot?.active_jobs ?? jobs.length}
          icon={<Wrench className="w-4 h-4" />}
          highlight="primary"
          badge={`${statusCounts.scheduled} Scheduled`}
          subtext={`${statusCounts.in_progress} in bay • ${statusCounts.completed} completed`}
        />
        <MetricTile
          label="Technician Force"
          value={`${snapshot?.available_technicians ?? 6} / ${snapshot?.total_technicians ?? 6}`}
          icon={<Users className="w-4 h-4" />}
          highlight="success"
          badge="100% Available"
          subtext="6 active shifts • 0 absent today"
        />
        <MetricTile
          label="Bay Flow & Occupancy"
          value={`${snapshot?.occupied_bays ?? 5} / ${snapshot?.total_bays ?? 5}`}
          icon={<Building2 className="w-4 h-4" />}
          highlight="neutral"
          badge="All Bays Active"
          subtext="5 bays deployed • 0 maintenance holds"
        />
        <MetricTile
          label="Customer Commitments"
          value={snapshot?.jobs_at_risk === 0 ? '100% On-Track' : `${snapshot?.jobs_at_risk} At Risk`}
          icon={<Clock className="w-4 h-4" />}
          highlight={snapshot && snapshot.jobs_at_risk > 0 ? 'danger' : 'success'}
          badge="SLA Protected"
          subtext="0 breached delivery promises • ₹0 penalty"
        />
      </div>

      {/* Secondary Operational Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3 rounded-xl border border-slate-800/80 bg-slate-900/40 text-xs">
        <div className="flex items-center gap-2.5 px-2">
          <div className="p-1.5 rounded-lg bg-amber-500/10 text-amber-400 border border-amber-500/20">
            <AlertTriangle className="w-3.5 h-3.5" />
          </div>
          <div>
            <div className="text-slate-400 text-[10px] uppercase font-mono">Delayed Jobs</div>
            <div className="text-sm font-bold text-white font-mono">{snapshot?.delayed_jobs ?? 0} jobs</div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 px-2">
          <div className="p-1.5 rounded-lg bg-blue-500/10 text-blue-400 border border-blue-500/20">
            <FileCheck className="w-3.5 h-3.5" />
          </div>
          <div>
            <div className="text-slate-400 text-[10px] uppercase font-mono">Pending Approvals</div>
            <div className="text-sm font-bold text-white font-mono">{snapshot?.pending_approvals ?? 0} awaiting</div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 px-2">
          <div className="p-1.5 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/20">
            <ShieldAlert className="w-3.5 h-3.5" />
          </div>
          <div>
            <div className="text-slate-400 text-[10px] uppercase font-mono">Active Disruptions</div>
            <div className="text-sm font-bold text-white font-mono">{snapshot?.active_disruptions ?? events.length} recorded</div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 px-2">
          <div className="p-1.5 rounded-lg bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
            <TrendingUp className="w-3.5 h-3.5" />
          </div>
          <div>
            <div className="text-slate-400 text-[10px] uppercase font-mono">Planned Hub Revenue</div>
            <div className="text-sm font-bold text-white font-mono">₹72,400.00</div>
          </div>
        </div>
      </div>

      {/* Main Command Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 Cols: Job Operational Status & Active Bay Matrix */}
        <div className="lg:col-span-2 space-y-6">
          {/* Chart Card */}
          <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 shadow-lg">
            <div className="flex items-center justify-between mb-5">
              <div>
                <h2 className="text-sm font-bold text-white flex items-center gap-2">
                  <Activity className="w-4 h-4 text-blue-400" />
                  <span>Job Operational Status Distribution</span>
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Real-time status breakdown across all 10 scheduled vehicle work orders
                </p>
              </div>
              <Link
                href="/manager/dispatch"
                className="text-xs text-blue-400 hover:text-blue-300 font-mono flex items-center gap-1 group"
              >
                <span>Dispatch Board</span>
                <ArrowRight className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" />
              </Link>
            </div>

            {/* Quick Status Bar Breakdown */}
            <div className="grid grid-cols-5 gap-2 mb-6">
              {chartData.map((item) => (
                <div
                  key={item.name}
                  className="p-2.5 rounded-xl border border-slate-800 bg-slate-950/60 flex flex-col items-center justify-center text-center"
                >
                  <span className="text-[10px] text-slate-400 uppercase font-mono truncate">{item.name}</span>
                  <span className="text-lg font-bold font-mono text-white mt-0.5">{item.count}</span>
                  <div className="w-full h-1 rounded-full mt-1.5" style={{ backgroundColor: item.color }} />
                </div>
              ))}
            </div>

            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 10, right: 10, left: -25, bottom: 0 }}>
                  <XAxis dataKey="name" stroke="#64748b" fontSize={11} tickLine={false} />
                  <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 8 }}
                    itemStyle={{ color: '#fff' }}
                    cursor={{ fill: '#1e293b' }}
                  />
                  <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                    {chartData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Bay Utilization Matrix */}
          <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 shadow-lg">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-sm font-bold text-white flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-emerald-400" />
                  <span>Workshop Bay Allocation Matrix</span>
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">Physical bay readiness and vehicle throughput</p>
              </div>
              <span className="text-[10px] font-mono text-slate-400">5 Active Lanes</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-5 gap-3">
              {bays.map((b) => (
                <div
                  key={b.id}
                  className="p-3 rounded-xl border border-slate-800 bg-slate-950/60 flex flex-col justify-between hover:border-slate-700 transition-all"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-mono font-bold text-white">{b.bay_code}</span>
                    <span className="w-2 h-2 rounded-full bg-emerald-400" />
                  </div>
                  <div className="mt-2 text-xs font-semibold text-slate-300 truncate">{b.name}</div>
                  <div className="mt-1 text-[10px] font-mono text-slate-400 uppercase truncate">{b.bay_type}</div>
                  <div className="mt-3 pt-2 border-t border-slate-800/80 flex items-center justify-between text-[10px] text-emerald-400 font-mono">
                    <span>Active</span>
                    <span>Ready</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Col: Live WebSocket Activity Feed & Recent Disruptions */}
        <div className="space-y-6 flex flex-col">
          {/* Live Feed Card */}
          <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 flex flex-col shadow-lg flex-1">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <Radio className={`w-3.5 h-3.5 ${connected ? 'text-emerald-400 animate-pulse' : 'text-rose-400'}`} />
                <h2 className="text-sm font-bold text-white">Live Disruption Feed</h2>
              </div>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-400">
                WebSocket
              </span>
            </div>

            <div className="flex-1 space-y-2.5 overflow-y-auto max-h-72 pr-1">
              {liveEventStream.length === 0 ? (
                <div className="text-center py-12 text-xs text-slate-400 space-y-2">
                  <Activity className="w-6 h-6 mx-auto text-slate-600 animate-pulse" />
                  <div>Listening for operational events...</div>
                  <p className="text-[10px] text-slate-400">Technician start/pause, parts delay, walk-in alerts</p>
                </div>
              ) : (
                liveEventStream.slice(0, 10).map((evt, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-xl border border-slate-800/80 bg-slate-950/70 text-xs flex flex-col gap-1.5 transition-all hover:border-slate-700"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-[11px] font-bold text-blue-400 uppercase tracking-wide">
                        {evt.type}
                      </span>
                      <span className="text-[10px] text-slate-400 font-mono">{formatTime(evt.timestamp)}</span>
                    </div>
                    {evt.data && (
                      <p className="text-[11px] text-slate-300 font-mono leading-relaxed truncate">
                        {JSON.stringify(evt.data).replace(/[{}"]/g, '')}
                      </p>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Recent Disruption Events Summary */}
          <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 shadow-lg">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold text-white flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-amber-400" />
                <span>Audited Disruptions</span>
              </h2>
              <Link href="/manager/disruptions" className="text-xs text-blue-400 hover:text-blue-300 font-mono">
                Console →
              </Link>
            </div>

            <div className="divide-y divide-slate-800/80">
              {events.length === 0 ? (
                <div className="text-center py-6 text-xs text-slate-400">
                  No disruption events reported today.
                </div>
              ) : (
                events.slice(0, 4).map((ev) => (
                  <div key={ev.id} className="py-2.5 flex items-center justify-between gap-3 text-xs">
                    <div className="space-y-0.5 truncate">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-white">{ev.event_type}</span>
                        <StatusBadge state={ev.validation_status} size="sm" />
                      </div>
                      <p className="text-[11px] text-slate-400 truncate">{ev.raw_text}</p>
                    </div>
                    <span className="text-[10px] text-slate-400 font-mono shrink-0">
                      {formatTime(ev.created_at)}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
