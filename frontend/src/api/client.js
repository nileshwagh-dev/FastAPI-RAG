import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

// Attach JWT on every request
api.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// Handle 401 globally
api.interceptors.response.use(
  res => res,
  err => {
    if (err.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

// Auth
export const login = (username, password) => {
  const form = new FormData()
  form.append('username', username)
  form.append('password', password)
  return api.post('/auth/login', form)
}
export const getMe = () => api.get('/auth/me')
export const registerUser = (data) => api.post('/auth/register', data)

// Teams
export const listTeams = () => api.get('/teams/')
export const createTeam = (data) => api.post('/teams/', data)
export const getTeam = (id) => api.get(`/teams/${id}`)

// Documents
export const uploadDocument = (formData) => api.post('/documents/upload', formData, {
  headers: { 'Content-Type': 'multipart/form-data' }
})
export const listDocuments = () => api.get('/documents/')
export const getDocumentStatus = (id) => api.get(`/documents/${id}/status`)

// Query
export const queryWeeklySummary = (data) => api.post('/query/weekly-summary', data)
export const queryCrossTeam = (data) => api.post('/query/cross-team', data)
export const queryBlockers = (data) => api.post('/query/blockers', data)
export const queryGoalsProgress = (data) => api.post('/query/goals-progress', data)
export const queryMonthlyRollup = (data) => api.post('/query/monthly-rollup', data)
export const queryFreeform = (data) => api.post('/query/ask', data)

// Admin
export const getAdminStats = () => api.get('/admin/stats')
export const listUsers = () => api.get('/admin/users')

export default api
