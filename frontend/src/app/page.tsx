import { fetchHealth, API_BASE } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  let health: Awaited<ReturnType<typeof fetchHealth>> | null = null;
  let error: string | null = null;

  try {
    health = await fetchHealth();
  } catch (e) {
    error = e instanceof Error ? e.message : "Failed to reach API";
  }

  return (
    <main className="mx-auto max-w-4xl px-6 py-16">
      <header className="mb-12">
        <p className="text-sm font-medium uppercase tracking-wider text-brand-500">
          Trend Hunter Agent
        </p>
        <h1 className="mt-2 text-4xl font-bold tracking-tight">
          Opportunity radar
        </h1>
        <p className="mt-3 max-w-2xl text-[var(--muted)]">
          MVP dashboard — Reddit ingestion, pain-point detection, and startup
          idea generation. Milestone M0 scaffold.
        </p>
      </header>

      <section className="grid gap-4 sm:grid-cols-2">
        <Card title="API status">
          {health ? (
            <ul className="space-y-1 text-sm">
              <li>
                <span className="text-[var(--muted)]">Status:</span>{" "}
                <span className="text-emerald-400">{health.status}</span>
              </li>
              <li>
                <span className="text-[var(--muted)]">Version:</span>{" "}
                {health.version}
              </li>
              <li>
                <span className="text-[var(--muted)]">Env:</span>{" "}
                {health.environment}
              </li>
            </ul>
          ) : (
            <p className="text-sm text-amber-400">
              {error ?? "API offline — start backend on :8000"}
            </p>
          )}
        </Card>

        <Card title="Endpoints">
          <ul className="space-y-1 font-mono text-xs text-[var(--muted)]">
            <li>{API_BASE}/health</li>
            <li>{API_BASE}/api/v1/status</li>
            <li>{API_BASE}/docs</li>
          </ul>
        </Card>
      </section>

      <section className="mt-10 rounded-xl border border-[var(--border)] bg-[var(--card)] p-6">
        <h2 className="text-lg font-semibold">Roadmap (next)</h2>
        <ol className="mt-4 list-decimal space-y-2 pl-5 text-sm text-[var(--muted)]">
          <li>M1 — Database schema + Alembic migrations</li>
          <li>M2 — Reddit scraper (PRAW) + Celery</li>
          <li>M3 — Pain point extraction (OpenAI)</li>
          <li>M4 — Startup idea generation</li>
          <li>M5 — Full dashboard UI</li>
        </ol>
      </section>
    </main>
  );
}

function Card({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-5">
      <h2 className="text-sm font-medium text-[var(--muted)]">{title}</h2>
      <div className="mt-3">{children}</div>
    </div>
  );
}
