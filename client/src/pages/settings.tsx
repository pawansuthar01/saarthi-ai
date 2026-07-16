import { Moon, Sun } from 'lucide-react';
import { useTheme } from '@/providers/theme-provider';

export default function SettingsPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-blue-50 px-6 py-10 text-blue-950 dark:bg-zinc-950 dark:text-zinc-100">
      <div className="mx-auto max-w-3xl">
        <h1 className="text-2xl font-bold">Settings</h1>
        <p className="mt-2 text-sm text-blue-500 dark:text-zinc-400">
          Manage account preferences and display mode.
        </p>

        <div className="mt-8 rounded-xl border border-blue-100 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-sm font-semibold">Theme</h2>
              <p className="mt-1 text-xs text-blue-500 dark:text-zinc-400">
                Current mode: {theme}
              </p>
            </div>
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex items-center gap-2 rounded-lg border border-blue-100 px-3 py-2 text-sm font-semibold hover:bg-blue-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              {theme === 'dark' ? 'Light' : 'Dark'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
