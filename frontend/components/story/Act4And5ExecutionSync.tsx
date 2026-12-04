'use client';

import React from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircle2,
  ShieldCheck,
  Smartphone,
  Play,
  Pause,
  Square,
  AlertTriangle,
  Bell,
  Clock,
  Brain,
  ArrowRight,
  Sparkles,
  Wrench,
  RefreshCw,
  ClipboardCheck,
} from 'lucide-react';
import {
  minToTimeLabel,
  type StoryScenario,
} from '@/lib/storyModeData';

export interface TimeAuditEntry {
  id: string;
  jobCode: string;
  plannedWindow: string;
  actualStart: string;
  startVarianceMin: number;
  status: string;
  projectedFinish: string;
}

interface Act4And5ExecutionSyncProps {
  scenario: StoryScenario;
  selectedCandidateId: 'A' | 'B' | 'C';
  planApproved: boolean;
  onApprovePlan: () => void;
  techJobState: 'ready' | 'running' | 'paused' | 'overrun' | 'completed';
  startOffsetMin: number; // 0 for on-time start, 10 for +10m late start
  elapsedSimMin: number;
  auditEntries: TimeAuditEntry[];
  onStartTechJob: (lateStartOffsetMin: number) => void;
  onPauseTechJob: () => void;
  onCompleteTechJob: () => void;
  onSimulateOverrun: () => void;
  retrainApproved: boolean;
  onApproveRetrain: () => void;
}

export function Act4And5ExecutionSync({
  scenario,
  selectedCandidateId,
  planApproved,
  onApprovePlan,
  techJobState,
  startOffsetMin,
  elapsedSimMin,
  auditEntries,
  onStartTechJob,
  onPauseTechJob,
  onCompleteTechJob,
  onSimulateOverrun,
  retrainApproved,
  onApproveRetrain,
}: Act4And5ExecutionSyncProps) {
  const chosenPlan =
    scenario.solverData.stage3.candidates.find((c) => c.id === selectedCandidateId) ||
    scenario.solverData.stage3.candidates[1];
  const mobile = scenario.mobileTech;
  const primaryTask = mobile.assignedQueue[0];
  const hasOverrun =
    techJobState === 'overrun' || elapsedSimMin > primaryTask.durationMin;
  const pctElapsed = Math.min(
    100,
    Math.round((elapsedSimMin / primaryTask.durationMin) * 100)
  );

  const actualStartMin = primaryTask.plannedStartMin + startOffsetMin;
  const projectedEndMin =
    techJobState === 'ready'
      ? primaryTask.plannedEndMin
      : actualStartMin + Math.max(primaryTask.durationMin, elapsedSimMin);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* LEFT 7 COLS: Manager Confirmation, Final Roster Matrix & ML Retrain */}
      <div className="lg:col-span-7 space-y-5">
        {/* Manager Confirmation & Roster Assignment Card */}
        <div className="glass-panel rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-neutral-900/10 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-neutral-950 text-white">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-editorial text-lg font-semibold text-neutral-950">
                  Phase 4 · Confirm Recovery Plan &amp; Assign Technicians
                </h3>
                <p className="text-[11px] font-mono text-neutral-600">
                  Selected: {chosenPlan.name} · {scenario.solverData.stage5.thresholdRule}
                </p>
              </div>
            </div>

            {planApproved ? (
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-md bg-emerald-50 border border-emerald-800/35 text-xs font-mono font-bold text-emerald-900">
                <CheckCircle2 className="w-4 h-4" />
                CONFIRMED · SCHEDULE v2 LIVE
              </span>
            ) : (
              <span className="px-3 py-1 rounded-md bg-amber-50 border border-amber-800/35 text-xs font-mono font-bold text-amber-900">
                PENDING CONFIRMATION
              </span>
            )}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
            <div className="p-3 rounded-xl border border-neutral-900/15 bg-white/80">
              <div className="text-[10px] text-neutral-500">ACTIVE CASE</div>
              <div className="font-bold text-neutral-950 mt-0.5">Case {chosenPlan.id}</div>
            </div>
            <div className="p-3 rounded-xl border border-neutral-900/15 bg-white/80">
              <div className="text-[10px] text-neutral-500">STABILITY SCORE</div>
              <div className="text-lg font-black text-neutral-950 mt-0.5">
                {chosenPlan.stabilityScore}%
              </div>
            </div>
            <div className="p-3 rounded-xl border border-neutral-900/15 bg-white/80">
              <div className="text-[10px] text-neutral-500">PEACE / GRACE</div>
              <div className="text-lg font-black text-neutral-950 mt-0.5">
                {chosenPlan.peaceTimeMin}m / {chosenPlan.graceTimeMin}m
              </div>
            </div>
            <div className="p-3 rounded-xl border border-neutral-900/15 bg-white/80">
              <div className="text-[10px] text-neutral-500">ML SCORE</div>
              <div className="text-lg font-black text-neutral-950 mt-0.5">
                {chosenPlan.mlCompositeScore}
              </div>
            </div>
          </div>

          {/* Final Technician-Bay Allocation Table after Confirm */}
          <div className="space-y-2">
            <div className="text-[11px] font-mono font-bold uppercase text-neutral-700">
              Final Slot &amp; Technician Assignments ({chosenPlan.slots.length} Active Work Orders)
            </div>
            <div className="overflow-x-auto rounded-xl border border-neutral-900/15 bg-white/90">
              <table className="w-full text-left text-[11px] font-mono">
                <thead>
                  <tr className="border-b border-neutral-900/10 text-neutral-500 bg-neutral-50">
                    <th className="py-2 px-3">Job</th>
                    <th className="py-2 px-3">Bay</th>
                    <th className="py-2 px-3">Assigned Technician</th>
                    <th className="py-2 px-3">Final Window</th>
                    <th className="py-2 px-3">Change Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-900/10">
                  {chosenPlan.slots.map((s) => (
                    <tr key={s.id} className="text-neutral-900">
                      <td className="py-2 px-3 font-bold">{s.jobCode}</td>
                      <td className="py-2 px-3">{s.bayLabel}</td>
                      <td className="py-2 px-3 font-semibold">{s.techName}</td>
                      <td className="py-2 px-3 font-bold">
                        {minToTimeLabel(s.startMin)}–{minToTimeLabel(s.endMin)} ({s.durationMin}m)
                      </td>
                      <td className="py-2 px-3">
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                            s.changeType === 'UNCHANGED'
                              ? 'bg-neutral-100 text-neutral-700'
                              : 'bg-neutral-950 text-white'
                          }`}
                        >
                          {s.changeType}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {!planApproved ? (
            <button
              onClick={onApprovePlan}
              className="w-full py-3 rounded-xl glass-obsidian hover:bg-neutral-800 text-white font-mono font-bold text-xs tracking-wide transition-all flex items-center justify-center gap-2 cursor-pointer"
            >
              <CheckCircle2 className="w-4 h-4" />
              <span>Confirm Schedule v2 &rarr; Dispatch Work Queue to Technician App</span>
            </button>
          ) : (
            <div className="p-3 rounded-xl border border-emerald-800/30 bg-emerald-50/80 text-xs font-mono text-emerald-950 flex flex-wrap items-center justify-between gap-2">
              <span>
                ✓ Assigned {mobile.assignedQueue.length} jobs directly to {mobile.techName} ({mobile.employeeCode})
              </span>
              <span className="font-bold">Commit ID #SV-002</span>
            </div>
          )}
        </div>

        {/* Time Audit Ledger & ML Retrain Queue */}
        <div className="glass-panel rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-900/10 pb-3">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-lg bg-neutral-950 text-white">
                <ClipboardCheck className="w-5 h-5" />
              </div>
              <div>
                <h3 className="font-editorial text-lg font-semibold text-neutral-950">
                  Phase 5 · Start-Time Audit Ledger &amp; ML Retrain Queue
                </h3>
                <p className="text-[11px] font-mono text-neutral-600">
                  Every Start / Pause / Overrun button press audits actual vs planned timestamps
                </p>
              </div>
            </div>

            {hasOverrun && (
              <span
                className={`px-2.5 py-1 rounded text-[10px] font-mono font-bold border ${
                  retrainApproved
                    ? 'bg-emerald-50 text-emerald-900 border-emerald-800/30'
                    : 'bg-amber-50 text-amber-900 border-amber-800/35'
                }`}
              >
                {retrainApproved ? 'ML RETRAIN APPROVED ✓' : 'LOGGED FOR ML RETRAIN'}
              </span>
            )}
          </div>

          {/* Audit Ledger Table */}
          {auditEntries.length === 0 ? (
            <div className="p-4 rounded-xl border border-dashed border-neutral-900/20 bg-white/50 text-xs font-mono text-neutral-600 text-center">
              Confirm Schedule v2, then press <strong>Start Job</strong> inside the Technician Mobile App to record Start-Time Audit entries.
            </div>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-neutral-900/15 bg-white/90">
              <table className="w-full text-left text-[11px] font-mono">
                <thead>
                  <tr className="border-b border-neutral-900/10 text-neutral-500 bg-neutral-50">
                    <th className="py-2 px-3">Job</th>
                    <th className="py-2 px-3">Planned Window</th>
                    <th className="py-2 px-3">Actual Start</th>
                    <th className="py-2 px-3">Start Variance</th>
                    <th className="py-2 px-3">Projected Finish</th>
                    <th className="py-2 px-3">Audit Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-900/10">
                  {auditEntries.map((row) => (
                    <tr key={row.id} className="text-neutral-900">
                      <td className="py-2 px-3 font-bold">{row.jobCode}</td>
                      <td className="py-2 px-3">{row.plannedWindow}</td>
                      <td className="py-2 px-3 font-bold">{row.actualStart}</td>
                      <td
                        className={`py-2 px-3 font-bold ${
                          row.startVarianceMin > 0 ? 'text-rose-800' : 'text-emerald-800'
                        }`}
                      >
                        {row.startVarianceMin > 0 ? `+${row.startVarianceMin}m late` : '0m (On Time)'}
                      </td>
                      <td className="py-2 px-3">{row.projectedFinish}</td>
                      <td className="py-2 px-3 font-bold">{row.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* ML Retrain Queue Card on Overrun */}
          {hasOverrun && (
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              className="space-y-3 pt-1"
            >
              <div className="p-3 rounded-xl border border-neutral-900/20 bg-neutral-100 text-xs font-mono text-neutral-900 flex items-center gap-2.5">
                <RefreshCw className="w-4 h-4 shrink-0" />
                <span>
                  Downstream slots recalculated on Timetable v3 (+{mobile.overrunAddedMin}m absorbed with 15m Peace Buffer intact).
                </span>
              </div>

              <div className="p-3.5 rounded-xl border border-neutral-900/20 bg-white space-y-2 text-xs font-mono">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-neutral-950 flex items-center gap-1.5">
                    <Brain className="w-4 h-4" />
                    {mobile.retrainSample.targetModel}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-rose-900 text-white font-bold">
                    Overrun +{mobile.retrainSample.deltaMin}m
                  </span>
                </div>
                <div className="text-[11px] text-neutral-700 bg-neutral-50 px-2.5 py-1.5 rounded border border-neutral-900/10">
                  Features: {mobile.retrainSample.featureVector} · Planned: {mobile.retrainSample.plannedMin}m &rarr; Actual: {mobile.retrainSample.actualMin}m
                </div>
                <div className="text-[11px] text-neutral-800">
                  Drift Insight: {mobile.retrainSample.confidenceDrift}
                </div>
              </div>

              {!retrainApproved ? (
                <button
                  onClick={onApproveRetrain}
                  className="w-full py-2.5 rounded-xl glass-obsidian hover:bg-neutral-800 text-white font-mono font-bold text-xs flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Sparkles className="w-4 h-4" />
                  <span>Manager: Approve Retrain Sample into ML Dataset</span>
                </button>
              ) : (
                <div className="p-2.5 rounded-xl border border-emerald-800/35 bg-emerald-50 text-xs font-mono text-emerald-950 text-center font-bold">
                  ✓ Sample #ML-RT-408 committed to supervised retraining pipeline
                </div>
              )}
            </motion.div>
          )}
        </div>
      </div>

      {/* RIGHT 5 COLS: Side-by-Side Technician Mobile App (Assigned Queue + Start-Time Audit) */}
      <div className="lg:col-span-5 flex justify-center">
        <div className="w-full max-w-[390px] rounded-[2.4rem] border-[6px] border-neutral-950 bg-neutral-50 shadow-2xl overflow-hidden">
          {/* Phone Top Bar */}
          <div className="bg-neutral-950 text-white px-6 py-3 flex items-center justify-between">
            <span className="text-[11px] font-mono font-bold">GARAGEOS Tech</span>
            <div className="w-16 h-3 rounded-full bg-neutral-800" />
            <span className="text-[10px] font-mono text-emerald-400 font-bold">SYNCED</span>
          </div>

          <div className="p-4 space-y-4 text-neutral-950">
            {/* Tech Identity */}
            <div className="flex items-center justify-between border-b border-neutral-900/10 pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-full bg-neutral-950 text-white flex items-center justify-center font-mono font-bold text-xs">
                  {mobile.employeeCode.slice(-2)}
                </div>
                <div>
                  <div className="text-xs font-bold">{mobile.techName}</div>
                  <div className="text-[10px] font-mono text-neutral-600">
                    {mobile.employeeCode} · Assigned Work Queue
                  </div>
                </div>
              </div>
              <Smartphone className="w-4 h-4 text-neutral-500" />
            </div>

            {/* Push Alert */}
            {planApproved ? (
              <div className="p-3 rounded-xl border border-neutral-900/20 bg-white shadow-sm space-y-1">
                <div className="flex items-center gap-1.5 text-[11px] font-mono font-bold text-neutral-950">
                  <Bell className="w-3.5 h-3.5" />
                  <span>{mobile.pushTitle}</span>
                </div>
                <p className="text-[11px] text-neutral-700 leading-snug">{mobile.pushBody}</p>
              </div>
            ) : (
              <div className="p-3 rounded-xl border border-dashed border-neutral-900/20 bg-white/60 text-[11px] font-mono text-neutral-500 text-center">
                Awaiting Manager Confirmation to unlock assigned jobs...
              </div>
            )}

            {/* Assigned Jobs List in Technician App */}
            {planApproved && (
              <div className="space-y-2">
                <div className="text-[10px] font-mono uppercase font-bold text-neutral-500">
                  Today&apos;s Assigned Jobs ({mobile.assignedQueue.length})
                </div>
                {mobile.assignedQueue.map((item) => (
                  <div
                    key={item.jobCode}
                    className={`p-3 rounded-xl border text-xs space-y-1 ${
                      item.isPrimaryDemoTask
                        ? 'bg-white border-neutral-950 shadow-sm'
                        : 'bg-white/60 border-neutral-900/15 text-neutral-600'
                    }`}
                  >
                    <div className="flex items-center justify-between font-mono">
                      <span className="font-bold text-neutral-950">
                        #{item.order} · {item.jobCode}
                      </span>
                      <span className="font-bold">
                        {minToTimeLabel(item.plannedStartMin)}–{minToTimeLabel(item.plannedEndMin)}
                      </span>
                    </div>
                    <div className="font-semibold text-neutral-900 flex items-center gap-1">
                      <Wrench className="w-3 h-3 shrink-0" />
                      <span className="truncate">{item.title}</span>
                    </div>
                    <div className="flex justify-between text-[10px] font-mono text-neutral-600">
                      <span>{item.vehicleReg} · {item.bayLabel}</span>
                      <span>SLA: {item.customerEta}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Start-Time Audit & Execution Console for Primary Task */}
            <div className="p-3.5 rounded-2xl border border-neutral-900/25 bg-white shadow-sm space-y-3">
              <div className="flex items-center justify-between font-mono text-[11px]">
                <span className="font-bold text-neutral-950">
                  Time Audit: {primaryTask.jobCode}
                </span>
                <span className="px-2 py-0.5 rounded bg-neutral-950 text-white text-[10px] font-bold uppercase">
                  {techJobState}
                </span>
              </div>

              <div className="p-2.5 rounded-xl bg-neutral-100 border border-neutral-900/10 space-y-1.5 text-[11px] font-mono">
                <div className="flex justify-between">
                  <span className="text-neutral-600">Planned Start:</span>
                  <span className="font-bold">{minToTimeLabel(primaryTask.plannedStartMin)} IST</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-neutral-600">Actual Start:</span>
                  <span className="font-bold">
                    {techJobState === 'ready' ? '—' : `${minToTimeLabel(actualStartMin)} IST (${startOffsetMin > 0 ? `+${startOffsetMin}m late` : '0m variance'})`}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-neutral-600 flex items-center gap-1">
                    <Clock className="w-3 h-3" /> Elapsed / Plan:
                  </span>
                  <span className={`font-black ${hasOverrun ? 'text-rose-800' : 'text-neutral-950'}`}>
                    {elapsedSimMin}m / {primaryTask.durationMin}m
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-neutral-200 overflow-hidden">
                  <motion.div
                    animate={{ width: `${pctElapsed}%` }}
                    className={`h-full ${hasOverrun ? 'bg-rose-800' : 'bg-neutral-950'}`}
                  />
                </div>
                <div className="flex justify-between text-[10px] text-neutral-600 pt-0.5">
                  <span>Projected Finish:</span>
                  <span className="font-bold text-neutral-950">{minToTimeLabel(projectedEndMin)} IST</span>
                </div>
              </div>

              {/* Start-Time Audit Action Buttons */}
              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={() => onStartTechJob(0)}
                  disabled={!planApproved || techJobState === 'running'}
                  className="py-2 rounded-lg bg-neutral-950 hover:bg-neutral-800 disabled:opacity-35 text-white text-[11px] font-mono font-bold flex items-center justify-center gap-1 cursor-pointer"
                >
                  <Play className="w-3 h-3 fill-current" />
                  Start On-Time
                </button>
                <button
                  onClick={() => onStartTechJob(10)}
                  disabled={!planApproved || techJobState === 'running'}
                  className="py-2 rounded-lg border border-neutral-900 bg-white hover:bg-neutral-100 disabled:opacity-35 text-neutral-950 text-[11px] font-mono font-bold flex items-center justify-center gap-1 cursor-pointer"
                >
                  <Clock className="w-3 h-3" />
                  Start +10m Late
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={onPauseTechJob}
                  disabled={!planApproved || techJobState !== 'running'}
                  className="py-2 rounded-lg border border-neutral-900/20 bg-neutral-100 hover:bg-neutral-200 disabled:opacity-35 text-neutral-900 text-[11px] font-mono font-bold flex items-center justify-center gap-1"
                >
                  <Pause className="w-3 h-3" />
                  Pause
                </button>
                <button
                  onClick={onCompleteTechJob}
                  disabled={!planApproved || techJobState === 'completed'}
                  className="py-2 rounded-lg border border-emerald-800/40 bg-emerald-50 hover:bg-emerald-100 disabled:opacity-35 text-emerald-950 text-[11px] font-mono font-bold flex items-center justify-center gap-1"
                >
                  <Square className="w-3 h-3" />
                  Complete
                </button>
              </div>

              <button
                onClick={onSimulateOverrun}
                disabled={!planApproved || hasOverrun}
                className="w-full py-2 rounded-lg border border-rose-800/40 bg-rose-50 hover:bg-rose-100 disabled:opacity-35 text-rose-950 text-[11px] font-mono font-bold flex items-center justify-center gap-1.5 cursor-pointer"
              >
                <AlertTriangle className="w-3.5 h-3.5 text-rose-800" />
                <span>Simulate Overrun (+{mobile.overrunAddedMin}m) &amp; Recalc</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
