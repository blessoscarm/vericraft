import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'
import api from '../api.js'

export default function ArtisanPublic() {
  const { id } = useParams()
  const { user } = useAuth()
  const navigate = useNavigate()
  const [a, setA] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.get(`/artisans/${id}`).then((r) => setA(r.data.data)).catch(() => setError('Artisan not found.'))
  }, [id])

  if (error) return <div className="container p-5 text-center text-muted">{error}</div>
  if (!a) return <div className="container p-5 text-center">Loading…</div>

  const isVerified = a.verification_status === 'verified'

  return (
    <div className="container py-4" style={{ maxWidth: 800 }}>
      <div className="card p-4 mb-3">
        <div className="d-flex justify-content-between align-items-start">
          <div>
            <h3 className="mb-0">{a.business_name}</h3>
            <p className="text-muted text-capitalize mb-1">
            <span className="badge bg-light border me-1">{a.role || 'artisan'}</span>
            {a.craft_category?.replace('_', ' ')} · {a.city}, {a.state}
          </p>
          </div>
          <span className={`badge ${isVerified ? 'bg-success' : 'bg-secondary'} status-pill`}>
            {isVerified ? '✓ Verified' : 'Unverified'}
          </span>
        </div>
        <p>{a.bio || 'No bio provided.'}</p>
        <div className="d-flex flex-wrap gap-3 small text-muted">
          <span>★ {a.average_rating || '0.0'} ({a.rating_count})</span>
          <span className={a.nin_verified ? 'text-success' : 'text-danger'}>NIN {a.nin_verified ? '✓' : '✗'}</span>
          <span className={a.bvn_verified ? 'text-success' : 'text-danger'}>BVN {a.bvn_verified ? '✓' : '✗'}</span>
          <span className={a.address_verified ? 'text-success' : 'text-danger'}>Address {a.address_verified ? '✓' : '✗'}</span>
        </div>
        {user?.role === 'client' && (
          <button className="btn btn-vc mt-3" onClick={() => navigate(`/client?artisan=${a.user_id}`)}>
            Hire this artisan
          </button>
        )}
        {!user && (
          <button className="btn btn-vc mt-3" onClick={() => navigate('/register')}>
            Sign up to hire
          </button>
        )}
      </div>

      <h5 className="mb-2">Portfolio</h5>
      {!a.portfolio?.length && <p className="text-muted small">No portfolio items yet.</p>}
      <div className="row g-2">
        {a.portfolio?.map((p) => (
          <div className="col-6 col-md-4" key={p.id}>
            <div className="card p-2">
              {p.image_url && <img src={p.image_url} alt={p.title} className="img-fluid rounded mb-2" style={{ height: 120, objectFit: 'cover', width: '100%' }} />}
              <div className="fw-semibold small">{p.title}</div>
              <div className="text-muted small">{p.description}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
