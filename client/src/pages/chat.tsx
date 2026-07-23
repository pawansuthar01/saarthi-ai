import { useState, useEffect, useRef } from "react";
import { Crosshair, Sparkles, ArrowRight } from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";
import ChatMessage from "@/components/chat/chat-message";
import ChatInput from "@/components/chat/chat-input";
import TypingIndicator from "@/components/chat/typing";
import { chatService, ChatAttachment, ChatSession, Message } from "@/services/chat";
import { useProfile } from "@/hooks/use-profile";
import { profileQueryKey } from "@/hooks/use-profile";
import { useQueryClient } from "@tanstack/react-query";
import { profileService } from "@/services/profile";
import { useTheme } from "@/providers/theme-provider";
import Skeleton from "@/components/ui/skeleton";
import InsightsPanel from "@/components/chat/insights-panel";

const CHAT_PAGE_SIZE = 10;

function requestedThemeInMessage(message: string): "light" | "dark" | null {
  const text = message.toLowerCase();
  if (
    !/(theme|appearance|dark mode|light mode|dark theme|light theme)/.test(text)
  )
    return null;
  if (text.includes("dark")) return "dark";
  if (text.includes("light")) return "light";
  return null;
}

function initialActivityFor(message: string): string {
  const text = message.toLowerCase();
  if (/(find|search|internship|job|opportunit|scholarship|hackathon|fellowship|cohort|course|scheme)/.test(text)) {
    return "Understanding your request";
  }
  if (/(compare|eligible|match|document|deadline)/.test(text)) {
    return "Checking verified opportunity details";
  }
  return "Understanding your request";
}

let cachedSessions: ChatSession[] = [];
let cachedChatLimit = CHAT_PAGE_SIZE;
let cachedHasMoreChats = false;
let cachedChatsLoaded = false;

export default function ChatPage() {
  const navigate = useNavigate();
  const { id: routeChatId } = useParams<{ id: string }>();
  const [sessions, setSessions] = useState<ChatSession[]>(() => cachedSessions);
  const [chatLimit, setChatLimit] = useState(() => cachedChatLimit);
  const [hasMoreChats, setHasMoreChats] = useState(() => cachedHasMoreChats);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isMessagesLoading, setIsMessagesLoading] = useState(false);
  const [inputText, setInputText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [, setHasStreamingContent] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const [activityLabel, setActivityLabel] = useState(
    "Understanding your request",
  );
  const [failedPrompt, setFailedPrompt] = useState<{
    messageId: string;
    chatId: string;
    content: string;
  } | null>(null);
  const [isOpportunityPanelOpen, setIsOpportunityPanelOpen] = useState(false);
  const [isOpportunityContextLoading, setIsOpportunityContextLoading] =
    useState(() =>
      Boolean(sessionStorage.getItem("saarthi-opportunity-context")),
    );
  const { data: profile = null } = useProfile();
  const queryClient = useQueryClient();
  const { applyTheme } = useTheme();
  const [installPromptEvent, setInstallPromptEvent] = useState<any>(null);

  useEffect(() => {
    const handleBeforeInstallPrompt = (e: Event) => {
      e.preventDefault();
      setInstallPromptEvent(e);
    };
    window.addEventListener("beforeinstallprompt", handleBeforeInstallPrompt);
    return () => {
      window.removeEventListener("beforeinstallprompt", handleBeforeInstallPrompt);
    };
  }, []);

  const handleInstallClick = async () => {
    if (!installPromptEvent) return;
    installPromptEvent.prompt();
    const { outcome } = await installPromptEvent.userChoice;
    if (outcome === "accepted") {
      setInstallPromptEvent(null);
    }
  };

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const initialRouteChatIdRef = useRef(routeChatId);
  const activeSessionIdRef = useRef<string | null>(null);
  const streamAbortRef = useRef<AbortController | null>(null);
  const isSendingRef = useRef(false);
  const opportunityContextStartedRef = useRef(false);
  const accountModeRef = useRef(profile?.accountType);
  const accountModeInitializedRef = useRef(false);

  useEffect(() => {
    activeSessionIdRef.current = activeSessionId;
  }, [activeSessionId]);

  useEffect(() => {
    // Initial profile hydration is not an account switch. Treating it as one
    // used to abort a More Info stream that had just been started.
    if (!profile?.accountType) return;
    if (!accountModeInitializedRef.current) {
      accountModeRef.current = profile.accountType;
      accountModeInitializedRef.current = true;
      return;
    }
    if (accountModeRef.current === profile?.accountType) return;
    accountModeRef.current = profile?.accountType;
    streamAbortRef.current?.abort();
    cachedSessions = [];
    cachedChatsLoaded = false;
    cachedHasMoreChats = false;
    cachedChatLimit = CHAT_PAGE_SIZE;
    setSessions([]);
    setMessages([]);
    setActiveSessionId(null);
    activeSessionIdRef.current = null;
    queryClient.removeQueries({ queryKey: ["chats"] });
    queryClient.removeQueries({ queryKey: ["seeker-feed"] });
    navigate("/chat", { replace: true });
  }, [profile?.accountType, navigate, queryClient]);

  useEffect(() => () => streamAbortRef.current?.abort(), []);

  useEffect(() => {
    cachedSessions = sessions;
  }, [sessions]);

  useEffect(() => {
    cachedChatLimit = chatLimit;
  }, [chatLimit]);

  useEffect(() => {
    cachedHasMoreChats = hasMoreChats;
  }, [hasMoreChats]);

  useEffect(() => {
    if (activeSessionId) {
      const activeSession = sessions.find((s) => s.id === activeSessionId);
      if (activeSession) {
        document.title = `${activeSession.title} | Saarthi AI`;
      } else {
        document.title = "Chat | Saarthi AI";
      }
    } else {
      document.title = "Saarthi AI";
    }
    return () => {
      document.title = "Saarthi AI";
    };
  }, [activeSessionId, sessions]);

  useEffect(() => {
    async function loadInitialData() {
      if (cachedChatsLoaded) {
        if (
          routeChatId &&
          cachedSessions.some((chat) => chat.id === routeChatId)
        ) {
          setActiveSessionId(routeChatId);
          return;
        }

        if (!routeChatId) {
          setActiveSessionId(null);
          setMessages([]);
        }
        return;
      }

      const oldChats = await chatService.getChats(CHAT_PAGE_SIZE + 1);
      const safeChats = oldChats || [];
      let visibleChats = safeChats.slice(0, CHAT_PAGE_SIZE);
      let nextLimit = CHAT_PAGE_SIZE;
      let nextHasMoreChats = safeChats.length > CHAT_PAGE_SIZE;
      const initialRouteChatId = initialRouteChatIdRef.current;

      if (
        initialRouteChatId &&
        !visibleChats.some((chat) => chat.id === initialRouteChatId)
      ) {
        const allChats = await chatService.getChats();
        const routeIndex = allChats.findIndex(
          (chat) => chat.id === initialRouteChatId,
        );
        if (routeIndex >= CHAT_PAGE_SIZE) {
          nextLimit =
            Math.ceil((routeIndex + 1) / CHAT_PAGE_SIZE) * CHAT_PAGE_SIZE;
          visibleChats = allChats.slice(0, nextLimit);
          nextHasMoreChats = allChats.length > nextLimit;
        }
      }

      setSessions(visibleChats);
      setHasMoreChats(nextHasMoreChats);
      setChatLimit(nextLimit);
      cachedSessions = visibleChats;
      cachedHasMoreChats = nextHasMoreChats;
      cachedChatLimit = nextLimit;
      cachedChatsLoaded = true;

      if (
        initialRouteChatId &&
        visibleChats.some((chat) => chat.id === initialRouteChatId)
      ) {
        setActiveSessionId(initialRouteChatId);
        return;
      }

      if (!initialRouteChatId) {
        setActiveSessionId(null);
        setMessages([]);
        return;
      }

      // A newly-created opportunity chat can be ahead of the chat-list fetch.
      // The route is authoritative, so never replace it with an older chat.
      if (initialRouteChatId) {
        setActiveSessionId(initialRouteChatId);
      }
    }
    loadInitialData();
  }, [navigate, routeChatId]);

  useEffect(() => {
    if (!routeChatId) {
      // A first prompt creates the chat and then navigates from /chat to
      // /chat/:id. During that same render cycle the old route can still be
      // visible; do not mistake it for a user reset and abort the new stream.
      if (isSendingRef.current && activeSessionIdRef.current) return;
      if (activeSessionId !== null) {
        streamAbortRef.current?.abort();
        streamAbortRef.current = null;
        isSendingRef.current = false;
        setIsLoading(false);
        setIsStreaming(false);
        setHasStreamingContent(false);
        setChatError(null);
        setActiveSessionId(null);
      }
      return;
    }

    if (!routeChatId || routeChatId === activeSessionId) return;
    // handleSendMessage sets this ref before navigating after creating a new
    // chat. That route change belongs to the same active stream—do not abort
    // the user's first prompt while React catches up with the new route.
    if (activeSessionIdRef.current === routeChatId) {
      setActiveSessionId(routeChatId);
      return;
    }
    streamAbortRef.current?.abort();
    streamAbortRef.current = null;
    isSendingRef.current = false;
    setIsLoading(false);
    setIsStreaming(false);
    setHasStreamingContent(false);
    setChatError(null);
    setActiveSessionId(routeChatId);
  }, [activeSessionId, routeChatId, sessions]);

  useEffect(() => {
    if (!activeSessionId) {
      setMessages([]);
      return;
    }
    // A newly-created chat already owns optimistic user/assistant state. Fetching
    // the empty server history during that stream makes the page appear to reload.
    if (isSendingRef.current) return;

    const sessionIdToLoad = activeSessionId;
    async function loadMessages() {
      const requestedSessionId = sessionIdToLoad;
      setIsMessagesLoading(true);
      try {
        const chatMessages =
          await chatService.getChatMessages(requestedSessionId);
        if (requestedSessionId !== activeSessionIdRef.current) return;
        setMessages(chatMessages);
      } finally {
        // Never leave a new route in a permanent loading state when a previous
        // route's request finishes after navigation.
        if (requestedSessionId === activeSessionIdRef.current) {
          setIsMessagesLoading(false);
        }
      }
    }
    loadMessages();
  }, [activeSessionId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  const uploadFilesForCurrentChat = async (files: File[]): Promise<ChatAttachment[]> => {
    let chatId = activeSessionId || activeSessionIdRef.current;
    if (!chatId) {
      const newSession = await chatService.createChat("New Chat");
      const chatsQueryKey = ["chats", profile?.id, profile?.accountType];
      await queryClient.cancelQueries({ queryKey: chatsQueryKey });
      queryClient.setQueryData<ChatSession[]>(chatsQueryKey, current => [newSession, ...(current || []).filter(session => session.id !== newSession.id)]);
      setSessions(prev => [newSession, ...prev]);
      activeSessionIdRef.current = newSession.id;
      chatId = newSession.id;
    }
    return chatService.uploadAttachments(chatId, files);
  };

  const handleSendMessage = async (directText?: string, attachments: ChatAttachment[] = []) => {
    if (isSendingRef.current || isLoading || isStreaming) return;
    const sourceText = directText ?? inputText;
    if (!sourceText.trim() && !attachments.length) return;

    isSendingRef.current = true;
    const queryText = sourceText.trim();
    setInputText("");
    setIsLoading(true);
    setHasStreamingContent(false);
    setActivityLabel(attachments.length ? `Reading ${attachments.length} file${attachments.length === 1 ? "" : "s"}...` : initialActivityFor(queryText));
    setChatError(null);
    setFailedPrompt(null);
    const controller = new AbortController();
    streamAbortRef.current = controller;
    let targetChatId: string | null = activeSessionId || activeSessionIdRef.current;
    let pendingUserMessage: Message | null = null;
    let needsRouteCommit = Boolean(!activeSessionId && targetChatId);

    try {
      let chatId = targetChatId;
      if (!chatId) {
        const newSession = await chatService.createChat("New Chat");
        const chatsQueryKey = ["chats", profile?.id, profile?.accountType];
        await queryClient.cancelQueries({ queryKey: chatsQueryKey });
        queryClient.setQueryData<ChatSession[]>(chatsQueryKey, current => [
          newSession,
          ...(current || []).filter(session => session.id !== newSession.id),
        ]);
        setSessions((prev) => [newSession, ...prev]);
        // Keep the page on its current stable state until the first upload is
        // complete. Setting activeSessionId here starts the message loader,
        // which races the first attachment message and looks like a reload.
        activeSessionIdRef.current = newSession.id;
        // Do not navigate yet.  A route transition while a first-message file
        // upload is in flight used to reset the new-chat state and lose the
        // first prompt. The attachment must exist on the server first.
        needsRouteCommit = true;
        chatId = newSession.id;
        targetChatId = chatId;
      }

      const userMsg: Message = {
        id: `pending-user-${Date.now()}`,
        chatId,
        sender: "user",
        content: queryText || "Uploaded attachments",
        createdAt: new Date().toISOString(),
      };
      pendingUserMessage = userMsg;
      const uploadedAttachments = attachments;
      if (uploadedAttachments.length) userMsg.attachments = uploadedAttachments;
      if (needsRouteCommit) {
        setActiveSessionId(chatId);
        navigate(`/chat/${chatId}`, { replace: true });
      }
      setMessages((prev) => [...prev, userMsg]);

      setIsStreaming(true);
      await chatService.streamBotResponse(
        chatId,
        queryText,
        (nextMessage) => {
          if (activeSessionIdRef.current !== chatId) return;
          setHasStreamingContent(true);
          setMessages((prev) => {
            const existingIndex = prev.findIndex(
              (message) => message.id === nextMessage.id,
            );
            if (existingIndex === -1) {
              return [...prev, nextMessage];
            }

            return prev.map((message) =>
              message.id === nextMessage.id ? nextMessage : message,
            );
          });
        },
        setActivityLabel,
        controller.signal,
        uploadedAttachments.map(attachment => attachment.id),
      );
      if (activeSessionIdRef.current === chatId) {
        setMessages(await chatService.getChatMessages(chatId));
        await queryClient.invalidateQueries({ queryKey: ["chat-insights", chatId] });
      }
      const refreshedSessions = await chatService.getChats(chatLimit);
      setSessions(refreshedSessions);
      queryClient.setQueryData(["chats", profile?.id, profile?.accountType], refreshedSessions);
      const latestProfile = await profileService.getProfile();
      queryClient.setQueryData(profileQueryKey, latestProfile);
      // A normal chat response must never replay a stale profile theme over a
      // setting the user changed elsewhere. Only apply an explicit theme
      // command from this exact message.
      const requestedTheme = requestedThemeInMessage(queryText);
      if (requestedTheme && latestProfile.themePreference === requestedTheme)
        applyTheme(requestedTheme);
    } catch (err) {
      if (controller.signal.aborted || (err instanceof DOMException && err.name === "AbortError")) {
        setChatError("Response stopped.");
      } else {
        console.error("Error sending message:", err);
        setChatError("Something went wrong. Please try again.");
      }
      if (pendingUserMessage && targetChatId) {
        setFailedPrompt({
          messageId: pendingUserMessage.id,
          chatId: targetChatId,
          content: queryText,
        });
      }
    } finally {
      isSendingRef.current = false;
      if (streamAbortRef.current === controller) {
        streamAbortRef.current = null;
      }
      setIsLoading(false);
      setIsStreaming(false);
      setHasStreamingContent(false);
    }
  };

  const handleStopStreaming = () => {
    streamAbortRef.current?.abort();
  };

  const handleRetryFailedPrompt = async () => {
    if (!failedPrompt || isSendingRef.current || isLoading || isStreaming)
      return;
    const { chatId, content: retryContent } = failedPrompt;
    if (!chatId) return;

    isSendingRef.current = true;
    setChatError(null);
    setIsLoading(true);
    setHasStreamingContent(false);
    setActivityLabel("Understanding your request");
    const controller = new AbortController();
    streamAbortRef.current = controller;

    try {
      setIsStreaming(true);
      await chatService.retryBotResponse(
        chatId,
        (nextMessage) => {
          if (activeSessionIdRef.current !== chatId) return;
          setHasStreamingContent(true);
          setMessages((prev) => {
            const existingIndex = prev.findIndex(
              (message) => message.id === nextMessage.id,
            );
            return existingIndex === -1
              ? [...prev, nextMessage]
              : prev.map((message) =>
                  message.id === nextMessage.id ? nextMessage : message,
                );
          });
        },
        setActivityLabel,
        controller.signal,
      );
      if (activeSessionIdRef.current === chatId) {
        setMessages(await chatService.getChatMessages(chatId));
        await queryClient.invalidateQueries({ queryKey: ["chat-insights", chatId] });
      }
      setFailedPrompt(null);
      setSessions(await chatService.getChats(chatLimit));
      const latestProfile = await profileService.getProfile();
      queryClient.setQueryData(profileQueryKey, latestProfile);
      const requestedTheme = requestedThemeInMessage(retryContent);
      if (requestedTheme && latestProfile.themePreference === requestedTheme)
        applyTheme(requestedTheme);
    } catch (err) {
      console.error("Error retrying message:", err);
      setChatError(
        controller.signal.aborted
          ? "Response stopped."
          : "Something went wrong. Please try again.",
      );
    } finally {
      isSendingRef.current = false;
      if (streamAbortRef.current === controller) streamAbortRef.current = null;
      setIsLoading(false);
      setIsStreaming(false);
      setHasStreamingContent(false);
    }
  };

  useEffect(() => {
    if (
      !profile?.accountType ||
      opportunityContextStartedRef.current ||
      isLoading ||
      isStreaming ||
      isMessagesLoading
    )
      return;
    const rawContext = sessionStorage.getItem("saarthi-opportunity-context");
    if (!rawContext) {
      setIsOpportunityContextLoading(false);
      return;
    }
    try {
      const context = JSON.parse(rawContext) as {
        chatId?: string;
        id?: string;
        title?: string;
        source?: string;
        provider?: string;
        match?: number;
        why?: string;
        applyUrl?: string;
      };
      if (!context.title) {
        sessionStorage.removeItem("saarthi-opportunity-context");
        setIsOpportunityContextLoading(false);
        return;
      }
      // The opportunity page created this dedicated chat already. Wait until
      // that route has become active; never create a second competing stream.
      if (context.chatId && activeSessionId !== context.chatId) return;
      opportunityContextStartedRef.current = true;
      sessionStorage.removeItem("saarthi-opportunity-context");
      const prompt = `Tell me more about this opportunity. Opportunity ID: ${context.id || "not provided"}. Title: ${context.title}. Source: ${context.source || "Verified source"}. Provider: ${context.provider || "not provided"}. Match score: ${context.match || 0}%. Why it matched: ${context.why || "Profile match"}. Apply link: ${context.applyUrl || "Not provided"}. Explain only verified overview, eligibility, documents, benefits, selection process, missing skills, application process, deadline, provider details, and practical AI advice. Clearly identify any detail that cannot be verified.`;
      void handleSendMessage(prompt).finally(() =>
        setIsOpportunityContextLoading(false),
      );
    } catch {
      sessionStorage.removeItem("saarthi-opportunity-context");
      setIsOpportunityContextLoading(false);
    }
  }, [
    activeSessionId,
    isLoading,
    isStreaming,
    isMessagesLoading,
    profile?.accountType,
  ]);

  useEffect(() => {
    if (!profile?.accountType || opportunityContextStartedRef.current || isLoading || isStreaming || isMessagesLoading) return;
    const rawContext = sessionStorage.getItem("saarthi-provider-opportunity-context");
    if (!rawContext) return;
    try {
      const context = JSON.parse(rawContext) as { chatId?: string; id?: string; title?: string; status?: string };
      if (!context.chatId || !context.title || activeSessionId !== context.chatId) return;
      opportunityContextStartedRef.current = true;
      sessionStorage.removeItem("saarthi-provider-opportunity-context");
      const prompt = `I want to manage my opportunity listing. Opportunity ID: ${context.id || "not provided"}. Title: ${context.title}. Current status: ${context.status || "unknown"}. Help me update its details, application link, skills, status, or publishing settings. Only make a change after I explicitly ask for it.`;
      void handleSendMessage(prompt);
    } catch {
      sessionStorage.removeItem("saarthi-provider-opportunity-context");
    }
  }, [activeSessionId, isLoading, isStreaming, isMessagesLoading, profile?.accountType]);

  const activeSession = (sessions || []).find((s) => s.id === activeSessionId);
  useEffect(() => {
    setIsOpportunityPanelOpen(Boolean(activeSessionId));
  }, [activeSessionId]);

  return (
    <div className="flex flex-1 h-full overflow-hidden bg-blue-50 text-blue-950 dark:bg-[#050505] dark:text-[#FFFFFF]">
      <div className="flex-1 flex flex-col h-full overflow-hidden bg-white dark:bg-[#050505]">
        <header className="h-14 border-b border-blue-100 bg-white px-4 md:px-6 flex items-center justify-between shrink-0 dark:border-[rgba(255,255,255,0.08)] dark:bg-[#050505]">
          <h2 className="text-sm font-semibold text-blue-950 truncate dark:text-[#FFFFFF]">
            {activeSession ? activeSession.title : "New Chat"}
          </h2>
          {installPromptEvent && (
            <button
              onClick={handleInstallClick}
              className="inline-flex items-center gap-1.5 rounded-xl border border-blue-100 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-600 hover:bg-blue-100 dark:border-zinc-800 dark:bg-zinc-900 dark:text-blue-400 dark:hover:bg-zinc-800 transition"
            >
              Install App
            </button>
          )}
        </header>

        <div className="scrollbar-thin scrollbar-stable flex-1 overflow-y-auto">
          {isMessagesLoading && messages.length === 0 && !isLoading ? (
            <div className="mx-auto max-w-4xl space-y-5 px-4 py-5 md:px-6">
              <div className="flex items-start gap-3">
                <Skeleton className="h-8 w-8 rounded-full" />
                <div className="max-w-[70%] flex-1 space-y-2">
                  <Skeleton className="h-3 w-28" />
                  <Skeleton className="h-20 w-full rounded-2xl" />
                </div>
              </div>
              <div className="flex flex-row-reverse items-start gap-3">
                <Skeleton className="h-8 w-8 rounded-full" />
                <div className="max-w-[62%] flex-1 space-y-2">
                  <Skeleton className="ml-auto h-3 w-24" />
                  <Skeleton className="h-16 w-full rounded-2xl" />
                </div>
              </div>
            </div>
          ) : isOpportunityContextLoading && messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center p-6 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-500/10 dark:text-blue-400">
                <Sparkles className="h-6 w-6 animate-pulse" />
              </div>
              <h3 className="mt-4 text-sm font-semibold text-blue-950 dark:text-white">
                Preparing your opportunity conversation
              </h3>
              <p className="mt-1 max-w-sm text-xs text-blue-500 dark:text-zinc-400">
                Loading the verified opportunity context and your match details…
              </p>
            </div>
          ) : messages.length === 0 ? (
            profile?.accountType === "provider" ? (
              <div className="h-full flex flex-col items-center justify-center p-6 text-center text-blue-500 dark:text-[#A1A1AA]">
                <div className="relative mb-6 flex h-28 w-28 items-center justify-center rounded-full border border-blue-100 bg-blue-50 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
                  <div className="absolute h-20 w-20 rounded-full border border-blue-200 dark:border-[rgba(59,130,246,0.32)]" />
                  <div className="absolute h-11 w-11 rounded-full border border-blue-300 dark:border-[#3B82F6]" />
                  <Sparkles className="h-6 w-6 text-blue-600 dark:text-[#3B82F6] animate-pulse" />
                </div>
                 <h3 className="text-base font-bold text-blue-950 mb-2 dark:text-[#FFFFFF]">
                   Welcome to Saarthi AI Recruiter
                 </h3>
                 <p className="max-w-md text-xs mb-6 text-slate-500 dark:text-zinc-400">
                   I will help you draft listings, configure matching rules, and
                   find matching candidates conversationally.
                 </p>

                <div className="w-full max-w-lg space-y-2.5">
                  <div className="text-[11px] font-semibold text-blue-400 dark:text-zinc-500 uppercase tracking-wider mb-2">
                    Contextual Actions
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {[
                      { label: "Create a Job", prompt: "Create a Job" },
                      {
                        label: "Post an Internship",
                        prompt: "Post an Internship",
                      },
                      {
                        label: "Create a Hackathon",
                        prompt: "Create a Hackathon",
                      },
                      {
                        label: "Post a Freelance Project",
                        prompt: "Post a Freelance Project",
                      },
                      {
                        label: "Create an Opportunity",
                        prompt: "Create an Opportunity",
                      },
                    ].map((item) => (
                      <button
                        key={item.label}
                        onClick={() => handleSendMessage(item.prompt)}
                        className="rounded-xl border border-blue-100 bg-white hover:bg-blue-50/50 p-3 text-left text-xs font-semibold text-blue-950 shadow-sm transition dark:border-zinc-800 dark:bg-zinc-900 dark:text-white dark:hover:bg-zinc-800 flex items-center justify-between"
                      >
                        <span>{item.label}</span>
                        <ArrowRight className="h-3.5 w-3.5 text-blue-500 shrink-0" />
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            ) : (
              <div className="h-full flex flex-col items-center justify-center p-6 text-center text-blue-500 dark:text-[#A1A1AA]">
                <div className="relative mb-6 flex h-36 w-36 items-center justify-center rounded-full border border-blue-100 bg-blue-50 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
                  <div className="absolute h-24 w-24 rounded-full border border-blue-200 dark:border-[rgba(59,130,246,0.32)]" />
                  <div className="absolute h-14 w-14 rounded-full border border-blue-300 dark:border-[#3B82F6]" />
                  <div className="absolute h-1.5 w-14 origin-left animate-pulse rounded-full bg-blue-500/70" />
                  <Crosshair className="h-8 w-8 text-blue-600 dark:text-[#3B82F6]" />
                </div>
                <h3 className="text-sm font-semibold text-blue-950 mb-1 dark:text-[#FFFFFF]">
                  Tell me the user profile. I will find useful matches.
                </h3>
                <p className="max-w-sm text-xs mb-4 text-slate-500 dark:text-zinc-400">
                  Ask in your own words. Saarthi will use your profile and
                  verified data only when relevant.
                </p>
              </div>
            )
          ) : (
            <>
              {messages.map((msg) => (
                <ChatMessage
                  key={msg.id}
                  message={msg}
                  profile={profile}
                  onPromptAction={handleSendMessage}
                  showRetry={failedPrompt?.messageId === msg.id}
                  isRetrying={isLoading || isStreaming}
                  onRetry={handleRetryFailedPrompt}
                />
              ))}
              {/* Keep an assistant bubble visible from submit until completion. */}
              {isLoading && <TypingIndicator label={activityLabel} />}
              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        <footer className="px-4 pb-7 pt-3 md:px-6 md:pb-8 bg-white shrink-0 dark:bg-[#050505]">
          {chatError && (
            <div className="mx-auto mb-2 flex max-w-3xl items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200">
              <span>{chatError}</span>
              <button
                type="button"
                onClick={() => setChatError(null)}
                className="font-semibold hover:underline"
              >
                Dismiss
              </button>
            </div>
          )}
          <ChatInput
            value={inputText}
            onChange={setInputText}
            onUpload={uploadFilesForCurrentChat}
            onSend={(attachments) => handleSendMessage(undefined, attachments)}
            onCancel={handleStopStreaming}
            isLoading={isLoading || isStreaming}
            placeholder="Message Saarthi AI..."
          />
        </footer>
      </div>

      <InsightsPanel
        chatId={activeSessionId}
        refreshKey={messages.length + (isLoading ? 1 : 0)}
        open={isOpportunityPanelOpen}
        onToggle={() => setIsOpportunityPanelOpen((prev) => !prev)}
        onAction={handleSendMessage}
      />
    </div>
  );
}
