import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../api.js'

const CRAFTS = [
  { v: '', l: 'All crafts' },
  { v: 'renovation', l: 'Home renovation' },
  { v: 'auto_repair', l: 'Auto repair' },
  { v: 'craftsmanship', l: 'Custom craftsmanship' },
  { v: 'other', l: 'Other' },
]

function VerifiedBadge({ status }) {
  if (status === 'verified')
    return <span className="badge bg-success status-pill">✓ Verified</span>
  if (status === 'pending')
    return <span className="badge bg-warning text-dark status-pill">Pending</span>
  return <span className="badge bg-secondary status-pill">Unverified</span>
}

export default function Directory() {
  const [items, setItems] = useState([])
  const [meta, setMeta] = useState({})
  const [craft, setCraft] = useState('')
  const [verified, setVerified] = useState(true) // clients browse verified artisans by default
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)

  const load = (page = 1) => {
    setLoading(true)
    const params = new URLSearchParams({ page })
    if (craft) params.set('craft_category', craft)
    if (verified) params.set('verified', 'true')
    if (search) params.set('search', search)
    api.get(`/artisans?${params.toString()}`).then((r) => {
      setItems(r.data.data)
      setMeta(r.data.meta)
    }).finally(() => setLoading(false))
  }

  useEffect(() => { load(1) }, []) // eslint-disable-line

  const onFilter = (e) => { e.preventDefault(); load(1) }

  return (
    <div className="container py-4">
      <h3 className="mb-3">Find a verified artisan</h3>
      <form className="row g-2 mb-3" onSubmit={onFilter}>
        <div className="col-md-3">
          <select className="form-select" value={craft} onChange={(e) => setCraft(e.target.value)}>
            {CRAFTS.map((c) => <option key={c.v} value={c.v}>{c.l}</option>)}
          </select>
        </div>
        <div className="col-md-4">
          <input className="form-control" placeholder="Search by name or bio…" value={search}
                 onChange={(e) => setSearch(e.target.value)} />
        </div>
        <div className="col-md-3 d-flex align-items-center">
          <div className="form-check">
            <input className="form-check-input" type="checkbox" id="verified" checked={verified}
                   onChange={(e) => setVerified(e.target.checked)} />
            <label className="form-check-label" htmlFor="verified">Verified only</label>
          </div>
        </div>
        <div className="col-md-2">
          <button className="btn btn-vc w-100">Search</button>
        </div>
      </form>

      {loading && <p className="text-muted">Loading…</p>}
      {!loading && items.length === 0 && <p className="text-muted">No artisans match your filters.</p>}

      <div className="row g-3">
        {items.map((a) => (
          <div className="col-md-6 col-lg-4" key={a.id}>
            <div className="card h-100 p-3">
              <div className="d-flex justify-content-between align-items-start">
                <h5 className="card-title mb-0">{a.business_name}</h5>
                <VerifiedBadge status={a.verification_status} />
              </div>
              <p className="text-muted small text-capitalize mb-1">
                <span className="badge bg-light border me-1">{a.role || 'artisan'}</span>
                {a.craft_category?.replace('_', ' ')} · {a.city || '—'}
              </p>
              <p className="small flex-grow-1">{a.bio || 'No bio yet.'}</p>
              <div className="d-flex justify-content-between align-items-center">
                <span className="small text-warning">★ {a.average_rating || '0.0'}</span>
                <Link className="btn btn-sm btn-outline-secondary" to={`/artisan/${a.user_id}`}>View profile</Link>
              </div>
            </div>
          </div>
        ))}
      </div>

      {meta.pages > 1 && (
        <nav className="mt-3">
          <button className="btn btn-sm btn-light me-2" disabled={meta.page <= 1} onClick={() => load(meta.page - 1)}>Prev</button>
          <span className="small text-muted">Page {meta.page} of {meta.pages}</span>
          <button className="btn btn-sm btn-light ms-2" disabled={meta.page >= meta.pages} onClick={() => load(meta.page + 1)}>Next</button>
        </nav>
      )}
    </div>
  )
}
