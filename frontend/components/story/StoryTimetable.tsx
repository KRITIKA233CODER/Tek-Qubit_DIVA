'use client';

import React, { useState } from 'react';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  Clock,
  Wrench,
  Lock,
  UserCheck,
  Building2,
  Users,
  Info,
  X,
  ArrowRight,
  Package,
} from 'lucide-react';
import {
  minToTimeLabel,
  TOTAL_TIMELINE_MIN,
  type TimetableSlot,
} from '@/lib/storyModeData';

interface StoryTimetableProps {
  bays: Array<{ id: string; code: string; name: string; type: string }>;
  technicians: Array<{ id: string; code: string; name: string; primarySpec: string }>;
  slots: TimetableSlot[];
  versionLabel: string;
  highlightImpacts: boolean;
  showPreservedLocks: boolean;
  compact?: boolean;
  defaultLaneMode?: 'bay' | 'tech';
}

// Strict 30-minute deterministic time ticks from 08:30 (0) to 16:30 (480)
const HALF_HOUR_TICKS = [0, 30, 60, 90, 120, 150, 180, 210, 240, 270, 300, 330, 360, 390, 420, 450, 480];

export function StoryTimetable({
  bays,
  technicians,
  slots,
  versionLabel,
  highlightImpacts,
  showPreservedLocks,
  compact = false,
  defaultLaneMode = 'bay',
}: StoryTimetableProps) {
  const [laneMode, setLaneMode] = useState<'bay' | 'tech'>(defaultLaneMode);
  const [selectedSlot, setSelectedSlot] = useState<TimetableSlot | null>(null);

  const changeBadgeLabel = (s: TimetableSlot) => {
    if (s.changeType === 'PULLED_FORWARD') return `PULLED ${s.deltaStartMin}m`;
    if (s.changeType === 'PUSHED_BACK') return `PUSHED +${s.deltaStartMin}m`;
    if (s.changeType === 'TECH_REASSIGNED') return 'TECH REASSIGNED';
    if (s.changeType === 'WALK_IN_INSERTED') return 'WALK-IN INSERTED';
    if (s.changeType === 'OVERRUN_SHIFTED') return 'OVERRUN RECALC';
    if (s.changeType === 'BLOCKED') return 'BLOCKED';
    if (showPreservedLocks && s.isPreserved) return 'PRESERVED';
    return null;
  };

  return (
    <div className="glass-panel rounded-2xl overflow-hidden">
      {/* Header */}
      <div className="px-4 py-3 border-b border-neutral-900/10 bg-white/60 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-neutral-950 text-white">
            <Wrench className="w-4 h-4" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-editorial text-lg font-semibold text-neutral-950">
                Deterministic Workshop Timetable
              </h3>
              <span className="px-2.5 py-0.5 rounded-md bg-neutral-950 text-white text-[11px] font-mono font-semibold">
                {versionLabel}
              </span>
            </div>
            <p className="text-[11px] font-mono text-neutral-600">
              Click any job block to inspect exact slot math, technician skill check &amp; change rationale
            </p>
          </div>
        </div>

        {/* Lane Toggle: By Bay vs By Technician */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg border border-neutral-900/15 bg-white/80 p-0.5 text-[11px] font-mono">
            <button
              onClick={() => setLaneMode('bay')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition-all ${
                laneMode === 'bay'
                  ? 'bg-neutral-950 text-white font-bold'
                  : 'text-neutral-600 hover:text-neutral-950'
              }`}
            >
              <Building2 className="w-3 h-3" />
              By Bay ({bays.length})
            </button>
            <button
              onClick={() => setLaneMode('tech')}
              className={`flex items-center gap-1.5 px-2.5 py-1 rounded-md transition-all ${
                laneMode === 'tech'
                  ? 'bg-neutral-950 text-white font-bold'
                  : 'text-neutral-600 hover:text-neutral-950'
              }`}
            >
              <Users className="w-3 h-3" />
              By Technician ({technicians.length})
            </button>
          </div>
        </div>
      </div>

      {/* Strict 30m Grid */}
      <div className="overflow-x-auto bg-white/40">
        <div className="min-w-[1040px]">
          {/* Time Axis Header */}
          <div className="flex border-b border-neutral-900/15 bg-neutral-100/70">
            <div className="w-52 shrink-0 px-3 py-2 text-[11px] font-mono font-bold text-neutral-700 uppercase border-r border-neutral-900/15">
              {laneMode === 'bay' ? 'Bay Allocation' : 'Technician Roster'}
            </div>
            <div className="flex-1 relative h-8">
              {HALF_HOUR_TICKS.slice(0, -1).map((tick, idx) => {
                const leftPct = (tick / TOTAL_TIMELINE_MIN) * 100;
                const isHour = idx % 2 === 0;
                return (
                  <div
                    key={tick}
                    style={{ left: `${leftPct}%` }}
                    className={`absolute top-0 bottom-0 border-l pl-1 flex items-center text-[10px] font-mono ${
                      isHour
                        ? 'border-neutral-900/20 text-neutral-900 font-bold'
                        : 'border-neutral-900/10 text-neutral-500'
                    }`}
                  >
                    {minToTimeLabel(tick)}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Lanes */}
          <div className="divide-y divide-neutral-900/10">
            {(laneMode === 'bay' ? bays : technicians).map((lane: any) => {
              const laneSlots = slots.filter((s) =>
                laneMode === 'bay' ? s.bayId === lane.id : s.techId === lane.id
              );

              return (
                <div
                  key={lane.id}
                  className={`flex ${compact ? 'min-h-[68px]' : 'min-h-[84px]'} hover:bg-white/60 transition-colors`}
                >
                  {/* Lane Sidebar */}
                  <div className="w-52 shrink-0 px-3 py-2 border-r border-neutral-900/15 bg-white/50 flex flex-col justify-center">
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-xs font-mono font-bold text-neutral-950">{lane.code}</span>
                      <span className="text-[10px] px-1.5 py-0.5 rounded border border-neutral-900/15 bg-white text-neutral-700 font-mono">
                        {laneMode === 'bay' ? lane.type : `${laneSlots.length} jobs`}
                      </span>
                    </div>
                    <span className="text-[11px] text-neutral-700 font-medium truncate mt-0.5">
                      {lane.name}
                    </span>
                    {laneMode === 'tech' && (
                      <span className="text-[10px] font-mono text-neutral-500 truncate">
                        {lane.primarySpec}
                      </span>
                    )}
                  </div>

                  {/* Horizontal Slot Track */}
                  <div className="flex-1 relative py-1.5">
                    {/* 30m Grid Columns */}
                    {HALF_HOUR_TICKS.slice(0, -1).map((tick, idx) => (
                      <div
                        key={tick}
                        style={{ left: `${(tick / TOTAL_TIMELINE_MIN) * 100}%` }}
                        className={`absolute top-0 bottom-0 border-l pointer-events-none ${
                          idx % 2 === 0 ? 'border-neutral-900/12' : 'border-neutral-900/5 border-dashed'
                        }`}
                      />
                    ))}

                    {laneSlots.length === 0 && (
                      <div className="absolute inset-0 flex items-center pl-4 text-[11px] font-mono text-neutral-400">
                        — No active assignments in window —
                      </div>
                    )}

                    {laneSlots.map((slot) => {
                      const leftPct = Math.max(0, (slot.startMin / TOTAL_TIMELINE_MIN) * 100);
                      const widthPct = Math.max(7, (slot.durationMin / TOTAL_TIMELINE_MIN) * 100);
                      const peacePct = (slot.peaceBufferMin / TOTAL_TIMELINE_MIN) * 100;
                      const isSel = selectedSlot?.id === slot.id;

                      const isBlockedOrDelayed =
                        slot.status === 'blocked' ||
                        slot.status === 'delayed' ||
                        (highlightImpacts && slot.isImpacted);
                      const isChanged =
                        slot.changeType !== 'UNCHANGED' && slot.changeType !== 'BLOCKED';
                      const isInProgress = slot.status === 'in_progress';

                      let cardStyle =
                        'bg-white/95 border-neutral-900/25 text-neutral-950 shadow-sm';
                      if (isBlockedOrDelayed) {
                        cardStyle =
                          'bg-rose-50/95 border-rose-700 text-rose-950 shadow-md';
                      } else if (isChanged) {
                        cardStyle =
                          'glass-obsidian border-neutral-950 text-white shadow-md';
                      } else if (isInProgress) {
                        cardStyle =
                          'bg-neutral-100/95 border-neutral-900 text-neutral-950 border-2';
                      }

                      const badge = changeBadgeLabel(slot);

                      return (
                        <React.Fragment key={slot.id}>
                          <motion.button
                            type="button"
                            layout
                            onClick={() => setSelectedSlot(isSel ? null : slot)}
                            transition={{ type: 'spring', stiffness: 200, damping: 25 }}
                            style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                            className={`absolute top-1.5 bottom-1.5 rounded-lg border px-2 py-1 flex flex-col justify-between text-left overflow-hidden cursor-pointer transition-shadow ${cardStyle} ${
                              isSel ? 'ring-2 ring-neutral-950 ring-offset-2 z-20' : 'hover:z-10'
                            } ${
                              highlightImpacts && (slot.isImpacted || slot.isDownstream)
                                ? 'ring-2 ring-rose-700 animate-pulse'
                                : ''
                            }`}
                          >
                            <div className="flex items-center justify-between gap-1 text-[10px] font-mono">
                              <span className="font-bold truncate">
                                {slot.jobCode} · {slot.vehicleReg}
                              </span>
                              {badge && (
                                <span
                                  className={`px-1 py-0.2 rounded text-[9px] font-bold shrink-0 border ${
                                    isChanged
                                      ? 'bg-white text-neutral-950 border-white'
                                      : isBlockedOrDelayed
                                      ? 'bg-rose-700 text-white border-rose-700'
                                      : 'bg-neutral-900/10 text-neutral-800 border-neutral-900/20'
                                  }`}
                                >
                                  {badge}
                                </span>
                              )}
                            </div>

                            <div className="text-[11px] font-semibold truncate leading-tight">
                              {slot.title}
                            </div>

                            <div className="flex items-center justify-between gap-1 text-[10px] font-mono opacity-85">
                              <span className="inline-flex items-center gap-1 truncate">
                                <UserCheck className="w-2.5 h-2.5 shrink-0" />
                                {laneMode === 'bay' ? slot.techName : slot.bayLabel}
                              </span>
                              <span className="shrink-0 font-bold">
                                {minToTimeLabel(slot.startMin)}–{minToTimeLabel(slot.endMin)} ({slot.durationMin}m)
                              </span>
                            </div>
                          </motion.button>

                          {/* Exact Peace Buffer */}
                          <motion.div
                            layout
                            transition={{ type: 'spring', stiffness: 200, damping: 25 }}
                            style={{ left: `${leftPct + widthPct}%`, width: `${peacePct}%` }}
                            title={`Peace Buffer: ${slot.peaceBufferMin}m`}
                            className="hidden sm:flex absolute top-2 bottom-2 rounded-r-md border border-l-0 border-dashed border-neutral-900/25 bg-neutral-900/[0.04] items-center justify-center text-[9px] font-mono text-neutral-600"
                          >
                            +{slot.peaceBufferMin}m
                          </motion.div>
                        </React.Fragment>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Explainability Drawer for Clicked Slot */}
      {selectedSlot && (
        <div className="px-5 py-4 border-t border-neutral-900/15 bg-white/90 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
              <Info className="w-4 h-4 text-neutral-900" />
              <span className="font-bold text-neutral-950">
                Slot Audit: {selectedSlot.jobCode} ({selectedSlot.vehicleReg} · {selectedSlot.vehicleModel})
              </span>
              <span className="px-2 py-0.5 rounded bg-neutral-950 text-white text-[10px] font-bold">
                {selectedSlot.changeType}
              </span>
              <span className="px-2 py-0.5 rounded border border-neutral-900/20 text-[10px]">
                Bay: {selectedSlot.bayLabel} · Tech: {selectedSlot.techName}
              </span>
              <span className="px-2 py-0.5 rounded border border-neutral-900/20 text-[10px]">
                Skill: {selectedSlot.skillCheck}
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-3 text-xs font-mono text-neutral-700">
              <span>
                Time: <strong>{minToTimeLabel(selectedSlot.startMin)}–{minToTimeLabel(selectedSlot.endMin)}</strong> ({selectedSlot.durationMin}m + {selectedSlot.peaceBufferMin}m Peace Buffer)
              </span>
              {selectedSlot.oldTimeRange && (
                <span className="inline-flex items-center gap-1 text-neutral-950 font-semibold">
                  Prior: {selectedSlot.oldTimeRange} <ArrowRight className="w-3 h-3" /> New: {minToTimeLabel(selectedSlot.startMin)}–{minToTimeLabel(selectedSlot.endMin)}
                </span>
              )}
              <span className="inline-flex items-center gap-1">
                <Package className="w-3 h-3" /> Part: {selectedSlot.partCode} ({selectedSlot.partStatus})
              </span>
            </div>

            <p className="text-xs text-neutral-800 bg-neutral-100 px-3 py-2 rounded-lg border border-neutral-900/10">
              <strong>Solver Rationale:</strong> {selectedSlot.explainReason}
            </p>
          </div>

          <button
            onClick={() => setSelectedSlot(null)}
            className="self-start p-1.5 rounded-lg border border-neutral-900/15 hover:bg-neutral-950 hover:text-white transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}
