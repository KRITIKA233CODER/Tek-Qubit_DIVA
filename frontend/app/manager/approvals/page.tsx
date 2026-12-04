'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { api, type WorkflowState, type ScheduleVersion } from '@/lib/api';
import { useRealtimeEvent } from '@/lib/realtime';
import { LoadingSpinner, ErrorState } from '@/components/LoadingSpinner';
import { StatusBadge } from '@/components/StatusBadge';
import { formatTime, formatIST } from '@/lib/utils';

export default function ApprovalsAndAuditPage() {
  const [workflows, setWorkflows] = useState<WorkflowState[]>([]);
  const [versions, setVersions] = useState<ScheduleVersion[]>([]);
  const [activeTab, setActiveTab] = useState<'pending' | 'versions' | 'history'>('pending');
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      setError(null);
      const [wfList, verList] = await Promise.all([
        api.listWorkflows(),
        api.listVersions(),
      ]);
      setWorkflows(wfList);
      setVersions(verList);
    } catch (err: any) {
      setError(err.message || 'Failed to load approvals and audit log');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useRealtimeEvent(['approval.required', 'recovery.executed', 'schedule.updated'], () => {
    loadData();
  });

  const handleApprove = async (workflowId: string, approved: boolean) => {
    setActionLoading(true);
    try {
      await api.approveWorkflow(
        workflowId,
        approved,
        approved ? 'Approved by manager in Approval Center' : 'Rejected by manager'
      );
      await loadData();
    } catch (err: any) {
      alert('Action failed: ' + err.message);
    } finally {
      setActionLoading(false);
    }
  };

  const handleResetDemo = async () => {
    if (!confirm('Are you sure you want to reset the workshop demo state back to baseline Schedule Version 1?')) {
      return;
    }
    setActionLoading(true);
    try {
      await api.resetDemo();
      alert('Workshop state reset successfully to deterministic baseline.');
      await loadData();
    } catch (err: any) {
      alert('Reset failed: ' + err.message);
    } finally {
      setActionLoading(false);
    }
  };

  const pendingApprovals = workflows.filter((w) => w.current_stage === 'APPROVAL_GATE');
  const completedWorkflows = workflows.filter((w) => w.current_stage === 'COMPLETED');

  if (loading && workflows.length === 0 && versions.length === 0) {
    return <LoadingSpinner size="lg" label="Loading governance & audit records..." />;
  }

  if (error && workflows.length === 0) {
    return <ErrorState message={error} onRetry={loadData} />;
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-white">Approvals & Governance Audit</h1>
          <p className="text-xs text-slate-400 mt-1">
            Human-in-the-loop decision queue, autonomous execution ledger, and immutable schedule versions
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Tabs */}
          <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900/80 p-0.5 text-xs font-medium">
            <button
              onClick={() => setActiveTab('pending')}
              className={`px-3.5 py-1.5 rounded-md transition-colors ${
                activeTab === 'pending' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Pending ({pendingApprovals.length})
            </button>
            <button
              onClick={() => setActiveTab('versions')}
              className={`px-3.5 py-1.5 rounded-md transition-colors ${
                activeTab === 'versions' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Schedule Versions ({versions.length})
            </button>
            <button
              onClick={() => setActiveTab('history')}
              className={`px-3.5 py-1.5 rounded-md transition-colors ${
                activeTab === 'history' ? 'bg-blue-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Action History ({completedWorkflows.length})
            </button>
          </div>

          {/* Reset Demo Button */}
          <button
            onClick={handleResetDemo}
            disabled={actionLoading}
            className="px-3 py-1.5 rounded-lg border border-red-900/60 bg-red-950/40 hover:bg-red-900/60 text-xs font-mono text-red-300 transition-colors"
          >
            Reset Demo
          </button>
        </div>
      </div>

      {activeTab === 'pending' ? (
        /* Pending Approvals Queue */
        <div className="space-y-4">
          {pendingApprovals.length === 0 ? (
            <div className="p-12 text-center rounded-xl border border-slate-800 bg-slate-900/40 text-xs text-slate-400">
              No plans waiting for approval. Autonomous dispatch is currently running smoothly.
            </div>
          ) : (
            pendingApprovals.map((wf) => {
              const proposed: any = wf.proposed_plan;
              const report: any = wf.impact_report;
              const policy: any = wf.policy_decision;

              return (
                <div
                  key={wf.workflow_id}
                  className="rounded-xl border border-amber-500/50 bg-slate-900/80 p-6 space-y-4 shadow-xl"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-800 pb-3">
                    <div className="flex items-center gap-3">
                      <span className="font-mono text-sm font-bold text-white">
                        Workflow WF-{wf.workflow_id.slice(-6)}
                      </span>
                      <span className="text-xs px-2.5 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/30 font-mono">
                        APPROVAL REQUIRED
                      </span>
                    </div>
                    <span className="text-xs text-slate-400 font-mono">
                      Policy: {policy?.autonomy_level || 'LEVEL_1_ASSIST'}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    <div>
                      <span className="text-[10px] uppercase font-mono text-slate-400">Impact Summary</span>
                      <p className="text-slate-200 mt-1">{report?.root_cause || 'Operational disruption analyzed.'}</p>
                      <div className="text-[11px] text-slate-400 mt-2 font-mono">
                        Directly Affected: {report?.directly_affected_jobs?.length ?? 0} jobs • Downstream: {report?.downstream_affected_jobs?.length ?? 0} jobs
                      </div>
                    </div>

                    <div>
                      <span className="text-[10px] uppercase font-mono text-slate-400">Proposed Recovery Plan</span>
                      <p className="text-slate-200 mt-1">{proposed?.explanation || 'Feasible schedule computed.'}</p>
                      <div className="text-[11px] text-emerald-400 mt-2 font-mono">
                        Solver: {proposed?.solver_status || 'OPTIMAL'} • Churn: {proposed?.changed_assignments?.length ?? 0} changes • Stable: {proposed?.unchanged_assignments?.length ?? 0}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-800">
                    <button
                      onClick={() => handleApprove(wf.workflow_id, false)}
                      disabled={actionLoading}
                      className="px-4 py-2 rounded-lg border border-red-800 bg-red-950/40 hover:bg-red-900/60 text-xs font-semibold text-red-300 transition-colors"
                    >
                      Reject Plan
                    </button>
                    <button
                      onClick={() => handleApprove(wf.workflow_id, true)}
                      disabled={actionLoading}
                      className="px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-bold text-white shadow-lg shadow-emerald-600/20 transition-colors"
                    >
                      {actionLoading ? 'Committing...' : 'Approve & Commit Schedule →'}
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      ) : activeTab === 'versions' ? (
        /* Schedule Versions Timeline */
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 overflow-hidden shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 font-mono">
                <tr>
                  <th className="p-3.5">Version</th>
                  <th className="p-3.5">Label</th>
                  <th className="p-3.5">Status</th>
                  <th className="p-3.5">Solver Status</th>
                  <th className="p-3.5">Stability Score</th>
                  <th className="p-3.5">Total Delay</th>
                  <th className="p-3.5">Committed By</th>
                  <th className="p-3.5 text-right">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {versions.map((ver) => (
                  <tr key={ver.id} className="hover:bg-slate-800/20 transition-colors">
                    <td className="p-3.5 font-mono font-bold text-white">
                      <div className="flex items-center gap-2">
                        <span>v{ver.version_number}</span>
                        {ver.is_active && (
                          <span className="text-[9px] px-1.5 py-0.2 rounded bg-emerald-500/20 text-emerald-400 font-mono font-bold border border-emerald-500/30">
                            ACTIVE
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="p-3.5 text-slate-200 font-semibold">{ver.label}</td>
                    <td className="p-3.5">
                      <StatusBadge state={ver.status} />
                    </td>
                    <td className="p-3.5 font-mono text-emerald-400">{ver.solver_status}</td>
                    <td className="p-3.5 font-mono text-slate-300">{ver.stability_score.toFixed(1)} / 100</td>
                    <td className="p-3.5 font-mono text-amber-400">+{ver.total_delay_min} min</td>
                    <td className="p-3.5 text-slate-400 capitalize">{ver.created_by}</td>
                    <td className="p-3.5 text-right font-mono text-slate-400">{formatIST(ver.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        /* Action History */
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
          {completedWorkflows.length === 0 ? (
            <div className="text-center py-8 text-xs text-slate-400">No recovery workflows executed yet.</div>
          ) : (
            completedWorkflows.map((wf) => (
              <div
                key={wf.workflow_id}
                className="p-3.5 rounded-lg border border-slate-800 bg-slate-950/60 flex items-center justify-between text-xs"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-white">WF-{wf.workflow_id.slice(-6)}</span>
                    <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 font-mono font-semibold">
                      EXECUTED
                    </span>
                  </div>
                  <p className="text-slate-300">
                    {wf.proposed_plan ? (wf.proposed_plan as any).explanation : 'Successfully re-optimized schedule'}
                  </p>
                </div>
                <div className="text-right font-mono text-slate-400 text-[11px]">
                  Stages: {wf.stage_history?.join(' → ') || 'COMPLETED'}
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
