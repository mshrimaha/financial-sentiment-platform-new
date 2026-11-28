"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Menu, X, ArrowRight } from "lucide-react";
import { BrandMark } from "./BrandMark";
import { useAuth } from "@/lib/auth";

const LINKS = [
  { href: "/features", label: "Capabilities" },
  { href: "/models", label: "Benchmarks" },
  { href: "/datasets", label: "Datasets" },
  { href: "/methodology", label: "Methodology" },
  { href: "/about", label: "System" },
];

export function PublicNav() {
  const pathname = usePathname();
  const { user } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.07] bg-canvas/90 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <BrandMark />

        <nav aria-label="Primary" className="hidden items-center gap-1 md:flex">
          {LINKS.map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-md px-3 py-1.5 text-[13px] font-medium transition-colors ${
                  active ? "bg-white/[0.07] text-white" : "text-slate-400 hover:text-slate-100"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden items-center gap-2 md:flex">
          {user ? (
            <>
              <Link href="/analyze" className="btn-ghost !py-1.5 text-xs">
                Analyzer
              </Link>
              <Link href="/dashboard" className="btn-primary !py-1.5 text-xs">
                Workspace <ArrowRight size={13} />
              </Link>
            </>
          ) : (
            <>
              <Link href="/login" className="btn-ghost !py-1.5 text-xs">
                Sign in
              </Link>
              <Link href="/register" className="btn-primary !py-1.5 text-xs">
                Get started <ArrowRight size={13} />
              </Link>
            </>
          )}
        </div>

        <button
          type="button"
          className="rounded-lg border border-white/[0.12] p-2 text-slate-300 hover:bg-white/[0.05] md:hidden"
          onClick={() => setMobileOpen((v) => !v)}
          aria-expanded={mobileOpen}
          aria-label="Toggle navigation menu"
        >
          {mobileOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
      </div>

      {mobileOpen && (
        <div className="border-t border-white/[0.07] bg-surface px-4 py-4 md:hidden">
          <nav aria-label="Mobile" className="flex flex-col gap-1">
            {LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-md px-3 py-2 text-sm text-slate-300 hover:bg-white/[0.05] hover:text-white"
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <div className="mt-4 flex flex-col gap-2 border-t border-white/[0.07] pt-4">
            {user ? (
              <Link href="/dashboard" onClick={() => setMobileOpen(false)} className="btn-primary w-full text-xs">
                Open Workspace <ArrowRight size={14} />
              </Link>
            ) : (
              <>
                <Link href="/login" onClick={() => setMobileOpen(false)} className="btn-ghost w-full text-xs">
                  Sign in
                </Link>
                <Link href="/register" onClick={() => setMobileOpen(false)} className="btn-primary w-full text-xs">
                  Get started <ArrowRight size={14} />
                </Link>
              </>
            )}
          </div>
        </div>
      )}
    </header>
  );
}
