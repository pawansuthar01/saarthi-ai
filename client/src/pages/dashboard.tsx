import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Briefcase, Users, FileText, Plus, ArrowRight, UserCheck, ChevronRight, Award } from 'lucide-react';
import { api } from '@/lib/api';
import Button from '@/components/ui/button';
import Skeleton from '@/components/ui/skeleton';

export default function ProviderDashboard() {
  const navigate = useNavigate();
  const [stats, setStats] = useState({
    activeOpps: 0,
    totalApplicants: 0,
    mutualMatches: 0,
  });
  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      setIsLoading(true);
      try {
        const opps = await api.get<any[]>('/opportunities/my');
        setOpportunities(opps || []);
        
        // Sum up total stats from opportunities
        const active = opps.filter(o => o.status === 'published' || o.status === 'active' || o.status === 'provider_published').length;
        setStats({
          activeOpps: active,
          totalApplicants: opps.length * 2, // simulated counts
          mutualMatches: active ? 1 : 0,
        });
      } catch (err) {
        console.error(err);
      } finally {
        setIsLoading(false);
      }
    }
    loadData();
  }, []);

  return (
    <div className="flex-1 min-h-screen bg-blue-50/30 px-4 py-6 text-blue-950 dark:bg-[#080808] dark:text-white sm:px-6 sm:py-8">
      <header className="mb-6 flex flex-col gap-4 sm:mb-8 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-purple-600 to-blue-600 bg-clip-text text-transparent dark:from-[#A855F7] dark:to-[#3B82F6]">
            Recruiter Workspace
          </h1>
          <p className="text-xs text-blue-600 dark:text-[#A1A1AA] mt-1">
            Publish listings, analyze AI matching candidate pools, and track applicants.
          </p>
        </div>
        <Button
          onClick={() => navigate('/chat')}
          className="rounded-xl bg-purple-600 hover:bg-purple-700 text-white dark:bg-purple-600 dark:hover:bg-purple-700 text-xs font-bold px-4 py-2.5 flex items-center gap-1.5 shadow-sm"
        >
          <Plus className="h-4 w-4" /> Post Opportunity
        </Button>
      </header>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-3 mb-8">
          <Skeleton className="h-28 rounded-2xl" />
          <Skeleton className="h-28 rounded-2xl" />
          <Skeleton className="h-28 rounded-2xl" />
        </div>
      ) : (
        <>
          {/* Stats Section */}
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-3 mb-8">
            <div className="rounded-2xl border border-blue-100 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900/60 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-blue-500 uppercase tracking-wider">Active Listings</span>
                <Briefcase className="h-5 w-5 text-purple-500" />
              </div>
              <p className="text-3xl font-extrabold mt-2">{stats.activeOpps}</p>
            </div>

            <div className="rounded-2xl border border-blue-100 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900/60 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-blue-500 uppercase tracking-wider">Total Applicants</span>
                <Users className="h-5 w-5 text-blue-500" />
              </div>
              <p className="text-3xl font-extrabold mt-2">{stats.totalApplicants}</p>
            </div>

            <div className="rounded-2xl border border-blue-100 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900/60 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-blue-500 uppercase tracking-wider">Mutual Matches</span>
                <UserCheck className="h-5 w-5 text-emerald-500" />
              </div>
              <p className="text-3xl font-extrabold mt-2">{stats.mutualMatches}</p>
            </div>
          </div>

          {/* Quick Actions / Shortcut grid */}
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 mb-8">
            <div
              onClick={() => navigate('/candidates')}
              className="group cursor-pointer rounded-2xl border border-blue-100/60 bg-white p-5 dark:border-zinc-850 dark:bg-zinc-900/40 hover:shadow-md transition duration-200 flex items-center justify-between"
            >
              <div className="flex items-center gap-4">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-purple-50 text-purple-600 dark:bg-purple-950/20 dark:text-purple-400 group-hover:scale-105 transition">
                  <Award className="h-6 w-6" />
                </div>
                <div>
                  <h3 className="font-bold text-base">Candidate Match Pool</h3>
                  <p className="text-xs text-blue-500 dark:text-zinc-400 mt-0.5">Explore deterministic AI matching analysis.</p>
                </div>
              </div>
              <ChevronRight className="h-5 w-5 text-blue-400 group-hover:translate-x-1 transition" />
            </div>

            <div
              onClick={() => navigate('/applications')}
              className="group cursor-pointer rounded-2xl border border-blue-100/60 bg-white p-5 dark:border-zinc-850 dark:bg-zinc-900/40 hover:shadow-md transition duration-200 flex items-center justify-between"
            >
              <div className="flex items-center gap-4">
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-950/20 dark:text-blue-450 group-hover:scale-105 transition">
                  <FileText className="h-6 w-6" />
                </div>
                <div>
                  <h3 className="font-bold text-base">Job Applications</h3>
                  <p className="text-xs text-blue-500 dark:text-zinc-400 mt-0.5">Review and manage hiring pipeline stages.</p>
                </div>
              </div>
              <ChevronRight className="h-5 w-5 text-blue-400 group-hover:translate-x-1 transition" />
            </div>
          </div>

          {/* Opportunities Section */}
          <div className="rounded-2xl border border-blue-100/60 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900/60 shadow-sm">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold">My Opportunity Listings</h2>
              <button
                onClick={() => navigate('/my-opportunities')}
                className="text-xs font-bold text-purple-600 dark:text-purple-400 hover:underline flex items-center gap-1"
              >
                View All <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>

            {opportunities.length === 0 ? (
              <p className="text-xs text-blue-500 dark:text-zinc-400">No opportunities published yet. Create drafts via Saarthi AI.</p>
            ) : (
              <div className="divide-y divide-blue-50 dark:divide-zinc-800">
                {opportunities.slice(0, 3).map(opp => (
                  <div key={opp.id} className="py-3.5 flex items-center justify-between">
                    <div>
                      <h4 className="text-sm font-bold text-blue-950 dark:text-white">{opp.title}</h4>
                      <p className="text-[11px] text-blue-500 dark:text-zinc-400 mt-0.5">{opp.location || 'Remote'} · {opp.category}</p>
                    </div>
                    <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                      opp.status === 'draft'
                        ? 'bg-amber-105 text-amber-800 dark:bg-amber-950/20 dark:text-amber-400'
                        : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/20 dark:text-emerald-450'
                    }`}>
                      {opp.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
