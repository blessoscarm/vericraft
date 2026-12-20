import { useEffect, useState, useRef } from 'react'
import { useParams } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'
import api from '../api.js'
import StatusPill from '../components/StatusPill.jsx'
import MilestoneCard from '../components/MilestoneCard.jsx'
import { money, CONTRACT_STATUS, VARIATION_STATUS } from '../lib/format.js'

export default function ContractDetail() {
  const { id } = useParams()
  const { user } = useAuth()
  const [c, setC] = useState(null)
  const [msg, setMsg] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  // proof submission state
  const [proofFor, setProofFor] = useState(null)
  const [proofNote, setProofNote] = useState('')
  const [proofUrl, setProofUrl] = useState('')
  const proofFile = useRef(null)

  // variation state
  const [showVar, setShowVar] = useState(false)
  const [varForm, setVarForm] = useState({ reason: '', additional_labor: '', additional_materials: '', supplier_invoice_url: '', milestone_id: '' })

  const load = () => api.get(`/contracts/${id}`).then((r) => setC(r.data.data)).catch(() => setErr('Contract not found.'))
  useEffect(() => { load() }, [id])

  const isClient = user?.role === 'client' && c?.client.id === user.id
  const isArtisan = user?.role === 'artisan' && c?.artisan.id === user.id

  const note = (m) => { setMsg(m); setTimeout(() => setMsg(''), 3500) }
  const fail = (e) => setErr(e.response?.data?.message || 'Action failed.')

  const accept = async () => {
    setBusy(true)
    try { await api.patch(`/contracts/${id}/accept`); note('Contract accepted.'); load() }
    catch (e) { fail(e) } finally { setBusy(false) }
  }

  const fund = async () => {
    const remaining = Number(c.total_cost) - Number(c.funded_amount)
    if (remaining <= 0) return note('Escrow already fully funded.')
    setBusy(true)
    try {
      await api.post(`/escrow/${id}/fund`, { amount: remaining })
      note(`Funded ${money(remaining)} into escrow.`)
      load()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const uploadProof = async (e) => {
    const file = e.target.files[0]; if (!file) return
    const fd = new FormData(); fd.append('file', file)
    try {
      const { data } = await api.post('/upload/media', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      setProofUrl(data.data.url); note('Proof file attached.')
    } catch (e) { fail(e) }
  }

  const submitProof = async () => {
    if (!proofUrl) return setErr('Attach a photo/video proof first.')
    setBusy(true)
    try {
      await api.post(`/contracts/${id}/milestones/${proofFor}/proof`, { proof_url: proofUrl, note: proofNote })
      setProofFor(null); setProofUrl(''); setProofNote(''); note('Proof submitted for client approval.')
      load()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const review = async (mid, action, noteText) => {
    setBusy(true)
    try {
      await api.post(`/contracts/${id}/milestones/${mid}/${action}`, { note: noteText })
      note(action === 'approve' ? 'Milestone approved — funds released.' : 'Milestone rejected.')
      load()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const submitVariation = async (e) => {
    e.preventDefault(); setBusy(true)
    try {
      await api.post('/variations', {
        contract_id: Number(id),
        milestone_id: varForm.milestone_id ? Number(varForm.milestone_id) : null,
        reason: varForm.reason,
        additional_labor: Number(varForm.additional_labor || 0),
        additional_materials: Number(varForm.additional_materials || 0),
        supplier_invoice_url: varForm.supplier_invoice_url || undefined,
      })
      setShowVar(false); setVarForm({ reason: '', additional_labor: '', additional_materials: '', supplier_invoice_url: '', milestone_id: '' })
      note('Variation sent to client.')
      load()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  const resolveVariation = async (vid, resolution) => {
    setBusy(true)
    try {
      await api.post(`/variations/${vid}/resolve`, { resolution })
      note(resolution === 'topup' ? 'Top-up approved — please fund the extra amount.' : 'Client will supply the materials.')
      load()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  if (!c) return <div className="container p-5 text-center">{err || 'Loading…'}</div>

  const remaining = Math.max(0, Number(c.total_cost) - Number(c.funded_amount))

  return (
    <div className="container py-4" style={{ maxWidth: 920 }}>
      <div className="card p-4 mb-3">
        <div className="d-flex justify-content-between flex-wrap">
          <div>
            <h3 className="mb-0">{c.title}</h3>
            <div className="text-muted small">Ref {c.reference} · Client #{c.client.id} → Artisan #{c.artisan.id}</div>
          </div>
          <StatusPill status={c.status} />
        </div>
        <p className="mt-2 mb-2">{c.description}</p>
        {c.before_image_url && (
          <div className="mb-2">
            <span className="small text-muted">State before work:</span><br />
            <img src={c.before_image_url} alt="before" style={{ height: 120, borderRadius: 8 }} />
          </div>
        )}
        <div className="row text-center g-2 mt-1">
          <div className="col"><div className="border rounded p-2"><div className="small text-muted">Total</div><strong>{money(c.total_cost)}</strong></div></div>
          <div className="col"><div className="border rounded p-2"><div className="small text-muted">Funded</div><strong>{money(c.funded_amount)}</strong></div></div>
          <div className="col"><div className="border rounded p-2"><div className="small text-muted">Released</div><strong>{money(c.released_amount)}</strong></div></div>
          <div className="col"><div className="border rounded p-2"><div className="small text-muted">In escrow</div><strong className="text-success">{money(c.escrow_balance)}</strong></div></div>
        </div>

        {isArtisan && c.status === 'awaiting_artisan' && (
          <button className="btn btn-vc mt-3" disabled={busy} onClick={accept}>Accept this contract</button>
        )}
        {isClient && (c.status === 'awaiting_funding' || c.status === 'active') && remaining > 0 && (
          <button className="btn btn-vc mt-3" disabled={busy} onClick={fund}>Fund escrow ({money(remaining)})</button>
        )}
        {c.status === 'completed' && <div className="alert alert-success mt-3 mb-0">🎉 Project completed and all milestones paid.</div>}
      </div>

      {msg && <div className="alert alert-success py-2">{msg}</div>}
      {err && <div className="alert alert-danger py-2">{err}</div>}

      <h5 className="mt-3">Milestones</h5>
      {c.milestones.map((m) => (
        <MilestoneCard
          key={m.id}
          m={m}
          isArtisan={isArtisan && c.status === 'active'}
          isClient={isClient && c.status === 'active'}
          busy={busy}
          proofFor={proofFor}
          proofUrl={proofUrl}
          proofNote={proofNote}
          onStartProof={(mid) => { setProofFor(mid); setProofUrl(''); setProofNote('') }}
          onUploadProof={uploadProof}
          onChangeNote={setProofNote}
          onSubmitProof={submitProof}
          onCancelProof={() => setProofFor(null)}
          onReview={review}
        />
      ))}

      {/* Variation orders */}
      <div className="d-flex justify-content-between align-items-center mt-4">
        <h5 className="mb-0">Variation orders</h5>
        {isArtisan && c.status === 'active' && (
          <button className="btn btn-outline-secondary btn-sm" onClick={() => setShowVar(!showVar)}>
            {showVar ? 'Close' : '+ Raise variation'}
          </button>
        )}
      </div>

      {showVar && (
        <form onSubmit={submitVariation} className="card p-3 my-2 row g-2">
          <div className="col-12"><textarea className="form-control" required placeholder="Reason (e.g. cement price rose 25%)" value={varForm.reason} onChange={(e) => setVarForm({ ...varForm, reason: e.target.value })} /></div>
          <div className="col-md-4"><input className="form-control" type="number" min="0" placeholder="Extra labour ₦" value={varForm.additional_labor} onChange={(e) => setVarForm({ ...varForm, additional_labor: e.target.value })} /></div>
          <div className="col-md-4"><input className="form-control" type="number" min="0" placeholder="Extra materials ₦" value={varForm.additional_materials} onChange={(e) => setVarForm({ ...varForm, additional_materials: e.target.value })} /></div>
          <div className="col-md-4"><input className="form-control" placeholder="Supplier invoice URL" value={varForm.supplier_invoice_url} onChange={(e) => setVarForm({ ...varForm, supplier_invoice_url: e.target.value })} /></div>
          <div className="col-12"><button className="btn btn-vc btn-sm" disabled={busy}>Send to client</button></div>
        </form>
      )}

      {c.variations.length === 0 && <p className="text-muted small mt-2">No variation orders yet.</p>}
      {c.variations.map((v) => (
        <div key={v.id} className="card p-3 mb-2">
          <div className="d-flex justify-content-between">
            <strong className="small">{v.reason}</strong>
            <span className="badge bg-light border status-pill text-dark">{VARIATION_STATUS[v.status] || v.status}</span>
          </div>
          <div className="small text-muted">+{money(v.additional_labor)} labour · +{money(v.additional_materials)} materials</div>
          {v.supplier_invoice_url && <a className="small" href={v.supplier_invoice_url} target="_blank" rel="noreferrer">Supplier invoice ↗</a>}
          {v.status === 'pending' && isClient && (
            <div className="mt-2 d-flex gap-2">
              <button className="btn btn-sm btn-vc" disabled={busy} onClick={() => resolveVariation(v.id, 'topup')}>Approve top-up</button>
              <button className="btn btn-sm btn-outline-secondary" disabled={busy} onClick={() => resolveVariation(v.id, 'supply')}>I'll supply materials</button>
            </div>
          )}
          {v.resolution && <div className="small fst-italic mt-1">Resolution: {v.resolution}{v.resolution_note ? ` — ${v.resolution_note}` : ''}</div>}
        </div>
      ))}

      <h5 className="mt-4">Escrow history</h5>
      {c.escrow.length === 0 && <p className="text-muted small">No transactions yet.</p>}
      <table className="table table-sm">
        <thead><tr><th>Type</th><th>Amount</th><th>Status</th><th>Ref</th></tr></thead>
        <tbody>
          {c.escrow.map((t) => (
            <tr key={t.id}>
              <td>{t.type}</td><td>{money(t.amount)}</td>
              <td><span className="badge bg-light border">{t.status}</span></td>
              <td className="small text-muted">{t.reference}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
