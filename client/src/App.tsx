import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@/providers/theme-provider';
import { queryClient } from '@/lib/query-client';
import { ProtectedRoute, PublicOnlyRoute } from '@/components/auth/protected-route';
import Layout from '@/layouts/root-layout';
import HomePage from '@/pages/home';
import RegisterPage from '@/pages/auth';
import OnboardingPage from '@/pages/onboarding';
import ChatPage from '@/pages/chat';
import OpportunitiesPage from '@/pages/opportunities';
import SavedPage from '@/pages/saved';
import MyOpportunities from '@/pages/my-opportunities';
import Candidates from '@/pages/candidates';
import Applications from '@/pages/applications';

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/auth" element={<PublicOnlyRoute><RegisterPage /></PublicOnlyRoute>} />
            <Route path="/onboarding" element={<ProtectedRoute><OnboardingPage /></ProtectedRoute>} />

            <Route path="/" element={<HomePage />} />
            <Route path="/chat" element={<ProtectedRoute><Layout><ChatPage /></Layout></ProtectedRoute>} />
            <Route path="/chat/:id" element={<ProtectedRoute><Layout><ChatPage /></Layout></ProtectedRoute>} />
            <Route path="/opportunities" element={<ProtectedRoute><Layout><OpportunitiesPage /></Layout></ProtectedRoute>} />
            <Route path="/saved" element={<ProtectedRoute><Layout><SavedPage /></Layout></ProtectedRoute>} />

            <Route path="/my-opportunities" element={<ProtectedRoute><Layout><MyOpportunities /></Layout></ProtectedRoute>} />
            <Route path="/candidates" element={<ProtectedRoute><Layout><Candidates /></Layout></ProtectedRoute>} />
            <Route path="/applications" element={<ProtectedRoute><Layout><Applications /></Layout></ProtectedRoute>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
