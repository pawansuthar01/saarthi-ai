import { Link } from 'react-router-dom';
import { Sun, Moon } from 'lucide-react';
import { useTheme } from '@/providers/theme-provider';
import Button from '@/components/ui/button';

export default function Header() {
  const { theme, toggleTheme } = useTheme();

  return (
    <header className="border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-950/80 backdrop-blur-md sticky top-0 z-50 transition-colors duration-300">
      <div className="max-w-7xl mx-auto px-6 h-20 flex justify-between items-center">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 bg-indigo-600 text-white rounded-lg flex items-center justify-center font-black">
            ▲
          </div>
          <span className="text-xl font-bold tracking-tight text-slate-900 dark:text-white">
            AI Opportunity Copilot
          </span>
        </div>
        
        <nav className="flex items-center gap-5">
          <Button
            variant="ghost"
            onClick={toggleTheme}
            className="p-2 bg-slate-100 dark:bg-slate-900 hover:bg-slate-200 dark:hover:bg-slate-800 rounded-lg text-lg line-height-none"
            title="Toggle Theme"
            type="button"
          >
            {theme === 'dark' ? (
              <Sun className="w-5 h-5 text-amber-500" />
            ) : (
              <Moon className="w-5 h-5 text-indigo-600" />
            )}
          </Button>

          <Link to="/auth" className="text-sm font-semibold text-slate-650 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white transition duration-200">
            Sign In
          </Link>
          <Link to="/auth" className="px-4 py-2 text-sm font-semibold bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg shadow-sm transition duration-200">
            Get Started
          </Link>
        </nav>
      </div>
    </header>
  );
}
