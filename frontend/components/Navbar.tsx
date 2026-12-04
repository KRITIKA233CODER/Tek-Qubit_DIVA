'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  CalendarClock,
  Zap,
  Users,
  Wrench,
  Boxes,
  FileCheck2,
  CalendarDays,
  AlertCircle,
  Bell,
  User,
  LogOut,
  Radio,
  CarFront,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '@/lib/auth';
import { useRealtime } from '@/lib/realtime';

export function Navbar() {
  const { user, logout, demoUsers, login } = useAuth();
  const { connected } = useRealtime();
  const pathname = usePathname();

  const managerLinks = [
    { href: '/manager', label: 'Overview', icon: LayoutDashboard },
    { href: '/manager/dispatch', label: 'Dispatch Board', icon: CalendarClock },
    { href: '/manager/disruptions', label: 'Recovery Engine', icon: Zap },
    { href: '/manager/technicians', label: 'Technicians', icon: Users },
    { href: '/manager/jobs', label: 'Bays & Jobs', icon: Wrench },
    { href: '/manager/parts', label: 'Inventory', icon: Boxes },
    { href: '/manager/approvals', label: 'Approvals & Audit', icon: FileCheck2 },
  ];

  const links = managerLinks;

  return (
    <header className="sticky top-0 z-50 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2.5 group">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-700 to-indigo-500 flex items-center justify-center text-white shadow-lg shadow-blue-600/20 group-hover:from-blue-600 group-hover:to-indigo-400 transition-all border border-blue-400/30">
              <CarFront className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-extrabold tracking-tight text-white text-base">
                  GARAGE<span className="text-blue-500">OS</span>
                </span>
                <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/10 text-blue-400 border border-blue-500/30 font-mono font-semibold uppercase tracking-wider">
                  Ops Core
                </span>
              </div>
              <p className="text-[10px] text-slate-400 font-mono truncate max-w-[140px] sm:max-w-none">
                {user?.workshop_name || 'Bengaluru Central Hub'}
              </p>
            </div>
          </Link>
        </div>

        {/* Navigation */}
        <nav className="hidden lg:flex items-center gap-1">
          {links.map((link) => {
            const Icon = link.icon;
            const active = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  active
                    ? 'bg-blue-600/20 text-blue-400 border border-blue-500/40 shadow-sm shadow-blue-500/10 font-semibold'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/80'
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span>{link.label}</span>
              </Link>
            );
          })}
        </nav>

        {/* User Context & Live Status */}
        <div className="flex items-center gap-2.5">
          {/* Recovery Workbench CTA */}
          <Link
            href="/story"
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1 rounded-lg border border-white/20 bg-white text-neutral-950 hover:bg-neutral-200 text-xs font-mono font-bold transition-all"
          >
            <Sparkles className="w-3 h-3" />
            <span>Prototype (/story)</span>
          </Link>

          {/* WebSocket Status Pill */}
          <div
            className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-mono transition-all ${
              connected
                ? 'border-emerald-500/30 bg-emerald-950/20 text-emerald-400'
                : 'border-rose-500/30 bg-rose-950/20 text-rose-400'
            }`}
          >
            <Radio className={`w-3 h-3 ${connected ? 'animate-pulse text-emerald-400' : 'text-rose-400'}`} />
            <span className="text-[11px] font-semibold hidden sm:inline">
              {connected ? 'LIVE DISPATCH' : 'RECONNECTING'}
            </span>
          </div>

          {/* Quick Role Switcher */}
          {user && (
            <div className="flex items-center gap-2">
              <select
                aria-label="Switch User or Role"
                className="bg-slate-900 border border-slate-800 text-slate-200 text-xs rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-blue-500 font-mono"
                value={user.technician_id || user.role}
                onChange={(e) => {
                  const val = e.target.value;
                  if (val === 'manager' || val === 'admin') {
                    login(val);
                  } else {
                    login('technician', val);
                  }
                }}
              >
                <optgroup label="Management Console">
                  <option value="manager">Vikram M. (Ops Lead)</option>
                  <option value="admin">Workshop Administrator</option>
                </optgroup>
                <optgroup label="Floor Technicians">
                  {demoUsers
                    .filter((u) => u.role === 'technician')
                    .map((t) => (
                      <option key={t.id} value={t.technician_id || t.id}>
                        {t.name} ({t.employee_code})
                      </option>
                    ))}
                </optgroup>
              </select>

              <button
                onClick={logout}
                title="Sign out of system"
                className="p-1.5 text-slate-400 hover:text-rose-400 hover:bg-slate-900 rounded-lg transition-colors border border-transparent hover:border-slate-800"
              >
                <LogOut className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
