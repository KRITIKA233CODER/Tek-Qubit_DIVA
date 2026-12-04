'use client';

import React, { useEffect, useState, useCallback } from 'react';
import { api, type WorkflowState, type DisruptionEvent } from '@/lib/api';
import { useRealtimeEvent } from '@/lib/realtime';
import { LoadingSpinner, ErrorState } from '@/components/LoadingSpinner';
import { StatusBadge } from '@/components/StatusBadge';
import { WORKFLOW_STAGES, formatTime, formatIST } from '@/lib/utils';

export default function DisruptionRecoveryPage() {
  const [workflows, setWorkflows] = useState<WorkflowState[]>([]);
  const [selectedWorkflow, setSelectedWorkflow] = useState<WorkflowState | null>(null);
  const [disruptions, setDisruptions] = useState<DisruptionEvent[]>([]);
  const [rawText, setRawText] = useState('');
  const [autonomyLevel, setAutonomyLevel] = useState('LEVEL_1_ASSIST');
  const [submitting, setSubmitting] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [wfs, evts] = await Promise.all([
        api.listWorkflows(),
        api.listEvents(),
      ]);
      setWorkflows(wfs);
      setDisruptions(evts);

      // Select active or latest workflow
      if (wfs.length > 0) {
        setSelectedWorkflow((prev) => {
          if (!prev) return wfs[0];
          const updated = wfs.find((w) => w.workflow_id === prev.workflow_id);
          return updated || wfs[0];
        });
      }
    } catch (err: any) {
      setError(err.message || 'Failed to load recovery workflows');
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Real-time updates on recovery stages
  useRealtimeEvent(
    ['recovery.started', 'recovery.plan_generated', 'approval.required', 'recovery.executed', 'disruption.created'],
    () => {
      loadData();
    }
  );

  const handleTriggerRecovery = async (customPrompt?: string) => {
    const textToSubmit = customPrompt || rawText;
    if (!textToSubmit.trim()) return;

    setSubmitting(true);
    setError(null);
    try {
      const newWf = await api.startWorkflow(textToSubmit, autonomyLevel);
      setRawText('');
      await loadData();
      setSelectedWorkflow(newWf);
    } catch (err: any) {
      setError(err.message || 'Failed to start recovery workflow');
    } finally {
      setSubmitting(false);
    }
  };

  const handleApprove = async (workflowId: string, approved: boolean) => {
    setActionLoading(true);
    try {
      const updated = await api.approveWorkflow(
        workflowId,
        approved,
        approved ? 'Approved by workshop dispatch manager.' : 'Rejected by manager.'
      );
      setSelectedWorkflow(updated);
      await loadData();
    } catch (err: any) {
      alert('Approval action failed: ' + err.message);
    } finally {
      setActionLoading(false);
    }
  };

  const currentStageIndex = (stage: string) => {
    const idx = WORKFLOW_STAGES.findIndex((s) => s.key === stage);
    return idx >= 0 ? idx : 0;
  };

  const proposedPlan: any = selectedWorkflow?.proposed_plan;
  const candidatePlans: any = selectedWorkflow?.candidate_plans;
  const impactReport: any = selectedWorkflow?.impact_report;
  const policyDecision: any = selectedWorkflow?.policy_decision;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-slate-800 pb-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold tracking-tight text-white">Disruption Recovery Centre</h1>
              <span className="text-xs font-mono font-semibold px-2.5 py-0.5 rounded-full bg-red-500/10 text-red-400 border border-red-500/30">
                Autonomous AI & CP-SAT Engine
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Multi-agent recovery: Event Intelligence → NetworkX Ripple Impact → OR-Tools CP-SAT Repair → Governance Gate
            </p>
          </div>

          {/* Autonomy Level Control */}
          <div className="flex items-center gap-2">
            <span className="text-xs font-mono text-slate-400">Autonomy Policy:</span>
            <select
              aria-label="Autonomy Policy"
              value={autonomyLevel}
              onChange={(e) => setAutonomyLevel(e.target.value)}
              className="bg-slate-900 border border-slate-800 text-xs text-slate-200 rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-blue-500 font-mono"
            >
              <option value="LEVEL_1_ASSIST">Level 1: Assist Mode (Manager Approval)</option>
              <option value="LEVEL_2_CONDITIONAL">Level 2: Conditional (Auto Low-Risk)</option>
              <option value="LEVEL_3_POLICY">Level 3: Policy-Based Autonomy</option>
            </select>
          </div>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={loadData} />}

      {/* Disruption Simulator & Inbound Message Box */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-400 font-mono">
            Report or Simulate Operational Disruption
          </h2>
          <span className="text-[11px] text-slate-400">Structured extraction by Event Intelligence Agent</span>
        </div>

        {/* Quick Simulator Buttons */}
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => handleTriggerRecovery('Brake pads for JOB-001 KA-01-MJ-4821 arriving 90 minutes late from vendor')}
            disabled={submitting}
            className="px-3 py-1.5 rounded-lg border border-slate-800 bg-slate-950/60 hover:bg-slate-800 text-xs text-slate-300 font-mono transition-colors"
          >
            📦 Scenario 1: 90m Part Delay (KA-01-MJ-4821)
          </button>
          <button
            onClick={() => handleTriggerRecovery('Suresh Gowda TECH-02 reported sick today, full day absence')}
            disabled={submitting}
            className="px-3 py-1.5 rounded-lg border border-slate-800 bg-slate-950/60 hover:bg-slate-800 text-xs text-slate-300 font-mono transition-colors"
          >
            👨‍🔧 Scenario 2: Specialist Tech Absence (TECH-02)
          </button>
          <button
            onClick={() => handleTriggerRecovery('Customer for JOB-001 KA-01-MJ-4821 has no-showed and confirmed cancellation')}
            disabled={submitting}
            className="px-3 py-1.5 rounded-lg border border-slate-800 bg-slate-950/60 hover:bg-slate-800 text-xs text-slate-300 font-mono transition-colors"
          >
            🚫 Scenario 3: Customer No-Show (JOB-001)
          </button>
          <button
            onClick={() => handleTriggerRecovery('Urgent walk-in for JOB-005 KA-01-EV-2026 arrived, needs immediate EV diagnostics')}
            disabled={submitting}
            className="px-3 py-1.5 rounded-lg border border-slate-800 bg-slate-950/60 hover:bg-slate-800 text-xs text-slate-300 font-mono transition-colors"
          >
            🚨 Scenario 4: Urgent EV Walk-in (JOB-005)
          </button>
        </div>

        {/* Custom Message Text Area */}
        <div className="flex gap-3">
          <input
            type="text"
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder="Or enter shop-floor message in English or Hinglish (e.g., 'Oil filter delayed by 45 mins for job JOB-002')..."
            className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-4 py-2 text-xs text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
          />
          <button
            onClick={() => handleTriggerRecovery()}
            disabled={submitting || !rawText.trim()}
            className="px-5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-xs font-semibold text-white transition-colors"
          >
            {submitting ? 'Analyzing...' : 'Dispatch Engine →'}
          </button>
        </div>
      </div>

      {/* Active Workflows Ribbon */}
      {workflows.length > 0 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <span className="text-xs font-mono text-slate-400 shrink-0">Workflows:</span>
          {workflows.map((wf) => {
            const isSel = selectedWorkflow?.workflow_id === wf.workflow_id;
            return (
              <button
                key={wf.workflow_id}
                onClick={() => setSelectedWorkflow(wf)}
                className={`px-3 py-1.5 rounded-lg text-xs font-mono border transition-all shrink-0 ${
                  isSel
                    ? 'bg-blue-600/20 border-blue-500 text-white font-bold'
                    : 'bg-slate-900 border-slate-800 text-slate-400 hover:text-white'
                }`}
              >
                WF-{wf.workflow_id.slice(-6)} • {wf.current_stage}
              </button>
            );
          })}
        </div>
      )}

      {/* Main Recovery Detail Pane */}
      {selectedWorkflow ? (
        <div className="space-y-6">
          {/* Workflow Stepper Bar */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
            <div className="flex items-center justify-between mb-4">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400 font-mono">
                Workflow Orchestration Stages (LangGraph)
              </span>
              <span className="text-xs font-mono text-blue-400 font-semibold">
                Status: {selectedWorkflow.current_stage}
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
              {WORKFLOW_STAGES.map((stg, idx) => {
                const currentIdx = currentStageIndex(selectedWorkflow.current_stage);
                const isPassed = idx < currentIdx || selectedWorkflow.current_stage === 'COMPLETED';
                const isCurrent = idx === currentIdx && selectedWorkflow.current_stage !== 'COMPLETED';

                return (
                  <div
                    key={stg.key}
                    className={`p-2.5 rounded-lg border text-center text-xs flex flex-col justify-between h-16 transition-all ${
                      isCurrent
                        ? 'border-blue-500 bg-blue-950/40 text-blue-300 font-bold shadow-lg shadow-blue-500/10'
                        : isPassed
                        ? 'border-emerald-600/40 bg-emerald-950/20 text-emerald-400'
                        : 'border-slate-800/80 bg-slate-950/40 text-slate-400'
                    }`}
                  >
                    <span className="text-[10px] font-mono opacity-60">Step {idx + 1}</span>
                    <span className="text-[11px] leading-tight">{stg.label}</span>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Human-in-the-Loop Approval Banner (if pending) */}
          {selectedWorkflow.current_stage === 'APPROVAL_GATE' && (
            <div className="rounded-xl border border-amber-500/50 bg-amber-950/30 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 animate-in fade-in">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="text-xl">⚠️</span>
                  <h3 className="text-sm font-bold text-amber-300">Manager Approval Required</h3>
                  <span className="text-xs px-2 py-0.5 rounded bg-amber-900/50 text-amber-200 font-mono">
                    Assist Mode
                  </span>
                </div>
                <p className="text-xs text-slate-300">
                  {policyDecision?.decision_reason || 'CP-SAT recovery plan generated. Review trade-offs below before commit.'}
                </p>
              </div>

              <div className="flex items-center gap-3 shrink-0">
                <button
                  onClick={() => handleApprove(selectedWorkflow.workflow_id, false)}
                  disabled={actionLoading}
                  className="px-4 py-2 rounded-lg border border-red-800 bg-red-950/50 hover:bg-red-900/60 text-xs font-semibold text-red-300 transition-colors"
                >
                  Reject Plan
                </button>
                <button
                  onClick={() => handleApprove(selectedWorkflow.workflow_id, true)}
                  disabled={actionLoading}
                  className="px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-bold text-white shadow-lg shadow-emerald-600/20 transition-colors"
                >
                  {actionLoading ? 'Committing...' : 'Approve & Execute Plan →'}
                </button>
              </div>
            </div>
          )}

          {/* Impact Analysis & Solver Trade-offs Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Impact Report Card */}
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 font-mono">
                  NetworkX Dependency Impact Ripple
                </h3>
                <span className="text-xs font-mono text-red-400">
                  {impactReport?.event_type || 'DISRUPTION'}
                </span>
              </div>

              <div className="space-y-3 text-xs">
                <div>
                  <span className="text-slate-400 font-mono uppercase text-[10px]">Root Cause</span>
                  <div className="text-slate-200 font-semibold mt-0.5">
                    {impactReport?.root_cause || 'Awaiting disruption analysis...'}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 pt-2">
                  <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800">
                    <span className="text-[10px] uppercase font-mono text-slate-400">Directly Affected Jobs</span>
                    <div className="text-lg font-bold text-red-400 mt-1">
                      {impactReport?.directly_affected_jobs?.length ?? 0}
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800">
                    <span className="text-[10px] uppercase font-mono text-slate-400">Downstream Ripple Jobs</span>
                    <div className="text-lg font-bold text-amber-400 mt-1">
                      {impactReport?.downstream_affected_jobs?.length ?? 0}
                    </div>
                  </div>
                </div>

                {impactReport?.affected_customers && impactReport.affected_customers.length > 0 && (
                  <div className="p-3 rounded-lg bg-red-950/30 border border-red-900/40 space-y-1">
                    <span className="text-[10px] uppercase font-mono text-red-400 font-bold">
                      Customer SLAs Impacted ({impactReport.affected_customers.length})
                    </span>
                    {impactReport.affected_customers.map((c: any, i: number) => (
                      <div key={i} className="text-[11px] text-slate-300 flex justify-between">
                        <span>{c.customer_name} ({c.job_code})</span>
                        <span className="text-red-400 font-mono">+{c.delay_minutes} min delay</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Solver Recovery Candidate Comparison */}
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 font-mono">
                  CP-SAT Solver Recovery Plans
                </h3>
                <span className="text-xs font-mono text-emerald-400 font-semibold">
                  Status: {proposedPlan?.solver_status || 'SOLVING'}
                </span>
              </div>

              {proposedPlan ? (
                <div className="space-y-4 text-xs">
                  {/* Candidates Comparison Pills */}
                  {candidatePlans && (
                    <div className="grid grid-cols-2 gap-3">
                      <div className="p-3 rounded-lg border border-blue-500/40 bg-blue-950/20 space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-blue-400">Stability-Aware (Recommended)</span>
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 font-mono">Active</span>
                        </div>
                        <div className="text-slate-300 text-[11px]">
                          Minimizes shop-floor churn & preserves unaffected slots.
                        </div>
                        <div className="text-[10px] text-slate-400 font-mono pt-1">
                          Objective: {candidatePlans.STABILITY_AWARE?.objective_score?.toFixed(1) || '0'}
                        </div>
                      </div>

                      <div className="p-3 rounded-lg border border-slate-800 bg-slate-950/40 space-y-1 opacity-70">
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-slate-300">Standard Recovery</span>
                        </div>
                        <div className="text-slate-400 text-[11px]">
                          Fast operational recovery without stability penalty.
                        </div>
                        <div className="text-[10px] text-slate-400 font-mono pt-1">
                          Objective: {candidatePlans.STANDARD?.objective_score?.toFixed(1) || '0'}
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Objective Breakdown Stats */}
                  <div className="grid grid-cols-3 gap-2 text-center">
                    <div className="p-2 rounded bg-slate-950/80 border border-slate-800">
                      <div className="text-[10px] uppercase font-mono text-slate-400">Changed Jobs</div>
                      <div className="text-base font-bold text-white mt-0.5">
                        {proposedPlan.changed_assignments?.length ?? 0}
                      </div>
                    </div>
                    <div className="p-2 rounded bg-slate-950/80 border border-slate-800">
                      <div className="text-[10px] uppercase font-mono text-slate-400">Unchanged (Stable)</div>
                      <div className="text-base font-bold text-emerald-400 mt-0.5">
                        {proposedPlan.unchanged_assignments?.length ?? 0}
                      </div>
                    </div>
                    <div className="p-2 rounded bg-slate-950/80 border border-slate-800">
                      <div className="text-[10px] uppercase font-mono text-slate-400">Solve Time</div>
                      <div className="text-base font-bold text-blue-400 mt-0.5 font-mono">
                        {proposedPlan.solve_duration_ms ? `${Math.round(proposedPlan.solve_duration_ms)}ms` : '—'}
                      </div>
                    </div>
                  </div>

                  <p className="text-slate-300 text-[11px] leading-relaxed bg-slate-950/60 p-3 rounded-lg border border-slate-800">
                    {proposedPlan.explanation || 'Schedule repaired with minimal reassignment churn.'}
                  </p>
                </div>
              ) : (
                <div className="py-12 text-center text-xs text-slate-400">
                  Select a workflow or trigger a disruption above to view solver plans.
                </div>
              )}
            </div>
          </div>

          {/* Changed Assignments Diff (Before vs After) */}
          {proposedPlan?.changed_assignments && proposedPlan.changed_assignments.length > 0 && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 font-mono">
                Assignment Modifications (Before vs After Recovery)
              </h3>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 font-mono">
                    <tr>
                      <th className="p-3">Job Code</th>
                      <th className="p-3">Title</th>
                      <th className="p-3">Previous Allocation</th>
                      <th className="p-3">New Allocation</th>
                      <th className="p-3">Time Delta</th>
                      <th className="p-3">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {proposedPlan.changed_assignments.map((chg: any, i: number) => (
                      <tr key={i} className="hover:bg-slate-800/20">
                        <td className="p-3 font-mono font-bold text-white">{chg.job_code}</td>
                        <td className="p-3 text-slate-300">{chg.job_title}</td>
                        <td className="p-3 font-mono text-slate-400">
                          {chg.previous_bay_code || '—'} • {chg.previous_technician_code || '—'}
                        </td>
                        <td className="p-3 font-mono text-emerald-400 font-semibold">
                          {chg.new_bay_code} • {chg.new_technician_code}
                        </td>
                        <td className="p-3 font-mono text-amber-400">
                          {chg.start_time_delta_minutes > 0 ? `+${chg.start_time_delta_minutes}m` : '0m'}
                        </td>
                        <td className="p-3 text-slate-400">{chg.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="py-16 text-center text-slate-400 text-xs border border-slate-800 rounded-xl bg-slate-900/40">
          No recovery workflow selected. Use the triggers above to simulate a disruption scenario.
        </div>
      )}
    </div>
  );
}
