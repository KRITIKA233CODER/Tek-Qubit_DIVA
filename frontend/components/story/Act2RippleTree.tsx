'use client';

import React from 'react';
import { motion } from 'framer-motion';
import {
  AlertOctagon,
  Wrench,
  Building2,
  UserX,
  ArrowDown,
  ShieldAlert,
  GitBranch,
  Layers,
} from 'lucide-react';
import { type StoryScenario, type RippleNode } from '@/lib/storyModeData';

interface Act2RippleTreeProps {
  scenario: StoryScenario;
  rippleDepthShown: number;
}

export function Act2RippleTree({ scenario, rippleDepthShown }: Act2RippleTreeProps) {
  const visibleNodes = scenario.rippleNodes.filter((n) => n.depth <= rippleDepthShown);
  const directNodes = visibleNodes.filter((n) => n.setType === 'direct');
  const downstreamNodes = visibleNodes.filter((n) => n.setType === 'downstream');

  const getIcon = (cat: RippleNode['category']) => {
    switch (cat) {
      case 'root':
        return AlertOctagon;
      case 'job':
        return Wrench;
      case 'bay':
        return Building2;
      case 'tech':
        return UserX;
      case 'downstream':
        return GitBranch;
      case 'customer':
        return ShieldAlert;
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* LEFT: Directed Ripple Tree */}
      <div className="lg:col-span-7 glass-panel rounded-2xl p-5 space-y-4">
        <div className="flex items-center justify-between border-b border-neutral-900/10 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-neutral-950 text-white">
              <GitBranch className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-editorial text-lg font-semibold text-neutral-950">
                NetworkX Directed Ripple Graph
              </h3>
              <p className="text-[11px] font-mono text-neutral-600">
                Real foreign-key database edges: Part &rarr; Job &rarr; Bay/Tech &rarr; Downstream &rarr; SLA
              </p>
            </div>
          </div>

          <span className="px-2.5 py-1 rounded-md bg-neutral-950 text-white text-[11px] font-mono font-bold">
            Depth {Math.min(rippleDepthShown, scenario.rippleNodes.length - 1)}/{scenario.rippleNodes.length - 1}
          </span>
        </div>

        <div className="space-y-2 pt-1">
          {scenario.rippleNodes.map((node, idx) => {
            const isVisible = node.depth <= rippleDepthShown;
            const Icon = getIcon(node.category);

            return (
              <React.Fragment key={node.id}>
                <motion.div
                  initial={{ opacity: 0.25, x: -12 }}
                  animate={isVisible ? { opacity: 1, x: 0 } : { opacity: 0.3, x: -6 }}
                  transition={{ duration: 0.4, delay: idx * 0.1 }}
                  style={{ marginLeft: `${Math.min(node.depth * 18, 54)}px` }}
                  className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 transition-all ${
                    !isVisible
                      ? 'bg-white/40 border-neutral-900/10'
                      : node.category === 'root' || node.category === 'customer'
                      ? 'bg-rose-50/95 border-rose-800/40 shadow-sm'
                      : node.setType === 'direct'
                      ? 'bg-white border-neutral-950 shadow-sm'
                      : 'bg-amber-50/80 border-amber-800/35'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <div
                      className={`p-2 rounded-lg border shrink-0 ${
                        node.category === 'root' || node.category === 'customer'
                          ? 'bg-rose-900 text-white border-rose-900'
                          : 'bg-neutral-950 text-white border-neutral-950'
                      }`}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-neutral-950">{node.label}</div>
                      <div className="text-[11px] text-neutral-700 font-mono">{node.sublabel}</div>
                    </div>
                  </div>

                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border uppercase shrink-0 ${
                      node.setType === 'direct'
                        ? 'bg-neutral-950 text-white border-neutral-950'
                        : 'bg-white text-neutral-900 border-neutral-900/25'
                    }`}
                  >
                    {node.setType === 'direct' ? 'R_direct' : 'R_downstream'}
                  </span>
                </motion.div>

                {idx < scenario.rippleNodes.length - 1 && (
                  <div
                    style={{ marginLeft: `${Math.min(node.depth * 18 + 22, 76)}px` }}
                    className="flex items-center gap-1.5 text-[10px] font-mono text-neutral-500"
                  >
                    <ArrowDown className={`w-3.5 h-3.5 ${isVisible ? 'text-neutral-950' : 'text-neutral-300'}`} />
                    <span>db_edge(depends_on)</span>
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* RIGHT: Live Ripple Set Equation */}
      <div className="lg:col-span-5 glass-panel rounded-2xl p-5 flex flex-col justify-between space-y-4">
        <div className="space-y-4">
          <div className="flex items-center gap-2.5 border-b border-neutral-900/10 pb-3">
            <div className="p-2 rounded-lg bg-neutral-950 text-white">
              <Layers className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-editorial text-lg font-semibold text-neutral-950">
                Ripple Set Boundary Equation
              </h3>
              <p className="text-[11px] font-mono text-neutral-600">
                Exact mathematical sets fed into Solver Stage 2
              </p>
            </div>
          </div>

          <div className="p-4 rounded-xl glass-obsidian text-center space-y-1.5">
            <div className="text-[10px] font-mono uppercase tracking-widest text-neutral-400">
              Deterministic Cascade Set
            </div>
            <div className="text-xl font-mono font-bold text-white">
              R(v<sub>e</sub>) = R<sub>direct</sub> &cup; R<sub>downstream</sub>
            </div>
            <div className="text-xs font-mono text-neutral-300">
              |R(v<sub>e</sub>)| = {directNodes.length} direct + {downstreamNodes.length} downstream ={' '}
              <strong className="text-white">{visibleNodes.length} nodes</strong>
            </div>
          </div>

          <div className="space-y-3">
            <div className="p-3.5 rounded-xl border border-neutral-900/20 bg-white/90 space-y-2">
              <div className="flex items-center justify-between text-xs font-mono">
                <span className="font-bold text-neutral-950">R_direct (Immediate Blockage)</span>
                <span className="text-neutral-600">{directNodes.length} sets</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {directNodes.map((n) => (
                  <span
                    key={n.id}
                    className="px-2.5 py-1 rounded-md bg-neutral-950 text-white text-xs font-mono font-bold"
                  >
                    {n.tokenName}
                  </span>
                ))}
              </div>
            </div>

            <div className="p-3.5 rounded-xl border border-neutral-900/20 bg-white/90 space-y-2">
              <div className="flex items-center justify-between text-xs font-mono">
                <span className="font-bold text-neutral-950">R_downstream (Cascading Effect)</span>
                <span className="text-neutral-600">{downstreamNodes.length} sets</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {downstreamNodes.length === 0 ? (
                  <span className="text-xs font-mono text-neutral-400 italic">
                    Traversing downstream edges...
                  </span>
                ) : (
                  downstreamNodes.map((n) => (
                    <span
                      key={n.id}
                      className="px-2.5 py-1 rounded-md border border-neutral-900/30 bg-neutral-100 text-neutral-950 text-xs font-mono font-bold"
                    >
                      {n.tokenName}
                    </span>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="p-3.5 rounded-xl border border-neutral-900/15 bg-white/80 text-xs space-y-1">
          <div className="font-mono font-bold text-neutral-950">
            Preservation Guarantee
          </div>
          <p className="text-neutral-700 leading-relaxed">
            Every vehicle slot outside <span className="font-mono font-semibold">R(v_e)</span> is locked as{' '}
            <span className="font-mono font-bold underline">PRESERVED</span>—never churned unnecessarily.
          </p>
        </div>
      </div>
    </div>
  );
}
