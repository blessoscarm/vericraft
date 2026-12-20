import React from 'react'
import StatusPill from './StatusPill.jsx'
import { money, isVideo } from '../lib/format.js'

// One milestone row: status, proof media, and the artisan/client action buttons.
export default function MilestoneCard({
  m, isArtisan, isClient, busy,
  proofFor, proofUrl, proofNote,
  onStartProof, onUploadProof, onChangeNote, onSubmitProof, onCancelProof, onReview,
}) {
  return (
    <div className={`card p-3 mb-2 milestone-step ${m.status}`}>
      <div className="d-flex justify-content-between">
        <strong>{m.position}. {m.title}</strong>
        <StatusPill status={m.status} />
      </div>
      <div className="text-muted small">{m.description}</div>
      <div className="small">Labour {money(m.labor_amount)} · Materials {money(m.materials_amount)}</div>

      {m.proof_url && (
        <div className="mt-2">
          <span className="small text-muted">Proof:</span><br />
          {isVideo(m.proof_url)
            ? <video src={m.proof_url} controls style={{ height: 140, borderRadius: 8 }} />
            : <img src={m.proof_url} alt="proof" style={{ height: 140, borderRadius: 8 }} />}
          {m.proof_lat && <div className="small text-muted">📍 {m.proof_lat}, {m.proof_lng}</div>}
        </div>
      )}
      {m.client_note && <div className="small fst-italic mt-1">Client: {m.client_note}</div>}

      {/* Artisan: submit / resubmit proof */}
      {isArtisan && m.status !== 'approved' && (
        <div className="mt-2">
          {proofFor === m.id ? (
            <div className="border rounded p-2">
              <input type="file" className="form-control mb-2" onChange={onUploadProof} accept="image/*,video/*" />
              {proofUrl && <div className="small text-success">✓ file attached</div>}
              <textarea className="form-control mb-2" placeholder="Note (optional)" value={proofNote}
                onChange={(e) => onChangeNote(e.target.value)} />
              <button className="btn btn-sm btn-vc me-2" disabled={busy} onClick={onSubmitProof}>Submit proof</button>
              <button className="btn btn-sm btn-light" onClick={onCancelProof}>Cancel</button>
            </div>
          ) : (
            <button className="btn btn-sm btn-outline-secondary"
              onClick={() => onStartProof(m.id)}>
              {m.status === 'rejected' ? 'Resubmit proof' : 'Submit proof of work'}
            </button>
          )}
        </div>
      )}

      {/* Client: approve / reject */}
      {isClient && m.status === 'submitted' && (
        <div className="mt-2 d-flex gap-2">
          <button className="btn btn-sm btn-vc" disabled={busy} onClick={() => onReview(m.id, 'approve', '')}>
            Approve &amp; release
          </button>
          <button className="btn btn-sm btn-outline-danger" disabled={busy}
            onClick={() => { const n = prompt('Reason for rejection?'); if (n !== null) onReview(m.id, 'reject', n) }}>
            Reject
          </button>
        </div>
      )}
    </div>
  )
}
