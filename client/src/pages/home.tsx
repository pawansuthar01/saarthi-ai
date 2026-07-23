import { ArrowRight, BadgeCheck, Briefcase, BriefcaseBusiness, GraduationCap, Landmark, Laptop, Shield, UserCheck, Zap } from 'lucide-react';
import { Link } from 'react-router-dom';
import { getAuthUser, isAuthenticated } from '@/lib/auth';
import Logo from '@/components/ui/logo';

const features = [
  {
    icon: Logo,
    title: 'Smart Profile Matching',
    detail: 'Saarthi maps your skills, experience, and interests against available opportunities in real-time, highlighting exact matches and missing criteria.',
  },
  {
    icon: Shield,
    title: 'Verified Opportunities Only',
    detail: 'Every welfare scheme, job posting, and scholarship is verified at the source. We check deadlines, application links, and eligibility criteria daily.',
  },
  {
    icon: Zap,
    title: 'Guided Conversational Flow',
    detail: 'No complicated application forms. Saarthi translates requirements into plain language and walks you through documents and submission steps.',
  },
];

const categories = [
  { icon: Landmark, title: 'Government Schemes', detail: 'State and central welfare benefits, direct subsidies, and community-specific support schemes tailored to your profile.' },
  { icon: GraduationCap, title: 'Scholarships & Grants', detail: 'Academic funding support, research fellowships, higher education grants, and skill certification support options.' },
  { icon: Briefcase, title: 'Full-Time Jobs', detail: 'Verified public sector roles, regular private enterprise opportunities, and direct recruiter openings across industries.' },
  { icon: BriefcaseBusiness, title: 'Internships & Training', detail: 'Apprenticeship placement programs, trainee positions, work-study initiatives, and industrial training pathways.' },
  { icon: Laptop, title: 'Freelance & Gigs', detail: 'Short-term technical contracts, remote creative/marketing tasks, design projects, and direct gig economy tasks.' },
  { icon: UserCheck, title: 'Direct Hiring Placements', detail: 'Fast-track placement drives, verified contract hiring, and direct employer placements with immediate team integration.' },
];

const steps = [
  { step: '01', title: 'Complete your profile', text: 'Enter your education, skills, location, and language preferences. This helps Saarthi filter opportunities that match your background.' },
  { step: '02', title: 'Review matched matches', text: 'Browse tailored recommendations. Saarthi lists the match confidence score, required documents, and why the opportunity is compatible with your profile.' },
  { step: '03', title: 'Apply with assistance', text: 'Follow step-by-step guidance to gather documents, review criteria, and submit. Receive alerts on deadlines and progress updates directly.' },
];

const faqs = [
  { q: 'How does Saarthi verify the opportunities?', a: 'Our system tracks official portal updates, verified provider uploads, and public registry notices daily. We verify details like dates, contact information, and eligibility rules before listing.' },
  { q: 'Is there a fee to apply for jobs or schemes?', a: 'No, Saarthi is completely free for seekers to search, match, and apply. Some government schemes or official tests might have standard application fees, which we mention clearly.' },
  { q: 'What languages does the assistant support?', a: 'Saarthi supports multiple regional languages, including English and Hindi, helping you understand complex government terms or recruitment requirements in plain words.' },
];

const testimonials = [
  { text: 'Found a community scholarship in under two minutes that I would have completely missed otherwise.', name: 'Priya M.', role: 'Student, Delhi' },
  { text: 'The conversational application helper helped me organize my documents and submit before the deadline.', name: 'Rahul K.', role: 'Graduate, Mumbai' },
  { text: 'Finally, an application that explains scheme rules in simple, understandable Hindi.', name: 'Sunita B.', role: 'Homemaker, Jaipur' },
];

export default function HomePage() {
  const signedIn = isAuthenticated();
  const destination = signedIn
    ? getAuthUser<{ isAdmin?: boolean }>()?.isAdmin ? '/admin' : '/chat'
    : '/auth';

  return (
    <main className="min-h-screen bg-white text-slate-900 dark:bg-[#06070d] dark:text-[#E4E4E7]">
      {/* ── Nav ── */}
      <nav className="sticky top-0 z-30 border-b border-slate-100 bg-white/95 backdrop-blur-sm dark:border-zinc-800/80 dark:bg-[#06070d]/95">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-5 sm:px-8">
          <Link to="/" className="flex items-center gap-2">
            <Logo className="h-10 w-10 object-contain" />
            <span className="font-bold tracking-tight text-slate-900 dark:text-white">Saarthi</span>
          </Link>
          <div className="flex items-center gap-3">
            <Link to={destination} className="hidden rounded-lg px-3.5 py-2 text-sm font-semibold text-slate-600 transition hover:bg-slate-50 hover:text-blue-600 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-blue-450 sm:block">
              {signedIn ? 'My workspace' : 'Sign in'}
            </Link>
            <Link to={destination} className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-blue-700 dark:bg-blue-600 dark:hover:bg-blue-700">
              {signedIn ? 'Open app' : 'Get started'}
            </Link>
          </div>
        </div>
      </nav>

      {/* ── Hero ── */}
      <section className="relative">
        <div className="mx-auto max-w-6xl px-5 pb-16 pt-16 text-center sm:px-8 lg:pt-24">
          <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-blue-200 bg-blue-50/50 px-3 py-1 text-xs font-semibold text-blue-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-blue-450">
            Verified Schemes & Jobs
          </p>
          <h1 className="mx-auto max-w-3xl text-4xl font-bold leading-tight tracking-tight text-slate-900 dark:text-white sm:text-5xl lg:text-6xl">
            Your personal guide to every{' '}
            <span className="text-blue-600 dark:text-blue-400">opportunity</span>
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-base leading-7 text-slate-600 dark:text-zinc-400 font-normal">
            Discover government schemes, local scholarships, and verified employment openings. Saarthi maps qualifications to opportunity listings and helps you navigate the application process step-by-step.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              to={destination}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-6 py-3 text-sm font-bold text-white transition hover:bg-blue-700 dark:bg-blue-600 dark:hover:bg-blue-700"
            >
              Start for free <ArrowRight className="h-4 w-4" />
            </Link>
            <span className="flex items-center gap-1.5 text-sm text-slate-500 dark:text-zinc-550">
              <BadgeCheck className="h-4 w-4 text-blue-500" /> Direct, secure login
            </span>
          </div>
        </div>
      </section>

      {/* ── Features ── */}
      <section className="border-y border-slate-100 bg-slate-50/40 dark:border-zinc-800/85 dark:bg-zinc-900/10">
        <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8">
          <div className="grid gap-8 md:grid-cols-3">
            {features.map(({ icon: Icon, title, detail }) => (
              <div key={title} className="flex flex-col gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-slate-700 dark:bg-zinc-800 dark:text-zinc-300">
                  <Icon className="h-5 w-5" />
                </div>
                <h2 className="text-base font-bold text-slate-900 dark:text-white">{title}</h2>
                <p className="text-sm leading-6 text-slate-600 dark:text-zinc-400 font-normal">{detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Categories ── */}
      <section className="mx-auto max-w-6xl px-5 py-16 sm:px-8">
        <p className="mb-2 text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">What we cover</p>
        <h2 className="mb-10 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">One unified workspace. Every opportunity.</h2>
        <div className="grid gap-5 md:grid-cols-3">
          {categories.map(({ icon: Icon, title, detail }) => (
            <div
              key={title}
              className="rounded-lg border border-slate-100 bg-white p-6 transition hover:border-slate-200 hover:bg-slate-50/30 dark:border-zinc-850 dark:bg-zinc-900/30 dark:hover:border-zinc-800 dark:hover:bg-zinc-900/50"
            >
              <Icon className="mb-4 h-6 w-6 text-blue-600 dark:text-blue-400" />
              <h3 className="font-bold text-slate-900 dark:text-white">{title}</h3>
              <p className="mt-2 text-sm leading-6 text-slate-650 dark:text-zinc-400 font-normal">{detail}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── How It Works ── */}
      <section className="border-t border-slate-100 bg-slate-50/40 dark:border-zinc-800/85 dark:bg-zinc-900/10">
        <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8">
          <p className="mb-2 text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">Process</p>
          <h2 className="mb-10 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">How Saarthi guides you</h2>
          <div className="grid gap-8 md:grid-cols-3">
            {steps.map(({ step, title, text }) => (
              <div key={step} className="flex flex-col gap-3">
                <span className="text-3xl font-extrabold text-blue-100 dark:text-zinc-800">{step}</span>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">{title}</h3>
                <p className="text-sm leading-6 text-slate-650 dark:text-zinc-400 font-normal">{text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── FAQs ── */}
      <section className="mx-auto max-w-6xl px-5 py-16 sm:px-8">
        <p className="mb-2 text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">Questions</p>
        <h2 className="mb-10 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">Frequently Asked Questions</h2>
        <div className="grid gap-6 md:grid-cols-3">
          {faqs.map(({ q, a }) => (
            <div key={q} className="flex flex-col gap-2 rounded-lg border border-slate-100 p-5 dark:border-zinc-850 dark:bg-zinc-900/20">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">{q}</h3>
              <p className="text-xs leading-5 text-slate-650 dark:text-zinc-450 font-normal">{a}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── Testimonials ── */}
      <section className="border-t border-slate-100 bg-slate-50/40 dark:border-zinc-800/85 dark:bg-zinc-900/10">
        <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8">
          <p className="mb-10 text-center text-xs font-bold uppercase tracking-widest text-blue-600 dark:text-blue-400">What people say</p>
          <div className="grid gap-5 md:grid-cols-3">
            {testimonials.map(({ text, name, role }) => (
              <div key={name} className="rounded-lg border border-slate-100 bg-white p-6 dark:border-zinc-850 dark:bg-zinc-900/30">
                <p className="text-sm leading-6 text-slate-650 dark:text-zinc-400 font-normal">"{text}"</p>
                <div className="mt-4">
                  <p className="text-sm font-bold text-slate-900 dark:text-white">{name}</p>
                  <p className="text-xs text-slate-400 dark:text-zinc-550 font-normal">{role}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── CTA ── */}
      <section className="mx-auto max-w-6xl px-5 py-16 text-center sm:px-8">
        <div className="rounded-lg bg-blue-600 px-6 py-12 dark:bg-blue-700">
          <h2 className="text-2xl font-bold text-white sm:text-3xl">Ready to discover opportunities?</h2>
          <p className="mx-auto mt-3 max-w-sm text-sm text-blue-100 font-normal">Create your dashboard and let Saarthi surface and coordinate your applications.</p>
          <Link
            to={destination}
            className="mt-7 inline-flex items-center gap-2 rounded-lg bg-white px-6 py-3 text-sm font-bold text-blue-600 transition hover:bg-slate-50"
          >
            Get started free <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="border-t border-slate-100 dark:border-zinc-850">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-6 sm:px-8">
          <div className="flex items-center gap-2">
            <Logo className="h-8 w-8 object-contain" />
            <span className="text-sm font-bold text-slate-900 dark:text-white">Saarthi</span>
          </div>
          <p className="text-xs text-slate-400 dark:text-zinc-550 font-normal">© 2026 Saarthi. Built for Bharat.</p>
        </div>
      </footer>
    </main>
  );
}
