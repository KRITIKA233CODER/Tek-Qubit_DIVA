'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { api, type Technician, type Job } from '@/lib/api';
import { useRealtimeEvent } from '@/lib/realtime';
import { LoadingSpinner, ErrorState } from '@/components/LoadingSpinner';
import { StatusBadge } from '@/components/StatusBadge';
import { skillLevelLabel } from '@/lib/utils';

export default function TechniciansPage() {
  const [technicians, setTechnicians] = useState<Technician[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filterSpecialist, setFilterSpecialist] = useState<string>('all');

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [techList, jobList] = await Promise.all([
        api.listTechnicians(),
        api.listJobs(),
      ]);
      setTechnicians(techList);
      setJobs(jobList);
    } catch (err: any) {
      setError(err.message || 'Failed to load technicians');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useRealtimeEvent(['technician.availability_changed', 'schedule.updated', 'job.completed'], () => {
    loadData();
  });

  const filteredTechs = technicians.filter((t) => {
    if (filterSpecialist === 'ev') {
      return t.skills?.some((s) => s.skill_code === 'ev_hv_diagnostics');
    }
    if (filterSpecialist === 'at') {
      return t.skills?.some((s) => s.skill_code === 'automatic_transmission');
    }
    return true;
  });

  if (loading && technicians.length === 0) {
    return <LoadingSpinner size="lg" label="Loading technician roster & skills..." />;
  }

  if (error && technicians.length === 0) {
    return <ErrorState message={error} onRetry={loadData} />;
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Technician Workforce & Skills</h1>
          <p className="text-xs text-slate-400 mt-1">
            Skill matrix, shift availability windows, and real-time bay dispatch assignments
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            aria-label="Filter skill category"
            value={filterSpecialist}
            onChange={(e) => setFilterSpecialist(e.target.value)}
            className="bg-slate-900 border border-slate-800 text-xs text-slate-200 rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-blue-500 font-mono"
          >
            <option value="all">All Technicians ({technicians.length})</option>
            <option value="ev">EV / High Voltage Specialists</option>
            <option value="at">Automatic Transmission Specialists</option>
          </select>
          <button
            onClick={loadData}
            className="p-1.5 text-xs font-mono border border-slate-800 rounded-lg hover:bg-slate-900 text-slate-300"
          >
            ↻ Sync
          </button>
        </div>
      </div>

      {/* Technician Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {filteredTechs.map((tech) => {
          return (
            <div
              key={tech.id}
              className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4 hover:border-slate-700 transition-all flex flex-col justify-between"
            >
              <div>
                {/* Top Row: Name, Code & Operational State */}
                <div className="flex items-start justify-between">
                  <div>
                    <h2 className="text-base font-bold text-white">{tech.full_name}</h2>
                    <span className="font-mono text-xs text-slate-400">{tech.employee_code}</span>
                  </div>
                  <StatusBadge state={tech.reported_state || tech.planned_state || 'available'} />
                </div>

                {/* Shift Hours & Contact */}
                <div className="mt-3 p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs flex items-center justify-between font-mono text-slate-300">
                  <span>Shift: {tech.shift_start?.slice(0, 5)} – {tech.shift_end?.slice(0, 5)} IST</span>
                  <span className="text-slate-400">{tech.phone || '+91-98450-XXXXX'}</span>
                </div>

                {/* Skill Matrix List */}
                <div className="mt-4 space-y-2">
                  <span className="text-[10px] uppercase font-mono font-bold text-slate-400">
                    Skill Matrix & Proficiency
                  </span>
                  <div className="space-y-1.5">
                    {tech.skills && tech.skills.length > 0 ? (
                      tech.skills.map((s, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between text-xs p-2 rounded bg-slate-950/40 border border-slate-800/80"
                        >
                          <div className="flex items-center gap-2">
                            <span className="text-slate-200 font-medium">{s.skill_name}</span>
                            {s.is_certified && (
                              <span className="text-[9px] px-1 py-0.2 rounded bg-blue-500/20 text-blue-300 border border-blue-500/30 font-mono">
                                CERT
                              </span>
                            )}
                          </div>
                          <div className="flex items-center gap-1 font-mono text-[11px] text-emerald-400">
                            <span>Level {s.proficiency_level}</span>
                            <span className="text-slate-400">({skillLevelLabel(s.proficiency_level)})</span>
                          </div>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-slate-400">No skills mapped.</p>
                    )}
                  </div>
                </div>
              </div>

              {/* Card Footer */}
              <div className="pt-3 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-slate-400 font-mono">
                <span>Active Hub: Bengaluru</span>
                <span className="text-emerald-400 font-medium">Verified in Digital Twin</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
