import { useQuery } from '@tanstack/react-query';
import { Activity, BriefcaseBusiness, MessageSquare, Users } from 'lucide-react';
import { Link } from 'react-router-dom';
import { adminService } from '@/services/admin';
import Skeleton from '@/components/ui/skeleton';

const date = (value?: string) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : 'No activity';

export default function AdminPage() {
  const overview = useQuery({ queryKey: ['admin', 'overview'], queryFn: adminService.overview });
  const metrics = overview.data ? [
    ['Users', overview.data.totals.users, Users],
    ['Chats', overview.data.totals.chats, MessageSquare],
    ['Messages', overview.data.totals.messages, Activity],
    ['Active opportunities', overview.data.totals.activeOpportunities, BriefcaseBusiness],
  ] as const : [];

  return <main className="scrollbar-thin flex-1 overflow-y-auto p-4 text-blue-950 dark:text-white md:p-6">
    <div className="mx-auto max-w-7xl">
      <header className="border-b border-blue-100 pb-4 dark:border-white/10"><p className="text-xs font-semibold uppercase text-blue-600 dark:text-blue-400">Administration</p><h1 className="mt-1 text-2xl font-bold">Operations overview</h1></header>
      <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">{overview.isLoading ? Array.from({ length: 4 }).map((_, index) => <Skeleton key={index} className="h-24" />) : metrics.map(([label, value, Icon]) => <div key={label} className="rounded-lg border border-blue-100 bg-white p-4 dark:border-white/10 dark:bg-zinc-900"><Icon className="h-5 w-5 text-blue-600 dark:text-blue-400" /><div className="mt-3 text-2xl font-bold">{value}</div><div className="text-xs text-blue-500 dark:text-zinc-400">{label}</div></div>)}</div>
      <section className="mt-6"><div className="mb-3 flex items-center justify-between"><h2 className="text-sm font-semibold">Top chat users</h2><Link to="/admin/users" className="text-xs font-semibold text-blue-600 hover:underline">View all users</Link></div><div className="overflow-x-auto rounded-lg border border-blue-100 bg-white dark:border-white/10 dark:bg-zinc-900"><table className="w-full min-w-[650px] text-left text-sm"><thead className="border-b border-blue-100 bg-blue-50 text-xs text-blue-600 dark:border-white/10 dark:bg-zinc-800 dark:text-zinc-400"><tr><th className="p-3">User</th><th className="p-3">Mode</th><th className="p-3">Chats</th><th className="p-3">Messages</th><th className="p-3">Last active</th></tr></thead><tbody>{overview.data?.topUsers.map(user => <tr key={user.id} className="border-b border-blue-50 last:border-0 dark:border-white/5"><td className="p-3"><Link to={`/admin/users/${user.id}`} className="font-semibold text-blue-700 hover:underline dark:text-blue-400">{user.name}</Link><div className="text-xs text-blue-500 dark:text-zinc-500">{user.phone}</div></td><td className="p-3 capitalize">{user.accountType}</td><td className="p-3">{user.chatCount}</td><td className="p-3 font-semibold">{user.messageCount}</td><td className="p-3 text-xs">{date(user.lastActiveAt)}</td></tr>)}</tbody></table></div></section>
    </div>
  </main>;
}
