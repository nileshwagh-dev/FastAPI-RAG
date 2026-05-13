import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { getAdminStats, listDocuments, listTeams } from '../api/client'
import { FileText, Users, Search, Upload, CheckCircle, Clock, AlertCircle, TrendingUp } from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'

export default function DashboardPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [stats, setStats] = useState(null)
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const load = async () => {
      try {
        const [docsRes] = await Promise.all([listDocuments()])
        setDocs(docsRes.data)
        if (user?.role === 'admin') {
          const statsRes = await getAdminStats()
          setStats(statsRes.data)
        }
      } catch (e) { console.error(e) }
      finally { setLoading(false) }
    }
    load()
  }, [user])

  const ready = docs.filter(d => d.status === 'ready').length
  const processing = docs.filter(d => d.status === 'processing').length
  const failed = docs.filter(d => d.status === 'failed').length

  const recentDocs = docs.slice(0, 5)

  const StatCard = ({ icon: Icon, label, value, color = 'var(--accent)' }) => (
    <div className="card p-5 flex items-center gap-4">
      <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0"
        style={{ background: `${color}20` }}>
        <Icon size={18} style={{ color }} />
      </div>
      <div>
        <div className="text-2xl font-semibold" style={{ fontFamily: 'Syne', color: 'var(--text-primary)' }}>
          {value ?? <span className="spinner" />}
        </div>
        <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>{label}</div>
      </div>
    </div>
  )

  return (
    <div className="p-6 max-w-6xl mx-auto">
      {/* Header */}
      <div className="mb-6">
        <h1 className="page-title">
          {user?.role === 'admin' ? 'Command Center' : 'My Dashboard'}
        </h1>
        <p className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
          {user?.role === 'admin'
            ? 'Full organization intelligence overview'
            : `Reports and insights for your team`}
        </p>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        {user?.role === 'admin' && (
          <StatCard icon={Users} label="Teams" value={stats?.total_teams} />
        )}
        <StatCard icon={FileText} label="Documents" value={docs.length} />
        <StatCard icon={CheckCircle} label="Indexed" value={ready} color="var(--success)" />
        <StatCard icon={Clock} label="Processing" value={processing} color="var(--warning)" />
        {failed > 0 && <StatCard icon={AlertCircle} label="Failed" value={failed} color="var(--danger)" />}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Quick actions */}
        <div className="card p-5">
          <p className="section-title mb-4">Quick Actions</p>
          <div className="space-y-2">
            <button onClick={() => navigate('/upload')} className="w-full btn-primary justify-start">
              <Upload size={14} /> Upload Weekly Report
            </button>
            <button onClick={() => navigate('/query')} className="w-full btn-ghost justify-start">
              <Search size={14} /> Query Intelligence
            </button>
          </div>
        </div>

        {/* Recent uploads */}
        <div className="card p-5 lg:col-span-2">
          <p className="section-title mb-4">Recent Uploads</p>
          {loading ? (
            <div className="flex justify-center py-6"><span className="spinner" /></div>
          ) : recentDocs.length === 0 ? (
            <p className="text-sm text-center py-6" style={{ color: 'var(--text-muted)' }}>
              No documents yet — upload your first report
            </p>
          ) : (
            <div className="space-y-2">
              {recentDocs.map(doc => (
                <div key={doc.id} className="flex items-center gap-3 px-3 py-2.5 rounded-lg"
                  style={{ background: 'var(--bg-hover)' }}>
                  <FileText size={14} style={{ color: 'var(--text-muted)' }} />
                  <div className="flex-1 min-w-0">
                    <div className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>
                      {doc.filename}
                    </div>
                    <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                      {doc.week_label} · {doc.chunk_count} chunks
                    </div>
                  </div>
                  <span className={`badge ${doc.status === 'ready' ? 'badge-green' : doc.status === 'processing' ? 'badge-yellow' : 'badge-red'}`}>
                    {doc.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Admin: team doc distribution */}
        {user?.role === 'admin' && stats?.team_document_counts?.length > 0 && (
          <div className="card p-5 lg:col-span-3">
            <p className="section-title mb-4">Documents per Team</p>
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={stats.team_document_counts} margin={{ top: 0, right: 0, left: -20, bottom: 0 }}>
                <XAxis dataKey="team" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: 'var(--text-muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 8 }}
                  labelStyle={{ color: 'var(--text-primary)' }}
                  itemStyle={{ color: '#6b9fff' }}
                />
                <Bar dataKey="docs" radius={[4, 4, 0, 0]}>
                  {stats.team_document_counts.map((_, i) => (
                    <Cell key={i} fill={i % 2 === 0 ? 'var(--accent)' : '#7c3aed'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  )
}
