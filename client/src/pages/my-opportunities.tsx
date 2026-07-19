import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, CalendarDays, CirclePause, CirclePlay, ExternalLink, IndianRupee, MapPin, MessageCircle, MoreHorizontal, Plus, Send, Trash2, XCircle } from 'lucide-react';
import { api } from '@/lib/api';
import { chatService } from '@/services/chat';
import Skeleton from '@/components/ui/skeleton';

type Opportunity = {
  id: string; title: string; category: string; description: string; location?: string; deadline?: string;
  status: string; officialApplyUrl?: string; createdAt?: string; updatedAt?: string;
  meta?: { salary?: string };
};

const statusDot: Record<string, string> = { draft: 'bg-amber-500', provider_published: 'bg-emerald-500', paused: 'bg-blue-500', closed: 'bg-zinc-400', inactive: 'bg-zinc-400', archived: 'bg-zinc-400' };

const label = (value: string) => value.replace(/_/g, ' ');
const date = (value?: string) => value ? new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(value)) : '—';

export default function MyOpportunities() {
  const navigate = useNavigate();
  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [menuId, setMenuId] = useState<string | null>(null);
  const [filter, setFilter] = useState<'all' | 'provider_published' | 'draft' | 'past'>('all');

  const load = async () => {
    setIsLoading(true);
    try { setOpportunities(await api.get<Opportunity[]>('/opportunities/my?offset=0&limit=20')); }
    catch (error) { console.error(error); }
    finally { setIsLoading(false); }
  };
  useEffect(() => { void load(); }, []);

  const counts = useMemo(() => ({
    all: opportunities.filter(item => !['inactive', 'archived'].includes(item.status)).length,
    provider_published: opportunities.filter(item => item.status === 'provider_published').length,
    draft: opportunities.filter(item => item.status === 'draft').length,
  }), [opportunities]);
  const visible = filter === 'all'
    ? opportunities.filter(item => !['inactive', 'archived'].includes(item.status))
    : filter === 'past'
      ? opportunities.filter(item => ['inactive', 'archived'].includes(item.status))
      : opportunities.filter(item => item.status === filter);

  const updateStatus = async (item: Opportunity, status: string) => {
    setBusyId(item.id); setMenuId(null);
    try {
      const updated = await api.patch<Opportunity>(`/opportunities/${item.id}/provider`, { status });
      setOpportunities(current => current.map(entry => entry.id === item.id ? updated : entry));
    } catch (error) { console.error(error); }
    finally { setBusyId(null); }
  };
  const remove = async (item: Opportunity) => {
    setMenuId(null);
    if (!window.confirm(`Delete “${item.title}”? It will move to Past opportunities and cannot be changed afterward.`)) return;
    setBusyId(item.id);
    try {
      const result = await api.delete<{ deleted: boolean; status: string }>(`/opportunities/${item.id}/provider`);
      setOpportunities(current => current.map(entry => entry.id === item.id ? { ...entry, status: result.status } : entry));
    } catch (error) { console.error(error); }
    finally { setBusyId(null); }
  };
  const manageWithAi = async (item: Opportunity) => {
    setBusyId(item.id);
    try {
      const chat = await chatService.createChat(`Manage ${item.title}`);
      sessionStorage.setItem('saarthi-provider-opportunity-context', JSON.stringify({ chatId: chat.id, id: item.id, title: item.title, status: item.status }));
      navigate(`/chat/${chat.id}`);
    } catch (error) { console.error(error); setBusyId(null); }
  };

  return <main className="min-h-full bg-[#f7f9ff] px-4 py-5 text-slate-950 dark:bg-[#08090c] dark:text-zinc-50 sm:px-6 lg:px-8">
    <div className="mx-auto max-w-7xl">
      <header className="mb-7 flex flex-col gap-4 border-b border-blue-100 pb-5 dark:border-white/10 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <button type="button" onClick={() => navigate('/chat')} className="mt-0.5 rounded-xl border border-blue-100 bg-white p-2.5 text-blue-700 shadow-sm transition hover:bg-blue-50 dark:border-white/10 dark:bg-zinc-900 dark:text-blue-300 dark:hover:bg-zinc-800" title="Back to chat"><ArrowLeft className="h-4 w-4" /></button>
          <div><h1 className="text-2xl font-extrabold tracking-tight text-blue-950 dark:text-white sm:text-3xl">My opportunities</h1><p className="mt-1 text-sm text-blue-600 dark:text-zinc-400">Manage your listings.</p></div>
        </div>
        <button type="button" onClick={() => navigate('/chat')} className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-blue-700"><Plus className="h-4 w-4" />Create with AI</button>
      </header>

      <section className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="All listings" value={counts.all} active={filter === 'all'} onClick={() => setFilter('all')} />
        <Stat label="Live now" value={counts.provider_published} active={filter === 'provider_published'} tone="green" onClick={() => setFilter('provider_published')} />
        <Stat label="Drafts" value={counts.draft} active={filter === 'draft'} tone="amber" onClick={() => setFilter('draft')} />
        <Stat label="Past" value={opportunities.filter(item => ['inactive', 'archived'].includes(item.status)).length} active={filter === 'past'} onClick={() => setFilter('past')} />
      </section>

      <div className="mb-4 flex items-center justify-between gap-3"><div><h2 className="text-base font-bold">{filter === 'all' ? 'All listings' : label(filter)}</h2><p className="text-xs text-slate-500 dark:text-zinc-400">{visible.length} {visible.length === 1 ? 'opportunity' : 'opportunities'}</p></div><button onClick={() => void load()} className="rounded-lg border border-blue-100 bg-white px-3 py-2 text-xs font-bold text-blue-700 hover:bg-blue-50 dark:border-white/10 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800">Refresh</button></div>

      {isLoading ? <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{[1, 2, 3].map(value => <Skeleton key={value} className="h-80 rounded-2xl" />)}</div>
        : visible.length === 0 ? <section className="flex min-h-[340px] flex-col items-center justify-center rounded-2xl border border-dashed border-blue-200 bg-white px-6 text-center dark:border-white/15 dark:bg-zinc-900"><Send className="h-8 w-8 text-blue-500" /><h2 className="mt-4 text-lg font-bold">{filter === 'draft' ? 'No drafts right now' : 'No opportunities here yet'}</h2><p className="mt-1 max-w-sm text-sm text-slate-500 dark:text-zinc-400">Create a listing with AI, then return here to manage every stage of its lifecycle.</p><button onClick={() => navigate('/chat')} className="mt-5 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-blue-700">Create an opportunity</button></section>
        : <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{visible.map(item => <article key={item.id} className="flex min-h-[300px] flex-col rounded-xl border border-blue-100 bg-white p-4 shadow-sm transition hover:border-blue-200 dark:border-white/10 dark:bg-zinc-900 dark:hover:border-white/20">
          <div className="flex items-start justify-between gap-3"><p className="flex min-w-0 items-center gap-2 text-xs font-semibold text-blue-700 dark:text-blue-300"><span>{item.category || 'Opportunity'}</span><span className="text-blue-200 dark:text-zinc-600">•</span><span className="inline-flex items-center gap-1.5 text-blue-600 dark:text-zinc-300"><i className={`h-1.5 w-1.5 rounded-full ${statusDot[item.status] || 'bg-zinc-400'}`} />{item.status === 'archived' ? 'Inactive' : label(item.status)}</span></p>{!['inactive', 'archived'].includes(item.status) && <div className="relative"><button onClick={() => setMenuId(menuId === item.id ? null : item.id)} className="rounded-lg p-1.5 text-blue-500 hover:bg-blue-50 hover:text-blue-950 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-white" aria-label={`More actions for ${item.title}`}><MoreHorizontal className="h-5 w-5" /></button>{menuId === item.id && <div className="absolute right-0 z-10 mt-1 w-48 overflow-hidden rounded-xl border border-blue-100 bg-white p-1 shadow-xl dark:border-white/10 dark:bg-zinc-900"><MenuButton onClick={() => void manageWithAi(item)} icon={<MessageCircle className="h-3.5 w-3.5" />}>Ask AI to update</MenuButton>{item.status === 'provider_published' && <MenuButton onClick={() => void updateStatus(item, 'paused')} icon={<CirclePause className="h-3.5 w-3.5" />}>Pause listing</MenuButton>}{['paused', 'closed'].includes(item.status) && <MenuButton onClick={() => void updateStatus(item, 'provider_published')} icon={<CirclePlay className="h-3.5 w-3.5" />}>Publish listing</MenuButton>}{['draft', 'provider_published', 'paused'].includes(item.status) && <MenuButton onClick={() => void updateStatus(item, 'closed')} icon={<XCircle className="h-3.5 w-3.5" />}>Close listing</MenuButton>}<MenuButton onClick={() => void remove(item)} danger icon={<Trash2 className="h-3.5 w-3.5" />}>Delete listing</MenuButton></div>}</div>}</div>
          <h3 className="mt-4 line-clamp-2 text-lg font-extrabold leading-snug text-slate-950 dark:text-white">{item.title}</h3><p className="mt-2 line-clamp-3 text-sm leading-6 text-slate-600 dark:text-zinc-400">{item.description || 'No description added yet. Ask AI to complete this listing.'}</p>
          <div className="mt-5 grid grid-cols-2 gap-3 border-y border-blue-50 py-4 text-xs dark:border-white/10"><Info icon={<MapPin className="h-3.5 w-3.5" />} label="Location" value={item.location || 'Not set'} /><Info icon={<IndianRupee className="h-3.5 w-3.5" />} label="Compensation" value={item.meta?.salary || 'Not set'} />{item.deadline && <Info icon={<CalendarDays className="h-3.5 w-3.5" />} label="Deadline" value={date(item.deadline)} />}</div>
          <div className="mt-auto pt-4">{['inactive', 'archived'].includes(item.status) ? <p className="rounded-xl bg-zinc-100 px-3 py-2.5 text-center text-xs font-semibold text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">Past opportunity · read only</p> : <button disabled={busyId === item.id} onClick={() => void manageWithAi(item)} className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-3 py-2.5 text-xs font-bold text-white transition hover:bg-blue-700 disabled:opacity-60"><MessageCircle className="h-4 w-4" />Manage with AI</button>}<div className="mt-3 flex items-center justify-between text-[11px] text-blue-400 dark:text-zinc-500"><span>Created {date(item.createdAt)}</span><span>Updated {date(item.updatedAt)}</span>{item.officialApplyUrl && <a href={item.officialApplyUrl} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-bold text-blue-600 hover:underline dark:text-blue-400">Apply link <ExternalLink className="h-3 w-3" /></a>}</div></div>
        </article>)}</section>}
    </div>
  </main>;
}

function Stat({ label, value, active, onClick, tone = 'blue' }: { label: string; value: number; active: boolean; onClick: () => void; tone?: 'blue' | 'green' | 'amber' }) {
  const tones = { blue: 'text-blue-600 dark:text-blue-400', green: 'text-emerald-600 dark:text-emerald-400', amber: 'text-amber-600 dark:text-amber-400' };
  return <button onClick={onClick} className={`rounded-2xl border p-4 text-left transition ${active ? 'border-blue-300 bg-white shadow-sm dark:border-blue-500/50 dark:bg-zinc-900' : 'border-blue-100 bg-white/70 hover:bg-white dark:border-white/10 dark:bg-zinc-900/60 dark:hover:bg-zinc-900'}`}><p className="text-xs font-semibold text-slate-500 dark:text-zinc-400">{label}</p><p className={`mt-1 text-2xl font-extrabold ${tones[tone]}`}>{value}</p></button>;
}
function Info({ icon, label, value }: { icon: ReactNode; label: string; value: string }) { return <div className="min-w-0"><p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide text-slate-400 dark:text-zinc-500">{icon}{label}</p><p className="mt-1 truncate font-semibold text-slate-700 dark:text-zinc-200">{value}</p></div>; }
function MenuButton({ children, onClick, icon, danger = false }: { children: ReactNode; onClick: () => void; icon: ReactNode; danger?: boolean }) { return <button onClick={onClick} className={`flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs font-semibold ${danger ? 'text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-500/10' : 'text-slate-700 hover:bg-blue-50 dark:text-zinc-200 dark:hover:bg-zinc-800'}`}>{icon}{children}</button>; }
