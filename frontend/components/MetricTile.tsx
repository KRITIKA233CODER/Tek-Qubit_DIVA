import React from 'react';

interface MetricTileProps {
  label: string;
  value: string | number;
  icon: React.ReactNode;
  highlight?: 'danger' | 'warning' | 'success' | 'neutral' | 'primary';
  subtext?: string;
  badge?: string;
}

export function MetricTile({
  label,
  value,
  icon,
  highlight = 'neutral',
  subtext,
  badge,
}: MetricTileProps) {
  const styles = {
    danger: {
      card: 'border-rose-500/30 bg-gradient-to-br from-rose-950/20 via-slate-900 to-slate-950',
      iconBox: 'bg-rose-500/10 text-rose-400 border-rose-500/20',
      text: 'text-rose-400',
      dot: 'bg-rose-500',
    },
    warning: {
      card: 'border-amber-500/30 bg-gradient-to-br from-amber-950/20 via-slate-900 to-slate-950',
      iconBox: 'bg-amber-500/10 text-amber-400 border-amber-500/20',
      text: 'text-amber-400',
      dot: 'bg-amber-500',
    },
    success: {
      card: 'border-emerald-500/30 bg-gradient-to-br from-emerald-950/20 via-slate-900 to-slate-950',
      iconBox: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20',
      text: 'text-emerald-400',
      dot: 'bg-emerald-500',
    },
    primary: {
      card: 'border-blue-500/30 bg-gradient-to-br from-blue-950/25 via-slate-900 to-slate-950 shadow-lg shadow-blue-950/30',
      iconBox: 'bg-blue-500/10 text-blue-400 border-blue-500/20',
      text: 'text-blue-400',
      dot: 'bg-blue-500',
    },
    neutral: {
      card: 'border-slate-800/80 bg-slate-900/60 hover:border-slate-700/80',
      iconBox: 'bg-slate-800/80 text-slate-300 border-slate-700/60',
      text: 'text-slate-100',
      dot: 'bg-slate-400',
    },
  }[highlight];

  return (
    <div
      className={`relative overflow-hidden rounded-xl border p-4 transition-all duration-200 group ${styles.card}`}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-mono font-semibold uppercase tracking-wider text-slate-400">
          {label}
        </span>
        <div className={`p-2 rounded-lg border flex items-center justify-center ${styles.iconBox}`}>
          {icon}
        </div>
      </div>

      <div className="mt-3 flex items-baseline gap-2">
        <span className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white font-mono">
          {value}
        </span>
        {badge && (
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700/60">
            {badge}
          </span>
        )}
      </div>

      {subtext && (
        <div className="mt-1.5 text-xs text-slate-400 flex items-center gap-1.5 truncate">
          <span className={`w-1.5 h-1.5 rounded-full ${styles.dot}`} />
          <span className="truncate">{subtext}</span>
        </div>
      )}
    </div>
  );
}
