import { api } from '@/lib/api';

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
  accountType?: string;
  isAdmin?: boolean;

  // Seeker fields
  education?: string;
  location?: string;
  incomeRange?: string;
  familyContext?: string;

  // Provider fields
  organizationName?: string;
  organizationType?: string;
  website?: string;
  providerRole?: string;
  providerLocation?: string;
  opportunityTypes?: string[];
}

export const profileService = {
  getProfile: async (): Promise<UserProfile> => {
    return api.get<UserProfile>('/profile');
  },

  updateProfile: async (data: Partial<UserProfile>): Promise<UserProfile> => {
    return api.put<UserProfile>('/profile', data);
  },

  saveOnboardingStep: async (data: Partial<UserProfile>): Promise<UserProfile> => {
    return api.patch<UserProfile>('/profile/onboarding', data);
  },

  completeOnboarding: async (data: Partial<UserProfile>): Promise<UserProfile> => {
    return api.post<UserProfile>('/profile/onboarding', data);
  },
};
