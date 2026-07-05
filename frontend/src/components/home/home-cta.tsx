"use client";

import Link from "next/link";

import { useAuth } from "@/components/auth";

export function HomeCta() {
  const { isAuthLoading, session } = useAuth();

  const label = isAuthLoading
    ? "Checking session..."
    : session
      ? "Open Portfolio Workspace"
      : "Sign in to start";

  return (
    <div className="mt-8 flex flex-col gap-3 sm:flex-row">
      <Link
        href="/portfolio"
        aria-disabled={isAuthLoading}
        className="rounded-full bg-accent px-6 py-3 text-center font-semibold text-white shadow-lg shadow-teal-900/10 hover:bg-accent-dark aria-disabled:pointer-events-none aria-disabled:opacity-70"
      >
        {label}
      </Link>
    </div>
  );
}
