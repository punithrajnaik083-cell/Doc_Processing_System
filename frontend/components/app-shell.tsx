"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-provider";
import { useQueryClient } from "@tanstack/react-query";
import {
  LayoutDashboard,
  FileText,
  Upload,
  LogOut,
  Menu,
  X,
  Sparkles,
  UserRound,
  ChevronRight,
  ShieldCheck,
  PanelLeftClose,
} from "lucide-react";

const navigation = [
  { name: "Dashboard", href: "/", icon: LayoutDashboard },
  { name: "Upload Documents", href: "/upload", icon: Upload },
  { name: "All Documents", href: "/documents", icon: FileText },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isPublicRoute =
    pathname === "/login" ||
    pathname === "/register" ||
    pathname === "/verify-email";

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!loading && !user && !isPublicRoute) {
      router.replace("/login");
    }

    if (!loading && user && isPublicRoute) {
      router.replace("/");
    }
  }, [loading, user, isPublicRoute, router]);

  function handleLogout() {
    queryClient.clear();
    logout();
    router.replace("/login");
  }

  if (
    loading ||
    (!user && !isPublicRoute) ||
    (user && isPublicRoute)
  ) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-600 text-white shadow-lg shadow-blue-200">
            <Sparkles className="h-7 w-7" />
          </div>
          <p className="text-sm font-semibold text-slate-700">
            QlamAI
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Preparing your workspace...
          </p>
        </div>
      </div>
    );
  }

  if (isPublicRoute) {
    return <>{children}</>;
  }

  const sidebar = (
    <div className="flex h-full flex-col bg-[#101b33] text-white">
      <div className="flex h-[76px] shrink-0 items-center gap-3 border-b border-white/[0.08] px-5">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500 shadow-lg shadow-blue-950/40">
          <Sparkles className="h-5 w-5 text-white" />
        </div>

        <div className="min-w-0">
          <h1 className="text-xl font-bold tracking-tight text-white">
            QlamAI
          </h1>
          <p className="mt-0.5 text-[9px] font-semibold tracking-[0.19em] text-slate-400">
            DOCUMENT INTELLIGENCE
          </p>
        </div>

        <button
          onClick={() => setMobileOpen(false)}
          className="ml-auto rounded-lg p-2 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="px-4 pt-8">
        <p className="mb-3 px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500">
          Workspace
        </p>

        <nav className="space-y-1.5">
          {navigation.map((item) => {
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname === item.href ||
                  pathname.startsWith(`${item.href}/`);

            const Icon = item.icon;

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                aria-current={active ? "page" : undefined}
                className={`group relative flex items-center gap-3 rounded-xl px-3 py-3 text-[13px] font-medium transition-all ${
                  active
                    ? "bg-blue-500/15 text-white"
                    : "text-slate-400 hover:bg-white/[0.06] hover:text-white"
                }`}
              >
                {active && (
                  <span className="absolute bottom-2 left-0 top-2 w-[3px] rounded-r-full bg-blue-400" />
                )}

                <Icon
                  className={`h-[18px] w-[18px] ${
                    active
                      ? "text-blue-400"
                      : "text-slate-500 group-hover:text-slate-300"
                  }`}
                />

                <span>{item.name}</span>

                {active && (
                  <ChevronRight className="ml-auto h-4 w-4 text-blue-400" />
                )}
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="mt-auto px-4 pb-5">
        <div className="rounded-2xl border border-blue-400/15 bg-gradient-to-br from-blue-500/15 to-indigo-500/5 p-4">
          <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-blue-400/15 text-blue-300">
            <Sparkles className="h-5 w-5" />
          </div>

          <p className="text-[13px] font-semibold text-white">
            Intelligent processing
          </p>

          <p className="mt-1.5 text-xs leading-5 text-slate-400">
            Extract, classify and validate business documents with AI.
          </p>

          <div className="mt-3 flex items-center gap-2 text-[10px] font-medium text-blue-300">
            <ShieldCheck className="h-3.5 w-3.5" />
            Secure document workspace
          </div>
        </div>

        <div className="mt-5 flex items-center gap-3 border-t border-white/[0.08] pt-5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-700 text-slate-200">
            <UserRound className="h-5 w-5" />
          </div>

          <div className="min-w-0 flex-1">
            <p className="truncate text-[13px] font-semibold text-white">
              {user?.full_name || "User"}
            </p>
            <p className="truncate text-[11px] text-slate-400">
              {user?.email}
            </p>
          </div>

          <button
            onClick={handleLogout}
            title="Logout"
            aria-label="Logout"
            className="rounded-lg p-2 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300"
          >
            <LogOut className="h-[18px] w-[18px]" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#f6f8fc]">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[260px] lg:block">
        {sidebar}
      </aside>

      <header className="sticky top-0 z-30 flex h-[68px] items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-6 lg:hidden">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white">
            <Sparkles className="h-5 w-5" />
          </div>
          <span className="text-lg font-bold tracking-tight text-slate-900">
            QlamAI
          </span>
        </Link>

        <button
          onClick={() => setMobileOpen(true)}
          className="rounded-xl border border-slate-200 p-2 text-slate-700 hover:bg-slate-50"
          aria-label="Open navigation"
          aria-expanded={mobileOpen}
        >
          <Menu className="h-5 w-5" />
        </button>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            className="absolute inset-0 bg-slate-950/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation overlay"
          />
          <aside className="absolute inset-y-0 left-0 w-[280px] shadow-2xl">
            {sidebar}
          </aside>
        </div>
      )}

      <div className="min-h-screen lg:pl-[260px]">
        <div className="hidden h-[68px] items-center justify-between border-b border-slate-200/80 bg-white px-8 lg:flex">
          <div className="flex items-center gap-2 text-sm text-slate-500">
            <PanelLeftClose className="h-4 w-4" />
            <span>Workspace</span>
            <ChevronRight className="h-3.5 w-3.5" />
            <span className="font-semibold text-slate-800">
              {navigation.find((item) =>
                item.href === "/"
                  ? pathname === "/"
                  : pathname === item.href ||
                    pathname.startsWith(`${item.href}/`)
              )?.name || "Document Details"}
            </span>
          </div>

          <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            Workspace active
          </div>
        </div>

        <main className="mx-auto w-full max-w-[1600px] p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
