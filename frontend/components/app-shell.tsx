"use client";

import { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-provider";
import { useQueryClient } from "@tanstack/react-query";

export function AppShell({
    children,
}: {
    children: React.ReactNode;
}) {
    const { user, loading, logout } = useAuth();
    const router = useRouter();
    const pathname = usePathname();
    const queryClient = useQueryClient();

    const isPublicRoute =
        pathname === "/login" || pathname === "/register";

    useEffect(() => {
        if (!loading && !user && !isPublicRoute) {
            router.replace("/login");
        }

        if (!loading && user && isPublicRoute) {
            router.replace("/");
        }
    }, [loading, user, isPublicRoute, router]);

    function handleLogout() {
        // Clear data cached for the previous user.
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
            <div className="flex min-h-screen items-center justify-center">
                <p className="text-sm text-slate-500">
                    Checking authentication...
                </p>
            </div>
        );
    }

    return (
        <>
            <header className="sticky top-0 z-40 w-full border-b bg-white">
                <div className="container mx-auto flex h-16 items-center justify-between px-4 sm:px-8">
                    <div className="flex items-center gap-8">
                        <Link href="/" className="text-lg font-bold tracking-tight">
                            Document Processing Agent
                        </Link>

                        {user && (
                            <nav className="flex items-center gap-6 text-sm font-medium text-slate-600">
                                <Link href="/" className="hover:text-slate-900">
                                    Dashboard
                                </Link>

                                <Link href="/upload" className="hover:text-slate-900">
                                    Upload
                                </Link>

                                <Link href="/documents" className="hover:text-slate-900">
                                    Documents
                                </Link>
                            </nav>
                        )}
                    </div>

                    {user && (
                        <div className="flex items-center gap-4">
                            <span className="hidden text-sm text-slate-600 sm:block">
                                {user.full_name || user.email}
                            </span>

                            <button
                                onClick={handleLogout}
                                className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
                            >
                                Logout
                            </button>
                        </div>
                    )}
                </div>
            </header>

            <main className="container mx-auto px-4 py-8 sm:px-8">
                {children}
            </main>
        </>
    );
}