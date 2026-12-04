'use client';

import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { api, type Assignment, type Bay, type Technician, type ScheduleVersion, type Job } from '@/lib/api';
import { useRealtimeEvent } from '@/lib/realtime';
import { LoadingSpinner, ErrorState } from '@/components/LoadingSpinner';
import { StatusBadge } from '@/components/StatusBadge';
import { formatTime, formatDuration, formatINR, priorityColor } from '@/lib/utils';

export default function DispatchBoardPage() {
  const [activeVersion, setActiveVersion] = useState<ScheduleVersion | null>(null);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [bays, setBays] = useState<Bay[]>([]);
  const [technicians, setTechnicians] = useState<Technician[]>([]);
  const [selectedAssignment, setSelectedAssignment] = useState<Assignment | null>(null);
  const [viewMode, setViewMode] = useState<'bays' | 'technicians'>('bays');
  const [filterPriority, setFilterPriority] = useState<string>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [versions, bayList, techList] = await Promise.all([
        api.listVersions(),
        api.listBays(),
        api.listTechnicians(),
      ]);

      setBays(bayList);
      setTechnicians(techList);

      const active = versions.find((v) => v.is_active) || versions[versions.length - 1];
      setActiveVersion(active || null);

      if (active) {
        const assignList = await api.listAssignments(active.id);
        setAssignments(assignList);
      }
    } catch (err: any) {
      setError(err.message || 'Failed to load dispatch board data');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Live real-time schedule updates
  useRealtimeEvent(['schedule.updated', 'job.started', 'job.completed', 'job.paused'], () => {
    loadData();
  });

  // Workshop operating hours: 08:30 to 19:30 IST (660 minutes total)
  const DAY_START_MIN = 8 * 60 + 30; // 510 min
  const DAY_END_MIN = 19 * 60 + 30; // 1170 min
  const TOTAL_DAY_MIN = DAY_END_MIN - DAY_START_MIN; // 660 min

  const timeHours = [
    '08:30', '09:30', '10:30', '11:30', '12:30',
    '13:30', '14:30', '15:30', '16:30', '17:30', '18:30', '19:30',
  ];

  // Helper to calculate left % and width % on timeline
  const getPositionStyles = (startIso: string, endIso: string) => {
    const start = new Date(startIso);
    const end = new Date(endIso);
    const startMin = start.getHours() * 60 + start.getMinutes();
    const endMin = end.getHours() * 60 + end.getMinutes();

    const left = Math.max(0, ((startMin - DAY_START_MIN) / TOTAL_DAY_MIN) * 100);
    const width = Math.max(2, Math.min(100 - left, ((endMin - startMin) / TOTAL_DAY_MIN) * 100));

    return { left: `${left}%`, width: `${width}%` };
  };

  const filteredAssignments = useMemo(() => {
    return assignments.filter((a) => {
      if (filterPriority !== 'all' && a.job?.priority !== filterPriority) return false;
      return true;
    });
  }, [assignments, filterPriority]);

  if (loading && assignments.length === 0) {
    return <LoadingSpinner size="lg" label="Rendering dispatch board..." />;
  }

  if (error && assignments.length === 0) {
    return <ErrorState message={error} onRetry={loadData} />;
  }

  return (
    <div className="space-y-6">
      {/* Top Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-bold tracking-tight text-white">Live Dispatch Board</h1>
            {activeVersion && (
              <span className="text-xs font-mono font-semibold px-2.5 py-0.5 rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/30">
                v{activeVersion.version_number}: {activeVersion.label}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Deterministic interval schedule • Hard constraints enforced by CP-SAT solver
          </p>
        </div>

        {/* View Switcher & Filter Controls */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900/80 p-0.5 text-xs font-medium">
            <button
              onClick={() => setViewMode('bays')}
              className={`px-3 py-1.5 rounded-md transition-colors ${
                viewMode === 'bays' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Bay Lanes ({bays.length})
            </button>
            <button
              onClick={() => setViewMode('technicians')}
              className={`px-3 py-1.5 rounded-md transition-colors ${
                viewMode === 'technicians' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Technician Lanes ({technicians.length})
            </button>
          </div>

          <select
            aria-label="Filter priority"
            value={filterPriority}
            onChange={(e) => setFilterPriority(e.target.value)}
            className="bg-slate-900 border border-slate-800 text-xs text-slate-200 rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-blue-500"
          >
            <option value="all">All Priorities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="normal">Normal</option>
            <option value="low">Low</option>
          </select>

          <button
            onClick={loadData}
            className="p-1.5 text-xs font-mono border border-slate-800 rounded-lg hover:bg-slate-900 text-slate-300"
          >
            ↻ Sync
          </button>
        </div>
      </div>

      {/* Main Gantt Timeline Grid */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden shadow-xl">
        {/* Timeline Header Row (Time Axis) */}
        <div className="flex border-b border-slate-800 bg-slate-950/80 sticky top-16 z-20">
          <div className="w-56 shrink-0 p-3 text-xs font-bold text-slate-400 uppercase tracking-wider border-r border-slate-800 font-mono">
            {viewMode === 'bays' ? 'Bay Allocation' : 'Technician Allocation'}
          </div>
          <div className="flex-1 relative flex">
            {timeHours.map((time, idx) => (
              <div
                key={time}
                className="flex-1 border-r border-slate-800/60 p-2 text-center text-[10px] font-mono text-slate-400"
              >
                {time}
              </div>
            ))}
          </div>
        </div>

        {/* Lanes List */}
        <div className="divide-y divide-slate-800/60">
          {(viewMode === 'bays' ? bays : technicians).map((laneItem: any) => {
            const laneId = laneItem.id;
            const laneAssignments = filteredAssignments.filter((a) =>
              viewMode === 'bays' ? a.bay_id === laneId : a.technician_id === laneId
            );

            return (
              <div key={laneId} className="flex min-h-[76px] hover:bg-slate-800/20 transition-colors group">
                {/* Lane Label / Details Header */}
                <div className="w-56 shrink-0 p-3 border-r border-slate-800 bg-slate-950/40 flex flex-col justify-center">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white group-hover:text-blue-400 transition-colors">
                      {viewMode === 'bays' ? laneItem.name : laneItem.full_name}
                    </span>
                    <span className="text-[10px] font-mono text-slate-400">
                      {viewMode === 'bays' ? laneItem.bay_code : laneItem.employee_code}
                    </span>
                  </div>
                  <span className="text-[11px] text-slate-400 mt-1 capitalize truncate">
                    {viewMode === 'bays' ? laneItem.bay_type.replace(/_/g, ' ') : `${laneItem.skills?.length || 0} skills certified`}
                  </span>
                </div>

                {/* Horizontal Gantt Track */}
                <div className="flex-1 relative bg-gradient-to-r from-slate-950/20 via-transparent to-slate-950/20 p-2">
                  {/* Subtle vertical hour grid lines */}
                  <div className="absolute inset-0 flex pointer-events-none">
                    {timeHours.map((time) => (
                      <div key={time} className="flex-1 border-r border-slate-800/20" />
                    ))}
                  </div>

                  {/* Scheduled Job Cards on this Lane */}
                  {laneAssignments.map((assign) => {
                    const pos = getPositionStyles(assign.planned_start_at, assign.planned_end_at);
                    const isSelected = selectedAssignment?.id === assign.id;
                    const job = assign.job;
                    const priorityClass = priorityColor(job?.priority || 'normal');

                    return (
                      <button
                        key={assign.id}
                        onClick={() => setSelectedAssignment(assign)}
                        style={pos}
                        className={`absolute top-2 bottom-2 rounded-lg border text-left p-2 shadow-md transition-all flex flex-col justify-between overflow-hidden cursor-pointer select-none group/card ${
                          isSelected
                            ? 'ring-2 ring-blue-500 z-10 scale-[1.01]'
                            : 'hover:brightness-110 z-0'
                        } ${
                          job?.reported_state === 'completed'
                            ? 'bg-emerald-950/60 border-emerald-600/50 text-emerald-200'
                            : job?.reported_state === 'in_progress'
                            ? 'bg-blue-950/80 border-blue-500/60 text-blue-100 shadow-blue-500/10'
                            : job?.reported_state === 'paused'
                            ? 'bg-amber-950/80 border-amber-500/60 text-amber-200'
                            : 'bg-slate-800/90 border-slate-700 text-slate-200'
                        }`}
                      >
                        <div className="flex items-center justify-between gap-1">
                          <span className="font-mono text-[11px] font-bold truncate">
                            {job?.job_code}
                          </span>
                          <span className={`text-[9px] font-mono font-bold px-1 rounded uppercase ${priorityClass}`}>
                            {job?.priority}
                          </span>
                        </div>

                        <div className="flex items-center justify-between text-[10px] text-slate-300 mt-1">
                          <span className="truncate font-semibold">{job?.title}</span>
                          <span className="font-mono ml-1 text-slate-400 shrink-0">
                            {formatTime(assign.planned_start_at)}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Slide-out / Bottom Inspector Panel for Selected Job */}
      {selectedAssignment && (
        <div className="rounded-xl border border-blue-500/40 bg-slate-900/95 p-5 shadow-2xl relative animate-in fade-in slide-in-from-bottom-2">
          <button
            onClick={() => setSelectedAssignment(null)}
            className="absolute top-4 right-4 text-slate-400 hover:text-white text-lg p-1"
          >
            ✕
          </button>

          <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-6">
            <div className="space-y-3 flex-1">
              <div className="flex items-center gap-3">
                <span className="font-mono text-lg font-black text-white">
                  {selectedAssignment.job?.job_code}
                </span>
                <StatusBadge state={selectedAssignment.job?.reported_state || 'scheduled'} />
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-slate-800 text-slate-300 font-mono">
                  Bay: {selectedAssignment.bay?.name || selectedAssignment.bay_id}
                </span>
                <span className="text-xs px-2.5 py-0.5 rounded-full bg-slate-800 text-slate-300 font-mono">
                  Tech: {selectedAssignment.technician?.full_name || selectedAssignment.technician_id}
                </span>
              </div>

              <h2 className="text-xl font-bold text-white">{selectedAssignment.job?.title}</h2>
              <p className="text-xs text-slate-300 leading-relaxed max-w-2xl">
                {selectedAssignment.job?.description || 'Standard vehicle service protocol.'}
              </p>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 pt-2">
                <div>
                  <span className="text-[10px] uppercase font-mono text-slate-400">Scheduled Time</span>
                  <div className="text-xs font-semibold text-white mt-0.5">
                    {formatTime(selectedAssignment.planned_start_at)} – {formatTime(selectedAssignment.planned_end_at)}
                  </div>
                </div>
                <div>
                  <span className="text-[10px] uppercase font-mono text-slate-400">Duration</span>
                  <div className="text-xs font-semibold text-white mt-0.5">
                    {selectedAssignment.job ? formatDuration(selectedAssignment.job.estimated_duration_min) : '—'}
                  </div>
                </div>
                <div>
                  <span className="text-[10px] uppercase font-mono text-slate-400">Estimated Cost</span>
                  <div className="text-xs font-semibold text-emerald-400 mt-0.5">
                    {selectedAssignment.job ? formatINR(selectedAssignment.job.estimated_cost_inr) : '—'}
                  </div>
                </div>
                <div>
                  <span className="text-[10px] uppercase font-mono text-slate-400">Required Skill</span>
                  <div className="text-xs font-semibold text-white mt-0.5 font-mono">
                    {selectedAssignment.job?.required_skill_code} (L{selectedAssignment.job?.min_skill_level})
                  </div>
                </div>
              </div>
            </div>

            {/* Parts and Customer Promise Status */}
            <div className="lg:w-80 border-t lg:border-t-0 lg:border-l border-slate-800 pt-4 lg:pt-0 lg:pl-6 space-y-4">
              <div>
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 font-mono mb-2">
                  Required Parts
                </h3>
                {selectedAssignment.job?.job_parts && selectedAssignment.job.job_parts.length > 0 ? (
                  <div className="space-y-1.5">
                    {selectedAssignment.job.job_parts.map((jp, i) => (
                      <div key={i} className="flex items-center justify-between text-xs p-1.5 rounded bg-slate-950/60 border border-slate-800">
                        <span className="text-slate-200 truncate">{jp.part?.name || jp.part_id}</span>
                        <span className="font-mono text-slate-400 ml-2">Qty: {jp.quantity_required}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">No special parts required.</p>
                )}
              </div>

              {selectedAssignment.job?.customer_promise && (
                <div className="p-2.5 rounded-lg border border-amber-500/30 bg-amber-950/20 text-xs">
                  <div className="font-bold text-amber-400">Customer Promised SLA</div>
                  <div className="text-slate-300 mt-1">
                    Promised by: {formatTime(selectedAssignment.job.customer_promise.promised_at)}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
