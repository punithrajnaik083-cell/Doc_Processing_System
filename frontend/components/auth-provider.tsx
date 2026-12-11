
"use client";

import React, {
    createContext,
    useContext,
    useEffect,
    useState,
} from "react";

import {
    apiFetch,
    getAccessToken,
    setAccessToken,
    clearAccessToken,
} from "@/lib/api";

import { signInWithPopup, signOut } from "firebase/auth";
import { auth, googleProvider } from "@/lib/firebase";

interface AuthUser {
    id: string;
    email: string;
    full_name: string | null;
    is_active: boolean;
}

interface AuthResponse {
    access_token: string;
    token_type: string;
    user: AuthUser;
}
interface RegistrationResponse {
    message: string;
    email: string;
}

interface AuthContextType {
    user: AuthUser | null;
    loading: boolean;
    login: (email: string, password: string) => Promise<void>;
    loginWithGoogle: () => Promise<void>;
    register: (
        email: string,
        password: string,
        fullName: string
    ) => Promise<RegistrationResponse>;
    logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({
    children,
}: {
    children: React.ReactNode;
}) {
    const [user, setUser] = useState<AuthUser | null>(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        let active = true;

        async function restoreSession() {
            const token = getAccessToken();

            if (!token) {
                if (active) setLoading(false);
                return;
            }

            try {
                const currentUser = await apiFetch<AuthUser>("/api/auth/me");

                if (active) {
                    setUser(currentUser);
                }
            } catch {
                clearAccessToken();

                if (active) {
                    setUser(null);
                }
            } finally {
                if (active) {
                    setLoading(false);
                }
            }
        }

        restoreSession();

        return () => {
            active = false;
        };
    }, []);

    async function login(email: string, password: string) {
        const response = await apiFetch<AuthResponse>("/api/auth/login", {
            method: "POST",
            body: JSON.stringify({ email, password }),
        });

        setAccessToken(response.access_token);
        setUser(response.user);
    }

    async function loginWithGoogle() {
        const result = await signInWithPopup(auth, googleProvider);
        const idToken = await result.user.getIdToken();

        try {
            const response = await apiFetch<AuthResponse>("/api/auth/google", {
                method: "POST",
                body: JSON.stringify({
                    id_token: idToken,
                }),
            });

            setAccessToken(response.access_token);
            setUser(response.user);
        } catch (error) {
            await signOut(auth);
            throw error;
        }
    }

    async function register(
        email: string,
        password: string,
        fullName: string
    ): Promise<RegistrationResponse> {
        const response = await apiFetch<RegistrationResponse>("/api/auth/register", {
            method: "POST",
            body: JSON.stringify({
                email,
                password,
                full_name: fullName || null,
            }),
        });

        return response;
    }

    async function logout() {
        clearAccessToken();
        setUser(null);

        try {
            await signOut(auth);
        } catch (error) {
            console.error("Firebase sign-out failed:", error);
        }
    }

    return (
        <AuthContext.Provider
            value={{
                user,
                loading,
                login,
                loginWithGoogle,
                register,
                logout,
            }}
        >
            {children}
        </AuthContext.Provider>
    );
}

export function useAuth() {
    const context = useContext(AuthContext);

    if (context === undefined) {
        throw new Error("useAuth must be used within an AuthProvider");
    }

    return context;
}
