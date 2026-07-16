import { api } from '@/lib/api';
import { DEFAULT_LANGUAGE } from '@/lib/languages';

export interface UserProfile {
  id: string;
  name: string;
  firstName: string;
  lastName: string;
  phone: string;
  email: string;
  avatar: string;
  role: string;
  desiredJob: string;
  skills: string;
  about: string;
  language: string;
  themePreference: 'light' | 'dark';
  department: string;
  opportunityFocus: string;
  joinedAt: string;
}

const MOCK_PROFILE: UserProfile = {
  id: 'usr_1',
  name: 'Pawan Kumar',
  firstName: 'Pawan',
  lastName: 'Kumar',
  phone: '9876543210',
  email: '',
  avatar: '',
  role: 'AI Innovation Director',
  desiredJob: 'AI Product Manager',
  skills: 'Operations, automation, customer support, workflow analysis',
  about: 'I want to discover practical AI opportunities based on my skills and work goals.',
  language: DEFAULT_LANGUAGE,
  themePreference: 'light',
  department: 'Operations',
  opportunityFocus: 'Automation and customer support',
  joinedAt: 'January 2026'
};

const PROFILE_STORAGE_KEY = 'ai-opportunity-copilot:profile';

function readStoredProfile(): UserProfile {
  if (typeof window === 'undefined') return MOCK_PROFILE;

  const stored = localStorage.getItem(PROFILE_STORAGE_KEY);
  if (!stored) {
    localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(MOCK_PROFILE));
    return MOCK_PROFILE;
  }

  try {
    const parsed = JSON.parse(stored);
    const firstName = parsed?.firstName || parsed?.name?.split(' ')?.[0] || MOCK_PROFILE.firstName;
    const lastName = parsed?.lastName || parsed?.name?.split(' ')?.slice(1).join(' ') || MOCK_PROFILE.lastName;
    return {
      ...MOCK_PROFILE,
      ...parsed,
      firstName,
      lastName,
      name: `${firstName} ${lastName}`.trim() || 'Pawan Kumar',
      phone: parsed?.phone || MOCK_PROFILE.phone,
      language: parsed?.language || DEFAULT_LANGUAGE,
    };
  } catch {
    return MOCK_PROFILE;
  }
}

function writeStoredProfile(profile: UserProfile) {
  if (typeof window !== 'undefined') {
    localStorage.setItem(PROFILE_STORAGE_KEY, JSON.stringify(profile));
  }
}

function mergeProfileData(data: Partial<UserProfile>): UserProfile {
  const current = readStoredProfile();
  const firstName = data.firstName || current.firstName;
  const lastName = data.lastName || current.lastName;
  return {
    ...current,
    ...data,
    firstName,
    lastName,
    name: `${firstName} ${lastName}`.trim() || current.name,
    language: data.language || current.language || DEFAULT_LANGUAGE,
  };
}

export const profileService = {
  getProfile: async (): Promise<UserProfile> => {
    try {
      const profile = await api.get<UserProfile>('/profile');
      const firstName = profile?.firstName || profile?.name?.split(' ')?.[0] || MOCK_PROFILE.firstName;
      const lastName = profile?.lastName || profile?.name?.split(' ')?.slice(1).join(' ') || MOCK_PROFILE.lastName;
      return {
        ...MOCK_PROFILE,
        ...profile,
        firstName,
        lastName,
        name: `${firstName} ${lastName}`.trim() || 'Pawan Kumar',
        phone: profile?.phone || MOCK_PROFILE.phone,
        language: profile?.language || DEFAULT_LANGUAGE,
      };
    } catch {
      return readStoredProfile();
    }
  },

  updateProfile: async (data: Partial<UserProfile>): Promise<UserProfile> => {
    const normalized = mergeProfileData(data);
    try {
      return await api.put<UserProfile>('/profile', normalized);
    } catch {
      writeStoredProfile(normalized);
      return normalized;
    }
  },

  saveOnboardingStep: async (data: Partial<UserProfile>): Promise<UserProfile> => {
    const normalized = mergeProfileData(data);
    try {
      return await api.patch<UserProfile>('/profile/onboarding', normalized);
    } catch {
      writeStoredProfile(normalized);
      return normalized;
    }
  },

  completeOnboarding: async (data: Partial<UserProfile>): Promise<UserProfile> => {
    const normalized = mergeProfileData(data);
    try {
      return await api.post<UserProfile>('/profile/onboarding', normalized);
    } catch {
      writeStoredProfile(normalized);
      return normalized;
    }
  }
};
