interface SkeletonProps {
  className?: string;
}

export default function Skeleton({ className = '' }: SkeletonProps) {
  return (
    <div
      className={`animate-pulse rounded-lg bg-blue-100 dark:bg-[rgba(255,255,255,0.08)] ${className}`}
    />
  );
}
