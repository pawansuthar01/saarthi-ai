import Logo from '@/components/ui/logo';

export default function TypingIndicator({ label = 'Thinking' }: { label?: string }) {
  return (
    <div className="w-full px-4 py-3 md:px-6">
      <div className="mx-auto flex max-w-4xl justify-start">
        <div className="flex max-w-[86%] items-start gap-3">
          <div className="shrink-0 pt-0.5">
            <Logo className="w-8 h-8 shrink-0" />
          </div>
          <div className="rounded-2xl rounded-tl-md bg-blue-50 px-4 py-3 ring-1 ring-blue-100 dark:bg-[rgba(20,20,20,0.55)] dark:ring-[rgba(255,255,255,0.08)] dark:backdrop-blur-xl">
            <div className="flex items-center gap-2">
              <span className="text-xs text-blue-600 dark:text-[#A1A1AA]">{label}</span>
              <div className="flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-blue-400 animate-bounce dark:bg-[#3B82F6]" style={{ animationDelay: '0ms' }} />
              <span className="w-2 h-2 rounded-full bg-blue-400 animate-bounce dark:bg-[#3B82F6]" style={{ animationDelay: '150ms' }} />
              <span className="w-2 h-2 rounded-full bg-blue-400 animate-bounce dark:bg-[#3B82F6]" style={{ animationDelay: '300ms' }} />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
