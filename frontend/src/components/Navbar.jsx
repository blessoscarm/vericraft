import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'

export default function Navbar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const doLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <nav className="navbar navbar-expand-lg navbar-light bg-white shadow-sm sticky-top">
      <div className="container">
        <Link className="navbar-brand d-flex align-items-center" to="/">
          <span className="vc-brand-badge">VC</span> VeriCraft
        </Link>
        <button className="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#nav">
          <span className="navbar-toggler-icon" />
        </button>
        <div className="collapse navbar-collapse" id="nav">
          <ul className="navbar-nav ms-auto align-items-lg-center">
            {!user && (
              <>
                <li className="nav-item"><Link className="nav-link" to="/login">Login</Link></li>
                <li className="nav-item"><Link className="btn btn-vc ms-lg-2 mt-2 mt-lg-0" to="/register">Get started</Link></li>
              </>
            )}
            {user && (
              <>
                <li className="nav-item"><Link className="nav-link" to="/directory">Find artisans</Link></li>
                {user.role === 'client' && (
                  <li className="nav-item"><Link className="nav-link" to="/client">My projects</Link></li>
                )}
                {user.role === 'artisan' && (
                  <li className="nav-item"><Link className="nav-link" to="/artisan">My workshop</Link></li>
                )}
                {user.role === 'admin' && (
                  <li className="nav-item"><Link className="nav-link" to="/admin">Admin</Link></li>
                )}
                <li className="nav-item dropdown">
                  <span className="nav-link dropdown-toggle" data-bs-toggle="dropdown">
                    {user.email}
                  </span>
                  <ul className="dropdown-menu dropdown-menu-end">
                    <li><button className="dropdown-item" onClick={doLogout}>Log out</button></li>
                  </ul>
                </li>
              </>
            )}
          </ul>
        </div>
      </div>
    </nav>
  )
}
