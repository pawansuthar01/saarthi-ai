import { useEffect, useState, type ReactNode } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft, Briefcase, CalendarDays, CheckCircle2, ChevronRight,
  Clock, FileText, Loader2, MapPin, MessageCircle,
  Phone, Send, Star, X, XCircle, Zap,
} from 'lucide-react';
import Logo from '@/components/ui/logo';
import { api } from '@/lib/api';
import { chatService } from '@/services/chat';
import Skeleton from '@/components/ui/skeleton';

// ─── Types ───────────────────────────────────────────────────────────────────

type Opportunity = {
  id: string; title: string; category: string; description: string;
  location?: string; status: string; meta?: { salary?: string };
};

type Candidate = {
  user_id: string;
  candidate_id: string;
  name: string;
  phone?: string;
  skills?: string;
  experience?: string;
  education?: string;
  location?: string;
  availability?: string;
  expected_salary?: string;
  match_score: number;
  match_status: string;
  matched_skills?: string[];
  has_applied: boolean;
  profile_visible: boolean;
  contact_shared?: boolean;
  application_status?: string;
  application_metadata?: Record<string, unknown>;
};

// ─── Status Config ────────────────────────────────────────────────────────────

const STATUS_CONFIG: Record<string, { label: string; color: string; bg: string }> = {
  strong_match:     { label: 'Strong Match',        color: 'text-emerald-700 dark:text-emerald-400', bg: 'bg-emerald-50 dark:bg-emerald-950/20' },
  near_match:       { label: 'Near Match',           color: 'text-blue-700 dark:text-blue-450',      bg: 'bg-blue-50/70 dark:bg-blue-950/20' },
  interview_ready:  { label: 'Interview Ready',      color: 'text-violet-750 dark:text-violet-405',  bg: 'bg-violet-50/70 dark:bg-violet-950/20' },
  interview_scheduled:{ label: 'Interview Scheduled',color: 'text-indigo-750 dark:text-indigo-405',  bg: 'bg-indigo-50/70 dark:bg-indigo-950/20' },
  waiting_documents:{ label: 'Waiting Documents',    color: 'text-amber-700 dark:text-amber-400',    bg: 'bg-amber-50/70 dark:bg-amber-950/20' },
  submitted:        { label: 'App. Submitted',        color: 'text-slate-700 dark:text-zinc-400',     bg: 'bg-slate-100 dark:bg-zinc-800/40' },
  shortlisted:      { label: 'Shortlisted',          color: 'text-teal-700 dark:text-teal-400',      bg: 'bg-teal-50/70 dark:bg-teal-950/20' },
  offer_sent:       { label: 'Offer Sent',           color: 'text-purple-750 dark:text-purple-400',  bg: 'bg-purple-50/70 dark:bg-purple-950/20' },
  hired:            { label: 'Hired',                color: 'text-green-700 dark:text-green-400',    bg: 'bg-green-50/70 dark:bg-green-950/20' },
  rejected:         { label: 'Rejected',             color: 'text-rose-705 dark:text-rose-405',      bg: 'bg-rose-50/70 dark:bg-rose-950/20' },
  interested:       { label: 'Interested',           color: 'text-cyan-705 dark:text-cyan-405',      bg: 'bg-cyan-50/70 dark:bg-cyan-950/20' },
};

const JOURNEY_STEPS = [
  { key: 'notified',    label: 'Notified' },
  { key: 'interested',  label: 'Interested' },
  { key: 'ai_chat',    label: 'AI Chat' },
  { key: 'qualified',  label: 'Qualified' },
  { key: 'applied',    label: 'Applied' },
  { key: 'interview',  label: 'Interview' },
  { key: 'offer',      label: 'Offer' },
  { key: 'hired',      label: 'Hired' },
];

function getJourneyStep(candidate: Candidate): number {
  const s = candidate.application_status || '';
  if (s === 'hired') return 7;
  if (s === 'offer_sent') return 6;
  if (s === 'interview_scheduled') return 5;
  if (s === 'submitted' || s === 'shortlisted') return 4;
  if (candidate.has_applied) return 3;
  if (candidate.match_status === 'strong' || candidate.match_score > 75) return 1;
  return 0;
}

function getCandidateStatus(candidate: Candidate): string {
  const s = candidate.application_status;
  if (s === 'hired') return 'hired';
  if (s === 'offer_sent') return 'offer_sent';
  if (s === 'interview_scheduled') return 'interview_scheduled';
  if (s === 'shortlisted') return 'shortlisted';
  if (s === 'submitted' || s === 'interested') return s;
  if (s === 'rejected') return 'rejected';
  if (candidate.match_score >= 80) return 'strong_match';
  if (candidate.match_score >= 60) return 'near_match';
  return 'near_match';
}

function getAiRecommendation(candidate: Candidate): string {
  const s = candidate.application_status;
  const interview = (candidate.application_metadata as Record<string, Record<string, string>> | null)?.interview;
  if (s === 'hired') return `Hiring workflow completed. Onboarding package has been shared.`;
  if (s === 'offer_sent') return `Formal offer extended. Waiting for confirmation on terms and starting date.`;
  if (s === 'interview_scheduled') {
    if (interview?.candidate_response) return `Interview confirmed. Seeker reply: "${interview.candidate_response}". Ready for video invite link.`;
    return `Interview slot reserved. Awaiting confirmation from candidate on availability.`;
  }
  if (s === 'shortlisted') return `Shortlisted for qualifications. Ready to schedule screener call or initial interview.`;
  if (s === 'submitted' || s === 'interested') {
    const skills = candidate.matched_skills?.slice(0, 3).join(', ') || candidate.skills || 'relevant skills';
    return `Candidate matches core specifications, with documented experience in ${skills}.`;
  }
  if (s === 'rejected') return `Application reviewed. Profile does not match active role requirements.`;
  if (!candidate.has_applied && candidate.match_score >= 75) {
    const skills = candidate.matched_skills?.slice(0, 2).join(' and ') || 'key skills';
    return `Strong potential alignment with role specifications, especially in ${skills}. Recommend inviting them to apply.`;
  }
  return `Application received. Initial assessment score is ${candidate.match_score}%.`;
}

// ─── Main Page ────────────────────────────────────────────────────────────────

export default function CandidatesPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const opportunityId = searchParams.get('opportunity_id') || '';

  const [opportunities, setOpportunities] = useState<Opportunity[]>([]);
  const [selectedOpp, setSelectedOpp] = useState<Opportunity | null>(null);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [loadingOpps, setLoadingOpps] = useState(true);
  const [loadingCandidates, setLoadingCandidates] = useState(false);
  const [activeCandidate, setActiveCandidate] = useState<Candidate | null>(null);
  const [aiStatus, setAiStatus] = useState('');
  const [filter, setFilter] = useState<'all' | 'applied' | 'interview' | 'strong'>('all');

  // Load opportunities
  useEffect(() => {
    setLoadingOpps(true);
    api.get<Opportunity[]>('/opportunities/my?offset=0&limit=20')
      .then(data => {
        const active = data.filter(o => o.status === 'provider_published');
        setOpportunities(active);
        const target = active.find(o => o.id === opportunityId) || active[0] || null;
        setSelectedOpp(target);
      })
      .catch(console.error)
      .finally(() => setLoadingOpps(false));
  }, [opportunityId]);

  // Load candidates when opportunity changes
  useEffect(() => {
    if (!selectedOpp) return;
    setLoadingCandidates(true);
    setAiStatus('Matching candidates...');
    setCandidates([]);
    api.get<{ candidates: Candidate[] }>(`/opportunities/${selectedOpp.id}/candidates`)
      .then(data => {
        setCandidates(data.candidates || []);
        const count = (data.candidates || []).filter(c => c.match_score >= 75).length;
        setAiStatus(count > 0 ? `Matched ${count} strong candidate${count !== 1 ? 's' : ''}.` : 'Searching for matching candidates.');
      })
      .catch(() => {
        setCandidates([]);
        setAiStatus('Searching for matching candidates.');
      })
      .finally(() => setLoadingCandidates(false));
  }, [selectedOpp]);

  const filtered = candidates.filter(c => {
    if (filter === 'applied') return c.has_applied;
    if (filter === 'interview') return c.application_status === 'interview_scheduled';
    if (filter === 'strong') return c.match_score >= 75;
    return true;
  });

  const openChatForCandidate = async (candidate: Candidate) => {
    if (!selectedOpp) return;
    try {
      const chat = await chatService.createChat(`Manage candidate for ${selectedOpp.title}`);
      sessionStorage.setItem('saarthi-provider-opportunity-context', JSON.stringify({
        chatId: chat.id, id: selectedOpp.id, title: selectedOpp.title, status: selectedOpp.status,
        candidate: { user_id: candidate.user_id, name: candidate.name, phone: candidate.phone }
      }));
      navigate(`/chat/${chat.id}`);
    } catch (e) { console.error(e); }
  };

  return (
    <div className="flex min-h-full flex-col bg-slate-50 dark:bg-[#08090c]">
      {/* ── Page header ── */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/95 backdrop-blur-sm dark:border-zinc-800/80 dark:bg-[#08090c]/95">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3 sm:px-6">
          <button
            onClick={() => navigate('/my-opportunities')}
            className="rounded-lg border border-slate-200 bg-white p-2 text-slate-700 transition hover:bg-slate-50 hover:text-slate-900 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-350 dark:hover:bg-zinc-800 dark:hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" />
          </button>

          {loadingOpps ? (
            <Skeleton className="h-7 w-48 rounded-lg" />
          ) : selectedOpp ? (
            <div className="flex min-w-0 flex-1 items-center gap-3">
              <div className="min-w-0">
                <h1 className="truncate text-base font-extrabold tracking-tight text-slate-950 dark:text-white">
                  {selectedOpp.title}
                </h1>
                <p className="text-xs text-slate-500 dark:text-zinc-400">Candidate Pipeline</p>
              </div>
            </div>
          ) : (
            <h1 className="text-base font-bold text-slate-950 dark:text-white">Candidates</h1>
          )}

          {opportunities.length > 1 && (
            <select
              value={selectedOpp?.id || ''}
              onChange={e => setSelectedOpp(opportunities.find(o => o.id === e.target.value) || null)}
              className="ml-auto rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-750 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-250"
            >
              {opportunities.map(o => <option key={o.id} value={o.id}>{o.title}</option>)}
            </select>
          )}

          <button
            onClick={() => navigate('/chat')}
            className="ml-auto flex items-center gap-2 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-bold text-white transition hover:bg-blue-700"
          >
            <MessageCircle className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Ask AI</span>
          </button>
        </div>
      </header>

      <div className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 sm:px-6">
        {/* ── AI Status Line ── */}
        {aiStatus && (
          <div className="mb-4 flex items-center gap-2 text-xs font-semibold text-slate-500 dark:text-zinc-400">
            <span className="h-1.5 w-1.5 rounded-full bg-blue-500 animate-pulse" />
            {aiStatus}
          </div>
        )}

        {/* ── Opportunity selector (if no opp) ── */}
        {!loadingOpps && opportunities.length === 0 && (
          <EmptyState
            icon={<Briefcase className="h-8 w-8 text-slate-400" />}
            title="No live opportunities"
            description="Publish an opportunity first, then candidate search will start automatically."
            action={{ label: 'Create an opportunity', onClick: () => navigate('/chat') }}
          />
        )}

        {selectedOpp && (
          <>
            {/* ── Filter tabs ── */}
            <div className="mb-5 flex flex-wrap items-center gap-2">
              {([ ['all', 'All Candidates'], ['strong', 'Strong Matches'], ['applied', 'Applied'], ['interview', 'Interviews'] ] as const).map(([key, lbl]) => (
                <button
                  key={key}
                  onClick={() => setFilter(key)}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-bold transition ${filter === key
                    ? 'bg-blue-600 text-white'
                    : 'bg-white text-slate-600 hover:bg-slate-50 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800'
                  }`}
                >
                  {lbl}
                  {key !== 'all' && (() => {
                    const c = key === 'strong' ? candidates.filter(x => x.match_score >= 75).length
                      : key === 'applied' ? candidates.filter(x => x.has_applied).length
                      : candidates.filter(x => x.application_status === 'interview_scheduled').length;
                    return c > 0 ? <span className="ml-1.5 rounded-full bg-blue-500/20 text-blue-700 dark:text-blue-300 px-1.5 py-0.5 text-[10px]">{c}</span> : null;
                  })()}
                </button>
              ))}
              <span className="ml-auto text-xs text-slate-400 dark:text-zinc-500">
                {filtered.length} {filtered.length === 1 ? 'candidate' : 'candidates'}
              </span>
            </div>

            {/* ── Candidate list ── */}
            {loadingCandidates ? (
              <div className="grid gap-3 md:grid-cols-2">
                {[1, 2, 3, 4].map(k => <Skeleton key={k} className="h-56 rounded-xl" />)}
              </div>
            ) : filtered.length === 0 ? (
              <SmartEmptyState candidates={candidates.length} />
            ) : (
              <div className="grid gap-3 md:grid-cols-2">
                {filtered.map(candidate => (
                  <CandidateCard
                    key={candidate.user_id}
                    candidate={candidate}
                    onOpen={() => setActiveCandidate(candidate)}
                    onChat={() => openChatForCandidate(candidate)}
                  />
                ))}
              </div>
            )}
          </>
        )}
      </div>

      {/* ── Right Drawer ── */}
      {activeCandidate && (
        <CandidateDrawer
          candidate={activeCandidate}
          opportunity={selectedOpp}
          onClose={() => setActiveCandidate(null)}
          onChat={() => { setActiveCandidate(null); void openChatForCandidate(activeCandidate); }}
        />
      )}
    </div>
  );
}

// ─── Candidate Card ───────────────────────────────────────────────────────────

function CandidateCard({ candidate, onOpen, onChat }: {
  candidate: Candidate;
  onOpen: () => void;
  onChat: () => void;
}) {
  const statusKey = getCandidateStatus(candidate);
  const status = STATUS_CONFIG[statusKey] || STATUS_CONFIG.near_match;
  const journeyStep = getJourneyStep(candidate);
  const aiRec = getAiRecommendation(candidate);
  const skills = parseSkills(candidate.skills);

  return (
    <article
      onClick={onOpen}
      className="group relative flex cursor-pointer flex-col rounded-xl border border-slate-100 bg-white p-5 transition-colors duration-150 hover:bg-slate-50/50 hover:border-slate-300 dark:border-zinc-850 dark:bg-zinc-900/30 dark:hover:bg-zinc-900 dark:hover:border-zinc-800"
    >
      {/* ── Card header ── */}
      <div className="flex items-start gap-3">
        <Avatar name={candidate.name} score={candidate.match_score} />
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <h3 className="truncate font-extrabold leading-snug text-slate-950 dark:text-white">
              {candidate.profile_visible ? candidate.name : candidate.candidate_id}
            </h3>
            <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${status.color} ${status.bg}`}>
              {status.label}
            </span>
          </div>
          <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-zinc-400">
            {candidate.experience || 'Candidate'}{candidate.location ? ` · ${candidate.location}` : ''}
          </p>
        </div>
      </div>

      {/* ── Quick info ── */}
      <div className="mt-3 flex flex-wrap gap-2">
        {candidate.availability && (
          <Pill icon={<Clock className="h-3 w-3" />}>{candidate.availability}</Pill>
        )}
        {skills.slice(0, 3).map(s => <Pill key={s}>{s}</Pill>)}
        {skills.length > 3 && <Pill>+{skills.length - 3}</Pill>}
      </div>

      {/* ── Journey progress ── */}
      <div className="mt-4">
        <JourneyBar step={journeyStep} />
      </div>

      {/* ── AI recommendation ── */}
      <div className="mt-3 flex items-start gap-2 rounded-lg bg-slate-50 px-3 py-2.5 dark:bg-zinc-800/40">
        <Logo className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-550 dark:text-zinc-400" />
        <p className="text-xs leading-5 text-slate-700 dark:text-zinc-300">{aiRec}</p>
      </div>

      {/* ── Actions ── */}
      <div className="mt-4 flex items-center gap-2">
        <button
          onClick={e => { e.stopPropagation(); onChat(); }}
          className="flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-xs font-bold text-white transition hover:bg-blue-700"
        >
          <MessageCircle className="h-3.5 w-3.5" />
          Ask AI
        </button>
        <button
          onClick={e => { e.stopPropagation(); onOpen(); }}
          className="flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 transition hover:bg-slate-50 dark:border-zinc-800 dark:bg-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-700 dark:hover:text-white"
        >
          View <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </article>
  );
}

// ─── Journey Bar ─────────────────────────────────────────────────────────────

function JourneyBar({ step }: { step: number }) {
  return (
    <div>
      <div className="relative flex items-center">
        <div className="absolute inset-x-0 top-2 h-0.5 bg-slate-100 dark:bg-zinc-800" />
        <div
          className="absolute left-0 top-2 h-0.5 bg-blue-500 transition-all duration-500 dark:bg-blue-400"
          style={{ width: `${(step / (JOURNEY_STEPS.length - 1)) * 100}%` }}
        />
        {JOURNEY_STEPS.map((s, i) => (
          <div key={s.key} className="relative flex flex-1 flex-col items-center">
            <div className={`relative z-10 h-4 w-4 rounded-full border-2 transition-all ${
              i < step ? 'border-blue-500 bg-blue-500 dark:border-blue-400 dark:bg-blue-400'
              : i === step ? 'border-blue-500 bg-white dark:border-blue-400 dark:bg-zinc-900'
              : 'border-slate-200 bg-white dark:border-zinc-850 dark:bg-zinc-900'
            }`}>
              {i < step && <CheckCircle2 className="h-3 w-3 text-white" />}
              {i === step && <div className="h-1.5 w-1.5 rounded-full bg-blue-500 dark:bg-blue-400" />}
            </div>
          </div>
        ))}
      </div>
      <div className="mt-1.5 flex">
        {JOURNEY_STEPS.map((s, i) => (
          <div key={s.key} className="flex-1 text-center">
            <span className={`text-[9px] font-semibold ${
              i === step ? 'text-blue-600 dark:text-blue-400'
              : i < step ? 'text-blue-400 dark:text-blue-550'
              : 'text-slate-300 dark:text-zinc-650'
            }`}>
              {s.label}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── Candidate Drawer ─────────────────────────────────────────────────────────

function CandidateDrawer({ candidate, opportunity, onClose, onChat }: {
  candidate: Candidate;
  opportunity: Opportunity | null;
  onClose: () => void;
  onChat: () => void;
}) {
  const statusKey = getCandidateStatus(candidate);
  const status = STATUS_CONFIG[statusKey] || STATUS_CONFIG.near_match;
  const skills = parseSkills(candidate.skills);
  const journeyStep = getJourneyStep(candidate);
  const interview = (candidate.application_metadata as Record<string, Record<string, string>> | null)?.interview;

  const strengths = candidate.matched_skills?.slice(0, 3) || skills.slice(0, 3);

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 z-30 bg-black/20 backdrop-blur-sm"
        onClick={onClose}
      />
      {/* Drawer */}
      <aside className="animate-slide-left-fade-in fixed inset-y-0 right-0 z-40 flex w-full max-w-sm flex-col overflow-y-auto bg-white border-l border-slate-200 dark:bg-zinc-950 dark:border-zinc-800 sm:max-w-md">
        {/* Header */}
        <div className="sticky top-0 flex items-center gap-3 border-b border-slate-100 bg-white/95 px-5 py-4 backdrop-blur dark:border-zinc-850 dark:bg-zinc-950/95">
          <Avatar name={candidate.name} score={candidate.match_score} size="sm" />
          <div className="min-w-0 flex-1">
            <h2 className="truncate font-extrabold text-slate-950 dark:text-white">
              {candidate.profile_visible ? candidate.name : candidate.candidate_id}
            </h2>
            <p className="text-xs text-slate-500 dark:text-zinc-400">
              {candidate.experience || 'Candidate'}
            </p>
          </div>
          <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${status.color} ${status.bg}`}>
            {status.label}
          </span>
          <button onClick={onClose} className="ml-1 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-zinc-800">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex flex-col gap-5 p-5">
          {/* Journey */}
          <Section title="Hiring Journey">
            <JourneyBar step={journeyStep} />
          </Section>

          {/* AI Summary */}
          <Section title="Matching Summary">
            <div className="rounded-lg bg-slate-50 p-4 dark:bg-zinc-900/40">
              {strengths.length > 0 && (
                <div className="mb-3">
                  <p className="mb-2 text-[11px] font-bold uppercase tracking-wide text-slate-500 dark:text-zinc-450">Strengths</p>
                  {strengths.map(s => (
                    <p key={s} className="flex items-center gap-1.5 text-xs text-slate-700 dark:text-zinc-200">
                      <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                      {s}
                    </p>
                  ))}
                </div>
              )}
              <p className="mt-2 text-[11px] font-bold uppercase tracking-wide text-slate-500 dark:text-zinc-450">Recommendation</p>
              <p className="mt-1 text-xs leading-5 text-slate-650 dark:text-zinc-300">{getAiRecommendation(candidate)}</p>
            </div>
          </Section>

          {/* Interview details if available */}
          {interview && (
            <Section title="Interview Details">
              <div className="rounded-lg border border-slate-100 bg-slate-50/50 p-4 dark:border-zinc-850 dark:bg-zinc-900/20">
                <InfoRow label="Date" value={String(interview.date || '—')} />
                <InfoRow label="Format" value={String(interview.format?.replace(/_/g,' ') || '—')} />
                {interview.meeting_link && <InfoRow label="Link" value={String(interview.meeting_link)} />}
                {interview.location && <InfoRow label="Location" value={String(interview.location)} />}
                {interview.candidate_response && (
                  <div className="mt-2 rounded-lg bg-white border border-slate-150 px-3 py-2 dark:bg-zinc-900 dark:border-zinc-800">
                    <p className="text-[10px] font-bold uppercase text-slate-500 dark:text-zinc-400">Candidate Reply</p>
                    <p className="mt-0.5 text-xs text-slate-650 dark:text-zinc-300">"{interview.candidate_response}"</p>
                  </div>
                )}
              </div>
            </Section>
          )}

          {/* Profile */}
          {candidate.profile_visible && (
            <Section title="Profile">
              <div className="grid grid-cols-2 gap-2">
                {candidate.location && <InfoCard icon={<MapPin className="h-3.5 w-3.5" />} label="Location" value={candidate.location} />}
                {candidate.availability && <InfoCard icon={<Clock className="h-3.5 w-3.5" />} label="Availability" value={candidate.availability} />}
                {candidate.expected_salary && <InfoCard icon={<Star className="h-3.5 w-3.5" />} label="Expected" value={candidate.expected_salary} />}
                {candidate.education && <InfoCard icon={<FileText className="h-3.5 w-3.5" />} label="Education" value={candidate.education} />}
              </div>
            </Section>
          )}

          {/* Skills */}
          {skills.length > 0 && (
            <Section title="Skills">
              <div className="flex flex-wrap gap-1.5">
                {skills.map(s => (
                  <span key={s} className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-700 dark:bg-zinc-900 dark:text-zinc-300">
                    {s}
                  </span>
                ))}
              </div>
            </Section>
          )}

          {/* Contact (if shared) */}
          {candidate.contact_shared && candidate.phone && (
            <Section title="Contact">
              <div className="flex items-center gap-2 rounded-lg border border-slate-150 bg-slate-50 px-3 py-2.5 dark:border-zinc-800 dark:bg-zinc-900">
                <Phone className="h-3.5 w-3.5 text-green-600 dark:text-green-405" />
                <span className="text-xs font-bold text-slate-800 dark:text-zinc-200">{candidate.phone}</span>
              </div>
            </Section>
          )}

          {/* Actions */}
          <Section title="Actions">
            <CandidateActions candidate={candidate} onChat={onChat} />
          </Section>
        </div>
      </aside>
    </>
  );
}

// ─── Contextual Actions ───────────────────────────────────────────────────────

function CandidateActions({ candidate, onChat }: { candidate: Candidate; onChat: () => void }) {
  const s = candidate.application_status;
  return (
    <div className="flex flex-col gap-2">
      <button onClick={onChat} className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-blue-700">
        <MessageCircle className="h-4 w-4" /> Ask AI to take action
      </button>
      {(!s || (!candidate.has_applied && candidate.match_score >= 75)) && (
        <ActionBtn onClick={onChat} icon={<Send className="h-4 w-4" />}>Invite to Apply</ActionBtn>
      )}
      {(s === 'interested' || s === 'submitted') && (
        <ActionBtn onClick={onChat} icon={<CalendarDays className="h-4 w-4" />}>Schedule Interview</ActionBtn>
      )}
      {s === 'interview_scheduled' && (
        <ActionBtn onClick={onChat} icon={<Zap className="h-4 w-4" />}>Send Offer</ActionBtn>
      )}
      {s !== 'rejected' && s !== 'hired' && (
        <ActionBtn onClick={onChat} icon={<XCircle className="h-4 w-4" />} danger>Reject</ActionBtn>
      )}
    </div>
  );
}

// ─── Helpers ─────────────────────────────────────────────────────────────────

function Avatar({ name, score, size = 'md' }: { name: string; score: number; size?: 'sm' | 'md' }) {
  const initials = name.split(' ').slice(0, 2).map(n => n[0]).join('').toUpperCase() || '?';
  const isStrong = score >= 75;
  const dim = size === 'sm' ? 'h-9 w-9 text-xs' : 'h-11 w-11 text-sm';
  return (
    <div className={`relative shrink-0 ${dim}`}>
      <div className={`flex h-full w-full items-center justify-center rounded-lg font-bold ${isStrong ? 'bg-blue-600 text-white' : 'bg-slate-100 text-slate-700 dark:bg-zinc-850 dark:text-zinc-300'}`}>
        {initials}
      </div>
    </div>
  );
}

function Pill({ children, icon }: { children: ReactNode; icon?: ReactNode }) {
  return (
    <span className="flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700 dark:bg-zinc-950 dark:text-zinc-300">
      {icon}{children}
    </span>
  );
}

function Section({ title, icon, children }: { title: string; icon?: ReactNode; children: ReactNode }) {
  return (
    <div>
      <div className="mb-2.5 flex items-center gap-2">
        {icon}
        <p className="text-[11px] font-bold uppercase tracking-widest text-slate-400 dark:text-zinc-550">{title}</p>
      </div>
      {children}
    </div>
  );
}

// Unused icon suppressors (keep imports clean)
const _unused = [Star];
void _unused;

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-2 py-0.5">
      <span className="text-[10px] font-bold uppercase text-slate-400 dark:text-zinc-550">{label}</span>
      <span className="text-xs font-semibold text-slate-700 dark:text-zinc-200">{value}</span>
    </div>
  );
}

function InfoCard({ icon, label, value }: { icon: ReactNode; label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50/50 px-3 py-2.5 dark:border-zinc-850 dark:bg-zinc-900/30">
      <p className="flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide text-slate-400 dark:text-zinc-550">
        {icon}{label}
      </p>
      <p className="mt-0.5 truncate text-xs font-semibold text-slate-700 dark:text-zinc-200">{value}</p>
    </div>
  );
}

function ActionBtn({ children, onClick, icon, danger }: { children: ReactNode; onClick: () => void; icon: ReactNode; danger?: boolean }) {
  return (
    <button
      onClick={onClick}
      className={`flex w-full items-center gap-2 rounded-lg border px-4 py-2.5 text-sm font-bold transition ${
        danger
          ? 'border-rose-200 bg-rose-50 text-rose-600 hover:bg-rose-100 dark:border-rose-500/20 dark:bg-rose-950/20 dark:text-rose-400'
          : 'border-slate-250 bg-white text-slate-750 hover:bg-slate-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800 dark:hover:text-white'
      }`}
    >
      {icon}{children}
    </button>
  );
}

function SmartEmptyState({ candidates }: { candidates: number }) {
  return (
    <div className="flex min-h-[400px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-white px-6 text-center dark:border-zinc-800 dark:bg-zinc-900/40">
      <div className="relative mb-4">
        <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-slate-100 dark:bg-zinc-800/40">
          <Logo className="h-7 w-7" />
        </div>
        <Loader2 className="absolute -right-1 -top-1 h-5 w-5 animate-spin text-slate-500" />
      </div>
      <h2 className="text-lg font-extrabold text-slate-950 dark:text-white">
        {candidates === 0 ? 'Searching matches' : 'No candidates match this filter'}
      </h2>
      <p className="mt-2 max-w-xs text-sm leading-6 text-slate-500 dark:text-zinc-400">
        {candidates === 0
          ? "We'll automatically list matched candidates as they qualify. No manual refresh required."
          : 'Try adjusting your filter to see more candidates.'
        }
      </p>
    </div>
  );
}

function EmptyState({ icon, title, description, action }: {
  icon: ReactNode; title: string; description: string;
  action?: { label: string; onClick: () => void };
}) {
  return (
    <div className="flex min-h-[400px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-white px-6 text-center dark:border-zinc-800 dark:bg-zinc-900/40">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-xl bg-slate-50 dark:bg-zinc-800/40">{icon}</div>
      <h2 className="text-lg font-extrabold text-slate-950 dark:text-white">{title}</h2>
      <p className="mt-2 max-w-sm text-sm leading-6 text-slate-500 dark:text-zinc-400">{description}</p>
      {action && (
        <button onClick={action.onClick} className="mt-5 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-blue-700">
          {action.label}
        </button>
      )}
    </div>
  );
}

function parseSkills(raw?: string): string[] {
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    if (Array.isArray(parsed)) return parsed.map(String).filter(Boolean);
  } catch { /* not JSON */ }
  return raw.split(/[,;]/).map(s => s.trim()).filter(Boolean);
}
