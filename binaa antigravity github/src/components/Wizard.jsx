import { useState, useCallback } from 'react'
import ResultsScreen from './ResultsScreen'

/* ============================================================
   Wizard — BINAA User Input Wizard (Architectural-Tech UI)
   
   4-step + summary → POST to /generate
   ALL STATE & API LOGIC PRESERVED.
   ============================================================ */

const STEPS = [
  { id: 'land',    label: 'Terrain',  icon: 'landscape' },
  { id: 'budget',  label: 'Budget',   icon: 'payments' },
  { id: 'floors',  label: 'Étages',   icon: 'apartment' },
  { id: 'family',  label: 'Famille',  icon: 'family_restroom' },
  { id: 'summary', label: 'Résumé',   icon: 'checklist' },
]

const FLOOR_OPTIONS = [
  { value: 0, label: 'R+0', description: 'Rez-de-chaussée uniquement', subtitle: 'Idéal pour plain-pied', icon: 'home' },
  { value: 1, label: 'R+1', description: '1 étage supplémentaire', subtitle: 'Maison familiale', icon: 'apartment' },
  { value: 2, label: 'R+2', description: '2 étages supplémentaires', subtitle: 'Grande famille', icon: 'domain' },
]

const VALIDATION = {
  land_size: {
    min: 50, max: 5000,
    messages: {
      required: 'Veuillez entrer la superficie du terrain',
      min: 'La superficie doit être d\'au moins 50 m²',
      max: 'La superficie ne peut pas dépasser 5 000 m²',
    }
  },
  budget: {
    min: 2_000_000, max: 500_000_000,
    messages: {
      required: 'Veuillez entrer votre budget',
      min: 'Le budget minimum est de 2 000 000 DA',
      max: 'Le budget ne peut pas dépasser 500 000 000 DA',
    }
  },
  floors: { messages: { required: 'Veuillez choisir le nombre d\'étages' } },
  family_size: {
    min: 1, max: 20,
    messages: {
      required: 'Veuillez entrer le nombre de membres',
      min: 'Minimum 1 membre',
      max: 'Maximum 20 membres',
    }
  },
}

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const API_URL = `${API_BASE}/generate`

function formatNumber(num) {
  if (!num && num !== 0) return ''
  return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
}
function parseFormattedNumber(str) {
  return parseInt(str.replace(/\s/g, ''), 10) || 0
}

/* ── Reusable sub-components ── */
function SectionLabel({ children }) {
  return (
    <label className="block text-xs font-semibold uppercase tracking-wider text-muted mb-2">
      {children}
    </label>
  )
}

function ErrorMsg({ message }) {
  if (!message) return null
  return (
    <div className="flex items-center gap-2 text-danger text-sm mt-2 animate-error-shake">
      <span className="material-symbols-outlined text-base">warning</span>
      {message}
    </div>
  )
}

function Hint({ icon, children }) {
  return (
    <div className="flex items-start gap-2 text-muted text-xs mt-3">
      <span className="material-symbols-outlined text-primary text-base mt-0.5">{icon || 'info'}</span>
      <span>{children}</span>
    </div>
  )
}

/* ============================================================
   WIZARD COMPONENT
   ============================================================ */
export default function Wizard() {
  const [currentStep, setCurrentStep] = useState(0)
  const [formData, setFormData] = useState({
    land_size: '', budget: '', floors: null, family_size: '',
  })
  const [errors, setErrors] = useState({})
  const [status, setStatus] = useState(null)
  const [errorMessage, setErrorMessage] = useState('')
  const [planData, setPlanData] = useState(null)

  const updateField = useCallback((field, value) => {
    setFormData(prev => ({ ...prev, [field]: value }))
    setErrors(prev => { const next = { ...prev }; delete next[field]; return next })
  }, [])

  const validateStep = useCallback((stepIndex) => {
    const stepErrors = {}
    switch (stepIndex) {
      case 0: {
        const val = typeof formData.land_size === 'string' ? parseFormattedNumber(formData.land_size) : formData.land_size
        if (!val) stepErrors.land_size = VALIDATION.land_size.messages.required
        else if (val < VALIDATION.land_size.min) stepErrors.land_size = VALIDATION.land_size.messages.min
        else if (val > VALIDATION.land_size.max) stepErrors.land_size = VALIDATION.land_size.messages.max
        break
      }
      case 1: {
        const val = typeof formData.budget === 'string' ? parseFormattedNumber(formData.budget) : formData.budget
        if (!val) stepErrors.budget = VALIDATION.budget.messages.required
        else if (val < VALIDATION.budget.min) stepErrors.budget = VALIDATION.budget.messages.min
        else if (val > VALIDATION.budget.max) stepErrors.budget = VALIDATION.budget.messages.max
        break
      }
      case 2: {
        if (formData.floors === null || formData.floors === undefined) stepErrors.floors = VALIDATION.floors.messages.required
        break
      }
      case 3: {
        const val = typeof formData.family_size === 'string' ? parseFormattedNumber(formData.family_size) : formData.family_size
        if (!val) stepErrors.family_size = VALIDATION.family_size.messages.required
        else if (val < VALIDATION.family_size.min) stepErrors.family_size = VALIDATION.family_size.messages.min
        else if (val > VALIDATION.family_size.max) stepErrors.family_size = VALIDATION.family_size.messages.max
        break
      }
    }
    setErrors(stepErrors)
    return Object.keys(stepErrors).length === 0
  }, [formData])

  const goNext = useCallback(() => {
    if (currentStep < STEPS.length - 1 && validateStep(currentStep)) setCurrentStep(prev => prev + 1)
  }, [currentStep, validateStep])

  const goBack = useCallback(() => {
    if (currentStep > 0) { setCurrentStep(prev => prev - 1); setErrors({}) }
  }, [currentStep])

  const goToStep = useCallback((step) => { setCurrentStep(step); setErrors({}) }, [])

  const buildPayload = useCallback(() => ({
    land_size: typeof formData.land_size === 'string' ? parseFormattedNumber(formData.land_size) : formData.land_size,
    budget: typeof formData.budget === 'string' ? parseFormattedNumber(formData.budget) : formData.budget,
    floors: formData.floors,
    family_size: typeof formData.family_size === 'string' ? parseFormattedNumber(formData.family_size) : formData.family_size,
  }), [formData])

  const handleSubmit = useCallback(async () => {
    setStatus('loading')
    setErrorMessage('')
    setPlanData(null)
    const payload = buildPayload()
    try {
      const response = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}))
        throw new Error(errorData.message || `Erreur serveur (${response.status})`)
      }
      const result = await response.json()
      setPlanData(result.data)
      setStatus('success')
    } catch (err) {
      setStatus('error')
      setErrorMessage(
        err.message === 'Failed to fetch'
          ? 'Impossible de contacter le serveur. Vérifiez que le backend est démarré sur localhost:8000.'
          : err.message || 'Une erreur inattendue est survenue.'
      )
    }
  }, [buildPayload])

  const startNewProject = useCallback(() => {
    setFormData({ land_size: '', budget: '', floors: null, family_size: '' })
    setCurrentStep(0)
    setStatus(null)
    setErrorMessage('')
    setPlanData(null)
  }, [])

  const dismissError = useCallback(() => { setStatus(null); setErrorMessage('') }, [])

  const landValue = typeof formData.land_size === 'string' ? parseFormattedNumber(formData.land_size) : formData.land_size
  const budgetValue = typeof formData.budget === 'string' ? parseFormattedNumber(formData.budget) : formData.budget
  const familyValue = typeof formData.family_size === 'string' ? parseFormattedNumber(formData.family_size) : formData.family_size
  const floorLabel = FLOOR_OPTIONS.find(o => o.value === formData.floors)
  const progressPercent = (currentStep / (STEPS.length - 1)) * 100

  if (status === 'success' && planData) {
    return <ResultsScreen planData={planData} userBudget={budgetValue} onNewProject={startNewProject} />
  }

  /* ════════════════════════════════════════════════
     RENDER
     ════════════════════════════════════════════════ */
  return (
    <>
      {/* ── Sticky Header ── */}
      <header className="sticky top-0 z-50 bg-bg/90 backdrop-blur-md px-5 py-4 flex items-center justify-between border-b border-border-light">
        <h1 className="text-xl font-bold tracking-tight text-primary">
          BINAA
        </h1>
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-muted uppercase tracking-wider">Étape</span>
          <span className="text-sm font-bold text-primary">
            {currentStep + 1}/{STEPS.length}
          </span>
        </div>
      </header>

      {/* ── Progress Bar ── */}
      <div className="h-[3px] w-full bg-border-light">
        <div
          className="h-full bg-primary rounded-r-full transition-all duration-500"
          style={{ width: `${progressPercent}%` }}
        />
      </div>

      {/* ── Main ── */}
      <main className="flex-1 px-5 pt-6 pb-8 flex flex-col max-w-lg mx-auto w-full">

        {/* ═══ STEP 1 — Land Size ═══ */}
        {currentStep === 0 && (
          <section className="flex flex-col flex-1 animate-step-in" key="step-land">
            <div className="mb-6">
              <h2 className="text-2xl font-bold text-text tracking-tight">
                Superficie du terrain
              </h2>
              <p className="text-sm text-muted mt-1.5 leading-relaxed">
                Entrez la taille de votre terrain en mètres carrés.
              </p>
            </div>

            <SectionLabel>Surface totale (m²)</SectionLabel>
            <input
              id="land_size"
              className={`input-field ${errors.land_size ? 'has-error' : ''}`}
              type="text"
              inputMode="numeric"
              placeholder="Ex: 200"
              value={formData.land_size}
              onChange={(e) => updateField('land_size', e.target.value.replace(/[^\d\s]/g, ''))}
              onKeyDown={(e) => e.key === 'Enter' && goNext()}
              autoFocus
            />
            <ErrorMsg message={errors.land_size} />

            {landValue > 0 && (
              <div className="mt-4 p-4 bg-card border border-border rounded-xl">
                <div className="flex justify-between items-center">
                  <span className="text-sm font-medium text-muted">Surface totale</span>
                  <span className="text-xl font-bold text-primary">
                    {formatNumber(landValue)} m²
                  </span>
                </div>
                <Hint>Conseil : Un terrain typique en Algérie fait entre 150 et 400 m².</Hint>
              </div>
            )}

            <div className="mt-auto pt-8">
              <button className="btn-primary" onClick={goNext} type="button">
                Continuer
                <span className="material-symbols-outlined text-xl">arrow_forward</span>
              </button>
            </div>
          </section>
        )}

        {/* ═══ STEP 2 — Budget ═══ */}
        {currentStep === 1 && (
          <section className="flex flex-col flex-1 animate-step-in" key="step-budget">
            <div className="mb-6">
              <h2 className="text-2xl font-bold text-text tracking-tight">
                Budget de construction
              </h2>
              <p className="text-sm text-muted mt-1.5 leading-relaxed">
                Indiquez votre budget total en Dinars Algériens.
              </p>
            </div>

            <SectionLabel>Budget (DA — Dinars Algériens)</SectionLabel>
            <input
              id="budget"
              className={`input-field ${errors.budget ? 'has-error' : ''}`}
              type="text"
              inputMode="numeric"
              placeholder="Ex: 15 000 000"
              value={formData.budget}
              onChange={(e) => {
                const digits = e.target.value.replace(/\D/g, '')
                updateField('budget', digits ? formatNumber(parseInt(digits, 10)) : '')
              }}
              onKeyDown={(e) => e.key === 'Enter' && goNext()}
              autoFocus
            />
            <ErrorMsg message={errors.budget} />

            {budgetValue > 0 && (
              <div className="mt-4 p-4 bg-primary rounded-xl text-white">
                <p className="text-xs font-semibold text-accent-light uppercase tracking-wider mb-1">Interprétation</p>
                <p className="text-sm opacity-90 leading-relaxed">
                  {budgetValue < 5_000_000
                    ? 'Budget serré — plan optimisé avec finitions économiques.'
                    : budgetValue < 15_000_000
                    ? 'Budget modéré — maison standard avec bonnes finitions.'
                    : budgetValue < 30_000_000
                    ? 'Bon budget — maison spacieuse avec finitions de qualité.'
                    : 'Budget confortable — maison premium avec prestations haut de gamme.'}
                </p>
              </div>
            )}

            {!errors.budget && (
              <Hint>Budget moyen : 10 000 000 à 30 000 000 DA</Hint>
            )}

            <div className="mt-auto pt-8 flex gap-3">
              <button className="btn-secondary px-5" onClick={goBack} type="button">
                <span className="material-symbols-outlined">arrow_back</span>
              </button>
              <button className="btn-primary flex-1" onClick={goNext} type="button">
                Continuer
                <span className="material-symbols-outlined text-xl">arrow_forward</span>
              </button>
            </div>
          </section>
        )}

        {/* ═══ STEP 3 — Floors ═══ */}
        {currentStep === 2 && (
          <section className="flex flex-col flex-1 animate-step-in" key="step-floors">
            <div className="mb-6">
              <h2 className="text-2xl font-bold text-text tracking-tight">
                Type de construction
              </h2>
              <p className="text-sm text-muted mt-1.5 leading-relaxed">
                Combien d'étages souhaitez-vous ?
              </p>
            </div>

            <div className="space-y-3">
              {FLOOR_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  className={`w-full p-4 bg-card rounded-xl flex items-center gap-4 transition-all active:scale-[0.98] border ${
                    formData.floors === option.value
                      ? 'border-primary shadow-md ring-1 ring-primary/15'
                      : 'border-border hover:border-muted'
                  }`}
                  onClick={() => updateField('floors', option.value)}
                >
                  <div className={`w-12 h-12 rounded-lg flex items-center justify-center transition-colors ${
                    formData.floors === option.value
                      ? 'bg-primary/10 text-primary'
                      : 'bg-card-alt text-muted'
                  }`}>
                    <span className="material-symbols-outlined">{option.icon}</span>
                  </div>
                  <div className="text-left flex-1">
                    <div className="font-bold text-text">{option.label}</div>
                    <div className="text-xs text-muted">{option.subtitle}</div>
                  </div>
                  {formData.floors === option.value && (
                    <span className="material-symbols-outlined text-primary filled">check_circle</span>
                  )}
                </button>
              ))}
            </div>
            <ErrorMsg message={errors.floors} />

            <div className="mt-auto pt-8 flex gap-3">
              <button className="btn-secondary px-5" onClick={goBack} type="button">
                <span className="material-symbols-outlined">arrow_back</span>
              </button>
              <button className="btn-primary flex-1" onClick={goNext} type="button">
                Continuer
                <span className="material-symbols-outlined text-xl">arrow_forward</span>
              </button>
            </div>
          </section>
        )}

        {/* ═══ STEP 4 — Family Size ═══ */}
        {currentStep === 3 && (
          <section className="flex flex-col flex-1 animate-step-in" key="step-family">
            <div className="mb-6">
              <h2 className="text-2xl font-bold text-text tracking-tight">
                Taille de la famille
              </h2>
              <p className="text-sm text-muted mt-1.5 leading-relaxed">
                Combien de personnes vivront dans cette maison ?
              </p>
            </div>

            <SectionLabel>Nombre de membres</SectionLabel>
            <input
              id="family_size"
              className={`input-field ${errors.family_size ? 'has-error' : ''}`}
              type="text"
              inputMode="numeric"
              placeholder="Ex: 5"
              value={formData.family_size}
              onChange={(e) => updateField('family_size', e.target.value.replace(/\D/g, ''))}
              onKeyDown={(e) => e.key === 'Enter' && goNext()}
              autoFocus
            />
            <ErrorMsg message={errors.family_size} />

            {!errors.family_size && (
              <Hint>Incluez tous les membres : parents, enfants, grands-parents</Hint>
            )}

            <div className="mt-auto pt-8 flex gap-3">
              <button className="btn-secondary px-5" onClick={goBack} type="button">
                <span className="material-symbols-outlined">arrow_back</span>
              </button>
              <button className="btn-primary flex-1" onClick={goNext} type="button">
                Continuer
                <span className="material-symbols-outlined text-xl">arrow_forward</span>
              </button>
            </div>
          </section>
        )}

        {/* ═══ STEP 5 — Summary ═══ */}
        {currentStep === 4 && (
          <section className="flex flex-col flex-1 animate-step-in" key="step-summary">
            <div className="mb-6">
              <h2 className="text-2xl font-bold text-text tracking-tight">
                Récapitulatif
              </h2>
              <p className="text-sm text-muted mt-1.5 leading-relaxed">
                Vérifiez vos informations, puis lancez le calcul.
              </p>
            </div>

            <div className="space-y-3">
              {/* Land */}
              <div className="bg-card border border-border rounded-xl p-4 flex justify-between items-center">
                <div>
                  <div className="text-[10px] text-muted uppercase tracking-wider font-medium">Terrain</div>
                  <div className="font-bold text-text">{formatNumber(landValue)} m²</div>
                </div>
                <button onClick={() => goToStep(0)} className="text-accent-dark hover:text-primary transition-colors p-1">
                  <span className="material-symbols-outlined text-xl">edit</span>
                </button>
              </div>
              {/* Budget */}
              <div className="bg-card border border-border rounded-xl p-4 flex justify-between items-center">
                <div>
                  <div className="text-[10px] text-muted uppercase tracking-wider font-medium">Budget</div>
                  <div className="font-bold text-text">{formatNumber(budgetValue)} DA</div>
                </div>
                <button onClick={() => goToStep(1)} className="text-accent-dark hover:text-primary transition-colors p-1">
                  <span className="material-symbols-outlined text-xl">edit</span>
                </button>
              </div>
              {/* Floors */}
              <div className="bg-card border border-border rounded-xl p-4 flex justify-between items-center">
                <div>
                  <div className="text-[10px] text-muted uppercase tracking-wider font-medium">Étages</div>
                  <div className="font-bold text-text">
                    {floorLabel ? `${floorLabel.label} — ${floorLabel.description}` : '—'}
                  </div>
                </div>
                <button onClick={() => goToStep(2)} className="text-accent-dark hover:text-primary transition-colors p-1">
                  <span className="material-symbols-outlined text-xl">edit</span>
                </button>
              </div>
              {/* Family */}
              <div className="bg-card border border-border rounded-xl p-4 flex justify-between items-center">
                <div>
                  <div className="text-[10px] text-muted uppercase tracking-wider font-medium">Famille</div>
                  <div className="font-bold text-text">{familyValue} membres</div>
                </div>
                <button onClick={() => goToStep(3)} className="text-accent-dark hover:text-primary transition-colors p-1">
                  <span className="material-symbols-outlined text-xl">edit</span>
                </button>
              </div>
            </div>

            <div className="mt-auto pt-8 flex gap-3">
              <button className="btn-secondary px-5" onClick={goBack} type="button">
                <span className="material-symbols-outlined">arrow_back</span>
              </button>
              <button className="btn-primary flex-1 animate-pulse-glow" onClick={handleSubmit} type="button">
                Calculer mon estimation
              </button>
            </div>
          </section>
        )}
      </main>

      {/* ── Footer ── */}
      <footer className="px-6 pb-6 flex flex-col items-center gap-1">
        <p className="text-[10px] uppercase tracking-widest text-center text-muted">
          Données vérifiées par des professionnels agréés | 2026
        </p>
        <div className="flex gap-4">
          <span className="text-[10px] uppercase tracking-widest text-muted hover:text-primary cursor-pointer transition-colors">Security</span>
          <span className="text-[10px] uppercase tracking-widest text-muted hover:text-primary cursor-pointer transition-colors">Terms</span>
        </div>
      </footer>

      {/* ── Overlays ── */}
      {(status === 'loading' || status === 'error') && (
        <div className="status-overlay">
          {status === 'loading' && (
            <div className="bg-card border border-border rounded-xl p-10 text-center max-w-sm w-[90%] shadow-lg animate-scale-in">
              <div className="spinner" />
              <h3 className="text-lg font-bold text-primary mb-2">Génération en cours...</h3>
              <p className="text-sm text-muted">
                Nous concevons votre plan de maison. Cela peut prendre quelques secondes.
              </p>
            </div>
          )}
          {status === 'error' && (
            <div className="bg-card border border-danger/20 rounded-xl p-10 text-center max-w-sm w-[90%] shadow-lg animate-scale-in">
              <div className="text-4xl mb-4">
                <span className="material-symbols-outlined text-danger" style={{ fontSize: '48px' }}>error</span>
              </div>
              <h3 className="text-lg font-bold text-danger mb-2">Erreur de génération</h3>
              <p className="text-sm text-muted mb-6">{errorMessage}</p>
              <button className="btn-secondary" onClick={dismissError}>Réessayer</button>
            </div>
          )}
        </div>
      )}
    </>
  )
}
