import { useState } from 'react'
import { Mail, Lock, ArrowRight, AlertCircle } from 'lucide-react'
import styles from './Auth.module.css'

export default function LoginForm({ onSuccess, onSwitchToSignup }) {
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [error, setError] = useState('')
    const [loading, setLoading] = useState(false)

    const handleSubmit = async (e) => {
        e.preventDefault()
        setError('')
        setLoading(true)

        try {
            const res = await fetch('/api/auth/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            })
            const data = await res.json()
            if (!res.ok) throw new Error(data.error || 'Login failed')
            onSuccess(data.user)
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className={styles.authForm}>
            <h2 className={styles.title}>Welcome back</h2>
            <p className={styles.subtitle}>Sign in to your Secure AI Lab account</p>

            {error && (
                <div className={styles.error}>
                    <AlertCircle size={15} />
                    {error}
                </div>
            )}

            <form onSubmit={handleSubmit}>
                <div className={styles.formGroup}>
                    <label>Email Address</label>
                    <div className={styles.inputWrapper}>
                        <input
                            type="email"
                            value={email}
                            onChange={(e) => setEmail(e.target.value)}
                            required
                            placeholder="your@email.com"
                        />
                        <Mail size={15} className={styles.inputIcon} />
                    </div>
                </div>

                <div className={styles.formGroup}>
                    <label>Password</label>
                    <div className={styles.inputWrapper}>
                        <input
                            type="password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            required
                            placeholder="••••••••"
                        />
                        <Lock size={15} className={styles.inputIcon} />
                    </div>
                </div>

                <button type="submit" className={styles.submitBtn} disabled={loading}>
                    {loading
                        ? <><div className={styles.spinner} /> Signing in...</>
                        : <><span>Sign In</span> <ArrowRight size={16} /></>
                    }
                </button>
            </form>

            <p className={styles.switchText}>
                Don't have an account?{' '}
                <span className={styles.switchLink} onClick={onSwitchToSignup}>
                    Create account
                </span>
            </p>
        </div>
    )
}
