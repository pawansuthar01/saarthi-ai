import { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  Calendar,
  Camera,
  Save,
  X,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Settings,
  Sun,
  User,
  Search,
  Bookmark,
  Briefcase,
  FolderOpen,
  Users,
  Check,
  ShieldCheck,
} from 'lucide-react';
import { ChatSession } from '@/services/chat';
import { UserProfile } from '@/services/profile';
import { useTheme } from '@/providers/theme-provider';
import { useUpdateProfile } from '@/hooks/use-profile';
import { clearAuth } from '@/lib/auth';
import { api } from '@/lib/api';
import LanguageSelect from '../common/language-select';
import Skeleton from '@/components/ui/skeleton';

interface ChatSidebarProps {
  sessions: ChatSession[];
  activeSessionId: string | null;
  onSelectSession: (id: string) => void;
  onNewChat: () => void;
  profile: UserProfile | null;
  isProfileLoading?: boolean;
  isChatsLoading?: boolean;
  hasMoreChats?: boolean;
  isMoreChatsLoading?: boolean;
  onShowMoreChats?: () => void;
  onMobileClose?: () => void;
}

export default function ChatSidebar({
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  profile,
  isProfileLoading = false,
  isChatsLoading = false,
  hasMoreChats = false,
  isMoreChatsLoading = false,
  onShowMoreChats,
  onMobileClose
}: ChatSidebarProps) {
  const navigate = useNavigate();
  const sidebarRef = useRef<HTMLElement | null>(null);
  const avatarInputRef = useRef<HTMLInputElement | null>(null);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isCollapsed, setIsCollapsed] = useState(false);
  const getNavButtonClass = (path: string) => {
    const isActive = window.location.pathname === path;
    const base = "flex items-center transition font-semibold rounded-lg text-blue-900 dark:text-[#A1A1AA] hover:bg-blue-50 dark:hover:bg-[rgba(255,255,255,0.04)] dark:hover:text-[#FFFFFF]";
    const active = "bg-blue-100 text-blue-950 dark:bg-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF]";

    if (isCollapsed) {
      return `${base} flex-1 justify-center p-2.5 ${isActive ? active : ''}`;
    }
    return `${base} w-full gap-3 px-3 py-2 text-sm justify-start ${isActive ? active : ''}`;
  };

  const [activeModal, setActiveModal] = useState<'profile' | 'setting' | null>(null);
  const [activeChatFilter, setActiveChatFilter] = useState('All');
  const [isEditingProfile, setIsEditingProfile] = useState(false);
  const [profileDraft, setProfileDraft] = useState<Partial<UserProfile>>({});
  const { theme, toggleTheme } = useTheme();
  const updateProfile = useUpdateProfile();
  const initials = (profile?.name || 'Pawan Kumar')
    .split(' ')
    .map(part => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
  const getChatStatus = (title: string) => {
    const text = title.toLowerCase();
    if (profile?.accountType === 'provider') {
      if (text.includes('create') || text.includes('post') || text.includes('new opportunity') || text.includes('new job') || text.includes('draft') || text.includes('new chat')) return 'Create';
      if (text.includes('update') || text.includes('edit') || text.includes('change') || text.includes('salary') || text.includes('skill')) return 'Update';
      if (text.includes('find') || text.includes('search') || text.includes('candidate') || text.includes('match') || text.includes('compare')) return 'Find';
      return 'Other';
    } else {
      if (text.includes('plan') || text.includes('roadmap')) return 'Plan';
      if (text.includes('saved')) return 'Saved';
      if (text.includes('research') || text.includes('spec')) return 'Research';
      if (text === 'new chat') return 'Draft';
      return 'Idea';
    }
  };
  const chatFilters = profile?.accountType === 'provider'
    ? ['All', 'Create', 'Update', 'Find', 'Other']
    : ['All', 'Idea', 'Plan', 'Research', 'Saved', 'Draft'];
  const getChatDescription = (session: ChatSession) => {
    if (session.description) return session.description;
    return session.title === 'New Chat' ? 'No message sent yet' : '';
  };
  const getDateGroup = (dateValue: string) => {
    const date = new Date(dateValue);
    const now = new Date();
    const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const startOfYesterday = new Date(startOfToday);
    startOfYesterday.setDate(startOfYesterday.getDate() - 1);
    const startOfMonth = new Date(now.getFullYear(), now.getMonth(), 1);

    if (date >= startOfToday) return 'Today';
    if (date >= startOfYesterday && date < startOfToday) return 'Yesterday';
    if (date >= startOfMonth) return 'This month';
    return 'Older';
  };
  const groupedSessions = useMemo(() => {
    const filtered = activeChatFilter === 'All'
      ? sessions
      : sessions.filter(session => getChatStatus(session.title) === activeChatFilter);
    const groups = ['Today', 'Yesterday', 'This month', 'Older'];
    return groups
      .map(label => ({
        label,
        chats: filtered.filter(session => getDateGroup(session.updatedAt || session.createdAt) === label),
      }))
      .filter(group => group.chats.length > 0);
  }, [activeChatFilter, sessions]);
  const collapsedGroupedSessions = useMemo(() => {
    const groups = ['Today', 'Yesterday', 'This month', 'Older'];
    return groups
      .map(label => ({
        label,
        chats: sessions.filter(session => getDateGroup(session.updatedAt || session.createdAt) === label),
      }))
      .filter(group => group.chats.length > 0);
  }, [sessions]);

  useEffect(() => {
    const syncModalFromHash = () => {
      const hash = window.location.hash.replace('#', '');
      if (hash === 'profile' || hash === 'setting') {
        setActiveModal(hash);
        setIsMenuOpen(false);
        return;
      }
      setActiveModal(null);
    };

    syncModalFromHash();
    window.addEventListener('hashchange', syncModalFromHash);
    return () => window.removeEventListener('hashchange', syncModalFromHash);
  }, []);

  useEffect(() => {
    if (!chatFilters.includes(activeChatFilter)) {
      setActiveChatFilter('All');
    }
  }, [profile?.accountType]);

  useEffect(() => {
    const closeMenuOnOutsideClick = (event: PointerEvent) => {
      if (!isMenuOpen) return;
      if (sidebarRef.current?.contains(event.target as Node)) return;
      setIsMenuOpen(false);
    };

    document.addEventListener('pointerdown', closeMenuOnOutsideClick);
    return () => document.removeEventListener('pointerdown', closeMenuOnOutsideClick);
  }, [isMenuOpen]);

  useEffect(() => {
    if (!profile) return;
    setProfileDraft({
      firstName: profile.firstName,
      lastName: profile.lastName,
      phone: profile.phone,
      avatar: profile.avatar,
      role: profile.role,
      desiredJob: profile.desiredJob,
      skills: profile.skills,
      about: profile.about,
      language: profile.language,
      themePreference: profile.themePreference,
      department: profile.department,
      opportunityFocus: profile.opportunityFocus,
      accountType: profile.accountType,
      organizationName: profile.organizationName,
      organizationType: profile.organizationType,
      website: profile.website,
      providerRole: profile.providerRole,
      providerLocation: profile.providerLocation,
      opportunityTypes: profile.opportunityTypes,
    });
  }, [profile]);

  const openModal = (modal: 'profile' | 'setting') => {
    setIsMenuOpen(false);
    setActiveModal(modal);
    window.location.hash = modal;
  };

  const closeModal = () => {
    setActiveModal(null);
    if (window.location.hash === '#profile' || window.location.hash === '#setting') {
      window.history.pushState('', document.title, window.location.pathname + window.location.search);
    }
  };

  const updateDraft = (key: keyof UserProfile, value: string) => {
    setProfileDraft(prev => ({ ...prev, [key]: value }));
  };

  const saveProfile = async () => {
    await updateProfile.mutateAsync(profileDraft);
    setIsEditingProfile(false);
  };

  const handleAvatarUpload = (file: File | null) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        updateDraft('avatar', reader.result);
      }
    };
    reader.readAsDataURL(file);
  };

  const handleSignOut = () => {
    clearAuth();
    setIsMenuOpen(false);
    closeModal();
    navigate('/auth', { replace: true });
  };

  return (
    <>
      <aside
        ref={sidebarRef}
        className={`bg-blue-50 border-r border-blue-100 text-blue-950 flex flex-col h-full shrink-0 overflow-visible transition-[width] duration-200 dark:bg-[rgba(20,20,20,0.55)] dark:border-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF] dark:backdrop-blur-xl ${isCollapsed ? 'w-72 md:w-48' : 'w-72'
          }`}
      >
        <div className={`flex items-center ${isCollapsed ? 'justify-center p-3' : 'justify-between p-3'}`}>
          {!isCollapsed && (
            <div className="flex items-center gap-2 text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">
              <Menu className="h-4 w-4" />
              Chats
            </div>
          )}
          <button
            type="button"
            onClick={() => {
              if (window.innerWidth < 768) {
                onMobileClose?.();
              } else {
                setIsCollapsed(prev => !prev);
              }
              setIsMenuOpen(false);
            }}
            className="inline-flex rounded-lg p-2 text-blue-700 hover:bg-white hover:text-blue-950 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-[#FFFFFF]"
            title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {isCollapsed ? <PanelLeftOpen className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
          </button>
        </div>

        <div className={isCollapsed ? 'px-3 pb-3' : 'px-4 pb-4'}>
          <button
            onClick={onNewChat}
            className={`w-full flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg border border-blue-700 transition text-sm font-semibold cursor-pointer shadow-sm dark:bg-[#3B82F6] dark:hover:bg-[#2563EB] dark:text-[#FFFFFF] dark:border-[rgba(255,255,255,0.08)] dark:shadow-none ${isCollapsed ? 'py-2.5 px-3' : 'py-2.5 px-4'
              }`}
            title="New Chat"
          >
            <Plus className="w-4 h-4" />
            New Chat
          </button>
        </div>

        {/* Scrollable Body: Navigation + Chat History */}
        <div className={`flex-1 min-h-0 overflow-y-auto overflow-x-hidden pb-3 scrollbar-thin space-y-5 ${isCollapsed ? 'px-1' : 'px-3'}`}>

          {/* Dynamic Navigation Menu */}
          {!isCollapsed && (
            <div className="px-3 py-1 text-xs font-semibold text-blue-500 uppercase tracking-wide dark:text-[#A1A1AA]">
              Navigation
            </div>
          )}
          <div className={isCollapsed ? 'flex flex-row gap-1 px-1' : 'space-y-1'}>
            {profile?.isAdmin && (
              <button
                onClick={() => navigate('/admin')}
                className={getNavButtonClass('/admin')}
                title="Admin"
              >
                <ShieldCheck className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                {!isCollapsed && <span>Admin</span>}
              </button>
            )}
            {profile?.accountType === 'provider' ? (
              <>
                <button
                  onClick={() => navigate('/my-opportunities')}
                  className={getNavButtonClass('/my-opportunities')}
                  title="My Opportunities"
                >
                  <FolderOpen className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                  {!isCollapsed && <span>My Opportunities</span>}
                </button>
                <button
                  onClick={() => navigate('/applications')}
                  className={getNavButtonClass('/applications')}
                  title="Applications"
                >
                  <Briefcase className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                  {!isCollapsed && <span>Applications</span>}
                </button>
                <button
                  onClick={() => navigate('/candidates')}
                  className={getNavButtonClass('/candidates')}
                  title="Candidates"
                >
                  <Users className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                  {!isCollapsed && <span>Candidates</span>}
                </button>
              </>
            ) : (
              <>
                <button
                  onClick={() => navigate('/opportunities')}
                  className={getNavButtonClass('/opportunities')}
                  title="Explore Opportunities"
                >
                  <Search className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                  {!isCollapsed && <span>Explore Opportunities</span>}
                </button>
                <button
                  onClick={() => navigate('/saved')}
                  className={getNavButtonClass('/saved')}
                  title="Saved"
                >
                  <Bookmark className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                  {!isCollapsed && <span>Saved</span>}
                </button>
                <button
                  onClick={() => navigate('/applications')}
                  className={getNavButtonClass('/applications')}
                  title="Applications"
                >
                  <Briefcase className="h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                  {!isCollapsed && <span>Applications</span>}
                </button>
              </>
            )}
          </div>

          {/* Chat History Section */}
          <div className="space-y-1">
            {!isCollapsed && (
              <>
                <div className="px-3 py-2 text-xs font-semibold text-blue-500 uppercase tracking-wide dark:text-[#A1A1AA]">
                  Chat History
                </div>
                <div className="mb-2 flex gap-1 overflow-x-auto px-2 pb-1 scrollbar-hidden">
                  {chatFilters.map(filter => (
                    <button
                      key={filter}
                      type="button"
                      onClick={() => setActiveChatFilter(filter)}
                      className={`shrink-0 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition ${activeChatFilter === filter
                        ? 'border-blue-600 bg-blue-600 text-white hover:bg-blue-700 hover:text-white dark:border-[#3B82F6] dark:bg-[#3B82F6] dark:text-[#FFFFFF] dark:hover:bg-[#2563EB]'
                        : 'border-blue-100 bg-white text-blue-700 hover:border-blue-200 hover:bg-blue-50 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]'
                        }`}
                    >
                      {filter}
                    </button>
                  ))}
                </div>
              </>
            )}
            {isChatsLoading ? (
              <div className="space-y-2">
                {Array.from({ length: 8 }).map((_, index) => (
                  <div key={index} className={`flex items-center gap-3 ${isCollapsed ? 'justify-center' : 'px-3 py-2.5'}`}>
                    <Skeleton className="h-4 w-4 shrink-0 rounded" />
                    {!isCollapsed && <Skeleton className="h-4 flex-1" />}
                  </div>
                ))}
              </div>
            ) : sessions.length === 0 ? (
              !isCollapsed && (
                <div className="px-3 py-4 text-xs text-blue-500 text-center dark:text-[#A1A1AA]">
                  No recent chats
                </div>
              )
            ) : !isCollapsed && groupedSessions.length === 0 ? (
              <div className="px-3 py-4 text-xs text-blue-500 text-center dark:text-[#A1A1AA]">
                No {activeChatFilter.toLowerCase()} chats
              </div>
            ) : (
              (isCollapsed ? collapsedGroupedSessions : groupedSessions).map(group => (
                <div key={group.label || 'collapsed'} className="space-y-1">
                  {isCollapsed ? (
                    <div
                      className="mt-3 block max-w-full overflow-hidden truncate whitespace-nowrap px-2 text-[11px] font-semibold uppercase tracking-wide text-blue-400 dark:text-[#A1A1AA]"
                      title={group.label}
                      aria-label={group.label}
                    >
                      {group.label}
                    </div>
                  ) : (
                    <div className="px-3 pt-3 pb-1 text-[11px] font-semibold uppercase tracking-wide text-blue-400 dark:text-[#A1A1AA]">
                      {group.label}
                    </div>
                  )}
                  {group.chats.map(s => {
                    const isActive = s.id === activeSessionId;
                    return (
                      <button
                        key={s.id}
                        onClick={() => onSelectSession(s.id)}
                        title={s.title}
                        className={`relative flex items-center gap-3 rounded-lg text-left text-sm transition cursor-pointer ${isCollapsed
                          ? `w-full min-h-12 px-3 py-2 ${isActive
                            ? 'bg-blue-100 text-slate-950 font-medium ring-1 ring-blue-200 dark:bg-[rgba(59,130,246,0.18)] dark:text-[#FFFFFF] dark:ring-[#3B82F6]/50'
                            : 'text-slate-700 hover:bg-white hover:text-slate-950 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-[#FFFFFF]'
                          }`
                          : `w-full min-h-10 px-3 py-2.5 ${isActive
                            ? 'bg-blue-100 text-slate-950 font-medium ring-1 ring-blue-200 dark:bg-[rgba(59,130,246,0.18)] dark:text-[#FFFFFF] dark:ring-[#3B82F6]/50'
                            : 'hover:bg-white text-slate-700 hover:text-slate-950 dark:hover:bg-[rgba(255,255,255,0.08)] dark:text-[#A1A1AA] dark:hover:text-[#FFFFFF]'
                          }`
                          }`}
                      >
                        {!isCollapsed && <MessageSquare className="w-4 h-4 shrink-0" />}
                        {isCollapsed ? (
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-[13px] leading-4">{s.title}</span>
                            <span className="mt-0.5 block truncate text-[11px] font-normal text-blue-500 dark:text-[#A1A1AA]">
                              {getChatDescription(s)}
                            </span>
                          </span>
                        ) : (
                          <span className="min-w-0 flex-1">
                            <span className="block truncate">{s.title}</span>
                            <span className="mt-0.5 block truncate text-[11px] font-normal text-blue-500 dark:text-[#A1A1AA]">
                              {getChatDescription(s)}
                            </span>
                            <span className={`mt-1 inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ${isActive
                              ? 'bg-white/70 text-blue-700 dark:bg-white/10 dark:text-[#FFFFFF]'
                              : 'bg-blue-100 text-blue-600 dark:bg-[rgba(255,255,255,0.08)] dark:text-[#A1A1AA]'
                              }`}>
                              {getChatStatus(s.title)}
                            </span>
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              ))
            )}

            {!isCollapsed && !isChatsLoading && hasMoreChats && (
              <button
                type="button"
                onClick={onShowMoreChats}
                disabled={isMoreChatsLoading}
                className="mt-2 px-3 py-1 text-left text-xs font-medium text-blue-600 hover:text-blue-900 disabled:opacity-70 dark:text-[#A1A1AA] dark:hover:text-[#FFFFFF]"
              >
                {isMoreChatsLoading ? (
                  <span className="flex w-24 flex-col gap-1">
                    <Skeleton className="h-2 w-20" />
                    <Skeleton className="h-2 w-14" />
                  </span>
                ) : (
                  'Show more'
                )}
              </button>
            )}
          </div>
        </div>

        <div className="relative p-3 border-t border-blue-100 bg-white dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
          {isMenuOpen && (
            <div
              className={`fixed bottom-20 z-[80] space-y-1 rounded-xl border border-blue-100 bg-white p-2 shadow-xl dark:border-[rgba(255,255,255,0.12)] dark:bg-[#111111] dark:shadow-[0_18px_50px_rgba(0,0,0,0.82)] ${isCollapsed ? 'left-3 w-[216px]' : 'left-3 w-[264px]'
                }`}
            >
              <button
                type="button"
                onClick={() => openModal('profile')}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm text-blue-900 no-underline hover:bg-blue-50 dark:text-[#FFFFFF] dark:hover:bg-[rgba(255,255,255,0.08)]"
              >
                <User className="h-4 w-4" />
                Profile
              </button>
              <button
                type="button"
                onClick={() => openModal('setting')}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm text-blue-900 no-underline hover:bg-blue-50 dark:text-[#FFFFFF] dark:hover:bg-[rgba(255,255,255,0.08)]"
              >
                <Settings className="h-4 w-4" />
                Settings
              </button>
              <button
                type="button"
                onClick={toggleTheme}
                className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm text-blue-900 hover:bg-blue-50 dark:text-[#FFFFFF] dark:hover:bg-[rgba(255,255,255,0.08)]"
              >
                <span className="flex items-center gap-3">
                  {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                  Dark mode
                </span>
                <span
                  className={`relative h-5 w-9 rounded-full transition ${theme === 'dark' ? 'bg-[#3B82F6]' : 'bg-blue-200'
                    }`}
                  aria-hidden="true"
                >
                  <span
                    className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition ${theme === 'dark' ? 'left-4 bg-[#FFFFFF]' : 'left-0.5'
                      }`}
                  />
                </span>
              </button>
              <button
                type="button"
                onClick={handleSignOut}
                className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm text-blue-500 hover:bg-blue-50 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)]"
              >
                <LogOut className="h-4 w-4" />
                Sign out
              </button>
            </div>
          )}

          {isProfileLoading ? (
            <div className="flex w-full items-center gap-3 p-2">
              <Skeleton className="h-9 w-9 rounded-full" />
              <div className="min-w-0 flex-1 space-y-2">
                <Skeleton className="h-3 w-24" />
                <Skeleton className="h-3 w-16" />
              </div>
            </div>
          ) : profile ? (
            <button
              type="button"
              onClick={() => setIsMenuOpen(prev => !prev)}
              className={`flex w-full items-center gap-3 hover:bg-blue-50 p-2 rounded-lg transition text-left text-blue-900 dark:hover:bg-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF] ${isCollapsed ? 'items-start' : ''
                }`}
              title={`${profile.name} · +91 ${profile.phone}`}
            >
              {profile.avatar ? (
                <img
                  src={profile.avatar}
                  alt={profile.name}
                  className="w-9 h-9 rounded-full object-cover border border-blue-100 dark:border-[rgba(255,255,255,0.08)]"
                />
              ) : (
                <div className="w-9 h-9 rounded-full bg-blue-600 text-white flex items-center justify-center text-xs font-bold dark:bg-[#3B82F6] dark:ring-1 dark:ring-white/10">
                  {initials}
                </div>
              )}
              <div className="flex-1 min-w-0">
                <div className="text-sm font-semibold text-blue-950 truncate leading-tight dark:text-[#FFFFFF]">
                  {profile.name}
                </div>
                <div className="text-xs text-blue-500 truncate mt-0.5 dark:text-[#A1A1AA]">
                  {isCollapsed ? `+91 ${profile.phone}` : profile.role}
                </div>
              </div>
              {!isCollapsed && <MoreHorizontal className="h-5 w-5 text-blue-400 dark:text-[#A1A1AA]" />}
            </button>
          ) : null}
        </div>
      </aside>

      {activeModal && createPortal(
        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-[#050505]/75 px-4 py-6 backdrop-blur-sm">
          <div className="w-full max-w-2xl overflow-hidden rounded-2xl border border-blue-100 bg-white shadow-2xl lg:max-w-4xl dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.92)] dark:shadow-[0_24px_80px_rgba(0,0,0,0.76)] dark:backdrop-blur-xl">
            <div className="flex items-center justify-between border-b border-blue-100 px-5 py-4 dark:border-[rgba(255,255,255,0.08)]">
              <div>
                <h2 className="text-base font-semibold text-blue-950 dark:text-[#FFFFFF]">
                  {activeModal === 'profile' ? 'Profile' : 'Settings'}
                </h2>
                <p className="mt-0.5 text-xs text-blue-500 dark:text-[#A1A1AA]">
                  {activeModal === 'profile' ? 'Account information' : 'Preferences'}
                </p>
              </div>
              <button
                type="button"
                onClick={closeModal}
                className="rounded-lg p-2 text-blue-500 hover:bg-blue-50 hover:text-blue-950 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-[#FFFFFF]"
                aria-label="Close modal"
                title="Close"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="max-h-[78vh] overflow-y-auto">
              {activeModal === 'profile' && isProfileLoading && (
                <div className="space-y-4 p-5">
                  <div className="flex items-center gap-4">
                    <Skeleton className="h-16 w-16 rounded-full" />
                    <div className="flex-1 space-y-2">
                      <Skeleton className="h-4 w-32" />
                      <Skeleton className="h-3 w-24" />
                    </div>
                  </div>
                  <Skeleton className="h-24 w-full rounded-xl" />
                  <Skeleton className="h-24 w-full rounded-xl" />
                </div>
              )}

              {activeModal === 'profile' && profile && (
                <div className="p-5 sm:p-7">
                  <div className="flex items-start gap-4">
                    <div className="relative shrink-0">
                      {(profileDraft.avatar || profile.avatar) ? (
                        <img
                          src={profileDraft.avatar || profile.avatar}
                          alt={profile.name}
                          className="h-16 w-16 rounded-full border border-blue-100 object-cover dark:border-[rgba(255,255,255,0.08)]"
                        />
                      ) : (
                        <div className="flex h-16 w-16 items-center justify-center rounded-full bg-blue-600 text-lg font-bold text-white dark:bg-[#3B82F6] dark:ring-1 dark:ring-white/10">
                          {initials}
                        </div>
                      )}
                      {isEditingProfile && (
                        <>
                          <input
                            ref={avatarInputRef}
                            type="file"
                            accept="image/*"
                            className="hidden"
                            onChange={event => handleAvatarUpload(event.target.files?.[0] || null)}
                          />
                          <button
                            type="button"
                            onClick={() => avatarInputRef.current?.click()}
                            className="absolute -bottom-1 -right-1 flex h-7 w-7 items-center justify-center rounded-full bg-blue-600 text-white shadow hover:bg-blue-700 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                            title="Upload profile image"
                          >
                            <Camera className="h-3.5 w-3.5" />
                          </button>
                        </>
                      )}
                    </div>
                    <div className="min-w-0">
                      <div className="truncate text-lg font-semibold text-blue-950 dark:text-[#FFFFFF]">
                        {profile.name}
                      </div>
                      <div className="truncate text-xs text-blue-500 dark:text-[#A1A1AA]">
                        {profile.role}
                      </div>
                      <div className="mt-1 text-[10px] text-blue-400 dark:text-zinc-500">
                        {profile.phone}
                      </div>
                    </div>
                  </div>

                  <div className="flex justify-end mt-4">
                    <button
                      type="button"
                      onClick={() => {
                        if (isEditingProfile) {
                          setIsEditingProfile(false);
                          setProfileDraft({});
                        } else {
                          setIsEditingProfile(true);
                          setProfileDraft(profile);
                        }
                      }}
                      className="rounded-lg border border-blue-200 px-3 py-1.5 text-xs font-semibold text-blue-700 hover:bg-blue-50 dark:border-zinc-800 dark:text-zinc-300 dark:hover:bg-zinc-800"
                    >
                      {isEditingProfile ? 'Cancel' : 'Edit profile'}
                    </button>
                  </div>

                  <div className="space-y-4 mt-6">
                    {isEditingProfile ? (
                      <div className="space-y-4">
                        <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                          Full name
                          <input type="text" value={profileDraft.name || ''} onChange={event => updateDraft('name', event.target.value)} className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                        </label>
                        <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                          Headline / current role
                          <input type="text" value={profileDraft.role || ''} onChange={event => updateDraft('role', event.target.value)} className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                        </label>
                        <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                          Location
                          <input type="text" value={profileDraft.location || ''} onChange={event => updateDraft('location', event.target.value)} className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                        </label>
                        <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                          Skills
                          <textarea value={profileDraft.skills || ''} onChange={event => updateDraft('skills', event.target.value)} rows={3} placeholder="Excel, sales, operations, coding, design..." className="w-full resize-none rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                        </label>
                        <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                          About you
                          <textarea value={profileDraft.about || ''} onChange={event => updateDraft('about', event.target.value)} rows={4} placeholder="Tell Saarthi AI about your work, goals, strengths, and constraints." className="w-full resize-none rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                        </label>
                      </div>
                    ) : (
                      <div className="space-y-4">
                        {profile.accountType === 'provider' ? (
                          <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                            <div className="text-xs font-bold text-blue-500 dark:text-[#A1A1AA]">Account type</div>
                            <div className="mt-1 font-semibold">Opportunity Provider</div>
                            <div className="mt-0.5 text-xs text-blue-500 dark:text-zinc-400">Post listings and view applicants.</div>
                          </div>
                        ) : (
                          <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                            <div className="text-xs font-bold text-blue-500 dark:text-[#A1A1AA]">Account type</div>
                            <div className="mt-1 font-semibold">Opportunity Seeker</div>
                            <div className="mt-0.5 text-xs text-blue-500 dark:text-zinc-400">Search and apply to verified listings.</div>
                          </div>
                        )}

                        <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                          <div className="text-xs font-bold text-blue-500 dark:text-[#A1A1AA]">Location</div>
                          <div className="mt-1 font-semibold">{profile.location || 'Not specified'}</div>
                        </div>

                        <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                          <div className="text-xs font-bold text-blue-500 dark:text-[#A1A1AA]">Skills</div>
                          <div className="mt-1 flex flex-wrap gap-1.5">
                            {profile.skills ? (
                              profile.skills.split(',').map(skill => (
                                <span key={skill} className="rounded-md bg-white px-2 py-0.5 text-xs font-semibold text-blue-700 dark:bg-zinc-800 dark:text-[#FFFFFF]">
                                  {skill.trim()}
                                </span>
                              ))
                            ) : (
                              <span className="text-xs italic text-blue-400">No skills added</span>
                            )}
                          </div>
                        </div>

                        {profile.about && (
                          <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                            <div className="text-xs font-bold text-blue-500 dark:text-[#A1A1AA]">About</div>
                            <div className="mt-1 text-xs leading-relaxed whitespace-pre-wrap">{profile.about}</div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  <div className="mt-4 flex items-center gap-3 rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                    <Calendar className="h-4 w-4 text-blue-500 dark:text-[#3B82F6]" />
                    <span>Joined {profile.joinedAt}</span>
                  </div>

                  {isEditingProfile && (
                    <button
                      type="button"
                      onClick={saveProfile}
                      disabled={updateProfile.isPending}
                      className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                    >
                      <Save className="h-4 w-4" />
                      {updateProfile.isPending ? 'Saving...' : 'Save details'}
                    </button>
                  )}
                </div>
              )}

              {activeModal === 'setting' && !isProfileLoading && profile && (
                <SeekerSettingsPanel profile={profile} theme={theme} toggleTheme={toggleTheme} />
              )}

              {activeModal === 'setting' && isProfileLoading && (
                <div className="space-y-4 p-5">
                  <Skeleton className="h-12 w-full rounded-xl" />
                  <Skeleton className="h-16 w-full rounded-xl" />
                  <Skeleton className="h-20 w-full rounded-xl" />
                </div>
              )}
            </div>
          </div>
        </div>,
        document.body
      )}
    </>
  );
}

type SettingsTab = 'general' | 'notifications' | 'context';
type NotificationPreferences = { whatsapp: { enabled: boolean; match_preference: 'strong_only' | 'strong_and_eligible' } };

function SeekerSettingsPanel({ profile, theme, toggleTheme }: { profile: UserProfile; theme: 'light' | 'dark'; toggleTheme: () => void }) {
  const [tab, setTab] = useState<SettingsTab>('general');
  const [draft, setDraft] = useState<Partial<UserProfile>>(profile);
  const updateProfile = useUpdateProfile();
  // Notification preferences are available for both seekers and providers
  const preferences = useQuery({ queryKey: ['notification-preferences'], queryFn: () => api.get<NotificationPreferences>('/seeker/preferences') });
  const [preferenceDraft, setPreferenceDraft] = useState<NotificationPreferences>({ whatsapp: { enabled: false, match_preference: 'strong_and_eligible' } });

  useEffect(() => setDraft(profile), [profile]);
  useEffect(() => { if (preferences.data) setPreferenceDraft(preferences.data); }, [preferences.data]);

  const save = async () => { await updateProfile.mutateAsync(draft); };
  const saveNotifications = async (next = preferenceDraft) => {
    setPreferenceDraft(next);
    await api.post('/seeker/preferences', next);
    await preferences.refetch();
  };
  const update = (key: keyof UserProfile, value: any) => setDraft(current => ({ ...current, [key]: value }));
  const toggleOpportunityType = (type: string) => {
    const currentTypes = draft.opportunityTypes || [];
    const nextTypes = currentTypes.includes(type)
      ? currentTypes.filter(t => t !== type)
      : [...currentTypes, type];
    update('opportunityTypes', nextTypes);
  };
  const nav = [
    { id: 'general' as const, label: 'General', description: 'Appearance and account' },
    { id: 'notifications' as const, label: 'Notifications', description: 'Match alerts' },
    {
      id: 'context' as const,
      label: profile.accountType === 'provider' ? 'Organization' : 'Context',
      description: profile.accountType === 'provider' ? 'Manage your organization' : 'What Saarthi knows'
    },
  ];
  const fieldClass = 'mt-1.5 w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2.5 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]';

  return <div className="flex flex-col sm:flex-row min-h-[500px] max-h-[78vh] overflow-hidden lg:min-h-[580px]">
    <nav className="flex shrink-0 gap-1 overflow-x-auto border-b border-blue-100 bg-blue-50/70 p-2 sm:w-40 sm:flex-col sm:border-r sm:border-b-0 sm:w-52 lg:w-60 dark:border-[rgba(255,255,255,0.08)] dark:bg-black/20">
      {nav.map(item => (
        <button
          key={item.id}
          type="button"
          onClick={() => setTab(item.id)}
          className={`shrink-0 rounded-xl px-2.5 py-1.5 text-center transition sm:mb-1 sm:w-full sm:px-3 sm:py-2.5 sm:text-left ${tab === item.id
              ? 'bg-white text-blue-700 shadow-sm dark:bg-white/10 dark:text-white'
              : 'text-blue-600 hover:bg-blue-100/50 hover:text-blue-900 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-white'
            }`}
        >
          <span className="block text-xs font-semibold">{item.label}</span>
          <span className="hidden mt-0.5 text-[10px] opacity-75 sm:block">{item.description}</span>
        </button>
      ))}
    </nav>
    <section className="min-w-0 flex-1 overflow-y-auto p-4 sm:p-7 lg:px-10">
      {tab === 'general' && <div className="space-y-4 sm:space-y-5"><div><h3 className="text-sm font-semibold text-blue-950 dark:text-white">General</h3><p className="mt-1 text-xs text-blue-500 dark:text-[#A1A1AA]">Manage how Saarthi looks and which workspace you use.</p></div><div className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]"><span>Account Type</span><div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2"><div onClick={() => update('accountType', 'seeker')} className={`group relative flex flex-col justify-between rounded-xl border p-3.5 cursor-pointer transition ${(draft.accountType || 'seeker') === 'seeker' ? 'border-blue-600 bg-blue-50/50 dark:border-[#3B82F6] dark:bg-blue-900/10 text-blue-950 dark:text-[#FFFFFF]' : 'border-blue-100 bg-blue-50/20 hover:border-blue-300 dark:border-zinc-800 dark:bg-[rgba(20,20,20,0.55)] dark:text-[#A1A1AA]'}`}><div><div className="flex items-center justify-between"><span className="text-xs font-bold text-blue-950 dark:text-[#FFFFFF]">Opportunity Seeker</span><div className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition ${(draft.accountType || 'seeker') === 'seeker' ? 'border-blue-600 bg-blue-600 text-white dark:border-[#3B82F6] dark:bg-[#3B82F6]' : 'border-blue-300'}`}>{(draft.accountType || 'seeker') === 'seeker' && <div className="h-1.5 w-1.5 rounded-full bg-white" />}</div></div><span className="block text-[10px] text-blue-500 dark:text-[#A1A1AA] mt-1 font-normal leading-normal">Discover personalized jobs, internships & scholarships.</span></div></div><div onClick={() => update('accountType', 'provider')} className={`group relative flex flex-col justify-between rounded-xl border p-3.5 cursor-pointer transition ${(draft.accountType || 'seeker') === 'provider' ? 'border-purple-600 bg-purple-50/50 dark:border-[#8B5CF6] dark:bg-purple-900/10 text-purple-950 dark:text-purple-300' : 'border-blue-100 bg-blue-50/20 hover:border-blue-300 dark:border-zinc-800 dark:bg-[rgba(20,20,20,0.55)] dark:text-[#A1A1AA]'}`}><div><div className="flex items-center justify-between"><span className="text-xs font-bold text-blue-950 dark:text-[#FFFFFF]">Opportunity Provider</span><div className={`flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition ${(draft.accountType || 'seeker') === 'provider' ? 'border-purple-600 bg-purple-600 text-white dark:border-[#8B5CF6] dark:bg-[#8B5CF6]' : 'border-blue-300'}`}>{(draft.accountType || 'seeker') === 'provider' && <div className="h-1.5 w-1.5 rounded-full bg-white" />}</div></div><span className="block text-[10px] text-blue-500 dark:text-[#A1A1AA] mt-1 font-normal leading-normal">Post opportunities and recruit verified candidates.</span></div></div></div></div><button type="button" onClick={async () => { toggleTheme(); await updateProfile.mutateAsync({ themePreference: theme === 'dark' ? 'light' : 'dark' }); }} className="flex w-full items-center justify-between rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-left text-sm text-blue-950 hover:bg-blue-100/70 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-white dark:hover:bg-[rgba(255,255,255,0.08)]"><span>{theme === 'dark' ? 'Dark mode is on' : 'Dark mode is off'}</span><span className="text-xs font-semibold text-blue-600 dark:text-blue-400">Change</span></button><label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">Language<LanguageSelect value={draft.language || 'English'} onChange={value => update('language', value)} className={fieldClass} /></label><SaveButton pending={updateProfile.isPending} onClick={save} label="Save general settings" /></div>}
      {tab === 'notifications' && <div className="space-y-4 sm:space-y-5"><div><h3 className="text-sm font-semibold text-blue-950 dark:text-white">Notifications</h3><p className="mt-1 text-xs text-blue-500 dark:text-[#A1A1AA]">{profile.accountType === 'provider' ? 'Get notified when candidates match your opportunities.' : 'Choose when Saarthi can send you WhatsApp match alerts.'}</p></div><button type="button" onClick={() => saveNotifications({ whatsapp: { ...preferenceDraft.whatsapp, enabled: !preferenceDraft.whatsapp.enabled } })} className="flex w-full items-center justify-between rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-left hover:bg-blue-100/50 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:hover:bg-[rgba(255,255,255,0.08)]"><span><span className="block text-sm font-semibold text-blue-950 dark:text-white">{profile.accountType === 'provider' ? 'WhatsApp candidate alerts' : 'WhatsApp opportunity alerts'}</span><span className="mt-1 block text-xs text-blue-500 dark:text-[#A1A1AA]">{profile.accountType === 'provider' ? 'Receive alerts when candidates match your opportunities.' : 'Receive matched opportunities on WhatsApp.'}</span></span><span className={`relative h-6 w-11 shrink-0 rounded-full ${preferenceDraft.whatsapp.enabled ? 'bg-blue-600' : 'bg-blue-200 dark:bg-zinc-700'}`}><span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition ${preferenceDraft.whatsapp.enabled ? 'left-5' : 'left-0.5'}`} /></span></button><label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">Alert threshold<select value={preferenceDraft.whatsapp.match_preference} onChange={event => saveNotifications({ whatsapp: { ...preferenceDraft.whatsapp, match_preference: event.target.value as NotificationPreferences['whatsapp']['match_preference'] } })} disabled={!preferenceDraft.whatsapp.enabled} className={fieldClass}><option value="strong_only">Strong matches only</option><option value="strong_and_eligible">Strong and eligible matches</option></select></label></div>}
      {tab === 'context' && (
        profile.accountType === 'provider' ? (
          <div className="space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-blue-950 dark:text-white">Organization Details</h3>
              <p className="mt-1 text-xs text-blue-500 dark:text-[#A1A1AA]">
                Update organization details and opportunity posting preferences.
              </p>
            </div>
            
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Organization Name
              <input
                type="text"
                value={draft.organizationName || ''}
                onChange={event => update('organizationName', event.target.value)}
                className={fieldClass}
              />
            </label>

            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Organization Type
              <select
                value={draft.organizationType || ''}
                onChange={event => update('organizationType', event.target.value)}
                className={fieldClass}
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

            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Website URL
              <input
                type="text"
                value={draft.website || ''}
                onChange={event => update('website', event.target.value)}
                className={fieldClass}
              />
            </label>

            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Your Role / Title
              <input
                type="text"
                value={draft.providerRole || ''}
                onChange={event => update('providerRole', event.target.value)}
                className={fieldClass}
              />
            </label>

            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Location / Headquarters
              <input
                type="text"
                value={draft.providerLocation || ''}
                onChange={event => update('providerLocation', event.target.value)}
                className={fieldClass}
              />
            </label>

            <div className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA] space-y-2">
              <span>Opportunity types you plan to post:</span>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 mt-1">
                {(draft.organizationType === 'Freelancer'
                  ? ['Freelance Projects', 'Contract Work', 'Consulting Gigs', 'Hourly Projects', 'Remote Gigs']
                  : ['Jobs', 'Internships', 'Hackathons', 'Scholarships', 'Government Schemes']
                ).map(type => {
                  const isChecked = (draft.opportunityTypes || []).includes(type);
                  return (
                    <div
                      key={type}
                      onClick={() => toggleOpportunityType(type)}
                      className={`flex items-center gap-2.5 rounded-xl border p-3 cursor-pointer transition ${
                        isChecked
                          ? 'border-purple-600 bg-purple-50/50 dark:border-[#8B5CF6] dark:bg-purple-900/10 text-purple-950 dark:text-purple-300'
                          : 'border-blue-100 bg-blue-50/20 hover:border-blue-300 dark:border-zinc-800 dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]'
                      }`}
                    >
                      <div className={`flex h-4.5 w-4.5 shrink-0 items-center justify-center rounded border transition ${
                        isChecked ? 'border-purple-600 bg-purple-600 text-white dark:border-[#8B5CF6] dark:bg-[#8B5CF6]' : 'border-blue-300'
                      }`}>
                        {isChecked && <Check className="h-2.5 w-2.5" />}
                      </div>
                      <span className="text-xs font-medium">{type}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            <SaveButton pending={updateProfile.isPending} onClick={save} label="Save organization details" />
          </div>
        ) : (
          <div className="space-y-4">
            <div>
              <h3 className="text-sm font-semibold text-blue-950 dark:text-white">Your opportunity context</h3>
              <p className="mt-1 text-xs text-blue-500 dark:text-[#A1A1AA]">
                Edit the details Saarthi uses to explain and rank recommendations.
              </p>
            </div>
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Department
              <input
                value={draft.department || ''}
                onChange={event => update('department', event.target.value)}
                className={fieldClass}
              />
            </label>
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Desired job
              <input
                value={draft.desiredJob || ''}
                onChange={event => update('desiredJob', event.target.value)}
                className={fieldClass}
              />
            </label>
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Skills
              <textarea
                rows={3}
                value={draft.skills || ''}
                onChange={event => update('skills', event.target.value)}
                className={`${fieldClass} resize-none`}
              />
            </label>
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              About / context
              <textarea
                rows={4}
                value={draft.about || ''}
                onChange={event => update('about', event.target.value)}
                placeholder="Your experience, goals, strengths, preferences, and constraints"
                className={`${fieldClass} resize-none`}
              />
            </label>
            <label className="block text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
              Opportunity focus
              <input
                value={draft.opportunityFocus || ''}
                onChange={event => update('opportunityFocus', event.target.value)}
                placeholder="Jobs, internships, scholarships..."
                className={fieldClass}
              />
            </label>
            <SaveButton pending={updateProfile.isPending} onClick={save} label="Save context" />
          </div>
        )
      )}
    </section>
  </div>;
}


function SaveButton({ pending, onClick, label }: { pending: boolean; onClick: () => Promise<void>; label: string }) {
  return <button type="button" onClick={() => { void onClick(); }} disabled={pending} className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"><Save className="h-4 w-4" />{pending ? 'Saving...' : label}</button>;
}
