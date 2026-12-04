// Shared helper utilities for GARAGEOS frontend

// Format IST datetime from ISO string
export function formatIST(iso: string | null | undefined, opts?: Intl.DateTimeFormatOptions): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString('en-IN', {
      timeZone: 'Asia/Kolkata',
      hour12: true,
      ...opts,
    });
  } catch {
    return iso;
  }
}

export function formatTime(iso: string | null | undefined): string {
  return formatIST(iso, { hour: '2-digit', minute: '2-digit' });
}

export function formatDate(iso: string | null | undefined): string {
  return formatIST(iso, { day: 'numeric', month: 'short', year: 'numeric' });
}

// Format duration in minutes
export function formatDuration(minutes: number): string {
  if (minutes < 60) return `${minutes}m`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `${h}h ${m}m` : `${h}h`;
}

// Format INR currency
export function formatINR(amount: string | number): string {
  const n = typeof amount === 'string' ? parseFloat(amount) : amount;
  return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n);
}

// Priority badge color
export function priorityColor(priority: string): string {
  switch (priority) {
    case 'critical': return 'bg-red-100 text-red-800 border-red-200';
    case 'high': return 'bg-orange-100 text-orange-800 border-orange-200';
    case 'normal': return 'bg-blue-100 text-blue-800 border-blue-200';
    case 'low': return 'bg-gray-100 text-gray-700 border-gray-200';
    default: return 'bg-gray-100 text-gray-700 border-gray-200';
  }
}

export function priorityDot(priority: string): string {
  switch (priority) {
    case 'critical': return 'bg-red-500';
    case 'high': return 'bg-orange-500';
    case 'normal': return 'bg-blue-500';
    case 'low': return 'bg-gray-400';
    default: return 'bg-gray-400';
  }
}

// Job state badge color
export function stateColor(state: string): string {
  switch (state) {
    case 'completed': return 'bg-green-100 text-green-800 border-green-200';
    case 'in_progress': return 'bg-blue-100 text-blue-800 border-blue-200';
    case 'paused': return 'bg-yellow-100 text-yellow-800 border-yellow-200';
    case 'waiting_for_part': return 'bg-orange-100 text-orange-800 border-orange-200';
    case 'scheduled': return 'bg-purple-100 text-purple-800 border-purple-200';
    case 'not_started':
    case 'upcoming': return 'bg-slate-100 text-slate-700 border-slate-200';
    case 'ready': return 'bg-cyan-100 text-cyan-800 border-cyan-200';
    case 'delayed': return 'bg-red-100 text-red-800 border-red-200';
    case 'cancelled': return 'bg-gray-100 text-gray-500 border-gray-200';
    case 'in_stock':
    case 'available': return 'bg-green-100 text-green-800 border-green-200';
    case 'out_of_stock': return 'bg-red-100 text-red-800 border-red-200';
    case 'on_order': return 'bg-yellow-100 text-yellow-800 border-yellow-200';
    default: return 'bg-gray-100 text-gray-700 border-gray-200';
  }
}

export function stateLabel(state: string): string {
  return state.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
}

// Role color
export function roleColor(role: string): string {
  switch (role) {
    case 'manager': return 'bg-indigo-600 text-white';
    case 'admin': return 'bg-purple-600 text-white';
    case 'technician': return 'bg-teal-600 text-white';
    default: return 'bg-gray-600 text-white';
  }
}

// Skill level label
export function skillLevelLabel(level: number): string {
  return ['', 'Trainee', 'Basic', 'Proficient', 'Advanced', 'Expert'][level] ?? `L${level}`;
}

// Calculate occupancy percentage for bays
export function occupancyPercent(occupied: number, total: number): number {
  if (!total) return 0;
  return Math.round((occupied / total) * 100);
}

// Workflow stage steps
export const WORKFLOW_STAGES = [
  { key: 'VALIDATE_EVENT', label: 'Event Received' },
  { key: 'ANALYSE_IMPACT', label: 'Impact Analysed' },
  { key: 'OPTIMISE_SCHEDULE', label: 'Solver Running' },
  { key: 'CHECK_AUTONOMY_POLICY', label: 'Plan Validated' },
  { key: 'APPROVAL_GATE', label: 'Approval Required' },
  { key: 'EXECUTE_PLAN', label: 'Executed' },
  { key: 'NOTIFY_RELEVANT_USERS', label: 'Notified' },
  { key: 'COMPLETED', label: 'Complete' },
];
