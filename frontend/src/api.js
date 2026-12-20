import axios from 'axios'

const BASE = import.meta.env.VITE_API_BASE || ''
const client = axios.create({ baseURL: `${BASE}/api` })

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Auto-refresh access token on 401
let refreshing = false
client.interceptors.response.use(
  (res) => res,
  async (error) => {
    const original = error.config
    if (error.response?.status === 401 && !original._retry) {
      original._retry = true
      const refresh = localStorage.getItem('refresh_token')
      if (refresh && !refreshing) {
        refreshing = true
        try {
          const { data } = await axios.post(
            `${BASE}/api/auth/refresh`,
            {},
            { headers: { Authorization: `Bearer ${refresh}` } }
          )
          localStorage.setItem('access_token', data.data.access_token)
          // Refresh rotation: store the new refresh token too.
          if (data.data.refresh_token) {
            localStorage.setItem('refresh_token', data.data.refresh_token)
          }
          original.headers.Authorization = `Bearer ${data.data.access_token}`
          refreshing = false
          return client(original)
        } catch (e) {
          refreshing = false
        }
      }
    }
    return Promise.reject(error)
  }
)

export default client
