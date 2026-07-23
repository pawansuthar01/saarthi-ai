import { api } from '@/lib/api';

export interface Opportunity {
  id: string;
  title: string;
  category: string;
  description: string;
  eligibility: string;
  requiredDocuments: string[];
  officialApplyUrl: string;
  officialWebsiteUrl: string;
  sourceName: string;
  sourceUrl: string;
  lastVerifiedAt: string;
  deadline?: string | null;
  location?: string | null;
  meta: Record<string, string>;
}

export async function getOpportunities(params: { q?: string; category?: string; limit?: number } = {}) {
  const search = new URLSearchParams();
  if (params.q) search.set('q', params.q);
  if (params.category) search.set('category', params.category);
  if (params.limit) search.set('limit', String(params.limit));
  const query = search.toString();
  return api.get<Opportunity[]>(`/opportunities${query ? `?${query}` : ''}`);
}
