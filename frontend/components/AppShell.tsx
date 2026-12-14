"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  ScanSearch,
  History,
  LineChart,
  BarChart3,
  Database,
  FileText,
  Settings,
  LogOut,
  Menu,
  X,
  PanelLeftClose,
  PanelLeftOpen,
  ClipboardList,
  BookOpen,
  Compass,
  Plus,
  Activity,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { BrandMark } from "./BrandMark";

const WORKSPACE_NAV = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/analyze", label: "Analyze", icon: ScanSearch, matchAlt: ["/analysis"] },
  { href: "/history", label: "History", icon: History },
  { href: "/stocks", label: "Tickers", icon: LineChart },
  { href: "/reports", label: "Reports", icon: FileText },
];

const RESEARCH_NAV = [
  { href: "/models", label: "Models", icon: BarChart3 },
  { href: "/datasets", label: "Datasets", icon: Database },
  { href: "/collection", label: "Annotation & κ", icon: ClipboardList },
  { href: "/research", label: "Literature", icon: BookOpen },
  { href: "/methodology", label: "Methodology", icon: Compass },
];

export function AppShell({
  children,
  title,
  subtitle,
  actions,
}: {
  children: React.ReactNode;
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("fs_sidebar_collapsed");
      if (saved === "1") setCollapsed(true);
    } catch {}
  }, []);

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem("fs_sidebar_collapsed", next ? "1" : "0");
      } catch {}
      return next;
    });
  };

  const doLogout = () => {
    logout();
    router.push("/login");
  };

  const initials = (user?.full_name || user?.email || "FS")
    .split(/[\s@]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");

  const renderItem = ({
    href,
    label,
    icon: Icon,
    matchAlt = [],
  }: {
    href: string;
    label: string;
    icon: any;
    matchAlt?: string[];
  }) => {
    const active = pathname === href || pathname.startsWith(`${href}/`) || matchAlt.some((a) => pathname === a);
    return (
      <Link
        key={href}
        href={href}
        onClick={() => setMobileOpen(false)}
        title={collapsed ? label : undefined}
        className={`flex items-center gap-2.5 rounded px-2.5 py-2 text-[13px] font-medium transition-colors duration-150 ${
          active
            ? "bg-white/[0.08] text-white"
            : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100"
        } ${collapsed ? "justify-center" : ""}`}
      >
        <Icon size={15} className={`shrink-0 ${active ? "text-zinc-100" : "text-zinc-500"}`} />
        {!collapsed && <span className="truncate">{label}</span>}
      </Link>
    );
  };

  const isOnAnalyze = pathname === "/analyze" || pathname === "/analysis";

  return (
    <div className="min-h-screen bg-canvas">
      <aside
        aria-label="Workspace navigation"
        className={`fixed inset-y-0 left-0 z-40 flex flex-col border-r border-white/[0.08] bg-navy-900 transition-all duration-150 lg:translate-x-0 ${
          collapsed ? "w-[60px]" : "w-56"
        } ${mobileOpen ? "translate-x-0" : "-translate-x-full"}`}
      >
        <div
          className={`flex h-14 items-center border-b border-white/[0.08] ${
            collapsed ? "justify-center px-2" : "justify-between px-4"
          }`}
        >
          <BrandMark compact={collapsed} href="/" />
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded p-1 text-zinc-400 hover:text-white lg:hidden"
            aria-label="Close navigation drawer"
          >
            <X size={18} />
          </button>
          {!collapsed && (
            <button
              type="button"
              onClick={toggleCollapsed}
              className="hidden rounded p-1 text-zinc-500 hover:bg-white/[0.05] hover:text-zinc-200 lg:inline-flex"
              aria-label="Collapse sidebar"
              title="Collapse sidebar"
            >
              <PanelLeftClose size={15} />
            </button>
          )}
        </div>

        {collapsed && (
          <div className="hidden justify-center border-b border-white/[0.06] py-2 lg:flex">
            <button
              type="button"
              onClick={toggleCollapsed}
              className="rounded p-1.5 text-zinc-500 hover:bg-white/[0.05] hover:text-zinc-200"
              aria-label="Expand sidebar"
              title="Expand sidebar"
            >
              <PanelLeftOpen size={15} />
            </button>
          </div>
        )}

        <div className="flex-1 overflow-y-auto px-2.5 py-3">
          {!collapsed && (
            <p className="mb-1.5 px-2.5 text-[10px] font-medium uppercase tracking-[0.08em] text-zinc-500">
              Workspace
            </p>
          )}
          <nav className="flex flex-col gap-0.5">{WORKSPACE_NAV.map(renderItem)}</nav>

          {!collapsed && (
            <p className="mb-1.5 mt-5 px-2.5 text-[10px] font-medium uppercase tracking-[0.08em] text-zinc-500">
              Research
            </p>
          )}
          {collapsed && <div className="my-3 border-t border-white/[0.06]" />}
          <nav className="flex flex-col gap-0.5">{RESEARCH_NAV.map(renderItem)}</nav>
        </div>

        <div className="border-t border-white/[0.08] p-2.5">
          <nav className="mb-2 flex flex-col gap-0.5">
            {renderItem({ href: "/about", label: "System Status", icon: Activity })}
            {renderItem({ href: "/settings", label: "Settings", icon: Settings })}
          </nav>

          <div
            className={`flex items-center gap-2.5 rounded border border-white/[0.07] bg-white/[0.02] p-2 ${
              collapsed ? "justify-center" : ""
            }`}
          >
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded bg-white/[0.08] font-mono text-[11px] font-semibold text-zinc-200">
              {initials}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-medium text-zinc-200">{user?.full_name || "Analyst"}</p>
                <p className="truncate text-[10px] text-zinc-500">{user?.email}</p>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={doLogout}
            title={collapsed ? "Sign out" : undefined}
            className={`mt-1.5 flex w-full items-center gap-2.5 rounded px-2.5 py-2 text-xs font-medium text-zinc-400 transition-colors hover:bg-bear/10 hover:text-red-300 ${
              collapsed ? "justify-center" : ""
            }`}
          >
            <LogOut size={15} />
            {!collapsed && <span>Sign out</span>}
          </button>
        </div>
      </aside>

      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/65 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <div className={`transition-all duration-150 ${collapsed ? "lg:pl-[60px]" : "lg:pl-56"}`}>
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-3 border-b border-white/[0.08] bg-canvas/95 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              className="rounded border border-white/[0.12] p-1.5 text-zinc-300 hover:bg-white/[0.05] lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu size={18} />
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-sm font-semibold text-white sm:text-base">{title}</h1>
              {subtitle && <p className="hidden truncate text-[11px] text-zinc-400 sm:block">{subtitle}</p>}
            </div>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {actions}
            {!isOnAnalyze && (
              <Link href="/analyze" className="btn-primary !px-3 !py-1.5 text-xs">
                <Plus size={14} /> <span className="hidden sm:inline">New analysis</span>
              </Link>
            )}
          </div>
        </header>

        <main className="mx-auto max-w-[1340px] px-4 py-6 sm:px-6">{children}</main>
      </div>
    </div>
  );
}
