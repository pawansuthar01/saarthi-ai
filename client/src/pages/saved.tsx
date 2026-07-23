import { useQuery, useQueryClient } from '@tanstack/react-query';
import { BookmarkX, ExternalLink, MessageCircle, Sparkles } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '@/lib/api';
import Button from '@/components/ui/button';
import Skeleton from '@/components/ui/skeleton';
import { useProfile } from '@/hooks/use-profile';
import { FeedItem, startOpportunityConversation } from './opportunities';

type SavedResponse = { items: (FeedItem & { saved_at?: string })[] };

export default function SavedOpportunitiesPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { data: profile } = useProfile();
  const isSeeker = profile?.accountType === 'seeker';
  const saved = useQuery({ queryKey: ['seeker-saved', profile?.id, profile?.accountType], enabled: isSeeker, queryFn: () => api.get<SavedResponse>('/seeker/saved') });
  const removeSave = async (item: FeedItem) => {
    const prior = saved.data;
    queryClient.setQueryData<SavedResponse>(['seeker-saved', profile?.id, profile?.accountType], current => current ? { items: current.items.filter(entry => entry.id !== item.id) } : current);
    try {
      await api.post(`/opportunities/${item.id}/seeker-action`, { action: 'unsave' });
      queryClient.invalidateQueries({ queryKey: ['seeker-feed', profile?.id, 'seeker'] });
    } catch {
      queryClient.setQueryData(['seeker-saved', profile?.id, profile?.accountType], prior);
    }
  };
  const apply = async (item: FeedItem) => {
    if (item.apply_mode === 'external') {
      if (item.apply_url && /^https?:\/\//i.test(item.apply_url)) window.open(item.apply_url, '_blank', 'noopener,noreferrer');
      return;
    }
    try {
      await api.post(`/opportunities/${item.id}/seeker-action`, { action: 'apply', consent: {} });
      queryClient.setQueryData<SavedResponse>(['seeker-saved', profile?.id, profile?.accountType], current => current ? { items: current.items.filter(entry => entry.id !== item.id) } : current);
      queryClient.invalidateQueries({ queryKey: ['seeker-dashboard'] });
    } catch { /* The saved card remains; the action did not succeed. */ }
  };
  if (profile && !isSeeker) return <main className="flex min-h-full items-center justify-center bg-blue-50/30 p-6 dark:bg-[#080808]"><div className="rounded-xl border border-blue-100 bg-white p-6 text-center dark:border-zinc-800 dark:bg-zinc-900"><h1 className="font-bold dark:text-white">Saved opportunities are available in Seeker Mode</h1></div></main>;
  const entries = saved.data?.items ?? [];
  return <main className="min-h-full bg-blue-50/30 px-4 py-5 text-blue-950 dark:bg-[#080808] dark:text-white md:px-6"><div className="mx-auto max-w-6xl"><header className="mb-5 border-b border-blue-100 pb-4 dark:border-zinc-800"><div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-600 dark:text-blue-400"><Sparkles className="h-3.5 w-3.5" />Your shortlist</div><h1 className="mt-1 text-2xl font-extrabold">Saved opportunities</h1><p className="mt-1 text-xs text-blue-600 dark:text-zinc-400">Keep promising opportunities here until you are ready to apply.</p></header>{saved.isLoading ? <div className="grid gap-3 md:grid-cols-2">{[1, 2, 3, 4].map(value => <Skeleton key={value} className="h-36 rounded-xl" />)}</div> : saved.isError ? <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">Could not load saved opportunities.</div> : entries.length === 0 ? <div className="flex min-h-[300px] flex-col items-center justify-center rounded-xl border border-dashed border-blue-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900"><BookmarkX className="h-8 w-8 text-blue-500" /><h2 className="mt-3 font-bold">No saved opportunities yet.</h2><p className="mt-1 max-w-sm text-sm text-blue-600 dark:text-zinc-400">Save opportunities from the AI recommendations to find them here later.</p><Button onClick={() => navigate('/opportunities')} className="mt-5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-bold text-white">Explore opportunities</Button></div> : <div className="grid gap-3 md:grid-cols-2">{entries.map(item => <article key={item.id} className="rounded-xl border border-blue-100 bg-white p-4 shadow-sm dark:border-zinc-800 dark:bg-zinc-900"><div className="flex items-start justify-between gap-3"><div className="min-w-0"><h2 className="truncate text-sm font-bold">{item.title}</h2><p className="mt-1 text-xs text-blue-600 dark:text-zinc-400">{item.meta.provider || 'Verified opportunity'} · {item.source}</p></div><span className="rounded-md bg-emerald-50 px-1.5 py-1 text-[10px] font-bold text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300">{item.match_score}%</span></div><p className="mt-3 text-[11px] text-blue-600 dark:text-zinc-400">Saved {item.saved_at ? new Date(item.saved_at).toLocaleDateString() : 'recently'} · {item.match_status}</p><div className="mt-4 flex gap-2"><button onClick={() => apply(item)} className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-bold text-white hover:bg-blue-700">Apply {item.apply_mode === 'external' && <ExternalLink className="h-3 w-3" />}</button><button onClick={() => removeSave(item)} className="rounded-lg border border-blue-100 px-3 py-2 text-xs font-bold text-blue-700 hover:bg-blue-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800">Remove</button><button onClick={() => startOpportunityConversation(item, navigate)} className="rounded-lg border border-blue-100 px-3 py-2 text-blue-700 hover:bg-blue-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-800" title="Ask AI about this opportunity"><MessageCircle className="h-3.5 w-3.5" /></button></div></article>)}</div>}</div></main>;
}
