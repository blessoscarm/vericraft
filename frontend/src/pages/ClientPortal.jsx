import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import api from '../api.js'

const STATUS_LABEL = {
  awaiting_artisan: 'Awaiting artisan', awaiting_funding: 'Awaiting funding',
  active: 'In progress', completed: 'Completed', cancelled: 'Cancelled', disputed: 'Disputed',
}

function money(n) { return '₦' + Number(n || 0).toLocaleString('en-NG', { maximumFractionDigits: 2 }) }

export default function ClientPortal() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [contracts, setContracts] = useState([])
  const [artisans, setArtisans] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    artisan_id: params.get('artisan') || '', title: '', description: '', before_image_url: '',
    milestones: [{ title: '', description: '', labor_amount: '', materials_amount: '' }],
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = () => api.get('/contracts').then((r) => setContracts(r.data.data))
  useEffect(() => { load() }, [])
  useEffect(() => {
    api.get('/artisans?verified=true&per_page=100').then((r) => setArtisans(r.data.data))
  }, [])

  const setM = (i, k, v) => {
    const ms = [...form.milestones]
    ms[i][k] = v
    setForm({ ...form, milestones: ms })
  }
  const addM = () => setForm({ ...form, milestones: [...form.milestones, { title: '', description: '', labor_amount: '', materials_amount: '' }] })
  const removeM = (i) => setForm({ ...form, milestones: form.milestones.filter((_, idx) => idx !== i) })

  const create = async (e) => {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      const payload = {
        artisan_id: Number(form.artisan_id),
        title: form.title,
        description: form.description || undefined,
        before_image_url: form.before_image_url || undefined,
        milestones: form.milestones.map((m) => ({
          title: m.title, description: m.description || undefined,
          labor_amount: Number(m.labor_amount), materials_amount: Number(m.materials_amount),
        })),
      }
      await api.post('/contracts', payload)
      setShowForm(false)
      setForm({ artisan_id: '', title: '', description: '', before_image_url: '', milestones: [{ title: '', description: '', labor_amount: '', materials_amount: '' }] })
      load()
    } catch (err) {
      setError(err.response?.data?.message || 'Could not create contract.')
    } finally { setBusy(false) }
  }

  return (
    <div className="container py-4">
      <div className="d-flex justify-content-between align-items-center mb-3">
        <h3 className="mb-0">My projects</h3>
        <button className="btn btn-vc" onClick={() => setShowForm(!showForm)}>
          {showForm ? 'Close' : '+ New project'}
        </button>
      </div>

      {showForm && (
        <div className="card p-4 mb-4">
          <h5>Create a milestone contract</h5>
          {error && <div className="alert alert-danger py-2">{error}</div>}
          <form onSubmit={create}>
            <div className="row g-3">
              <div className="col-md-6">
                <label className="form-label">Artisan</label>
                <select className="form-select" required value={form.artisan_id}
                        onChange={(e) => setForm({ ...form, artisan_id: e.target.value })}>
                  <option value="">Select a verified artisan…</option>
                  {artisans.map((a) => <option key={a.user_id} value={a.user_id}>{a.business_name} ({a.city})</option>)}
                </select>
              </div>
              <div className="col-md-6">
                <label className="form-label">Project title</label>
                <input className="form-control" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
              </div>
              <div className="col-12">
                <label className="form-label">Description</label>
                <textarea className="form-control" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </div>
              <div className="col-12">
                <label className="form-label">"Before" photo URL (state before work begins)</label>
                <input className="form-control" placeholder="https://…" value={form.before_image_url} onChange={(e) => setForm({ ...form, before_image_url: e.target.value })} />
              </div>
            </div>

            <h6 className="mt-4">Milestones</h6>
            {form.milestones.map((m, i) => (
              <div className="row g-2 mb-2 align-items-end" key={i}>
                <div className="col-md-4">
                  <label className="form-label small">Title</label>
                  <input className="form-control" required value={m.title} onChange={(e) => setM(i, 'title', e.target.value)} />
                </div>
                <div className="col-md-3">
                  <label className="form-label small">Labour (₦)</label>
                  <input type="number" min="0" className="form-control" required value={m.labor_amount} onChange={(e) => setM(i, 'labor_amount', e.target.value)} />
                </div>
                <div className="col-md-3">
                  <label className="form-label small">Materials (₦)</label>
                  <input type="number" min="0" className="form-control" required value={m.materials_amount} onChange={(e) => setM(i, 'materials_amount', e.target.value)} />
                </div>
                <div className="col-md-2">
                  <button type="button" className="btn btn-outline-danger w-100" disabled={form.milestones.length === 1} onClick={() => removeM(i)}>Remove</button>
                </div>
              </div>
            ))}
            <button type="button" className="btn btn-outline-secondary btn-sm mb-3" onClick={addM}>+ Add milestone</button>

            <div><button className="btn btn-vc" disabled={busy}>{busy ? 'Creating…' : 'Create contract'}</button></div>
          </form>
        </div>
      )}

      {contracts.length === 0 && <p className="text-muted">You have no projects yet.</p>}
      <div className="row g-3">
        {contracts.map((c) => (
          <div className="col-md-6" key={c.id}>
            <div className="card p-3" style={{ cursor: 'pointer' }} onClick={() => navigate(`/contract/${c.id}`)}>
              <div className="d-flex justify-content-between">
                <h5 className="mb-1">{c.title}</h5>
                <span className="badge bg-light border status-pill text-dark">{STATUS_LABEL[c.status]}</span>
              </div>
              <p className="text-muted small mb-1">Ref {c.reference} · Artisan #{c.artisan.id}</p>
              <p className="mb-1"><strong>Total:</strong> {money(c.total_cost)} <span className="text-muted">({c.milestones.length} milestones)</span></p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
