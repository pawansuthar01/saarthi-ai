import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { profileService, UserProfile } from '../services/profile';

export const profileQueryKey = ['profile'];

export function useProfile(enabled = true) {
  return useQuery({
    queryKey: profileQueryKey,
    queryFn: profileService.getProfile,
    enabled,
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: Partial<UserProfile>) => profileService.updateProfile(data),
    onSuccess: (profile, variables) => {
      queryClient.setQueryData(profileQueryKey, profile);
      if (variables.accountType) {
        queryClient.removeQueries({ queryKey: ['chats'] });
        queryClient.removeQueries({ queryKey: ['seeker-feed'] });
        queryClient.removeQueries({ queryKey: ['provider'] });
        queryClient.removeQueries({ queryKey: ['opportunities'] });
      }
    },
  });
}

export function useCompleteOnboarding() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: Partial<UserProfile>) => profileService.completeOnboarding(data),
    onSuccess: (profile) => {
      queryClient.setQueryData(profileQueryKey, profile);
    },
  });
}

export function useSaveOnboardingStep() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: Partial<UserProfile>) => profileService.saveOnboardingStep(data),
    onSuccess: (profile) => {
      queryClient.setQueryData(profileQueryKey, profile);
    },
  });
}
