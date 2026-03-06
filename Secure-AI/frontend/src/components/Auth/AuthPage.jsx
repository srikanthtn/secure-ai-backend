import { useState } from 'react'
import LoginForm from './LoginForm'
import SignupForm from './SignupForm'
import styles from './Auth.module.css'
import { ShieldCheck, Zap, Lock } from 'lucide-react'

export default function AuthPage({ onAuthSuccess }) {
    const [view, setView] = useState('login')

    return (
        <div className={styles.authPage}>
            {/* ─── Hero Panel ─── */}
            <div className={styles.authHero}>
                {/* Ambient orb */}
                <div className={styles.heroOrb1} />

                <div className={styles.heroContent}>
                    <div className={styles.logoBadge}>
                        <ShieldCheck size={40} className={styles.logoIcon} />
                    </div>

                    <h1 className={styles.heroTitle}>
                        Secure<br />
                        <span className={styles.heroTitleAccent}>AI Lab</span>
                    </h1>

                    <div className={styles.features}>
                        <div className={styles.featureItem}>
                            <div className={styles.featureIcon}>
                                <Zap size={15} color="white" />
                            </div>
                            <span>Real-time Threat Detection & Analysis</span>
                        </div>
                        <div className={styles.featureItem}>
                            <div className={styles.featureIcon}>
                                <Lock size={15} color="white" />
                            </div>
                            <span>Advanced Prompt Guardrail Testing</span>
                        </div>
                    </div>

                </div>
            </div>

            {/* ─── Form Panel ─── */}
            <div className={styles.authFormContainer}>
                <div className={styles.authCard}>
                    {view === 'login' ? (
                        <LoginForm
                            onSuccess={onAuthSuccess}
                            onSwitchToSignup={() => setView('signup')}
                        />
                    ) : (
                        <SignupForm
                            onSuccess={onAuthSuccess}
                            onSwitchToLogin={() => setView('login')}
                        />
                    )}
                </div>
                <footer className={styles.authFooter}>
                    © 2026 Secure AI Lab · Empowering Safe Intelligence
                </footer>
            </div>
        </div>
    )
}
