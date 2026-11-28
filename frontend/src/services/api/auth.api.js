import { apiRequest, login, logout, refreshAccess } from './client'

export { login, logout, refreshAccess }
export const currentUser = () => apiRequest('auth/me/')
