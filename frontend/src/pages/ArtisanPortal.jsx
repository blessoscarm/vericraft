import { useEffect, useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'
import api from '../api.js'

const STATUS_LABEL = {
  awaiting_artisan: 'Awaiting your acceptance', awaiting_funding: 'Awaiting client funding',
  active: 'In progress', completed: 'Completed', cancelled: 'Cancelled', disputed: 'Disputed',
}
function money(n) { return '₦' + Number(n || 0).toLocaleString('en-NG', { maximumFractionDigits: 2 }) }

export default function ArtisanPortal() {
  const { profile, reload } = useAuth()
  const navigate = useNavigate()
  const [verif, setVerif] = useState(null)
  const [contracts, setContracts] = useState([])
  const [form, setForm] = useState({ nin: '', bvn: '', address: '', city: '', state: '', business_name: '', craft_category: 'renovation', bio: '' })
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  const [portfolio, setPortfolio] = useState([])
  const [pf, setPf] = useState({ title: '', description: '', image_url: '' })
  const fileRef = useRef(null)

  const load = () => {
    api.get('/verification/me').then((r) => setVerif(r.data.data)).catch(() => {})
    api.get('/contracts').then((r) => setContracts(r.data.data))
    api.get('/artisans/me').then((r) => setPortfolio(r.data.data.portfolio || [])).catch(() => {})
  }
  useEffect(() => { load() }, []) // eslint-disable-line

  const submitVerif = async (e) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      await api.post('/verification/submit', form)
      setMsg('Identity verified. You can now be hired.')
      reload(); load()
    } catch (e2) {
      setErr(e2.response?.data?.message || 'Verification failed.')
    } finally { setBusy(false) }
  }

  const onUpload = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    try {
      const { data } = await api.post('/upload/media', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      setPf({ ...pf, image_url: data.data.url })
    } catch (e2) { setErr('Upload failed.') }
  }

  const addPortfolio = async (e) => {
    e.preventDefault()
    if (!pf.title || !pf.image_url) { setErr('Title and image are required.'); return }
    await api.post('/artisans/me/portfolio', pf)
    setPf({ title: '', description: '', image_url: '' })
    load()
  }

  const verified = verif?.verification_status === 'verified'

  return (
    <div className="container py-4">
      <h3 className="mb-3">My workshop</h3>

      <div className="card p-4 mb-4">
        <div className="d-flex justify-content-between">
          <h5 className="mb-0">Identity verification</h5>
          <span className={`badge ${verified ? 'bg-success' : 'bg-warning text-dark'} status-pill`}>
            {verif ? verif.verification_status : 'unknown'}
          </span>
        </div>
        {verified ? (
          <p className="text-muted small mt-2 mb-0">
            NIN {verif.nin_masked} · BVN {verif.bvn_masked} · Address {verif.address_verified ? '✓' : '✗'}.
            You are visible to clients and can accept contracts.
          </p>
        ) : (
          <form onSubmit={submitVerif} className="row g-2 mt-2">
            {err && <div className="alert alert-danger py-2">{err}</div>}
            <div className="col-md-6"><label className="form-label small">NIN (11 digits)</label>
              <input className="form-control" required value={form.nin} onChange={(e) => setForm({ ...form, nin: e.target.value })} /></div>
            <div className="col-md-6"><label className="form-label small">BVN (11 digits)</label>
              <input className="form-control" required value={form.bvn} onChange={(e) => setForm({ ...form, bvn: e.target.value })} /></div>
            <div className="col-md-6"><label className="form-label small">Address</label>
              <input className="form-control" required value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></div>
            <div className="col-md-3"><label className="form-label small">City</label>
              <input className="form-control" required value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} /></div>
            <div className="col-md-3"><label className="form-label small">State</label>
              <input className="form-control" required value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} /></div>
            <div className="col-md-6"><label className="form-label small">Business name</label>
              <input className="form-control" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} /></div>
            <div className="col-md-6"><label className="form-label small">Craft</label>
              <select className="form-select" value={form.craft_category} onChange={(e) => setForm({ ...form, craft_category: e.target.value })}>
                <option value="renovation">Home renovation</option>
                <option value="auto_repair">Auto repair</option>
                <option value="craftsmanship">Custom craftsmanship</option>
                <option value="other">Other</option>
              </select></div>
            <div className="col-12"><label className="form-label small">Bio</label>
              <textarea className="form-control" value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} /></div>
            <div className="col-12"><button className="btn btn-vc" disabled={busy}>{busy ? 'Verifying…' : 'Submit for verification'}</button></div>
          </form>
        )}
      </div>

      <div className="card p-4 mb-4">
        <h5>Portfolio</h5>
        <form onSubmit={addPortfolio} className="row g-2 mb-3">
          <div className="col-md-4"><input className="form-control" placeholder="Title" value={pf.title} onChange={(e) => setPf({ ...pf, title: e.target.value })} /></div>
          <div className="col-md-4"><input className="form-control" placeholder="Description" value={pf.description} onChange={(e) => setPf({ ...pf, description: e.target.value })} /></div>
          <div className="col-md-4 d-flex gap-2">
            <input type="file" ref={fileRef} className="form-control" onChange={onUpload} accept="image/*" />
          </div>
          {pf.image_url && <div className="col-12"><img src={pf.image_url} alt="preview" style={{ height: 80, borderRadius: 8 }} /></div>}
          <div className="col-12"><button className="btn btn-outline-secondary btn-sm" disabled={!pf.title || !pf.image_url}>Add item</button></div>
        </form>
        <div className="row g-2">
          {portfolio.map((p) => (
            <div className="col-6 col-md-3" key={p.id}>
              <div className="card p-2">
                {p.image_url && <img src={p.image_url} className="img-fluid rounded mb-1" style={{ height: 90, objectFit: 'cover', width: '100%' }} />}
                <div className="small fw-semibold">{p.title}</div>
              </div>
            </div>
          ))}
          {!portfolio.length && <div className="text-muted small">No portfolio items.</div>}
        </div>
      </div>

      <h5>Assigned projects</h5>
      {contracts.length === 0 && <p className="text-muted">No projects assigned yet.</p>}
      <div className="row g-3">
        {contracts.map((c) => (
          <div className="col-md-6" key={c.id}>
            <div className="card p-3" style={{ cursor: 'pointer' }} onClick={() => navigate(`/contract/${c.id}`)}>
              <div className="d-flex justify-content-between">
                <h6 className="mb-1">{c.title}</h6>
                <span className="badge bg-light border status-pill text-dark">{STATUS_LABEL[c.status]}</span>
              </div>
              <p className="text-muted small mb-1">Ref {c.reference} · Client #{c.client.id}</p>
              <p className="mb-0 small">Total {money(c.total_cost)} · {c.milestones.length} milestones</p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
