import { NavLink, Outlet } from 'react-router-dom'

import { useAuth } from '../auth/AuthContext'

const navItems = [
  { to: '/', label: 'Dashboard', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/analysis/new', label: 'New Analysis', roles: ['ADMIN', 'ANALYST'] },
  { to: '/upload/image', label: 'Image Upload', roles: ['ADMIN', 'ANALYST'] },
  { to: '/upload/bom', label: 'BOM Upload', roles: ['ADMIN', 'ANALYST'] },
  { to: '/bom', label: 'BOM Analysis', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/components/search', label: 'Component Search', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/components', label: 'Component Intelligence', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/analysis/results', label: 'Results', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/viewer/pcb', label: 'PCB Viewer', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/vision', label: 'PCB Vision', roles: ['ADMIN', 'ANALYST', 'REVIEWER'] },
  { to: '/materials', label: 'Material Analysis', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/reports', label: 'Reports', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/assistant', label: 'Assistant', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/knowledge', label: 'Knowledge Base', roles: ['ADMIN', 'ANALYST', 'REVIEWER', 'VIEWER'] },
  { to: '/settings', label: 'Settings', roles: ['ADMIN'] },
]

export function Layout() {
  const { user, logout } = useAuth()
  const role = (user?.role || 'VIEWER').toUpperCase()
  const visible = navItems.filter((item) => item.roles.includes(role))

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[240px_1fr]">
      <aside className="border-b border-[var(--line)] bg-[var(--panel)] lg:border-b-0 lg:border-r">
        <div className="px-5 py-6">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[var(--brand)]">
            PDS-007
          </p>
          <h1 className="mt-1 text-xl font-semibold text-[var(--ink)]">RECYCLAI</h1>
          <p className="mt-2 text-sm text-[var(--muted)]">
            Critical materials identification
          </p>
          <p className="mt-3 text-xs text-[var(--muted)]">
            {user?.email} · {role}
          </p>
          <button
            type="button"
            onClick={() => void logout()}
            className="mt-2 text-xs text-[var(--brand-dark)] underline"
          >
            Sign out
          </button>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-4 lg:flex-col lg:overflow-visible">
          {visible.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                [
                  'whitespace-nowrap rounded-md px-3 py-2 text-sm transition',
                  isActive
                    ? 'bg-teal-50 font-medium text-[var(--brand-dark)]'
                    : 'text-[var(--muted)] hover:bg-slate-50 hover:text-[var(--ink)]',
                ].join(' ')
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="px-6 py-8 lg:px-10">
        <Outlet />
      </main>
    </div>
  )
}
