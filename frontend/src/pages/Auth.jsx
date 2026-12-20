import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'
import api from '../api.js'

export default function Auth({ mode }) {
  const { login, register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    email: '', phone: '', password: '', role: 'client',
    full_name: '', business_name: '', craft_category: 'renovation', admin_code: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const set = (k, v) => setForm({ ...form, [k]: v })

  const home = (role) => {
    if (role === 'client') navigate('/client')
    else if (role === 'artisan') navigate('/artisan')
    else if (role === 'admin') navigate('/admin')
    else navigate('/')
  }

  const submit = async (e) => {
    e.preventDefault()
    setError(''); setBusy(true)
    try {
      if (mode === 'login') {
        const u = await login(form.identifier || form.email, form.password)
        home(u.role)
      } else {
        const payload = {
          email: form.email, phone: form.phone, password: form.password, role: form.role,
        }
        if (form.role === 'client') payload.full_name = form.full_name
        if (form.role === 'artisan') {
          payload.business_name = form.business_name
          payload.craft_category = form.craft_category
        }
        if (form.role === 'admin') payload.admin_code = form.admin_code
        const u = await register(payload)
        home(u.role)
      }
    } catch (err) {
      // Surface the real reason: server message, a network/CORS failure, or a fallback.
      const serverMsg = err.response?.data?.message
      let msg = serverMsg
      if (!msg) {
        if (err.code === 'ERR_NETWORK' || err.message === 'Network Error') {
          msg = 'Cannot reach the server. Make sure the backend API is running (flask run).'
        } else {
          msg = 'Something went wrong. Please check your connection and try again.'
        }
      }
      setError(msg)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="container py-5" style={{ maxWidth: 520 }}>
      <div className="card p-4">
        <h3 className="mb-1">{mode === 'login' ? 'Welcome back' : 'Create your account'}</h3>
        <p className="text-muted small">
          {mode === 'login' ? 'Sign in to continue.' : 'Join VeriCraft as a customer, artisan or admin.'}
        </p>
        {error && <div className="alert alert-danger py-2">{error}</div>}
        <form onSubmit={submit}>
          {mode === 'register' && (
            <div className="mb-3">
              <label className="form-label">I am a…</label>
              <select className="form-select" value={form.role} onChange={(e) => set('role', e.target.value)}>
                <option value="client">Customer (hire artisans)</option>
                <option value="artisan">Artisan / Contractor</option>
                <option value="admin">Platform admin</option>
              </select>
            </div>
          )}
          {mode === 'login' ? (
            <div className="mb-3">
              <label className="form-label">Email or phone</label>
              <input className="form-control" value={form.identifier || ''} onChange={(e) => set('identifier', e.target.value)} required />
            </div>
          ) : (
            <>
              <div className="mb-3">
                <label className="form-label">Email</label>
                <input type="email" className="form-control" value={form.email} onChange={(e) => set('email', e.target.value)} required />
              </div>
              <div className="mb-3">
                <label className="form-label">Phone</label>
                <input className="form-control" placeholder="+234..." value={form.phone} onChange={(e) => set('phone', e.target.value)} required />
              </div>
            </>
          )}
          <div className="mb-3">
            <label className="form-label">Password</label>
            <input type="password" className="form-control" value={form.password} onChange={(e) => set('password', e.target.value)} required />
          </div>

          {mode === 'register' && form.role === 'client' && (
            <div className="mb-3">
              <label className="form-label">Full name</label>
              <input className="form-control" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} />
            </div>
          )}
          {mode === 'register' && form.role === 'artisan' && (
            <>
              <div className="mb-3">
                <label className="form-label">Business name</label>
                <input className="form-control" value={form.business_name} onChange={(e) => set('business_name', e.target.value)} />
              </div>
              <div className="mb-3">
                <label className="form-label">Craft category</label>
                <select className="form-select" value={form.craft_category} onChange={(e) => set('craft_category', e.target.value)}>
                  <option value="renovation">Home renovation</option>
                  <option value="auto_repair">Auto repair</option>
                  <option value="craftsmanship">Custom craftsmanship</option>
                  <option value="other">Other</option>
                </select>
              </div>
            </>
          )}
          {mode === 'register' && form.role === 'admin' && (
            <div className="mb-3">
              <label className="form-label">Admin registration code</label>
              <input className="form-control" value={form.admin_code} onChange={(e) => set('admin_code', e.target.value)} required />
            </div>
          )}

          <button className="btn btn-vc w-100" disabled={busy}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
          </button>
        </form>
        <div className="mt-3 small text-center">
          {mode === 'login'
            ? <>New here? <Link to="/register">Create an account</Link></>
            : <>Already registered? <Link to="/login">Sign in</Link></>}
        </div>
      </div>
    </div>
  )
}
