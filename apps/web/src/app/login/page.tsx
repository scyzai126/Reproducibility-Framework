'use client';

import { useEffect, useState } from 'react';
import { fetchMe, requestLoginCode, verifyLoginCode } from '@/lib/api';

type Step = 'email' | 'code';

const INPUT_CLASS =
  'w-full px-4 py-2.5 text-sm border border-gray-200 rounded-xl text-gray-800 ' +
  'placeholder-gray-400 focus:outline-none focus:ring-1 focus:ring-emerald-400';
const BUTTON_CLASS =
  'w-full px-4 py-2.5 text-sm font-medium rounded-xl bg-emerald-600 text-white ' +
  'hover:bg-emerald-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed';
const LINK_CLASS = 'text-xs text-gray-400 hover:text-emerald-700 transition-colors disabled:opacity-50';

function message(err: unknown): string {
  return err instanceof Error ? err.message : 'Something went wrong. Try again.';
}

export default function LoginPage() {
  const [step, setStep] = useState<Step>('email');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [resent, setResent] = useState(false);

  // Already signed in: there is nothing to do here.
  useEffect(() => {
    fetchMe()
      .then((user) => { if (user) window.location.assign('/'); })
      .catch(() => { /* the form below still works */ });
  }, []);

  const sendCode = async (isResend: boolean) => {
    setBusy(true);
    setError('');
    setResent(false);
    try {
      await requestLoginCode(email.trim());
      setCode('');
      setStep('code');
      setResent(isResend);
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  };

  const signIn = async () => {
    setBusy(true);
    setError('');
    try {
      await verifyLoginCode(email.trim(), code);
      window.location.assign('/');
    } catch (err) {
      setError(message(err));
      setBusy(false);
    }
  };

  const startOver = () => {
    setStep('email');
    setCode('');
    setError('');
    setResent(false);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-white px-4 text-gray-900">
      <div className="w-full max-w-sm">
        <div className="bg-emerald-50 border border-emerald-200 px-6 py-4 rounded-2xl mb-6">
          <h1 className="text-lg font-bold text-emerald-900">Sign in</h1>
          <p className="text-xs text-emerald-900/70 mt-1">
            An AI-powered reproducibility framework for systems immunology
          </p>
        </div>

        {step === 'email' ? (
          <form onSubmit={(e) => { e.preventDefault(); void sendCode(false); }} className="space-y-3">
            <label htmlFor="email" className="block text-sm text-gray-600">
              Enter your email and we will send you a login code.
            </label>
            <input
              id="email"
              type="email"
              required
              autoFocus
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.org"
              className={INPUT_CLASS}
            />
            {error && <p className="text-xs text-rose-700">{error}</p>}
            <button type="submit" disabled={busy || !email.trim()} className={BUTTON_CLASS}>
              {busy ? 'Sending…' : 'Send code'}
            </button>
          </form>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); void signIn(); }} className="space-y-3">
            <label htmlFor="code" className="block text-sm text-gray-600">
              If <span className="font-medium text-gray-800">{email.trim()}</span> is on the approved
              list, a 6-digit code is on its way. It expires in a few minutes.
            </label>
            <input
              id="code"
              required
              autoFocus
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
              placeholder="123456"
              className={`${INPUT_CLASS} font-mono tracking-widest`}
            />
            {error && <p className="text-xs text-rose-700">{error}</p>}
            {resent && !error && <p className="text-xs text-gray-500">A new code was requested.</p>}
            <button type="submit" disabled={busy || code.length !== 6} className={BUTTON_CLASS}>
              {busy ? 'Checking…' : 'Sign in'}
            </button>
            <div className="flex justify-between pt-1">
              <button type="button" onClick={startOver} disabled={busy} className={LINK_CLASS}>
                Use a different email
              </button>
              <button type="button" onClick={() => void sendCode(true)} disabled={busy} className={LINK_CLASS}>
                Send a new code
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
