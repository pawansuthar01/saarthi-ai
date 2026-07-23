const TOKEN_KEY = 'token';
const USER_KEY = 'user';
const AUTH_CHANGED_EVENT = 'saarthi-auth-changed';

const notifyAuthChanged = () => window.dispatchEvent(new Event(AUTH_CHANGED_EVENT));

export const getAuthToken = () =>
  typeof window !== 'undefined' ? localStorage.getItem(TOKEN_KEY) : null;

export const setAuthToken = (token: string) => {
  localStorage.setItem(TOKEN_KEY, token);
  notifyAuthChanged();
};

export const setAuthUser = (user: unknown) => {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
};

export const getAuthUser = <T>(): T | null => {
  if (typeof window === 'undefined') return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
};

export const clearAuth = () => {
  localStorage.clear();
  sessionStorage.clear();
  localStorage.setItem('theme', 'light');
  document.documentElement.classList.remove('dark');
  notifyAuthChanged();
};

export const isAuthenticated = () => Boolean(getAuthToken());
export const authChangedEvent = AUTH_CHANGED_EVENT;
