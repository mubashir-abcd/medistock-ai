import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, Lock, User, Mail, Building2, UserPlus, Sun, Moon, ShieldCheck } from 'lucide-react';
import { apiRequest } from '../api';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';

export default function LoginPage() {
  const [mode, setMode] = useState('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [branchId, setBranchId] = useState('');
  const [branches, setBranches] = useState([]);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const { login, register } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  useEffect(() => {
    apiRequest('/auth/branches')
      .then((res) => {
        const list = res.branches || [];
        setBranches(list);
        if (list.length > 0 && !branchId) {
          setBranchId(String(list[0].id));
        }
      })
      .catch(() => {});
  }, []);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (mode === 'register') {
      if (password !== confirmPassword) {
        setError('Passwords do not match.');
        return;
      }
      if (password.length < 6) {
        setError('Password must be at least 6 characters.');
        return;
      }
    }

    setSubmitting(true);
    try {
      if (mode === 'register') {
        await register({
          full_name: fullName.trim(),
          username: username.trim(),
          email: email.trim(),
          password,
          branch_id: branchId ? Number(branchId) : undefined,
        });
      } else {
        await login(username, password);
      }
      navigate('/');
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (u, p) => {
    setMode('login');
    setError('');
    setUsername(u);
    setPassword(p);
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 dark:bg-navy-900 p-4 relative">
      <button
        onClick={toggleTheme}
        className="fixed top-4 right-4 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs font-medium shadow-sm"
      >
        {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
        <span>{theme === 'dark' ? 'Light' : 'Dark'}</span>
      </button>

      <div className="card-panel max-w-md w-full p-6 sm:p-8">
        <div className="text-center mb-5">
          <div className="w-12 h-12 rounded-xl bg-teal-600 text-white flex items-center justify-center mx-auto mb-3 shadow-sm">
            <Activity className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight">MediStock AI</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Intelligent Medicine Inventory &amp; Predictive Expiry Management
          </p>
        </div>

        <div className="grid grid-cols-2 p-1 rounded-lg bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 mb-5 text-xs font-semibold">
          <button
            type="button"
            onClick={() => switchMode('login')}
            className={`py-2 rounded-md transition-colors ${
              mode === 'login'
                ? 'bg-white dark:bg-slate-900 text-teal-700 dark:text-teal-400 shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => switchMode('register')}
            className={`py-2 rounded-md transition-colors ${
              mode === 'register'
                ? 'bg-white dark:bg-slate-900 text-teal-700 dark:text-teal-400 shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
            }`}
          >
            Register
          </button>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-200 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-semibold mb-1.5">Full Name</label>
              <div className="relative">
                <UserPlus className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  className="input-field pl-9"
                  placeholder="Enter full name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold mb-1.5">Username</label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                className="input-field pl-9"
                placeholder={mode === 'register' ? 'Choose a username (min 3 chars)' : 'Enter username'}
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                minLength={mode === 'register' ? 3 : undefined}
                required
              />
            </div>
          </div>

          {mode === 'register' && (
            <>
              <div>
                <label className="block text-xs font-semibold mb-1.5">
                  Email <span className="font-normal text-slate-400">(optional)</span>
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="email"
                    className="input-field pl-9"
                    placeholder="name@pharmacy.com"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                  />
                </div>
              </div>

              {branches.length > 0 && (
                <div>
                  <label className="block text-xs font-semibold mb-1.5">Pharmacy Branch</label>
                  <div className="relative">
                    <Building2 className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <select
                      className="input-field pl-9"
                      value={branchId}
                      onChange={(e) => setBranchId(e.target.value)}
                    >
                      {branches.map((b) => (
                        <option key={b.id} value={String(b.id)}>
                          {b.name} ({b.city})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              )}
            </>
          )}

          <div>
            <label className="block text-xs font-semibold mb-1.5">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="password"
                className="input-field pl-9"
                placeholder={mode === 'register' ? 'Minimum 6 characters' : 'Enter password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={mode === 'register' ? 6 : undefined}
                required
              />
            </div>
          </div>

          {mode === 'register' && (
            <>
              <div>
                <label className="block text-xs font-semibold mb-1.5">Confirm Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="password"
                    className="input-field pl-9"
                    placeholder="Re-enter password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    minLength={6}
                    required
                  />
                </div>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                New accounts are registered with <strong>Pharmacist</strong> access. Admins can manage roles in Settings.
              </p>
            </>
          )}

          <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
            {mode === 'register'
              ? submitting ? 'Creating account...' : 'Create Account'
              : submitting ? 'Signing in...' : 'Sign In to MediStock AI'}
          </button>
        </form>

        <div className="mt-6 p-3.5 rounded-lg bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200 mb-2">
            <ShieldCheck className="w-4 h-4 text-teal-600" />
            <span>Local Demonstration Accounts (Click to Autofill)</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => fillDemo('admin', 'admin123')}
              className="text-left p-2 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:border-teal-500 text-xs"
            >
              <div className="font-semibold">Admin</div>
              <div className="text-[11px] text-slate-500 font-mono">admin / admin123</div>
            </button>
            <button
              type="button"
              onClick={() => fillDemo('pharmacist', 'pharma123')}
              className="text-left p-2 rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:border-teal-500 text-xs"
            >
              <div className="font-semibold">Pharmacist</div>
              <div className="text-[11px] text-slate-500 font-mono">pharmacist / pharma123</div>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
