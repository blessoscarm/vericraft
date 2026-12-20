import { useEffect, useState } from 'react'
import api from '../api.js'

export default function AdminPortal() {
  const [stats, setStats] = useState(null)
  const [queue, setQueue] = useState([])
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [status, setStatus] = useState('pending')

  const load = () => {
    api.get('/admin/stats').then((r) => setStats(r.data.data))
    api.get(`/admin/artisans?status=${status}`).then((r) => setQueue(r.data.data))
  }
  useEffect(() => { load() }, []) // eslint-disable-line
  useEffect(() => { api.get(`/admin/artisans?status=${status}`).then((r) => setQueue(r.data.data)) }, [status])

  const decide = async (userId, decision, note) => {
    try {
      await api.patch(`/admin/artisans/${userId}/verify`, { status: decision, note })
      setMsg(`Artisan ${userId} ${decision}.`)
      load()
    } catch (e) { setErr(e.response?.data?.message || 'Failed.') }
  }

  return (
    <div className="container py-4">
      <h3 className="mb-3">Platform admin</h3>
      {msg && <div className="alert alert-success py-2">{msg}</div>}
      {err && <div className="alert alert-danger py-2">{err}</div>}

      {stats && (
        <div className="row g-2 mb-4">
          {[['Users', stats.users], ['Artisans', stats.artisans], ['Verified', stats.verified_artisans], ['Pending', stats.pending_verification], ['Contracts', stats.contracts]].map(([l, v]) => (
            <div className="col" key={l}><div className="card p-3 text-center"><div className="h4 mb-0">{v}</div><div className="small text-muted">{l}</div></div></div>
          ))}
        </div>
      )}

      <div className="d-flex justify-content-between align-items-center mb-2">
        <h5 className="mb-0">Verification queue</h5>
        <select className="form-select w-auto" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="pending">Pending</option>
          <option value="verified">Verified</option>
          <option value="rejected">Rejected</option>
          <option value="unverified">Unverified</option>
        </select>
      </div>

      {queue.length === 0 && <p className="text-muted">Nothing here.</p>}
      {queue.map((a) => (
        <div className="card p-3 mb-2" key={a.id}>
          <div className="d-flex justify-content-between">
            <strong>{a.business_name}</strong>
            <span className="badge bg-light border status-pill text-dark">{a.verification_status}</span>
          </div>
          <div className="small text-muted">NIN {a.nin_masked} · BVN {a.bvn_masked} · {a.city}, {a.state}</div>
          <div className="mt-2 d-flex gap-2">
            <button className="btn btn-sm btn-vc" onClick={() => decide(a.user_id, 'verified', 'Approved by admin')}>Verify</button>
            <button className="btn btn-sm btn-outline-danger" onClick={() => decide(a.user_id, 'rejected', 'Rejected by admin')}>Reject</button>
          </div>
        </div>
      ))}
    </div>
  )
}
