import { useState, useEffect } from 'react'
import { getAdminStats, listUsers, registerUser, listTeams } from '../api/client'
import { Users, ShieldCheck, Plus, X } from 'lucide-react'

export default function AdminPage() {
  const [stats, setStats] = useState(null)
  const [users, setUsers] = useState([])
  const [teams, setTeams] = useState([])
  const [loading, setLoading] = useState(true)
  const [showUserForm, setShowUserForm] = useState(false)
  const [form, setForm] = useState({ username: '', email: '', password: '', role: 'member', team_id: '' })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const load = async () => {
    setLoading(true)
    try {
      const [statsRes, usersRes, teamsRes] = await Promise.all([getAdminStats(), listUsers(), listTeams()])
      setStats(statsRes.data)
      setUsers(usersRes.data)
      setTeams(teamsRes.data)
    } catch {}
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const handleCreateUser = async (e) => {
    e.preventDefault()
    setSaving(true); setError('')
    try {
      await registerUser(form)
      setShowUserForm(false)
      setForm({ username: '', email: '', password: '', role: 'member', team_id: '' })
      load()
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create user')
    } finally { setSaving(false) }
  }

  const roleColor = { admin: 'badge-red', team_lead: 'badge-yellow', member: 'badge-gray' }

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center gap-3 mb-6">
        <ShieldCheck size={22} style={{ color: 'var(--accent)' }} />
        <div>
          <h1 className="page-title mb-0">Admin Panel</h1>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>Manage users, teams, and system health</p>
        </div>
      </div>

      {/* Stats */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
          {[
            { label: 'Teams', value: stats.total_teams },
            { label: 'Users', value: stats.total_users },
            { label: 'Total Docs', value: stats.total_documents },
            { label: 'Indexed', value: stats.ready_documents },
          ].map(s => (
            <div key={s.label} className="card p-4 text-center">
              <div className="text-2xl font-semibold" style={{ fontFamily: 'Syne', color: 'var(--text-primary)' }}>{s.value}</div>
              <div className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>{s.label}</div>
            </div>
          ))}
        </div>
      )}

      {/* Users section */}
      <div className="card overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center gap-2">
            <Users size={15} style={{ color: 'var(--text-secondary)' }} />
            <span className="font-semibold text-sm" style={{ color: 'var(--text-primary)' }}>Users</span>
          </div>
          <button onClick={() => setShowUserForm(!showUserForm)} className="btn-primary text-xs py-1.5 px-3">
            {showUserForm ? <><X size={11} />Cancel</> : <><Plus size={11} />Add User</>}
          </button>
        </div>

        {showUserForm && (
          <div className="p-5 border-b" style={{ borderColor: 'var(--border)', background: 'var(--bg-hover)' }}>
            <form onSubmit={handleCreateUser} className="grid grid-cols-2 gap-3">
              <div><label className="label">Username</label>
                <input className="input" value={form.username} onChange={e => setForm({...form, username: e.target.value})} required />
              </div>
              <div><label className="label">Email</label>
                <input className="input" type="email" value={form.email} onChange={e => setForm({...form, email: e.target.value})} required />
              </div>
              <div><label className="label">Password</label>
                <input className="input" type="password" value={form.password} onChange={e => setForm({...form, password: e.target.value})} required />
              </div>
              <div><label className="label">Role</label>
                <select className="input" value={form.role} onChange={e => setForm({...form, role: e.target.value})}>
                  <option value="member">Member</option>
                  <option value="team_lead">Team Lead</option>
                  <option value="admin">Admin</option>
                </select>
              </div>
              <div className="col-span-2"><label className="label">Team</label>
                <select className="input" value={form.team_id} onChange={e => setForm({...form, team_id: e.target.value})}>
                  <option value="">No team</option>
                  {teams.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </div>
              {error && <p className="col-span-2 text-xs" style={{ color: 'var(--danger)' }}>{error}</p>}
              <div className="col-span-2">
                <button type="submit" disabled={saving} className="btn-primary">
                  {saving ? <><span className="spinner" />Creating…</> : 'Create User'}
                </button>
              </div>
            </form>
          </div>
        )}

        {loading ? (
          <div className="flex justify-center py-8"><span className="spinner" /></div>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['User', 'Email', 'Role', 'Team', 'Status'].map(h => (
                  <th key={h} className="px-4 py-3 text-left" style={{ color: 'var(--text-muted)', fontSize: 11, fontWeight: 600, letterSpacing: '0.05em', textTransform: 'uppercase' }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {users.map((u, i) => (
                <tr key={u.id} style={{ borderBottom: i < users.length - 1 ? '1px solid var(--border)' : 'none' }}>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <div className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-semibold"
                        style={{ background: 'var(--accent)', color: 'white' }}>{u.username[0]?.toUpperCase()}</div>
                      <span style={{ color: 'var(--text-primary)' }}>{u.username}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>{u.email}</td>
                  <td className="px-4 py-3"><span className={`badge ${roleColor[u.role] || 'badge-gray'}`}>{u.role}</span></td>
                  <td className="px-4 py-3" style={{ color: 'var(--text-muted)' }}>
                    {teams.find(t => t.id === u.team_id)?.name || '—'}
                  </td>
                  <td className="px-4 py-3"><span className={`badge ${u.is_active ? 'badge-green' : 'badge-red'}`}>{u.is_active ? 'Active' : 'Inactive'}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
