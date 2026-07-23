import { useState } from 'react';
import { ArrowUpRight, CheckCircle2, FileText, HelpCircle, Image, ListChecks, RotateCcw, Table2, User } from 'lucide-react';
import Logo from '@/components/ui/logo';
import { AIBlock, chatService, Message } from '@/services/chat';
import { UserProfile } from '@/services/profile';

// ───────────────────────────────────────────────────────────────────────────────────
// Lightweight inline markdown renderer
// Handles: **bold**, paragraph breaks (blank line), line breaks (\n)
// No external dependency needed.
// ───────────────────────────────────────────────────────────────────────────────────
function renderInlineMarkdown(text: string): React.ReactNode[] {
  // Split on **bold** segments
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={i} className="font-semibold">{part.slice(2, -2)}</strong>;
    }
    return renderTextWithActions(part, i);
  });
}

function renderTextWithActions(text: string, keyPrefix: number): React.ReactNode[] {
  const pattern = /(https?:\/\/[^\s]+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\+?\d[\d\s()\-]{7,}\d)/g;
  return text.split(pattern).filter(Boolean).map((part, index) => {
    const key = `${keyPrefix}-${index}`;
    if (/^https?:\/\//i.test(part)) return <a key={key} href={part} target="_blank" rel="noreferrer" className="mx-0.5 inline-flex rounded-md bg-blue-100 px-1.5 py-0.5 font-semibold text-blue-700 hover:bg-blue-200 dark:bg-blue-500/15 dark:text-blue-300 dark:hover:bg-blue-500/25">Open link</a>;
    if (/^[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}$/.test(part)) return <a key={key} href={`mailto:${part}`} className="mx-0.5 inline-flex rounded-md bg-blue-100 px-1.5 py-0.5 font-semibold text-blue-700 hover:bg-blue-200 dark:bg-blue-500/15 dark:text-blue-300 dark:hover:bg-blue-500/25">Email</a>;
    if (/^\+?\d[\d\s()\-]{7,}\d$/.test(part)) return <a key={key} href={`tel:${part.replace(/[^+\d]/g, '')}`} className="mx-0.5 inline-flex rounded-md bg-blue-100 px-1.5 py-0.5 font-semibold text-blue-700 hover:bg-blue-200 dark:bg-blue-500/15 dark:text-blue-300 dark:hover:bg-blue-500/25">Call</a>;
    const quoted = part.split(/("[^"\n]+")/g);
    return <span key={key}>{quoted.map((segment, segmentIndex) => {
      if (segment.startsWith('"') && segment.endsWith('"')) {
        return <span key={segmentIndex} className="underline decoration-blue-400/70 underline-offset-2 dark:decoration-blue-300/70">{segment}</span>;
      }
      return segment;
    })}</span>;
  });
}

function InlineMarkdown({ content, className }: { content: string; className?: string }) {
  // Split into paragraphs on blank lines, then handle single newlines within each
  const paragraphs = content.split(/\n{2,}/);
  return (
    <div className={className}>
      {paragraphs.map((para, pIdx) => {
        const lines = para.split('\n');
        return (
          <p key={pIdx} className={pIdx > 0 ? 'mt-3' : ''}>
            {lines.map((line, lIdx) => (
              <span key={lIdx}>
                {renderInlineMarkdown(line)}
                {lIdx < lines.length - 1 && <br />}
              </span>
            ))}
          </p>
        );
      })}
    </div>
  );
}

interface ChatMessageProps {
  message: Message;
  profile: UserProfile | null;
  onPromptAction?: (prompt: string) => void;
  onRetry?: () => void;
  showRetry?: boolean;
  isRetrying?: boolean;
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
    if (block.questions.length === 1) {
      const q = block.questions[0];
      if (q.options && q.options.includes(value)) {
        onPromptAction?.(value);
      }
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

  const showSubmitButton = !(block.questions.length === 1 && block.questions[0].options);

  return (
    <div className="rounded-2xl border border-blue-100 bg-white p-3 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
      {block.title && (
        <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">
          <HelpCircle className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />
          {renderInlineMarkdown(block.title)}
        </div>
      )}
      {block.description && <div className="mb-3 text-xs leading-relaxed text-blue-600 dark:text-[#A1A1AA]">{renderInlineMarkdown(block.description)}</div>}
      <div className="space-y-3">
        {block.questions.map((item, questionIndex) => (
          <label
            key={item.question}
            className={`block rounded-xl border p-3 transition ${showErrors && !answers[item.question]?.trim()
              ? 'border-red-300 bg-red-50 dark:border-red-500/50 dark:bg-red-500/10'
              : 'border-transparent bg-blue-50 dark:bg-[rgba(255,255,255,0.04)]'
              }`}
          >
            <span className={`mb-2 block text-sm font-semibold ${showErrors && !answers[item.question]?.trim()
              ? 'text-red-700 dark:text-red-300'
              : 'text-blue-950 dark:text-[#FFFFFF]'
              }`}>{renderInlineMarkdown(item.question)}</span>
            {item.options ? (
              <div className="flex flex-wrap gap-2">
                {item.options.map(option => {
                  const isSelected = answers[item.question] === option;
                  return (
                    <button
                      key={option}
                      type="button"
                      onClick={() => updateAnswer(item.question, option)}
                      className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${isSelected
                        ? 'border-blue-600 bg-blue-600 text-white dark:border-[#3B82F6] dark:bg-[#3B82F6]'
                        : 'border-blue-100 bg-white text-blue-750 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]'
                        }`}
                    >
                      {renderInlineMarkdown(option)}
                    </button>
                  );
                })}
              </div>
            ) : (
              <textarea
                value={answers[item.question] || ''}
                onChange={event => updateAnswer(item.question, event.target.value)}
                rows={questionIndex === block.questions.length - 1 ? 3 : 2}
                placeholder={item.placeholder || 'Type your answer'}
                className={`scrollbar-thin w-full resize-none rounded-lg border bg-white px-3 py-2 text-sm text-blue-950 outline-none transition dark:bg-[#111111] dark:text-[#FFFFFF] ${showErrors && !answers[item.question]?.trim()
                  ? 'border-red-300 focus:border-red-500 dark:border-red-500/50 dark:focus:border-red-400'
                  : 'border-blue-100 focus:border-blue-400 dark:border-[rgba(255,255,255,0.08)] dark:focus:border-[#3B82F6]'
                  }`}
              />
            )}
            {showErrors && !answers[item.question]?.trim() && (
              <span className="mt-1.5 block text-[11px] font-medium text-red-600 dark:text-red-300">
                Please answer this question.
              </span>
            )}
          </label>
        ))}
      </div>
      {showSubmitButton && (
        <div className="mt-3 flex justify-end">
          <button
            type="button"
            onClick={handleSubmit}
            className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-700 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
          >
            Submit answers
          </button>
        </div>
      )}
    </div>
  );
}

function RichResponseRenderer({ blocks, onPromptAction }: { blocks: AIBlock[]; onPromptAction?: (prompt: string) => void }) {
  const handleAction = (action: string | undefined) => {
    if (!action) return;
    if (/^https?:\/\//i.test(action)) {
      window.open(action, '_blank', 'noopener,noreferrer');
      return;
    }
    onPromptAction?.(action);
  };

  return (
    <div className="flex w-full flex-col gap-3">
      {(Array.isArray(blocks) ? blocks : []).map((block, index) => {
        if (block.type === 'text') {
          return (
            <div key={index} className="rounded-2xl border border-blue-100 bg-white p-3 text-sm text-blue-950 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
              <InlineMarkdown content={block.content} />
            </div>
          );
        }

        if (block.type === 'summary') {
          return (
            <div key={index} className="rounded-2xl border border-blue-100 bg-white p-3 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
              {block.title && <div className="mb-3 text-xs font-semibold uppercase tracking-wide text-blue-500 dark:text-[#A1A1AA]">{renderInlineMarkdown(block.title)}</div>}
              <div className="grid gap-2 grid-cols-1 sm:grid-cols-2">
                {(Array.isArray(block.fields) ? block.fields : []).map(field => (
                  <div key={`${field.label}-${field.value}`} className="rounded-xl bg-blue-50 p-2 sm:p-2.5 dark:bg-[rgba(255,255,255,0.06)]">
                    <div className="text-[10px] sm:text-[11px] text-blue-500 dark:text-[#A1A1AA]">{renderInlineMarkdown(field.label)}</div>
                    <div className="mt-0.5 truncate text-xs sm:text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">{renderInlineMarkdown(field.value)}</div>
                  </div>
                ))}
              </div>
            </div>
          );
        }

        if (block.type === 'cards') {
          return (
            <div key={index} className="rounded-2xl border border-blue-100 bg-white p-2.5 sm:p-3 shadow-sm dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)]">
              {block.title && <div className="mb-3 flex items-center gap-2 text-xs sm:text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]"><ListChecks className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />{renderInlineMarkdown(block.title)}</div>}
              <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-3">
                {(Array.isArray(block.cards) ? block.cards : []).map(card => (
                  <div key={card.title} className="flex min-w-0 flex-col rounded-xl border border-blue-100 bg-blue-50 p-2.5 sm:p-3 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.04)]">
                    <div className="line-clamp-2 text-xs sm:text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">{renderInlineMarkdown(card.title)}</div>
                    {card.description && <div className="mt-1 line-clamp-2 text-[11px] sm:text-xs leading-relaxed text-blue-600 dark:text-[#A1A1AA]">{renderInlineMarkdown(card.description)}</div>}
                    {card.source && (
                      <div className="mt-2 rounded-lg bg-white px-2 py-1.5 text-[10px] sm:text-[11px] text-blue-600 dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA]">
                        <span className="font-semibold text-blue-900 dark:text-[#FFFFFF]">Source:</span> {renderInlineMarkdown(card.source)}
                      </div>
                    )}
                    {card.meta && (
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {Object.entries(card.meta).map(([label, value]) => (
                          <span key={label} className="rounded-full bg-white px-1.5 py-0.5 sm:px-2 sm:py-1 text-[9px] sm:text-[10px] font-semibold text-blue-700 dark:bg-[rgba(59,130,246,0.14)] dark:text-[#3B82F6]">
                            {renderInlineMarkdown(`${label}: ${String(value)}`)}
                          </span>
                        ))}
                      </div>
                    )}
                    {(card.cta || card.actions) && (
                      <div className="mt-auto flex flex-wrap gap-2 pt-3">
                        {card.cta && (
                          <button
                            type="button"
                            onClick={() => handleAction(card.prompt || card.cta || card.title)}
                            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-2 py-1 sm:px-3 sm:py-1.5 text-[10px] sm:text-xs font-semibold text-white transition hover:bg-blue-700 dark:bg-[#3B82F6] dark:hover:bg-[#2563EB]"
                          >
                            {renderInlineMarkdown(card.cta)}
                            <ArrowUpRight className="h-3.5 w-3.5" />
                          </button>
                        )}
                        {(Array.isArray(card.actions) ? card.actions : []).map(action => (
                          <button
                            key={action.label}
                            type="button"
                            onClick={() => handleAction(action.prompt)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-blue-100 bg-white px-3 py-1.5 text-xs font-semibold text-blue-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.14)] dark:hover:text-[#FFFFFF]"
                          >
                            {renderInlineMarkdown(action.label)}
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
              {block.title && <div className="flex items-center gap-2 border-b border-blue-100 px-3 py-2.5 text-sm font-semibold text-blue-950 dark:border-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF]"><Table2 className="h-4 w-4 text-blue-600 dark:text-[#3B82F6]" />{renderInlineMarkdown(block.title)}</div>}
              <div className="scrollbar-thin overflow-x-auto">
                <table className="w-full min-w-[420px] text-left text-xs">
                  <thead className="bg-blue-50 text-blue-600 dark:bg-[rgba(255,255,255,0.06)] dark:text-[#A1A1AA]">
                    <tr>
                      {(Array.isArray(block.columns) ? block.columns : []).map(column => <th key={column} className="px-3 py-2 font-semibold">{renderInlineMarkdown(column)}</th>)}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-blue-100 text-blue-950 dark:divide-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF]">
                    {(Array.isArray(block.rows) ? block.rows : []).map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {(Array.isArray(row) ? row : []).map((cell, cellIndex) => <td key={`${rowIndex}-${cellIndex}`} className="px-3 py-2 align-top">{renderInlineMarkdown(cell)}</td>)}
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
              {block.title && <div className="mb-3 text-sm font-semibold text-blue-950 dark:text-[#FFFFFF]">{renderInlineMarkdown(block.title)}</div>}
              <div className="space-y-2">
                {(Array.isArray(items) ? items : []).map((item, itemIndex) => (
                  <div key={`${itemIndex}-${item}`} className="flex gap-2 text-sm text-blue-950 dark:text-[#FFFFFF]">
                    {block.type === 'steps' ? (
                      <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-600 text-[10px] font-bold text-white dark:bg-[#3B82F6]">{itemIndex + 1}</span>
                    ) : (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-600 dark:text-[#3B82F6]" />
                    )}
                    <span className="leading-relaxed">{renderInlineMarkdown(item)}</span>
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

export default function ChatMessage({ message, profile, onPromptAction, onRetry, showRetry = false, isRetrying = false }: ChatMessageProps) {
  const openAttachment = async (attachmentId: string) => {
    try {
      const blob = await chatService.downloadAttachment(message.chatId, attachmentId);
      const url = URL.createObjectURL(blob);
      window.open(url, '_blank', 'noopener,noreferrer');
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch { /* attachment unavailable */ }
  };
  const isAssistant = message.sender === 'assistant';
  const initials = (profile?.name || 'User')
    .split(' ')
    .map(part => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const avatar = isAssistant ? (
    <Logo className="w-10 h-10 p-0 m-0 shrink-0 object-contain" />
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
    <div className="w-full px-2 py-2 sm:px-4 sm:py-3 md:px-6">
      <div className={`mx-auto flex max-w-4xl ${isAssistant ? 'justify-start' : 'justify-end'}`}>
        <div className={`flex max-w-[95%] sm:max-w-[86%] items-start gap-2 sm:gap-3 ${isAssistant ? 'flex-row' : 'flex-row-reverse'}`}>
          <div className="shrink-0 pt-0.5">{avatar}</div>

          <div className={`min-w-0 ${isAssistant ? 'items-start' : 'items-end'} flex flex-col gap-1.5`}>
            <div className={`flex items-baseline gap-2 ${isAssistant ? 'justify-start' : 'justify-end'}`}>
              <span className="text-xs font-semibold text-blue-900 dark:text-[#FFFFFF]">
                {isAssistant ? 'Saarthi AI' : profile?.name || 'User'}
              </span>
              <span className="text-[10px] text-blue-400 dark:text-[#A1A1AA]">
                {new Date(message.createdAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </span>
            </div>

            <div className={`max-w-full rounded-2xl px-3 py-2 sm:px-4 sm:py-3 text-[13px] sm:text-sm leading-relaxed break-words text-left shadow-sm ${isAssistant
              ? 'rounded-tl-md bg-blue-50 text-blue-950 ring-1 ring-blue-100 dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF] dark:ring-[rgba(255,255,255,0.08)] dark:backdrop-blur-xl'
              : 'rounded-tr-md bg-blue-600 text-white dark:bg-[#3B82F6] dark:text-[#FFFFFF] dark:ring-1 dark:ring-white/10'
              }`}>
              {!isAssistant && message.attachments && message.attachments.length > 0 && <div className="mb-2 flex flex-wrap gap-1.5">{message.attachments.map(attachment => <button type="button" onClick={() => void openAttachment(attachment.id)} key={attachment.id} className="inline-flex max-w-[190px] items-center gap-1 rounded-md bg-white/15 px-2 py-1 text-[11px] text-white hover:bg-white/25"><>{attachment.kind === 'image' ? <Image className="h-3 w-3" /> : <FileText className="h-3 w-3" />}</><span className="truncate">{attachment.name}</span></button>)}</div>}
              {isAssistant
                ? <InlineMarkdown content={message.content} />
                : <span className="whitespace-pre-wrap">{message.content}</span>
              }
            </div>

            {!isAssistant && showRetry && (
              <button
                type="button"
                onClick={onRetry}
                disabled={isRetrying}
                className="mt-0.5 inline-flex items-center gap-1.5 px-1 text-xs font-medium text-blue-600 transition hover:text-blue-900 disabled:cursor-not-allowed disabled:opacity-50 dark:text-[#A1A1AA] dark:hover:text-[#FFFFFF]"
                title="Retry this message"
              >
                <RotateCcw className={`h-3.5 w-3.5 ${isRetrying ? 'animate-spin' : ''}`} />
                {isRetrying ? 'Retrying' : 'Try again'}
              </button>
            )}

            {isAssistant && message.blocks && message.blocks.length > 0 && <RichResponseRenderer blocks={message.blocks} onPromptAction={onPromptAction} />}
          </div>
        </div>
      </div>
    </div>
  );
}
