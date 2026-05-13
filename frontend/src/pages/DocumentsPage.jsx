import { useState, useEffect } from 'react'
import { listDocuments } from '../api/client'
import { FileText, RefreshCw } from 'lucide-react'

export default function DocumentsPage() {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('')

  const load = async () => {
    setLoading(true)
    try { const r = await listDocuments(); setDocs(r.data) } catch {}
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const filtered = docs.filter(d =>
    d.filename.toLowerCase().includes(filter.toLowerCase()) ||
    d.week_label?.toLowerCase().includes(filter.toLowerCase())
  )

  const extColor = (name) => {
    const ext = name?.split('.').pop()?.toLowerCase()
    return { pdf: '#ef4444', docx: '#3b82f6', xlsx: '#10b981', txt: '#94a3b8', md: '#8b5cf6' }[ext] || '#94a3b8'
  }

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="page-title mb-1">Documents</h1>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>All uploaded and indexed reports</p>
        </div>
        <button onClick={load} className="btn-ghost"><RefreshCw size={13} />Refresh</button>
      </div>

      <input className="input mb-4" placeholder="Search by filename or week…" value={filter}
        onChange={e => setFilter(e.target.value)} />

      {loading ? (
        <div className="flex justify-center py-16"><span className="spinner" style={{ width: 28, height: 28 }} /></div>
      ) : filtered.length === 0 ? (
        <div className="card flex flex-col items-center py-16 text-center">
          <FileText size={32} className="mb-3" style={{ color: 'var(--text-muted)' }} />
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>No documents found</p>
        </div>
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                {['File', 'Week', 'Month', 'Status', 'Chunks', 'Uploaded'].map(h => (
                  <th key={h} className="px-4 py-3 text-left" style={{ color: 'var(--text-muted)', fontSize: 11, fontWeight: 600, letterSpacing: '0.05em', textTransform: 'uppercase' }}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((doc, i) => (
                <tr key={doc.id} style={{ borderBottom: i < filtered.length - 1 ? '1px solid var(--border)' : 'none' }}
                  className="transition-colors" onMouseEnter={e => e.currentTarget.style.background = 'var(--bg-hover)'}
                  onMouseLeave={e => e.currentTarget.style.background = 'transparent'}>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <div className="w-5 h-5 rounded flex items-center justify-center text-white text-xs font-bold flex-shrink-0"
                        style={{ background: extColor(doc.filename), fontSize: 8 }}>
                        {doc.filename.split('.').pop()?.toUpperCase()}
                      </div>
                      <span className="truncate max-w-xs" style={{ color: 'var(--text-primary)' }}>{doc.filename}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>{doc.week_label || '—'}</td>
                  <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>{doc.month_label || '—'}</td>
                  <td className="px-4 py-3">
                    <span className={`badge ${doc.status === 'ready' ? 'badge-green' : doc.status === 'processing' ? 'badge-yellow' : 'badge-red'}`}>
                      {doc.status}
                    </span>
                  </td>
                  <td className="px-4 py-3" style={{ color: 'var(--text-muted)' }}>{doc.chunk_count}</td>
                  <td className="px-4 py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                    {new Date(doc.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
