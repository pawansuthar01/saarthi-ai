import { Link } from 'react-router-dom';
import { Rocket, Bot, Search, BarChart3, MessageSquare } from 'lucide-react';
import Header from '@/components/common/header';
import Footer from '@/components/common/footer';
import FeatureCard from '@/components/opportunities/feature-card';

export default function Home() {
  return (
    <div className="bg-slate-50 dark:bg-slate-950 text-slate-850 dark:text-slate-200 min-h-screen font-sans flex flex-col transition-colors duration-300">
      <Header />

      <section className="relative z-10 max-w-4xl mx-auto px-6 text-center pt-24 pb-16 flex flex-col items-center gap-6">
        <div className="inline-flex px-4 py-1.5 rounded-full text-xs font-semibold bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-100 dark:border-indigo-900/60 text-indigo-600 dark:text-indigo-400 tracking-wide uppercase">
          Enterprise AI Prioritization
        </div>
        <h1 className="text-4xl sm:text-5xl md:text-6xl font-extrabold tracking-tight leading-tight text-slate-900 dark:text-white">
          Unleash AI Potential Across Your Enterprise
        </h1>
        <p className="text-base sm:text-lg text-slate-600 dark:text-slate-400 leading-relaxed max-w-2xl">
          Identify, evaluate, and prioritize high-value AI opportunities with our Copilot assistant and intelligent 2x2 prioritization matrix.
        </p>
        <div className="flex gap-4 mt-4">
          <Link to="/opportunities" className="px-6 py-3 text-sm font-semibold bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg shadow hover:shadow-indigo-500/10 transition duration-200 flex items-center gap-2">
            <Rocket className="w-4 h-4" />
            Launch Workspace
          </Link>
          <Link to="/chat" className="px-6 py-3 text-sm font-semibold bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-200 rounded-lg transition duration-200 flex items-center gap-2">
            <Bot className="w-4 h-4" />
            Ask Copilot
          </Link>
        </div>
      </section>

      <section className="relative z-10 max-w-7xl mx-auto px-6 grid grid-cols-1 md:grid-cols-3 gap-6 py-12 w-full">
        <FeatureCard
          icon={<Search className="w-6 h-6" />}
          title="Opportunity Scorer"
          description="Instantly evaluate AI use cases by assigning business value, build cost, and technical feasibility ratings."
        />
        <FeatureCard
          icon={<BarChart3 className="w-6 h-6" />}
          title="Prioritization Matrix"
          description="Categorize initiatives dynamically into Quick Wins, Strategic Initiatives, Fill-Ins, or Hard Sells."
          iconBgColor="bg-cyan-50 dark:bg-cyan-950/40"
          iconTextColor="text-cyan-600 dark:text-cyan-400"
        />
        <FeatureCard
          icon={<MessageSquare className="w-6 h-6" />}
          title="AI Copilot Chat"
          description="Interactive guidance assistant providing department-specific recommendations (Marketing, Engineering, Support)."
          iconBgColor="bg-emerald-50 dark:bg-emerald-950/40"
          iconTextColor="text-emerald-600 dark:text-emerald-400"
        />
      </section>

      <Footer />
    </div>
  );
}
