import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, CircleDot, Lightbulb, PanelRightClose, PanelRightOpen, Sparkles } from 'lucide-react';
import { api } from '@/lib/api';

type Insight = { id: string; type: string; priority: 'low' | 'normal' | 'high'; title: string; description?: string; status?: string; action?: string; dismissible: boolean; expires_when?: string };
type InsightsResponse = { visible: boolean; insights: Insight[] };

const icons = { warning: AlertTriangle, next_action: Lightbulb, status: CircleDot, progress: CircleDot, default: CheckCircle2 };

export default function InsightsPanel({ chatId, refreshKey, open, onToggle, onAction }: { chatId: string | null; refreshKey: number; open: boolean; onToggle: () => void; onAction: (action: string) => void }) {
  const { data } = useQuery({ queryKey: ['chat-insights', chatId, refreshKey], queryFn: () => api.get<InsightsResponse>(`/chats/${chatId}/insights`), enabled: Boolean(chatId) });
  if (!data?.visible || !data.insights.length) return null;
  return <aside className={`hidden h-full shrink-0 overflow-hidden border-l border-blue-100 bg-blue-50/70 transition-[width] duration-200 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] lg:flex lg:flex-col ${open ? 'w-80 p-4' : 'w-16 p-2'}`}>
    <div className={`mb-3 flex items-center ${open ? 'justify-between' : 'justify-center'}`}>
      {open && <div className="flex items-center gap-2 text-sm font-semibold text-blue-950 dark:text-white"><Sparkles className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />Current context</div>}
      <button type="button" onClick={onToggle} className="rounded-lg p-2 text-blue-600 hover:bg-white dark:text-[#A1A1AA] dark:hover:bg-white/10" title={open ? 'Collapse insights panel' : 'Open insights panel'}>{open ? <PanelRightClose className="h-5 w-5" /> : <PanelRightOpen className="h-5 w-5" />}</button>
    </div>
    {open && <div className="min-h-0 flex-1 overflow-y-auto pr-1"><div className="space-y-3">{data.insights.map(insight => <InsightCard key={insight.id} insight={insight} onAction={onAction} />)}</div></div>}
  </aside>;
}

function InsightCard({ insight, onAction }: { insight: Insight; onAction: (action: string) => void }) {
  const Icon = icons[insight.type as keyof typeof icons] || icons.default;
  const high = insight.priority === 'high';
  return <article className={`rounded-xl border bg-white p-3 dark:bg-zinc-900/60 ${high ? 'border-amber-200 dark:border-amber-400/30' : 'border-blue-100 dark:border-white/10'}`}>
    <div className="flex gap-2"><Icon className={`mt-0.5 h-4 w-4 shrink-0 ${high ? 'text-amber-600 dark:text-amber-300' : 'text-blue-600 dark:text-[#3B82F6]'}`} /><div className="min-w-0"><h3 className="text-xs font-bold text-blue-950 dark:text-white">{insight.title}</h3>{insight.status && <p className="mt-1 text-[11px] font-semibold text-blue-600 dark:text-blue-300">{insight.status}</p>}{insight.description && <p className="mt-1 text-xs leading-5 text-blue-700 dark:text-zinc-400">{insight.description}</p>}{insight.action && <button type="button" onClick={() => onAction(insight.action!)} className="mt-2 text-xs font-bold text-blue-600 hover:text-blue-900 dark:text-blue-300 dark:hover:text-white">{insight.action}</button>}</div></div>
  </article>;
}
