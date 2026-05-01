"use client";

import { ReactNode } from "react";

import { AuthForm } from "@/components/auth/auth-form";
import { useAuth } from "@/components/auth/auth-provider";

export function AuthGate({ children }: { children: ReactNode }) {
  const { isAuthLoading, session } = useAuth();

  if (isAuthLoading) {
    return (
      <div className="rounded-[1.75rem] border border-line bg-card/90 p-6 text-muted">
        Checking your session...
      </div>
    );
  }

  if (!session) {
    return <AuthForm />;
  }

  return <>{children}</>;
}
