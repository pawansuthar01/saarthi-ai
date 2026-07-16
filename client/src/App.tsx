import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from '@/providers/theme-provider';
import { queryClient } from '@/lib/query-client';
import Layout from '@/layouts/root-layout';
import Home from '@/pages/home';
import RegisterPage from '@/pages/auth';
import OnboardingPage from '@/pages/onboarding';
import ChatPage from '@/pages/chat';
import OpportunitiesPage from '@/pages/opportunities';
import SavedPage from '@/pages/saved';

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/auth" element={<RegisterPage />} />
            <Route path="/onboarding" element={<OnboardingPage />} />

            <Route path="/" element={<Layout><Home /></Layout>} />
            <Route path="/chat" element={<Layout><ChatPage /></Layout>} />
            <Route path="/chat/:id" element={<Layout><ChatPage /></Layout>} />
            <Route path="/opportunities" element={<Layout><OpportunitiesPage /></Layout>} />
            <Route path="/saved" element={<Layout><SavedPage /></Layout>} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
