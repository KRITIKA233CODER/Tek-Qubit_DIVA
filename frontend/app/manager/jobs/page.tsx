'use client';

import React, { useEffect, useState, useCallback, useMemo } from 'react';
import { api, type Job, type Bay } from '@/lib/api';
import { useRealtimeEvent } from '@/lib/realtime';
import { LoadingSpinner, ErrorState } from '@/components/LoadingSpinner';
import { StatusBadge } from '@/components/StatusBadge';
import { formatTime, formatDuration, formatINR, priorityColor } from '@/lib/utils';

export default function JobsAndBaysPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [bays, setBays] = useState<Bay[]>([]);
  const [activeTab, setActiveTab] = useState<'jobs' | 'bays'>('jobs');
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [jobList, bayList] = await Promise.all([
        api.listJobs(),
        api.listBays(),
      ]);
      setJobs(jobList);
      setBays(bayList);
    } catch (err: any) {
      setError(err.message || 'Failed to load jobs and bays');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useRealtimeEvent(['job.started', 'job.completed', 'job.paused', 'schedule.updated'], () => {
    loadData();
  });

  const filteredJobs = useMemo(() => {
    return jobs.filter((job) => {
      if (statusFilter !== 'all' && (job.reported_state !== statusFilter && job.planned_state !== statusFilter)) {
        return false;
      }
      if (searchQuery) {
        const q = searchQuery.toLowerCase();
        return (
          job.job_code.toLowerCase().includes(q) ||
          job.title.toLowerCase().includes(q) ||
          job.job_type.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [jobs, statusFilter, searchQuery]);

  if (loading && jobs.length === 0) {
    return <LoadingSpinner size="lg" label="Loading jobs and bays..." />;
  }

  if (error && jobs.length === 0) {
    return <ErrorState message={error} onRetry={loadData} />;
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Jobs & Workshop Bays</h1>
          <p className="text-xs text-slate-400 mt-1">
            Service job queue, parts readiness, bay capability mapping, and customer SLA commitments
          </p>
        </div>

        {/* Tab Switcher */}
        <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900/80 p-0.5 text-xs font-medium">
          <button
            onClick={() => setActiveTab('jobs')}
            className={`px-4 py-1.5 rounded-md transition-colors ${
              activeTab === 'jobs' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
            }`}
          >
            Jobs Queue ({jobs.length})
          </button>
          <button
            onClick={() => setActiveTab('bays')}
            className={`px-4 py-1.5 rounded-md transition-colors ${
              activeTab === 'bays' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
            }`}
          >
            Bays & Lifts ({bays.length})
          </button>
        </div>
      </div>

      {activeTab === 'jobs' ? (
        <div className="space-y-4">
          {/* Search & Filter Bar */}
          <div className="flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by job code, service title, vehicle registration..."
              className="flex-1 bg-slate-900 border border-slate-800 rounded-lg px-4 py-2 text-xs text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
            />
            <select
              aria-label="Filter status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-slate-900 border border-slate-800 text-xs text-slate-200 rounded-lg px-3 py-2 focus:outline-none focus:border-blue-500"
            >
              <option value="all">All Operational States</option>
              <option value="scheduled">Scheduled</option>
              <option value="in_progress">In Progress</option>
              <option value="paused">Paused</option>
              <option value="completed">Completed</option>
            </select>
          </div>

          {/* Jobs Table */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden shadow-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 font-mono">
                  <tr>
                    <th className="p-3.5">Job Code</th>
                    <th className="p-3.5">Service Title</th>
                    <th className="p-3.5">Priority</th>
                    <th className="p-3.5">Status</th>
                    <th className="p-3.5">Duration</th>
                    <th className="p-3.5">Parts Status</th>
                    <th className="p-3.5">Committed SLA</th>
                    <th className="p-3.5 text-right">Cost (INR)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {filteredJobs.map((job) => {
                    const allPartsReady = !job.job_parts || job.job_parts.every((jp) => jp.part?.quantity_on_hand >= jp.quantity_required);

                    return (
                      <tr key={job.id} className="hover:bg-slate-800/20 transition-colors">
                        <td className="p-3.5 font-mono font-bold text-white">
                          <div className="flex items-center gap-1.5">
                            <span>{job.job_code}</span>
                            {job.is_walk_in && (
                              <span className="text-[9px] px-1 py-0.2 rounded bg-amber-500/20 text-amber-300 font-mono">
                                WALK-IN
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="p-3.5">
                          <div className="font-semibold text-slate-200">{job.title}</div>
                          <div className="text-[11px] text-slate-400 font-mono mt-0.5">
                            Required: {job.required_skill_code} (L{job.min_skill_level}) • Bay: {job.required_bay_type}
                          </div>
                        </td>
                        <td className="p-3.5">
                          <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded uppercase ${priorityColor(job.priority)}`}>
                            {job.priority}
                          </span>
                        </td>
                        <td className="p-3.5">
                          <StatusBadge state={job.reported_state || job.planned_state || 'scheduled'} />
                        </td>
                        <td className="p-3.5 font-mono text-slate-300">
                          {formatDuration(job.estimated_duration_min)}
                        </td>
                        <td className="p-3.5">
                          {job.job_parts && job.job_parts.length > 0 ? (
                            <span className={`inline-flex items-center gap-1 text-[11px] font-medium ${
                              allPartsReady ? 'text-emerald-400' : 'text-amber-400'
                            }`}>
                              <span>{allPartsReady ? '✓ Ready' : '⚠ Blocked'}</span>
                              <span className="text-slate-400 font-mono">({job.job_parts.length} parts)</span>
                            </span>
                          ) : (
                            <span className="text-slate-400 font-mono text-[11px]">No parts</span>
                          )}
                        </td>
                        <td className="p-3.5">
                          {job.customer_promise ? (
                            <div className="font-mono text-xs">
                              <span className="text-white font-semibold">{formatTime(job.customer_promise.promised_at)}</span>
                              <div className="text-[10px] text-slate-400 font-normal">Promised Delivery</div>
                            </div>
                          ) : (
                            <span className="text-slate-400 font-mono">—</span>
                          )}
                        </td>
                        <td className="p-3.5 text-right font-mono font-bold text-emerald-400">
                          {formatINR(job.estimated_cost_inr)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : (
        /* Bays View */
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {bays.map((bay) => (
            <div
              key={bay.id}
              className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4 hover:border-slate-700 transition-all"
            >
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-base font-bold text-white">{bay.name}</h2>
                  <span className="font-mono text-xs text-slate-400">{bay.bay_code}</span>
                </div>
                <StatusBadge state={bay.reported_state || bay.planned_state || 'available'} />
              </div>

              <div className="space-y-2 text-xs">
                <div className="flex justify-between py-1 border-b border-slate-800/60">
                  <span className="text-slate-400 font-mono uppercase text-[10px]">Bay Capability</span>
                  <span className="text-slate-200 font-mono capitalize">{bay.bay_type.replace(/_/g, ' ')}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-800/60">
                  <span className="text-slate-400 font-mono uppercase text-[10px]">Operational Status</span>
                  <span className="text-emerald-400 font-mono">{bay.is_active ? 'Active & Calibrated' : 'Maintenance'}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-400 font-mono uppercase text-[10px]">Location Hub</span>
                  <span className="text-slate-300 font-mono">Main Service Floor</span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
