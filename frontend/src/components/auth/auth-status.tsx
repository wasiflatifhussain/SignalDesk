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
    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
      <span className="max-w-[16rem] truncate text-sm text-muted">
        {session.user.email}
      </span>
      <button
        type="button"
        onClick={() => void signOut()}
        className="rounded-full border border-line px-4 py-2 text-sm font-semibold hover:border-accent"
      >
        Sign out
      </button>
    </div>
  );
}
