import type { ReactNode } from 'react';
import { Activity, BriefcaseBusiness, LayoutDashboard, LogOut, ShieldCheck, Users, type LucideIcon } from 'lucide-react';
import { NavLink, useNavigate } from 'react-router-dom';
import { clearAuth } from '@/lib/auth';
import { useProfile } from '@/hooks/use-profile';
import Skeleton from '@/components/ui/skeleton';

const adminNavigation: Array<{ label: string; to: string; icon: LucideIcon; end?: boolean }> = [
  { label: 'Overview', to: '/admin', icon: LayoutDashboard, end: true },
  { label: 'Users', to: '/admin/users', icon: Users },
  { label: 'Opportunities', to: '/admin/opportunities', icon: BriefcaseBusiness },
  { label: 'Logs', to: '/admin/logs', icon: Activity },
];

export default function AdminLayout({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const { data: profile, isLoading } = useProfile();

  const signOut = () => {
    clearAuth();
    navigate('/auth', { replace: true });
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-blue-50/30 dark:bg-[#050505]">
      <aside className="hidden h-full w-60 shrink-0 flex-col border-r border-blue-100 bg-white dark:border-white/10 dark:bg-zinc-950 md:flex">
        <div className="flex h-16 items-center gap-3 border-b border-blue-100 px-5 dark:border-white/10">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold text-blue-950 dark:text-white">Saarthi Admin</div>
            <div className="text-[11px] text-blue-500 dark:text-zinc-500">Operations workspace</div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {adminNavigation.map(({ label, to, icon: Icon, end }) => <NavLink key={to} to={to} end={end} className={({ isActive }) => `flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-semibold ${isActive ? 'bg-blue-50 text-blue-950 dark:bg-white/10 dark:text-white' : 'text-blue-600 hover:bg-blue-50/60 dark:text-zinc-400 dark:hover:bg-white/5'}`}><Icon className="h-4 w-4 text-blue-600 dark:text-blue-400" />{label}</NavLink>)}
        </nav>
        <div className="border-t border-blue-100 p-3 dark:border-white/10">
          <div className="mb-2 min-w-0 px-2">
            {isLoading ? <Skeleton className="h-8 w-full" /> : <>
              <div className="truncate text-xs font-semibold text-blue-950 dark:text-white">{profile?.name || 'Administrator'}</div>
              <div className="truncate text-[11px] text-blue-500 dark:text-zinc-500">{profile?.phone}</div>
            </>}
          </div>
          <button type="button" onClick={signOut} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-semibold text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-500/10">
            <LogOut className="h-4 w-4" />
            Sign out
          </button>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-blue-100 bg-white px-4 dark:border-white/10 dark:bg-zinc-950 md:hidden">
          <div className="flex items-center gap-2 text-sm font-bold text-blue-950 dark:text-white"><ShieldCheck className="h-5 w-5 text-blue-600" /> Saarthi Admin</div>
          <button type="button" onClick={signOut} className="rounded-lg p-2 text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-500/10" aria-label="Sign out"><LogOut className="h-4 w-4" /></button>
        </header>
        <nav className="scrollbar-hidden flex shrink-0 gap-1 overflow-x-auto border-b border-blue-100 bg-white px-2 py-2 dark:border-white/10 dark:bg-zinc-950 md:hidden">
          {adminNavigation.map(({ label, to, icon: Icon, end }) => <NavLink key={to} to={to} end={end} className={({ isActive }) => `flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold ${isActive ? 'bg-blue-600 text-white' : 'text-blue-600 dark:text-zinc-400'}`}><Icon className="h-3.5 w-3.5" />{label}</NavLink>)}
        </nav>
        {children}
      </div>
    </div>
  );
}
