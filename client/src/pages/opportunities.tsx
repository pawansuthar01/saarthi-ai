import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bookmark,
  CheckCircle2,
  Copy,
  ExternalLink,
  EyeOff,
  Flag,
  MapPin,
  MessageCircle,
  MoreHorizontal,
  Search,
  Share2,
  Sparkles,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/lib/api";
import Button from "@/components/ui/button";
import Skeleton from "@/components/ui/skeleton";
import { useProfile } from "@/hooks/use-profile";
import { chatService } from "@/services/chat";

export type FeedItem = {
  id: string;
  title: string;
  category: string;
  location?: string;
  meta: Record<string, string>;
  match_score: number;
  match_status: string;
  why_matched: string;
  matched_reasons: string[];
  outside_profile: boolean;
  source: string;
  sourceUrl?: string;
  officialWebsiteUrl?: string;
  apply_mode: "internal" | "external";
  apply_url: string;
  seeker_status?: "saved" | "applied" | "not_interested" | null;
};
type FeedResponse = { items: FeedItem[]; total: number; has_more: boolean };
const validUrl = (url?: string) => Boolean(url && /^https?:\/\//i.test(url));

export async function startOpportunityConversation(
  item: FeedItem,
  navigate: ReturnType<typeof useNavigate>,
) {
  const chat = await chatService.createChat(`About ${item.title}`);
  sessionStorage.setItem(
    "saarthi-opportunity-context",
    JSON.stringify({
      chatId: chat.id,
      id: item.id,
      title: item.title,
      source: item.source,
      provider: item.meta.provider || "",
      match: item.match_score,
      why: item.why_matched,
      applyUrl: item.apply_url,
    }),
  );
  navigate(`/chat/${chat.id}`);
}

export default function OpportunitiesPage() {
  const navigate = useNavigate();
  const client = useQueryClient();
  const { data: profile } = useProfile();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [near, setNear] = useState(false);
  const [page, setPage] = useState(0);
  const [items, setItems] = useState<FeedItem[]>([]);
  const [toast, setToast] = useState<{ text: string; error?: boolean } | null>(
    null,
  );
  const seeker = profile?.accountType === "seeker";
  const offset = page * 20;
  const feed = useQuery({
    queryKey: [
      "seeker-feed",
      profile?.id,
      profile?.accountType,
      query,
      category,
      near,
      page,
    ],
    enabled: seeker,
    queryFn: () =>
      api.get<FeedResponse>(
        `/seeker/opportunity-feed?${new URLSearchParams({ ...(query && { q: query }), ...(category && { category }), include_near: String(near), offset: String(offset), limit: "20" })}`,
      ),
  });
  useEffect(() => {
    if (feed.data) setItems(feed.data.items);
  }, [feed.data]);
  const notice = (text: string, error = false) => {
    setToast({ text, error });
    window.setTimeout(() => setToast(null), 3000);
  };
  const mutate = (id: string, update: Partial<FeedItem>) =>
    setItems((current) =>
      current.map((item) => (item.id === id ? { ...item, ...update } : item)),
    );
  const savedKey = ["seeker-saved", profile?.id, "seeker"];
  const reset = (next?: Partial<{ category: string; near: boolean }>) => {
    if (next?.category !== undefined) setCategory(next.category);
    if (next?.near !== undefined) setNear(next.near);
    setPage(0);
    setItems([]);
  };
  const save = async (item: FeedItem) => {
    const old = item.seeker_status;
    mutate(item.id, { seeker_status: "saved" });
    try {
      await api.post(`/opportunities/${item.id}/seeker-action`, {
        action: "save",
      });
      client.invalidateQueries({ queryKey: savedKey });
      notice("Opportunity saved.");
    } catch {
      mutate(item.id, { seeker_status: old || null });
      notice("Could not save this opportunity.", true);
    }
  };
  const unsave = async (item: FeedItem) => {
    const old = item.seeker_status;
    mutate(item.id, { seeker_status: null });
    try {
      await api.post(`/opportunities/${item.id}/seeker-action`, {
        action: "unsave",
      });
      client.invalidateQueries({ queryKey: savedKey });
      notice("Removed from saved opportunities.");
    } catch {
      mutate(item.id, { seeker_status: old || null });
      notice("Could not remove this saved opportunity.", true);
    }
  };
  const apply = async (item: FeedItem) => {
    if (item.apply_mode === "external") {
      if (!validUrl(item.apply_url))
        return notice("The official application link is unavailable.", true);
      window.open(item.apply_url, "_blank", "noopener,noreferrer");
      return;
    }
    const old = item.seeker_status;
    mutate(item.id, { seeker_status: "applied" });
    try {
      await api.post(`/opportunities/${item.id}/seeker-action`, {
        action: "apply",
        consent: {},
      });
      client.invalidateQueries({ queryKey: ["seeker-dashboard"] });
      notice("Your application was submitted in Saarthi.");
    } catch {
      mutate(item.id, { seeker_status: old || null });
      notice("Could not submit your application.", true);
    }
  };
  const hide = async (item: FeedItem) => {
    if (!window.confirm(`Hide “${item.title}” from your recommendations?`))
      return;
    const previous = items;
    setItems((current) => current.filter((entry) => entry.id !== item.id));
    try {
      await api.post(`/opportunities/${item.id}/seeker-action`, {
        action: "not_interested",
      });
      client.invalidateQueries({
        queryKey: ["seeker-feed", profile?.id, "seeker"],
      });
      notice("We will no longer recommend this opportunity.");
    } catch {
      setItems(previous);
      notice("Could not update your recommendation preference.", true);
    }
  };
  const report = async (item: FeedItem) => {
    try {
      await api.post(`/opportunities/${item.id}/report`, {
        reason: "user_reported",
      });
      notice("Thanks. Your report was recorded.");
    } catch {
      notice("Could not record this report.", true);
    }
  };
  const copy = async (item: FeedItem) => {
    const url = validUrl(item.sourceUrl) ? item.sourceUrl! : item.apply_url;
    if (!validUrl(url)) return notice("A shareable link is unavailable.", true);
    try {
      await navigator.clipboard.writeText(url);
      notice("Link copied.");
    } catch {
      notice("Could not copy the link.", true);
    }
  };
  const share = async (item: FeedItem) => {
    const url = validUrl(item.sourceUrl) ? item.sourceUrl! : item.apply_url;
    if (!validUrl(url) || !navigator.share) return copy(item);
    try {
      await navigator.share({ title: item.title, url });
    } catch {
      /* Share was dismissed. */
    }
  };
  if (profile && !seeker) return <ModeGuard />;
  return (
    <main className="min-h-full bg-blue-50/30 px-4 py-5 text-blue-950 dark:bg-[#080808] dark:text-white sm:px-6">
      {toast && (
        <div
          className={`fixed right-4 top-4 z-50 flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-semibold text-white shadow-lg ${toast.error ? "bg-rose-600" : "bg-emerald-600"}`}
        >
          <CheckCircle2 className="h-4 w-4" />
          {toast.text}
        </div>
      )}
      <div className="mx-auto max-w-7xl">
        <header className="mb-4 flex flex-col gap-3 border-b border-blue-100 pb-4 dark:border-zinc-800 md:flex-row md:items-end md:justify-between">
          <div>
            <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-blue-600 dark:text-blue-400">
              <Sparkles className="h-3.5 w-3.5" />
              AI recommendations
            </div>
            <h1 className="mt-1 text-2xl font-extrabold">
              Opportunities for you
            </h1>
            <p className="mt-1 text-xs text-blue-600 dark:text-zinc-400">
              Ranked against your profile and eligibility.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                reset();
              }}
              className="flex w-full items-center gap-2 rounded-lg border border-blue-100 bg-white px-2.5 py-2 dark:border-zinc-800 dark:bg-zinc-900 sm:w-60"
            >
              <Search className="h-3.5 w-3.5 text-blue-400" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                className="min-w-0 flex-1 bg-transparent text-xs outline-none"
                placeholder="Search matched roles"
              />
            </form>
            <select
              value={category}
              onChange={(event) => reset({ category: event.target.value })}
              className="rounded-lg border border-blue-100 bg-white px-2 text-xs font-medium dark:border-zinc-800 dark:bg-zinc-900"
            >
              <option value="">All types</option>
              <option value="jobs">Jobs</option>
              <option value="internships">Internships</option>
              <option value="hackathons">Hackathons</option>
              <option value="scholarships">Scholarships</option>
            </select>
            <button
              onClick={() => reset({ near: !near })}
              className={`rounded-lg px-3 text-xs font-semibold ${near ? "bg-blue-600 text-white" : "border border-blue-100 bg-white dark:border-zinc-800 dark:bg-zinc-900"}`}
            >
              Near matches
            </button>
          </div>
        </header>
        <div className="mb-3 text-xs text-blue-500 dark:text-zinc-400">
          {feed.data?.total ?? 0} matched opportunities
        </div>
        {feed.isLoading && !items.length ? (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((key) => (
              <Skeleton key={key} className="h-48 rounded-xl" />
            ))}
          </div>
        ) : feed.isError ? (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            Could not load your recommendations.
          </div>
        ) : !items.length ? (
          <Empty />
        ) : (
          <>
            <div
              className={`grid gap-3 sm:grid-cols-2 xl:grid-cols-3 ${feed.isFetching ? "opacity-50" : ""}`}
            >
              {items.map((item) => (
                <OpportunityCard
                  key={item.id}
                  item={item}
                  onApply={apply}
                  onSave={save}
                  onUnsave={unsave}
                  onHide={hide}
                  onInfo={(entry) =>
                    startOpportunityConversation(entry, navigate).catch(() =>
                      notice("Could not open the opportunity advisor.", true),
                    )
                  }
                  onReport={report}
                  onShare={share}
                  onCopy={copy}
                />
              ))}
            </div>
            <div className="mt-5 flex justify-center gap-2">
              {page > 0 && (
                <Button
                  onClick={() => setPage((value) => value - 1)}
                  className="rounded-lg border border-blue-100 bg-white px-4 py-2 text-xs font-bold dark:border-zinc-800 dark:bg-zinc-900"
                >
                  Previous
                </Button>
              )}
              {feed.data?.has_more && (
                <Button
                  onClick={() => setPage((value) => value + 1)}
                  className="rounded-lg bg-blue-600 px-4 py-2 text-xs font-bold text-white"
                >
                  Next
                </Button>
              )}
            </div>
          </>
        )}
      </div>
    </main>
  );
}

function OpportunityCard({
  item,
  onApply,
  onSave,
  onUnsave,
  onHide,
  onInfo,
  onReport,
  onShare,
  onCopy,
}: {
  item: FeedItem;
  onApply: (item: FeedItem) => void;
  onSave: (item: FeedItem) => void;
  onUnsave: (item: FeedItem) => void;
  onHide: (item: FeedItem) => void;
  onInfo: (item: FeedItem) => void;
  onReport: (item: FeedItem) => void;
  onShare: (item: FeedItem) => void;
  onCopy: (item: FeedItem) => void;
}) {
  const [open, setOpen] = useState(false);
  const saved = item.seeker_status === "saved";
  const applied = item.seeker_status === "applied";
  const sourceUrl = item.sourceUrl || item.apply_url;
  return (
    <article className="group relative flex min-h-[190px] flex-col rounded-xl border border-blue-100 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-200 hover:shadow-md dark:border-zinc-800 dark:bg-zinc-900/70 dark:hover:border-blue-500/40">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h2 className="truncate text-sm font-bold">{item.title}</h2>
          <p className="mt-0.5 truncate text-xs text-blue-600 dark:text-zinc-400">
            {item.meta.provider || "Verified opportunity"} · {item.source}
          </p>
        </div>
        <span className="shrink-0 rounded-md bg-emerald-50 px-1.5 py-1 text-[10px] font-bold text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300">
          {item.match_score}%
        </span>
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5 text-[10px] text-blue-700 dark:text-zinc-300">
        {item.location && (
          <span className="inline-flex items-center gap-1 rounded bg-blue-50 px-1.5 py-1 dark:bg-zinc-800">
            <MapPin className="h-3 w-3" />
            {item.location}
          </span>
        )}
        <span className="rounded bg-blue-50 px-1.5 py-1 dark:bg-zinc-800">
          {item.category}
        </span>
      </div>
      <p className="mt-3 line-clamp-2 text-[11px] leading-4 text-blue-600 dark:text-zinc-400">
        {item.why_matched}
      </p>
      <div className="mt-auto flex gap-1.5 pt-3">
        <button
          onClick={() => onApply(item)}
          disabled={applied}
          className="inline-flex flex-1 items-center justify-center gap-1 rounded-lg bg-blue-600 px-2 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-70"
        >
          {applied ? "Applied" : "Apply"}{" "}
          {item.apply_mode === "external" && (
            <ExternalLink className="h-3 w-3" />
          )}
        </button>
        <button
          onClick={() => (saved ? onUnsave(item) : onSave(item))}
          disabled={applied}
          className="rounded-lg border border-blue-100 px-2 py-2 text-blue-700 hover:bg-blue-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
          title={saved ? "Remove save" : "Save"}
        >
          <Bookmark
            className="h-3.5 w-3.5"
            fill={saved ? "currentColor" : "none"}
          />
        </button>
        <button
          onClick={() => onInfo(item)}
          className="rounded-lg border border-blue-100 px-2 py-2 text-blue-700 hover:bg-blue-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
          title="Ask AI about this opportunity"
        >
          <MessageCircle className="h-3.5 w-3.5" />
        </button>
        <button
          onClick={() => setOpen((value) => !value)}
          aria-expanded={open}
          className="rounded-lg border border-blue-100 px-2 py-2 text-blue-700 hover:bg-blue-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
          title="More actions"
        >
          <MoreHorizontal className="h-3.5 w-3.5" />
        </button>
      </div>
      {open && (
        <div className="absolute bottom-12 right-4 z-20 w-44 rounded-lg border border-blue-100 bg-white p-1 shadow-lg dark:border-zinc-700 dark:bg-zinc-900">
          <MenuAction
            label="Share"
            icon={<Share2 />}
            onClick={() => {
              setOpen(false);
              onShare(item);
            }}
          />
          <MenuAction
            label="Copy link"
            icon={<Copy />}
            onClick={() => {
              setOpen(false);
              onCopy(item);
            }}
          />
          {validUrl(sourceUrl) && (
            <MenuAction
              label="View source"
              icon={<ExternalLink />}
              onClick={() => {
                setOpen(false);
                window.open(sourceUrl, "_blank", "noopener,noreferrer");
              }}
            />
          )}
          {validUrl(item.officialWebsiteUrl) && (
            <MenuAction
              label="Open company"
              icon={<ExternalLink />}
              onClick={() => {
                setOpen(false);
                window.open(
                  item.officialWebsiteUrl,
                  "_blank",
                  "noopener,noreferrer",
                );
              }}
            />
          )}
          {!applied && (
            <MenuAction
              label="Not interested"
              icon={<EyeOff />}
              onClick={() => {
                setOpen(false);
                onHide(item);
              }}
            />
          )}
          <MenuAction
            label="Report"
            icon={<Flag />}
            danger
            onClick={() => {
              setOpen(false);
              onReport(item);
            }}
          />
        </div>
      )}
    </article>
  );
}
function MenuAction({
  label,
  icon,
  onClick,
  danger,
}: {
  label: string;
  icon: ReactNode;
  onClick: () => void;
  danger?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-left text-xs leading-none hover:bg-blue-50 dark:hover:bg-zinc-800 ${danger ? "text-rose-600 dark:text-rose-400" : "text-blue-800 dark:text-zinc-200"}`}
    >
      <span className="flex h-4 w-4 shrink-0 items-center justify-center">
        {icon}
      </span>
      <span className="pt-px">{label}</span>
    </button>
  );
}
function Empty() {
  return (
    <div className="rounded-xl border border-blue-100 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900">
      <h2 className="font-bold">
        No strong opportunities match your profile right now.
      </h2>
      <div className="mt-4 flex justify-center gap-2">
        <Link
          className="rounded-lg bg-blue-600 px-3 py-2 text-xs font-bold text-white"
          to="/onboarding"
        >
          Update profile
        </Link>
        <Link
          className="rounded-lg border border-blue-100 px-3 py-2 text-xs font-bold dark:border-zinc-800"
          to="/chat"
        >
          Ask Saarthi AI
        </Link>
      </div>
    </div>
  );
}
function ModeGuard() {
  return (
    <main className="flex min-h-full items-center justify-center bg-blue-50/30 p-6 dark:bg-[#080808]">
      <div className="max-w-md rounded-xl border border-blue-100 bg-white p-6 text-center dark:border-zinc-800 dark:bg-zinc-900">
        <h1 className="text-lg font-bold text-blue-950 dark:text-white">
          Seeker feed unavailable in Provider Mode
        </h1>
        <p className="mt-2 text-sm text-blue-600 dark:text-zinc-400">
          Switch to Opportunity Seeker mode to view your recommendations.
        </p>
      </div>
    </main>
  );
}
