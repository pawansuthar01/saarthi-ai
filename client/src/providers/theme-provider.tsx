import React, { createContext, useContext, useEffect, useState } from 'react';
import { authChangedEvent, isAuthenticated } from '@/lib/auth';

type Theme = 'light' | 'dark';

interface ThemeContextType {
  theme: Theme;
  toggleTheme: () => void;
  applyTheme: (theme: Theme) => void;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setTheme] = useState<Theme>(() => {
    if (typeof window !== 'undefined' && isAuthenticated()) {
      const saved = localStorage.getItem('theme');
      if (saved === 'light' || saved === 'dark') return saved;
    }
    return 'light';
  });

  useEffect(() => {
    const syncThemeForAuth = () => {
      if (!isAuthenticated()) setTheme('light');
    };
    window.addEventListener(authChangedEvent, syncThemeForAuth);
    return () => window.removeEventListener(authChangedEvent, syncThemeForAuth);
  }, []);

  useEffect(() => {
    localStorage.setItem('theme', theme);
    const root = window.document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
  }, [theme]);

  const toggleTheme = () => {
    if (!isAuthenticated()) {
      setTheme('light');
      return;
    }
    setTheme(prev => (prev === 'dark' ? 'light' : 'dark'));
  };

  const applyTheme = (nextTheme: Theme) => {
    if (isAuthenticated()) setTheme(nextTheme);
  };

  return (
    <ThemeContext.Provider value={{ theme, toggleTheme, applyTheme }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
}
