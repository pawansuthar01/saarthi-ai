import { api } from '@/lib/api';

export interface AdminUser {
  id: string;
  name: string;
  phone: string;
  accountType: string;
  role?: string;
  isOnboarded?: boolean;
  chatCount: number;
  messageCount: number;
  joinedAt?: string;
  lastActiveAt?: string;
}

export interface AdminChat {
  id: string;
  title: string;
  description: string;
  updatedAt?: string;
  messageCount?: number;
  intent?: string;
  messages?: Array<{ id: string; sender: 'user' | 'assistant'; content: string; createdAt?: string; modelProvider?: string; modelName?: string }>;
}

export interface AdminOpportunity {
  id: string;
  title: string;
  provider: string;
  status: string;
  verified: boolean;
  location: string;
  deadline?: string;
  updatedAt?: string;
}

export interface AdminOverview {
  totals: { users: number; chats: number; messages: number; opportunities: number; activeOpportunities: number };
  topUsers: AdminUser[];
}

export type AdminProfile = Record<string, string | number | boolean | null | undefined>;
export interface AdminLog {
  id: string; userId: string; userName: string; chatId: string; status: string;
  intent: string; confidence: number; error: string; startedAt?: string; completedAt?: string;
}

export const adminService = {
  overview: () => api.get<AdminOverview>('/admin/overview'),
  users: (q = '') => api.get<AdminUser[]>(`/admin/users?q=${encodeURIComponent(q)}`),
  user: (userId: string) => api.get<AdminUser>(`/admin/users/${userId}`),
  userProfile: (userId: string) => api.get<AdminProfile>(`/admin/users/${userId}/profile`),
  userChats: (userId: string) => api.get<AdminChat[]>(`/admin/users/${userId}/chats`),
  userChat: (userId: string, chatId: string) => api.get<AdminChat>(`/admin/users/${userId}/chats/${chatId}`),
  opportunities: (q = '') => api.get<AdminOpportunity[]>(`/admin/opportunities?q=${encodeURIComponent(q)}`),
  logs: (status = '') => api.get<AdminLog[]>(`/admin/logs?status=${encodeURIComponent(status)}`),
};
