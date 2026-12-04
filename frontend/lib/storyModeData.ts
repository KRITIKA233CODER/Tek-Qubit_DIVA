// Deterministic Simulation & Explainability Data Engine for GARAGEOS
// Zero backend or external AI calls required; all schedules, constraints,
// ML formula terms, SQL verification traces, and start-time audits are exact.

export type StoryScenarioId = 'part_delay' | 'tech_absent' | 'walkin_overrun';

export type StoryAct = 1 | 2 | 3 | 4 | 5;

export type ActiveAgentId = 'event' | 'impact' | 'solver' | 'execution' | 'technician';

export type SlotChangeType =
  | 'UNCHANGED'
  | 'BLOCKED'
  | 'PULLED_FORWARD'
  | 'PUSHED_BACK'
  | 'TECH_REASSIGNED'
  | 'WALK_IN_INSERTED'
  | 'OVERRUN_SHIFTED';

export interface StoryStep {
  index: number;
  act: StoryAct;
  actTitle: string;
  title: string;
  activeAgent: ActiveAgentId;
  activeAgentLabel: string;
  narratorText: string;
  durationMs: number;
  solverStage?: 1 | 2 | 3 | 4 | 5;
  rippleDepthShown?: number;
}

export interface TimetableSlot {
  id: string;
  jobCode: string;
  vehicleReg: string;
  vehicleModel: string;
  title: string;
  bayId: string;
  bayLabel: string;
  techId: string;
  techName: string;
  startMin: number; // Minutes from 08:30 IST (0 = 08:30, 30 = 09:00, etc.)
  endMin: number;
  durationMin: number; // Strictly endMin - startMin
  partCode: string;
  partStatus: 'IN_STOCK' | 'DELAYED' | 'WAITING';
  peaceBufferMin: number;
  customerName: string;
  customerTier: 'Priority' | 'Fleet' | 'Standard';
  committedEtaMin: number;
  status: 'scheduled' | 'in_progress' | 'blocked' | 'delayed' | 'walk_in' | 'completed';
  changeType: SlotChangeType;
  oldTimeRange?: string;
  deltaStartMin?: number;
  explainReason: string;
  skillCheck: string;
  isImpacted?: boolean;
  isDownstream?: boolean;
  isPreserved?: boolean;
  isWalkIn?: boolean;
}

export interface WordTokenAnnotation {
  id: string;
  phrase: string;
  isEntity: boolean;
  tokenClass?: string;
  extractedField?: string;
  extractedValue?: string;
  sqlQuery?: string;
  matchedRecord?: string;
  consumedByAgent?: string;
}

export interface RippleNode {
  id: string;
  depth: number;
  label: string;
  sublabel: string;
  category: 'root' | 'job' | 'bay' | 'tech' | 'downstream' | 'customer';
  setType: 'direct' | 'downstream';
  tokenName: string;
}

export interface MovedJobChurn {
  jobCode: string;
  techChanged: 0 | 1;
  bayChanged: 0 | 1;
  deltaStartMin: number;
  oldSlot: string;
  newSlot: string;
  oldTech: string;
  newTech: string;
  oldBay: string;
  newBay: string;
  reason: string;
}

export interface CandidatePlan {
  id: 'A' | 'B' | 'C';
  name: string;
  badge: string;
  recommended: boolean;
  totalDelayMin: number;
  churnScore: number;
  stabilityScore: number;
  peaceTimeMin: number;
  graceTimeMin: number;
  idleGapMin: number;
  overtimeRiskPct: number;
  mlCompositeScore: number;
  mlInputs: {
    skillFit: number;
    idleGap: number;
    overtimeRisk: number;
    workloadImbalance: number;
    weights: { a1: number; a2: number; a3: number; a4: number };
    layer1PredictedMin: number;
    layer1BaseMin: number;
  };
  movedJobs: MovedJobChurn[];
  slots: TimetableSlot[];
  constraintsSatisfied: string;
  summary: string;
}

export interface CustomerPromiseCompare {
  jobCode: string;
  customerName: string;
  tier: 'Priority' | 'Fleet' | 'Standard';
  committedEta: string;
  predictedBeforeRecovery: string;
  predictedAfterRecovery: string;
  graceBufferMin: number;
  status: 'ON_TIME' | 'WITHIN_GRACE' | 'BREACH_PREVENTED' | 'RISK_NOTIFY';
}

export interface TechAssignedWorkItem {
  order: number;
  jobCode: string;
  title: string;
  vehicleReg: string;
  vehicleModel: string;
  bayLabel: string;
  plannedStartMin: number;
  plannedEndMin: number;
  durationMin: number;
  partCode: string;
  partStatus: 'IN_STOCK' | 'DELAYED' | 'WAITING';
  customerEta: string;
  isPrimaryDemoTask: boolean;
}

export interface StoryScenario {
  id: StoryScenarioId;
  shortTitle: string;
  fullTitle: string;
  tagline: string;
  severity: 'HIGH' | 'CRITICAL';
  incomingMessage: {
    protocol: string;
    endpoint: string;
    messageId: string;
    sender: string;
    channel: string;
    timestamp: string;
    rawText: string;
    rawJsonEnvelope: Record<string, string>;
    wordTokens: WordTokenAnnotation[];
    validationChecks: Array<{ label: string; sql: string; status: 'PASS' | 'WARN' }>;
  };
  bays: Array<{ id: string; code: string; name: string; type: string }>;
  technicians: Array<{ id: string; code: string; name: string; primarySpec: string }>;
  baselineSlots: TimetableSlot[];
  overrunSlots: TimetableSlot[];
  rippleNodes: RippleNode[];
  solverData: {
    stage1: {
      rippleDepth: number;
      totalNodesAffected: number;
      directCount: number;
      downstreamCount: number;
      summary: string;
    };
    stage2: {
      initialScopeJobs: string[];
      initialFeasible: boolean;
      infeasibilityReason: string;
      expandedScopeJobs: string[];
      preservedJobs: string[];
    };
    stage3: {
      cpsatConstraints: Array<{ name: string; math: string; status: string }>;
      candidates: CandidatePlan[];
    };
    stage4: {
      defaultAlpha: number;
      defaultBeta: number;
      defaultGamma: number;
    };
    stage5: {
      autonomyMode: string;
      thresholdRule: string;
      requiresManagerApproval: boolean;
      promises: CustomerPromiseCompare[];
    };
  };
  mobileTech: {
    techId: string;
    techName: string;
    employeeCode: string;
    pushTitle: string;
    pushBody: string;
    assignedQueue: TechAssignedWorkItem[];
    activeJobCode: string;
    overrunAddedMin: number;
    retrainSample: {
      featureVector: string;
      plannedMin: number;
      actualMin: number;
      deltaMin: number;
      targetModel: string;
      confidenceDrift: string;
    };
  };
}

export const WORKSPACE_START_HOUR = 8;
export const WORKSPACE_START_MIN = 30; // 08:30 IST
export const TOTAL_TIMELINE_MIN = 480; // 08:30 to 16:30 IST (8 hours clean 30m ticks)

export function minToTimeLabel(offsetMin: number): string {
  const total = WORKSPACE_START_HOUR * 60 + WORKSPACE_START_MIN + offsetMin;
  const h = Math.floor(total / 60);
  const m = total % 60;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
}

export const STORY_STEPS: StoryStep[] = [
  {
    index: 0,
    act: 1,
    actTitle: '01 · Inbound Signal & Token Audit',
    title: 'Baseline Schedule v1 Digital Twin',
    activeAgent: 'event',
    activeAgentLabel: 'Schedule v1 Active · Nominal',
    narratorText:
      '08:30 IST at Koramangala Hub. Every bay and technician slot on Schedule v1 has an exact integer start, end, duration, skill certification, and 15–20m Peace Buffer.',
    durationMs: 3600,
  },
  {
    index: 1,
    act: 1,
    actTitle: '01 · Inbound Signal & Token Audit',
    title: 'Webhook Payload -> Word-by-Word Extraction & SQL Check',
    activeAgent: 'event',
    activeAgentLabel: 'Event Agent + SQL Validator',
    narratorText:
      'An inbound disruption payload arrives via HTTP/WebSocket. Each token in the raw text is parsed, mapped to an entity attribute, and verified with an explicit PostgreSQL query.',
    durationMs: 4600,
  },
  {
    index: 2,
    act: 1,
    actTitle: '01 · Inbound Signal & Token Audit',
    title: 'Agent-to-Agent Handoff & Context Assembly',
    activeAgent: 'impact',
    activeAgentLabel: 'Supervisor Pipeline Active',
    narratorText:
      'Once deterministic validation returns ACCEPTED, structured JSON flows from Event Agent → Impact Agent → CP-SAT + ML Solver → Execution Governance.',
    durationMs: 3800,
  },
  {
    index: 3,
    act: 2,
    actTitle: '02 · Dependency Graph & Timetable Impact',
    title: 'Timetable Impact Highlight + Ripple Traversal',
    activeAgent: 'impact',
    activeAgentLabel: 'NetworkX Dependency Graph',
    narratorText:
      'Blocked slots pulse directly on the timetable grid while NetworkX traverses database foreign-key edges to compute R(v_e) = R_direct ∪ R_downstream.',
    durationMs: 4400,
    rippleDepthShown: 2,
  },
  {
    index: 4,
    act: 2,
    actTitle: '02 · Dependency Graph & Timetable Impact',
    title: 'Complete Cascade Radius & Customer Exposure',
    activeAgent: 'impact',
    activeAgentLabel: 'NetworkX Dependency Graph',
    narratorText:
      'Downstream jobs and Customer Promises at risk enter R_downstream. Every slot outside R(v_e) stays untouched.',
    durationMs: 4000,
    rippleDepthShown: 4,
  },
  {
    index: 5,
    act: 3,
    actTitle: '03 · 5-Stage Optimisation & Multi-Case Evaluation',
    title: 'Stages 1–2: Ripple Depth & Scope Expansion Proof',
    activeAgent: 'solver',
    activeAgentLabel: 'Solver Agent · Stages 1–2',
    narratorText:
      'Stage 2 tests the minimal isolated scope J_scope = J_A first. When bay/tech collision causes infeasibility, it expands to J_scope ∪ J_additional while locking unrelated bays.',
    durationMs: 4600,
    solverStage: 2,
  },
  {
    index: 6,
    act: 3,
    actTitle: '03 · 5-Stage Optimisation & Multi-Case Evaluation',
    title: 'Stage 3: Candidate Cases A, B & C — Timetables + ML Values',
    activeAgent: 'solver',
    activeAgentLabel: 'Solver Agent · CP-SAT + Multi-Layer ML',
    narratorText:
      'OR-Tools CP-SAT generates 3 feasible recovery cases (A, B, C). Click any case to inspect its full resulting timetable, exact equation inputs, Peace Time, Grace Time, and ML Score.',
    durationMs: 5800,
    solverStage: 3,
  },
  {
    index: 7,
    act: 3,
    actTitle: '03 · 5-Stage Optimisation & Multi-Case Evaluation',
    title: 'Stage 4: Stability Churn Budget S with Exact Deltas',
    activeAgent: 'solver',
    activeAgentLabel: 'Solver Agent · Stability Control',
    narratorText:
      'Stage 4 evaluates S = Σ(α·c^T + β·c^B + γ·|s′ − s|) per moved job for the active case. Adjust α, β, γ weights live to inspect sensitivity.',
    durationMs: 4600,
    solverStage: 4,
  },
  {
    index: 8,
    act: 3,
    actTitle: '03 · 5-Stage Optimisation & Multi-Case Evaluation',
    title: 'Stage 5: Customer Promise & Governance Gate',
    activeAgent: 'solver',
    activeAgentLabel: 'Solver Agent · SLA Check',
    narratorText:
      'Predicted ETAs are compared against Committed ETAs and Grace Buffers before handing off to Manager Approval.',
    durationMs: 4400,
    solverStage: 5,
  },
  {
    index: 9,
    act: 4,
    actTitle: '04 · Confirmation, Final Timetable & Tech Assignment',
    title: 'Manager Confirms Plan -> Final Timetable + Tech Roster Sync',
    activeAgent: 'execution',
    activeAgentLabel: 'Execution Governance · Commit v2',
    narratorText:
      'Confirming the plan commits Schedule v2 atomically, switches to the verified Final Timetable (viewable by Bay or Technician), and assigns the ordered job queue to the Technician App.',
    durationMs: 5000,
  },
  {
    index: 10,
    act: 5,
    actTitle: '05 · Technician Start-Time Audit & ML Retraining',
    title: 'Technician Start-Time Audit & Late Overrun Recalculation',
    activeAgent: 'technician',
    activeAgentLabel: 'Technician App · Time Audit Engine',
    narratorText:
      'Technician hits Start Job to record actual start time & variance. A mechanical overrun past the assigned slot recalculates downstream slots explainably and flags the sample for ML Retraining.',
    durationMs: 5400,
  },
  {
    index: 11,
    act: 5,
    actTitle: '05 · Technician Start-Time Audit & ML Retraining',
    title: 'Manager Approves ML Retraining Sample',
    activeAgent: 'execution',
    activeAgentLabel: 'Closed-Loop ML Governance',
    narratorText:
      'Manager signs off the audited variance record into the Layer-1 ML Retraining Queue, completing the closed-loop recovery cycle.',
    durationMs: 4800,
  },
];

const SHARED_BAYS = [
  { id: 'BAY-01', code: 'BAY-01', name: 'Express General Bay', type: 'General' },
  { id: 'BAY-02', code: 'BAY-02', name: 'Brakes & Suspension', type: 'Mechanical' },
  { id: 'BAY-03', code: 'BAY-03', name: 'Heavy Drivetrain', type: 'Drivetrain' },
  { id: 'BAY-04', code: 'BAY-04', name: 'EV High-Voltage', type: 'EV HV' },
  { id: 'BAY-05', code: 'BAY-05', name: 'ADAS Calibration', type: 'Calibration' },
];

const SHARED_TECHS = [
  { id: 'TECH-01', code: 'TECH-01', name: 'Rajesh Nair', primarySpec: 'Brakes & Susp (L4)' },
  { id: 'TECH-02', code: 'TECH-02', name: 'Suresh Gowda', primarySpec: 'Engine / Mech (L5)' },
  { id: 'TECH-03', code: 'TECH-03', name: 'Vikram Sharma', primarySpec: 'EV HV Lead (L5)' },
  { id: 'TECH-04', code: 'TECH-04', name: 'Priya Menon', primarySpec: 'ADAS / ECU (L5)' },
  { id: 'TECH-05', code: 'TECH-05', name: 'Amit Verma', primarySpec: 'General / Align (L4)' },
  { id: 'TECH-06', code: 'TECH-06', name: 'Karthik Reddy', primarySpec: 'Multi-Spec EV/Mech (L4)' },
];

export const STORY_SCENARIOS: Record<StoryScenarioId, StoryScenario> = {
  part_delay: {
    id: 'part_delay',
    shortTitle: 'Case 01 · Part Delay (90m)',
    fullTitle: 'Brake Pads Delayed 90m — KA-01-MJ-4821',
    tagline: 'Supplier webhook reports PRT-BRK-PAD arriving at 12:45 IST, blocking Morning BAY-02.',
    severity: 'HIGH',
    incomingMessage: {
      protocol: 'HTTPS Webhook -> FastAPI /api/v1/events/inbound',
      endpoint: 'POST /api/v1/webhooks/whatsapp',
      messageId: 'wamid.HBgMOTE5ODQ1MDc3MjExFQIAERgS',
      sender: 'Bosch Parts Hub (+91-98450-77211)',
      channel: 'WhatsApp Business Webhook',
      timestamp: '08:42:18 IST',
      rawText: 'Brake pads PRT-BRK-PAD for KA-01-MJ-4821 arriving 90 mins late at 12:45 IST.',
      rawJsonEnvelope: {
        message_id: 'wamid.HBgMOTE5ODQ1MDc3MjEx',
        source_channel: 'whatsapp_business',
        sender: '+91-98450-77211',
        received_at_ist: '2026-11-28T08:42:18+05:30',
      },
      wordTokens: [
        {
          id: 't1',
          phrase: 'Brake pads',
          isEntity: true,
          tokenClass: 'PART_PHRASE',
          extractedField: 'event_type / part',
          extractedValue: 'PART_DELAY',
          sqlQuery: "SELECT id FROM parts WHERE name ILIKE '%Brake Pad%'",
          matchedRecord: 'parts.id=prt_02 (Front Ceramic Brake Pads)',
          consumedByAgent: 'Event Agent -> Impact Agent',
        },
        {
          id: 't2',
          phrase: 'PRT-BRK-PAD',
          isEntity: true,
          tokenClass: 'SKU_IDENTIFIER',
          extractedField: 'part_sku',
          extractedValue: 'PRT-BRK-PAD',
          sqlQuery: "SELECT sku, qty_on_hand FROM parts WHERE sku = 'PRT-BRK-PAD'",
          matchedRecord: 'sku=PRT-BRK-PAD · qty_on_hand=0 · job_parts→JOB-002',
          consumedByAgent: 'Impact Agent (Part→Job Edge)',
        },
        { id: 't3', phrase: 'for', isEntity: false },
        {
          id: 't4',
          phrase: 'KA-01-MJ-4821',
          isEntity: true,
          tokenClass: 'VEHICLE_REG',
          extractedField: 'vehicle_registration',
          extractedValue: 'KA-01-MJ-4821',
          sqlQuery: "SELECT id, job_code FROM jobs JOIN vehicles ON ... WHERE reg='KA-01-MJ-4821'",
          matchedRecord: 'vehicles.reg=KA-01-MJ-4821 · Active Job: JOB-002 (Baleno)',
          consumedByAgent: 'Event Validator -> Scope J_A',
        },
        { id: 't5', phrase: 'arriving', isEntity: false },
        {
          id: 't6',
          phrase: '90 mins late',
          isEntity: true,
          tokenClass: 'DURATION_DELTA',
          extractedField: 'delay_minutes',
          extractedValue: '90',
          sqlQuery: 'CHECK delay_minutes > 0 AND delay_minutes <= 600',
          matchedRecord: 'Valid positive delay: +90 minutes',
          consumedByAgent: 'Layer-1 ML & Impact Loss Calc',
        },
        { id: 't7', phrase: 'at', isEntity: false },
        {
          id: 't8',
          phrase: '12:45 IST',
          isEntity: true,
          tokenClass: 'TIMESTAMP_IST',
          extractedField: 'effective_time',
          extractedValue: '2026-11-28T12:45:00+05:30',
          sqlQuery: "CHECK '12:45' BETWEEN workshop.open_time (08:30) AND close_time (19:30)",
          matchedRecord: 'Offset minute R_p = (12:45 - 08:30) = 255 min',
          consumedByAgent: 'CP-SAT Hard Constraint: s_J2 >= 255',
        },
      ],
      validationChecks: [
        {
          label: 'Vehicle KA-01-MJ-4821 & JOB-002 verified',
          sql: "SELECT id FROM jobs WHERE job_code='JOB-002' AND planned_state='scheduled'",
          status: 'PASS',
        },
        {
          label: 'Part PRT-BRK-PAD mapped to JOB-002 requirement',
          sql: "SELECT * FROM job_parts WHERE job_id='JOB-002' AND part_sku='PRT-BRK-PAD'",
          status: 'PASS',
        },
        {
          label: 'Effective ETA 12:45 (255m) within operating hours',
          sql: "CHECK effective_time <= workshop.close_time ('19:30+05:30')",
          status: 'PASS',
        },
      ],
    },
    bays: SHARED_BAYS,
    technicians: SHARED_TECHS,
    baselineSlots: [
      {
        id: 'j1',
        jobCode: 'JOB-001',
        vehicleReg: 'KA-05-NB-1192',
        vehicleModel: 'Hyundai Creta SX',
        title: '20k Periodic Oil Service',
        bayId: 'BAY-01',
        bayLabel: 'BAY-01',
        techId: 'TECH-05',
        techName: 'Amit Verma',
        startMin: 0,
        endMin: 75,
        durationMin: 75,
        partCode: 'PRT-OIL-5W30',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Rohan Kulkarni',
        customerTier: 'Standard',
        committedEtaMin: 105,
        status: 'in_progress',
        changeType: 'UNCHANGED',
        explainReason: 'Already started at 08:30 on BAY-01. Frozen by In-Progress Lock.',
        skillCheck: 'general_service L4 >= L3',
        isPreserved: true,
      },
      {
        id: 'j2',
        jobCode: 'JOB-002',
        vehicleReg: 'KA-01-MJ-4821',
        vehicleModel: 'Maruti Baleno Alpha',
        title: 'Front Brake Pad & Rotor',
        bayId: 'BAY-02',
        bayLabel: 'BAY-02',
        techId: 'TECH-01',
        techName: 'Rajesh Nair',
        startMin: 30,
        endMin: 120,
        durationMin: 90,
        partCode: 'PRT-BRK-PAD',
        partStatus: 'DELAYED',
        peaceBufferMin: 15,
        customerName: 'Ananya Deshmukh',
        customerTier: 'Priority',
        committedEtaMin: 150,
        status: 'blocked',
        changeType: 'BLOCKED',
        explainReason: 'Blocked at 09:00 because required part PRT-BRK-PAD arrives at 12:45 IST (min 255).',
        skillCheck: 'brake_susp L4 >= L3',
        isImpacted: true,
      },
      {
        id: 'j3',
        jobCode: 'JOB-003',
        vehicleReg: 'KA-03-HT-7740',
        vehicleModel: 'Mahindra XUV700',
        title: 'Suspension Lower Arm Inspection',
        bayId: 'BAY-02',
        bayLabel: 'BAY-02',
        techId: 'TECH-01',
        techName: 'Rajesh Nair',
        startMin: 135,
        endMin: 210,
        durationMin: 75,
        partCode: 'PRT-SUS-ARM',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Deepika Rao',
        customerTier: 'Fleet',
        committedEtaMin: 240,
        status: 'scheduled',
        changeType: 'UNCHANGED',
        explainReason: 'Scheduled 10:45–12:00 on BAY-02 behind JOB-002 with 15m Peace Buffer.',
        skillCheck: 'brake_susp L4 >= L3',
        isDownstream: true,
      },
      {
        id: 'j7',
        jobCode: 'JOB-007',
        vehicleReg: 'KA-51-AB-6104',
        vehicleModel: 'Honda City e:HEV',
        title: 'Rear Brake Caliper Service',
        bayId: 'BAY-02',
        bayLabel: 'BAY-02',
        techId: 'TECH-06',
        techName: 'Karthik Reddy',
        startMin: 240,
        endMin: 330,
        durationMin: 90,
        partCode: 'PRT-BRK-CAL',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Kavita Sharma',
        customerTier: 'Standard',
        committedEtaMin: 360,
        status: 'scheduled',
        changeType: 'UNCHANGED',
        explainReason: 'Scheduled 12:30–14:00 on BAY-02; collides if JOB-002 shifts directly to 12:45.',
        skillCheck: 'brake_susp L4 >= L3',
        isDownstream: true,
      },
      {
        id: 'j4',
        jobCode: 'JOB-004',
        vehicleReg: 'KA-02-MC-8834',
        vehicleModel: 'Toyota Innova Hycross',
        title: 'Clutch Plate Overhaul',
        bayId: 'BAY-03',
        bayLabel: 'BAY-03',
        techId: 'TECH-02',
        techName: 'Suresh Gowda',
        startMin: 15,
        endMin: 165,
        durationMin: 150,
        partCode: 'PRT-CLU-KIT',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 20,
        customerName: 'Meenakshi S.',
        customerTier: 'Priority',
        committedEtaMin: 195,
        status: 'in_progress',
        changeType: 'UNCHANGED',
        explainReason: 'In progress on BAY-03; completely outside ripple radius R(v_e).',
        skillCheck: 'engine_mech L5 >= L4',
        isPreserved: true,
      },
      {
        id: 'j5',
        jobCode: 'JOB-005',
        vehicleReg: 'KA-01-EV-2026',
        vehicleModel: 'Tata Nexon EV Max',
        title: 'HV Battery Thermal Check',
        bayId: 'BAY-04',
        bayLabel: 'BAY-04',
        techId: 'TECH-03',
        techName: 'Vikram Sharma',
        startMin: 30,
        endMin: 120,
        durationMin: 90,
        partCode: 'PRT-EV-COOL',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Siddharth Iyer',
        customerTier: 'Priority',
        committedEtaMin: 150,
        status: 'scheduled',
        changeType: 'UNCHANGED',
        explainReason: 'EV diagnostic isolated on BAY-04; preserved untouched.',
        skillCheck: 'ev_hv_diag L5 >= L3',
        isPreserved: true,
      },
      {
        id: 'j6',
        jobCode: 'JOB-006',
        vehicleReg: 'KA-04-ZK-3319',
        vehicleModel: 'Kia Seltos GTX',
        title: 'ADAS Front Radar Calibration',
        bayId: 'BAY-05',
        bayLabel: 'BAY-05',
        techId: 'TECH-04',
        techName: 'Priya Menon',
        startMin: 60,
        endMin: 165,
        durationMin: 105,
        partCode: 'PRT-CAM-SENS',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Arjun Kapoor',
        customerTier: 'Standard',
        committedEtaMin: 195,
        status: 'scheduled',
        changeType: 'UNCHANGED',
        explainReason: 'ADAS calibration on BAY-05; isolated and preserved.',
        skillCheck: 'adas_ecu L5 >= L4',
        isPreserved: true,
      },
    ],
    overrunSlots: [
      {
        id: 'j1',
        jobCode: 'JOB-001',
        vehicleReg: 'KA-05-NB-1192',
        vehicleModel: 'Hyundai Creta SX',
        title: '20k Periodic Oil Service',
        bayId: 'BAY-01',
        bayLabel: 'BAY-01',
        techId: 'TECH-05',
        techName: 'Amit Verma',
        startMin: 0,
        endMin: 75,
        durationMin: 75,
        partCode: 'PRT-OIL-5W30',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Rohan Kulkarni',
        customerTier: 'Standard',
        committedEtaMin: 105,
        status: 'completed',
        changeType: 'UNCHANGED',
        explainReason: 'Completed on time at 09:45 IST.',
        skillCheck: 'general_service L4 >= L3',
        isPreserved: true,
      },
      {
        id: 'j3',
        jobCode: 'JOB-003',
        vehicleReg: 'KA-03-HT-7740',
        vehicleModel: 'Mahindra XUV700',
        title: 'Suspension Lower Arm (+35m Seized Bolt Overrun)',
        bayId: 'BAY-02',
        bayLabel: 'BAY-02',
        techId: 'TECH-01',
        techName: 'Rajesh Nair',
        startMin: 30,
        endMin: 140,
        durationMin: 110,
        partCode: 'PRT-SUS-ARM',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Deepika Rao',
        customerTier: 'Fleet',
        committedEtaMin: 240,
        status: 'delayed',
        changeType: 'OVERRUN_SHIFTED',
        oldTimeRange: '09:00–10:15',
        deltaStartMin: 0,
        explainReason: 'Started 09:00, seized lower-arm bolt added +35m actual duration (finish 10:50). Logged for ML retraining.',
        skillCheck: 'brake_susp L4 >= L3',
        isImpacted: true,
      },
      {
        id: 'j7',
        jobCode: 'JOB-007',
        vehicleReg: 'KA-51-AB-6104',
        vehicleModel: 'Honda City e:HEV',
        title: 'Rear Brake Caliper (Auto-Shifted +35m)',
        bayId: 'BAY-02',
        bayLabel: 'BAY-02',
        techId: 'TECH-06',
        techName: 'Karthik Reddy',
        startMin: 155,
        endMin: 245,
        durationMin: 90,
        partCode: 'PRT-BRK-CAL',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Kavita Sharma',
        customerTier: 'Standard',
        committedEtaMin: 360,
        status: 'scheduled',
        changeType: 'OVERRUN_SHIFTED',
        oldTimeRange: '10:30–12:00',
        deltaStartMin: 35,
        explainReason: 'Pushed +35m (10:30→11:05) so Rajesh finishes JOB-003 at 10:50 + retains 15m Peace Buffer before BAY-02 handover.',
        skillCheck: 'brake_susp L4 >= L3',
        isDownstream: true,
      },
      {
        id: 'j2',
        jobCode: 'JOB-002',
        vehicleReg: 'KA-01-MJ-4821',
        vehicleModel: 'Maruti Baleno Alpha',
        title: 'Front Brake Pad & Rotor (Absorbed +5m inside gap)',
        bayId: 'BAY-02',
        bayLabel: 'BAY-02',
        techId: 'TECH-01',
        techName: 'Rajesh Nair',
        startMin: 260,
        endMin: 350,
        durationMin: 90,
        partCode: 'PRT-BRK-PAD',
        partStatus: 'WAITING',
        peaceBufferMin: 15,
        customerName: 'Ananya Deshmukh',
        customerTier: 'Priority',
        committedEtaMin: 360,
        status: 'scheduled',
        changeType: 'PUSHED_BACK',
        oldTimeRange: '12:45–14:15',
        deltaStartMin: 5,
        explainReason: 'Moved 5 mins (12:45→12:50) to preserve 15m Peace Buffer after JOB-007 ends at 12:35.',
        skillCheck: 'brake_susp L4 >= L3',
      },
      {
        id: 'j4',
        jobCode: 'JOB-004',
        vehicleReg: 'KA-02-MC-8834',
        vehicleModel: 'Toyota Innova Hycross',
        title: 'Clutch Plate Overhaul',
        bayId: 'BAY-03',
        bayLabel: 'BAY-03',
        techId: 'TECH-02',
        techName: 'Suresh Gowda',
        startMin: 15,
        endMin: 165,
        durationMin: 150,
        partCode: 'PRT-CLU-KIT',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 20,
        customerName: 'Meenakshi S.',
        customerTier: 'Priority',
        committedEtaMin: 195,
        status: 'in_progress',
        changeType: 'UNCHANGED',
        explainReason: 'Preserved untouched on BAY-03.',
        skillCheck: 'engine_mech L5 >= L4',
        isPreserved: true,
      },
      {
        id: 'j5',
        jobCode: 'JOB-005',
        vehicleReg: 'KA-01-EV-2026',
        vehicleModel: 'Tata Nexon EV Max',
        title: 'HV Battery Thermal Check',
        bayId: 'BAY-04',
        bayLabel: 'BAY-04',
        techId: 'TECH-03',
        techName: 'Vikram Sharma',
        startMin: 30,
        endMin: 120,
        durationMin: 90,
        partCode: 'PRT-EV-COOL',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Siddharth Iyer',
        customerTier: 'Priority',
        committedEtaMin: 150,
        status: 'scheduled',
        changeType: 'UNCHANGED',
        explainReason: 'Preserved untouched on BAY-04.',
        skillCheck: 'ev_hv_diag L5 >= L3',
        isPreserved: true,
      },
      {
        id: 'j6',
        jobCode: 'JOB-006',
        vehicleReg: 'KA-04-ZK-3319',
        vehicleModel: 'Kia Seltos GTX',
        title: 'ADAS Front Radar Calibration',
        bayId: 'BAY-05',
        bayLabel: 'BAY-05',
        techId: 'TECH-04',
        techName: 'Priya Menon',
        startMin: 60,
        endMin: 165,
        durationMin: 105,
        partCode: 'PRT-CAM-SENS',
        partStatus: 'IN_STOCK',
        peaceBufferMin: 15,
        customerName: 'Arjun Kapoor',
        customerTier: 'Standard',
        committedEtaMin: 195,
        status: 'scheduled',
        changeType: 'UNCHANGED',
        explainReason: 'Preserved untouched on BAY-05.',
        skillCheck: 'adas_ecu L5 >= L4',
        isPreserved: true,
      },
    ],
    rippleNodes: [
      {
        id: 'rn-1',
        depth: 0,
        label: 'Part Delay: PRT-BRK-PAD',
        sublabel: 'Ready time pushed to 12:45 IST (min 255)',
        category: 'root',
        setType: 'direct',
        tokenName: 'PRT-BRK-PAD',
      },
      {
        id: 'rn-2',
        depth: 1,
        label: 'Blocked Job: JOB-002',
        sublabel: 'KA-01-MJ-4821 Baleno Brake Pad (09:00 cannot start)',
        category: 'job',
        setType: 'direct',
        tokenName: 'JOB-002',
      },
      {
        id: 'rn-3',
        depth: 2,
        label: 'Resource Hold: BAY-02 & TECH-01',
        sublabel: '90m empty morning bay slot & Rajesh idle',
        category: 'bay',
        setType: 'direct',
        tokenName: 'BAY-02, TECH-01',
      },
      {
        id: 'rn-4',
        depth: 3,
        label: 'Downstream Collision: JOB-003 & JOB-007',
        sublabel: 'JOB-007 (12:30) collides with shifted JOB-002 (12:45)',
        category: 'downstream',
        setType: 'downstream',
        tokenName: 'JOB-003, JOB-007',
      },
      {
        id: 'rn-5',
        depth: 4,
        label: 'Customer SLA Risk: Ananya Deshmukh & Kavita',
        sublabel: 'Priority 11:00 SLA breached; Kavita breach preventable',
        category: 'customer',
        setType: 'downstream',
        tokenName: 'CUST-01, CUST-07',
      },
    ],
    solverData: {
      stage1: {
        rippleDepth: 4,
        totalNodesAffected: 5,
        directCount: 3,
        downstreamCount: 2,
        summary: 'Ripple contained strictly within BAY-02 mechanical chain; Bays 1, 3, 4, 5 have zero edge overlap.',
      },
      stage2: {
        initialScopeJobs: ['JOB-002'],
        initialFeasible: false,
        infeasibilityReason: 'Shifting JOB-002 alone to 12:45–14:15 overlaps JOB-007 (12:30–14:00) on BAY-02.',
        expandedScopeJobs: ['JOB-002', 'JOB-003', 'JOB-007'],
        preservedJobs: ['JOB-001 (In-Progress)', 'JOB-004 (In-Progress)', 'JOB-005 (EV)', 'JOB-006 (ADAS)'],
      },
      stage3: {
        cpsatConstraints: [
          { name: 'Duration Identity', math: 'e_j = s_j + d_j (J2=90m, J3=75m, J7=90m)', status: 'SATISFIED ✓' },
          { name: 'Single Assignment', math: 'Σ_{t,b} x_{jtb} = 1 ∀ j ∈ J_scope', status: 'SATISFIED ✓' },
          { name: 'Part Readiness', math: 's_J2 >= 255 (12:45 IST)', status: 'SATISFIED ✓' },
          { name: 'Bay & Tech NoOverlap', math: 'AddNoOverlap(BAY-02), AddNoOverlap(TECH-01)', status: 'SATISFIED ✓' },
          { name: 'Skill Level', math: 'Skill(TECH-01, brake_susp) = L4 >= L3', status: 'SATISFIED ✓' },
        ],
        candidates: [
          {
            id: 'A',
            name: 'Case A · Naive Sequential Push',
            badge: 'High Idle Gap',
            recommended: false,
            totalDelayMin: 345,
            churnScore: 345,
            stabilityScore: 76.0,
            peaceTimeMin: 0,
            graceTimeMin: 5,
            idleGapMin: 90,
            overtimeRiskPct: 28,
            mlCompositeScore: 10.4,
            constraintsSatisfied: '5/5 Hard OK',
            summary: 'Leaves BAY-02 idle 09:00–10:45 (90m waste) and pushes JOB-007 to 14:15–15:45 (breaching 14:30 SLA).',
            mlInputs: {
              skillFit: 0.96,
              idleGap: 90,
              overtimeRisk: 0.28,
              workloadImbalance: 0.35,
              weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 },
              layer1PredictedMin: 95,
              layer1BaseMin: 90,
            },
            movedJobs: [
              {
                jobCode: 'JOB-002',
                techChanged: 0,
                bayChanged: 0,
                deltaStartMin: 225,
                oldSlot: '09:00–10:30',
                newSlot: '12:45–14:15',
                oldTech: 'Rajesh (TECH-01)',
                newTech: 'Rajesh (TECH-01)',
                oldBay: 'BAY-02',
                newBay: 'BAY-02',
                reason: 'Waits for 12:45 part arrival',
              },
              {
                jobCode: 'JOB-007',
                techChanged: 0,
                bayChanged: 0,
                deltaStartMin: 120,
                oldSlot: '12:30–14:00',
                newSlot: '14:30–16:00',
                oldTech: 'Karthik (TECH-06)',
                newTech: 'Karthik (TECH-06)',
                oldBay: 'BAY-02',
                newBay: 'BAY-02',
                reason: 'Forced behind JOB-002 — breaches Kavita 14:30 SLA!',
              },
            ],
            slots: [
              // Same untouched J1, J4, J5, J6 + Naive J3 (untouched 10:45), J2 (12:45), J7 (14:30)
              {
                id: 'j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX',
                title: '20k Periodic Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma',
                startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Rohan Kulkarni', customerTier: 'Standard', committedEtaMin: 105, status: 'in_progress',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L4 >= L3', isPreserved: true,
              },
              {
                id: 'j3', jobCode: 'JOB-003', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700',
                title: 'Suspension Lower Arm (Untouched — 90m Gap Before!)', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-01', techName: 'Rajesh Nair',
                startMin: 135, endMin: 210, durationMin: 75, partCode: 'PRT-SUS-ARM', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Deepika Rao', customerTier: 'Fleet', committedEtaMin: 240, status: 'scheduled',
                changeType: 'UNCHANGED', explainReason: 'Not pulled forward; leaves 09:00–10:45 idle gap.', skillCheck: 'L4 >= L3',
              },
              {
                id: 'j2', jobCode: 'JOB-002', vehicleReg: 'KA-01-MJ-4821', vehicleModel: 'Maruti Baleno Alpha',
                title: 'Front Brake Pad & Rotor', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-01', techName: 'Rajesh Nair',
                startMin: 255, endMin: 345, durationMin: 90, partCode: 'PRT-BRK-PAD', partStatus: 'WAITING', peaceBufferMin: 15,
                customerName: 'Ananya Deshmukh', customerTier: 'Priority', committedEtaMin: 360, status: 'scheduled',
                changeType: 'PUSHED_BACK', oldTimeRange: '09:00–10:30', deltaStartMin: 225,
                explainReason: 'Pushed to 12:45 awaiting PRT-BRK-PAD.', skillCheck: 'L4 >= L3', isImpacted: true,
              },
              {
                id: 'j7', jobCode: 'JOB-007', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV',
                title: 'Rear Brake Caliper (BREACHES 14:30 SLA)', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-06', techName: 'Karthik Reddy',
                startMin: 360, endMin: 450, durationMin: 90, partCode: 'PRT-BRK-CAL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Kavita Sharma', customerTier: 'Standard', committedEtaMin: 360, status: 'delayed',
                changeType: 'PUSHED_BACK', oldTimeRange: '12:30–14:00', deltaStartMin: 120,
                explainReason: 'Delayed past 14:30 committed delivery -> finishes 16:00 (+90m breach).', skillCheck: 'L4 >= L3', isDownstream: true,
              },
              {
                id: 'j4', jobCode: 'JOB-004', vehicleReg: 'KA-02-MC-8834', vehicleModel: 'Toyota Innova Hycross',
                title: 'Clutch Plate Overhaul', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-02', techName: 'Suresh Gowda',
                startMin: 15, endMin: 165, durationMin: 150, partCode: 'PRT-CLU-KIT', partStatus: 'IN_STOCK', peaceBufferMin: 20,
                customerName: 'Meenakshi S.', customerTier: 'Priority', committedEtaMin: 195, status: 'in_progress',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true,
              },
              {
                id: 'j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max',
                title: 'HV Battery Thermal Check', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma',
                startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Siddharth Iyer', customerTier: 'Priority', committedEtaMin: 150, status: 'scheduled',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L3', isPreserved: true,
              },
              {
                id: 'j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX',
                title: 'ADAS Front Radar Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon',
                startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Arjun Kapoor', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true,
              },
            ],
          },
          {
            id: 'B',
            name: 'Case B · Gap-Fill + Stability Optimal',
            badge: 'Recommended Optimal',
            recommended: true,
            totalDelayMin: 90,
            churnScore: 450,
            stabilityScore: 91.2,
            peaceTimeMin: 15,
            graceTimeMin: 15,
            idleGapMin: 15,
            overtimeRiskPct: 6,
            mlCompositeScore: 79.8,
            constraintsSatisfied: '5/5 Hard OK',
            summary: 'Pulls JOB-003 (09:00) & JOB-007 (10:30) forward into the empty BAY-02 morning window. Zero tech switches, zero bay swaps, Kavita delivered 2.5 hrs EARLY.',
            mlInputs: {
              skillFit: 0.96,
              idleGap: 15,
              overtimeRisk: 0.06,
              workloadImbalance: 0.16,
              weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 },
              layer1PredictedMin: 90,
              layer1BaseMin: 90,
            },
            movedJobs: [
              {
                jobCode: 'JOB-003',
                techChanged: 0,
                bayChanged: 0,
                deltaStartMin: 105,
                oldSlot: '10:45–12:00',
                newSlot: '09:00–10:15',
                oldTech: 'Rajesh (TECH-01)',
                newTech: 'Rajesh (TECH-01)',
                oldBay: 'BAY-02',
                newBay: 'BAY-02',
                reason: 'Pulled forward 105m into empty 09:00 BAY-02 slot with Rajesh already on-bay',
              },
              {
                jobCode: 'JOB-007',
                techChanged: 0,
                bayChanged: 0,
                deltaStartMin: 120,
                oldSlot: '12:30–14:00',
                newSlot: '10:30–12:00',
                oldTech: 'Karthik (TECH-06)',
                newTech: 'Karthik (TECH-06)',
                oldBay: 'BAY-02',
                newBay: 'BAY-02',
                reason: 'Pulled forward 120m to complete before JOB-002 pad arrives; keeps 15m Peace Buffer',
              },
              {
                jobCode: 'JOB-002',
                techChanged: 0,
                bayChanged: 0,
                deltaStartMin: 225,
                oldSlot: '09:00–10:30',
                newSlot: '12:45–14:15',
                oldTech: 'Rajesh (TECH-01)',
                newTech: 'Rajesh (TECH-01)',
                oldBay: 'BAY-02',
                newBay: 'BAY-02',
                reason: 'Starts immediately upon 12:45 PRT-BRK-PAD arrival with full 45m Grace window',
              },
            ],
            slots: [
              {
                id: 'j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX',
                title: '20k Periodic Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma',
                startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Rohan Kulkarni', customerTier: 'Standard', committedEtaMin: 105, status: 'in_progress',
                changeType: 'UNCHANGED', explainReason: 'Preserved — In-Progress Lock.', skillCheck: 'general_service L4 >= L3', isPreserved: true,
              },
              {
                id: 'j3', jobCode: 'JOB-003', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700',
                title: 'Suspension Lower Arm (Pulled -> 09:00)', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-01', techName: 'Rajesh Nair',
                startMin: 30, endMin: 105, durationMin: 75, partCode: 'PRT-SUS-ARM', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Deepika Rao', customerTier: 'Fleet', committedEtaMin: 240, status: 'scheduled',
                changeType: 'PULLED_FORWARD', oldTimeRange: '10:45–12:00', deltaStartMin: -105,
                explainReason: 'Pulled -105m into BAY-02 09:00 slot. Keeps same tech (Rajesh) & same bay (BAY-02) with 15m Peace Buffer.',
                skillCheck: 'brake_susp L4 >= L3', isDownstream: true,
              },
              {
                id: 'j7', jobCode: 'JOB-007', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV',
                title: 'Rear Brake Caliper (Pulled -> 10:30)', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-06', techName: 'Karthik Reddy',
                startMin: 120, endMin: 210, durationMin: 90, partCode: 'PRT-BRK-CAL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Kavita Sharma', customerTier: 'Standard', committedEtaMin: 360, status: 'scheduled',
                changeType: 'PULLED_FORWARD', oldTimeRange: '12:30–14:00', deltaStartMin: -120,
                explainReason: 'Pulled -120m to 10:30–12:00 right after 15m Peace Buffer; clears BAY-02 45 mins before pads arrive.',
                skillCheck: 'brake_susp L4 >= L3', isDownstream: true,
              },
              {
                id: 'j2', jobCode: 'JOB-002', vehicleReg: 'KA-01-MJ-4821', vehicleModel: 'Maruti Baleno Alpha',
                title: 'Front Brake Pad & Rotor (Part 12:45)', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-01', techName: 'Rajesh Nair',
                startMin: 255, endMin: 345, durationMin: 90, partCode: 'PRT-BRK-PAD', partStatus: 'WAITING', peaceBufferMin: 15,
                customerName: 'Ananya Deshmukh', customerTier: 'Priority', committedEtaMin: 360, status: 'scheduled',
                changeType: 'PUSHED_BACK', oldTimeRange: '09:00–10:30', deltaStartMin: 225,
                explainReason: 'Starts at 12:45 IST (exact PRT-BRK-PAD readiness). Same tech & bay; WhatsApp ETA sent.',
                skillCheck: 'brake_susp L4 >= L3', isImpacted: true,
              },
              {
                id: 'j4', jobCode: 'JOB-004', vehicleReg: 'KA-02-MC-8834', vehicleModel: 'Toyota Innova Hycross',
                title: 'Clutch Plate Overhaul', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-02', techName: 'Suresh Gowda',
                startMin: 15, endMin: 165, durationMin: 150, partCode: 'PRT-CLU-KIT', partStatus: 'IN_STOCK', peaceBufferMin: 20,
                customerName: 'Meenakshi S.', customerTier: 'Priority', committedEtaMin: 195, status: 'in_progress',
                changeType: 'UNCHANGED', explainReason: 'Preserved untouched on BAY-03.', skillCheck: 'engine_mech L5 >= L4', isPreserved: true,
              },
              {
                id: 'j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max',
                title: 'HV Battery Thermal Check', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma',
                startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Siddharth Iyer', customerTier: 'Priority', committedEtaMin: 150, status: 'scheduled',
                changeType: 'UNCHANGED', explainReason: 'Preserved untouched on BAY-04.', skillCheck: 'ev_hv_diag L5 >= L3', isPreserved: true,
              },
              {
                id: 'j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX',
                title: 'ADAS Front Radar Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon',
                startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Arjun Kapoor', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled',
                changeType: 'UNCHANGED', explainReason: 'Preserved untouched on BAY-05.', skillCheck: 'adas_ecu L5 >= L4', isPreserved: true,
              },
            ],
          },
          {
            id: 'C',
            name: 'Case C · Cross-Bay Spill to BAY-01',
            badge: 'Extra Bay & Tech Switch',
            recommended: false,
            totalDelayMin: 105,
            churnScore: 685,
            stabilityScore: 71.0,
            peaceTimeMin: 10,
            graceTimeMin: 10,
            idleGapMin: 30,
            overtimeRiskPct: 18,
            mlCompositeScore: 62.1,
            constraintsSatisfied: '5/5 Hard OK',
            summary: 'Moves JOB-007 onto General Bay 1 & switches technician to Rajesh; incurs α=80 tech switch + β=50 bay switch penalty.',
            mlInputs: {
              skillFit: 0.94,
              idleGap: 30,
              overtimeRisk: 0.18,
              workloadImbalance: 0.17,
              weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 },
              layer1PredictedMin: 95,
              layer1BaseMin: 90,
            },
            movedJobs: [
              {
                jobCode: 'JOB-003',
                techChanged: 0,
                bayChanged: 0,
                deltaStartMin: 105,
                oldSlot: '10:45–12:00',
                newSlot: '09:00–10:15',
                oldTech: 'Rajesh (TECH-01)',
                newTech: 'Rajesh (TECH-01)',
                oldBay: 'BAY-02',
                newBay: 'BAY-02',
                reason: 'Pulled to morning BAY-02',
              },
              {
                jobCode: 'JOB-007',
                techChanged: 1,
                bayChanged: 1,
                deltaStartMin: 90,
                oldSlot: '12:30–14:00',
                newSlot: '11:00–12:30',
                oldTech: 'Karthik (TECH-06)',
                newTech: 'Rajesh (TECH-01)',
                oldBay: 'BAY-02',
                newBay: 'BAY-01',
                reason: 'Switches Bay (BAY-02→01) + Tech (Karthik→Rajesh), adds 130 switch penalty',
              },
              {
                jobCode: 'JOB-002',
                techChanged: 0,
                bayChanged: 0,
                deltaStartMin: 225,
                oldSlot: '09:00–10:30',
                newSlot: '12:45–14:15',
                oldTech: 'Rajesh (TECH-01)',
                newTech: 'Rajesh (TECH-01)',
                oldBay: 'BAY-02',
                newBay: 'BAY-02',
                reason: 'Starts after 12:45 part delivery',
              },
            ],
            slots: [
              {
                id: 'j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX',
                title: '20k Periodic Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma',
                startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Rohan Kulkarni', customerTier: 'Standard', committedEtaMin: 105, status: 'in_progress',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L4 >= L3', isPreserved: true,
              },
              {
                id: 'j7', jobCode: 'JOB-007', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV',
                title: 'Rear Brake Caliper (Swapped BAY-01 + Rajesh)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-01', techName: 'Rajesh Nair',
                startMin: 150, endMin: 240, durationMin: 90, partCode: 'PRT-BRK-CAL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Kavita Sharma', customerTier: 'Standard', committedEtaMin: 360, status: 'scheduled',
                changeType: 'TECH_REASSIGNED', oldTimeRange: '12:30–14:00', deltaStartMin: -90,
                explainReason: 'Cross-bay swap onto BAY-01 + Tech switch to Rajesh (+130 churn cost).', skillCheck: 'L4 >= L3', isDownstream: true,
              },
              {
                id: 'j3', jobCode: 'JOB-003', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700',
                title: 'Suspension Lower Arm (Pulled -> 09:00)', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-01', techName: 'Rajesh Nair',
                startMin: 30, endMin: 105, durationMin: 75, partCode: 'PRT-SUS-ARM', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Deepika Rao', customerTier: 'Fleet', committedEtaMin: 240, status: 'scheduled',
                changeType: 'PULLED_FORWARD', oldTimeRange: '10:45–12:00', deltaStartMin: -105,
                explainReason: 'Pulled forward to 09:00.', skillCheck: 'L4 >= L3',
              },
              {
                id: 'j2', jobCode: 'JOB-002', vehicleReg: 'KA-01-MJ-4821', vehicleModel: 'Maruti Baleno Alpha',
                title: 'Front Brake Pad & Rotor', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-01', techName: 'Rajesh Nair',
                startMin: 255, endMin: 345, durationMin: 90, partCode: 'PRT-BRK-PAD', partStatus: 'WAITING', peaceBufferMin: 15,
                customerName: 'Ananya Deshmukh', customerTier: 'Priority', committedEtaMin: 360, status: 'scheduled',
                changeType: 'PUSHED_BACK', oldTimeRange: '09:00–10:30', deltaStartMin: 225,
                explainReason: 'Moved to 12:45 awaiting pads.', skillCheck: 'L4 >= L3', isImpacted: true,
              },
              {
                id: 'j4', jobCode: 'JOB-004', vehicleReg: 'KA-02-MC-8834', vehicleModel: 'Toyota Innova Hycross',
                title: 'Clutch Plate Overhaul', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-02', techName: 'Suresh Gowda',
                startMin: 15, endMin: 165, durationMin: 150, partCode: 'PRT-CLU-KIT', partStatus: 'IN_STOCK', peaceBufferMin: 20,
                customerName: 'Meenakshi S.', customerTier: 'Priority', committedEtaMin: 195, status: 'in_progress',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true,
              },
              {
                id: 'j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max',
                title: 'HV Battery Thermal Check', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma',
                startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Siddharth Iyer', customerTier: 'Priority', committedEtaMin: 150, status: 'scheduled',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L3', isPreserved: true,
              },
              {
                id: 'j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX',
                title: 'ADAS Front Radar Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon',
                startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15,
                customerName: 'Arjun Kapoor', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled',
                changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true,
              },
            ],
          },
        ],
      },
      stage4: {
        defaultAlpha: 80,
        defaultBeta: 50,
        defaultGamma: 1,
      },
      stage5: {
        autonomyMode: 'LEVEL_1_ASSIST',
        thresholdRule: 'Priority Customer ETA shifted > 15m Grace Buffer -> Manager Signoff Required',
        requiresManagerApproval: true,
        promises: [
          {
            jobCode: 'JOB-003',
            customerName: 'Deepika Rao',
            tier: 'Fleet',
            committedEta: '12:30 IST',
            predictedBeforeRecovery: '12:00 IST',
            predictedAfterRecovery: '10:15 IST (Early -2h15m)',
            graceBufferMin: 15,
            status: 'ON_TIME',
          },
          {
            jobCode: 'JOB-007',
            customerName: 'Kavita Sharma',
            tier: 'Standard',
            committedEta: '14:30 IST',
            predictedBeforeRecovery: '16:00 IST (Breach +90m)',
            predictedAfterRecovery: '12:00 IST (Breach Prevented ✓)',
            graceBufferMin: 15,
            status: 'BREACH_PREVENTED',
          },
          {
            jobCode: 'JOB-002',
            customerName: 'Ananya Deshmukh',
            tier: 'Priority',
            committedEta: '11:00 IST',
            predictedBeforeRecovery: 'Blocked Indefinitely',
            predictedAfterRecovery: '14:15 IST (Auto-WhatsApp Update)',
            graceBufferMin: 15,
            status: 'RISK_NOTIFY',
          },
        ],
      },
    },
    mobileTech: {
      techId: 'TECH-01',
      techName: 'Rajesh Nair',
      employeeCode: 'TECH-01',
      pushTitle: 'Schedule v2 Assigned · BAY-02',
      pushBody: 'JOB-003 (XUV700) pulled to 09:00–10:15. JOB-002 (Baleno) moved to 12:45–14:15.',
      assignedQueue: [
        {
          order: 1,
          jobCode: 'JOB-003',
          title: 'Suspension Lower Arm Inspection',
          vehicleReg: 'KA-03-HT-7740',
          vehicleModel: 'Mahindra XUV700',
          bayLabel: 'BAY-02',
          plannedStartMin: 30, // 09:00
          plannedEndMin: 105, // 10:15
          durationMin: 75,
          partCode: 'PRT-SUS-ARM',
          partStatus: 'IN_STOCK',
          customerEta: '12:30 IST',
          isPrimaryDemoTask: true,
        },
        {
          order: 2,
          jobCode: 'JOB-002',
          title: 'Front Brake Pad & Rotor',
          vehicleReg: 'KA-01-MJ-4821',
          vehicleModel: 'Maruti Baleno Alpha',
          bayLabel: 'BAY-02',
          plannedStartMin: 255, // 12:45
          plannedEndMin: 345, // 14:15
          durationMin: 90,
          partCode: 'PRT-BRK-PAD',
          partStatus: 'WAITING',
          customerEta: '14:15 IST',
          isPrimaryDemoTask: false,
        },
      ],
      activeJobCode: 'JOB-003',
      overrunAddedMin: 35,
      retrainSample: {
        featureVector: '[XUV700, 48k_km, monsoon_rust=1, bay=BAY-02, tech=TECH-01]',
        plannedMin: 75,
        actualMin: 110,
        deltaMin: 35,
        targetModel: 'Layer-1 Duration & Corrosion Delay Predictor (v2.3 -> v2.4)',
        confidenceDrift: '+18.4% tail-duration variance observed on >45k km SUV suspension bolts',
      },
    },
  },

  tech_absent: {
    id: 'tech_absent',
    shortTitle: 'Case 02 · EV Specialist Absent',
    fullTitle: 'EV Specialist Unavailable — Vikram Sharma (TECH-03)',
    tagline: 'Certified EV HV lead reports sick; backup specialist Karthik (TECH-06) steps in via dual handoff.',
    severity: 'CRITICAL',
    incomingMessage: {
      protocol: 'Technician PWA Socket -> FastAPI /api/v1/technicians/TECH-03/absence',
      endpoint: 'POST /api/v1/events',
      messageId: 'pwa-abs-20261128-0838',
      sender: 'Vikram Sharma (TECH-03)',
      channel: 'Technician PWA Check-in',
      timestamp: '08:38:04 IST',
      rawText: 'TECH-03 Vikram Sharma sick today, unavailable for JOB-005 Nexon EV.',
      rawJsonEnvelope: {
        message_id: 'pwa-abs-20261128-0838',
        source_channel: 'technician_pwa',
        sender: 'TECH-03',
        received_at_ist: '2026-11-28T08:38:04+05:30',
      },
      wordTokens: [
        {
          id: 's2-t1',
          phrase: 'TECH-03 Vikram Sharma',
          isEntity: true,
          tokenClass: 'TECHNICIAN_ID',
          extractedField: 'technician_id',
          extractedValue: 'TECH-03 (EV HV Lead L5)',
          sqlQuery: "SELECT id, full_name FROM technicians WHERE employee_code='TECH-03'",
          matchedRecord: 'technicians.id=tech_03 (Vikram Sharma · 0 collision)',
          consumedByAgent: 'CP-SAT Exclusion: x_{j,TECH-03,b} = 0',
        },
        {
          id: 's2-t2',
          phrase: 'sick today, unavailable',
          isEntity: true,
          tokenClass: 'ABSENCE_EVENT',
          extractedField: 'event_type',
          extractedValue: 'TECHNICIAN_ABSENCE',
          sqlQuery: 'CHECK shift_override_window = full_day (08:30–19:30)',
          matchedRecord: 'Full-shift unavailability verified',
          consumedByAgent: 'Impact Agent -> Orphaned Jobs Scan',
        },
        { id: 's2-t3', phrase: 'for', isEntity: false },
        {
          id: 's2-t4',
          phrase: 'JOB-005 Nexon EV',
          isEntity: true,
          tokenClass: 'JOB_SKILL_REQ',
          extractedField: 'job_code',
          extractedValue: 'JOB-005 (ev_hv_diagnostics >= L3)',
          sqlQuery: "SELECT tech_id, level FROM tech_skills WHERE skill='ev_hv_diagnostics' AND level>=3",
          matchedRecord: 'Only active backup: TECH-06 Karthik Reddy (L4)',
          consumedByAgent: 'Solver Agent -> Chain Handoff Scope',
        },
      ],
      validationChecks: [
        {
          label: 'Technician TECH-03 verified without name collision',
          sql: "SELECT count(*) = 1 FROM technicians WHERE employee_code='TECH-03'",
          status: 'PASS',
        },
        {
          label: 'Hard Skill Gate: ev_hv_diagnostics >= L3 required',
          sql: "SELECT technician_id FROM technician_skills WHERE skill_code='ev_hv_diagnostics' AND proficiency_level>=3",
          status: 'WARN',
        },
        {
          label: 'Backup Specialist TECH-06 Karthik (L4) identified',
          sql: 'Verified TECH-06 certified for EV HV & Drivetrain',
          status: 'PASS',
        },
      ],
    },
    bays: SHARED_BAYS,
    technicians: SHARED_TECHS,
    baselineSlots: [
      {
        id: 's2-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX',
        title: '20k Periodic Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma',
        startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Rohan Kulkarni', customerTier: 'Standard', committedEtaMin: 105, status: 'in_progress',
        changeType: 'UNCHANGED', explainReason: 'In progress on BAY-01.', skillCheck: 'general_service L4 >= L3', isPreserved: true,
      },
      {
        id: 's2-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max',
        title: 'HV Battery Thermal & Cell Scan', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma (ABSENT)',
        startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Siddharth Iyer', customerTier: 'Priority', committedEtaMin: 150, status: 'blocked',
        changeType: 'BLOCKED', explainReason: 'Assigned tech TECH-03 absent. Requires L3+ EV HV certification.', skillCheck: 'ev_hv_diag >= L3 UNASSIGNED', isImpacted: true,
      },
      {
        id: 's2-j8', jobCode: 'JOB-008', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700',
        title: 'Drivetrain Timing Belt Check', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-06', techName: 'Karthik Reddy',
        startMin: 90, endMin: 180, durationMin: 90, partCode: 'PRT-TIM-BELT', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Deepika Rao', customerTier: 'Fleet', committedEtaMin: 210, status: 'scheduled',
        changeType: 'UNCHANGED', explainReason: 'Karthik overlaps 10:00–10:30 if moved directly to EV JOB-005.', skillCheck: 'engine_mech L4 >= L3', isDownstream: true,
      },
      {
        id: 's2-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX',
        title: 'ADAS Front Radar Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon',
        startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Arjun Kapoor', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled',
        changeType: 'UNCHANGED', explainReason: 'Preserved untouched on BAY-05.', skillCheck: 'adas_ecu L5 >= L4', isPreserved: true,
      },
    ],
    overrunSlots: [
      {
        id: 's2-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX',
        title: '20k Periodic Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma',
        startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Rohan Kulkarni', customerTier: 'Standard', committedEtaMin: 105, status: 'completed',
        changeType: 'UNCHANGED', explainReason: 'Completed on time.', skillCheck: 'general_service L4 >= L3', isPreserved: true,
      },
      {
        id: 's2-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max',
        title: 'HV Battery Thermal Scan (+25m Cell Balance Overrun)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-06', techName: 'Karthik Reddy',
        startMin: 30, endMin: 145, durationMin: 115, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Siddharth Iyer', customerTier: 'Priority', committedEtaMin: 150, status: 'delayed',
        changeType: 'OVERRUN_SHIFTED', oldTimeRange: '09:00–10:30', deltaStartMin: 0,
        explainReason: 'Backup tech Karthik took +25m for deep thermal soak; still finishes 10:55 (within 11:00 SLA!). Logged for ML Retraining.', skillCheck: 'ev_hv_diag L4 >= L3', isImpacted: true,
      },
      {
        id: 's2-j8', jobCode: 'JOB-008', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700',
        title: 'Drivetrain Timing Belt (Suresh TECH-02)', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-02', techName: 'Suresh Gowda',
        startMin: 90, endMin: 180, durationMin: 90, partCode: 'PRT-TIM-BELT', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Deepika Rao', customerTier: 'Fleet', committedEtaMin: 210, status: 'in_progress',
        changeType: 'UNCHANGED', explainReason: 'Suresh executes on schedule on BAY-03.', skillCheck: 'engine_mech L5 >= L3', isPreserved: true,
      },
      {
        id: 's2-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX',
        title: 'ADAS Front Radar Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon',
        startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15,
        customerName: 'Arjun Kapoor', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled',
        changeType: 'UNCHANGED', explainReason: 'Preserved untouched.', skillCheck: 'adas_ecu L5 >= L4', isPreserved: true,
      },
    ],
    rippleNodes: [
      { id: 's2-rn1', depth: 0, label: 'Absent Lead: Vikram (TECH-03)', sublabel: 'L5 EV HV specialist out full shift', category: 'root', setType: 'direct', tokenName: 'TECH-03' },
      { id: 's2-rn2', depth: 1, label: 'Orphaned Slot: JOB-005', sublabel: 'Nexon EV HV Scan blocked at 09:00 on BAY-04', category: 'job', setType: 'direct', tokenName: 'JOB-005' },
      { id: 's2-rn3', depth: 2, label: 'Backup Conflict: Karthik (TECH-06)', sublabel: 'Only active L4 EV backup; booked on JOB-008 at 10:00', category: 'tech', setType: 'downstream', tokenName: 'TECH-06, JOB-008' },
      { id: 's2-rn4', depth: 3, label: 'Customer Promise: Siddharth Iyer', sublabel: 'Priority EV committed by 11:00 IST', category: 'customer', setType: 'downstream', tokenName: 'CUST-04 (Priority)' },
    ],
    solverData: {
      stage1: {
        rippleDepth: 3, totalNodesAffected: 4, directCount: 2, downstreamCount: 2,
        summary: 'Skill matrix forces a 2-hop technician handoff across EV (BAY-04) and Drivetrain (BAY-03).',
      },
      stage2: {
        initialScopeJobs: ['JOB-005'], initialFeasible: false,
        infeasibilityReason: 'Karthik (TECH-06) cannot simultaneously work BAY-04 (09:00–10:30) and BAY-03 (10:00–11:30).',
        expandedScopeJobs: ['JOB-005', 'JOB-008'], preservedJobs: ['JOB-001 (In-Progress)', 'JOB-006 (ADAS)'],
      },
      stage3: {
        cpsatConstraints: [
          { name: 'Absent Tech Exclusion', math: 'x_{j,TECH-03,b} = 0 ∀ j', status: 'SATISFIED ✓' },
          { name: 'EV Certification', math: 'Skill(TECH-06, ev_hv_diag) = L4 >= L3', status: 'SATISFIED ✓' },
          { name: 'Drivetrain Backup', math: 'Skill(TECH-02, engine_mech) = L5 >= L3', status: 'SATISFIED ✓' },
          { name: 'NoOverlap', math: 'TECH-06 & TECH-02 strictly disjoint', status: 'SATISFIED ✓' },
        ],
        candidates: [
          {
            id: 'A', name: 'Case A · Sequential Karthik (Wait 11:45)', badge: 'Breaches EV SLA', recommended: false,
            totalDelayMin: 165, churnScore: 245, stabilityScore: 79.0, peaceTimeMin: 15, graceTimeMin: 0,
            idleGapMin: 60, overtimeRiskPct: 24, mlCompositeScore: 31.8, constraintsSatisfied: '4/4 Hard OK',
            summary: 'Karthik finishes JOB-008 first then takes JOB-005 at 11:45 — misses Priority 11:00 SLA by 135m!',
            mlInputs: { skillFit: 0.92, idleGap: 60, overtimeRisk: 0.24, workloadImbalance: 0.34, weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 }, layer1PredictedMin: 95, layer1BaseMin: 90 },
            movedJobs: [{ jobCode: 'JOB-005', techChanged: 1, bayChanged: 0, deltaStartMin: 165, oldSlot: '09:00–10:30', newSlot: '11:45–13:15', oldTech: 'Vikram', newTech: 'Karthik', oldBay: 'BAY-04', newBay: 'BAY-04', reason: 'Pushed behind JOB-008' }],
            slots: [
              { id: 's2-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: '20k Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 105, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L4 >= L3', isPreserved: true },
              { id: 's2-j8', jobCode: 'JOB-008', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700', title: 'Timing Belt (Untouched)', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-06', techName: 'Karthik Reddy', startMin: 90, endMin: 180, durationMin: 90, partCode: 'PRT-TIM-BELT', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Deepika', customerTier: 'Fleet', committedEtaMin: 210, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Keeps Karthik on BAY-03.', skillCheck: 'L4 >= L3' },
              { id: 's2-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Scan (BREACHES 11:00 SLA)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-06', techName: 'Karthik Reddy', startMin: 195, endMin: 285, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'delayed', changeType: 'TECH_REASSIGNED', oldTimeRange: '09:00–10:30', deltaStartMin: 165, explainReason: 'Waits till 11:45 — Priority EV customer delayed +2h15m.', skillCheck: 'L4 >= L3', isImpacted: true },
              { id: 's2-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
            ],
          },
          {
            id: 'B', name: 'Case B · Dual-Tech Chain Handoff', badge: 'Zero-Delay Optimal', recommended: true,
            totalDelayMin: 0, churnScore: 160, stabilityScore: 92.4, peaceTimeMin: 15, graceTimeMin: 30,
            idleGapMin: 10, overtimeRiskPct: 5, mlCompositeScore: 80.5, constraintsSatisfied: '4/4 Hard OK',
            summary: 'Karthik (TECH-06) takes EV JOB-005 immediately at 09:00; Suresh (TECH-02) absorbs JOB-008 at 10:00. ZERO minutes of customer delay!',
            mlInputs: { skillFit: 0.92, idleGap: 10, overtimeRisk: 0.05, workloadImbalance: 0.13, weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 }, layer1PredictedMin: 90, layer1BaseMin: 90 },
            movedJobs: [
              { jobCode: 'JOB-005', techChanged: 1, bayChanged: 0, deltaStartMin: 0, oldSlot: '09:00–10:30', newSlot: '09:00–10:30', oldTech: 'Vikram', newTech: 'Karthik (TECH-06)', oldBay: 'BAY-04', newBay: 'BAY-04', reason: 'Zero time delay — certified EV backup assigned at exact 09:00 slot' },
              { jobCode: 'JOB-008', techChanged: 1, bayChanged: 0, deltaStartMin: 0, oldSlot: '10:00–11:30', newSlot: '10:00–11:30', oldTech: 'Karthik', newTech: 'Suresh (TECH-02)', oldBay: 'BAY-03', newBay: 'BAY-03', reason: 'Suresh L5 Engine absorbs BAY-03 at exact 10:00 slot' },
            ],
            slots: [
              { id: 's2-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: '20k Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 105, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L4 >= L3', isPreserved: true },
              { id: 's2-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Scan (Tech -> Karthik)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-06', techName: 'Karthik Reddy', startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'scheduled', changeType: 'TECH_REASSIGNED', oldTimeRange: '09:00–10:30 (Vikram)', deltaStartMin: 0, explainReason: 'Karthik L4 EV steps in at exact 09:00 slot -> 30m Grace Buffer before 11:00 SLA!', skillCheck: 'ev_hv_diag L4 >= L3', isImpacted: true },
              { id: 's2-j8', jobCode: 'JOB-008', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700', title: 'Timing Belt (Tech -> Suresh)', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-02', techName: 'Suresh Gowda', startMin: 90, endMin: 180, durationMin: 90, partCode: 'PRT-TIM-BELT', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Deepika', customerTier: 'Fleet', committedEtaMin: 210, status: 'scheduled', changeType: 'TECH_REASSIGNED', oldTimeRange: '10:00–11:30 (Karthik)', deltaStartMin: 0, explainReason: 'Suresh L5 Engine absorbs drivetrain job seamlessly at 10:00.', skillCheck: 'engine_mech L5 >= L3', isDownstream: true },
              { id: 's2-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
            ],
          },
          {
            id: 'C', name: 'Case C · Defer EV Slot to 13:30', badge: 'Customer Escalation', recommended: false,
            totalDelayMin: 270, churnScore: 350, stabilityScore: 81.0, peaceTimeMin: 20, graceTimeMin: 0,
            idleGapMin: 90, overtimeRiskPct: 14, mlCompositeScore: 24.5, constraintsSatisfied: '4/4 Hard OK',
            summary: 'Defers Priority EV customer to afternoon so Karthik stays free morning.',
            mlInputs: { skillFit: 0.92, idleGap: 80, overtimeRisk: 0.14, workloadImbalance: 0.22, weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 }, layer1PredictedMin: 90, layer1BaseMin: 90 },
            movedJobs: [{ jobCode: 'JOB-005', techChanged: 1, bayChanged: 0, deltaStartMin: 270, oldSlot: '09:00–10:30', newSlot: '13:30–15:00', oldTech: 'Vikram', newTech: 'Karthik', oldBay: 'BAY-04', newBay: 'BAY-04', reason: 'Pushed +270m to afternoon' }],
            slots: [
              { id: 's2-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: '20k Oil Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 75, durationMin: 75, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 105, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L4 >= L3', isPreserved: true },
              { id: 's2-j8', jobCode: 'JOB-008', vehicleReg: 'KA-03-HT-7740', vehicleModel: 'Mahindra XUV700', title: 'Timing Belt (Untouched)', bayId: 'BAY-03', bayLabel: 'BAY-03', techId: 'TECH-06', techName: 'Karthik Reddy', startMin: 90, endMin: 180, durationMin: 90, partCode: 'PRT-TIM-BELT', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Deepika', customerTier: 'Fleet', committedEtaMin: 210, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Untouched.', skillCheck: 'L4 >= L3' },
              { id: 's2-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Scan (Deferred 13:30)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-06', techName: 'Karthik Reddy', startMin: 300, endMin: 390, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'delayed', changeType: 'PUSHED_BACK', oldTimeRange: '09:00–10:30', deltaStartMin: 270, explainReason: 'Heavy SLA breach on Priority EV.', skillCheck: 'L4 >= L3', isImpacted: true },
              { id: 's2-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
            ],
          },
        ],
      },
      stage4: { defaultAlpha: 80, defaultBeta: 50, defaultGamma: 1 },
      stage5: {
        autonomyMode: 'LEVEL_1_ASSIST',
        thresholdRule: '2 Technician Reassignments (α=80) -> Manager Signoff Required',
        requiresManagerApproval: true,
        promises: [
          { jobCode: 'JOB-005', customerName: 'Siddharth Iyer', tier: 'Priority', committedEta: '11:00 IST', predictedBeforeRecovery: 'Stalled (No Tech)', predictedAfterRecovery: '10:30 IST (On-Time ✓)', graceBufferMin: 30, status: 'BREACH_PREVENTED' },
          { jobCode: 'JOB-008', customerName: 'Deepika Rao', tier: 'Fleet', committedEta: '12:00 IST', predictedBeforeRecovery: '12:00 IST', predictedAfterRecovery: '11:30 IST (Preserved ✓)', graceBufferMin: 30, status: 'ON_TIME' },
        ],
      },
    },
    mobileTech: {
      techId: 'TECH-06', techName: 'Karthik Reddy', employeeCode: 'TECH-06',
      pushTitle: 'EV Specialist Handoff · BAY-04',
      pushBody: 'Vikram absent. You are reassigned JOB-005 (Nexon EV) at 09:00 in BAY-04. Suresh took JOB-008.',
      assignedQueue: [
        { order: 1, jobCode: 'JOB-005', title: 'HV Battery Thermal & Cell Scan', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', bayLabel: 'BAY-04', plannedStartMin: 30, plannedEndMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', customerEta: '11:00 IST', isPrimaryDemoTask: true },
      ],
      activeJobCode: 'JOB-005', overrunAddedMin: 25,
      retrainSample: {
        featureVector: '[NexonEV_Max, SoH_94%, ambient_33C, backup_tech=TECH-06]',
        plannedMin: 90, actualMin: 115, deltaMin: 25,
        targetModel: 'Layer-1 EV HV Diagnostic Duration Predictor',
        confidenceDrift: 'Backup specialist thermal-soak variance (+25m)',
      },
    },
  },

  walkin_overrun: {
    id: 'walkin_overrun',
    shortTitle: 'Case 03 · Walk-In + Overrun',
    fullTitle: 'Urgent EV Walk-In + Active JOB-001 Overrun (+45m)',
    tagline: 'Critical HV safety walk-in arrives while BAY-01 is locked mid-overrun; packs cleanly with zero SLA breaches.',
    severity: 'CRITICAL',
    incomingMessage: {
      protocol: 'Reception WebSocket -> FastAPI /api/v1/events',
      endpoint: 'WS /ws/reception-desk',
      messageId: 'rec-walkin-20261128-0910',
      sender: 'Front Desk Reception',
      channel: 'Workshop Desk Terminal',
      timestamp: '09:10:00 IST',
      rawText: 'URGENT WALK-IN Tiago EV KA-01-EV-9001 HV fault; JOB-001 BAY-01 overrun +45 mins.',
      rawJsonEnvelope: { message_id: 'rec-walkin-20261128-0910', source_channel: 'reception_desk', sender: 'Desk-01', received_at_ist: '2026-11-28T09:10:00+05:30' },
      wordTokens: [
        { id: 'w1', phrase: 'URGENT WALK-IN', isEntity: true, tokenClass: 'PRIORITY_CRITICAL', extractedField: 'priority_weight', extractedValue: '50 (CRITICAL SAFETY)', sqlQuery: 'SET priority_weight=50, is_walk_in=TRUE', matchedRecord: 'Unassigned walk-in WALK-01 created', consumedByAgent: 'CP-SAT Objective Weight' },
        { id: 'w2', phrase: 'Tiago EV KA-01-EV-9001', isEntity: true, tokenClass: 'VEHICLE_EV', extractedField: 'bay_type_req', extractedValue: 'ev_diagnostics (BAY-04)', sqlQuery: "SELECT id FROM bays WHERE bay_type='ev_diagnostics'", matchedRecord: 'BAY-04 opens 10:30 (+15m buffer = 10:45)', consumedByAgent: 'Solver Agent -> Bay Match' },
        { id: 'w3', phrase: 'JOB-001 BAY-01', isEntity: true, tokenClass: 'IN_PROGRESS_LOCK', extractedField: 'frozen_job', extractedValue: 'JOB-001 (Started 08:30 Locked)', sqlQuery: "SELECT planned_start_at FROM assignments WHERE job_code='JOB-001'", matchedRecord: 'Start time frozen at 08:30 (cannot shift)', consumedByAgent: 'CP-SAT In-Progress Lock' },
        { id: 'w4', phrase: 'overrun +45 mins', isEntity: true, tokenClass: 'OVERRUN_DELTA', extractedField: 'duration_delta', extractedValue: '+45m (New end: 10:30)', sqlQuery: 'UPDATE active_duration = 75 + 45 = 120m', matchedRecord: 'Collides with JOB-009 (10:00–11:00)', consumedByAgent: 'Impact Agent -> Scope Expansion' },
      ],
      validationChecks: [
        { label: 'In-Progress Lock Verified on JOB-001 (start 08:30 frozen)', sql: "CHECK job.reported_state == 'in_progress' -> LOCK start", status: 'PASS' },
        { label: 'BAY-04 EV opening verified at 10:45 IST', sql: 'CHECK e_J5 (10:30) + 15m Peace Buffer = 10:45 IST', status: 'PASS' },
      ],
    },
    bays: SHARED_BAYS,
    technicians: SHARED_TECHS,
    baselineSlots: [
      { id: 's3-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: 'Periodic Service (+45m Overrun)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 120, durationMin: 120, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 135, status: 'in_progress', changeType: 'BLOCKED', explainReason: 'Active overrun extends BAY-01 end to 10:30, colliding with JOB-009!', skillCheck: 'L4 >= L3', isImpacted: true },
      { id: 's3-j9', jobCode: 'JOB-009', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV', title: 'Wheel Alignment (COLLIDES 10:00)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 90, endMin: 150, durationMin: 60, partCode: 'NONE', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Kavita', customerTier: 'Standard', committedEtaMin: 210, status: 'blocked', changeType: 'BLOCKED', explainReason: 'Scheduled 10:00–11:00; collides with JOB-001 overrun.', skillCheck: 'L4 >= L3', isDownstream: true },
      { id: 's3-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Thermal Check', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'In progress on BAY-04; frozen.', skillCheck: 'L5 >= L3', isPreserved: true },
      { id: 's3-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
    ],
    overrunSlots: [
      { id: 's3-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: 'Periodic Service', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 120, durationMin: 120, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 135, status: 'completed', changeType: 'UNCHANGED', explainReason: 'Completed at 10:30.', skillCheck: 'L4 >= L3', isPreserved: true },
      { id: 's3-j9', jobCode: 'JOB-009', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV', title: 'Wheel Alignment', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 135, endMin: 195, durationMin: 60, partCode: 'NONE', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Kavita', customerTier: 'Standard', committedEtaMin: 210, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Remains at 10:45–11:45 cleanly.', skillCheck: 'L4 >= L3', isPreserved: true },
      { id: 's3-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Check', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'completed', changeType: 'UNCHANGED', explainReason: 'Completed on time.', skillCheck: 'L5 >= L3', isPreserved: true },
      { id: 's3-walkin', jobCode: 'WALK-01', vehicleReg: 'KA-01-EV-9001', vehicleModel: 'Tata Tiago EV', title: 'WALK-IN HV Isolation (+30m Harness Overrun)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 135, endMin: 225, durationMin: 90, partCode: 'PRT-EV-RELAY', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Walk-in Priority', customerTier: 'Priority', committedEtaMin: 240, status: 'delayed', changeType: 'OVERRUN_SHIFTED', oldTimeRange: '10:45–11:45', deltaStartMin: 0, explainReason: 'Harness burn added +30m actual duration; logged for Layer-1 ML retraining.', skillCheck: 'ev_hv_diag L5 >= L4', isWalkIn: true, isImpacted: true },
      { id: 's3-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
    ],
    rippleNodes: [
      { id: 's3-rn1', depth: 0, label: 'Dual Event: WALK-01 + JOB-001 (+45m)', sublabel: 'Critical Tiago EV + Active BAY-01 overrun', category: 'root', setType: 'direct', tokenName: 'WALK-01, JOB-001' },
      { id: 's3-rn2', depth: 1, label: 'BAY-01 Overlap: JOB-009', sublabel: 'Cannot start at 10:00 while JOB-001 runs to 10:30', category: 'job', setType: 'direct', tokenName: 'JOB-009, BAY-01' },
      { id: 's3-rn3', depth: 2, label: 'EV Opening: BAY-04 & TECH-03', sublabel: 'Opens 10:30 + 15m Peace Buffer = 10:45 IST', category: 'bay', setType: 'downstream', tokenName: 'BAY-04, TECH-03' },
      { id: 's3-rn4', depth: 3, label: 'SLA Check: Kavita & Walk-in', sublabel: 'Both finish inside 12:00 IST committed target', category: 'customer', setType: 'downstream', tokenName: 'CUST-07, WALK-01' },
    ],
    solverData: {
      stage1: { rippleDepth: 3, totalNodesAffected: 4, directCount: 2, downstreamCount: 2, summary: 'Both in-progress jobs locked; Walk-in enters BAY-04 right behind Nexon EV.' },
      stage2: { initialScopeJobs: ['WALK-01', 'JOB-001'], initialFeasible: false, infeasibilityReason: 'JOB-001 overrun overlaps JOB-009 on BAY-01; scope expands to JOB-009.', expandedScopeJobs: ['WALK-01', 'JOB-001 (Frozen Start)', 'JOB-009'], preservedJobs: ['JOB-005 (In-Progress)', 'JOB-006 (ADAS)'] },
      stage3: {
        cpsatConstraints: [
          { name: 'In-Progress Lock', math: 's_J1 == 08:30, s_J5 == 09:00 (Frozen)', status: 'LOCKED ✓' },
          { name: 'Critical Weight', math: 'Priority(WALK-01) = 50', status: 'SATISFIED ✓' },
          { name: 'Peace Time Gap', math: 's_{WALK-01} >= 120 + 15m (10:45 IST)', status: 'SATISFIED ✓' },
          { name: 'Bay/Skill Match', math: 'BAY-04 + Vikram L5 EV', status: 'SATISFIED ✓' },
        ],
        candidates: [
          {
            id: 'A', name: 'Case A · Defer Walk-In to 14:00', badge: 'Safety Escalation', recommended: false,
            totalDelayMin: 240, churnScore: 45, stabilityScore: 95.0, peaceTimeMin: 20, graceTimeMin: 0,
            idleGapMin: 45, overtimeRiskPct: 26, mlCompositeScore: 48.2, constraintsSatisfied: '4/4 Hard OK',
            summary: 'Fails critical EV walk-in safety priority.',
            mlInputs: { skillFit: 0.99, idleGap: 45, overtimeRisk: 0.26, workloadImbalance: 0.22, weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 }, layer1PredictedMin: 60, layer1BaseMin: 60 },
            movedJobs: [{ jobCode: 'JOB-009', techChanged: 0, bayChanged: 0, deltaStartMin: 45, oldSlot: '10:00–11:00', newSlot: '10:45–11:45', oldTech: 'Amit', newTech: 'Amit', oldBay: 'BAY-01', newBay: 'BAY-01', reason: 'Pushed +45m' }],
            slots: [
              { id: 's3-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: 'Periodic Service (Frozen)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 120, durationMin: 120, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 135, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Locked.', skillCheck: 'L4 >= L3', isPreserved: true },
              { id: 's3-j9', jobCode: 'JOB-009', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV', title: 'Wheel Alignment (+45m)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 135, endMin: 195, durationMin: 60, partCode: 'NONE', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Kavita', customerTier: 'Standard', committedEtaMin: 210, status: 'scheduled', changeType: 'PUSHED_BACK', oldTimeRange: '10:00–11:00', deltaStartMin: 45, explainReason: 'Pushed +45m.', skillCheck: 'L4 >= L3' },
              { id: 's3-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Check', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L3', isPreserved: true },
              { id: 's3-walkin', jobCode: 'WALK-01', vehicleReg: 'KA-01-EV-9001', vehicleModel: 'Tata Tiago EV', title: 'WALK-IN (Delayed to 14:00)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 330, endMin: 390, durationMin: 60, partCode: 'PRT-EV-RELAY', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Walk-in Priority', customerTier: 'Priority', committedEtaMin: 210, status: 'delayed', changeType: 'WALK_IN_INSERTED', oldTimeRange: 'Unassigned', deltaStartMin: 240, explainReason: 'Leaves customer waiting 4 hours.', skillCheck: 'L5 >= L4', isWalkIn: true },
              { id: 's3-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
            ],
          },
          {
            id: 'B', name: 'Case B · Freeze Active + 10:45 Pack', badge: 'Recommended Optimal', recommended: true,
            totalDelayMin: 45, churnScore: 45, stabilityScore: 94.8, peaceTimeMin: 15, graceTimeMin: 15,
            idleGapMin: 15, overtimeRiskPct: 4, mlCompositeScore: 84.3, constraintsSatisfied: '4/4 Hard OK',
            summary: 'Freezes both active jobs mid-repair; slots WALK-01 right at 10:45 on BAY-04 and shifts JOB-009 by 45m inside SLA.',
            mlInputs: { skillFit: 0.99, idleGap: 15, overtimeRisk: 0.04, workloadImbalance: 0.1, weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 }, layer1PredictedMin: 60, layer1BaseMin: 60 },
            movedJobs: [
              { jobCode: 'JOB-009', techChanged: 0, bayChanged: 0, deltaStartMin: 45, oldSlot: '10:00–11:00', newSlot: '10:45–11:45', oldTech: 'Amit', newTech: 'Amit', oldBay: 'BAY-01', newBay: 'BAY-01', reason: 'Shifted +45m behind JOB-001 + 15m Peace Buffer; finishes 15m before 12:00 SLA' },
              { jobCode: 'WALK-01', techChanged: 0, bayChanged: 0, deltaStartMin: 0, oldSlot: 'Unassigned', newSlot: '10:45–11:45', oldTech: 'Walk-in', newTech: 'Vikram (TECH-03)', oldBay: 'Walk-in', newBay: 'BAY-04', reason: 'Assigned into immediate post-Nexon EV opening at 10:45 IST' },
            ],
            slots: [
              { id: 's3-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: 'Periodic Service (Frozen)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 120, durationMin: 120, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 135, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'In-Progress Lock: start 08:30 preserved.', skillCheck: 'L4 >= L3', isPreserved: true },
              { id: 's3-j9', jobCode: 'JOB-009', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV', title: 'Wheel Alignment (Pushed +45m)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 135, endMin: 195, durationMin: 60, partCode: 'NONE', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Kavita', customerTier: 'Standard', committedEtaMin: 210, status: 'scheduled', changeType: 'PUSHED_BACK', oldTimeRange: '10:00–11:00', deltaStartMin: 45, explainReason: 'Shifted +45m to 10:45–11:45 preserving 15m Peace Buffer & beating 12:00 SLA.', skillCheck: 'L4 >= L3', isDownstream: true },
              { id: 's3-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Check (Frozen)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L3', isPreserved: true },
              { id: 's3-walkin', jobCode: 'WALK-01', vehicleReg: 'KA-01-EV-9001', vehicleModel: 'Tata Tiago EV', title: 'CRITICAL: HV Fault Walk-In (10:45)', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 135, endMin: 195, durationMin: 60, partCode: 'PRT-EV-RELAY', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Walk-in Priority', customerTier: 'Priority', committedEtaMin: 210, status: 'walk_in', changeType: 'WALK_IN_INSERTED', oldTimeRange: 'New Walk-In', deltaStartMin: 0, explainReason: 'Slotted into BAY-04 at 10:45 right after 15m Peace Buffer.', skillCheck: 'ev_hv_diag L5 >= L4', isWalkIn: true, isImpacted: true },
              { id: 's3-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
            ],
          },
          {
            id: 'C', name: 'Case C · Reassign JOB-009 to Karthik', badge: 'Extra Tech Switch', recommended: false,
            totalDelayMin: 30, churnScore: 125, stabilityScore: 84.5, peaceTimeMin: 10, graceTimeMin: 15,
            idleGapMin: 20, overtimeRiskPct: 10, mlCompositeScore: 73.1, constraintsSatisfied: '4/4 Hard OK',
            summary: 'Moves JOB-009 to Karthik on BAY-02; adds unnecessary tech switch cost α=80.',
            mlInputs: { skillFit: 0.94, idleGap: 20, overtimeRisk: 0.1, workloadImbalance: 0.12, weights: { a1: 100, a2: 0.8, a3: 30, a4: 15 }, layer1PredictedMin: 60, layer1BaseMin: 60 },
            movedJobs: [
              { jobCode: 'JOB-009', techChanged: 1, bayChanged: 1, deltaStartMin: 30, oldSlot: '10:00–11:00', newSlot: '10:30–11:30', oldTech: 'Amit', newTech: 'Karthik', oldBay: 'BAY-01', newBay: 'BAY-02', reason: 'Cross-bay + tech switch (+130 churn)' },
              { jobCode: 'WALK-01', techChanged: 0, bayChanged: 0, deltaStartMin: 0, oldSlot: 'Unassigned', newSlot: '10:45–11:45', oldTech: 'Walk-in', newTech: 'Vikram', oldBay: 'Walk-in', newBay: 'BAY-04', reason: 'Slotted on BAY-04' },
            ],
            slots: [
              { id: 's3-j1', jobCode: 'JOB-001', vehicleReg: 'KA-05-NB-1192', vehicleModel: 'Hyundai Creta SX', title: 'Periodic Service (Frozen)', bayId: 'BAY-01', bayLabel: 'BAY-01', techId: 'TECH-05', techName: 'Amit Verma', startMin: 0, endMin: 120, durationMin: 120, partCode: 'PRT-OIL-5W30', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Rohan', customerTier: 'Standard', committedEtaMin: 135, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Frozen.', skillCheck: 'L4 >= L3', isPreserved: true },
              { id: 's3-j9', jobCode: 'JOB-009', vehicleReg: 'KA-51-AB-6104', vehicleModel: 'Honda City e:HEV', title: 'Alignment (Tech -> Karthik BAY-02)', bayId: 'BAY-02', bayLabel: 'BAY-02', techId: 'TECH-06', techName: 'Karthik Reddy', startMin: 120, endMin: 180, durationMin: 60, partCode: 'NONE', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Kavita', customerTier: 'Standard', committedEtaMin: 210, status: 'scheduled', changeType: 'TECH_REASSIGNED', oldTimeRange: '10:00–11:00', deltaStartMin: 30, explainReason: 'Cross-bay switch adds churn.', skillCheck: 'L4 >= L3' },
              { id: 's3-j5', jobCode: 'JOB-005', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', title: 'HV Battery Check', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 30, endMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Siddharth', customerTier: 'Priority', committedEtaMin: 150, status: 'in_progress', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L3', isPreserved: true },
              { id: 's3-walkin', jobCode: 'WALK-01', vehicleReg: 'KA-01-EV-9001', vehicleModel: 'Tata Tiago EV', title: 'CRITICAL: HV Fault Walk-In', bayId: 'BAY-04', bayLabel: 'BAY-04', techId: 'TECH-03', techName: 'Vikram Sharma', startMin: 135, endMin: 195, durationMin: 60, partCode: 'PRT-EV-RELAY', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Walk-in Priority', customerTier: 'Priority', committedEtaMin: 210, status: 'walk_in', changeType: 'WALK_IN_INSERTED', oldTimeRange: 'New Walk-In', deltaStartMin: 0, explainReason: 'Slotted at 10:45.', skillCheck: 'L5 >= L4', isWalkIn: true },
              { id: 's3-j6', jobCode: 'JOB-006', vehicleReg: 'KA-04-ZK-3319', vehicleModel: 'Kia Seltos GTX', title: 'ADAS Calibration', bayId: 'BAY-05', bayLabel: 'BAY-05', techId: 'TECH-04', techName: 'Priya Menon', startMin: 60, endMin: 165, durationMin: 105, partCode: 'PRT-CAM-SENS', partStatus: 'IN_STOCK', peaceBufferMin: 15, customerName: 'Arjun', customerTier: 'Standard', committedEtaMin: 195, status: 'scheduled', changeType: 'UNCHANGED', explainReason: 'Preserved.', skillCheck: 'L5 >= L4', isPreserved: true },
            ],
          },
        ],
      },
      stage4: { defaultAlpha: 80, defaultBeta: 50, defaultGamma: 1 },
      stage5: {
        autonomyMode: 'LEVEL_1_ASSIST',
        thresholdRule: 'Critical Safety Walk-In Addition -> Manager Signoff Required',
        requiresManagerApproval: true,
        promises: [
          { jobCode: 'WALK-01', customerName: 'Walk-in Priority', tier: 'Priority', committedEta: '12:00 IST', predictedBeforeRecovery: 'Unscheduled', predictedAfterRecovery: '11:45 IST (15m Grace ✓)', graceBufferMin: 15, status: 'ON_TIME' },
          { jobCode: 'JOB-009', customerName: 'Kavita Sharma', tier: 'Standard', committedEta: '12:00 IST', predictedBeforeRecovery: 'Collision (11:00)', predictedAfterRecovery: '11:45 IST (Within SLA ✓)', graceBufferMin: 15, status: 'WITHIN_GRACE' },
        ],
      },
    },
    mobileTech: {
      techId: 'TECH-03', techName: 'Vikram Sharma', employeeCode: 'TECH-03',
      pushTitle: 'Critical Walk-In Added · BAY-04',
      pushBody: 'Urgent WALK-01 Tiago EV HV Isolation Fault added at 10:45 right after Nexon EV + 15m Peace Buffer.',
      assignedQueue: [
        { order: 1, jobCode: 'JOB-005', title: 'HV Battery Thermal Check', vehicleReg: 'KA-01-EV-2026', vehicleModel: 'Tata Nexon EV Max', bayLabel: 'BAY-04', plannedStartMin: 30, plannedEndMin: 120, durationMin: 90, partCode: 'PRT-EV-COOL', partStatus: 'IN_STOCK', customerEta: '11:00 IST', isPrimaryDemoTask: false },
        { order: 2, jobCode: 'WALK-01', title: 'CRITICAL: HV Isolation Fault Walk-In', vehicleReg: 'KA-01-EV-9001', vehicleModel: 'Tata Tiago EV', bayLabel: 'BAY-04', plannedStartMin: 135, plannedEndMin: 195, durationMin: 60, partCode: 'PRT-EV-RELAY', partStatus: 'IN_STOCK', customerEta: '12:00 IST', isPrimaryDemoTask: true },
      ],
      activeJobCode: 'WALK-01', overrunAddedMin: 30,
      retrainSample: {
        featureVector: '[TiagoEV_2024, iso_fault_P0AA6, harness_burn=1, tech=TECH-03]',
        plannedMin: 60, actualMin: 90, deltaMin: 30,
        targetModel: 'Layer-1 Walk-In EV Fault Duration Estimator',
        confidenceDrift: 'HV isolation wiring replacement took +50% over initial scan estimate',
      },
    },
  },
};
