import React from 'react';
import { stateColor, stateLabel, priorityColor } from '@/lib/utils';

export function StatusBadge({ state, size = 'sm', isPriority = false }: { state: string; size?: 'sm' | 'md'; isPriority?: boolean }) {
  const colorClass = isPriority ? priorityColor(state) : stateColor(state);
  const sizeClass = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-3 py-1 text-sm font-semibold';
  
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border font-medium ${colorClass} ${sizeClass}`}>
      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-75 animate-pulse" />
      {isPriority ? state.toUpperCase() : stateLabel(state)}
    </span>
  );
}
