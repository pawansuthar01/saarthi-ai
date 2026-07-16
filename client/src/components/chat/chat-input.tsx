import React, { useEffect, useRef, useState } from 'react';
import { Send, Paperclip, X } from 'lucide-react';

interface ChatInputProps {
  value: string;
  onChange: (val: string) => void;
  onSend: () => void;
  isLoading: boolean;
  placeholder?: string;
}

const MAX_MESSAGE_LENGTH = 1200;

export default function ChatInput({
  value,
  onChange,
  onSend,
  isLoading,
  placeholder = 'ask Opportunity...'
}: ChatInputProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const [attachedFile, setAttachedFile] = useState<File | null>(null);
  const [isOverflowing, setIsOverflowing] = useState(false);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;

    textarea.style.height = 'auto';
    const maxHeight = 140;
    const nextHeight = Math.min(textarea.scrollHeight, maxHeight);
    textarea.style.height = `${nextHeight}px`;
    setIsOverflowing(textarea.scrollHeight >= maxHeight);
  }, [value]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      onSend();
    }
  };

  return (
    <div className="w-full max-w-3xl mx-auto">
      {attachedFile && (
        <div className="mb-2 flex max-w-full items-center gap-2 rounded-xl border border-blue-100 bg-blue-50 px-3 py-2 text-xs text-blue-900 dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(20,20,20,0.55)] dark:text-[#FFFFFF]">
          <Paperclip className="h-4 w-4 shrink-0 text-blue-500 dark:text-[#3B82F6]" />
          <span className="truncate">{attachedFile.name}</span>
          <button
            type="button"
            onClick={() => {
              setAttachedFile(null);
              if (fileInputRef.current) fileInputRef.current.value = '';
            }}
            className="ml-auto rounded-md p-1 text-blue-500 hover:bg-blue-100 hover:text-blue-900 dark:text-[#A1A1AA] dark:hover:bg-[rgba(255,255,255,0.08)] dark:hover:text-[#FFFFFF]"
            title="Remove file"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {value.length >= MAX_MESSAGE_LENGTH * 0.5 && (
        <div className="mb-1 text-right text-[11px] text-slate-400 dark:text-[#A1A1AA]">
          {value.length}/{MAX_MESSAGE_LENGTH}
        </div>
      )}

      <div className={`relative flex items-center ${isOverflowing ? 'mb-12' : ''}`}>
        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          onChange={event => setAttachedFile(event.target.files?.[0] || null)}
        />
      <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          className={`absolute z-10 flex h-9 w-9 items-center justify-center rounded-xl border border-transparent text-blue-500 hover:bg-blue-50 hover:text-blue-800 transition cursor-pointer dark:border-[rgba(255,255,255,0.08)] dark:bg-[rgba(255,255,255,0.06)] dark:text-[#3B82F6] dark:hover:border-[#3B82F6] dark:hover:bg-[rgba(59,130,246,0.18)] dark:hover:text-[#FFFFFF] ${isOverflowing ? 'left-0 top-[calc(100%+8px)]' : 'left-3 top-1/2 -translate-y-1/2'
            }`}
          title="Attach file"
        >
          <Paperclip className="w-5 h-5" />
        </button>

      <textarea
          ref={textareaRef}
          value={value}
          onChange={e => onChange(e.target.value.slice(0, MAX_MESSAGE_LENGTH))}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={isLoading}
          maxLength={MAX_MESSAGE_LENGTH}
          rows={1}
          className={`${isOverflowing ? 'scrollbar-thin px-5' : 'scrollbar-hidden pl-14 pr-16'} max-h-44 min-h-[56px] w-full resize-none overflow-y-auto py-4 text-sm leading-6 bg-white border border-blue-100 text-slate-950 rounded-3xl shadow-[0_10px_28px_rgba(37,99,235,0.08)] focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition duration-150 placeholder-slate-400 disabled:opacity-70 dark:bg-[rgba(20,20,20,0.55)] dark:border-[rgba(255,255,255,0.08)] dark:text-[#FFFFFF] dark:placeholder-[#A1A1AA] dark:shadow-[0_18px_42px_rgba(0,0,0,0.32)] dark:backdrop-blur-xl dark:focus:border-[#3B82F6] dark:focus:ring-[#3B82F6]`}
        />

      <button
          type="button"
          onClick={onSend}
          disabled={isLoading || !value.trim()}
          className={`absolute flex h-9 w-9 items-center justify-center rounded-xl transition cursor-pointer ${value.trim() && !isLoading
            ? 'bg-blue-600 text-white hover:bg-blue-700 dark:bg-[#3B82F6] dark:text-[#FFFFFF] dark:hover:bg-[#2563EB]'
            : 'text-blue-200 dark:text-[#A1A1AA]'
            } ${isOverflowing ? 'right-0 top-[calc(100%+8px)]' : 'right-3 top-1/2 -translate-y-1/2'}`}
          title="Send message"
        >
          <Send className="w-5 h-5" />
        </button>
      </div>
    </div>
  );
}
