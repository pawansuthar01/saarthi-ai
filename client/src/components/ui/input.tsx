import React, { forwardRef } from 'react';

interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'prefix'> {
  label?: string;
  error?: string;
  hint?: string;
  prefix?: React.ReactNode;
  suffix?: React.ReactNode;
  containerClassName?: string;
}

const Input = forwardRef<HTMLInputElement, InputProps>(
  (
    {
      label,
      error,
      hint,
      prefix,
      suffix,
      className = '',
      containerClassName = '',
      id,
      ...props
    },
    ref
  ) => {
    const inputId = id || props.name;

    return (
      <div className={`w-full ${containerClassName}`}>
        {label && (
          <label
            htmlFor={inputId}
            className="mb-1.5 block text-sm font-medium text-blue-900 dark:text-zinc-300"
          >
            {label}
          </label>
        )}

        <div
          className={`flex items-center gap-2 rounded-lg border bg-white px-3 transition duration-200 focus-within:ring-2 dark:bg-zinc-900 ${
            error
              ? 'border-red-400 focus-within:border-red-500 focus-within:ring-red-500/20'
              : 'border-blue-100 focus-within:border-blue-500 focus-within:ring-blue-500/20 dark:border-zinc-800 dark:focus-within:border-zinc-500 dark:focus-within:ring-zinc-500/20'
          }`}
        >
          {prefix && (
            <span className="shrink-0 text-sm font-medium text-blue-500 dark:text-zinc-400">
              {prefix}
            </span>
          )}

          <input
            ref={ref}
            id={inputId}
            className={`w-full bg-transparent py-2.5 text-sm text-blue-950 outline-none placeholder:text-blue-300 dark:text-white dark:placeholder:text-zinc-500 ${className}`}
            {...props}
          />

          {suffix && <span className="shrink-0">{suffix}</span>}
        </div>

        {error ? (
          <p className="mt-1.5 text-xs text-red-500">{error}</p>
        ) : hint ? (
          <p className="mt-1.5 text-xs text-blue-500 dark:text-zinc-400">{hint}</p>
        ) : null}
      </div>
    );
  }
);

Input.displayName = 'Input';

export default Input;
