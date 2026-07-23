import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Check, Plus, X, Users, Sparkles } from 'lucide-react';
import Button from '@/components/ui/button';
import Input from '@/components/ui/input';
import LanguageSelect from '@/components/common/language-select';
import { DEFAULT_LANGUAGE } from '@/lib/languages';
import { STUDENT_SKILL_SUGGESTIONS } from '@/lib/skills';
import { getAuthUser, setAuthUser } from '@/lib/auth';
import { useCompleteOnboarding, useProfile, useSaveOnboardingStep } from '@/hooks/use-profile';
import { UserProfile } from '@/services/profile';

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

  // Provider onboarding fields
  organizationName: string;
  organizationType: string;
  website: string;
  providerRole: string;
  providerLocation: string;
  opportunityTypes: string[];
};

const seekerSteps = [
  {
    title: 'Create your profile',
    subtitle: 'Add your basic details and select account type.',
  },
  {
    title: 'Work details',
    subtitle: 'Tell Saarthi AI what kind of opportunity you want.',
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

const providerSteps = [
  {
    title: 'Create your profile',
    subtitle: 'Add your basic details and select account type.',
  },
  {
    title: 'Organization details',
    subtitle: 'Tell us about your organization.',
  },
  {
    title: 'Your profile',
    subtitle: 'Details about your role and location.',
  },
  {
    title: 'Opportunity types',
    subtitle: 'What kind of opportunities will you post?',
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
  organizationName: '',
  organizationType: '',
  website: '',
  providerRole: '',
  providerLocation: '',
  opportunityTypes: [],
};

const ONBOARDING_STEP_KEY = 'ai-opportunity-copilot:onboarding-step';

function profileToForm(profile: UserProfile): ProfileForm {
  return {
    firstName: profile.firstName || '',
    lastName: profile.lastName || '',
    language: profile.language || DEFAULT_LANGUAGE,
    themePreference: profile.themePreference === 'dark' ? 'dark' : 'light',
    department: profile.department || '',
    role: profile.role || '',
    desiredJob: profile.desiredJob || '',
    skills: profile.skills || '',
    about: profile.about || '',
    opportunityFocus: profile.opportunityFocus || '',
    organizationName: profile.organizationName || '',
    organizationType: profile.organizationType || '',
    website: profile.website || '',
    providerRole: profile.providerRole || '',
    providerLocation: profile.providerLocation || '',
    opportunityTypes: profile.opportunityTypes || [],
  };
}

export default function OnboardingPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const completeOnboarding = useCompleteOnboarding();
  const saveOnboardingStep = useSaveOnboardingStep();
  const { data: savedProfile } = useProfile();
  
  const [selectedType, setSelectedType] = useState<'seeker' | 'provider'>('seeker');
  const [activeStep, setActiveStep] = useState(0);
  const [form, setForm] = useState<ProfileForm>(initialForm);
  const [skillDraft, setSkillDraft] = useState('');

  useEffect(() => {
    if (!savedProfile) return;
    setForm(current => ({ ...current, ...profileToForm(savedProfile) }));
    if (savedProfile.accountType === 'seeker' || savedProfile.accountType === 'provider') {
      setSelectedType(savedProfile.accountType);
    }
  }, [savedProfile]);

  useEffect(() => {
    const stored = Number(localStorage.getItem(ONBOARDING_STEP_KEY));
    const steps = selectedType === 'provider' ? providerSteps : seekerSteps;
    setActiveStep(Number.isFinite(stored) ? Math.max(0, Math.min(stored, steps.length - 1)) : 0);
  }, [selectedType]);

  useEffect(() => {
    localStorage.setItem(ONBOARDING_STEP_KEY, String(activeStep));
  }, [activeStep]);

  const phone = useMemo(() => {
    const routePhone = (location.state as { phone?: string } | null)?.phone;
    const authUser = getAuthUser<{ phone?: string }>();
    return routePhone || authUser?.phone || '';
  }, [location.state]);

  const updateField = <K extends keyof ProfileForm>(
    key: K,
    value: ProfileForm[K]
  ) => {
    setForm(prev => ({ ...prev, [key]: value }));
  };

  const handleAccountTypeChange = (type: 'seeker' | 'provider') => {
    setSelectedType(type);
  };

  const steps = selectedType === 'provider' ? providerSteps : seekerSteps;

  const canContinue =
    activeStep === 0
      ? Boolean(form.firstName.trim() && form.lastName.trim() && selectedType)
      : selectedType === 'provider'
        ? activeStep === 1
          ? Boolean(form.organizationName.trim() && form.organizationType)
          : activeStep === 2
            ? Boolean(form.providerRole.trim())
            : activeStep === 3
              ? form.opportunityTypes.length > 0
              : true
        : activeStep === 1
          ? Boolean(form.desiredJob.trim())
          : true;

  const isSaving = saveOnboardingStep.isPending || completeOnboarding.isPending;
  const totalSteps = steps.length;
  const progressPercent = selectedType ? Math.round(((activeStep + 1) / totalSteps) * 100) : 0;

  const skills = useMemo(
    () => form.skills.split(',').map(skill => skill.trim()).filter(Boolean),
    [form.skills]
  );

  const setSkills = (nextSkills: string[]) => {
    const uniqueSkills = Array.from(new Set(nextSkills.map(skill => skill.trim()).filter(Boolean)));
    updateField('skills', uniqueSkills.join(', '));
  };

  const addSkill = (skill: string) => {
    const cleanSkill = skill.trim();
    if (!cleanSkill) return;
    setSkills([...skills, cleanSkill]);
    setSkillDraft('');
  };

  const removeSkill = (skill: string) => {
    setSkills(skills.filter(item => item !== skill));
  };

  const applySavedProfile = (profile: UserProfile) => {
    setForm(current => ({ ...current, ...profileToForm(profile) }));
  };

  const filteredSkillSuggestions = useMemo(() => {
    const query = skillDraft.trim().toLowerCase();
    const selected = new Set(skills.map(skill => skill.toLowerCase()));
    const available = STUDENT_SKILL_SUGGESTIONS.filter(skill => !selected.has(skill.toLowerCase()));

    if (!query) return available.slice(0, 24);

    const startsWith = available.filter(skill => skill.toLowerCase().startsWith(query));
    const includes = available.filter(skill => !skill.toLowerCase().startsWith(query) && skill.toLowerCase().includes(query));
    return [...startsWith, ...includes].slice(0, 24);
  }, [skillDraft, skills]);

  const getStepPayload = () => {
    if (activeStep === 0) {
      return {
        firstName: form.firstName,
        lastName: form.lastName,
        accountType: selectedType,
        phone,
      };
    }

    if (selectedType === 'provider') {
      if (activeStep === 1) {
        return {
          organizationName: form.organizationName,
          organizationType: form.organizationType,
          phone,
        };
      }
      if (activeStep === 2) {
        return {
          providerRole: form.providerRole,
          providerLocation: form.providerLocation,
          website: form.website,
          phone,
        };
      }
      if (activeStep === 3) {
        return {
          opportunityTypes: form.opportunityTypes,
          phone,
        };
      }
    } else {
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

    if (activeStep < totalSteps - 1) {
      const saved = await saveOnboardingStep.mutateAsync(getStepPayload());
      applySavedProfile(saved);
      setActiveStep(step => step + 1);
      return;
    }

    const completed = await completeOnboarding.mutateAsync({
      ...form,
      accountType: selectedType,
      phone,
    });
    applySavedProfile(completed);
    localStorage.removeItem(ONBOARDING_STEP_KEY);
    const authUser = getAuthUser<{ name?: string; isNewUser?: boolean }>();
    if (authUser) {
      setAuthUser({
        ...authUser,
        name: `${form.firstName} ${form.lastName}`.trim() || authUser.name,
        isNewUser: false,
      });
    }
    navigate('/chat');
  };

  const handleBack = () => {
    if (activeStep === 0) {
      navigate('/');
      return;
    }
    setActiveStep(step => step - 1);
  };

  const toggleOpportunityType = (type: string) => {
    const active = form.opportunityTypes.includes(type);
    if (active) {
      updateField('opportunityTypes', form.opportunityTypes.filter(t => t !== type));
    } else {
      updateField('opportunityTypes', [...form.opportunityTypes, type]);
    }
  };

  return (
    <main className="flex min-h-screen justify-center bg-blue-50 px-4 pb-8 pt-16 text-blue-950 dark:bg-[#050505] dark:text-white sm:px-6 sm:pt-20">
      <section className="w-full max-w-xl bg-transparent p-0">
        <div className="mb-7">
          <div className="mb-5">
            <div className="mb-2 flex items-center justify-between text-xs font-semibold text-blue-600 dark:text-[#A1A1AA]">
              <span>Setup progress ({selectedType === 'provider' ? 'Recruiter' : 'Seeker'})</span>
              <span>{progressPercent}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-blue-100 dark:bg-[rgba(255,255,255,0.08)]" aria-label={`Onboarding progress ${progressPercent}%`}>
              <div
                className={`h-full rounded-full transition-all duration-300 ${selectedType === 'provider' ? 'bg-purple-600 dark:bg-[#8B5CF6]' : 'bg-blue-600 dark:bg-[#3B82F6]'}`}
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          </div>
          <h1 className="text-2xl font-bold text-blue-950 dark:text-white">
            {steps[activeStep].title}
          </h1>
          <p className="mt-1.5 text-sm text-blue-600 dark:text-[#A1A1AA]">
            {steps[activeStep].subtitle}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div key={activeStep} className="animate-slide-up-fade-in">
            {activeStep === 0 && (
              <div className="space-y-5">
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

                <div className="block text-sm font-semibold text-blue-900 dark:text-zinc-300">
                  Account Type
                  <div className="mt-2.5 grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div
                      onClick={() => handleAccountTypeChange('seeker')}
                      className={`group relative flex flex-col justify-between rounded-xl border p-4 cursor-pointer transition ${
                        selectedType === 'seeker'
                          ? 'border-blue-600 bg-blue-50/50 dark:border-[#3B82F6] dark:bg-blue-900/10'
                          : 'border-blue-100 bg-white hover:border-blue-300 dark:border-zinc-800 dark:bg-zinc-900'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between">
                          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-100 text-blue-600 dark:bg-blue-900/20 dark:text-[#3B82F6] group-hover:scale-105 transition duration-300">
                            <Sparkles className="h-4.5 w-4.5" />
                          </div>
                          <div className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border transition ${
                            selectedType === 'seeker' ? 'border-blue-600 bg-blue-600 text-white dark:border-[#3B82F6] dark:bg-[#3B82F6]' : 'border-blue-300'
                          }`}>
                            {selectedType === 'seeker' && <div className="h-1.5 w-1.5 rounded-full bg-white" />}
                          </div>
                        </div>
                        <h4 className="mt-3 text-sm font-bold text-blue-950 dark:text-white">
                          Opportunity Seeker
                        </h4>
                        <p className="mt-1 text-xs text-blue-500 dark:text-[#A1A1AA]">
                          Discover personalized jobs, internships & scholarships.
                        </p>
                      </div>
                    </div>

                    <div
                      onClick={() => handleAccountTypeChange('provider')}
                      className={`group relative flex flex-col justify-between rounded-xl border p-4 cursor-pointer transition ${
                        selectedType === 'provider'
                          ? 'border-purple-600 bg-purple-50/50 dark:border-[#8B5CF6] dark:bg-purple-900/10'
                          : 'border-blue-100 bg-white hover:border-blue-300 dark:border-zinc-800 dark:bg-zinc-900'
                      }`}
                    >
                      <div>
                        <div className="flex items-center justify-between">
                          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-purple-100 text-purple-600 dark:bg-purple-900/20 dark:text-purple-400 group-hover:scale-105 transition duration-300">
                            <Users className="h-4.5 w-4.5" />
                          </div>
                          <div className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border transition ${
                            selectedType === 'provider' ? 'border-purple-600 bg-purple-600 text-white dark:border-[#8B5CF6] dark:bg-[#8B5CF6]' : 'border-blue-300'
                          }`}>
                            {selectedType === 'provider' && <div className="h-1.5 w-1.5 rounded-full bg-white" />}
                          </div>
                        </div>
                        <h4 className="mt-3 text-sm font-bold text-blue-950 dark:text-white">
                          Opportunity Provider
                        </h4>
                        <p className="mt-1 text-xs text-blue-500 dark:text-[#A1A1AA]">
                          Post opportunities and recruit verified candidates.
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Seeker Steps */}
            {selectedType === 'seeker' && activeStep > 0 && (
              <>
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
                    <div className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                      Skills
                      <div className="mt-1.5 rounded-xl border border-blue-100 bg-white p-2.5 transition focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900">
                        <div className="mb-2 flex min-h-9 flex-wrap gap-2">
                          {skills.map(skill => (
                            <button
                              key={skill}
                              type="button"
                              onClick={() => removeSkill(skill)}
                              className="inline-flex items-center gap-1.5 rounded-full bg-blue-100 px-3 py-1.5 text-xs font-semibold text-blue-700 transition hover:bg-blue-200 dark:bg-[rgba(59,130,246,0.18)] dark:text-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.28)]"
                              title="Remove skill"
                            >
                              {skill}
                              <X className="h-3 w-3" />
                            </button>
                          ))}
                          {skills.length === 0 && (
                            <span className="px-1 py-1.5 text-xs text-blue-400 dark:text-zinc-500">
                              Add skills as chips. Click a chip to remove it.
                            </span>
                          )}
                        </div>
                        <div className="flex gap-2">
                          <input
                            value={skillDraft}
                            onChange={event => setSkillDraft(event.target.value)}
                            onKeyDown={event => {
                              if (event.key === 'Enter' || event.key === ',') {
                                event.preventDefault();
                                addSkill(skillDraft);
                              }
                            }}
                            className="min-w-0 flex-1 bg-transparent px-1 py-2 text-sm text-blue-950 outline-none dark:text-white dark:placeholder:text-zinc-500"
                            placeholder="Type a skill and press Enter"
                            autoFocus
                          />
                          <button
                            type="button"
                            onClick={() => addSkill(skillDraft)}
                            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-blue-600 text-white transition hover:bg-blue-700 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                            aria-label="Add skill"
                          >
                            <Plus className="h-4 w-4" />
                          </button>
                        </div>
                      </div>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {skillDraft.trim() && !skills.some(skill => skill.toLowerCase() === skillDraft.trim().toLowerCase()) && (
                          <button
                            type="button"
                            onClick={() => addSkill(skillDraft)}
                            className="rounded-full border border-blue-600 bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-blue-700 dark:border-[#3B82F6] dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                          >
                            Add "{skillDraft.trim()}"
                          </button>
                        )}
                        {filteredSkillSuggestions.map(skill => (
                          <button
                            key={skill}
                            type="button"
                            onClick={() => addSkill(skill)}
                            className="rounded-full border border-blue-100 bg-white px-3 py-1.5 text-xs font-semibold text-blue-600 transition hover:border-blue-300 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:text-white"
                          >
                            {skill}
                          </button>
                        ))}
                      </div>
                    </div>
                    <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                      About you
                      <textarea
                        value={form.about}
                        onChange={event => updateField('about', event.target.value)}
                        rows={4}
                        className="mt-1.5 w-full resize-none rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:placeholder:text-zinc-500"
                        placeholder="Tell Saarthi AI about your work, goals, strengths, and constraints."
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
              </>
            )}

            {/* Provider Steps */}
            {selectedType === 'provider' && activeStep > 0 && (
              <>
                {activeStep === 1 && (
                  <div className="space-y-4">
                    <Input
                      label="Organization Name"
                      value={form.organizationName}
                      onChange={event => updateField('organizationName', event.target.value)}
                      placeholder="e.g. Google, TechCorp, Saarthi AI"
                      autoFocus
                      required
                    />
                    <label className="block text-sm font-medium text-blue-900 dark:text-zinc-300">
                      Organization Type
                      <select
                        value={form.organizationType}
                        onChange={event => updateField('organizationType', event.target.value)}
                        className="mt-1.5 w-full rounded-lg border border-blue-100 bg-white px-3 py-2.5 text-sm text-blue-950 outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-white"
                        required
                      >
                        <option value="">Select type</option>
                        <option value="Company">Company</option>
                        <option value="Institution">Academic Institution</option>
                        <option value="Government">Government Department</option>
                        <option value="NGO">NGO / Non-Profit</option>
                        <option value="Freelancer">Freelance / Individual Project</option>
                        <option value="Startup">Startup</option>
                        <option value="Agency">Agency / Consulting</option>
                      </select>
                    </label>
                  </div>
                )}

                {activeStep === 2 && (
                  <div className="space-y-4">
                    <Input
                      label="Your Role / Title"
                      value={form.providerRole}
                      onChange={event => updateField('providerRole', event.target.value)}
                      placeholder="e.g. HR Lead, Talent Partner"
                      autoFocus
                      required
                    />
                    <Input
                      label="Headquarters / Location"
                      value={form.providerLocation}
                      onChange={event => updateField('providerLocation', event.target.value)}
                      placeholder="e.g. New Delhi, Remote"
                    />
                    <Input
                      label="Website URL (optional)"
                      value={form.website}
                      onChange={event => updateField('website', event.target.value)}
                      placeholder="e.g. https://google.com"
                    />
                  </div>
                )}

                {activeStep === 3 && (
                  <div className="space-y-4">
                    <span className="block text-sm font-semibold text-blue-900 dark:text-zinc-300">
                      Select all opportunity types you plan to post:
                    </span>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {(form.organizationType === 'Freelancer'
                        ? ['Freelance Projects', 'Contract Work', 'Consulting Gigs', 'Hourly Projects', 'Remote Gigs']
                        : ['Jobs', 'Internships', 'Hackathons', 'Scholarships', 'Government Schemes']
                      ).map(type => {
                        const isChecked = form.opportunityTypes.includes(type);
                        return (
                          <div
                            key={type}
                            onClick={() => toggleOpportunityType(type)}
                            className={`flex items-center gap-3 rounded-xl border p-4 cursor-pointer transition ${
                              isChecked
                                ? 'border-purple-600 bg-purple-50/50 dark:border-[#8B5CF6] dark:bg-purple-900/10'
                                : 'border-blue-100 bg-white hover:border-blue-300 dark:border-zinc-800 dark:bg-zinc-900'
                            }`}
                          >
                            <div className={`flex h-5 w-5 shrink-0 items-center justify-center rounded border transition ${
                              isChecked ? 'border-purple-600 bg-purple-600 text-white dark:border-[#8B5CF6] dark:bg-[#8B5CF6]' : 'border-blue-300'
                            }`}>
                              {isChecked && <Check className="h-3 w-3" />}
                            </div>
                            <span className="text-sm font-medium">{type}</span>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </>
            )}

            {/* Shared Preference Step */}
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
            <Button
              type="button"
              variant="secondary"
              onClick={handleBack}
              className="h-11 w-11 p-0"
              aria-label="Back"
            >
              <ArrowLeft className="h-5 w-5" />
            </Button>
            <Button
              type="submit"
              disabled={!canContinue || isSaving}
              className={`h-11 disabled:cursor-not-allowed disabled:opacity-60 ${
                activeStep === totalSteps - 1 ? 'min-w-24 px-4' : 'w-11 p-0'
              } ${selectedType === 'provider' ? 'bg-purple-600 hover:bg-purple-700 dark:bg-[#8B5CF6] dark:hover:bg-[#7C3AED]' : ''}`}
              aria-label={activeStep === totalSteps - 1 ? 'Done' : 'Next'}
            >
              {isSaving
                ? 'Saving...'
                : activeStep === totalSteps - 1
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
