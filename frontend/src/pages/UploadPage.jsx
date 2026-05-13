import { useState, useEffect, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { uploadDocument, listTeams } from '../api/client'
import { useAuth } from '../hooks/useAuth'
import { Upload, FileText, X, CheckCircle, AlertCircle, File } from 'lucide-react'
import { format, getISOWeek } from 'date-fns'

const FILE_ACCEPT = {
  'application/pdf': ['.pdf'],
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
  'text/plain': ['.txt'],
  'text/markdown': ['.md'],
}

export default function UploadPage() {
  const { user } = useAuth()
  const [teams, setTeams] = useState([])
  const [selectedTeam, setSelectedTeam] = useState(user?.team_id || '')
  const [weekLabel, setWeekLabel] = useState(() => {
    const now = new Date()
    return `${now.getFullYear()}-W${String(getISOWeek(now)).padStart(2, '0')}`
  })
  const [monthLabel, setMonthLabel] = useState(() => format(new Date(), 'yyyy-MM'))
  const [files, setFiles] = useState([])
  const [uploading, setUploading] = useState(false)
  const [results, setResults] = useState([])

  useEffect(() => {
    listTeams().then(r => setTeams(r.data)).catch(() => {})
  }, [])

  const onDrop = useCallback((accepted) => {
    setFiles(prev => [
      ...prev,
      ...accepted.map(f => ({ file: f, id: Math.random().toString(36).slice(2), status: 'pending' }))
    ])
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: FILE_ACCEPT,
    multiple: true,
  })

  const removeFile = (id) => setFiles(prev => prev.filter(f => f.id !== id))

  const handleUpload = async () => {
    if (!files.length || !selectedTeam) return
    setUploading(true)
    const newResults = []

    for (const { file, id } of files) {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('team_id', selectedTeam)
      formData.append('week_label', weekLabel)
      formData.append('month_label', monthLabel)

      try {
        const res = await uploadDocument(formData)
        newResults.push({ id, filename: file.name, status: 'success', docId: res.data.document_id })
      } catch (err) {
        newResults.push({ id, filename: file.name, status: 'error', error: err.response?.data?.detail || 'Upload failed' })
      }
    }

    setResults(newResults)
    setFiles([])
    setUploading(false)
  }

  const extIcon = (name) => {
    const ext = name.split('.').pop()?.toLowerCase()
    return ext
  }

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <h1 className="page-title mb-1">Upload Reports</h1>
      <p className="text-sm mb-6" style={{ color: 'var(--text-secondary)' }}>
        Upload weekly team reports for indexing and AI-powered analysis
      </p>

      {/* Config row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-5">
        {user?.role === 'admin' && (
          <div>
            <label className="label">Team</label>
            <select className="input" value={selectedTeam} onChange={e => setSelectedTeam(e.target.value)}>
              <option value="">Select team…</option>
              {teams.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
        )}
        <div>
          <label className="label">Week</label>
          <input className="input" type="text" placeholder="2024-W42" value={weekLabel}
            onChange={e => setWeekLabel(e.target.value)} />
        </div>
        <div>
          <label className="label">Month</label>
          <input className="input" type="month" value={monthLabel}
            onChange={e => setMonthLabel(e.target.value)} />
        </div>
      </div>

      {/* Dropzone */}
      <div
        {...getRootProps()}
        className="rounded-xl border-2 border-dashed p-8 text-center cursor-pointer transition-all duration-200 mb-4"
        style={{
          borderColor: isDragActive ? 'var(--accent)' : 'var(--border)',
          background: isDragActive ? 'var(--accent-glow)' : 'var(--bg-secondary)',
        }}
      >
        <input {...getInputProps()} />
        <Upload size={28} className="mx-auto mb-3" style={{ color: isDragActive ? 'var(--accent)' : 'var(--text-muted)' }} />
        <p className="font-medium text-sm" style={{ color: isDragActive ? 'var(--accent)' : 'var(--text-primary)' }}>
          {isDragActive ? 'Drop files here' : 'Drag & drop files or click to browse'}
        </p>
        <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
          Supports PDF, DOCX, XLSX, TXT, Markdown — up to 50MB
        </p>
      </div>

      {/* File list */}
      {files.length > 0 && (
        <div className="space-y-2 mb-4">
          {files.map(({ file, id }) => (
            <div key={id} className="flex items-center gap-3 px-3 py-2.5 rounded-lg"
              style={{ background: 'var(--bg-card)', border: '1px solid var(--border)' }}>
              <File size={14} style={{ color: 'var(--accent)' }} />
              <span className="flex-1 text-sm truncate" style={{ color: 'var(--text-primary)' }}>{file.name}</span>
              <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                {(file.size / 1024).toFixed(0)} KB
              </span>
              <button onClick={() => removeFile(id)} style={{ color: 'var(--text-muted)' }}>
                <X size={14} />
              </button>
            </div>
          ))}
        </div>
      )}

      <button
        onClick={handleUpload}
        disabled={uploading || !files.length || !selectedTeam}
        className="btn-primary w-full justify-center py-2.5"
      >
        {uploading ? <><span className="spinner" />Uploading & indexing…</> : `Upload ${files.length || ''} File${files.length !== 1 ? 's' : ''}`}
      </button>

      {/* Results */}
      {results.length > 0 && (
        <div className="mt-5 space-y-2">
          <p className="section-title">Upload Results</p>
          {results.map(r => (
            <div key={r.id} className="flex items-center gap-3 px-3 py-2.5 rounded-lg"
              style={{ background: r.status === 'success' ? 'rgba(16,185,129,0.08)' : 'rgba(239,68,68,0.08)', border: `1px solid ${r.status === 'success' ? 'rgba(16,185,129,0.2)' : 'rgba(239,68,68,0.2)'}` }}>
              {r.status === 'success'
                ? <CheckCircle size={14} style={{ color: 'var(--success)' }} />
                : <AlertCircle size={14} style={{ color: 'var(--danger)' }} />}
              <span className="flex-1 text-sm" style={{ color: 'var(--text-primary)' }}>{r.filename}</span>
              <span className="text-xs" style={{ color: r.status === 'success' ? 'var(--success)' : 'var(--danger)' }}>
                {r.status === 'success' ? 'Processing…' : r.error}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
