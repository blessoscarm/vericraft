import { Routes, Route, Navigate, Link } from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
import Navbar from './components/Navbar.jsx'
import Auth from './pages/Auth.jsx'
import Directory from './pages/Directory.jsx'
import ArtisanPublic from './pages/ArtisanPublic.jsx'
import ClientPortal from './pages/ClientPortal.jsx'
import ArtisanPortal from './pages/ArtisanPortal.jsx'
import ContractDetail from './pages/ContractDetail.jsx'
import AdminPortal from './pages/AdminPortal.jsx'

function Protected({ children, roles }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="text-center p-5">Loading…</div>
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />
  return children
}

function Home() {
  const features = [
    { t: 'Verified onboarding', d: 'Artisans prove identity via NIN/BVN, address and a portfolio of past work before they can be hired.' },
    { t: 'Split digital contracts', d: 'Transparent quotes separate locked labour fees from itemised materials, broken into clear milestones.' },
    { t: 'Milestone escrow', d: 'Funds sit safely in escrow. The artisan knows the money is there; the client is protected from non-delivery.' },
    { t: 'Proof-of-work release', d: 'Timestamped, geotagged photo/video proof at every milestone. Approve and funds release automatically.' },
    { t: 'Fair variation orders', d: 'Rising material prices? Raise an in-app variation with an invoice — top up or supply materials, no stalls.' },
    { t: 'CBN-regulated rails', d: 'Escrow funding via Paystack / Flutterwave on regulated Nigerian payment infrastructure.' },
  ]
  return (
    <div className="container py-4">
      <div className="hero p-5 mb-4">
        <div className="row align-items-center">
          <div className="col-lg-7">
            <h1 className="display-5 fw-bold">Trust, built into every project.</h1>
            <p className="lead">VeriCraft is the milestone escrow and contractor-verification platform for home renovations, auto repairs and custom craftsmanship in Nigeria.</p>
            <div className="mt-3">
              <Link className="btn btn-light btn-lg me-2" to="/register">Create an account</Link>
              <Link className="btn btn-outline-light btn-lg" to="/directory">Browse artisans</Link>
            </div>
          </div>
          <div className="col-lg-5 text-center">
            <div className="p-4 bg-white bg-opacity-10 rounded-4">
              <div style={{ fontSize: '3rem' }}>🛡️💼🔨</div>
            </div>
          </div>
        </div>
      </div>
      <div className="row g-3">
        {features.map((f) => (
          <div className="col-md-6 col-lg-4" key={f.t}>
            <div className="card h-100 p-3">
              <div className="card-body">
                <h5 className="card-title">{f.t}</h5>
                <p className="card-text text-muted small">{f.d}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export default function App() {
  return (
    <>
      <Navbar />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/login" element={<Auth mode="login" />} />
        <Route path="/register" element={<Auth mode="register" />} />
        <Route path="/directory" element={<Directory />} />
        <Route path="/artisan/:id" element={<ArtisanPublic />} />
        <Route path="/client" element={<Protected roles={['client']}><ClientPortal /></Protected>} />
        <Route path="/artisan" element={<Protected roles={['artisan']}><ArtisanPortal /></Protected>} />
        <Route path="/contract/:id" element={<Protected><ContractDetail /></Protected>} />
        <Route path="/admin" element={<Protected roles={['admin']}><AdminPortal /></Protected>} />
        <Route path="*" element={<div className="container text-center p-5">Page not found.</div>} />
      </Routes>
    </>
  )
}
