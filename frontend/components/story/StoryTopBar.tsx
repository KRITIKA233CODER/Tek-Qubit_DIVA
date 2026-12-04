'use client';

import React from 'react';
import Link from 'next/link';
import {
  Play,
  Pause,
  SkipBack,
  SkipForward,
  RotateCcw,
  Gauge,
  ArrowLeft,
  Radio,
  Cpu,
} from 'lucide-react';
import {
  STORY_SCENARIOS,
  STORY_STEPS,
  type StoryScenarioId,
  type StoryStep,
} from '@/lib/storyModeData';

interface StoryTopBarProps {
  scenarioId: StoryScenarioId;
  onSelectScenario: (id: StoryScenarioId) => void;
  currentStepIndex: number;
  onJumpToStep: (idx: number) => void;
  isPlaying: boolean;
  onTogglePlay: () => void;
  onStepForward: () => void;
  onStepBack: () => void;
  onRestart: () => void;
  speed: 0.5 | 1;
  onToggleSpeed: () => void;
  currentStep: StoryStep;
}

export function StoryTopBar({
  scenarioId,
  onSelectScenario,
  currentStepIndex,
  onJumpToStep,
  isPlaying,
  onTogglePlay,
  onStepForward,
  onStepBack,
  onRestart,
  speed,
  onToggleSpeed,
  currentStep,
}: StoryTopBarProps) {
  const scenario = STORY_SCENARIOS[scenarioId];

  const acts = [
    { act: 1, label: '01 · Inbound & Tokens' },
    { act: 2, label: '02 · Ripple Graph' },
    { act: 3, label: '03 · Multi-Case Solver' },
    { act: 4, label: '04 · Confirm & Assign' },
    { act: 5, label: '05 · Audit & Retrain' },
  ];

  return (
    <header className="sticky top-0 z-50 glass-panel border-b border-neutral-900/15">
      <div className="max-w-[1480px] mx-auto px-4 sm:px-6 py-3 space-y-3">
        {/* Top Row: Brand, Case Selector, Playback Controls */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <Link
              href="/manager"
              title="Open Workshop Command Centre"
              className="p-2 rounded-lg border border-neutral-900/15 bg-white/80 hover:bg-neutral-950 hover:text-white text-neutral-800 transition-colors"
            >
              <ArrowLeft className="w-4 h-4" />
            </Link>

            <div>
              <div className="flex items-center gap-2.5">
                <span className="font-editorial text-xl sm:text-2xl font-semibold tracking-tight text-neutral-950">
                  GARAGE<span className="italic font-normal text-neutral-600">OS</span>
                </span>
                <span className="px-2 py-0.5 rounded border border-neutral-900/20 bg-neutral-950 text-white text-[10px] font-mono uppercase tracking-wider">
                  Recovery Workbench
                </span>
              </div>
              <p className="text-[11px] font-mono text-neutral-600 hidden sm:block">
                Replan what must change. Preserve what must not.
              </p>
            </div>
          </div>

          {/* 3 Case Buttons */}
          <div className="flex flex-wrap items-center gap-1 bg-white/70 p-1 rounded-xl border border-neutral-900/15">
            {(['part_delay', 'tech_absent', 'walkin_overrun'] as StoryScenarioId[]).map((id) => {
              const s = STORY_SCENARIOS[id];
              const active = id === scenarioId;
              return (
                <button
                  key={id}
                  onClick={() => onSelectScenario(id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium transition-all ${
                    active
                      ? 'bg-neutral-950 text-white shadow-sm'
                      : 'text-neutral-600 hover:text-neutral-950 hover:bg-neutral-900/5'
                  }`}
                >
                  {s.shortTitle}
                </button>
              );
            })}
          </div>

          {/* Playback Controls + Speed Toggle */}
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1 bg-white/75 border border-neutral-900/15 rounded-xl p-1">
              <button
                onClick={onStepBack}
                disabled={currentStepIndex === 0}
                title="Previous Step"
                className="p-2 rounded-lg text-neutral-700 hover:bg-neutral-900/5 disabled:opacity-30 transition-colors"
              >
                <SkipBack className="w-4 h-4" />
              </button>

              <button
                onClick={onTogglePlay}
                className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-mono font-bold transition-all ${
                  isPlaying
                    ? 'bg-amber-900 text-white'
                    : 'bg-neutral-950 hover:bg-neutral-800 text-white'
                }`}
              >
                {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                <span>{isPlaying ? 'Pause' : 'Run Sequence'}</span>
              </button>

              <button
                onClick={onStepForward}
                disabled={currentStepIndex >= STORY_STEPS.length - 1}
                title="Step Forward"
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-mono font-semibold text-neutral-800 hover:bg-neutral-900/5 disabled:opacity-30 transition-colors"
              >
                <span>Next</span>
                <SkipForward className="w-3.5 h-3.5" />
              </button>

              <button
                onClick={onRestart}
                title="Reset Simulation"
                className="p-2 rounded-lg text-neutral-700 hover:bg-neutral-900/5 transition-colors"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            </div>

            <button
              onClick={onToggleSpeed}
              title="Toggle Execution Tempo"
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl border border-neutral-900/20 bg-white/80 text-neutral-900 text-xs font-mono font-semibold hover:bg-neutral-950 hover:text-white transition-all"
            >
              <Gauge className="w-3.5 h-3.5" />
              <span>{speed === 0.5 ? '0.5x Audit' : '1.0x Normal'}</span>
            </button>
          </div>
        </div>

        {/* 5 Phase Progress Bar */}
        <div className="grid grid-cols-5 gap-2">
          {acts.map((a) => {
            const firstIdxForAct = STORY_STEPS.findIndex((st) => st.act === a.act);
            const isCurrentAct = currentStep.act === a.act;
            const isCompletedAct = currentStep.act > a.act;
            return (
              <button
                key={a.act}
                onClick={() => onJumpToStep(firstIdxForAct)}
                className={`text-left px-3 py-1.5 rounded-lg border text-[11px] font-mono transition-all ${
                  isCurrentAct
                    ? 'glass-obsidian font-bold'
                    : isCompletedAct
                    ? 'bg-emerald-50/90 border-emerald-800/25 text-emerald-950 font-semibold'
                    : 'bg-white/60 border-neutral-900/10 text-neutral-500 hover:text-neutral-950'
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="truncate">{a.label}</span>
                  {isCompletedAct && <span>✓</span>}
                  {isCurrentAct && <span className="w-1.5 h-1.5 rounded-full bg-white animate-pulse" />}
                </div>
              </button>
            );
          })}
        </div>

        {/* Live Explainability Banner */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 px-4 py-2.5 rounded-xl border border-neutral-900/15 bg-white/85">
          <div className="flex items-start sm:items-center gap-3">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-neutral-950 text-white text-[11px] font-mono font-bold shrink-0">
              <Radio className="w-3 h-3 animate-pulse" />
              STEP {currentStepIndex + 1}/{STORY_STEPS.length}
            </span>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-neutral-950">{currentStep.title}</span>
                <span className="text-[11px] font-mono text-neutral-500">· {scenario.fullTitle}</span>
              </div>
              <p className="text-xs text-neutral-700 mt-0.5 leading-relaxed">{currentStep.narratorText}</p>
            </div>
          </div>

          <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-neutral-900/15 bg-neutral-100/90 shrink-0 self-start lg:self-center">
            <Cpu className="w-3.5 h-3.5 text-neutral-800" />
            <span className="text-[11px] font-mono font-semibold text-neutral-900">
              {currentStep.activeAgentLabel}
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
