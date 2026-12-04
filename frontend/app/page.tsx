'use client';

import React from 'react';
import Link from 'next/link';
import { ArrowRight, Cpu, GitBranch, ShieldCheck, Sparkles, Clock } from 'lucide-react';

export default function HomePage() {
  return (
    <main className="min-h-screen paper-grid text-neutral-950 flex flex-col justify-between p-6">
      <div className="max-w-4xl mx-auto w-full pt-12 pb-10 space-y-10">
        {/* Top Team DIVA Editorial Header */}
        <div className="text-center space-y-4">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full border border-neutral-900/20 bg-white/85 text-neutral-900 text-[11px] font-mono font-bold tracking-wider uppercase">
            <span>Team DIVA · Kritika &amp; Anushka</span>
          </div>

          <h1 className="font-editorial text-5xl sm:text-7xl font-semibold tracking-tight text-neutral-950">
            GARAGE<span className="italic font-normal text-neutral-600">OS</span>
          </h1>

          <p className="text-sm sm:text-base text-neutral-700 max-w-2xl mx-auto leading-relaxed">
            <strong>Replan what must change. Preserve what must not.</strong> Real-time workshop disruption recovery combining deterministic PostgreSQL validation, NetworkX ripple graphs, Google OR-Tools CP-SAT, Multi-Layer ML, and <strong>Bhaishaab</strong> — our interactive Hinglish voice assistant.
          </p>

          <div className="pt-4 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/story"
              className="inline-flex items-center gap-2.5 px-7 py-3.5 rounded-xl glass-obsidian hover:bg-neutral-800 text-white text-sm font-mono font-bold transition-all shadow-xl"
            >
              <Sparkles className="w-4 h-4" />
              <span>Launch Prototype (/story)</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="/manager"
              className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl glass-panel hover:bg-white text-neutral-900 text-xs sm:text-sm font-mono font-semibold transition-all"
            >
              <span>Manager Dashboard</span>
            </Link>
          </div>
        </div>

        {/* 4 Core Architecture Pillars */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="glass-panel rounded-2xl p-5 space-y-2">
            <div className="flex items-center gap-2 text-xs font-mono font-bold uppercase text-neutral-950">
              <ShieldCheck className="w-4 h-4" />
              <span>01 · Zero-Hallucination Event Extraction</span>
            </div>
            <p className="text-xs text-neutral-700 leading-relaxed">
              Word-by-word parsing from supplier WhatsApp alerts verified directly against PostgreSQL entities before any schedule mutation.
            </p>
          </div>

          <div className="glass-panel rounded-2xl p-5 space-y-2">
            <div className="flex items-center gap-2 text-xs font-mono font-bold uppercase text-neutral-950">
              <GitBranch className="w-4 h-4" />
              <span>02 · NetworkX Bounded Ripple Graph</span>
            </div>
            <p className="text-xs text-neutral-700 leading-relaxed">
              Computes <span className="font-mono font-semibold">R(v_e) = R_direct &cup; R_downstream</span> to isolate affected bays and preserve unrelated jobs untouched.
            </p>
          </div>

          <div className="glass-panel rounded-2xl p-5 space-y-2">
            <div className="flex items-center gap-2 text-xs font-mono font-bold uppercase text-neutral-950">
              <Cpu className="w-4 h-4" />
              <span>03 · OR-Tools CP-SAT + Multi-Layer ML</span>
            </div>
            <p className="text-xs text-neutral-700 leading-relaxed">
              Solves exact hard constraints while scoring Peace Time, Grace Time, Idle Gap &amp; Schedule Churn <span className="font-mono font-semibold">S</span> across candidate schedules.
            </p>
          </div>

          <div className="glass-panel rounded-2xl p-5 space-y-2">
            <div className="flex items-center gap-2 text-xs font-mono font-bold uppercase text-neutral-950">
              <Clock className="w-4 h-4" />
              <span>04 · Closed-Loop Audit &amp; ML Retraining</span>
            </div>
            <p className="text-xs text-neutral-700 leading-relaxed">
              Audits technician start-time variance, auto-recalculates downstream overruns, and feeds validated drift samples into Layer-1 ML retraining.
            </p>
          </div>
        </div>
      </div>

      <footer className="text-center text-xs text-neutral-600 font-mono py-4 border-t border-neutral-900/10">
        GARAGEOS Prototype · Built by Team DIVA (Kritika &amp; Anushka) · Bengaluru Hub IST
      </footer>
    </main>
  );
}
