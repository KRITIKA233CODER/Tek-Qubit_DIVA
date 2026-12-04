import React from 'react';

export function LoadingSpinner({ size = 'md', label }: { size?: 'sm' | 'md' | 'lg'; label?: string }) {
  const dim = size === 'sm' ? 'w-4 h-4' : size === 'lg' ? 'w-10 h-10' : 'w-6 h-6';
  return (
    <div className="flex flex-col items-center justify-center gap-2 p-6">
      <div className={`${dim} border-2 border-slate-700 border-t-blue-500 rounded-full animate-spin`} />
      {label && <p className="text-xs text-slate-400 font-medium">{label}</p>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center p-8 rounded-xl border border-red-900/50 bg-red-950/20 text-center">
      <span className="text-3xl mb-2">⚠️</span>
      <h3 className="text-sm font-semibold text-red-300">Connection or Request Error</h3>
      <p className="text-xs text-red-400 mt-1 max-w-md">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-4 px-4 py-1.5 rounded-lg bg-red-800/80 hover:bg-red-700 text-xs font-semibold text-white transition-colors"
        >
          Retry
        </button>
      )}
    </div>
  );
}
