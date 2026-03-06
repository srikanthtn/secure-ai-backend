import { useState, useEffect } from 'react'
import { Sun, Moon, RotateCcw, LogOut } from 'lucide-react'
import Sidebar from './components/Sidebar'
import WatermarkLab from './components/WatermarkLab'
import DeepTeamAttack from './components/DeepTeamAttack'
import DefenseConsole from './components/DefenseConsole'
import SocialAnalyzer from './components/SocialAnalyzer'
import AgentDiscovery from './components/AgentDiscoveryDashboard'
import Dashboard from './components/Dashboard'
import LangfuseDashboard from './components/LangfuseDashboard'
import AuthPage from './components/Auth/AuthPage'
import { useChat } from './hooks/useChat'
import styles from './App.module.css'

export default function App() {
  const [currentTab, setCurrentTab] = useState('dashboard')
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'light')
  const [models, setModels] = useState([])
  const [selectedModel, setSelectedModel] = useState('')
  const [versions, setVersions] = useState([])
  const [selectedVersion, setSelectedVersion] = useState('')
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('user')
    return saved ? JSON.parse(saved) : null
  })

  const { clearChat } = useChat()

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    localStorage.setItem('theme', theme)
  }, [theme])

  const toggleTheme = () => setTheme(prev => prev === 'light' ? 'dark' : 'light')

  useEffect(() => {
    fetch('/api/models')
      .then(r => r.json())
      .then(data => {
        setModels(data)
        if (data.length > 0) {
          const firstModel = data.find(m => m === 'TINYLLAMA') || data[0]
          handleModelChange(firstModel)
        }
      })
      .catch(err => console.error('Failed to fetch models:', err))
  }, [])

  const handleModelChange = (modelName) => {
    setSelectedModel(modelName)
    fetch(`/api/versions?model=${modelName}`)
      .then(r => r.ok ? r.json() : [])
      .then(vData => {
        const validatedVersions = Array.isArray(vData) ? vData : []
        setVersions(validatedVersions)
        if (validatedVersions.length > 0) {
          handleVersionChange(validatedVersions[0], modelName)
        } else {
          setSelectedVersion('')
        }
      })
      .catch(err => {
        console.error('Failed to fetch versions:', err)
        setVersions([])
        setSelectedVersion('')
      })
  }

  const handleVersionChange = (versionName, modelName = selectedModel) => {
    setSelectedVersion(versionName)
  }

  const handleAuthSuccess = (userData) => {
    setUser(userData)
    localStorage.setItem('user', JSON.stringify(userData))
  }

  const handleLogout = () => {
    setUser(null)
    localStorage.removeItem('user')
  }

  const handleStartAll = async () => {
    try {
      const res = await fetch('http://localhost:8088/api/system/start', { method: 'POST' });
      if (!res.ok) throw new Error('Failed to start system');
      alert('System startup initiated! Please wait a few seconds for all services to come online.');
    } catch (err) {
      console.error(err);
      alert('Error starting system. Ensure Social Analyzer backend (port 8088) is running.');
    }
  }

  if (!user) {
    return <AuthPage onAuthSuccess={handleAuthSuccess} />
  }

  // Helper: show div only for active tab — component stays mounted always
  const tabStyle = (tab) => ({ display: currentTab === tab ? 'contents' : 'none' })

  const userInitial = user.email ? user.email[0].toUpperCase() : 'U'
  const userName = user.email ? user.email.split('@')[0] : 'User'

  return (
    <div className={styles.app}>
      <Sidebar currentTab={currentTab} onTabChange={setCurrentTab} />

      <div className={styles.appRight}>
        <header className={styles.header}>
          {/* Left: Brand */}
          <div className={styles.headerLeft}>
            <span className={styles.headerTitle}>Secure AI</span>
          </div>

          {/* Right: Controls */}
          <div className={styles.headerRight}>
            {/* Theme toggle */}
            <button
              className={styles.iconBtn}
              onClick={toggleTheme}
              title={theme === 'dark' ? 'Switch to Light' : 'Switch to Dark'}
            >
              {theme === 'dark'
                ? <Sun size={16} />
                : <Moon size={16} />
              }
            </button>

            <div className={styles.divider} />

            {/* User profile */}
            <div className={styles.userProfile}>
              <div className={styles.userAvatar}>{userInitial}</div>
              <div className={styles.userInfo}>
                <span>{userName}</span>
              </div>
              <button
                className={styles.userLogout}
                onClick={handleLogout}
                title="Logout"
              >
                <LogOut size={14} />
              </button>
            </div>

            {/* Reset lab */}
            <button className={styles.btnReset} onClick={clearChat}>
              <RotateCcw size={14} />
              <span>Reset</span>
            </button>
          </div>
        </header>

        <div className={styles.contentWrapper}>
          {/* All tabs stay mounted — switching screens never cancels in-flight requests */}
          <div style={tabStyle('dashboard')}>
            <Dashboard onNavigate={setCurrentTab} />
          </div>
          <div style={tabStyle('lock')}><DefenseConsole /></div>
          <div style={tabStyle('shield')}><WatermarkLab /></div>
          <div style={tabStyle('social')}><SocialAnalyzer /></div>
          <div style={tabStyle('deepteam')}>
            <DeepTeamAttack
              models={models}
              selectedModel={selectedModel}
              versions={versions}
              selectedVersion={selectedVersion}
              onModelChange={handleModelChange}
              onVersionChange={handleVersionChange}
            />
          </div>
          <div style={tabStyle('agentdiscovery')}><AgentDiscovery /></div>
          <div style={tabStyle('langfuse')}><LangfuseDashboard /></div>
        </div>
      </div>
    </div>
  )
}
