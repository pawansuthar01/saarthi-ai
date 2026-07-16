import { useState } from 'react';
import { ArrowUpRight, Bot, CheckCircle2, HelpCircle, ListChecks, Table2, User } from 'lucide-react';
import { AIBlock, Message } from '@/services/chat';
import { UserProfile } from '@/services/profile';

interface ChatMessageProps {
  message: Message;
  profile: UserProfile | null;
  onPromptAction?: (prompt: string) => void;
}

function QuestionFormBlock({
  block,
  onPromptAction,
}: {
  block: Extract<AIBlock, { type: 'questions' }>;
  onPromptAction?: (prompt: string) => void;
}) {
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [showErrors, setShowErrors] = useState(false);

  const updateAnswer = (question: string, value: string) => {
    setAnswers(prev => ({ ...prev, [question]: value }));
    if (value.trim()) {
      setShowErrors(false);
    }
  };

  const handleSubmit = () => {
    const missingQuestions = block.questions.filter(item => !answers[item.question]?.trim());
    if (missingQuestions.length > 0) {
      setShowErrors(true);
      return;
    }

    const answerText = block.questions
      .map(item => {
        const value = answers[item.question]?.trim();
        return value ? `${item.question}: ${value}` : null;
      })
      .filter(Boolean)
      .join('\n');

    if (answerText) {
      onPromptAction?.(answerText);
    }
  };

  return (
    <div className="rounded-2xl border border-blue-100 bg-white p-3 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
      {block.title && (
        <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">
          <HelpCircle className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />
          {block.title}
        </div>
      )}
      {block.description && <div className="mb-3 text-xs leading-relaxed text-blue-600 dark:text-[#A1A1AA]">{block.description}</div>}
      <div className="space-y-3">
        {block.questions.map((item, questionIndex) => (
          <label
            key={item.question}
            className={`block rounded-xl border p-3 transition ${
              showErrors && !answers[item.question]?.trim()
                ? 'border-red-300 bg-red-50 dark:border-red-500/50 dark:bg-red-500/10'
                : 'border-transparent bg-blue-50 dark:bg-[rgba(255,255,255,0.04)]'
            }`}
          >
            <span className={`mb-2 block text-sm font-semibold ${
              showErrors && !answers[item.question]?.trim()
                ? 'text-red-700 dark:text-red-300'
                : 'text-blue-950 dark:text-[#FFFFFF]'
            }`}>{item.question}</span>
            {item.options && (
              <div className="mb-2 flex flex-wrap gap-2">
                {item.options.map(option => {
                  const isSelected = answers[item.question] === option;
                  return (
                    <button
                      key={option}
                      type="button"
                      onClick={() => updateAnswer(item.question, option)}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                        isSelected
                          ? 'border-blue-600 bg-blue-600 text-white dark:border-[#3B82F6] dark:bg-[#3B82F6]'
                          : 'border-blue-100 bg-white text-blue-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]'
                      }`}
                    >
                      {option}
                    </button>
                  );
                })}
              </div>
            )}
            <textarea
              value={answers[item.question] || ''}
              onChange={event => updateAnswer(item.question, event.target.value)}
              rows={questionIndex === block.questions.length - 1 ? 3 : 2}
              placeholder={item.placeholder || 'Type your answer'}
              className={`scrollbar-thin w-full resize-none rounded-lg border bg-white px-3 py-2 text-sm text-blue-950 outline-none transition dark:bg-[#111111] dark:text-[#FFFFFF] ${
                showErrors && !answers[item.question]?.trim()
                  ? 'border-red-300 focus:border-red-500 dark:border-red-500/50 dark:focus:border-red-400'
                  : 'border-blue-100 focus:border-blue-400 dark:border-[rgba(255,255,255,0.08)] dark:focus:border-[#3B82F6]'
              }`}
            />
            {showErrors && !answers[item.question]?.trim() && (
              <span className="mt-1.5 block text-[11px] font-medium text-red-600 dark:text-red-300">
                Please answer this question.
              </span>
            )}
          </label>
        ))}
      </div>
      <div className="mt-3 flex justify-end">
        <button
          type="button"
          onClick={handleSubmit}
          className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-700 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
        >
          Submit answers
        </button>
      </div>
    </div>
  );
}

function RichResponseRenderer({ blocks, onPromptAction }: { blocks: AIBlock[]; onPromptAction?: (prompt: string) => void }) {
  return (
    <div className="flex w-full flex-col gap-3">
      {blocks.map((block, index) => {
        if (block.type === 'text') {
          return (
            <div key={index} className="rounded-2xl border border-blue-100 bg-white p-3 text-sm text-blue-950 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
              {block.content}
            </div>
          );
        }

        if (block.type === 'summary') {
          return (
            <div key={index} className="rounded-2xl border border-blue-100 bg-white p-3 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
              {block.title && <div className="mb-3 text-xs font-semibold uppercase tracking-wide text-blue-500 dark:text-[#A1A1AA]">{block.title}</div>}
              <div className="grid gap-2 sm:grid-cols-2">
                {block.fields.map(field => (
                  <div key={`${field.label}-${field.value}`} className="rounded-xl bg-blue-50 p-2.5 dark:bg-[rgba(255,255,255,0.06)]">
                    <div className="text-[11px] text-blue-500 dark:text-[#A1A1AA]">{field.label}</div>
                    <div className="mt-0.5 truncate text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">{field.value}</div>
                  </div>
                ))}
              </div>
            </div>
          );
        }

        if (block.type === 'cards') {
          return (
            <div key={index} className="rounded-2xl border border-blue-100 bg-white p-3 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
              {block.title && <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]"><ListChecks className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />{block.title}</div>}
              <div className="grid gap-2">
                {block.cards.map(card => (
                  <div key={card.title} className="rounded-xl border border-blue-100 bg-blue-50 p-3 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.04)]">
                    <div className="text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">{card.title}</div>
                    {card.description && <div className="mt-1 text-xs leading-relaxed text-blue-600 dark:text-[#A1A1AA]">{card.description}</div>}
                    {card.source && (
                      <div className="mt-2 rounded-lg bg-white px-2.5 py-2 text-[11px] text-blue-600 dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA]">
                        <span className="font-semibold text-blue-900 dark:text-[#FFFFFF]">Source:</span> {card.source}
                      </div>
                    )}
                    {card.meta && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {Object.entries(card.meta).map(([label, value]) => (
                          <span key={label} className="rounded-full bg-white px-2 py-1 text-[10px] font-semibold text-blue-700 dark:bg-[rgba(59,130,246,0.14)] dark:text-[#3B82F6]">
                            {label}: {value}
                          </span>
                        ))}
                      </div>
                    )}
                    {(card.cta || card.actions) && (
                      <div className="mt-3 flex flex-wrap gap-2">
                        {card.cta && (
                          <button
                            type="button"
                            onClick={() => onPromptAction?.(card.prompt || card.cta || card.title)}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-blue-700 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                          >
                            {card.cta}
                            <ArrowUpRight className="h-3.5 w-3.5" />
                          </button>
                        )}
                        {card.actions?.map(action => (
                          <button
                            key={action.label}
                            type="button"
                            onClick={() => onPromptAction?.(action.prompt)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-blue-100 bg-white px-3 py-1.5 text-xs font-semibold text-blue-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]"
                          >
                            {action.label}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          );
        }

        if (block.type === 'questions') {
          return <QuestionFormBlock key={index} block={block} onPromptAction={onPromptAction} />;
        }

        if (block.type === 'table') {
          return (
            <div key={index} className="overflow-hidden rounded-2xl border border-blue-100 bg-white shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
              {block.title && <div className="flex items-center gap-2 border-b border-blue-100 px-3 py-2.5 text-sm font-semibold text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF]"><Table2 className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />{block.title}</div>}
              <div className="scrollbar-thin overflow-x-auto">
                <table className="w-full min-w-[420px] text-left text-xs">
                  <thead className="bg-blue-50 text-blue-600 dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA]">
                    <tr>
                      {block.columns.map(column => <th key={column} className="px-3 py-2 font-semibold">{column}</th>)}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-blue-100 text-blue-950 dark:divide-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF]">
                    {block.rows.map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {row.map((cell, cellIndex) => <td key={`${rowIndex}-${cellIndex}`} className="px-3 py-2 align-top">{cell}</td>)}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          );
        }

        if (block.type === 'steps' || block.type === 'list') {
          const items = block.type === 'steps' ? block.steps : block.items;
          return (
            <div key={index} className="rounded-2xl border border-blue-100 bg-white p-3 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
              {block.title && <div className="mb-3 text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">{block.title}</div>}
              <div className="space-y-2">
                {items.map((item, itemIndex) => (
                  <div key={`${itemIndex}-${item}`} className="flex gap-2 text-sm text-blue-950 dark:text-[#FFFFFF]">
                    {block.type === 'steps' ? (
                      <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-600 text-[10px] font-bold text-white dark:bg-[#3B82F6]">{itemIndex + 1}</span>
                    ) : (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                    )}
                    <span className="leading-relaxed">{item}</span>
                  </div>
                ))}
              </div>
            </div>
          );
        }

        return null;
      })}
    </div>
  );
}

export default function ChatMessage({ message, profile, onPromptAction }: ChatMessageProps) {
  const isAssistant = message.sender === 'assistant';
  const initials = (profile?.name || 'User')
    .split(' ')
    .map(part => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const avatar = isAssistant ? (
    <div className="w-8 h-8 rounded-full bg-blue-600 border border-blue-700 flex items-center justify-center text-white dark:bg-[#3B82F6] dark:border-[rgba(255,255,255,0.08)]">
      <Bot className="w-5 h-5" />
    </div>
  ) : profile?.avatar ? (
    <img
      src={profile.avatar}
      alt={profile.name}
      className="w-8 h-8 rounded-full object-cover border border-blue-100 dark:border-[rgba(255,255,255,0.08)]"
    />
  ) : (
    <div className="w-8 h-8 rounded-full bg-blue-100 border border-blue-200 flex items-center justify-center text-xs font-bold text-blue-800 dark:bg-[rgba(20,20,20,0.55)] dark:border-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF]">
      {initials || <User className="w-5 h-5" />}
    </div>
  );

  return (
    <div className="w-full px-4 py-3 md:px-6">
      <div className={`mx-auto flex max-w-4xl ${isAssistant ? 'justify-start' : 'justify-end'}`}>
        <div className={`flex max-w-[86%] items-start gap-3 ${isAssistant ? 'flex-row' : 'flex-row-reverse'}`}>
          <div className="shrink-0 pt-0.5">{avatar}</div>

          <div className={`min-w-0 ${isAssistant ? 'items-start' : 'items-end'} flex flex-col gap-1.5`}>
            <div className={`flex items-baseline gap-2 ${isAssistant ? 'justify-start' : 'justify-end'}`}>
              <span className="text-xs font-semibold text-blue-900 dark:text-[#FFFFFF]">
                {isAssistant ? 'AI Copilot' : profile?.name || 'User'}
              </span>
              <span className="text-[10px] text-blue-400 dark:text-[#A1A1AA]">
                {new Date(message.createdAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </span>
            </div>

            <div className={`max-w-full rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap break-words text-left shadow-sm ${
              isAssistant
                ? 'rounded-tl-md bg-blue-50 text-blue-950 ring-1 ring-blue-100 dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF] dark:ring-[rgba(255,255,255,0.08)] dark:backdrop-blur-xl'
                : 'rounded-tr-md bg-blue-600 text-white dark:bg-[#3B82F6] dark:text-[#FFFFFF] dark:ring-1 dark:ring-white/10'
            }`}>
              {message.content}
            </div>

            {isAssistant && message.blocks && message.blocks.length > 0 && <RichResponseRenderer blocks={message.blocks} onPromptAction={onPromptAction} />}
          </div>
        </div>
      </div>
    </div>
  );
}
