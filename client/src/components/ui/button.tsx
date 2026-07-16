import React from 'react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost';
  children: React.ReactNode;
  className?: string;
}

export default function Button({
  variant = 'primary',
  children,
  className = '',
  ...props
}: ButtonProps) {
  let baseStyles = 'px-4 py-2 text-sm font-semibold rounded-lg transition duration-200 cursor-pointer inline-flex items-center justify-center gap-2';
  let variantStyles = '';

  if (variant === 'primary') {
    variantStyles = 'bg-blue-600 hover:bg-blue-700 text-white shadow-sm dark:bg-zinc-100 dark:text-zinc-950 dark:hover:bg-white';
  } else if (variant === 'secondary') {
    variantStyles = 'bg-white border border-blue-100 hover:bg-blue-50 text-blue-900 dark:bg-zinc-900 dark:border-zinc-800 dark:hover:bg-zinc-800 dark:text-zinc-100';
  } else if (variant === 'ghost') {
    variantStyles = 'text-blue-700 hover:text-blue-950 dark:text-zinc-400 dark:hover:text-white';
  }

  return (
    <button
      className={`${baseStyles} ${variantStyles} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
