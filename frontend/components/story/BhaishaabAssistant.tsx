'use client';

import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Play,
  Square,
  Send,
  Minimize2,
  Maximize2,
  Move,
  Sparkles,
  Clock,
} from 'lucide-react';
import {
  CASE1_TOUR_SEQUENCE,
  parseBhaishaabVoiceInput,
  getQuickSceneBriefHinglish,
  type BhaishaabTourCommand,
  type BhaishaabPhase,
} from '@/lib/bhaishaabEngine';
import { type StoryScenarioId } from '@/lib/storyModeData';

interface BhaishaabAssistantProps {
  scenarioId: StoryScenarioId;
  onApplyCommand: (cmd: Partial<BhaishaabTourCommand>) => void;
}

interface TranscriptMessage {
  id: string;
  speaker: 'bhaishaab' | 'manager';
  text: string;
}

function splitIntoChunks(text: string): string[] {
  const raw = text.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [text];
  const merged: string[] = [];
  let buf = '';
  for (const s of raw) {
    const trimmed = s.trim();
    if (!trimmed) continue;
    if ((buf + ' ' + trimmed).length < 185) {
      buf = buf ? `${buf} ${trimmed}` : trimmed;
    } else {
      if (buf) merged.push(buf);
      buf = trimmed;
    }
  }
  if (buf) merged.push(buf);
  return merged;
}

function BhaishaabRobotSVG({
  isSpeaking,
  isListening,
}: {
  isSpeaking: boolean;
  isListening: boolean;
}) {
  return (
    <motion.div
      animate={{ y: [0, -5, 0] }}
      transition={{ duration: 2.8, repeat: Infinity, ease: 'easeInOut' }}
      className="relative select-none"
    >
      <svg
        width="64"
        height="68"
        viewBox="0 0 64 68"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="drop-shadow-lg"
      >
        <line x1="32" y1="12" x2="32" y2="4" stroke="#0A0A0A" strokeWidth="2.5" strokeLinecap="round" />
        <motion.circle
          cx="32"
          cy="4"
          r={isListening ? 4 : 3}
          fill={isListening ? '#991B1B' : isSpeaking ? '#065F46' : '#0A0A0A'}
          animate={isListening || isSpeaking ? { scale: [1, 1.35, 1] } : {}}
          transition={{ duration: 0.7, repeat: Infinity }}
        />

        <rect x="10" y="12" width="44" height="32" rx="10" fill="#0A0A0A" stroke="#FFFFFF" strokeWidth="2" />
        <rect x="6" y="22" width="4" height="10" rx="2" fill="#262626" stroke="#FFFFFF" strokeWidth="1" />
        <rect x="54" y="22" width="4" height="10" rx="2" fill="#262626" stroke="#FFFFFF" strokeWidth="1" />
        <rect x="15" y="17" width="34" height="14" rx="5" fill="#F4F4F0" />

        <motion.rect
          x="21"
          y="21"
          width="6"
          height="6"
          rx="2"
          fill="#0A0A0A"
          animate={{ scaleY: [1, 1, 0.15, 1] }}
          transition={{ duration: 3.4, repeat: Infinity, times: [0, 0.9, 0.95, 1] }}
        />
        <motion.rect
          x="37"
          y="21"
          width="6"
          height="6"
          rx="2"
          fill="#0A0A0A"
          animate={{ scaleY: [1, 1, 0.15, 1] }}
          transition={{ duration: 3.4, repeat: Infinity, times: [0, 0.9, 0.95, 1] }}
        />

        {isSpeaking ? (
          <g>
            <motion.rect x="21" y="35" width="3" height="5" rx="1" fill="#FFFFFF" animate={{ height: [2, 6, 3, 5] }} transition={{ duration: 0.35, repeat: Infinity }} />
            <motion.rect x="26.5" y="34" width="3" height="7" rx="1" fill="#FFFFFF" animate={{ height: [6, 2, 7, 3] }} transition={{ duration: 0.3, repeat: Infinity }} />
            <motion.rect x="32" y="35" width="3" height="5" rx="1" fill="#FFFFFF" animate={{ height: [3, 7, 2, 6] }} transition={{ duration: 0.32, repeat: Infinity }} />
            <motion.rect x="37.5" y="34" width="3" height="6" rx="1" fill="#FFFFFF" animate={{ height: [5, 2, 6, 4] }} transition={{ duration: 0.38, repeat: Infinity }} />
          </g>
        ) : (
          <rect x="23" y="36" width="18" height="2.5" rx="1.25" fill="#A3A3A3" />
        )}

        <path d="M16 46 C16 44 48 44 48 46 L52 62 C52 64 12 64 12 62 Z" fill="#FFFFFF" stroke="#0A0A0A" strokeWidth="2" />
        <text x="32" y="58" textAnchor="middle" fill="#0A0A0A" fontSize="7" fontWeight="bold" fontFamily="monospace">
          BHAI
        </text>
      </svg>
    </motion.div>
  );
}

export function BhaishaabAssistant({
  scenarioId,
  onApplyCommand,
}: BhaishaabAssistantProps) {
  const [isOpen, setIsOpen] = useState(true);
  const [phase, setPhase] = useState<BhaishaabPhase>('idle');
  const [tourRunning, setTourRunning] = useState(false);
  const [beatNumber, setBeatNumber] = useState(0);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [isListening, setIsListening] = useState(false);
  const [interimStt, setInterimStt] = useState('');
  const [textQuery, setTextQuery] = useState('');
  const [activeChunks, setActiveChunks] = useState<string[]>([]);
  const [activeChunkIdx, setActiveChunkIdx] = useState<number>(-1);
  const [activeFormulaTag, setActiveFormulaTag] = useState<string | undefined>(undefined);
  const [sttError, setSttError] = useState<string | null>(null);

  const [history, setHistory] = useState<TranscriptMessage[]>([
    {
      id: 'welcome',
      speaker: 'bhaishaab',
      text: 'Namaste Judges! Main Bhaishaab hoon (Team DIVA: Kritika & Anushka). "Play 2-Min Judge Pitch" dabaiye — main ek hi go mein poora timetable, WhatsApp extraction, Ripple Tree, OR-Tools + ML math, Tech App aur Business Impact samjhaunga!',
    },
  ]);

  const cancelSpeechRef = useRef(false);
  const recognitionRef = useRef<any>(null);
  const tourQueueRef = useRef<BhaishaabTourCommand[]>([]);
  const mutedTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const transcriptEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [history, activeChunkIdx]);

  // Elapsed pitch clock while running
  useEffect(() => {
    if (!tourRunning) return;
    const id = setInterval(() => setElapsedSec((s) => s + 1), 1000);
    return () => clearInterval(id);
  }, [tourRunning]);

  const stopSpeech = useCallback(() => {
    cancelSpeechRef.current = true;
    if (mutedTimerRef.current) {
      clearTimeout(mutedTimerRef.current);
      mutedTimerRef.current = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
    setActiveChunkIdx(-1);
  }, []);

  useEffect(() => {
    return () => {
      stopSpeech();
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {}
      }
    };
  }, [stopSpeech]);

  const speakChunksSequentially = useCallback(
    (chunks: string[], idx: number, onComplete: () => void) => {
      if (cancelSpeechRef.current || idx >= chunks.length) {
        setIsSpeaking(false);
        setActiveChunkIdx(-1);
        if (!cancelSpeechRef.current) onComplete();
        return;
      }

      setIsSpeaking(true);
      setActiveChunkIdx(idx);

      const hasTts = typeof window !== 'undefined' && 'speechSynthesis' in window;

      if (isMuted || !hasTts) {
        const ms = Math.max(1200, Math.min(3400, chunks[idx].length * 36));
        mutedTimerRef.current = setTimeout(() => {
          speakChunksSequentially(chunks, idx + 1, onComplete);
        }, ms);
        return;
      }

      const utter = new SpeechSynthesisUtterance(chunks[idx]);
      const voices = window.speechSynthesis.getVoices();
      const hindiOrIndian =
        voices.find((v) => v.lang.toLowerCase() === 'hi-in') ||
        voices.find((v) => v.lang.toLowerCase() === 'en-in') ||
        voices.find((v) => v.lang.toLowerCase().startsWith('hi'));

      if (hindiOrIndian) {
        utter.voice = hindiOrIndian;
        utter.lang = hindiOrIndian.lang;
      } else {
        utter.lang = 'hi-IN';
      }
      utter.rate = 1.12; // Brisk, crisp <2 minute pitch cadence
      utter.pitch = 1.0;

      utter.onend = () => {
        if (!cancelSpeechRef.current) {
          speakChunksSequentially(chunks, idx + 1, onComplete);
        }
      };

      utter.onerror = () => {
        if (!cancelSpeechRef.current) {
          speakChunksSequentially(chunks, idx + 1, onComplete);
        }
      };

      window.speechSynthesis.speak(utter);
    },
    [isMuted]
  );

  const runCommand = useCallback(
    (cmd: BhaishaabTourCommand, onFinished?: () => void) => {
      stopSpeech();
      cancelSpeechRef.current = false;

      setPhase(cmd.phase);
      setActiveFormulaTag(cmd.keyFormulaTag);
      onApplyCommand(cmd);

      const chunks = splitIntoChunks(cmd.hinglishSpeech);
      setActiveChunks(chunks);

      setHistory((prev) => [
        ...prev.slice(-10),
        {
          id: `b-${Date.now()}`,
          speaker: 'bhaishaab',
          text: cmd.hinglishSpeech,
        },
      ]);

      setTimeout(() => {
        if (!cancelSpeechRef.current) {
          speakChunksSequentially(chunks, 0, () => {
            if (onFinished) onFinished();
          });
        }
      }, 70);
    },
    [onApplyCommand, speakChunksSequentially, stopSpeech]
  );

  const playQueue = useCallback(
    (queue: BhaishaabTourCommand[], stepCounter = 1) => {
      if (queue.length === 0) {
        setTourRunning(false);
        return;
      }
      const [head, ...tail] = queue;
      tourQueueRef.current = tail;
      setTourRunning(true);
      setBeatNumber(stepCounter);

      runCommand(head, () => {
        if (tourQueueRef.current.length > 0) {
          playQueue(tourQueueRef.current, stepCounter + 1);
        } else {
          setTourRunning(false);
        }
      });
    },
    [runCommand]
  );

  const handleStartFullPitch = () => {
    setElapsedSec(0);
    if (scenarioId !== 'part_delay') {
      runCommand({
        phase: 'timetable_walkthrough',
        targetStepIndex: 0,
        hinglishSpeech: getQuickSceneBriefHinglish(scenarioId),
        keyFormulaTag: 'Scenario Overview',
      });
      return;
    }
    playQueue(CASE1_TOUR_SEQUENCE, 1);
  };

  const handleUserUtterance = useCallback(
    (rawText: string) => {
      const cleaned = rawText.trim();
      if (!cleaned) return;

      setHistory((prev) => [
        ...prev.slice(-10),
        { id: `u-${Date.now()}`, speaker: 'manager', text: cleaned },
      ]);

      const res = parseBhaishaabVoiceInput(cleaned);

      if (res.intent === 'PAUSE_SPEECH') {
        stopSpeech();
        setTourRunning(false);
        return;
      }

      if (res.intent === 'START_TOUR') {
        handleStartFullPitch();
        return;
      }

      if (res.tourOverride) {
        setTourRunning(false);
        runCommand({
          phase: res.tourOverride.phase || 'solver_comparison',
          targetStepIndex: res.tourOverride.targetStepIndex ?? 6,
          hinglishSpeech: res.replyHinglish,
          ...res.tourOverride,
        });
        return;
      }

      runCommand({
        phase,
        targetStepIndex: 0,
        hinglishSpeech: res.replyHinglish,
      });
    },
    [phase, runCommand, stopSpeech] // eslint-disable-line
  );

  const toggleListening = () => {
    setSttError(null);
    if (isListening) {
      try {
        recognitionRef.current?.stop();
      } catch {}
      setIsListening(false);
      return;
    }

    const SpeechRec =
      typeof window !== 'undefined'
        ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
        : null;

    if (!SpeechRec) {
      setSttError('Mic STT unavailable — use Play 2-Min Pitch or quick chips.');
      return;
    }

    stopSpeech();
    setTourRunning(false);

    const recognition = new SpeechRec();
    recognition.lang = 'hi-IN';
    recognition.interimResults = true;
    recognition.continuous = false;
    recognitionRef.current = recognition;

    recognition.onstart = () => {
      setIsListening(true);
      setInterimStt('');
    };

    recognition.onresult = (event: any) => {
      let interim = '';
      let finalStr = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const tr = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalStr += tr;
        } else {
          interim += tr;
        }
      }
      setInterimStt(interim || finalStr);
      if (finalStr) {
        setIsListening(false);
        setInterimStt('');
        handleUserUtterance(finalStr);
      }
    };

    recognition.onerror = (ev: any) => {
      setIsListening(false);
      setSttError(`Mic notice: ${ev.error}`);
    };

    recognition.onend = () => setIsListening(false);

    try {
      recognition.start();
    } catch {
      setSttError('Could not start microphone.');
    }
  };

  const handleSubmitText = (e: React.FormEvent) => {
    e.preventDefault();
    if (!textQuery.trim()) return;
    handleUserUtterance(textQuery);
    setTextQuery('');
  };

  const dockLeft =
    phase === 'approval_and_audit' || phase === 'business_impact_closing';

  const formatTimer = (sec: number) =>
    `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;

  return (
    <motion.div
      drag
      dragMomentum={false}
      animate={{
        left: dockLeft ? 20 : 'auto',
        right: dockLeft ? 'auto' : 20,
      }}
      transition={{ type: 'spring', stiffness: 160, damping: 24 }}
      style={{ position: 'fixed', bottom: 20, zIndex: 60 }}
      className="max-w-[420px] w-[calc(100vw-40px)] pointer-events-auto"
    >
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ opacity: 0, y: 14, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 14, scale: 0.96 }}
            className="glass-panel rounded-2xl border border-neutral-900/25 shadow-2xl overflow-hidden mb-3"
          >
            {/* Header Bar */}
            <div className="bg-neutral-950 text-white px-4 py-2.5 flex items-center justify-between gap-2 cursor-grab active:cursor-grabbing">
              <div className="flex items-center gap-2">
                <Move className="w-3.5 h-3.5 text-neutral-400" />
                <span className="font-mono text-xs font-bold tracking-wide">
                  BHAISHAAB · TEAM DIVA BOT
                </span>
                {isSpeaking && (
                  <span className="px-1.5 py-0.5 rounded bg-white text-neutral-950 text-[9px] font-mono font-black animate-pulse">
                    LIVE
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                {tourRunning && (
                  <span className="inline-flex items-center gap-1 text-[10px] font-mono text-emerald-400 font-bold">
                    <Clock className="w-3 h-3" />
                    {formatTimer(elapsedSec)} / 02:00
                  </span>
                )}
                <button onClick={() => setIsMuted((m) => !m)} title="Mute/Unmute" className="p-1 rounded hover:bg-white/15">
                  {isMuted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
                </button>
                <button
                  onClick={() => {
                    stopSpeech();
                    setTourRunning(false);
                  }}
                  title="Stop"
                  className="p-1 rounded hover:bg-white/15"
                >
                  <Square className="w-3 h-3 fill-current" />
                </button>
                <button onClick={() => setIsOpen(false)} title="Minimize" className="p-1 rounded hover:bg-white/15">
                  <Minimize2 className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            {activeFormulaTag && (
              <div className="px-3.5 py-1.5 bg-neutral-100 border-b border-neutral-900/10 text-[10px] font-mono font-bold text-neutral-900 flex items-center justify-between">
                <span className="truncate">{activeFormulaTag}</span>
                {tourRunning && <span className="shrink-0 ml-2 text-neutral-600">Beat {beatNumber}/6</span>}
              </div>
            )}

            {/* Live Transcript */}
            <div className="p-3.5 space-y-2 max-h-[220px] overflow-y-auto bg-white/85">
              {history.map((msg, idx) => {
                const isLatest = msg.speaker === 'bhaishaab' && idx === history.length - 1;
                return (
                  <div
                    key={msg.id}
                    className={`p-2.5 rounded-xl text-xs leading-relaxed ${
                      msg.speaker === 'manager'
                        ? 'ml-8 bg-neutral-950 text-white font-mono'
                        : 'mr-1 bg-white border border-neutral-900/15 text-neutral-900 shadow-sm'
                    }`}
                  >
                    <div className="text-[10px] font-mono uppercase opacity-60 mb-1">
                      {msg.speaker === 'manager' ? 'Judge / Manager' : 'Bhaishaab Transcript'}
                    </div>
                    {isLatest && activeChunks.length > 0 && activeChunkIdx >= 0 ? (
                      <p className="space-x-1">
                        {activeChunks.map((ch, cIdx) => (
                          <span
                            key={cIdx}
                            className={
                              cIdx === activeChunkIdx
                                ? 'bg-neutral-950 text-white px-1 py-0.5 rounded font-semibold'
                                : cIdx < activeChunkIdx
                                ? 'text-neutral-500'
                                : 'text-neutral-800'
                            }
                          >
                            {ch}{' '}
                          </span>
                        ))}
                      </p>
                    ) : (
                      <p>{msg.text}</p>
                    )}
                  </div>
                );
              })}

              {interimStt && (
                <div className="ml-8 p-2 rounded-lg border border-rose-800/30 bg-rose-50 text-xs font-mono text-rose-950">
                  Sun raha hoon: &ldquo;{interimStt}&rdquo;
                </div>
              )}

              {sttError && (
                <div className="text-[10px] font-mono text-amber-900 bg-amber-50 px-2.5 py-1 rounded border border-amber-800/20">
                  {sttError}
                </div>
              )}
              <div ref={transcriptEndRef} />
            </div>

            {/* Pitch Launcher & Hindi Mic Controls */}
            <div className="px-3.5 py-2.5 border-t border-neutral-900/10 bg-neutral-50/90 space-y-2">
              <div className="flex flex-wrap gap-1.5">
                <button
                  onClick={handleStartFullPitch}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-neutral-950 hover:bg-neutral-800 text-white text-[11px] font-mono font-bold cursor-pointer shadow-sm"
                >
                  <Play className="w-3 h-3 fill-current" />
                  <span>Play 2-Min Judge Pitch (One Go)</span>
                </button>
                <button
                  onClick={() => handleUserUtterance('Timetable')}
                  className="px-2 py-1 rounded-md border border-neutral-900/20 bg-white hover:bg-neutral-950 hover:text-white text-[11px] font-mono cursor-pointer"
                >
                  Timetable
                </button>
                <button
                  onClick={() => handleUserUtterance('ML formula')}
                  className="px-2 py-1 rounded-md border border-neutral-900/20 bg-white hover:bg-neutral-950 hover:text-white text-[11px] font-mono cursor-pointer"
                >
                  ML &amp; Churn
                </button>
                <button
                  onClick={() => handleUserUtterance('Business impact')}
                  className="px-2 py-1 rounded-md border border-neutral-900/20 bg-white hover:bg-neutral-950 hover:text-white text-[11px] font-mono cursor-pointer"
                >
                  Impact &amp; Team
                </button>
              </div>

              <form onSubmit={handleSubmitText} className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={toggleListening}
                  title="Ask Bhaishaab in Hindi/Hinglish (hi-IN)"
                  className={`p-2 rounded-lg border text-xs font-mono font-bold transition-all cursor-pointer shrink-0 ${
                    isListening
                      ? 'bg-rose-800 border-rose-800 text-white animate-pulse'
                      : 'bg-neutral-950 border-neutral-950 text-white hover:bg-neutral-800'
                  }`}
                >
                  {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                </button>

                <input
                  type="text"
                  value={textQuery}
                  onChange={(e) => setTextQuery(e.target.value)}
                  placeholder='Ask in Hindi/Hinglish (e.g. "ML score?", "Impact")'
                  className="flex-1 bg-white border border-neutral-900/20 rounded-lg px-2.5 py-1.5 text-xs font-mono text-neutral-950 placeholder-neutral-400 focus:outline-none focus:border-neutral-950"
                />

                <button
                  type="submit"
                  className="p-2 rounded-lg border border-neutral-900/20 bg-white hover:bg-neutral-950 hover:text-white text-neutral-900 transition-colors cursor-pointer shrink-0"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Floating Robot Dock */}
      <div className={`flex items-end gap-3 ${dockLeft ? 'justify-start' : 'justify-end'}`}>
        {!isOpen && (
          <div
            onClick={() => setIsOpen(true)}
            className="glass-panel rounded-xl px-3 py-2 border border-neutral-900/25 shadow-xl cursor-pointer max-w-[270px] flex items-center gap-2"
          >
            <Sparkles className="w-3.5 h-3.5 text-neutral-900 shrink-0" />
            <span className="text-[11px] font-mono text-neutral-900 truncate">
              {activeChunkIdx >= 0 && activeChunks[activeChunkIdx]
                ? activeChunks[activeChunkIdx]
                : 'Bhaishaab · Click to play 2-min pitch'}
            </span>
            <Maximize2 className="w-3 h-3 text-neutral-600 shrink-0" />
          </div>
        )}

        <button
          type="button"
          onClick={() => setIsOpen((o) => !o)}
          title="Bhaishaab Voice Assistant (Drag anywhere on screen)"
          className="cursor-pointer focus:outline-none group relative"
        >
          <BhaishaabRobotSVG isSpeaking={isSpeaking} isListening={isListening} />
          <span className="absolute -top-2 -right-2 px-1.5 py-0.5 rounded-full bg-neutral-950 text-white text-[9px] font-mono font-bold border border-white shadow">
            {isSpeaking ? 'ON AIR' : 'PITCH'}
          </span>
        </button>
      </div>
    </motion.div>
  );
}
