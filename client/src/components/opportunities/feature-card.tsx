import React from 'react';

interface FeatureCardProps {
  icon: React.ReactNode;
  title: string;
  description: string;
  iconBgColor?: string;
  iconTextColor?: string;
}

export default function FeatureCard({
  icon,
  title,
  description,
  iconBgColor = 'bg-indigo-50 dark:bg-indigo-950/40',
  iconTextColor = 'text-indigo-650 dark:text-indigo-400'
}: FeatureCardProps) {
  return (
    <div className="p-8 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/30 hover:border-slate-300 dark:hover:border-slate-700 transition duration-300 flex flex-col gap-4">
      <div className={`w-12 h-12 rounded-xl flex items-center justify-center border border-indigo-100 dark:border-indigo-900/60 ${iconBgColor} ${iconTextColor}`}>
        {icon}
      </div>
      <h3 className="text-xl font-bold text-slate-900 dark:text-white">{title}</h3>
      <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">
        {description}
      </p>
    </div>
  );
}

