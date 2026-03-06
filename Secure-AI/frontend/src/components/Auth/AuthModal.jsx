import { useState } from 'react'
import LoginForm from './LoginForm'
import SignupForm from './SignupForm'
import styles from './Auth.module.css'
import { X } from 'lucide-react'

export default function AuthModal({ isOpen, onClose, onAuthSuccess }) {
    const [view, setView] = useState('login') // 'login' or 'signup'

    if (!isOpen) return null

    const handleAuthSuccess = (user) => {
        onAuthSuccess(user)
        onClose()
    }

    return (
        <div className={styles.modalOverlay} onClick={onClose}>
            <div className={styles.modalContent} onClick={(e) => e.stopPropagation()}>
                <button className={styles.closeButton} onClick={onClose}>
                    <X size={20} />
                </button>
                {view === 'login' ? (
                    <LoginForm
                        onSuccess={handleAuthSuccess}
                        onSwitchToSignup={() => setView('signup')}
                    />
                ) : (
                    <SignupForm
                        onSuccess={handleAuthSuccess}
                        onSwitchToLogin={() => setView('login')}
                    />
                )}
            </div>
        </div>
    )
}
