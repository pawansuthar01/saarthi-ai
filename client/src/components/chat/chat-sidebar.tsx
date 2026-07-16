import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Calendar,
  Camera,
  Pencil,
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
} from 'lucide-react';
import { ChatSession } from '@/services/chat';
import { UserProfile } from '@/services/profile';
import { useTheme } from '@/providers/theme-provider';
import { useUpdateProfile } from '@/hooks/use-profile';
import { clearAuth } from '@/lib/auth';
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
  onShowMoreChats
}: ChatSidebarProps) {
  const navigate = useNavigate();
  const sidebarRef = useRef<HTMLElement | null>(null);
  const avatarInputRef = useRef<HTMLInputElement | null>(null);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isCollapsed, setIsCollapsed] = useState(false);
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
    if (text.includes('plan') || text.includes('roadmap')) return 'Plan';
    if (text.includes('saved')) return 'Saved';
    if (text.includes('research') || text.includes('spec')) return 'Research';
    if (text === 'new chat') return 'Draft';
    return 'Idea';
  };
  const chatFilters = ['All', 'Idea', 'Plan', 'Research', 'Saved', 'Draft'];
  const getChatDescription = (title: string) => {
    const status = getChatStatus(title);
    if (status === 'Plan') return 'Roadmap and next steps ready';
    if (status === 'Research') return 'Needs signals and validation';
    if (status === 'Saved') return 'Marked as useful opportunity';
    if (status === 'Draft') return 'No message sent yet';
    return 'Opportunity idea to explore';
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
        className={`bg-blue-50 border-r border-blue-100 text-blue-950 flex flex-col h-full shrink-0 overflow-visible transition-[width] duration-200 dark:bg-[rgba(20,20,20,0.55)] dark:border-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF] dark:backdrop-blur-xl ${
          isCollapsed ? 'w-48' : 'w-72'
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
            setIsCollapsed(prev => !prev);
            setIsMenuOpen(false);
          }}
          className="rounded-lg p-2 text-blue-700 hover:bg-white hover:text-blue-950 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-[#FFFFFF]"
          title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {isCollapsed ? <PanelLeftOpen className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
        </button>
      </div>

      <div className={isCollapsed ? 'px-3 pb-3' : 'px-4 pb-4'}>
        <button
          onClick={onNewChat}
          className={`w-full flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg border border-blue-700 transition text-sm font-semibold cursor-pointer shadow-sm dark:bg-[#3B82F6] dark:hover:bg-[#2563EB] dark:text-[#FFFFFF] dark:border-[rgba(255,255,255,0.08)] dark:shadow-none ${
            isCollapsed ? 'py-2.5 px-3' : 'py-2.5 px-4'
          }`}
          title="New Chat"
        >
          <Plus className="w-4 h-4" />
          New Chat
        </button>
      </div>

      <div className={`min-h-0 flex-1 overflow-y-auto overflow-x-hidden space-y-1 pb-3 scrollbar-thin ${isCollapsed ? 'px-2' : 'px-2'}`}>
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
                className={`shrink-0 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition ${
                  activeChatFilter === filter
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
                    className={`relative flex items-center gap-3 rounded-lg text-left text-sm transition cursor-pointer ${
                      isCollapsed
                        ? `w-full min-h-12 px-3 py-2 ${
                            isActive
                              ? 'bg-blue-100 text-slate-950 font-medium ring-1 ring-blue-200 dark:bg-[rgba(59,130,246,0.18)] dark:text-[#FFFFFF] dark:ring-[#3B82F6]/50'
                              : 'text-slate-700 hover:bg-white hover:text-slate-950 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-[#FFFFFF]'
                          }`
                        : `w-full min-h-10 px-3 py-2.5 ${
                            isActive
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
                          {getChatDescription(s.title)}
                        </span>
                      </span>
                    ) : (
                      <span className="min-w-0 flex-1">
                        <span className="block truncate">{s.title}</span>
                        <span className="mt-0.5 block truncate text-[11px] font-normal text-blue-500 dark:text-[#A1A1AA]">
                          {getChatDescription(s.title)}
                        </span>
                        <span className={`mt-1 inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                          isActive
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

      <div className="relative p-3 border-t border-blue-100 bg-white dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
        {isMenuOpen && (
          <div
            className={`fixed bottom-20 z-[80] space-y-1 rounded-xl border border-blue-100 bg-white p-2 shadow-xl dark:border-[rgba(255,255,255,0.12)] dark:bg-[#111111] dark:shadow-[0_18px_50px_rgba(0,0,0,0.82)] ${
              isCollapsed ? 'left-3 w-[216px]' : 'left-3 w-[264px]'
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
                className={`relative h-5 w-9 rounded-full transition ${
                  theme === 'dark' ? 'bg-[#3B82F6]' : 'bg-blue-200'
                }`}
                aria-hidden="true"
              >
                <span
                  className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition ${
                    theme === 'dark' ? 'left-4 bg-[#FFFFFF]' : 'left-0.5'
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
            className={`flex w-full items-center gap-3 hover:bg-blue-50 p-2 rounded-lg transition text-left text-blue-900 dark:hover:bg-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF] ${
              isCollapsed ? 'items-start' : ''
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

      {activeModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#050505]/75 px-4 py-6 backdrop-blur-sm">
          <div className="w-full max-w-lg overflow-hidden rounded-2xl border border-blue-100 bg-white shadow-2xl dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.92)] dark:shadow-[0_24px_80px_rgba(0,0,0,0.76)] dark:backdrop-blur-xl">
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
              <div className="max-h-[75vh] overflow-y-auto p-5">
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
                    <div className="truncate text-sm text-blue-500 dark:text-[#A1A1AA]">
                      +91 {profile.phone}
                    </div>
                  </div>
                  <div className="ml-auto flex items-center gap-2">
                    {isEditingProfile && (
                      <button
                        type="button"
                        onClick={saveProfile}
                        disabled={updateProfile.isPending}
                        className="flex items-center gap-2 rounded-xl bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-60 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                      >
                        <Save className="h-3.5 w-3.5" />
                        {updateProfile.isPending ? 'Saving...' : 'Save'}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setIsEditingProfile(prev => !prev)}
                      className="flex items-center gap-2 rounded-xl border border-blue-100 px-3 py-2 text-xs font-semibold text-blue-700 hover:bg-blue-50 dark:border-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF] dark:hover:bg-[rgba(255,255,255,0.08)]"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                      {isEditingProfile ? 'Cancel' : 'Edit'}
                    </button>
                  </div>
                </div>

                {isEditingProfile ? (
                  <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <label className="space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                      First name
                      <input value={profileDraft.firstName || ''} onChange={event => updateDraft('firstName', event.target.value)} className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                    </label>
                    <label className="space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                      Last name
                      <input value={profileDraft.lastName || ''} onChange={event => updateDraft('lastName', event.target.value)} className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                    </label>
                    <label className="space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA] sm:col-span-2">
                      Desired job
                      <input value={profileDraft.desiredJob || ''} onChange={event => updateDraft('desiredJob', event.target.value)} placeholder="AI Product Manager, Data Analyst..." className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                    </label>
                    <label className="space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA] sm:col-span-2">
                      Skills
                      <textarea value={profileDraft.skills || ''} onChange={event => updateDraft('skills', event.target.value)} rows={3} placeholder="Sales, Excel, automation, support..." className="w-full resize-none rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                    </label>
                    <label className="space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA] sm:col-span-2">
                      About you
                      <textarea value={profileDraft.about || ''} onChange={event => updateDraft('about', event.target.value)} rows={4} placeholder="Tell the copilot about your work, goals, strengths, and constraints." className="w-full resize-none rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]" />
                    </label>
                  </div>
                ) : (
                  <div className="mt-6 space-y-2">
                    <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                      <div className="text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">Desired job</div>
                      <div className="mt-1">{profile.desiredJob || 'Not added'}</div>
                    </div>
                    <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                      <div className="text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">Skills</div>
                      <div className="mt-1 whitespace-pre-wrap">{profile.skills || 'Not added'}</div>
                    </div>
                    <div className="rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                      <div className="text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">About</div>
                      <div className="mt-1 whitespace-pre-wrap">{profile.about || 'Not added'}</div>
                    </div>
                  </div>
                )}

                <div className="mt-4 flex items-center gap-3 rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-sm text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
                  <Calendar className="h-4 w-4 text-blue-500 dark:text-[#3B82F6]" />
                  <span>Joined {profile.joinedAt}</span>
                </div>

              </div>
            )}

            {activeModal === 'setting' && isProfileLoading && (
              <div className="space-y-4 p-5">
                <Skeleton className="h-12 w-full rounded-xl" />
                <Skeleton className="h-16 w-full rounded-xl" />
                <Skeleton className="h-20 w-full rounded-xl" />
              </div>
            )}

            {activeModal === 'setting' && !isProfileLoading && (
              <div className="max-h-[75vh] space-y-4 overflow-y-auto p-5">
                <button
                  type="button"
                  onClick={toggleTheme}
                  className="flex w-full items-center justify-between rounded-xl border border-blue-100 bg-blue-50 px-4 py-3 text-left text-sm text-blue-950 hover:bg-blue-100 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF] dark:hover:bg-[rgba(255,255,255,0.08)]"
                >
                  <span className="flex items-center gap-3">
                    {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
                    Dark mode
                  </span>
                  <span className="flex items-center gap-3">
                    <span className="text-xs text-blue-500 dark:text-[#A1A1AA]">
                      {theme === 'dark' ? 'On' : 'Off'}
                    </span>
                    <span
                      className={`relative h-6 w-11 rounded-full transition ${
                        theme === 'dark' ? 'bg-[#3B82F6]' : 'bg-blue-200'
                      }`}
                      aria-hidden="true"
                    >
                      <span
                        className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition ${
                          theme === 'dark' ? 'left-5 bg-[#FFFFFF]' : 'left-0.5'
                        }`}
                      />
                    </span>
                  </span>
                </button>

                <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                  Language
                  <LanguageSelect
                    value={profileDraft.language || ''}
                    onChange={value => updateDraft('language', value)}
                    className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2.5 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]"
                  />
                </label>

                <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                  Department
                  <input
                    value={profileDraft.department || ''}
                    onChange={event => updateDraft('department', event.target.value)}
                    placeholder="Sales, Support, Operations..."
                    className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2.5 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]"
                  />
                </label>

                <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                  Desired job
                  <input
                    value={profileDraft.desiredJob || ''}
                    onChange={event => updateDraft('desiredJob', event.target.value)}
                    placeholder="AI Product Manager, Data Analyst..."
                    className="w-full rounded-xl border border-blue-100 bg-blue-50 px-3 py-2.5 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]"
                  />
                </label>

                <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                  Skills
                  <textarea
                    value={profileDraft.skills || ''}
                    onChange={event => updateDraft('skills', event.target.value)}
                    rows={3}
                    placeholder="Excel, sales, operations, coding, design..."
                    className="w-full resize-none rounded-xl border border-blue-100 bg-blue-50 px-3 py-2.5 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]"
                  />
                </label>

                <label className="block space-y-1 text-xs font-semibold text-blue-500 dark:text-[#A1A1AA]">
                  About / context
                  <textarea
                    value={profileDraft.about || ''}
                    onChange={event => updateDraft('about', event.target.value)}
                    rows={3}
                    placeholder="Tell the AI about your work, goals, and constraints..."
                    className="w-full resize-none rounded-xl border border-blue-100 bg-blue-50 px-3 py-2.5 text-sm text-blue-950 outline-none focus:border-blue-500 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]"
                  />
                </label>

                <button
                  type="button"
                  onClick={saveProfile}
                  disabled={updateProfile.isPending}
                  className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                >
                  <Save className="h-4 w-4" />
                  {updateProfile.isPending ? 'Saving...' : 'Save settings'}
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
