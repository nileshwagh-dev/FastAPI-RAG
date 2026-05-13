import { useState, useEffect } from 'react'
import { useAuth } from '../hooks/useAuth'
import { listTeams, queryWeeklySummary, queryCrossTeam, queryBlockers, queryGoalsProgress, queryMonthlyRollup, queryFreeform } from '../api/client'
import ReactMarkdown from 'react-markdown'
import { Search, FileText, GitCompare, AlertTriangle, Target, Calendar, MessageSquare, ChevronDown, ChevronUp, ExternalLink } from 'lucide-react'
import { format, getISOWeek } from 'date-fns'

const MODES = [
  { id: 'weekly',   icon: FileText,      label: 'Weekly Summary',     desc: 'Full breakdown of what a team did this week', color: '#1a50ff' },
  { id: 'cross',    icon: GitCompare,    label: 'Cross-Team',         desc: 'Compare progress across multiple teams',      color: '#7c3aed', adminOnly: true },
  { id: 'blockers', icon: AlertTriangle, label: 'Blockers & Risks',   desc: 'Surface impediments and risks from reports',  color: '#f59e0b' },
  { id: 'goals',    icon: Target,        label: 'Goals vs Progress',  desc: 'Assess team progress against stated goals',   color: '#10b981' },
  { id: 'monthly',  icon: Calendar,      label: 'Monthly Rollup',     desc: 'Executive-level monthly report across teams', color: '#ec4899' },
  { id: 'ask',      icon: MessageSquare, label: 'Ask Anything',       desc: 'Freeform question answered from all reports', color: '#06b6d4' },
]

function SourceList({ sources }) {
  const [open, setOpen] = useState(false)
  if (!sources?.length) return null
  return (
    <div className="mt-4">
      <button onClick={() => setOpen(!open)} className="flex items-center gap-2 text-xs font-medium transition-colors"
        style={{ color: 'var(--text-secondary)' }}>
        {open ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
        {sources.length} source{sources.length > 1 ? 's' : ''} used
      </button>
      {open && (
        <div className="mt-2 space-y-1.5">
          {sources.map((s, i) => (
            <div key={i} className="flex items-center gap-2 px-3 py-2 rounded-lg text-xs"
              style={{ background: 'var(--bg-hover)' }}>
              <ExternalLink size={11} style={{ color: 'var(--text-muted)' }} />
              <span style={{ color: 'var(--text-primary)' }}>{s.filename}</span>
              <span style={{ color: 'var(--text-muted)' }}>·</span>
              <span style={{ color: 'var(--text-secondary)' }}>{s.team}</span>
              <span style={{ color: 'var(--text-muted)' }}>{s.week}</span>
              <span className="ml-auto badge badge-blue">{(s.relevance_score * 100).toFixed(0)}% match</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function QueryPage() {
  const { user } = useAuth()
  const [mode, setMode] = useState('weekly')
  const [teams, setTeams] = useState([])
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  // Form state
  const [teamId, setTeamId] = useState(user?.team_id || '')
  const [teamIds, setTeamIds] = useState([])
  const [weekLabel, setWeekLabel] = useState(() => {
    const now = new Date()
    return `${now.getFullYear()}-W${String(getISOWeek(now)).padStart(2, '0')}`
  })
  const [monthLabel, setMonthLabel] = useState(() => format(new Date(), 'yyyy-MM'))
  const [period, setPeriod] = useState('Q4 2024')
  const [question, setQuestion] = useState('')

  useEffect(() => {
    listTeams().then(r => setTeams(r.data)).catch(() => {})
  }, [])

  const currentMode = MODES.find(m => m.id === mode)
  const visibleModes = MODES.filter(m => !m.adminOnly || user?.role === 'admin')

  const handleQuery = async () => {
    setError('')
    setResult(null)
    setLoading(true)
    try {
      let res
      switch (mode) {
        case 'weekly':
          res = await queryWeeklySummary({ team_id: teamId, week_label: weekLabel }); break
        case 'cross':
          res = await queryCrossTeam({ team_ids: teamIds.length ? teamIds : null, week_label: weekLabel }); break
        case 'blockers':
          res = await queryBlockers({ team_id: user?.role === 'admin' ? (teamId || null) : undefined, week_label: weekLabel }); break
        case 'goals':
          res = await queryGoalsProgress({ team_id: teamId, period }); break
        case 'monthly':
          res = await queryMonthlyRollup({ team_ids: teamIds.length ? teamIds : null, month_label: monthLabel }); break
        case 'ask':
          res = await queryFreeform({ question, team_id: user?.role === 'admin' ? (teamId || null) : undefined }); break
      }
      setResult(res?.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Query failed — please try again')
    } finally {
      setLoading(false)
    }
  }

  const toggleTeamId = (id) => {
    setTeamIds(prev => prev.includes(id) ? prev.filter(t => t !== id) : [...prev, id])
  }

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <h1 className="page-title mb-1">Query Intelligence</h1>
      <p className="text-sm mb-6" style={{ color: 'var(--text-secondary)' }}>
        Ask structured or freeform questions across all indexed team reports
      </p>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Left: mode selector + params */}
        <div className="space-y-4">
          {/* Mode picker */}
          <div className="card p-3 space-y-1">
            <p className="section-title px-2 pb-2">Query Mode</p>
            {visibleModes.map(m => (
              <button
                key={m.id}
                onClick={() => { setMode(m.id); setResult(null); setError('') }}
                className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left transition-all duration-150"
                style={{
                  background: mode === m.id ? `${m.color}18` : 'transparent',
                  borderLeft: `2px solid ${mode === m.id ? m.color : 'transparent'}`,
                }}
              >
                <m.icon size={14} style={{ color: mode === m.id ? m.color : 'var(--text-muted)', flexShrink: 0 }} />
                <div>
                  <div className="text-xs font-medium" style={{ color: mode === m.id ? 'var(--text-primary)' : 'var(--text-secondary)' }}>
                    {m.label}
                  </div>
                </div>
              </button>
            ))}
          </div>

          {/* Params */}
          <div className="card p-4 space-y-3">
            <p className="section-title">Parameters</p>

            {/* Single team selector */}
            {['weekly', 'blockers', 'goals', 'ask'].includes(mode) && (
              <div>
                <label className="label">Team</label>
                <select className="input" value={teamId} onChange={e => setTeamId(e.target.value)}
                  disabled={user?.role !== 'admin'}>
                  {user?.role === 'admin' && <option value="">All teams</option>}
                  {teams.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </div>
            )}

            {/* Multi-team selector for cross/monthly */}
            {['cross', 'monthly'].includes(mode) && user?.role === 'admin' && (
              <div>
                <label className="label">Teams (leave empty = all)</label>
                <div className="space-y-1 max-h-32 overflow-y-auto">
                  {teams.map(t => (
                    <label key={t.id} className="flex items-center gap-2 px-2 py-1 rounded cursor-pointer text-xs"
                      style={{ color: 'var(--text-secondary)' }}>
                      <input type="checkbox" className="accent-blue-500"
                        checked={teamIds.includes(t.id)} onChange={() => toggleTeamId(t.id)} />
                      {t.name}
                    </label>
                  ))}
                </div>
              </div>
            )}

            {/* Week label */}
            {['weekly', 'cross', 'blockers'].includes(mode) && (
              <div>
                <label className="label">Week</label>
                <input className="input" type="text" placeholder="2024-W42" value={weekLabel}
                  onChange={e => setWeekLabel(e.target.value)} />
              </div>
            )}

            {/* Month label */}
            {mode === 'monthly' && (
              <div>
                <label className="label">Month</label>
                <input className="input" type="month" value={monthLabel}
                  onChange={e => setMonthLabel(e.target.value)} />
              </div>
            )}

            {/* Period for goals */}
            {mode === 'goals' && (
              <div>
                <label className="label">Period</label>
                <input className="input" type="text" placeholder="Q4 2024" value={period}
                  onChange={e => setPeriod(e.target.value)} />
              </div>
            )}

            {/* Question for freeform */}
            {mode === 'ask' && (
              <div>
                <label className="label">Your Question</label>
                <textarea className="input resize-none" rows={3}
                  placeholder="e.g. Which team made the most progress on the backend API?"
                  value={question} onChange={e => setQuestion(e.target.value)} />
              </div>
            )}

            <button
              onClick={handleQuery}
              disabled={loading || (mode === 'ask' && !question.trim())}
              className="btn-primary w-full justify-center py-2"
              style={{ background: currentMode?.color }}
            >
              {loading
                ? <><span className="spinner" />Analyzing…</>
                : <><Search size={13} />Run Query</>}
            </button>
          </div>
        </div>

        {/* Right: results */}
        <div className="lg:col-span-2">
          {!result && !loading && !error && (
            <div className="card h-full flex flex-col items-center justify-center p-12 text-center"
              style={{ minHeight: 300 }}>
              <currentMode.icon size={32} className="mb-4" style={{ color: currentMode.color, opacity: 0.5 }} />
              <p className="font-medium text-sm" style={{ color: 'var(--text-secondary)' }}>{currentMode.label}</p>
              <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>{currentMode.desc}</p>
            </div>
          )}

          {loading && (
            <div className="card h-full flex flex-col items-center justify-center p-12" style={{ minHeight: 300 }}>
              <div className="spinner mb-4" style={{ width: 28, height: 28 }} />
              <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>Analyzing reports with AI…</p>
              <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>This may take 15–30 seconds</p>
            </div>
          )}

          {error && (
            <div className="card p-5 border" style={{ borderColor: 'rgba(239,68,68,0.3)', background: 'rgba(239,68,68,0.05)' }}>
              <p className="text-sm font-medium" style={{ color: 'var(--danger)' }}>Query failed</p>
              <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>{error}</p>
            </div>
          )}

          {result && !loading && (
            <div className={`card p-6 ${loading ? '' : 'glow-border'}`}>
              <div className="flex items-center gap-2 mb-4 pb-4 border-b" style={{ borderColor: 'var(--border)' }}>
                <currentMode.icon size={15} style={{ color: currentMode.color }} />
                <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                  {currentMode.label}
                </span>
                <span className="badge badge-green ml-auto">Completed</span>
              </div>

              <div className="prose-answer">
                <ReactMarkdown>{result.answer}</ReactMarkdown>
              </div>

              <SourceList sources={result.sources} />
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
