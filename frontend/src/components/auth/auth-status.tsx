"use client";

import { useAuth } from "@/components/auth/auth-provider";

export function AuthStatus() {
  const { isAuthLoading, session, signOut } = useAuth();

  if (isAuthLoading) {
    return <span className="text-sm text-muted">Checking session...</span>;
  }

  if (!session?.user.email) {
    return <span className="text-sm text-muted">Not signed in</span>;
  }

  return (
    <div className="flex min-w-0 items-center justify-between gap-2 sm:justify-start">
      <span className="min-w-0 max-w-[13rem] truncate text-sm text-muted sm:max-w-[16rem]">
        {session.user.email}
      </span>
      <button
        type="button"
        onClick={() => void signOut()}
        className="shrink-0 rounded-full border border-line px-3 py-2 text-sm font-semibold hover:border-accent sm:px-4"
      >
        Sign out
      </button>
    </div>
  );
}
