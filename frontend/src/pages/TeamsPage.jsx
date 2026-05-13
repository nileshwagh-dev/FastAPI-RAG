import { useState, useEffect } from 'react'
import { listTeams, createTeam } from '../api/client'
import { useAuth } from '../hooks/useAuth'
import { Users, Plus, X } from 'lucide-react'

export default function TeamsPage() {
  const { user } = useAuth()
  const [teams, setTeams] = useState([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [name, setName] = useState('')
  const [desc, setDesc] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const load = () => {
    setLoading(true)
    listTeams().then(r => setTeams(r.data)).finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const handleCreate = async (e) => {
    e.preventDefault()
    setSaving(true); setError('')
    try {
      await createTeam({ name, description: desc })
      setName(''); setDesc(''); setShowForm(false); load()
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create team')
    } finally { setSaving(false) }
  }

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="page-title mb-1">Teams</h1>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>{teams.length} teams registered</p>
        </div>
        {user?.role === 'admin' && (
          <button onClick={() => setShowForm(!showForm)} className="btn-primary">
            {showForm ? <X size={13} /> : <Plus size={13} />}
            {showForm ? 'Cancel' : 'New Team'}
          </button>
        )}
      </div>

      {showForm && (
        <div className="card p-5 mb-5">
          <p className="section-title mb-3">Create Team</p>
          <form onSubmit={handleCreate} className="space-y-3">
            <div>
              <label className="label">Team Name</label>
              <input className="input" placeholder="e.g. Backend Engineering" value={name}
                onChange={e => setName(e.target.value)} required />
            </div>
            <div>
              <label className="label">Description (optional)</label>
              <input className="input" placeholder="What does this team work on?" value={desc}
                onChange={e => setDesc(e.target.value)} />
            </div>
            {error && <p className="text-xs" style={{ color: 'var(--danger)' }}>{error}</p>}
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? <><span className="spinner" />Creating…</> : 'Create Team'}
            </button>
          </form>
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-12"><span className="spinner" style={{ width: 28, height: 28 }} /></div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {teams.map(team => (
            <div key={team.id} className="card-hover p-5">
              <div className="flex items-start gap-3">
                <div className="w-9 h-9 rounded-xl flex items-center justify-center flex-shrink-0 font-bold text-sm"
                  style={{ background: 'var(--accent-glow)', color: '#6b9fff' }}>
                  {team.name[0]?.toUpperCase()}
                </div>
                <div className="flex-1 min-w-0">
                  <h3 className="font-semibold text-sm truncate" style={{ color: 'var(--text-primary)' }}>{team.name}</h3>
                  {team.description && (
                    <p className="text-xs mt-0.5 line-clamp-2" style={{ color: 'var(--text-muted)' }}>{team.description}</p>
                  )}
                  <div className="flex items-center gap-3 mt-2">
                    <span className="text-xs flex items-center gap-1" style={{ color: 'var(--text-muted)' }}>
                      <Users size={10} /> {team.member_count ?? '—'} members
                    </span>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
