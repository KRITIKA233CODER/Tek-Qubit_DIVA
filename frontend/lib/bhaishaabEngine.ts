// Bhaishaab — Concise (<2 min) Single-Flow Hinglish Judge Pitch & Voice Assistant Engine
// Zero external LLM or API keys required.

import { type StoryScenarioId } from './storyModeData';

export type BhaishaabPhase =
  | 'idle'
  | 'timetable_walkthrough'
  | 'whatsapp_alert'
  | 'ripple_tree'
  | 'solver_comparison'
  | 'approval_and_audit'
  | 'business_impact_closing';

export interface BhaishaabTourCommand {
  phase: BhaishaabPhase;
  targetStepIndex: number;
  targetSolverStage?: 1 | 2 | 3 | 4 | 5;
  targetCandidateId?: 'A' | 'B' | 'C';
  triggerPlanApproval?: boolean;
  triggerOverrun?: boolean;
  triggerRetrainApprove?: boolean;
  showBusinessImpactSlide?: boolean;
  hinglishSpeech: string;
  keyFormulaTag?: string;
}

export interface BhaishaabIntentResult {
  intent:
    | 'START_TOUR'
    | 'PAUSE_SPEECH'
    | 'EXPLAIN_TIMETABLE'
    | 'EXPLAIN_RIPPLE'
    | 'EXPLAIN_ML'
    | 'EXPLAIN_IMPACT'
    | 'UNKNOWN';
  replyHinglish: string;
  tourOverride?: Partial<BhaishaabTourCommand>;
}

/**
 * Complete 6-beat continuous Hinglish pitch (~275 words, ~1 min 50 sec at 1.12x speed).
 * Runs end-to-end automatically in ONE GO for hackathon judges!
 */
export const CASE1_TOUR_SEQUENCE: BhaishaabTourCommand[] = [
  {
    phase: 'timetable_walkthrough',
    targetStepIndex: 0,
    keyFormulaTag: 'Baseline v1 · Specialist Bays + 15m Peace Buffers',
    hinglishSpeech:
      'Namaste Judges! Main Bhaishaab hoon. Aaj subah 8:30 ka smart Baseline Timetable dekhiye: Bay 1 express lane par Rohan Kulkarni ki Hyundai Creta In-Progress hai. Bay 2 mechanical lane par Ananya Deshmukh ki Maruti Baleno brake pads ke liye, Deepika Rao ki Mahindra XUV700 suspension, aur Kavita Sharma ki Honda City booked hai. Bay 3 par Meenakshi ji ki Innova, Bay 4 EV high-voltage bay par Siddharth Iyer ki Nexon EV, aur Bay 5 ADAS bay par Arjun Kapoor ki Seltos lagi hai. Har gaadi apni certified bay mein hai aur beech mein 15 minute ka Peace Buffer is timetable ko 100 percent efficient banata hai.',
  },
  {
    phase: 'whatsapp_alert',
    targetStepIndex: 1,
    keyFormulaTag: 'WhatsApp Extraction + SQL Verification -> Problem Detected',
    hinglishSpeech:
      'Tabhi WhatsApp par Bosch supplier ka urgent message aata hai: Baleno ke brake pads PRT-BRK-PAD 90 minute late, 12:45 par aayenge! Hamara Event Agent har shabd extract karke PostgreSQL se verify karta hai. Isse schedule break hota hai: Bay 2 subah 90 minute khaali ho jaata hai, aur Baleno ko 12:45 par shift karne se 12:30 wali Honda City se direct collision aur Kavita ji ka SLA breach hota hai.',
  },
  {
    phase: 'ripple_tree',
    targetStepIndex: 4,
    keyFormulaTag: 'Ripple R(v_e) = R_direct ∪ R_downstream (Bay 2 Isolated)',
    hinglishSpeech:
      'Ab NetworkX Ripple Graph formula R equals R_direct union R_downstream sirf 3 direct aur 2 downstream nodes ko isolate karta hai. Baaki Bays 1, 3, 4 aur 5 completely preserved rehte hain — Replan what must change, preserve what must not!',
  },
  {
    phase: 'solver_comparison',
    targetStepIndex: 6,
    targetSolverStage: 3,
    targetCandidateId: 'B',
    keyFormulaTag: 'CP-SAT + ML: Optimal Case 2 = 79.8 | Churn S = 450 | Stability 91.2%',
    hinglishSpeech:
      'Ab hamara 5-Stage Solver Google OR-Tools CP-SAT ke saath Custom 2-Layer ML chalata hai: Score equals a1 SkillFit minus a2 IdleGap minus a3 Overtime minus a4 Imbalance. Direct output dekhiye: Naive Case 1 mein 90 minute waste hokar score sirf 10.4 aata hai, Bay-Spill Case 3 mein churn 685 hota hai. Lekin Optimal Case 2 XUV700 ko subah 9:00 aur Honda City ko 10:30 par kheench kar ML Score 79.8 deta hai — zero bay switch, zero tech switch, Stage 4 Churn S sirf 450, aur Stability Score 91.2 percent! Kavita ji ki gaadi dhai ghante pehle ready!',
  },
  {
    phase: 'approval_and_audit',
    targetStepIndex: 11,
    targetCandidateId: 'B',
    triggerPlanApproval: true,
    triggerOverrun: true,
    triggerRetrainApprove: true,
    keyFormulaTag: 'Schedule v2 Confirmed -> Time Audit + Overrun Recalc + ML Retrain',
    hinglishSpeech:
      'Manager confirm karte hi Schedule v2 Rajesh Nair ke app mein assign ho jaata hai, jahan Start Job button exact time variance audit karta hai. Agar +35 minute overrun aaye, toh Schedule v3 downstream slot auto-adjust karta hai aur variance data seedha ML Retrain Queue ko upgrade karta hai.',
  },
  {
    phase: 'business_impact_closing',
    targetStepIndex: 11,
    targetCandidateId: 'B',
    triggerPlanApproval: true,
    triggerOverrun: true,
    triggerRetrainApprove: true,
    showBusinessImpactSlide: true,
    keyFormulaTag: 'Business Impact · Feasibility · Team DIVA (Kritika & Anushka)',
    hinglishSpeech:
      'Business impact aur feasibility: GARAGEOS workshops ka bay idle time 35 percent ghatata hai, priority SLA penalties bachata hai, aur 25 minute ki manual firefighting ko 5 second mein solve karta hai — bina kisi extra hardware ke, existing WhatsApp aur browser par 100 percent deployable! Thank you Judges! We are Team DIVA — team members Kritika and Anushka!',
  },
];

/**
 * Concise voice Q&A intent matcher if a judge asks a quick follow-up question in Hindi/English.
 */
export function parseBhaishaabVoiceInput(rawTranscript: string): BhaishaabIntentResult {
  const t = rawTranscript.toLowerCase().trim();

  if (/(stop|ruko|pause|band|chup|रुको|बंद)/.test(t)) {
    return {
      intent: 'PAUSE_SPEECH',
      replyHinglish: 'Theek hai, main ruk gaya hoon.',
    };
  }

  if (/(start|shuru|begin|pitch|demo|full|शुरू|पूरा)/.test(t)) {
    return {
      intent: 'START_TOUR',
      replyHinglish: CASE1_TOUR_SEQUENCE[0].hinglishSpeech,
      tourOverride: CASE1_TOUR_SEQUENCE[0],
    };
  }

  if (/(timetable|bay|slot|टाइमटेबल)/.test(t)) {
    return {
      intent: 'EXPLAIN_TIMETABLE',
      replyHinglish: CASE1_TOUR_SEQUENCE[0].hinglishSpeech,
      tourOverride: CASE1_TOUR_SEQUENCE[0],
    };
  }

  if (/(ripple|graph|networkx|रिपल)/.test(t)) {
    return {
      intent: 'EXPLAIN_RIPPLE',
      replyHinglish: CASE1_TOUR_SEQUENCE[2].hinglishSpeech,
      tourOverride: CASE1_TOUR_SEQUENCE[2],
    };
  }

  if (/(ml|formula|solver|score|churn|case|unique|मॉडल|फार्मूला)/.test(t)) {
    return {
      intent: 'EXPLAIN_ML',
      replyHinglish: CASE1_TOUR_SEQUENCE[3].hinglishSpeech,
      tourOverride: CASE1_TOUR_SEQUENCE[3],
    };
  }

  if (/(business|impact|feasible|roi|team|diva|इम्पैक्ट|टीम)/.test(t)) {
    return {
      intent: 'EXPLAIN_IMPACT',
      replyHinglish: CASE1_TOUR_SEQUENCE[5].hinglishSpeech,
      tourOverride: CASE1_TOUR_SEQUENCE[5],
    };
  }

  return {
    intent: 'UNKNOWN',
    replyHinglish:
      'Main Team DIVA ka Bhaishaab bot hoon! "Play Full Pitch" dabaiye 2-minute complete walkthrough sunne ke liye.',
  };
}

export function getQuickSceneBriefHinglish(scenarioId: StoryScenarioId): string {
  if (scenarioId === 'part_delay') {
    return CASE1_TOUR_SEQUENCE[0].hinglishSpeech;
  }
  if (scenarioId === 'tech_absent') {
    return 'Case 02 mein Vikram Sharma absent hain, toh solver backup specialist Karthik ko Bay 4 Nexon EV deta hai aur Suresh ko Bay 3 deta hai — zero delay!';
  }
  return 'Case 03 mein Urgent Tiago EV walk-in aata hai while JOB-001 runs +45m late. Active jobs freeze rehkar walk-in Bay 4 par 10:45 mein pack hota hai!';
}
