import Link from "next/link";

type ReportPageProps = {
  params: Promise<{
    reportId: string;
  }>;
};

export default async function ReportPage({ params }: ReportPageProps) {
  const { reportId } = await params;

  return (
    <main className="mx-auto min-h-screen w-full max-w-6xl px-4 py-6 sm:px-10 sm:py-8">
      <Link href="/" className="font-mono text-sm font-semibold uppercase tracking-[0.28em] text-accent-dark">
        SignalDesk
      </Link>
      <section className="mt-8 rounded-[2rem] border border-line bg-card/85 p-5 shadow-xl shadow-stone-900/10 sm:mt-12 sm:p-8">
        <p className="font-mono text-xs font-semibold uppercase tracking-[0.28em] text-muted">
          Phase 4 target
        </p>
        <h1 className="mt-4 text-3xl font-semibold tracking-[-0.04em] sm:text-4xl">Risk Analysis Report</h1>
        <p className="mt-4 max-w-2xl text-lg leading-8 text-muted">
          Report shell for <span className="break-all font-mono text-foreground">{reportId}</span>. This
          page will render structured risk drivers, news impact analysis, AI briefing sections,
          and the report-grounded copilot.
        </p>
      </section>
    </main>
  );
}
