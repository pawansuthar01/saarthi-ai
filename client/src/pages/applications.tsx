import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, User, Mail, Phone } from 'lucide-react';
import { useProfile } from '@/hooks/use-profile';
import { api } from '@/lib/api';
import Button from '@/components/ui/button';
import Skeleton from '@/components/ui/skeleton';

interface Application {
  application_id: string;
  user_id: string;
  name: string;
  skills: string;
  experience: string;
  education: string;
  status: string;
  email: string;
  phone: string;
  resume?: string;
  portfolio?: string;
  github?: string;
}

export default function Applications() {
  const navigate = useNavigate();
  const { data: profile } = useProfile();
  const isProvider = profile?.accountType === 'provider';

  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [selectedOppId, setSelectedOppId] = useState<string>('');
  const [applications, setApplications] = useState<Application[]>([]);
  
  const [isLoadingOpps, setIsLoadingOpps] = useState(true);
  const [isLoadingApps, setIsLoadingApps] = useState(false);

  // Status Filter State
  const [statusFilter, setStatusFilter] = useState<string>('all');

  useEffect(() => {
    if (!isProvider) return;
    async function loadOpps() {
      try {
        const res = await api.get<any[]>('/opportunities/my');
        setOpportunities(res || []);
        if (res && res.length > 0) {
          setSelectedOppId(res[0].id);
        }
      } catch (err) {
        console.error(err);
      } finally {
        setIsLoadingOpps(false);
      }
    }
    loadOpps();
  }, [isProvider]);

  useEffect(() => {
    if (!selectedOppId) return;
    async function loadApps() {
      setIsLoadingApps(true);
      try {
        const res = await api.get<Application[]>(`/opportunities/${selectedOppId}/applications`);
        setApplications(res || []);
      } catch (err) {
        console.error(err);
      } finally {
        setIsLoadingApps(false);
      }
    }
    loadApps();
  }, [selectedOppId]);

  const handleUpdateStatus = async (appId: string, nextStatus: string) => {
    try {
      await api.post(`/applications/${appId}/status`, { status: nextStatus });
      setApplications(apps => apps.map(app => app.application_id === appId ? { ...app, status: nextStatus } : app));
    } catch (err) {
      console.error(err);
    }
  };

  const filteredApps = applications.filter(app => {
    if (statusFilter !== 'all' && app.status !== statusFilter) return false;
    return true;
  });

  if (!isProvider) {
    return (
      <div className="flex-1 min-h-screen bg-blue-50/30 px-4 py-6 text-blue-950 dark:bg-[#080808] dark:text-white sm:px-6 sm:py-8">
        <header className="mb-8">
          <h1 className="text-2xl font-bold">My Applications</h1>
          <p className="text-xs text-blue-600 dark:text-[#A1A1AA] mt-1">Track the status of opportunities you have applied to.</p>
        </header>

        <div className="bg-white border border-blue-100/60 rounded-2xl shadow-sm dark:border-zinc-800 dark:bg-zinc-900/60 p-8 text-center">
          <p className="text-sm text-blue-500 dark:text-zinc-400">You haven't submitted any applications yet.</p>
          <Button
            onClick={() => navigate('/opportunities')}
            className="mt-4 bg-blue-600 hover:bg-blue-700 text-white dark:bg-[#3B82F6] dark:hover:bg-[#2563EB] px-5 py-2"
          >
            Explore Opportunities
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 min-h-screen bg-blue-50/30 px-4 py-6 text-blue-950 dark:bg-[#080808] dark:text-white sm:px-6 sm:py-8">
      <header className="mb-8 flex items-center gap-4">
        <button
          type="button"
          onClick={() => navigate('/dashboard')}
          className="rounded-xl border border-blue-100 p-2.5 text-blue-700 hover:bg-blue-50 dark:border-zinc-800 dark:text-white dark:hover:bg-zinc-900"
          title="Back to dashboard"
        >
          <ArrowLeft className="h-5 w-5" />
        </button>
        <div>
          <h1 className="text-2xl font-bold">Job Applications</h1>
          <p className="text-xs text-blue-600 dark:text-[#A1A1AA]">Manage candidate applications and contact credentials.</p>
        </div>
      </header>

      {isLoadingOpps ? (
        <Skeleton className="h-12 w-full max-w-xs rounded-xl mb-6" />
      ) : opportunities.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-blue-200 bg-white p-12 text-center dark:border-zinc-800 dark:bg-zinc-900/40">
          <p className="text-sm text-blue-500 dark:text-zinc-400">You need to post an opportunity first to receive applications.</p>
        </div>
      ) : (
        <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-end">
          <div className="w-full max-w-xs">
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA] mb-1.5 uppercase tracking-wider">Select Opportunity</label>
            <select
              value={selectedOppId}
              onChange={(e) => setSelectedOppId(e.target.value)}
              className="w-full rounded-xl border border-blue-100 bg-white px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white"
            >
              {opportunities.map(o => (
                <option key={o.id} value={o.id}>{o.title}</option>
              ))}
            </select>
          </div>

          {/* Status Filter */}
          <div className="w-full max-w-xs">
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA] mb-1.5 uppercase tracking-wider">Filter Status</label>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full rounded-xl border border-blue-100 bg-white px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white"
            >
              <option value="all">All Statuses</option>
              <option value="applied">Applied</option>
              <option value="interested">Interested</option>
              <option value="reviewing">Reviewing</option>
              <option value="shortlisted">Shortlisted</option>
              <option value="interview">Interview</option>
              <option value="selected">Selected</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
        </div>
      )}

      {selectedOppId && (
        <>
          {isLoadingApps ? (
            <div className="space-y-4">
              <Skeleton className="h-24 rounded-2xl" />
              <Skeleton className="h-24 rounded-2xl" />
            </div>
          ) : filteredApps.length === 0 ? (
            <div className="rounded-2xl bg-white p-8 border border-blue-100 text-center dark:border-zinc-800 dark:bg-zinc-900/40">
              <p className="text-sm text-blue-500 dark:text-zinc-400">No applications matching the filter criteria found.</p>
            </div>
          ) : (
            <div className="bg-white border border-blue-100/60 rounded-2xl shadow-sm dark:border-zinc-800/80 dark:bg-zinc-900/60 overflow-hidden divide-y divide-blue-50 dark:divide-zinc-800">
              {filteredApps.map(app => (
                <div key={app.application_id} className="p-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
                  <div className="flex items-start gap-3.5">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-purple-100 text-purple-600 dark:bg-purple-900/20 dark:text-purple-400">
                      <User className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <h3 className="font-bold text-base text-blue-950 dark:text-white">{app.name}</h3>
                        <span className="px-2 py-0.5 rounded text-[9px] bg-indigo-50 text-indigo-750 dark:bg-zinc-800 dark:text-indigo-400 font-bold uppercase tracking-wider">
                          {app.status}
                        </span>
                      </div>
                      <p className="text-sm text-blue-500 dark:text-[#A1A1AA] mt-0.5">
                        {app.education} · {app.experience || 'No experience info'}
                      </p>
                      <p className="text-xs text-blue-400 dark:text-zinc-500 mt-1">Skills: {app.skills}</p>
                      
                      <div className="mt-3 flex flex-wrap gap-4 text-xs text-blue-500 dark:text-zinc-400">
                        <span className="flex items-center gap-1.5"><Mail className="h-3.5 w-3.5" /> Email: {app.email}</span>
                        <span className="flex items-center gap-1.5"><Phone className="h-3.5 w-3.5" /> Phone: {app.phone}</span>
                      </div>

                      {app.resume && app.resume !== 'Hidden (Request Consent)' && (
                        <div className="mt-2.5 p-2 bg-blue-50/30 dark:bg-zinc-800/20 rounded-lg text-xs">
                          <span className="font-semibold block mb-0.5">Resume Summary:</span>
                          <span className="text-blue-650 dark:text-zinc-400">{app.resume}</span>
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="text-xs text-blue-500">Status:</span>
                    <select
                      value={app.status}
                      onChange={(e) => handleUpdateStatus(app.application_id, e.target.value)}
                      className="rounded-lg border border-blue-100 bg-white px-2.5 py-1 text-xs text-blue-950 outline-none focus:border-blue-500 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white"
                    >
                      <option value="applied">Applied</option>
                      <option value="interested">Interested</option>
                      <option value="reviewing">Reviewing</option>
                      <option value="shortlisted">Shortlisted</option>
                      <option value="interview">Interview</option>
                      <option value="selected">Selected</option>
                      <option value="rejected">Rejected</option>
                    </select>
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
