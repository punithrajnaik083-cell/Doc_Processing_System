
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
} from "lucide-react";

const navigation = [
    {
        name: "Dashboard",
        href: "/",
        icon: LayoutDashboard,
    },
    {
        name: "Upload Documents",
        href: "/upload",
        icon: Upload,
    },
    {
        name: "All Documents",
        href: "/documents",
        icon: FileText,
    },
];

export function AppShell({
    children,
}: {
    children: React.ReactNode;
}) {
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
                    <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-lg shadow-indigo-200">
                        <Sparkles className="h-6 w-6" />
                    </div>
                    <p className="text-sm font-medium text-slate-500">
                        Loading QlamAI workspace...
                    </p>
                </div>
            </div>
        );
    }

    if (isPublicRoute) {
        return <>{children}</>;
    }

    const sidebar = (
        <div className="flex h-full flex-col bg-slate-950 text-white">
            {/* Branding */}
            <div className="flex h-20 items-center gap-3 border-b border-white/10 px-6">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 shadow-lg shadow-indigo-950/40">
                    <Sparkles className="h-6 w-6 text-white" />
                </div>

                <div>
                    <h1 className="text-xl font-bold tracking-tight">
                        QlamAI
                    </h1>
                    <p className="text-[11px] tracking-wider text-slate-400">
                        SMART DOCUMENT PROCESSING
                    </p>
                </div>

                <button
                    onClick={() => setMobileOpen(false)}
                    className="ml-auto rounded-lg p-2 text-slate-400 hover:bg-white/10 lg:hidden"
                    aria-label="Close navigation"
                >
                    <X className="h-5 w-5" />
                </button>
            </div>

            {/* Navigation */}
            <div className="px-4 pt-8">
                <p className="mb-4 px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-500">
                    Workspace
                </p>

                <nav className="space-y-2">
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
                                className={`group flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition-all duration-200 ${active
                                    ? "bg-gradient-to-r from-indigo-600 to-violet-600 text-white shadow-lg shadow-indigo-950/40"
                                    : "text-slate-400 hover:bg-white/5 hover:text-white"
                                    }`}
                            >
                                <Icon
                                    className={`h-5 w-5 ${active
                                        ? "text-white"
                                        : "text-slate-400 group-hover:text-indigo-300"
                                        }`}
                                />

                                <span>{item.name}</span>

                                {active && (
                                    <ChevronRight className="ml-auto h-4 w-4 text-indigo-200" />
                                )}
                            </Link>
                        );
                    })}
                </nav>
            </div>

            {/* AI information card */}
            <div className="mt-auto px-4 pb-5">
                <div className="rounded-2xl border border-indigo-400/20 bg-gradient-to-br from-indigo-500/20 to-violet-500/10 p-4">
                    <div className="mb-3 flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-500/20 text-indigo-300">
                        <Sparkles className="h-5 w-5" />
                    </div>

                    <p className="text-sm font-semibold text-white">
                        AI-powered processing
                    </p>

                    <p className="mt-1 text-xs leading-5 text-slate-400">
                        Extract, classify and validate business documents intelligently.
                    </p>
                </div>

                {/* User profile */}
                <div className="mt-5 flex items-center gap-3 border-t border-white/10 pt-5">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-600">
                        <UserRound className="h-5 w-5 text-white" />
                    </div>

                    <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-white">
                            {user?.full_name || "User"}
                        </p>
                        <p className="truncate text-xs text-slate-400">
                            {user?.email}
                        </p>
                    </div>

                    <button
                        onClick={handleLogout}
                        title="Logout"
                        aria-label="Logout"
                        className="rounded-lg p-2 text-slate-400 transition hover:bg-rose-500/10 hover:text-rose-400"
                    >
                        <LogOut className="h-5 w-5" />
                    </button>
                </div>
            </div>
        </div>
    );

    return (
        <div className="min-h-screen bg-slate-50">
            {/* Desktop sidebar */}
            <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 lg:block">
                {sidebar}
            </aside>

            {/* Mobile header */}
            <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 shadow-sm lg:hidden">
                <Link href="/" className="flex items-center gap-2">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
                        <Sparkles className="h-5 w-5" />
                    </div>
                    <span className="text-lg font-bold text-slate-900">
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

            {/* Mobile sidebar */}
            {mobileOpen && (
                <div className="fixed inset-0 z-50 lg:hidden">
                    <button
                        className="absolute inset-0 bg-slate-950/60"
                        onClick={() => setMobileOpen(false)}
                        aria-label="Close navigation overlay"
                    />

                    <aside className="absolute inset-y-0 left-0 w-72 shadow-2xl">
                        {sidebar}
                    </aside>
                </div>
            )}

            {/* Main content */}
            <div className="min-h-screen lg:pl-64">
                <main className="mx-auto w-full max-w-[1600px] p-4 sm:p-6 lg:p-8">
                    {children}
                </main>
            </div>
        </div>
    );
}
