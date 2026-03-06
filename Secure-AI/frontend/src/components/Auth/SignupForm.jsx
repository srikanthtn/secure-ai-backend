import { useState } from 'react'
import { Mail, Lock, User, ArrowRight, AlertCircle } from 'lucide-react'
import styles from './Auth.module.css'

export default function SignupForm({ onSuccess, onSwitchToLogin }) {
    const [email, setEmail] = useState('')
    const [password, setPassword] = useState('')
    const [confirmPassword, setConfirmPassword] = useState('')
    const [error, setError] = useState('')
    const [loading, setLoading] = useState(false)

    const handleSubmit = async (e) => {
        e.preventDefault()
        setError('')

        if (password !== confirmPassword) {
            setError('Passwords do not match')
            return
        }

        setLoading(true)

        try {
            const res = await fetch('/api/auth/register', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email, password })
            })
            const data = await res.json()
            if (!res.ok) throw new Error(data.error || 'Registration failed')
            onSuccess({ email })
        } catch (err) {
            setError(err.message)
        } finally {
            setLoading(false)
        }
    }

    return (
        <div className={styles.authForm}>
            <h2 className={styles.title}>Create account</h2>
            <p className={styles.subtitle}>Join Secure AI Lab today</p>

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
                            placeholder="Min. 8 characters"
                        />
                        <Lock size={15} className={styles.inputIcon} />
                    </div>
                </div>

                <div className={styles.formGroup}>
                    <label>Confirm Password</label>
                    <div className={styles.inputWrapper}>
                        <input
                            type="password"
                            value={confirmPassword}
                            onChange={(e) => setConfirmPassword(e.target.value)}
                            required
                            placeholder="••••••••"
                        />
                        <Lock size={15} className={styles.inputIcon} />
                    </div>
                </div>

                <button type="submit" className={styles.submitBtn} disabled={loading}>
                    {loading
                        ? <><div className={styles.spinner} /> Creating account...</>
                        : <><span>Create Account</span> <ArrowRight size={16} /></>
                    }
                </button>
            </form>

            <p className={styles.switchText}>
                Already have an account?{' '}
                <span className={styles.switchLink} onClick={onSwitchToLogin}>
                    Sign in
                </span>
            </p>
        </div>
    )
}
