import type { ReactNode } from 'react'

type PageShellProps = {
  title: string
  description: string
  children?: ReactNode
}

export function PageShell({ title, description, children }: PageShellProps) {
  return (
    <section className="mx-auto max-w-5xl">
      <header className="mb-8">
        <h2 className="text-2xl font-semibold tracking-tight text-[var(--ink)]">{title}</h2>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-[var(--muted)]">{description}</p>
      </header>
      <div className="rounded-xl border border-[var(--line)] bg-[var(--panel)] p-6 shadow-sm">
        {children ?? (
          <p className="text-sm text-[var(--muted)]">
            Placeholder for Phase 0. Feature implementation starts in later phases.
          </p>
        )}
      </div>
    </section>
  )
}
