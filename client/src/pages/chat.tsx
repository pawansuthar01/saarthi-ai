import { useMemo, useState, useEffect, useRef } from 'react';
import { Crosshair, Lightbulb, PanelRightClose, PanelRightOpen, Route, Sparkles, Target } from 'lucide-react';
import { useNavigate, useParams } from 'react-router-dom';
import ChatSidebar from '@/components/chat/chat-sidebar';
import ChatMessage from '@/components/chat/chat-message';
import ChatInput from '@/components/chat/chat-input';
import TypingIndicator from '@/components/chat/typing';
import { chatService, ChatSession, Message } from '@/services/chat';
import { useProfile } from '@/hooks/use-profile';
import Skeleton from '@/components/ui/skeleton';

const CHAT_PAGE_SIZE = 10;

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
  const [isChatsLoading, setIsChatsLoading] = useState(() => !cachedChatsLoaded);
  const [isMoreChatsLoading, setIsMoreChatsLoading] = useState(false);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isMessagesLoading, setIsMessagesLoading] = useState(false);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isOpportunityPanelOpen, setIsOpportunityPanelOpen] = useState(false);
  const { data: profile = null } = useProfile();

  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const initialRouteChatIdRef = useRef(routeChatId);
  const activeSessionIdRef = useRef<string | null>(null);

  useEffect(() => {
    activeSessionIdRef.current = activeSessionId;
  }, [activeSessionId]);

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
    async function loadInitialData() {
      if (cachedChatsLoaded) {
        if (routeChatId && cachedSessions.some(chat => chat.id === routeChatId)) {
          setActiveSessionId(routeChatId);
          return;
        }

        if (!routeChatId) {
          setActiveSessionId(null);
          setMessages([]);
        }
        return;
      }

      setIsChatsLoading(true);
      const oldChats = await chatService.getChats(CHAT_PAGE_SIZE + 1);
      const safeChats = oldChats || [];
      let visibleChats = safeChats.slice(0, CHAT_PAGE_SIZE);
      let nextLimit = CHAT_PAGE_SIZE;
      let nextHasMoreChats = safeChats.length > CHAT_PAGE_SIZE;
      const initialRouteChatId = initialRouteChatIdRef.current;

      if (initialRouteChatId && !visibleChats.some(chat => chat.id === initialRouteChatId)) {
        const allChats = await chatService.getChats();
        const routeIndex = allChats.findIndex(chat => chat.id === initialRouteChatId);
        if (routeIndex >= CHAT_PAGE_SIZE) {
          nextLimit = Math.ceil((routeIndex + 1) / CHAT_PAGE_SIZE) * CHAT_PAGE_SIZE;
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

      if (initialRouteChatId && visibleChats.some(chat => chat.id === initialRouteChatId)) {
        setActiveSessionId(initialRouteChatId);
        return;
      }

      if (!initialRouteChatId) {
        setActiveSessionId(null);
        setMessages([]);
        return;
      }

      if (initialRouteChatId && visibleChats.length > 0) {
        setActiveSessionId(visibleChats[0].id);
        navigate(`/chat/${visibleChats[0].id}`, { replace: true });
      }
      setIsChatsLoading(false);
    }
    loadInitialData().finally(() => setIsChatsLoading(false));
  }, [navigate, routeChatId]);

  useEffect(() => {
    if (!routeChatId) {
      if (activeSessionId !== null) {
        setActiveSessionId(null);
      }
      return;
    }

    if (!routeChatId || routeChatId === activeSessionId) return;
    if (sessions.some(chat => chat.id === routeChatId)) {
      setActiveSessionId(routeChatId);
    }
  }, [activeSessionId, routeChatId, sessions]);

  useEffect(() => {
    if (!activeSessionId) {
      setMessages([]);
      return;
    }

    const sessionIdToLoad = activeSessionId;
    async function loadMessages() {
      const requestedSessionId = sessionIdToLoad;
      setIsMessagesLoading(true);
      const chatMessages = await chatService.getChatMessages(requestedSessionId);
      if (requestedSessionId !== activeSessionIdRef.current) return;
      setMessages(chatMessages);
      setIsMessagesLoading(false);
    }
    loadMessages();
  }, [activeSessionId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const removeEmptyNewChat = async (chatId: string | null) => {
    if (!chatId) return;
    const activeSession = sessions.find(session => session.id === chatId);
    if (activeSession?.title !== 'New Chat') return;

    const activeMessages = await chatService.getChatMessages(chatId);
    if (activeMessages.length > 0) return;

    await chatService.deleteChat(chatId);
    setSessions(prev => prev.filter(session => session.id !== chatId));
    cachedSessions = cachedSessions.filter(session => session.id !== chatId);
  };

  const handleNewChat = async () => {
    if (activeSessionId) {
      const activeSession = sessions.find(session => session.id === activeSessionId);
      const activeMessages = await chatService.getChatMessages(activeSessionId);

      if (activeSession?.title === 'New Chat' && activeMessages.length === 0) {
        navigate(`/chat/${activeSessionId}`);
        return;
      }
    }

    const title = 'New Chat';
    const newSession = await chatService.createChat(title);
    setSessions(prev => [newSession, ...prev]);
    setActiveSessionId(newSession.id);
    setMessages([]);
    setInputText('');
    navigate(`/chat/${newSession.id}`);
  };

  const handleSelectSession = async (id: string) => {
    if (id === activeSessionId) return;
    await removeEmptyNewChat(activeSessionId);
    setActiveSessionId(id);
    navigate(`/chat/${id}`);
  };

  const handleShowMoreChats = async () => {
    setIsMoreChatsLoading(true);
    const nextLimit = chatLimit + CHAT_PAGE_SIZE;
    const chats = await chatService.getChats(nextLimit + 1);
    setSessions(chats.slice(0, nextLimit));
    setHasMoreChats(chats.length > nextLimit);
    setChatLimit(nextLimit);
    setIsMoreChatsLoading(false);
  };

  const handleSendMessage = async (directText?: string) => {
    if (isLoading || isStreaming) return;
    const sourceText = directText ?? inputText;
    if (!sourceText.trim()) return;

    const queryText = sourceText.trim();
    setInputText('');
    setIsLoading(true);

    try {
      let chatId = activeSessionId;
      if (!chatId) {
        const newSession = await chatService.createChat(queryText.slice(0, 42));
        setSessions(prev => [newSession, ...prev]);
        setActiveSessionId(newSession.id);
        activeSessionIdRef.current = newSession.id;
        navigate(`/chat/${newSession.id}`, { replace: true });
        chatId = newSession.id;
      }

      const userMsg = await chatService.sendMessage(chatId, queryText);
      setMessages(prev => [...prev, userMsg]);
      const updatedSessions = await chatService.getChats(chatLimit);
      setSessions(updatedSessions);

      setIsStreaming(true);
      await chatService.streamBotResponse(chatId, queryText, nextMessage => {
        if (activeSessionIdRef.current !== chatId) return;
        setIsLoading(false);
        setMessages(prev => {
          const existingIndex = prev.findIndex(message => message.id === nextMessage.id);
          if (existingIndex === -1) {
            return [...prev, nextMessage];
          }

          return prev.map(message => (
            message.id === nextMessage.id ? nextMessage : message
          ));
        });
      });
      setSessions(await chatService.getChats(chatLimit));
    } catch (err) {
      console.error('Error sending message:', err);
    } finally {
      setIsLoading(false);
      setIsStreaming(false);
    }
  };

  const activeSession = (sessions || []).find(s => s.id === activeSessionId);
  const promptChips = [
    'Find benefits for a Rajasthan BCA student',
    'Compare scholarship and skill programs',
    'Build a 7-day action plan',
  ];
  const opportunities = useMemo(() => {
    const assistantMessages = messages.filter(message => message.sender === 'assistant');
    if (assistantMessages.length === 0) {
      return [];
    }

    return assistantMessages.slice(-3).map((message, index) => {
      const cardsBlock = message.blocks?.find(block => block.type === 'cards');
      if (cardsBlock && cardsBlock.type === 'cards' && cardsBlock.cards[0]) {
        const card = cardsBlock.cards[0];
        const scoreValue = card.meta?.Match || card.meta?.Fit || `${84 - index * 4}%`;
        return {
          title: card.title,
          score: Number.parseInt(scoreValue, 10) || 80 - index * 4,
          status: card.meta?.Priority || card.meta?.Type || 'Insight',
        };
      }

      const text = message.content.toLowerCase();
      const title = text.includes('marketing')
        ? 'Marketing automation'
        : text.includes('scholarship') || text.includes('benefit')
          ? 'Benefit recommendation'
        : text.includes('support')
          ? 'Support copilot'
          : text.includes('sales')
            ? 'Sales intelligence'
            : text.includes('workflow')
              ? 'Workflow automation'
              : 'AI insight';
      return {
        title,
        score: text.includes('quick win') ? 88 : 80 - index * 4,
        status: text.includes('strategic') ? 'Plan' : 'Idea',
      };
    });
  }, [messages]);
  const hasOpportunityData = opportunities.length > 0;
  const nextBestAction = opportunities[0]
    ? `Create a practical action plan for ${opportunities[0].title} with required data, missing documents, risks, and first 7 days of tasks.`
    : 'Create a practical action plan for the best recommendation with required data, risks, and first 7 days of tasks.';
  const opportunityActions = [
    {
      label: 'Next best action',
      description: 'Ask for a roadmap after finding one strong match.',
      icon: Route,
      prompt: nextBestAction,
    },
    {
      label: 'Compare matches',
      description: 'Score fit, effort, deadline, and first task.',
      icon: Target,
      prompt: 'Compare my top recommendations by fit, effort, deadline, missing data, and first task.',
    },
    {
      label: 'Find more matches',
      description: 'Suggest more useful recommendations from context.',
      icon: Lightbulb,
      prompt: 'Suggest three more useful recommendations based on the user profile and goal.',
    },
  ];
  const primaryOpportunity = opportunities[0];

  useEffect(() => {
    if (hasOpportunityData) {
      setIsOpportunityPanelOpen(true);
    }
  }, [hasOpportunityData, activeSessionId]);

  return (
    <div className="flex h-screen w-full overflow-hidden bg-blue-50 text-blue-950 dark:bg-[#050505] dark:text-[#FFFFFF]">
      <ChatSidebar
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSession={handleSelectSession}
        onNewChat={handleNewChat}
        profile={profile}
        isProfileLoading={!profile}
        isChatsLoading={isChatsLoading}
        hasMoreChats={hasMoreChats}
        isMoreChatsLoading={isMoreChatsLoading}
        onShowMoreChats={handleShowMoreChats}
      />

      <div className="flex-1 flex flex-col h-full overflow-hidden bg-white dark:bg-[#050505]">
        <header className="h-14 border-b border-blue-100 bg-white px-4 md:px-6 flex items-center shrink-0 dark:border-[rgba(255,255,255,0.08)] dark:bg-[#050505]">
          <h2 className="text-sm font-semibold text-blue-950 truncate dark:text-[#FFFFFF]">
            {activeSession ? activeSession.title : 'New Chat'}
          </h2>
        </header>

        <div className="scrollbar-thin scrollbar-stable flex-1 overflow-y-auto">
          {isMessagesLoading ? (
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
          ) : messages.length === 0 ? (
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
              <p className="mb-5 max-w-sm text-xs">
                Pick a starter prompt or write your own question.
              </p>
              <div className="flex max-w-xl flex-wrap justify-center gap-2">
                {promptChips.map(prompt => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => setInputText(prompt)}
                    className="rounded-full border border-blue-100 bg-white px-3 py-2 text-xs font-medium text-blue-700 hover:border-blue-300 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF] dark:hover:border-[#3B82F6]"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <>
              {messages.map(msg => (
                <ChatMessage
                  key={msg.id}
                  message={msg}
                  profile={profile}
                  onPromptAction={handleSendMessage}
                />
              ))}
              {isLoading && !isStreaming && <TypingIndicator />}
              <div ref={messagesEndRef} />
            </>
          )}
        </div>

        <footer className="px-4 pb-7 pt-3 md:px-6 md:pb-8 bg-white shrink-0 dark:bg-[#050505]">
          <ChatInput
            value={inputText}
            onChange={setInputText}
            onSend={() => handleSendMessage()}
            isLoading={isLoading || isStreaming}
            placeholder="Message Copilot..."
          />
        </footer>
      </div>

      {hasOpportunityData && (
        <aside className={`hidden h-full shrink-0 animate-slide-left-fade-in overflow-hidden border-l border-blue-100 bg-blue-50/70 transition-[width] duration-200 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] xl:flex xl:flex-col ${
          isOpportunityPanelOpen ? 'w-80 p-4' : 'w-24 p-3'
        }`}>
        <div className={`mb-4 flex items-center ${isOpportunityPanelOpen ? 'justify-between' : 'justify-center'}`}>
          {isOpportunityPanelOpen && (
            <div className="flex items-center gap-2 text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">
              <Sparkles className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />
              Insights Panel
            </div>
          )}
          <button
            type="button"
            onClick={() => setIsOpportunityPanelOpen(prev => !prev)}
            className="rounded-lg border border-transparent p-2 text-blue-600 hover:border-blue-100 hover:bg-white hover:text-blue-950 dark:text-[#A1A1AA] dark:hover:border-[rgba(255,255,255,0.08)] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-[#FFFFFF]"
            title={isOpportunityPanelOpen ? 'Collapse panel' : 'Expand panel'}
            aria-label={isOpportunityPanelOpen ? 'Collapse insights panel' : 'Expand insights panel'}
          >
            {isOpportunityPanelOpen ? <PanelRightClose className="h-5 w-5" /> : <PanelRightOpen className="h-5 w-5" />}
          </button>
        </div>

        {isOpportunityPanelOpen ? (
          <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto pr-1">
            <div className="space-y-3">
              {opportunities.map(item => (
                <div key={`${item.title}-${item.score}`} className="rounded-xl border border-blue-100 bg-white p-3 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">{item.title}</div>
                      <div className="mt-1 flex items-center gap-2 text-xs text-blue-500 dark:text-[#A1A1AA]">
                        <Lightbulb className="h-3.5 w-3.5" />
                        {item.status}
                      </div>
                    </div>
                    <div className="rounded-full bg-blue-100 px-2 py-1 text-xs font-bold text-blue-700 dark:bg-[rgba(59,130,246,0.18)] dark:text-[#3B82F6]">
                      {item.score}
                    </div>
                  </div>
                  <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-blue-100 dark:bg-[rgba(255,255,255,0.08)]">
                    <div className="h-full rounded-full bg-blue-600 dark:bg-[#3B82F6]" style={{ width: `${item.score}%` }} />
                  </div>
                  <button
                    type="button"
                    className="mt-3 flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:text-blue-900 dark:text-[#A1A1AA] dark:hover:text-[#FFFFFF]"
                  >
                    <Target className="h-3.5 w-3.5" />
                    Save insight
                  </button>
                </div>
              ))}
            </div>
            <div className="mt-4 space-y-2">
              {opportunityActions.map(action => {
                const ActionIcon = action.icon;
                return (
                  <button
                    key={action.label}
                    type="button"
                    onClick={() => setInputText(action.prompt)}
                    className="w-full rounded-xl border border-blue-100 bg-white p-3 text-left text-xs text-blue-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]"
                  >
                    <div className="mb-1.5 flex items-center gap-2 font-semibold text-blue-950 dark:text-[#FFFFFF]">
                      <ActionIcon className="h-3.5 w-3.5" />
                      {action.label}
                    </div>
                    {action.description}
                  </button>
                );
              })}
            </div>
          </div>
        ) : (
          <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto pr-1">
          <div className="flex flex-col items-center gap-2">
            {primaryOpportunity && (
              <div className="w-full rounded-xl border border-blue-100 bg-white p-2 text-center dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
                <div className="mx-auto mb-1 flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-blue-600 dark:bg-[rgba(59,130,246,0.14)] dark:text-[#3B82F6]">
                  <Sparkles className="h-4 w-4" />
                </div>
                <div className="truncate text-[11px] font-semibold text-blue-950 dark:text-[#FFFFFF]" title={primaryOpportunity.title}>
                  {primaryOpportunity.title}
                </div>
                <div className="mt-1 text-[10px] text-blue-500 dark:text-[#A1A1AA]">
                  {primaryOpportunity.status}
                </div>
                <div className="mt-1 rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-[rgba(59,130,246,0.18)] dark:text-[#3B82F6]">
                  {primaryOpportunity.score}
                </div>
                <button
                  type="button"
                  className="mt-2 flex h-8 w-full items-center justify-center rounded-lg text-blue-600 transition hover:bg-blue-50 hover:text-blue-950 dark:text-[#A1A1AA] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]"
                  title="Save insight"
                  aria-label="Save insight"
                >
                  <Target className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
            {opportunityActions.map(action => {
              const ActionIcon = action.icon;
              return (
                <button
                  key={action.label}
                  type="button"
                  onClick={() => setInputText(action.prompt)}
                  className="flex h-10 w-10 items-center justify-center rounded-lg border border-blue-100 bg-white text-blue-600 transition hover:border-blue-200 hover:bg-blue-50 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]"
                  title={action.label}
                  aria-label={action.label}
                >
                  <ActionIcon className="h-4 w-4" />
                </button>
              );
            })}
          </div>
          </div>
        )}
        </aside>
      )}
    </div>
  );
}
