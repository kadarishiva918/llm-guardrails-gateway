import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from '@/contexts/AuthContext'
import { DemoProvider } from '@/contexts/DemoContext'
import { ThemeProvider } from '@/contexts/ThemeContext'
import { LayoutProvider, useLayout } from '@/contexts/LayoutContext'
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
import Settings from '@/pages/Settings'
import { createContext, useContext } from 'react'
import { cn } from '@/lib/utils'
import { getBasename } from '@/config/env'

type ToastFn = (title: string, variant?: 'success' | 'error' | 'warning', desc?: string) => void
export const ToastContext = createContext<ToastFn>(() => {})
export const useAppToast = () => useContext(ToastContext)

function Layout() {
  const { toasts, addToast, removeToast } = useToast()
  const { sidebarCollapsed, mobileOpen, setMobileOpen } = useLayout()

  const mainOffset = sidebarCollapsed ? 'md:ml-[4.5rem]' : 'md:ml-64'

  return (
    <ToastContext.Provider value={addToast}>
      <div className="min-h-screen bg-theme-page bg-grid transition-colors duration-300">
        {mobileOpen && (
          <button
            type="button"
            className="fixed inset-0 z-20 bg-black/50 md:hidden"
            aria-label="Close menu"
            onClick={() => setMobileOpen(false)}
          />
        )}
        <Sidebar />
        <Topbar />
        <main
          className={cn(
            'pt-16 min-h-screen transition-[margin] duration-300',
            mainOffset,
            'ml-0',
          )}
        >
          <div className="p-4 sm:p-6 lg:p-8 max-w-[1600px] mx-auto">
            <Routes>
              <Route path="/" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
              <Route path="/playground" element={<ProtectedRoute><Gateway /></ProtectedRoute>} />
              <Route path="/gateway" element={<Navigate to="/playground" replace />} />
              <Route path="/violations" element={<ProtectedRoute><Violations /></ProtectedRoute>} />
              <Route path="/policies" element={<ProtectedRoute><PolicyViewer /></ProtectedRoute>} />
              <Route path="/policy" element={<Navigate to="/policies" replace />} />
              <Route path="/analytics" element={<ProtectedRoute><Analytics /></ProtectedRoute>} />
              <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
              <Route path="/admin" element={<ProtectedRoute minRole="admin"><Admin /></ProtectedRoute>} />
              <Route path="/health" element={<ProtectedRoute><HealthPage /></ProtectedRoute>} />
              <Route path="/api-docs" element={<ProtectedRoute><ApiDocs /></ProtectedRoute>} />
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
    <ThemeProvider>
      <DemoProvider>
        <AuthProvider>
          <LayoutProvider>
            <BrowserRouter basename={getBasename()}>
              <Routes>
                <Route path="/login" element={<Login />} />
                <Route path="/*" element={<Layout />} />
              </Routes>
            </BrowserRouter>
          </LayoutProvider>
        </AuthProvider>
      </DemoProvider>
    </ThemeProvider>
  )
}
