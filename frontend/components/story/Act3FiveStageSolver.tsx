'use client';

import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  Cpu,
  Lock,
  CheckCircle2,
  XCircle,
  Sliders,
  ShieldCheck,
  Brain,
  ArrowRight,
  AlertTriangle,
  Eye,
} from 'lucide-react';
import { type StoryScenario } from '@/lib/storyModeData';

interface Act3FiveStageSolverProps {
  scenario: StoryScenario;
  activeSolverStage: 1 | 2 | 3 | 4 | 5;
  onSelectSolverStage: (stage: 1 | 2 | 3 | 4 | 5) => void;
  selectedCandidateId: 'A' | 'B' | 'C';
  onSelectCandidate: (id: 'A' | 'B' | 'C') => void;
}

export function Act3FiveStageSolver({
  scenario,
  activeSolverStage,
  onSelectSolverStage,
  selectedCandidateId,
  onSelectCandidate,
}: Act3FiveStageSolverProps) {
  const { solverData } = scenario;

  // Interactive Stage 4 weights
  const [alpha, setAlpha] = useState(solverData.stage4.defaultAlpha);
  const [beta, setBeta] = useState(solverData.stage4.defaultBeta);
  const [gamma, setGamma] = useState(solverData.stage4.defaultGamma);

  useEffect(() => {
    setAlpha(solverData.stage4.defaultAlpha);
    setBeta(solverData.stage4.defaultBeta);
    setGamma(solverData.stage4.defaultGamma);
  }, [scenario.id, solverData.stage4]);

  const activeCandidate =
    solverData.stage3.candidates.find((c) => c.id === selectedCandidateId) ||
    solverData.stage3.candidates[1];

  const mlIn = activeCandidate.mlInputs;
  const computedMLScore = Number(
    (
      mlIn.weights.a1 * mlIn.skillFit -
      mlIn.weights.a2 * mlIn.idleGap -
      mlIn.weights.a3 * mlIn.overtimeRisk -
      mlIn.weights.a4 * mlIn.workloadImbalance
    ).toFixed(1)
  );

  // Live Stage 4 churn score S computed per-job for the currently selected candidate case
  const totalChurnS = activeCandidate.movedJobs.reduce(
    (acc, m) => acc + alpha * m.techChanged + beta * m.bayChanged + gamma * m.deltaStartMin,
    0
  );
  const computedStabilityScore = Math.max(
    10,
    Math.min(100, Number((100 - totalChurnS * 0.02).toFixed(1)))
  );

  const stages: Array<{ id: 1 | 2 | 3 | 4 | 5; label: string; sub: string }> = [
    { id: 1, label: 'Stage 1 · Ripple', sub: 'Depth & Radius' },
    { id: 2, label: 'Stage 2 · Scope', sub: 'Sub-Schedule Lock' },
    { id: 3, label: 'Stage 3 · Cases A/B/C', sub: 'Timetables & ML Values' },
    { id: 4, label: 'Stage 4 · Stability', sub: 'Churn Formula S' },
    { id: 5, label: 'Stage 5 · Promises', sub: 'ETA & Threshold' },
  ];

  return (
    <div className="glass-panel rounded-2xl p-5 space-y-5">
      {/* Header + 5 Stage Tabs */}
      <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 border-b border-neutral-900/15 pb-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-neutral-950 text-white">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <h3 className="font-editorial text-lg font-semibold text-neutral-950">
              5-Stage Solver &amp; Multi-Layer ML Case Evaluator
            </h3>
            <p className="text-xs font-mono text-neutral-600">
              Compare Cases A, B &amp; C — selecting a case updates the interactive Timetable above with exact values
            </p>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-1.5">
          {stages.map((st) => {
            const active = activeSolverStage === st.id;
            const passed = activeSolverStage > st.id;
            return (
              <button
                key={st.id}
                onClick={() => onSelectSolverStage(st.id)}
                className={`text-left px-3 py-2 rounded-xl border text-xs font-mono transition-all ${
                  active
                    ? 'glass-obsidian font-bold'
                    : passed
                    ? 'bg-emerald-50 border-emerald-800/30 text-emerald-950 font-semibold'
                    : 'bg-white/70 border-neutral-900/15 text-neutral-600 hover:text-neutral-950'
                }`}
              >
                <div className="truncate">{st.label}</div>
                <div className="text-[10px] opacity-75 truncate">{st.sub}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* STAGE 1 & STAGE 2 VIEW */}
      {(activeSolverStage === 1 || activeSolverStage === 2) && (
        <motion.div
          key="s12"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="grid grid-cols-1 lg:grid-cols-12 gap-5"
        >
          <div className="lg:col-span-4 p-4 rounded-xl border border-neutral-900/15 bg-white/85 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono font-bold uppercase text-neutral-950">
                Stage 1 · Ripple Mapping
              </span>
              <span className="px-2 py-0.5 rounded bg-neutral-950 text-white text-[10px] font-mono">
                Depth = {solverData.stage1.rippleDepth}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-2.5 text-center">
              <div className="p-3 rounded-lg border border-neutral-900/15 bg-neutral-50">
                <div className="text-[10px] font-mono text-neutral-500">DIRECT NODES</div>
                <div className="text-2xl font-black font-mono text-rose-800 mt-1">
                  {solverData.stage1.directCount}
                </div>
              </div>
              <div className="p-3 rounded-lg border border-neutral-900/15 bg-neutral-50">
                <div className="text-[10px] font-mono text-neutral-500">DOWNSTREAM</div>
                <div className="text-2xl font-black font-mono text-amber-800 mt-1">
                  {solverData.stage1.downstreamCount}
                </div>
              </div>
            </div>

            <p className="text-xs text-neutral-800 leading-relaxed bg-neutral-50 p-3 rounded-lg border border-neutral-900/10">
              {solverData.stage1.summary}
            </p>
          </div>

          <div className="lg:col-span-8 p-4 rounded-xl border border-neutral-900/20 bg-white/90 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono font-bold uppercase text-neutral-950">
                Stage 2 · Affected-Scope Identification &amp; Lock Preservation
              </span>
              <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-900 border border-emerald-800/30 text-[10px] font-mono font-bold">
                Scope Bounded ✓
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="p-3.5 rounded-xl border border-rose-800/30 bg-rose-50/70 space-y-2">
                <div className="flex items-center justify-between text-xs font-mono">
                  <span className="font-bold text-neutral-950">
                    Step 2a: J<sub>scope</sub> = J<sub>A</sub>
                  </span>
                  <span className="inline-flex items-center gap-1 text-rose-900 font-bold">
                    <XCircle className="w-3.5 h-3.5" /> INFEASIBLE
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {solverData.stage2.initialScopeJobs.map((j) => (
                    <span
                      key={j}
                      className="px-2 py-0.5 rounded bg-rose-900 text-white text-[11px] font-mono font-bold"
                    >
                      {j}
                    </span>
                  ))}
                </div>
                <p className="text-[11px] text-rose-950 leading-relaxed">
                  {solverData.stage2.infeasibilityReason}
                </p>
              </div>

              <div className="p-3.5 rounded-xl border border-emerald-800/35 bg-emerald-50/70 space-y-2">
                <div className="flex items-center justify-between text-xs font-mono">
                  <span className="font-bold text-neutral-950">
                    Step 2b: J<sub>scope</sub> &larr; J<sub>scope</sub> &cup; J<sub>additional</sub>
                  </span>
                  <span className="inline-flex items-center gap-1 text-emerald-900 font-bold">
                    <CheckCircle2 className="w-3.5 h-3.5" /> FEASIBLE ✓
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {solverData.stage2.expandedScopeJobs.map((j) => (
                    <span
                      key={j}
                      className="px-2 py-0.5 rounded bg-neutral-950 text-white text-[11px] font-mono font-bold"
                    >
                      {j}
                    </span>
                  ))}
                </div>
                <p className="text-[11px] text-emerald-950">
                  Expanding to neighbor slots enables gap-packing without touching other bays.
                </p>
              </div>
            </div>

            <div className="p-3 rounded-xl border border-neutral-900/15 bg-neutral-50 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2 text-xs font-mono text-neutral-900 font-bold">
                <Lock className="w-4 h-4" />
                <span>Preserved Frozen Jobs (J \ J_scope):</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {solverData.stage2.preservedJobs.map((j) => (
                  <span
                    key={j}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-white border border-neutral-900/20 text-[11px] font-mono text-neutral-900 font-semibold"
                  >
                    <Lock className="w-3 h-3" />
                    {j}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </motion.div>
      )}

      {/* STAGE 3 VIEW: MULTIPLE CASES + EXACT VALUES + TIMETABLE SWITCHER */}
      {activeSolverStage === 3 && (
        <motion.div
          key="s3"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-5"
        >
          {/* 3 Candidate Cases Selector Cards */}
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono">
              <span className="font-bold uppercase text-neutral-950">
                Solved Recovery Cases (Click any Case to preview its exact Timetable above &amp; inspect live formula values below)
              </span>
              <span className="px-2 py-0.5 rounded bg-neutral-950 text-white text-[10px]">
                Viewing: Case {selectedCandidateId}
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {solverData.stage3.candidates.map((cand) => {
                const isSel = selectedCandidateId === cand.id;
                return (
                  <button
                    key={cand.id}
                    type="button"
                    onClick={() => onSelectCandidate(cand.id)}
                    className={`text-left p-4 rounded-xl border transition-all flex flex-col justify-between space-y-3 cursor-pointer ${
                      isSel
                        ? 'glass-obsidian ring-2 ring-neutral-950 ring-offset-2'
                        : 'bg-white/90 border-neutral-900/20 hover:border-neutral-950 text-neutral-950'
                    }`}
                  >
                    <div className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold">{cand.name}</span>
                        <span
                          className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold shrink-0 ${
                            isSel
                              ? 'bg-white text-neutral-950'
                              : cand.recommended
                              ? 'bg-neutral-950 text-white'
                              : 'bg-neutral-200 text-neutral-800'
                          }`}
                        >
                          {cand.badge}
                        </span>
                      </div>
                      <p className={`text-[11px] leading-relaxed ${isSel ? 'text-neutral-300' : 'text-neutral-700'}`}>
                        {cand.summary}
                      </p>
                    </div>

                    <div className="grid grid-cols-3 gap-1.5 pt-2 border-t border-current/15 text-[10px] font-mono">
                      <div className={`p-1.5 rounded ${isSel ? 'bg-white/10' : 'bg-neutral-100'}`}>
                        <div className="opacity-70">ML Score</div>
                        <div className="text-xs font-bold">{cand.mlCompositeScore}</div>
                      </div>
                      <div className={`p-1.5 rounded ${isSel ? 'bg-white/10' : 'bg-neutral-100'}`}>
                        <div className="opacity-70">Stability</div>
                        <div className="text-xs font-bold">{cand.stabilityScore}%</div>
                      </div>
                      <div className={`p-1.5 rounded ${isSel ? 'bg-white/10' : 'bg-neutral-100'}`}>
                        <div className="opacity-70">Peace/Grace</div>
                        <div className="text-xs font-bold">{cand.peaceTimeMin}m/{cand.graceTimeMin}m</div>
                      </div>
                      <div className={`p-1.5 rounded ${isSel ? 'bg-white/10' : 'bg-neutral-100'}`}>
                        <div className="opacity-70">Idle Gap</div>
                        <div className="text-xs font-bold">{cand.idleGapMin}m</div>
                      </div>
                      <div className={`p-1.5 rounded ${isSel ? 'bg-white/10' : 'bg-neutral-100'}`}>
                        <div className="opacity-70">Overtime</div>
                        <div className="text-xs font-bold">{cand.overtimeRiskPct}%</div>
                      </div>
                      <div className={`p-1.5 rounded ${isSel ? 'bg-white/10' : 'bg-neutral-100'}`}>
                        <div className="opacity-70">Total Delay</div>
                        <div className="text-xs font-bold">{cand.totalDelayMin}m</div>
                      </div>
                    </div>

                    <div className="flex items-center justify-between text-[11px] font-mono font-bold pt-1">
                      <span className="inline-flex items-center gap-1">
                        <Eye className="w-3.5 h-3.5" />
                        {isSel ? 'Previewed on Timetable Above ✓' : 'Click to Load Timetable ↑'}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Exact Live Values for Selected Case: CP-SAT + Custom Multi-Layer ML */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <div className="lg:col-span-5 p-4 rounded-xl border border-neutral-900/15 bg-white/90 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono font-bold uppercase text-neutral-950 flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4" />
                  OR-Tools CP-SAT Constraints (Case {selectedCandidateId})
                </span>
                <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-900 border border-emerald-800/30 text-[10px] font-mono font-bold">
                  5/5 PROVEN
                </span>
              </div>
              {solverData.stage3.cpsatConstraints.map((c, idx) => (
                <div
                  key={idx}
                  className="p-2.5 rounded-lg border border-neutral-900/10 bg-neutral-50 flex items-center justify-between gap-2 text-xs"
                >
                  <div>
                    <div className="font-semibold text-neutral-950">{c.name}</div>
                    <div className="text-[11px] font-mono text-neutral-700">{c.math}</div>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-white border border-neutral-900/20 text-neutral-900 font-mono text-[10px] font-bold shrink-0">
                    {c.status}
                  </span>
                </div>
              ))}
            </div>

            <div className="lg:col-span-7 p-4 rounded-xl border border-neutral-900/20 bg-white/95 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono font-bold uppercase text-neutral-950 flex items-center gap-1.5">
                  <Brain className="w-4 h-4" />
                  Custom Multi-Layer ML Exact Inputs &amp; Output (Case {selectedCandidateId})
                </span>
                <span className="px-2 py-0.5 rounded bg-neutral-950 text-white text-[10px] font-mono font-bold">
                  Score = {computedMLScore} pts
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs font-mono">
                <div className="p-2.5 rounded-lg bg-neutral-100 border border-neutral-900/10">
                  <div className="text-[10px] text-neutral-500">SkillFit (a1=100)</div>
                  <div className="text-sm font-bold text-neutral-950">{mlIn.skillFit}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-neutral-100 border border-neutral-900/10">
                  <div className="text-[10px] text-neutral-500">IdleGap (a2=0.8)</div>
                  <div className="text-sm font-bold text-neutral-950">{mlIn.idleGap} min</div>
                </div>
                <div className="p-2.5 rounded-lg bg-neutral-100 border border-neutral-900/10">
                  <div className="text-[10px] text-neutral-500">Overtime (a3=30)</div>
                  <div className="text-sm font-bold text-neutral-950">{mlIn.overtimeRisk}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-neutral-100 border border-neutral-900/10">
                  <div className="text-[10px] text-neutral-500">Imbalance (a4=15)</div>
                  <div className="text-sm font-bold text-neutral-950">{mlIn.workloadImbalance}</div>
                </div>
              </div>

              {/* Exact Substituted Formula */}
              <div className="p-3.5 rounded-xl glass-obsidian space-y-1.5">
                <div className="text-[11px] font-mono text-neutral-300">
                  Score<sub>jt</sub> = a<sub>1</sub>·SkillFit &minus; a<sub>2</sub>·IdleGap &minus; a<sub>3</sub>·OvertimeRisk &minus; a<sub>4</sub>·WorkloadImbalance
                </div>
                <div className="text-xs font-mono text-white flex flex-wrap items-center gap-1.5">
                  <span>= ({mlIn.weights.a1} × {mlIn.skillFit})</span>
                  <span>&minus; ({mlIn.weights.a2} × {mlIn.idleGap})</span>
                  <span>&minus; ({mlIn.weights.a3} × {mlIn.overtimeRisk})</span>
                  <span>&minus; ({mlIn.weights.a4} × {mlIn.workloadImbalance})</span>
                  <span className="px-2 py-0.5 rounded bg-white text-neutral-950 font-black">
                    = {computedMLScore}
                  </span>
                </div>
                <div className="text-[11px] font-mono text-neutral-300 pt-1">
                  Layer-1 Duration Estimate: {mlIn.layer1PredictedMin}m (base {mlIn.layer1BaseMin}m) · Peace Time: {activeCandidate.peaceTimeMin}m · Grace Time: {activeCandidate.graceTimeMin}m
                </div>
              </div>
            </div>
          </div>
        </motion.div>
      )}

      {/* STAGE 4 VIEW: LIVE CHURN FORMULA S FOR SELECTED CANDIDATE CASE */}
      {activeSolverStage === 4 && (
        <motion.div
          key="s4"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="grid grid-cols-1 lg:grid-cols-12 gap-5"
        >
          <div className="lg:col-span-5 p-4 rounded-xl border border-neutral-900/20 bg-white/95 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono font-bold uppercase text-neutral-950 flex items-center gap-1.5">
                <Sliders className="w-4 h-4" />
                Stage 4 · Churn Budget (Case {selectedCandidateId})
              </span>
              <span className="px-2.5 py-0.5 rounded bg-neutral-950 text-white text-xs font-mono font-bold">
                Stability: {computedStabilityScore} / 100
              </span>
            </div>

            <div className="p-3.5 rounded-xl glass-obsidian text-center space-y-1.5">
              <div className="text-sm font-mono font-bold text-white">
                S = &Sigma;<sub>j&isin;J</sub> ( &alpha;·c<sup>T</sup><sub>j</sub> + &beta;·c<sup>B</sup><sub>j</sub> + &gamma;·|s&prime;<sub>j</sub> &minus; s<sub>j</sub>| )
              </div>
              <div className="text-xs font-mono text-neutral-300">
                Computed Churn S = <strong className="text-white text-base">{totalChurnS}</strong>
              </div>
            </div>

            <div className="space-y-3 text-xs font-mono">
              <div className="space-y-1">
                <div className="flex justify-between">
                  <span>&alpha; (Technician Switch Penalty)</span>
                  <strong>{alpha}</strong>
                </div>
                <input
                  type="range"
                  min={10}
                  max={150}
                  step={5}
                  value={alpha}
                  onChange={(e) => setAlpha(Number(e.target.value))}
                  className="w-full accent-neutral-950"
                />
              </div>
              <div className="space-y-1">
                <div className="flex justify-between">
                  <span>&beta; (Bay Switch Penalty)</span>
                  <strong>{beta}</strong>
                </div>
                <input
                  type="range"
                  min={10}
                  max={120}
                  step={5}
                  value={beta}
                  onChange={(e) => setBeta(Number(e.target.value))}
                  className="w-full accent-neutral-950"
                />
              </div>
              <div className="space-y-1">
                <div className="flex justify-between">
                  <span>&gamma; (Start Time Shift / min)</span>
                  <strong>{gamma}</strong>
                </div>
                <input
                  type="range"
                  min={1}
                  max={5}
                  step={1}
                  value={gamma}
                  onChange={(e) => setGamma(Number(e.target.value))}
                  className="w-full accent-neutral-950"
                />
              </div>
            </div>
          </div>

          <div className="lg:col-span-7 p-4 rounded-xl border border-neutral-900/15 bg-white/95 space-y-3">
            <div className="text-xs font-mono font-bold uppercase text-neutral-950">
              Per-Job Churn Values for Case {selectedCandidateId} (Unaffected Jobs = 0)
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr className="border-b border-neutral-900/15 text-neutral-500">
                    <th className="py-2 pr-3">Job</th>
                    <th className="py-2 pr-3">Old &rarr; New Slot</th>
                    <th className="py-2 pr-3">c<sup>T</sup></th>
                    <th className="py-2 pr-3">c<sup>B</sup></th>
                    <th className="py-2 pr-3">&Delta;s</th>
                    <th className="py-2 text-right">Term</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-neutral-900/10">
                  {activeCandidate.movedJobs.map((m) => {
                    const cost = alpha * m.techChanged + beta * m.bayChanged + gamma * m.deltaStartMin;
                    return (
                      <tr key={m.jobCode} className="text-neutral-900">
                        <td className="py-2.5 pr-3 font-bold">{m.jobCode}</td>
                        <td className="py-2.5 pr-3 text-[11px]">
                          <span className="text-neutral-500">{m.oldSlot}</span>{' '}
                          <ArrowRight className="inline w-3 h-3" />{' '}
                          <span className="font-bold text-neutral-950">{m.newSlot}</span>
                          <div className="text-[10px] text-neutral-600">{m.reason}</div>
                        </td>
                        <td className="py-2.5 pr-3">{m.techChanged}</td>
                        <td className="py-2.5 pr-3">{m.bayChanged}</td>
                        <td className="py-2.5 pr-3">{m.deltaStartMin}m</td>
                        <td className="py-2.5 text-right font-bold">{cost}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </motion.div>
      )}

      {/* STAGE 5 VIEW */}
      {activeSolverStage === 5 && (
        <motion.div
          key="s5"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          className="space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl border border-neutral-900/20 bg-white/95">
            <div className="flex items-center gap-2.5 text-xs font-mono">
              <AlertTriangle className="w-4 h-4 text-neutral-900 shrink-0" />
              <span>
                <strong>Policy ({solverData.stage5.autonomyMode}):</strong> {solverData.stage5.thresholdRule}
              </span>
            </div>
            <span className="px-2.5 py-1 rounded bg-neutral-950 text-white text-[10px] font-mono font-bold">
              MANAGER APPROVAL REQUIRED
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {solverData.stage5.promises.map((p) => (
              <div
                key={p.jobCode}
                className="p-4 rounded-xl border border-neutral-900/15 bg-white/90 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-mono text-xs font-bold text-neutral-950">{p.jobCode}</span>
                    <span className="ml-2 text-xs text-neutral-600">{p.customerName}</span>
                  </div>
                  <span className="px-2 py-0.5 rounded border border-neutral-900/20 text-[10px] font-mono font-bold">
                    {p.tier}
                  </span>
                </div>
                <div className="space-y-1 text-xs font-mono">
                  <div className="flex justify-between">
                    <span className="text-neutral-500">Committed ETA:</span>
                    <span className="font-bold text-neutral-950">{p.committedEta}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-neutral-500">Without Solver:</span>
                    <span className="text-rose-800">{p.predictedBeforeRecovery}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-neutral-500">Predicted ETA:</span>
                    <span className="font-bold text-emerald-900">{p.predictedAfterRecovery}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </motion.div>
      )}
    </div>
  );
}
