'use client';

import React, { useState, useEffect } from 'react';
import { motion } from 'framer-motion';
import {
  MessageSquare,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Database,
  GitBranch,
  Cpu,
  ShieldCheck,
  Terminal,
  Webhook,
} from 'lucide-react';
import { type StoryScenario, type ActiveAgentId } from '@/lib/storyModeData';

interface Act1MessageAndAgentsProps {
  scenario: StoryScenario;
  stepIndex: number;
  activeAgent: ActiveAgentId;
}

export function Act1MessageAndAgents({
  scenario,
  stepIndex,
  activeAgent,
}: Act1MessageAndAgentsProps) {
  const showExtraction = stepIndex >= 1;
  const showAgentFlow = stepIndex >= 2;
  const entityTokens = scenario.incomingMessage.wordTokens.filter((t) => t.isEntity);
  const [selectedTokenId, setSelectedTokenId] = useState<string>(entityTokens[0]?.id || '');

  useEffect(() => {
    const first = scenario.incomingMessage.wordTokens.find((t) => t.isEntity);
    if (first) setSelectedTokenId(first.id);
  }, [scenario.id]);

  const activeToken =
    scenario.incomingMessage.wordTokens.find((t) => t.id === selectedTokenId) || entityTokens[0];

  const agents = [
    {
      id: 'event' as const,
      name: '01 · Event Intelligence Agent',
      sub: 'Word-level extraction + PostgreSQL SQL verification',
      icon: Database,
      status: stepIndex >= 1 ? 'ACCEPTED ✓' : 'LISTENING',
    },
    {
      id: 'impact' as const,
      name: '02 · Impact Analysis Agent',
      sub: 'NetworkX foreign-key dependency traversal',
      icon: GitBranch,
      status: stepIndex >= 2 ? 'TRIGGERED' : 'STANDBY',
    },
    {
      id: 'solver' as const,
      name: '03 · OR-Tools CP-SAT + Custom Multi-Layer ML',
      sub: 'Multi-case constraint solving & ML scoring',
      icon: Cpu,
      status: stepIndex >= 2 ? 'QUEUED' : 'STANDBY',
    },
    {
      id: 'execution' as const,
      name: '04 · Execution & Time-Audit Governance',
      sub: 'Schedule v2 commit, Tech App queue & ML Retrain',
      icon: ShieldCheck,
      status: stepIndex >= 2 ? 'READY' : 'STANDBY',
    },
  ];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* LEFT 7 COLS: Transport Mechanism + Word-by-Word Extraction Diagram */}
      <div className="lg:col-span-7 glass-panel rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-900/10 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-neutral-950 text-white">
              <Webhook className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-editorial text-lg font-semibold text-neutral-950">
                Inbound Message Transport &amp; Word-Level Extraction
              </h3>
              <p className="text-[11px] font-mono text-neutral-600">
                {scenario.incomingMessage.protocol}
              </p>
            </div>
          </div>

          <span className="px-2.5 py-1 rounded-md bg-neutral-950 text-white text-[10px] font-mono font-bold">
            {stepIndex === 0 ? 'IDLE · MONITORING WEBHOOKS' : 'HTTP 202 · ACCEPTED ✓'}
          </span>
        </div>

        {/* Step 0 standby vs Active Transport Envelope */}
        {stepIndex === 0 ? (
          <div className="p-6 rounded-xl border border-dashed border-neutral-900/20 bg-white/50 text-center space-y-2">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-neutral-900/5 border border-neutral-900/15 text-xs font-mono text-neutral-700">
              <span className="w-2 h-2 rounded-full bg-neutral-900 animate-pulse" />
              Listening on {scenario.incomingMessage.endpoint}...
            </div>
            <p className="text-xs text-neutral-600">
              Click <strong>Run Sequence</strong> or <strong>Next</strong> to inspect the arriving payload and word-by-word extraction diagram.
            </p>
          </div>
        ) : (
          <motion.div
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-4"
          >
            {/* How It Arrives: Transport Envelope */}
            <div className="rounded-xl border border-neutral-900/15 bg-white/90 p-3.5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-neutral-600">
                <span className="inline-flex items-center gap-1.5 font-bold text-neutral-950">
                  <Terminal className="w-3.5 h-3.5" />
                  HOW IT ARRIVES: {scenario.incomingMessage.channel}
                </span>
                <span>
                  ID: {scenario.incomingMessage.messageId} · {scenario.incomingMessage.timestamp}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[10px] font-mono bg-neutral-100/80 p-2 rounded-lg border border-neutral-900/10">
                {Object.entries(scenario.incomingMessage.rawJsonEnvelope).map(([k, v]) => (
                  <div key={k} className="truncate">
                    <span className="text-neutral-500 block">{k}</span>
                    <span className="font-bold text-neutral-900">{v}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* WHAT ARRIVES: Word-by-Word Interactive Sentence Diagram */}
            <div className="rounded-xl border border-neutral-900/20 bg-white p-4 space-y-3">
              <div className="flex items-center justify-between text-[11px] font-mono">
                <span className="font-bold text-neutral-950 uppercase tracking-wider">
                  WHAT ARRIVES · Click any highlighted token to trace DB lookup
                </span>
                <span className="text-neutral-500">Sender: {scenario.incomingMessage.sender}</span>
              </div>

              {/* Tokenized Sentence */}
              <div className="flex flex-wrap items-center gap-1.5 p-3 rounded-xl bg-neutral-50 border border-neutral-900/10">
                {scenario.incomingMessage.wordTokens.map((tok, i) => {
                  const isSel = tok.id === activeToken?.id;
                  if (!tok.isEntity) {
                    return (
                      <span key={tok.id} className="text-sm text-neutral-500 font-serif italic px-1">
                        {tok.phrase}
                      </span>
                    );
                  }
                  return (
                    <motion.button
                      key={tok.id}
                      type="button"
                      initial={{ scale: 0.94, opacity: 0.6 }}
                      animate={{ scale: 1, opacity: 1 }}
                      transition={{ delay: i * 0.06 }}
                      onClick={() => setSelectedTokenId(tok.id)}
                      className={`px-2.5 py-1 rounded-lg border text-xs font-mono font-bold transition-all cursor-pointer ${
                        isSel
                          ? 'bg-neutral-950 text-white border-neutral-950 shadow-md'
                          : 'bg-white text-neutral-950 border-neutral-900/30 hover:border-neutral-950'
                      }`}
                    >
                      <span>{tok.phrase}</span>
                      <span
                        className={`ml-1.5 text-[9px] px-1 rounded ${
                          isSel ? 'bg-white/20 text-white' : 'bg-neutral-200 text-neutral-700'
                        }`}
                      >
                        {tok.tokenClass}
                      </span>
                    </motion.button>
                  );
                })}
              </div>

              {/* Visual Flow Diagram for Selected Word Token */}
              {activeToken && showExtraction && (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 pt-1 items-stretch">
                  <div className="p-3 rounded-lg border border-neutral-900/15 bg-neutral-50 space-y-1">
                    <div className="text-[10px] font-mono text-neutral-500 uppercase">
                      1 · Extracted Field
                    </div>
                    <div className="text-xs font-mono font-bold text-neutral-950">
                      {activeToken.extractedField}: {activeToken.extractedValue}
                    </div>
                    <div className="text-[10px] font-mono text-neutral-600">
                      Target: {activeToken.consumedByAgent}
                    </div>
                  </div>

                  <div className="p-3 rounded-lg border border-neutral-900/15 bg-neutral-50 space-y-1">
                    <div className="text-[10px] font-mono text-neutral-500 uppercase">
                      2 · SQL Verification Query
                    </div>
                    <div className="text-[11px] font-mono text-neutral-800 break-words">
                      {activeToken.sqlQuery}
                    </div>
                  </div>

                  <div className="p-3 rounded-lg border border-emerald-800/30 bg-emerald-50/70 space-y-1">
                    <div className="text-[10px] font-mono text-emerald-800 uppercase font-bold">
                      3 · DB Truth Match ✓
                    </div>
                    <div className="text-[11px] font-mono font-semibold text-emerald-950">
                      {activeToken.matchedRecord}
                    </div>
                  </div>
                </div>
              )}

              {/* Full Word-by-Word Audit Matrix */}
              <div className="overflow-x-auto pt-1">
                <table className="w-full text-left text-[11px] font-mono border-t border-neutral-900/10">
                  <thead>
                    <tr className="text-neutral-500 border-b border-neutral-900/10">
                      <th className="py-1.5 pr-2">Word / Phrase</th>
                      <th className="py-1.5 pr-2">Extracted Key</th>
                      <th className="py-1.5 pr-2">Resolved DB Truth</th>
                      <th className="py-1.5">Consumer</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-900/10">
                    {entityTokens.map((tok) => (
                      <tr
                        key={tok.id}
                        onClick={() => setSelectedTokenId(tok.id)}
                        className={`cursor-pointer transition-colors ${
                          tok.id === activeToken?.id ? 'bg-neutral-900/[0.06] font-semibold' : 'hover:bg-neutral-50'
                        }`}
                      >
                        <td className="py-1.5 pr-2 font-bold text-neutral-950">&ldquo;{tok.phrase}&rdquo;</td>
                        <td className="py-1.5 pr-2 text-neutral-800">{tok.extractedField}</td>
                        <td className="py-1.5 pr-2 text-emerald-900">{tok.matchedRecord}</td>
                        <td className="py-1.5 text-neutral-600">{tok.consumedByAgent}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </motion.div>
        )}
      </div>

      {/* RIGHT 5 COLS: Agent-to-Agent Execution Diagram */}
      <div className="lg:col-span-5 glass-panel rounded-2xl p-5 flex flex-col justify-between space-y-4">
        <div className="flex items-center justify-between border-b border-neutral-900/10 pb-3">
          <div>
            <h3 className="font-editorial text-lg font-semibold text-neutral-950">
              Multi-Agent Architecture Diagram
            </h3>
            <p className="text-[11px] font-mono text-neutral-600">
              Deterministic validation guards CP-SAT &amp; Multi-Layer ML
            </p>
          </div>
          <span className="px-2 py-0.5 rounded border border-neutral-900/20 text-[10px] font-mono font-bold text-neutral-800">
            LangGraph DAG
          </span>
        </div>

        <div className="space-y-2.5 flex-1 flex flex-col justify-center">
          {agents.map((ag, idx) => {
            const Icon = ag.icon;
            const isCurrent = activeAgent === ag.id && stepIndex >= 1;
            const isDone =
              (ag.id === 'event' && stepIndex >= 1) || (ag.id === 'impact' && showAgentFlow);

            return (
              <React.Fragment key={ag.id}>
                <motion.div
                  animate={{ scale: isCurrent ? 1.01 : 1 }}
                  className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 transition-all ${
                    isCurrent
                      ? 'glass-obsidian'
                      : isDone
                      ? 'bg-white border-neutral-900/35'
                      : 'bg-white/50 border-neutral-900/10 opacity-70'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <div
                      className={`p-2 rounded-lg border ${
                        isCurrent
                          ? 'bg-white text-neutral-950 border-white'
                          : 'bg-neutral-100 text-neutral-900 border-neutral-900/15'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold">{ag.name}</div>
                      <div
                        className={`text-[11px] font-mono ${
                          isCurrent ? 'text-neutral-300' : 'text-neutral-600'
                        }`}
                      >
                        {ag.sub}
                      </div>
                    </div>
                  </div>

                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border shrink-0 ${
                      isCurrent
                        ? 'bg-white text-neutral-950 border-white'
                        : isDone
                        ? 'bg-emerald-50 text-emerald-900 border-emerald-800/30'
                        : 'bg-neutral-100 text-neutral-500 border-neutral-900/10'
                    }`}
                  >
                    {isCurrent ? 'ACTIVE' : ag.status}
                  </span>
                </motion.div>

                {idx < agents.length - 1 && (
                  <div className="flex justify-center">
                    <ArrowRight
                      className={`w-3.5 h-3.5 rotate-90 ${
                        showAgentFlow || (idx === 0 && stepIndex >= 1)
                          ? 'text-neutral-950'
                          : 'text-neutral-400'
                      }`}
                    />
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>

        {/* Deterministic SQL Checks Footer */}
        <div className="space-y-1.5 pt-2 border-t border-neutral-900/10">
          <div className="text-[10px] font-mono uppercase font-bold text-neutral-500">
            PostgreSQL Validation Receipts
          </div>
          {scenario.incomingMessage.validationChecks.map((chk, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between gap-2 text-[11px] font-mono bg-white/80 px-2.5 py-1.5 rounded-lg border border-neutral-900/10"
            >
              <span className="flex items-center gap-1.5 text-neutral-900">
                {chk.status === 'PASS' ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700 shrink-0" />
                ) : (
                  <AlertTriangle className="w-3.5 h-3.5 text-amber-700 shrink-0" />
                )}
                <span>{chk.label}</span>
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
