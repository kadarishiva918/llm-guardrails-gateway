/**
 * Admin Page — User management, role assignment, and API key management.
 * Accessible only to admin role.
 */
import { useState, useEffect } from 'react'
import {
  Users, Key, Plus, Trash2, RefreshCw, Shield, Eye, Edit3,
  CheckCircle, XCircle, AlertCircle, Loader2, Copy, ChevronDown,
} from 'lucide-react'
import client from '@/api/client'
import { useAuth } from '@/contexts/AuthContext'
import { useAppToast } from '@/App'

interface User {
  id: string
  username: string
  email: string
  role: string
  is_active: boolean
  created_at: string
}

interface ApiKey {
  id: string
  name: string
  key_prefix: string
  is_active: boolean
  requests_per_minute: number
  requests_per_day: number
  created_at: string
}

const ROLE_COLORS: Record<string, string> = {
  admin: '#ef4444',
  policy_editor: '#f59e0b',
  viewer: '#6366f1',
}

const ROLE_ICONS: Record<string, typeof Shield> = {
  admin: Shield,
  policy_editor: Edit3,
  viewer: Eye,
}

export default function Admin() {
  const { user: currentUser } = useAuth()
  const addToast = useAppToast()

  const [users, setUsers] = useState<User[]>([])
  const [selectedUser, setSelectedUser] = useState<User | null>(null)
  const [apiKeys, setApiKeys] = useState<ApiKey[]>([])
  const [loadingUsers, setLoadingUsers] = useState(false)
  const [loadingKeys, setLoadingKeys] = useState(false)
  const [showCreateUser, setShowCreateUser] = useState(false)
  const [showCreateKey, setShowCreateKey] = useState(false)
  const [newCreatedKey, setNewCreatedKey] = useState<string | null>(null)

  // Create user form state
  const [newUser, setNewUser] = useState({ username: '', email: '', password: '', role: 'viewer' })
  // Create key form state
  const [newKey, setNewKey] = useState({ name: '', requests_per_minute: 60, requests_per_day: 5000 })

  const fetchUsers = async () => {
    setLoadingUsers(true)
    try {
      const r = await client.get('/admin/users')
      setUsers(r.data)
    } catch (e) {
      addToast('Failed to load users', 'error')
    } finally {
      setLoadingUsers(false)
    }
  }

  const fetchKeys = async (userId: string) => {
    setLoadingKeys(true)
    try {
      const r = await client.get(`/admin/users/${userId}/api-keys`)
      setApiKeys(r.data)
    } catch (e) {
      setApiKeys([])
    } finally {
      setLoadingKeys(false)
    }
  }

  useEffect(() => { fetchUsers() }, [])
  useEffect(() => {
    if (selectedUser) fetchKeys(selectedUser.id)
  }, [selectedUser])

  const handleCreateUser = async () => {
    try {
      const r = await client.post('/admin/users', newUser)
      setUsers(prev => [r.data, ...prev])
      setShowCreateUser(false)
      setNewUser({ username: '', email: '', password: '', role: 'viewer' })
      addToast(`User '${r.data.username}' created`, 'success')
    } catch (e: any) {
      addToast(e?.response?.data?.detail || 'Create failed', 'error')
    }
  }

  const handleToggleActive = async (user: User) => {
    try {
      await client.patch(`/admin/users/${user.id}`, { is_active: !user.is_active })
      setUsers(prev => prev.map(u => u.id === user.id ? { ...u, is_active: !u.is_active } : u))
      addToast(`User ${user.is_active ? 'deactivated' : 'activated'}`, 'success')
    } catch (e: any) {
      addToast(e?.response?.data?.detail || 'Update failed', 'error')
    }
  }

  const handleRoleChange = async (user: User, role: string) => {
    try {
      await client.patch(`/admin/users/${user.id}`, { role })
      setUsers(prev => prev.map(u => u.id === user.id ? { ...u, role } : u))
      addToast(`Role updated to ${role}`, 'success')
    } catch (e: any) {
      addToast(e?.response?.data?.detail || 'Update failed', 'error')
    }
  }

  const handleCreateKey = async () => {
    if (!selectedUser) return
    try {
      const r = await client.post(`/admin/users/${selectedUser.id}/api-keys`, newKey)
      setNewCreatedKey(r.data.key)
      await fetchKeys(selectedUser.id)
      setShowCreateKey(false)
      setNewKey({ name: '', requests_per_minute: 60, requests_per_day: 5000 })
      addToast('API key created — copy it now!', 'warning')
    } catch (e: any) {
      addToast(e?.response?.data?.detail || 'Key creation failed', 'error')
    }
  }

  const handleRevokeKey = async (keyId: string) => {
    if (!selectedUser) return
    try {
      await client.delete(`/admin/users/${selectedUser.id}/api-keys/${keyId}`)
      setApiKeys(prev => prev.filter(k => k.id !== keyId))
      addToast('API key revoked', 'success')
    } catch (e: any) {
      addToast(e?.response?.data?.detail || 'Revoke failed', 'error')
    }
  }

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Admin Panel</h1>
        <p className="text-sm text-slate-500 mt-0.5">User management and API key administration</p>
      </div>

      <div className="grid grid-cols-3 gap-6">
        {/* User list */}
        <div className="col-span-2 card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
              <Users size={15} className="text-indigo-400" />
              Users ({users.length})
            </h2>
            <div className="flex gap-2">
              <button onClick={fetchUsers} className="p-2 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-white/5 transition">
                <RefreshCw size={13} className={loadingUsers ? 'animate-spin' : ''} />
              </button>
              <button
                onClick={() => setShowCreateUser(!showCreateUser)}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-white transition"
                style={{ background: 'linear-gradient(135deg, #4f46e5, #6366f1)' }}
              >
                <Plus size={13} /> Add User
              </button>
            </div>
          </div>

          {/* Create user form */}
          {showCreateUser && (
            <div className="p-4 rounded-xl bg-white/5 border border-white/10 space-y-3">
              <p className="text-xs font-semibold text-slate-300">New User</p>
              <div className="grid grid-cols-2 gap-3">
                {[
                  { key: 'username', label: 'Username', type: 'text' },
                  { key: 'email', label: 'Email', type: 'email' },
                  { key: 'password', label: 'Password', type: 'password' },
                ].map(({ key, label, type }) => (
                  <div key={key}>
                    <label className="block text-[11px] text-slate-500 mb-1">{label}</label>
                    <input
                      type={type}
                      value={(newUser as any)[key]}
                      onChange={e => setNewUser(p => ({ ...p, [key]: e.target.value }))}
                      className="w-full px-3 py-2 rounded-lg text-xs bg-white/5 border border-white/10 text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/50"
                    />
                  </div>
                ))}
                <div>
                  <label className="block text-[11px] text-slate-500 mb-1">Role</label>
                  <select
                    value={newUser.role}
                    onChange={e => setNewUser(p => ({ ...p, role: e.target.value }))}
                    className="w-full px-3 py-2 rounded-lg text-xs bg-white/5 border border-white/10 text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500/50"
                  >
                    {['viewer', 'policy_editor', 'admin'].map(r => (
                      <option key={r} value={r} className="bg-slate-800">{r}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={handleCreateUser}
                  className="px-4 py-1.5 rounded-lg text-xs font-medium text-white bg-indigo-600 hover:bg-indigo-500 transition"
                >
                  Create
                </button>
                <button
                  onClick={() => setShowCreateUser(false)}
                  className="px-4 py-1.5 rounded-lg text-xs font-medium text-slate-400 hover:text-slate-200 transition"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {/* User table */}
          {loadingUsers ? (
            <div className="flex items-center justify-center py-12">
              <Loader2 size={20} className="animate-spin text-indigo-400" />
            </div>
          ) : (
            <div className="space-y-1.5">
              {users.map(user => {
                const RoleIcon = ROLE_ICONS[user.role] || Eye
                const isSelected = selectedUser?.id === user.id
                return (
                  <button
                    key={user.id}
                    onClick={() => setSelectedUser(isSelected ? null : user)}
                    className={`w-full flex items-center gap-3 p-3 rounded-xl text-left transition ${
                      isSelected ? 'bg-indigo-600/20 border border-indigo-500/30' : 'hover:bg-white/5 border border-transparent'
                    }`}
                  >
                    {/* Avatar */}
                    <div
                      className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0"
                      style={{ background: `${ROLE_COLORS[user.role]}30`, color: ROLE_COLORS[user.role] }}
                    >
                      {user.username.slice(0, 2).toUpperCase()}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-slate-200 truncate flex items-center gap-1.5">
                        {user.username}
                        {user.id === currentUser?.id && (
                          <span className="text-[10px] text-indigo-400 font-normal">(you)</span>
                        )}
                      </p>
                      <p className="text-xs text-slate-500 truncate">{user.email}</p>
                    </div>
                    {/* Role badge */}
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <select
                        value={user.role}
                        onChange={e => { e.stopPropagation(); handleRoleChange(user, e.target.value) }}
                        onClick={e => e.stopPropagation()}
                        className="text-[11px] px-2 py-1 rounded-md bg-white/5 border border-white/10 text-slate-300 focus:outline-none"
                        style={{ color: ROLE_COLORS[user.role] }}
                      >
                        {['viewer', 'policy_editor', 'admin'].map(r => (
                          <option key={r} value={r} className="bg-slate-800 text-slate-200">{r}</option>
                        ))}
                      </select>
                      {/* Active toggle */}
                      <button
                        onClick={e => { e.stopPropagation(); handleToggleActive(user) }}
                        className="flex items-center gap-1 text-[11px] transition"
                      >
                        {user.is_active
                          ? <CheckCircle size={14} className="text-emerald-400" />
                          : <XCircle size={14} className="text-slate-600" />}
                      </button>
                    </div>
                  </button>
                )
              })}
              {users.length === 0 && (
                <p className="text-center text-slate-600 text-sm py-8">No users found.</p>
              )}
            </div>
          )}
        </div>

        {/* API Keys panel */}
        <div className="card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
              <Key size={15} className="text-amber-400" />
              API Keys
            </h2>
            {selectedUser && (
              <button
                onClick={() => setShowCreateKey(!showCreateKey)}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-medium text-amber-300 bg-amber-500/10 hover:bg-amber-500/20 transition"
              >
                <Plus size={12} /> New Key
              </button>
            )}
          </div>

          {!selectedUser ? (
            <p className="text-xs text-slate-600 text-center py-8">
              Select a user to manage their API keys.
            </p>
          ) : (
            <>
              <p className="text-xs text-slate-500">
                Keys for: <span className="text-indigo-400">{selectedUser.username}</span>
              </p>

              {/* New key form */}
              {showCreateKey && (
                <div className="p-3 rounded-xl bg-white/5 border border-white/10 space-y-2">
                  <input
                    type="text"
                    placeholder="Key name (e.g. Production)"
                    value={newKey.name}
                    onChange={e => setNewKey(p => ({ ...p, name: e.target.value }))}
                    className="w-full px-3 py-2 rounded-lg text-xs bg-white/5 border border-white/10 text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-amber-500/50"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block text-[10px] text-slate-500 mb-1">RPM</label>
                      <input
                        type="number"
                        value={newKey.requests_per_minute}
                        onChange={e => setNewKey(p => ({ ...p, requests_per_minute: +e.target.value }))}
                        className="w-full px-2 py-1.5 rounded-lg text-xs bg-white/5 border border-white/10 text-slate-200 focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] text-slate-500 mb-1">RPD</label>
                      <input
                        type="number"
                        value={newKey.requests_per_day}
                        onChange={e => setNewKey(p => ({ ...p, requests_per_day: +e.target.value }))}
                        className="w-full px-2 py-1.5 rounded-lg text-xs bg-white/5 border border-white/10 text-slate-200 focus:outline-none"
                      />
                    </div>
                  </div>
                  <button
                    onClick={handleCreateKey}
                    className="w-full py-1.5 rounded-lg text-xs font-medium text-white bg-amber-600 hover:bg-amber-500 transition"
                  >
                    Generate Key
                  </button>
                </div>
              )}

              {/* New key reveal */}
              {newCreatedKey && (
                <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 space-y-2">
                  <div className="flex items-center gap-1.5 text-xs text-amber-300">
                    <AlertCircle size={13} />
                    Copy this key — it won't be shown again!
                  </div>
                  <div className="flex items-center gap-2">
                    <code className="text-[11px] text-amber-200 flex-1 truncate font-mono bg-black/30 px-2 py-1 rounded">
                      {newCreatedKey}
                    </code>
                    <button
                      onClick={() => { navigator.clipboard.writeText(newCreatedKey); addToast('Copied!', 'success') }}
                      className="p-1.5 rounded text-amber-300 hover:text-amber-100 transition"
                    >
                      <Copy size={13} />
                    </button>
                  </div>
                  <button onClick={() => setNewCreatedKey(null)} className="text-xs text-slate-500 hover:text-slate-300">
                    Dismiss
                  </button>
                </div>
              )}

              {/* Keys list */}
              {loadingKeys ? (
                <div className="flex justify-center py-6">
                  <Loader2 size={16} className="animate-spin text-slate-500" />
                </div>
              ) : apiKeys.length === 0 ? (
                <p className="text-xs text-slate-600 text-center py-6">No API keys yet.</p>
              ) : (
                <div className="space-y-2">
                  {apiKeys.map(key => (
                    <div
                      key={key.id}
                      className="flex items-start justify-between p-3 rounded-xl bg-white/3 border border-white/5"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-slate-200 truncate">{key.name}</p>
                        <code className="text-[11px] text-slate-500 font-mono">{key.key_prefix}…</code>
                        <div className="flex gap-2 mt-1 text-[10px] text-slate-600">
                          <span>{key.requests_per_minute} RPM</span>
                          <span>·</span>
                          <span>{key.requests_per_day.toLocaleString()} RPD</span>
                        </div>
                      </div>
                      <button
                        onClick={() => handleRevokeKey(key.id)}
                        className="p-1.5 text-slate-600 hover:text-red-400 transition flex-shrink-0"
                        title="Revoke key"
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  )
}
