// GARAGEOS API client — connects to FastAPI backend
const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

// ---- Types ----------------------------------------------------------------

export interface WorkshopSnapshot {
  workshop_id: string;
  workshop_name: string;
  total_bays: number;
  occupied_bays: number;
  total_technicians: number;
  available_technicians: number;
  active_jobs: number;
  completed_jobs: number;
  delayed_jobs: number;
  jobs_at_risk: number;
  pending_approvals: number;
  active_disruptions: number;
  schedule_version: number;
  last_updated: string;
}

export interface Technician {
  id: string;
  employee_code: string;
  full_name: string;
  phone: string;
  shift_start: string;
  shift_end: string;
  is_active: boolean;
  planned_state: string;
  reported_state: string;
  skills: Array<{ skill_code: string; skill_name: string; skill_category: string; proficiency_level: number; is_certified: boolean }>;
}

export interface Bay {
  id: string;
  bay_code: string;
  name: string;
  bay_type: string;
  is_active: boolean;
  planned_state: string;
  reported_state: string;
}

export interface Job {
  id: string;
  job_code: string;
  title: string;
  description: string;
  job_type: string;
  priority: string;
  required_skill_code: string;
  min_skill_level: number;
  required_bay_type: string;
  estimated_duration_min: number;
  estimated_cost_inr: string;
  planned_state: string;
  reported_state: string;
  verified_state: string;
  vehicle_id: string;
  is_walk_in: boolean;
  job_parts: Array<{
    part_id: string;
    quantity_required: number;
    part: { sku: string; name: string; quantity_on_hand: number };
  }>;
  customer_promise: { promised_at: string; estimated_delivery_at: string } | null;
  created_at: string;
}

export interface Part {
  id: string;
  sku: string;
  name: string;
  category: string;
  unit_price_inr: string;
  quantity_on_hand: number;
  reserved_quantity: number;
  reorder_level: number;
  planned_state: string;
  reported_state: string;
  expected_arrival_at: string | null;
}

export interface Assignment {
  id: string;
  job_id: string;
  bay_id: string;
  technician_id: string;
  planned_start_at: string;
  planned_end_at: string;
  actual_start_at: string | null;
  actual_end_at: string | null;
  planned_state: string;
  reported_state: string;
  job: Job;
  bay: Bay;
  technician: Technician;
}

export interface ScheduleVersion {
  id: string;
  version_number: number;
  label: string;
  status: string;
  is_active: boolean;
  solver_status: string;
  stability_score: number;
  total_delay_min: number;
  created_by: string;
  created_at: string;
}

export interface DisruptionEvent {
  id: string;
  event_type: string;
  source_channel: string;
  raw_text: string;
  validation_status: string;
  status: string;
  extraction_confidence: number | null;
  created_at: string;
  extracted_payload: Record<string, unknown>;
}

export interface WorkflowState {
  workflow_id: string;
  current_stage: string;
  stage_history: string[];
  event_id?: string;
  impact_report?: Record<string, unknown>;
  proposed_plan?: Record<string, unknown>;
  candidate_plans?: Record<string, unknown>;
  policy_decision?: { can_auto_execute: boolean; requires_manager_approval: boolean; decision_reason: string };
  execution_result?: Record<string, unknown>;
  error?: string;
  awaiting_approval?: boolean;
}

export interface TimetableItem {
  assignment_id: string;
  job_id: string;
  job_code: string;
  title: string;
  description: string;
  job_type: string;
  priority: string;
  bay_id: string;
  bay_name: string;
  bay_type: string;
  required_skill_code: string;
  min_skill_level: number;
  vehicle_registration: string;
  vehicle_make_model: string;
  planned_start_at: string;
  planned_end_at: string;
  actual_start_at: string | null;
  actual_end_at: string | null;
  duration_min: number;
  status: string;
  parts_required: Array<{ part_id: string; sku: string; name: string; qty: number; in_stock: boolean }>;
  work_instructions: string;
  customer_promised_at: string | null;
}

export interface TimetableResponse {
  technician_id: string;
  technician_name: string;
  employee_code: string;
  shift_start: string;
  shift_end: string;
  active_schedule_version: number;
  items: TimetableItem[];
}

export interface DemoUser {
  id: string;
  name: string;
  username: string;
  role: 'manager' | 'technician' | 'admin';
  technician_id?: string;
  employee_code?: string;
  description: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: {
    id: string;
    name: string;
    username: string;
    role: string;
    technician_id?: string;
    employee_code?: string;
    workshop_id: string;
    workshop_name: string;
  };
}

// ---- API functions --------------------------------------------------------

export const api = {
  // Auth
  login: (role: string, technicianId?: string) =>
    apiFetch<LoginResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ role, technician_id: technicianId, username: role }),
    }),
  listDemoUsers: () => apiFetch<DemoUser[]>('/api/v1/auth/users'),

  // Workshop
  snapshot: async (): Promise<WorkshopSnapshot> => {
    const raw = await apiFetch<any>('/api/v1/workshop/snapshot');
    const metrics = raw.metrics || {};
    const workshop = raw.workshop || {};
    const activeVer = raw.active_schedule_version || {};
    const assignments = raw.assignments || [];
    const jobs = raw.jobs || [];

    const occupiedBays = raw.occupied_bays ?? (
      new Set(assignments.filter((a: any) => a.bay_id && a.planned_state !== 'cancelled').map((a: any) => a.bay_id)).size
    );
    const activeJobs = raw.active_jobs ?? (
      jobs.filter((j: any) => j.planned_state !== 'cancelled' && j.reported_state !== 'completed').length || metrics.total_jobs || 10
    );

    return {
      workshop_id: raw.workshop_id || workshop.id || '',
      workshop_name: raw.workshop_name || workshop.name || 'GarageOS AutoCare - Koramangala Hub',
      total_bays: raw.total_bays ?? metrics.total_bays ?? (raw.bays?.length || 5),
      occupied_bays: occupiedBays,
      total_technicians: raw.total_technicians ?? metrics.total_technicians ?? (raw.technicians?.length || 6),
      available_technicians: raw.available_technicians ?? metrics.active_technicians ?? (raw.technicians?.length || 6),
      active_jobs: activeJobs,
      completed_jobs: raw.completed_jobs ?? metrics.completed_jobs ?? 0,
      delayed_jobs: raw.delayed_jobs ?? (jobs.filter((j: any) => j.reported_state === 'delayed').length || 0),
      jobs_at_risk: raw.jobs_at_risk ?? metrics.promises_at_risk ?? 0,
      pending_approvals: raw.pending_approvals ?? 0,
      active_disruptions: raw.active_disruptions ?? metrics.open_disruptions ?? (raw.disruption_events?.length || 0),
      schedule_version: raw.schedule_version ?? activeVer.version_number ?? 1,
      last_updated: raw.last_updated || raw.snapshot_at || new Date().toISOString(),
    };
  },
  health: () => apiFetch<{ status: string; database: string; timezone: string }>('/health'),

  // Technicians
  listTechnicians: () => apiFetch<Technician[]>('/api/v1/technicians'),
  getTechnician: (id: string) => apiFetch<Technician>(`/api/v1/technicians/${id}`),
  getTimetable: (techId: string) => apiFetch<TimetableResponse>(`/api/v1/technicians/${techId}/timetable`),

  // Jobs
  listJobs: (params?: Record<string, string>) => {
    const qs = params ? '?' + new URLSearchParams(params).toString() : '';
    return apiFetch<Job[]>(`/api/v1/jobs${qs}`);
  },
  getJob: (id: string) => apiFetch<Job>(`/api/v1/jobs/${id}`),

  // Bays
  listBays: () => apiFetch<Bay[]>('/api/v1/bays'),

  // Parts
  listParts: () => apiFetch<Part[]>('/api/v1/parts'),

  // Schedule
  listVersions: () => apiFetch<ScheduleVersion[]>('/api/v1/schedules/versions'),
  listAssignments: (versionId?: string) =>
    apiFetch<Assignment[]>(versionId ? `/api/v1/schedules/versions/${versionId}/assignments` : '/api/v1/schedules/assignments'),

  // Events
  listEvents: () => apiFetch<DisruptionEvent[]>('/api/v1/events'),
  submitEvent: (raw_text: string, source_channel = 'web') =>
    apiFetch('/api/v1/events', {
      method: 'POST',
      body: JSON.stringify({ raw_text, source_channel, sender: 'Manager Dashboard' }),
    }),

  // Orchestration
  listWorkflows: () => apiFetch<WorkflowState[]>('/api/v1/orchestration/workflows'),
  getWorkflow: (id: string) => apiFetch<WorkflowState>(`/api/v1/orchestration/workflows/${id}`),
  startWorkflow: (raw_text: string, autonomy_level = 'LEVEL_1_ASSIST') =>
    apiFetch<WorkflowState>('/api/v1/orchestration/workflows', {
      method: 'POST',
      body: JSON.stringify({ raw_text, source_channel: 'web', sender: 'Manager Dashboard', autonomy_level }),
    }),
  approveWorkflow: (id: string, approved: boolean, notes = '') =>
    apiFetch<WorkflowState>(`/api/v1/orchestration/workflows/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approved, notes, manager_id: 'mgr-01' }),
    }),

  // Technician actions
  startJob: (techId: string, jobId: string, notes = '') =>
    apiFetch<{ status: string; message: string }>(`/api/v1/technicians/${techId}/jobs/${jobId}/start`, {
      method: 'POST',
      body: JSON.stringify({ notes }),
    }),
  pauseJob: (techId: string, jobId: string, reason: string) =>
    apiFetch<{ status: string; message: string }>(`/api/v1/technicians/${techId}/jobs/${jobId}/pause`, {
      method: 'POST',
      body: JSON.stringify({ pause_reason: reason }),
    }),
  resumeJob: (techId: string, jobId: string) =>
    apiFetch<{ status: string; message: string }>(`/api/v1/technicians/${techId}/jobs/${jobId}/resume`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),
  completeJob: (techId: string, jobId: string, notes = '') =>
    apiFetch<{ status: string; message: string }>(`/api/v1/technicians/${techId}/jobs/${jobId}/complete`, {
      method: 'POST',
      body: JSON.stringify({ notes }),
    }),
  reportIssue: (techId: string, payload: { issue_type: string; description: string; estimated_delay_min: number }) =>
    apiFetch<{ status: string; event_id: string; message: string }>(`/api/v1/technicians/${techId}/report-issue`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Admin
  resetDemo: () =>
    apiFetch<{ status: string; message: string }>('/api/v1/admin/reset-demo', {
      method: 'POST',
      headers: { 'X-Admin-Token': 'garageos-demo-reset-2024' },
    }),
};
