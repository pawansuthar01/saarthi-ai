export default function Footer() {
  return (
    <footer className="mt-auto border-t border-slate-200 dark:border-slate-800 py-8 bg-white dark:bg-slate-950/40 transition-colors duration-300">
      <div className="max-w-7xl mx-auto px-6 flex flex-col sm:flex-row justify-between items-center gap-4 text-xs text-slate-500">
        <div>© 2026 AI Opportunity Copilot. All rights reserved.</div>
        <div className="flex gap-6">
          <a href="#" className="hover:text-slate-750 dark:hover:text-gray-400 transition">Privacy Policy</a>
          <a href="#" className="hover:text-slate-750 dark:hover:text-gray-400 transition">Terms of Service</a>
          <a href="#" className="hover:text-slate-750 dark:hover:text-gray-400 transition">Documentation</a>
        </div>
      </div>
    </footer>
  );
}
