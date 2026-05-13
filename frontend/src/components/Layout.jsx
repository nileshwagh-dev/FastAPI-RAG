import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import {
  LayoutDashboard, Search, Upload, FileText,
  Users, Settings, LogOut, Zap
} from 'lucide-react'

const navItems = [
  { to: '/',          icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/query',     icon: Search,          label: 'Query Intelligence' },
  { to: '/upload',    icon: Upload,          label: 'Upload Reports' },
  { to: '/documents', icon: FileText,        label: 'Documents' },
  { to: '/teams',     icon: Users,           label: 'Teams' },
]

export default function Layout() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()

  const handleSignOut = () => { signOut(); navigate('/login') }

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-56 flex flex-col flex-shrink-0 border-r" style={{ background: 'var(--bg-secondary)', borderColor: 'var(--border)' }}>
        {/* Logo */}
        <div className="px-5 py-5 border-b" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ background: 'var(--accent)' }}>
              <Zap size={14} className="text-white" />
            </div>
            <div>
              <div className="font-display font-700 text-sm leading-none" style={{ fontFamily: 'Syne', fontWeight: 700, color: 'var(--text-primary)' }}>TeamIntel</div>
              <div className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>RAG Platform</div>
            </div>
          </div>
        </div>

        {/* Nav */}
        <nav className="flex-1 px-3 py-4 space-y-0.5">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-all duration-150 ${
                  isActive
                    ? 'font-medium'
                    : 'font-normal'
                }`
              }
              style={({ isActive }) => ({
                background: isActive ? 'var(--accent-glow)' : 'transparent',
                color: isActive ? '#6b9fff' : 'var(--text-secondary)',
                borderLeft: isActive ? '2px solid var(--accent)' : '2px solid transparent',
              })}
            >
              <Icon size={15} />
              {label}
            </NavLink>
          ))}

          {user?.role === 'admin' && (
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-all duration-150`
              }
              style={({ isActive }) => ({
                background: isActive ? 'var(--accent-glow)' : 'transparent',
                color: isActive ? '#6b9fff' : 'var(--text-secondary)',
                borderLeft: isActive ? '2px solid var(--accent)' : '2px solid transparent',
              })}
            >
              <Settings size={15} />
              Admin
            </NavLink>
          )}
        </nav>

        {/* User info */}
        <div className="px-3 py-4 border-t" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center gap-3 px-3 py-2 rounded-lg" style={{ background: 'var(--bg-hover)' }}>
            <div className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-semibold flex-shrink-0"
              style={{ background: 'var(--accent)', color: 'white' }}>
              {user?.username?.[0]?.toUpperCase()}
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-xs font-medium truncate" style={{ color: 'var(--text-primary)' }}>{user?.username}</div>
              <div className="text-xs truncate" style={{ color: 'var(--text-muted)' }}>{user?.role}</div>
            </div>
            <button onClick={handleSignOut} className="transition-colors" style={{ color: 'var(--text-muted)' }}
              title="Sign out">
              <LogOut size={14} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
