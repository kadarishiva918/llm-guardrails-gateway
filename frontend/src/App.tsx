import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { AuthProvider, useAuth } from '@/contexts/AuthContext'
import Sidebar from '@/components/Sidebar'
import Topbar from '@/components/Topbar'
import ProtectedRoute from '@/components/ProtectedRoute'
import { ToastProvider } from '@/components/ToastProvider'
import { useToast } from '@/hooks/useToast'
import Dashboard from '@/pages/Dashboard'
import Gateway from '@/pages/Gateway'
import Violations from '@/pages/Violations'
import PolicyViewer from '@/pages/PolicyViewer'
import HealthPage from '@/pages/HealthPage'
import ApiDocs from '@/pages/ApiDocs'
import Analytics from '@/pages/Analytics'
import Admin from '@/pages/Admin'
import Login from '@/pages/Login'
import { createContext, useContext } from 'react'

// Toast context so child pages can trigger toasts
type ToastFn = (title: string, variant?: 'success' | 'error' | 'warning', desc?: string) => void
export const ToastContext = createContext<ToastFn>(() => {})
export const useAppToast = () => useContext(ToastContext)

function Layout() {
  const { toasts, addToast, removeToast } = useToast()
  const { user } = useAuth()

  return (
    <ToastContext.Provider value={addToast}>
      <div className="min-h-screen bg-[#0a0f1e] bg-grid">
        <Sidebar />
        <Topbar />
        <main className="ml-64 pt-16 min-h-screen">
          <div className="p-8 max-w-[1600px]">
            <Routes>
              <Route path="/" element={
                <ProtectedRoute><Dashboard /></ProtectedRoute>
              } />
              <Route path="/gateway" element={
                <ProtectedRoute><Gateway /></ProtectedRoute>
              } />
              <Route path="/violations" element={
                <ProtectedRoute><Violations /></ProtectedRoute>
              } />
              <Route path="/policy" element={
                <ProtectedRoute><PolicyViewer /></ProtectedRoute>
              } />
              <Route path="/analytics" element={
                <ProtectedRoute><Analytics /></ProtectedRoute>
              } />
              <Route path="/admin" element={
                <ProtectedRoute minRole="admin"><Admin /></ProtectedRoute>
              } />
              <Route path="/health" element={
                <ProtectedRoute><HealthPage /></ProtectedRoute>
              } />
              <Route path="/api-docs" element={
                <ProtectedRoute><ApiDocs /></ProtectedRoute>
              } />
            </Routes>
          </div>
        </main>
      </div>
      <ToastProvider toasts={toasts} onRemove={removeToast} />
    </ToastContext.Provider>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/*" element={<Layout />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
