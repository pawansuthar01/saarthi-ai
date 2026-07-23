import React, { useState, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import ChatSidebar from '@/components/chat/chat-sidebar';
import { useProfile } from '@/hooks/use-profile';
import { chatService, ChatSession } from '@/services/chat';

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const navigate = useNavigate();
  const { id: activeSessionId = null } = useParams<{ id: string }>();
  const { data: profile = null, isLoading: isProfileLoading } = useProfile();
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  const { data: sessions = [], isLoading: isChatsLoading } = useQuery<ChatSession[]>({
    queryKey: ['chats', profile?.id, profile?.accountType],
    queryFn: async () => {
      try {
        const chats = await chatService.getChats(100);
        return chats || [];
      } catch (err) {
        console.error('Failed to fetch chats:', err);
        return [];
      }
    },
  });

  const handleSelectSession = useCallback((id: string) => {
    navigate(`/chat/${id}`);
    setIsMobileSidebarOpen(false);
  }, [navigate]);

  const handleNewChat = useCallback(() => {
    navigate('/chat');
    setIsMobileSidebarOpen(false);
  }, [navigate]);

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-white dark:bg-[#050505]">
      {isMobileSidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 backdrop-blur-sm md:hidden"
          onClick={() => setIsMobileSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <div
        className={`
          fixed inset-y-0 left-0 z-40 flex flex-col
          transition-transform duration-300 ease-in-out
          md:relative md:translate-x-0 md:z-auto
          ${isMobileSidebarOpen ? 'translate-x-0' : '-translate-x-full'}
        `}
      >
        <ChatSidebar
          key={`${profile?.id || 'anonymous'}:${profile?.accountType || 'unknown'}`}
          sessions={sessions}
          activeSessionId={activeSessionId}
          onSelectSession={handleSelectSession}
          onNewChat={handleNewChat}
          profile={profile}
          isProfileLoading={isProfileLoading}
          isChatsLoading={isChatsLoading}
          onMobileClose={() => setIsMobileSidebarOpen(false)}
        />
      </div>

      <div className="flex-1 overflow-y-auto h-full flex flex-col min-w-0 bg-blue-50/20 dark:bg-[#050505]">
        <div className="flex items-center gap-3 border-b border-blue-100 bg-white px-4 py-3 md:hidden dark:border-zinc-800 dark:bg-[#050505] shrink-0">
          <button
            type="button"
            onClick={() => setIsMobileSidebarOpen(true)}
            className="rounded-lg p-1.5 text-blue-700 hover:bg-blue-50 dark:text-zinc-300 dark:hover:bg-zinc-800"
            aria-label="Open sidebar"
          >
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="2">
              <line x1="3" y1="6" x2="21" y2="6" />
              <line x1="3" y1="12" x2="21" y2="12" />
              <line x1="3" y1="18" x2="21" y2="18" />
            </svg>
          </button>
          <span className="text-sm font-bold text-blue-950 dark:text-white">Saarthi AI</span>
        </div>

        {children}
      </div>
    </div>
  );
}
