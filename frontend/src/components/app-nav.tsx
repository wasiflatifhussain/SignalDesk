"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { AuthStatus } from "@/components/auth";
import { getLatestReportId, LATEST_REPORT_UPDATED_EVENT } from "@/lib/latest-report";

type AppNavProps = {
  active?: "portfolio" | "reports";
  showAuth?: boolean;
};

function navLinkClass(isActive: boolean): string {
  return isActive
    ? "inline-flex justify-center rounded-full border border-accent px-4 py-2 text-sm font-semibold text-accent-dark"
    : "inline-flex justify-center rounded-full border border-line px-4 py-2 text-sm text-muted hover:border-accent";
}

export function AppNav({ active, showAuth = true }: AppNavProps) {
  const [latestReportId, setLatestReportId] = useState<string | null>(null);

  useEffect(() => {
    setLatestReportId(getLatestReportId());

    function handleLatestReportUpdate() {
      setLatestReportId(getLatestReportId());
    }

    window.addEventListener(LATEST_REPORT_UPDATED_EVENT, handleLatestReportUpdate);
    return () => {
      window.removeEventListener(LATEST_REPORT_UPDATED_EVENT, handleLatestReportUpdate);
    };
  }, []);

  const reportsHref = latestReportId ? `/reports/${latestReportId}` : "/reports";

  return (
    <nav className="flex flex-col gap-4 border-b border-line pb-5 sm:flex-row sm:items-center sm:justify-between">
      <Link href="/" className="font-mono text-xs font-semibold uppercase sm:text-sm">
        SignalDesk
      </Link>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <Link href="/portfolio" className={navLinkClass(active === "portfolio")}>
          Portfolio
        </Link>
        <Link href={reportsHref} className={navLinkClass(active === "reports")}>
          Reports
        </Link>
        {showAuth ? <AuthStatus /> : null}
      </div>
    </nav>
  );
}
