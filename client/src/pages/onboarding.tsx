import { useMemo, useState, type FormEvent } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Check } from 'lucide-react';
import Button from '@/components/ui/button';
import Input from '@/components/ui/input';
import LanguageSelect from '@/components/common/language-select';
import { DEFAULT_LANGUAGE } from '@/lib/languages';
import { getAuthUser } from '@/lib/auth';
import { useCompleteOnboarding, useSaveOnboardingStep } from '@/hooks/use-profile';

type ThemePreference = 'light' | 'dark';

type ProfileForm = {
  firstName: string;
  lastName: string;
  language: string;
  themePreference: ThemePreference;
  department: string;
  role: string;
  desiredJob: string;
  skills: string;
  about: string;
  opportunityFocus: string;
};

type AuthUser = {
  phone?: string;
};

const stepContent = [
  {
    title: 'Create your profile',
    subtitle: 'Add your basic details.',
  },
  {
    title: 'Work details',
    subtitle: 'Tell the copilot what kind of opportunity you want.',
  },
  {
    title: 'Skills and goals',
    subtitle: 'Add context for better recommendations.',
  },
  {
    title: 'Preferences',
    subtitle: 'Choose language and display preference.',
  },
];

const initialForm: ProfileForm = {
  firstName: '',
  lastName: '',
  language: DEFAULT_LANGUAGE,
  themePreference: 'light',
  department: '',
  role: '',
  desiredJob: '',
  skills: '',
  about: '',
  opportunityFocus: '',
};

export default function OnboardingPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const completeOnboarding = useCompleteOnboarding();
  const saveOnboardingStep = useSaveOnboardingStep();
  const [activeStep, setActiveStep] = useState(0);
  const [form, setForm] = useState<ProfileForm>(initialForm);

  const phone = useMemo(() => {
    const routePhone = (location.state as { phone?: string } | null)?.phone;
    const authUser = getAuthUser<AuthUser>();
    return routePhone || authUser?.phone || '';
  }, [location.state]);

  const updateField = <K extends keyof ProfileForm>(
    key: K,
    value: ProfileForm[K]
  ) => {
    setForm(prev => ({ ...prev, [key]: value }));
  };

  const canContinue =
    activeStep === 0
      ? Boolean(form.firstName.trim() && form.lastName.trim())
      : activeStep === 1
        ? Boolean(form.desiredJob.trim())
        : true;
  const isSaving = saveOnboardingStep.isPending || completeOnboarding.isPending;

  const getStepPayload = () => {
    if (activeStep === 0) {
      return {
        firstName: form.firstName,
        lastName: form.lastName,
        phone,
      };
    }
    if (activeStep === 1) {
      return {
        desiredJob: form.desiredJob,
        role: form.role,
        department: form.department,
        phone,
      };
    }
    if (activeStep === 2) {
      return {
        skills: form.skills,
        about: form.about,
        opportunityFocus: form.opportunityFocus,
        phone,
      };
    }
    return {
      language: form.language,
      themePreference: form.themePreference,
      phone,
    };
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (!canContinue) return;

    if (activeStep < stepContent.length - 1) {
      await saveOnboardingStep.mutateAsync(getStepPayload());
      setActiveStep(step => step + 1);
      return;
    }

    await completeOnboarding.mutateAsync({
      ...form,
      phone,
    });
    navigate('/chat');
  };

  const handleBack = () => {
    if (activeStep === 0) {
      navigate('/auth');
      return;
    }
    setActiveStep(step => step - 1);
  };

  return (
    <main className="flex min-h-screen justify-center bg-blue-50 px-4 pb-8 pt-16 text-blue-950 dark:bg-[#050505] dark:text-white sm:px-6 sm:pt-20">
      <section className="w-full max-w-xl bg-transparent p-0">
        <div className="mb-7">
          <h1 className="text-2xl font-bold text-blue-950 dark:text-white">
            {stepContent[activeStep].title}
          </h1>
          <p className="mt-1.5 text-sm text-blue-600 dark:text-[#A1A1AA]">
            {stepContent[activeStep].subtitle}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div key={activeStep} className="animate-slide-up-fade-in">
            {activeStep === 0 && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Input
                label="First name"
                value={form.firstName}
                onChange={event => updateField('firstName', event.target.value)}
                autoFocus
                required
              />
              <Input
                label="Last name"
                value={form.lastName}
                onChange={event => updateField('lastName', event.target.value)}
                required
              />
            </div>
            )}

            {activeStep === 1 && (
              <div className="space-y-4">
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                Desired job
                <textarea
                  value={form.desiredJob}
                  onChange={event => updateField('desiredJob', event.target.value)}
                  rows={3}
                  className="mt-1.5 w-full resize-none rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:placeholder:text-zinc-500"
                  placeholder="AI Product Manager, Data Analyst..."
                  autoFocus
                  required
                />
              </label>
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                Current role
                <textarea
                  value={form.role}
                  onChange={event => updateField('role', event.target.value)}
                  rows={2}
                  className="mt-1.5 w-full resize-none rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:placeholder:text-zinc-500"
                  placeholder="Student, Manager, Freelancer..."
                />
              </label>
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                Department
                <textarea
                  value={form.department}
                  onChange={event => updateField('department', event.target.value)}
                  rows={2}
                  className="mt-1.5 w-full resize-none rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:placeholder:text-zinc-500"
                  placeholder="Support, Sales, Operations..."
                />
              </label>
            </div>
            )}

            {activeStep === 2 && (
              <div className="space-y-4">
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                Skills
                <textarea
                  value={form.skills}
                  onChange={event => updateField('skills', event.target.value)}
                  rows={4}
                  className="mt-1.5 w-full resize-none rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:placeholder:text-zinc-500"
                  placeholder="Excel, sales, support, coding, operations..."
                  autoFocus
                />
              </label>
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                About you
                <textarea
                  value={form.about}
                  onChange={event => updateField('about', event.target.value)}
                  rows={4}
                  className="mt-1.5 w-full resize-none rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:placeholder:text-zinc-500"
                  placeholder="Tell the copilot about your work, goals, strengths, and constraints."
                />
              </label>
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                Opportunity focus
                <textarea
                  value={form.opportunityFocus}
                  onChange={event => updateField('opportunityFocus', event.target.value)}
                  rows={3}
                  className="mt-1.5 w-full resize-none rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:placeholder:text-zinc-500"
                  placeholder="Automation, analytics, support, lead generation..."
                />
              </label>
            </div>
            )}

            {activeStep === 3 && (
              <div className="space-y-4">
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                Language
                <LanguageSelect
                  value={form.language}
                  onChange={value => updateField('language', value)}
                  className="mt-1.5 w-full rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white"
                />
              </label>
              <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                Theme
                <select
                  value={form.themePreference}
                  onChange={event => updateField('themePreference', event.target.value as ThemePreference)}
                  className="mt-1.5 w-full rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white"
                >
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                </select>
              </label>
            </div>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            {activeStep > 0 && (
              <Button
                type="button"
                variant="secondary"
                onClick={handleBack}
                className="h-11 w-11 p-0"
                aria-label="Back"
              >
                <ArrowLeft className="h-5 w-5" />
              </Button>
            )}
            <Button
              type="submit"
              disabled={!canContinue || isSaving}
              className={`h-11 disabled:cursor-not-allowed disabled:opacity-60 ${
                activeStep === stepContent.length - 1 ? 'min-w-24 px-4' : 'w-11 p-0'
              }`}
              aria-label={activeStep === stepContent.length - 1 ? 'Done' : 'Next'}
            >
              {isSaving
                ? 'Saving...'
                : activeStep === stepContent.length - 1
                  ? (
                    <>
                      Done
                      <Check className="h-4 w-4" />
                    </>
                  )
                  : (
                    <ArrowRight className="h-5 w-5" />
                  )}
            </Button>
          </div>
        </form>
      </section>
    </main>
  );
}
