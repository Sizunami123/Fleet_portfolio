import { useCallback, useEffect, useRef, useState } from 'react'
import type { CSSProperties, FormEvent, ReactElement } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Droplets,
  Eye,
  EyeOff,
  ExternalLink,
  FileText,
  Globe2,
  HandHeart,
  Leaf,
  Minus,
  Play,
  Plus,
  RadioTower,
  RefreshCw,
  ShieldCheck,
  Ship,
  Trophy,
  Users,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import './App.css'
import reportHeroShipUrl from './assets/report-hero-workshop-final.png'
import { api, getApiShareQuery } from './api'
import { ShippingBackground } from './ShippingBackground'
import {
  DEFAULT_ORDER_UNITS,
  ORDER_UNIT_TOTAL,
  SHIP_TYPES,
  currentFleetMixForRound,
  estimateFleetOutlook,
  canonicalPortfolioRowToOrderUnits,
  orderUnitsToCanonicalPortfolioRow,
  totalOrderUnits,
  type FleetMix,
  type OrderUnits,
  type ShipProfileRating,
  type ShipType,
  type ShipTypeId,
} from './decisionConfig'
import { useCopy } from './i18n'
import { useLocale } from './localeContext'
import { LanguageSwitcher } from './LocaleProvider'
import type {
  ActiveSession,
  AnnualResult,
  GfsPolicyOption,
  GfsRule,
  GfsScenarioId,
  Language,
  Participant,
  SimulationResult,
  WorkshopGroup,
  WorkshopState,
} from './types'

const POLL_MS = 2000
const FLEET_VISUAL_COLUMNS = 8
const FLEET_VISUAL_ROWS = 5
const FLEET_VISUAL_ICON_COUNT = FLEET_VISUAL_COLUMNS * FLEET_VISUAL_ROWS
const FULL_YEAR_DOMAIN: [number, number] = [2026, 2050]
const FULL_YEAR_TICKS = [2026, 2030, 2040, 2050]
const GFS_BASELINE = 93.3
const CHART_MARGIN = { top: 8, right: 22, bottom: 8, left: 2 }
const SHIP_CHART_LABELS = {
  vlsfo: 'Very low sulfur fuel oil',
  lng: 'Liquefied natural gas',
  methanol: 'Methanol',
  ammonia: 'Ammonia',
} as const
const SHIP_PROFILE_METRICS = [
  {
    key: 'fuelPrice',
    label: 'Fuel price',
    getRating: (ratings: (typeof SHIP_TYPES)[number]['profileRatings']) =>
      invertRating(ratings.fuelAffordability),
    impact: 'cost' as const,
    display: 'bar' as const,
  },
  {
    key: 'vesselPrice',
    label: 'Vessel price',
    getRating: (ratings: (typeof SHIP_TYPES)[number]['profileRatings']) =>
      invertRating(ratings.purchaseAffordability),
    impact: 'cost' as const,
    display: 'bar' as const,
  },
  {
    key: 'taxPayment',
    label: 'Tax payment',
    getRating: (ratings: (typeof SHIP_TYPES)[number]['profileRatings']) =>
      invertRating(ratings.lowCarbonPerformance),
    impact: 'cost' as const,
    display: 'bar' as const,
  },
  {
    key: 'costStability',
    label: 'Cost stability',
    getRating: (ratings: (typeof SHIP_TYPES)[number]['profileRatings']) => ratings.costStability,
    impact: 'benefit' as const,
    display: 'sparkline' as const,
  },
] as const

const PROFILE_RATING_LABELS = ['', 'Very Low', 'Low', 'Medium', 'High', 'Very High'] as const
const PROFILE_RATING_IMPACT_COLORS = {
  positive: '#55d46a',
  neutral: '#b88722',
  negative: '#a6543f',
} as const

function humanizeError(err: unknown, context: 'join' | 'participant' | 'presenter' | 'action' = 'action') {
  const raw = (err instanceof Error ? err.message : String(err)).replace(/^Error:\s*/i, '').trim()
  if (!raw) return 'Something went wrong. Please try again.'

  if (/failed to fetch|networkerror|load failed/i.test(raw)) {
    return 'Cannot reach the workshop server. Check that the backend is running, then try again.'
  }

  if (/not found/i.test(raw)) {
    if (context === 'join' || context === 'participant') {
      return 'This room was not found. Check the six-character session code or ask the presenter for a new link.'
    }
    return 'This room is no longer available. Create or select another room.'
  }

  if (/already exists|unique|username is already/i.test(raw)) {
    return 'That username is already in this room. Please choose a different username.'
  }

  if (/participant is not in this session/i.test(raw)) {
    return 'Your participant entry no longer matches this room. Please refresh and join again.'
  }

  if (/joining is closed/i.test(raw)) {
    return 'Joining is closed because the workshop has already started. Ask the presenter before trying again.'
  }

  return raw
}

function invertRating(rating: ShipProfileRating) {
  return (6 - rating) as ShipProfileRating
}

function getCostFactorImpactColor(rating: ShipProfileRating) {
  if (rating <= 2) return PROFILE_RATING_IMPACT_COLORS.positive
  if (rating === 3) return PROFILE_RATING_IMPACT_COLORS.neutral
  return PROFILE_RATING_IMPACT_COLORS.negative
}

type ParticipantViewId = 'rules' | 'fleet' | 'results' | 'report'

const PARTICIPANT_VIEWS: Array<{
  id: ParticipantViewId
  label: string
  description: string
}> = [
  {
    id: 'rules',
    label: 'Environmental Regulation',
    description: 'Regulation decisions',
  },
  {
    id: 'fleet',
    label: 'Fleet Strategy',
    description: 'Vessel orders',
  },
  {
    id: 'results',
    label: 'Results',
    description: 'Leaderboard and charts',
  },
  {
    id: 'report',
    label: 'Report',
    description: 'Emissions analysis',
  },
]

function App() {
  const [path, setPath] = useState(window.location.pathname)

  useEffect(() => {
    const onPop = () => setPath(window.location.pathname)
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  const page = path.startsWith('/presenter')
    ? <PresenterPage />
    : path.startsWith('/join/')
      ? <ParticipantPage code={path.split('/')[2]?.toUpperCase() ?? ''} />
      : <LandingPage />
  return <><header className="locale-toolbar"><LanguageSwitcher /></header>{page}</>
}

function LandingPage() {
  const { tr } = useLocale()
  const [joinCode, setJoinCode] = useState('')
  const [username, setUsername] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [rooms, setRooms] = useState<ActiveSession[]>([])
  const [roomsLoading, setRoomsLoading] = useState(true)

  const normalizedCode = joinCode.trim().toUpperCase()
  const normalizedName = username.trim()

  useEffect(() => {
    let active = true
    api
      .listSessions()
      .then((items) => {
        if (active) setRooms(items)
      })
      .catch(() => {
        if (active) setRooms([])
      })
      .finally(() => {
        if (active) setRoomsLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const joinSession = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!normalizedCode || !normalizedName || loading) return

    setLoading(true)
    setError(null)
    try {
      const response = await api.joinSession(normalizedCode, normalizedName)
      window.localStorage.setItem(
        `fleet-participant-${normalizedCode}`,
        JSON.stringify(response.participant),
    )
      navigate(`/join/${normalizedCode}`)
    } catch (err) {
      setError(humanizeError(err, 'join'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="landing">
      <ShippingBackground />
      <section className="landing-content" aria-labelledby="landing-title">
        <div className="landing-copy">
          <div className="landing-kicker">
            <Ship size={17} />{tr("International Workshop")}</div>
          <h1 id="landing-title">Fleet Futures</h1>
          <p className="landing-theme">{tr("Navigate the transition. Shape the fleet of 2050.")}</p>
          <p className="landing-summary">{tr("A multiplayer shipping transition game where fleet decisions respond to group-selected environmental regulation pathways.")}</p>
        </div>

        <form className="landing-join-panel" onSubmit={joinSession}>
          <label>
            <span>{tr("Session Code")}</span>
            <input
              value={joinCode}
              onChange={(event) => setJoinCode(event.target.value.toUpperCase().replace(/\s/g, ''))}
              placeholder={tr("e.g. D71DDE")}
              autoComplete="off"
              inputMode="text"
            />
          </label>
          <label>
            <span>{tr("Username")}</span>
            <input
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              placeholder={tr("Your workshop name")}
              autoComplete="name"
            />
          </label>
          {error && <p className="landing-error">{tr(error)}</p>}
          <button className="landing-primary" disabled={!normalizedCode || !normalizedName || loading}>
            {loading ? tr("Joining...") : tr("Join Workshop")}
            <ArrowRight size={18} />
          </button>
          <div className="landing-room-list" aria-label={tr("Active workshop rooms")}>
            <div className="landing-room-list__header">
              <span>{tr("Active Rooms")}</span>
              <small>{roomsLoading ? tr("Loading") : tr('{count} open', { count: rooms.length })}</small>
            </div>
            {rooms.length > 0 ? (
              <div className="landing-room-list__items">
                {rooms.map((room) => (
                  <button
                    className="landing-room"
                    key={room.id}
                    type="button"
                    onClick={() => setJoinCode(room.code)}
                  >
                    <strong>{room.code}</strong>
                    <span>{room.title}</span>
                    <em>
                      {room.current_round ? tr('Round {year}', { year: room.current_round }) : tr("Lobby")} ·{' '}
                      {tr('{count} joined', { count: room.participant_count })}</em>
                  </button>
                ))}
              </div>
            ) : (
              <p className="landing-room-empty">
                {roomsLoading ? tr("Looking for active rooms...") : tr("No active rooms yet.")}
              </p>
            )}
          </div>
        </form>
      </section>
      <p className="landing-footnote">{tr("Sustainable maritime strategy workshop")}</p>
    </main>
  )
}

function PresenterPage() {
  const { tr } = useLocale()
  const { language, setLanguage } = useLocale()
  const t = useCopy(language)
  const [sessionId, setSessionId] = useState<number | null>(() => {
    const match = window.location.pathname.match(/\/presenter\/(\d+)/)
    return match ? Number(match[1]) : null
  })
  const [state, setState] = useState<WorkshopState | null>(null)
  const [title, setTitle] = useState('Fleet Portfolio Workshop')
  const [seedInput, setSeedInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [presenterRooms, setPresenterRooms] = useState<ActiveSession[]>([])
  const [roomsLoading, setRoomsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadPresenterRooms = useCallback(async () => {
    setRoomsLoading(true)
    try {
      setPresenterRooms(await api.listPresenterSessions())
    } catch {
      setPresenterRooms([])
    } finally {
      setRoomsLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    const load = async () => {
      try {
        const rooms = await api.listPresenterSessions()
        if (active) setPresenterRooms(rooms)
      } catch {
        if (active) setPresenterRooms([])
      } finally {
        if (active) setRoomsLoading(false)
      }
    }
    load()
    const timer = window.setInterval(load, POLL_MS)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    if (!sessionId) return
    let active = true
    const load = async () => {
      try {
        const next = await api.getPresenterState(sessionId)
        if (active) {
          setState(next)
        }
      } catch (err) {
        if (active) setError(humanizeError(err, 'presenter'))
      }
    }
    load()
    const timer = window.setInterval(load, POLL_MS)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [sessionId])

  const createSession = async () => {
    const trimmedSeed = seedInput.trim()
    const parsedSeed = trimmedSeed ? Number(trimmedSeed) : null
    if (
      trimmedSeed &&
      (!Number.isInteger(parsedSeed) || parsedSeed === null || parsedSeed < 1 || parsedSeed > 2_147_483_647)
    ) {
      setError("Simulation seed must be a whole number from 1 to 2147483647.")
      return
    }

    setLoading(true)
    setError(null)
    try {
      const session = await api.createSession({ title, language, simulation_seed: parsedSeed })
      setSessionId(session.id)
      void loadPresenterRooms()
      navigate(`/presenter/${session.id}`)
    } catch (err) {
      setError(humanizeError(err, 'presenter'))
    } finally {
      setLoading(false)
    }
  }

  const createNewSession = async () => {
    if (loading) return
    setLoading(true)
    setError(null)
    try {
      const session = await api.createSession({
        title: state?.session.title ?? title,
        language,
        simulation_seed: null,
      })
      setSessionId(session.id)
      setState(null)
      void loadPresenterRooms()
      navigate(`/presenter/${session.id}`)
    } catch (err) {
      setError(humanizeError(err, 'presenter'))
    } finally {
      setLoading(false)
    }
  }

  const clearCurrentSession = async () => {
    if (!sessionId || loading) return
    const shouldDelete = window.confirm(
      tr('Clear room {code}? This removes participants, submissions, and results.', { code: state?.session.code ?? sessionId }),
    )
    if (!shouldDelete) return

    setLoading(true)
    setError(null)
    try {
      await api.deleteSession(sessionId)
      setSessionId(null)
      setState(null)
      void loadPresenterRooms()
      navigate('/presenter')
    } catch (err) {
      setError(humanizeError(err, 'presenter'))
    } finally {
      setLoading(false)
    }
  }

  const runAction = async (action: () => Promise<WorkshopState>) => {
    if (!sessionId) return
    setLoading(true)
    setError(null)
    try {
      setState(await action())
    } catch (err) {
      setError(humanizeError(err, 'action'))
    } finally {
      setLoading(false)
    }
  }

  const selectRoom = (room: ActiveSession) => {
    if (room.id === sessionId) return
    setSessionId(room.id)
    setState(null)
    setError(null)
    navigate(`/presenter/${room.id}`)
  }

  const clearAllRooms = async () => {
    if (loading || presenterRooms.length === 0) return
    const shouldDelete = window.confirm(
      tr('Clear all {count} rooms? This removes every room, participant, submission, and result.', { count: presenterRooms.length }),
    )
    if (!shouldDelete) return

    setLoading(true)
    setError(null)
    try {
      await api.deleteAllSessions()
      setSessionId(null)
      setState(null)
      setPresenterRooms([])
      navigate('/presenter')
    } catch (err) {
      setError(humanizeError(err, 'presenter'))
    } finally {
      setLoading(false)
      void loadPresenterRooms()
    }
  }

  if (!sessionId || !state) {
    return (
      <main className="shell presenter-grid presenter-start-layout">
        <section className="control-panel start-card">
          <div className="badge">
            <RadioTower size={16} /> {t('presenter')}
          </div>
          <h1>{t('createSession')}</h1>
          <label>
            {t('sessionTitle')}
            <input value={title} onChange={(event) => setTitle(event.target.value)} />
          </label>
          <label>{tr("Language")}<select value={language} onChange={(event) => setLanguage(event.target.value as Language)}>
              <option value="en">English</option>
              <option value="ja">日本語</option>
            </select>
          </label>
          <label>{tr("Simulation seed")}<span className="muted">{tr("(optional)")}</span>
            <input
              inputMode="numeric"
              pattern="[0-9]*"
              placeholder={tr("Default 996 if blank")}
              value={seedInput}
              onChange={(event) => setSeedInput(event.target.value.replace(/\D/g, ''))}
            />
          </label>
          <button className="primary" onClick={createSession} disabled={loading}>
            {loading ? tr("Creating...") : t('createSession')}
          </button>
          {error && <p className="error">{tr(error)}</p>}
        </section>
        <PresenterRoomManager
          rooms={presenterRooms}
          currentSessionId={sessionId}
          loading={roomsLoading || loading}
          onSelect={selectRoom}
          onRefresh={loadPresenterRooms}
          onClearAll={clearAllRooms}
        />
      </main>
    )
  }

  const apiShareQuery = getApiShareQuery()
  const joinUrl = `${window.location.origin}/join/${state.session.code}${
    apiShareQuery ? `?${apiShareQuery}` : ''
  }`
  const resultsPublic = Boolean(state.session.results_public)
  const reportPublic = Boolean(state.session.report_public)
  const reportEmissionsPublic = Boolean(state.session.report_emissions_public)
  const progressRatio =
    state.progress.total > 0 ? Math.round((state.progress.submitted / state.progress.total) * 100) : 0
  const canAdjustDebugParticipants =
    state.session.status === 'lobby' && state.session.current_round === null && state.results.length === 0
  const debugParticipantCount = state.participants.filter((participant) => participant.is_debug).length
  const nextOpenRound = getNextOpenRound(state.session.status, state.session.current_round)
  const unassignedParticipantCount = state.participants.filter((participant) => !participant.group_id).length
  const setupBlockerMessage = !state.participants.length
    ? tr("Add at least one participant before opening a round")
    : unassignedParticipantCount
      ? tr("Assign every participant to a table before opening a round")
      : ''
  const canRunSimulation =
    state.session.current_round !== null &&
    state.session.status === 'round_locked'
  const gfsPathBlockers =
    state.session.status === 'round_open' && isGfsDiscussionRound(state.session.current_round)
	      ? state.groups.flatMap((group) => {
	          const members = state.participants.filter(
	            (participant) => participant.group_id === group.id && !participant.is_debug,
	          )
	          if (members.length === 0) return []
	          const rule = state.gfs_rules.find(
            (item) =>
              item.group_id === group.id &&
              item.round_year === state.session.current_round,
          )
          if (rule?.status === 'approved') return []
          return [{
            groupName: group.name,
	            voteCount: rule?.accept_count ?? 0,
	            threshold: approvalThreshold(members.length),
            hasProposal: Boolean(rule),
          }]
        })
      : []
  const submissionBlockerMessage =
    state.session.status === 'round_open' && state.progress.submitted < state.progress.total
      ? tr('{count} participant(s) still need to submit strategy', { count: state.progress.total - state.progress.submitted })
      : ''
  const canLockRound =
    state.session.status === 'round_open' &&
    !submissionBlockerMessage &&
    gfsPathBlockers.length === 0

  return (
    <main className="shell presenter-layout">
      <section className="topbar">
        <div>
          <div className="badge">
            <RadioTower size={16} /> {t('presenter')}
          </div>
          <h1>{state.session.title}</h1>
        </div>

      </section>

      <section className="control-panel session-card">
        <div>
          <span className="label">{t('joinCode')}</span>
          <strong className="session-code">{state.session.code}</strong>
          <p className="muted">{joinUrl}</p>
          <p className="muted">{tr("Simulation seed:")}{' '}{state.session.simulation_seed ?? 996}</p>
        </div>
        <QRCodeSVG value={joinUrl} size={118} />
        <div className="room-management-actions">
          <button className="ghost" onClick={() => navigator.clipboard?.writeText(joinUrl)}>
            {t('copyLink')}
          </button>
          <button className="ghost" onClick={createNewSession} disabled={loading}>{tr("New room")}</button>
          <button className="danger-ghost" onClick={clearCurrentSession} disabled={loading}>{tr("Clear room")}</button>
        </div>
      </section>

      <PresenterRoomManager
        rooms={presenterRooms}
        currentSessionId={state.session.id}
        loading={roomsLoading || loading}
        onSelect={selectRoom}
        onRefresh={loadPresenterRooms}
        onClearAll={clearAllRooms}
      />

      <section className="control-panel round-card">
        <div className="panel-heading">
          <h2>{t('progress')}</h2>
          <span className={`status-pill ${tr(state.session.status)}`}>{tr(state.session.status)}</span>
        </div>
        <div className="progress-ring" style={{ '--progress': `${progressRatio}%` } as CSSProperties}>
          <strong>{state.progress.submitted}/{state.progress.total}</strong>
          <span>{tr("submitted")}</span>
        </div>
        <div className="debug-participant-control">
          <div>
            <Users size={16} />
            <span>{tr("Debug participants")}</span>
          </div>
          <div className="debug-count-stepper">
            <button
              type="button"
              onClick={() =>
                runAction(() =>
                  api.setDebugParticipantCount(state.session.id, debugParticipantCount - 1),
                )
              }
              disabled={loading || !canAdjustDebugParticipants || debugParticipantCount === 0}
              aria-label={tr("Remove one debug participant")}
              title={tr("Remove one debug participant")}
            >
              <Minus size={16} />
            </button>
            <strong>{debugParticipantCount} / 9</strong>
            <button
              type="button"
              onClick={() =>
                runAction(() =>
                  api.setDebugParticipantCount(state.session.id, debugParticipantCount + 1),
                )
              }
              disabled={
                loading ||
                !canAdjustDebugParticipants ||
                debugParticipantCount === 9 ||
                state.participants.length >= 20
              }
              aria-label={tr("Add one debug participant")}
              title={tr("Add the next fixed debug participant")}
            >
              <Plus size={16} />
            </button>
          </div>
        </div>
        <div className="round-buttons">
          {state.round_years.map((year) => (
            <button
              key={year}
              className={state.session.current_round === year ? 'active-round' : ''}
              onClick={() => runAction(() => api.openRound(state.session.id, year))}
              disabled={loading || year !== nextOpenRound || Boolean(setupBlockerMessage)}
              title={
                setupBlockerMessage
                  ? setupBlockerMessage
                  : year === nextOpenRound
                  ? tr('Open Round {year}', { year })
                  : nextOpenRound
                    ? tr('Open Round {year} next', { year: nextOpenRound })
                    : tr("No further rounds can be opened now")
              }
            >
              {t('openRound')} {year}
            </button>
          ))}
        </div>
        {setupBlockerMessage && (
          <p className="muted setup-hint">{setupBlockerMessage}.</p>
        )}
        {submissionBlockerMessage && (
          <div className="round-blocker" role="alert">
            <AlertTriangle size={20} />
            <div>
              <strong>{tr("Round cannot be locked")}</strong>
              <span>{submissionBlockerMessage}.</span>
            </div>
          </div>
        )}
        {gfsPathBlockers.length > 0 && (
          <div className="round-blocker" role="alert">
            <AlertTriangle size={20} />
            <div>
              <strong>{tr("Round cannot be locked")}</strong>
              <span>{tr("Regulation pathway pending:")}{' '}{gfsPathBlockers.map((blocker) =>
                  blocker.hasProposal
                    ? tr('{group} ({votes}/{total} votes)', { group: blocker.groupName, votes: blocker.voteCount, total: blocker.threshold })
                    : tr('{group} (not proposed)', { group: blocker.groupName }),
                ).join(', ')}
              </span>
            </div>
          </div>
        )}
        <div className="action-row">
          <button
            onClick={() => runAction(() => api.lockRound(state.session.id))}
            disabled={loading || !canLockRound}
            title={
              canLockRound
                ? tr("Lock the current round")
                : submissionBlockerMessage
                  ? submissionBlockerMessage
                  : gfsPathBlockers.length
                  ? tr("Every group must approve a regulation pathway first")
                  : tr("Open a round before locking")
            }
          >
            {t('lockRound')}
          </button>
          <button
            className="primary"
            onClick={() => runAction(() => api.simulate(state.session.id))}
            disabled={loading || !canRunSimulation}
            title={canRunSimulation ? tr("Run the current locked stage") : tr("Lock the current round before simulation")}
          >
            <Play size={16} /> {t('runSimulation')}
          </button>
        </div>
        <button
          className={`toggle ${resultsPublic ? 'on' : ''}`}
          onClick={() => runAction(() => api.setResultsPublic(state.session.id, !resultsPublic))}
        >
          {resultsPublic ? <Eye size={16} /> : <EyeOff size={16} />}
          {resultsPublic ? t('publicRanking') : t('hiddenRanking')}
        </button>
        <button
          className={`toggle ${reportPublic ? 'on' : ''}`}
          onClick={() => runAction(() => api.setReportPublic(state.session.id, !reportPublic))}
        >
          {reportPublic ? <Eye size={16} /> : <EyeOff size={16} />}
          {reportPublic ? tr("Report open") : tr("Report locked")}
        </button>
        <button
          className={`toggle ${reportEmissionsPublic ? 'on' : ''}`}
          onClick={() =>
            runAction(() =>
              api.setReportEmissionsPublic(state.session.id, !reportEmissionsPublic),
            )
          }
          disabled={loading || !reportPublic}
          title={reportPublic ? tr("Control the final emissions report section") : tr("Open Report first")}
        >
          {reportEmissionsPublic ? <Eye size={16} /> : <EyeOff size={16} />}
          {reportEmissionsPublic ? tr("Emissions report open") : tr("Emissions report locked")}
        </button>
      </section>

      <section className="control-panel participants-card">
        <div className="panel-heading">
          <h2>{t('participants')}</h2>
          <Users size={20} />
        </div>
        <ParticipantList
          currentRound={state.session.current_round}
          gfsRules={state.gfs_rules}
          policyOptions={state.gfs_policy_options}
          groups={state.groups}
          participants={state.participants}
          submissions={state.submissions.length}
          canManageGroups={canAdjustDebugParticipants}
          onSetGroupCount={(count) => runAction(() => api.setGroupCount(state.session.id, count))}
          onAssignGroup={(participantId, groupId) =>
            runAction(() => api.assignParticipantGroup(state.session.id, participantId, groupId))
          }
        />
      </section>

      <section className="control-panel chart-card wide">
        <div className="panel-heading">
          <h2>{tr("Group Leaderboard")}</h2>
          <Trophy size={20} />
        </div>
        <PresenterGroupLeaderboard
          groups={state.groups}
          participants={state.participants}
          results={state.results}
        />
      </section>

      <section className="control-panel analytics-card full-width">
        <div className="panel-heading">
          <h2>{tr("Participant Result Charts")}</h2>
          <BarChart3 size={20} />
        </div>
        <PresenterResultReview results={state.results} />
      </section>

      {error && <p className="error floating-error">{tr(error)}</p>}
    </main>
  )
}

function PresenterRoomManager({
  rooms,
  currentSessionId,
  loading,
  onSelect,
  onRefresh,
  onClearAll,
}: {
  rooms: ActiveSession[]
  currentSessionId: number | null
  loading: boolean
  onSelect: (room: ActiveSession) => void
  onRefresh: () => void
  onClearAll: () => void
}) {
  const { tr, language } = useLocale()
  return (
    <section className="control-panel presenter-room-manager">
      <div className="panel-heading">
        <div>
          <h2>{tr("Rooms")}</h2>
          <p className="muted">{tr("Manage all workshop rooms from this presenter console.")}</p>
        </div>
        <span className="status-pill">{loading ? tr('loading') : tr('{count} rooms', { count: rooms.length })}</span>
      </div>
      <div className="presenter-room-actions">
        <button className="ghost" type="button" onClick={onRefresh} disabled={loading}>{tr("Refresh")}</button>
        <button className="danger-ghost" type="button" onClick={onClearAll} disabled={loading || rooms.length === 0}>{tr("Clear all rooms")}</button>
      </div>
      {rooms.length > 0 ? (
        <div className="presenter-room-list" aria-label={tr("Presenter room list")}>
          {rooms.map((room) => (
            <button
              className={`presenter-room-item ${room.id === currentSessionId ? 'active' : ''}`}
              key={room.id}
              type="button"
              onClick={() => onSelect(room)}
            >
              <span>
                <strong>{room.code}</strong>
                <em>{room.title}</em>
              </span>
              <span>
                <b>{tr(room.status)}</b>
                <small>
                  {room.current_round ? tr('Round {year}', { year: room.current_round }) : tr("Lobby")} · {tr('{count} joined', { count: room.participant_count })}{typeof room.group_count === 'number' ? tr(' · {count} groups', { count: room.group_count }) : ''}
                </small>
              </span>
              <small>{tr("Updated")}{' '}{formatShortTimestamp(room.updated_at, language)}</small>
            </button>
          ))}
        </div>
      ) : (
        <p className="muted">{tr("No rooms yet. Create a room to start the workshop.")}</p>
      )}
    </section>
  )
}

function ParticipantPage({ code }: { code: string }) {
  const { tr } = useLocale()
  const [state, setState] = useState<WorkshopState | null>(null)
  const [participant, setParticipant] = useState<Participant | null>(() => {
    const saved = window.localStorage.getItem(`fleet-participant-${code}`)
    return saved ? JSON.parse(saved) : null
  })
  const [name, setName] = useState('')
  const [orderUnits, setOrderUnits] = useState<OrderUnits>(DEFAULT_ORDER_UNITS)
  const syncedDecisionKey = useRef<string | null>(null)
  const [activeView, setActiveView] = useState<ParticipantViewId>('fleet')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const { language } = useLocale()
  const t = useCopy(language)

  useEffect(() => {
    if (!code) return
    let active = true
    const load = async () => {
      try {
        const next = await api.getParticipantState(code)
        if (active) {
          setState(next)
          setError(null)
        }
      } catch (err) {
        if (active) setError(humanizeError(err, 'participant'))
      }
    }
    load()
    const timer = window.setInterval(load, POLL_MS)
    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [code])

  useEffect(() => {
    if (!participant || !state?.session.current_round) return
    const currentSubmission = state.submissions.find(
      (submission) =>
        submission.participant_id === participant.id &&
        submission.round_year === state.session.current_round,
    )
    const decisionKey = currentSubmission
      ? `submission:${currentSubmission.id}:${currentSubmission.round_year}:${currentSubmission.portfolio_row.join(',')}`
      : `round:${state.session.current_round}:empty`
    if (syncedDecisionKey.current === decisionKey) return

    syncedDecisionKey.current = decisionKey
    if (currentSubmission) {
      const timer = window.setTimeout(() => {
        setOrderUnits(canonicalPortfolioRowToOrderUnits(currentSubmission.portfolio_row))
      }, 0)
      return () => window.clearTimeout(timer)
    }
  }, [participant, state?.session.current_round, state?.submissions])

  useEffect(() => {
    if (!participant || !state?.participants.length) return
    const freshParticipant = state.participants.find((item) => item.id === participant.id)
    if (!freshParticipant) {
      const timer = window.setTimeout(() => {
        window.localStorage.removeItem(`fleet-participant-${code}`)
        setParticipant(null)
        setError("Your participant entry is no longer in this room. Please join again with your username.")
      }, 0)
      return () => window.clearTimeout(timer)
    }
    if (
      freshParticipant.group_id === participant.group_id &&
      freshParticipant.status === participant.status
    ) {
      return
    }
    const timer = window.setTimeout(() => {
      setParticipant(freshParticipant)
      window.localStorage.setItem(`fleet-participant-${code}`, JSON.stringify(freshParticipant))
    }, 0)
    return () => window.clearTimeout(timer)
  }, [code, participant, state?.participants])

  const join = async () => {
    setLoading(true)
    setError(null)
    try {
      const response = await api.joinSession(code, name)
      const nextState = await api.getParticipantState(code)
      // Apply the fresh roster together with the participant to avoid validating against stale polling data.
      setState(nextState)
      setParticipant(response.participant)
      window.localStorage.setItem(`fleet-participant-${code}`, JSON.stringify(response.participant))
    } catch (err) {
      setError(humanizeError(err, 'join'))
    } finally {
      setLoading(false)
    }
  }

  const submit = async () => {
    if (!participant) return
    setLoading(true)
    setError(null)
    try {
      setState(
        await api.submitPortfolio(
          code,
          participant.id,
          orderUnitsToCanonicalPortfolioRow(orderUnits),
        ),
      )
    } catch (err) {
      setError(humanizeError(err, 'action'))
    } finally {
      setLoading(false)
    }
  }

  const selectGfsPath = async (scenarioId: GfsScenarioId) => {
    if (!participant) return
    setLoading(true)
    setError(null)
    try {
      setState(await api.proposeGfsPath(code, participant.id, scenarioId))
    } catch (err) {
      setError(humanizeError(err, 'action'))
    } finally {
      setLoading(false)
    }
  }

  if (!participant) {
    return (
      <main className="shell participant-shell participant-immersive">
        <ShippingBackground />
        <section className="control-panel join-card">
          <div className="badge">
            <Ship size={16} /> {t('participant')}
          </div>
          <h1>{state?.session.title ?? 'Fleet Futures'}</h1>
          <p className="muted">{tr("Session")}{' '}{code}</p>
          <label>
            {t('enterName')}
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder={tr("e.g., Mira")}
            />
          </label>
          <button className="primary" onClick={join} disabled={loading || !name.trim()}>
            {t('join')}
          </button>
          {error && <p className="error">{tr(error)}</p>}
        </section>
      </main>
    )
  }

  const currentRound = state?.session.current_round
  const isOpen = state?.session.status === 'round_open'
  const canEditStrategy = state?.session.status === 'lobby' || isOpen
  const hasSubmitted = Boolean(
    state?.submissions.some(
      (submission) =>
        submission.participant_id === participant.id && submission.round_year === currentRound,
    ),
  )
  const showRanking = Boolean(state?.session.results_public)
  const reportPublic = Boolean(state?.session.report_public)
  const reportEmissionsPublic = Boolean(state?.session.report_emissions_public)
  const unitsTotal = totalOrderUnits(orderUnits)
  const canSubmit = isOpen && unitsTotal === ORDER_UNIT_TOTAL
  const currentMix = participant
    ? currentFleetMixForRound(participant.id, currentRound, state?.submissions ?? [])
    : undefined
  const outlookMix = currentMix ? estimateFleetOutlook(currentMix, orderUnits) : undefined
  const phaseLabel = currentRound ? getPhaseLabel(currentRound) : tr("Waiting for presenter")
  const outlookHorizon = currentRound ? getOutlookHorizon(currentRound) : 5
  const groupMembers = state?.participants.filter((item) => item.group_id === participant.group_id) ?? []
  const groupGfsRule = state?.gfs_rules.find(
    (rule) => rule.group_id === participant.group_id && rule.round_year === currentRound,
  )
  const priorGfsScenario =
    currentRound === 2040
      ? state?.gfs_rules.find(
          (rule) => rule.group_id === participant.group_id && rule.round_year === 2030,
        )?.approved_scenario ?? 'steady_tightening'
      : 'steady_tightening'
  const rulesTabStatus = getRulesTabStatus(currentRound, groupGfsRule)
  const groupResults = (state?.results ?? []).filter((result) =>
    groupMembers.some((member) => member.id === result.participant_id),
  )
  const participantProgress =
    state && state.progress.total > 0
      ? Math.round((state.progress.submitted / state.progress.total) * 100)
      : 0
  const showStandaloneWaiting = state?.session.status === 'lobby' && currentRound === null

  if (showStandaloneWaiting) {
    return (
      <main className="shell participant-layout participant-immersive participant-waiting-page">
        <ShippingBackground />
        <section className="topbar participant-floating-topbar">
          <div className="participant-round-strip" aria-label={tr("Participant round status")}>
            <span>{tr("Round --")}</span>
            <strong>{tr(phaseLabel)}</strong>
          </div>
          <span className={`status-pill ${state?.session.status}`}>{tr(state?.session.status ?? 'loading')}</span>
        </section>
        <WaitingPanel
          title={tr("Waiting for the first round")}
          description={tr("The workshop room is open. Please stay on this screen until the presenter starts Round 2026.")}
          progress={12}
          meta={tr("Presenter has not opened the round yet")}
          variant="standalone"
        />
      </main>
    )
  }

  return (
    <main className={`shell participant-layout participant-immersive participant-view-${activeView}`}>
      <ShippingBackground />
      <section className="topbar participant-floating-topbar">
        <div className="participant-round-strip" aria-label={tr("Participant round status")}>
          <span>{tr("Round")}{' '}{currentRound ?? '--'}</span>
          <strong>{tr(phaseLabel)}</strong>
        </div>
        <span className={`status-pill ${state?.session.status}`}>{tr(state?.session.status ?? 'loading')}</span>
      </section>

      <nav className="participant-view-tabs" aria-label={tr("Participant workspace sections")}>
        {PARTICIPANT_VIEWS.map((view) => {
          const Icon =
            view.id === 'rules'
              ? RadioTower
              : view.id === 'fleet'
                ? Ship
                : view.id === 'report'
                  ? FileText
                  : BarChart3
          return (
            <button
              key={view.id}
              type="button"
              className={[
                activeView === view.id ? 'active' : '',
                view.id === 'rules' ? `rules-${rulesTabStatus}` : '',
                view.id === 'report' && !reportPublic ? 'report-locked' : '',
              ].filter(Boolean).join(' ')}
              onClick={() => setActiveView(view.id)}
            >
              <Icon size={18} />
              <span>
                <strong>{tr(view.label)}</strong>
                <small>{tr(view.description)}</small>
              </span>
              {view.id === 'rules' && (
                <em className="rules-tab-status">{tr(getRulesTabStatusLabel(rulesTabStatus))}</em>
              )}
              {view.id === 'report' && !reportPublic && (
                <em className="rules-tab-status">{tr("Locked")}</em>
              )}
            </button>
          )
        })}
      </nav>

      <section className="decision-stage participant-stage-shell">
        {activeView === 'rules' && (
          <div className="participant-view-panel rules-view">
            {state && participant.group_id ? (
              <GroupGfsNegotiation
                isOpen={isOpen}
                loading={loading}
                participant={participant}
                roundYear={currentRound}
                rule={groupGfsRule}
                memberCount={groupMembers.length}
                policyOptions={state.gfs_policy_options}
                priorScenario={priorGfsScenario}
                onSelect={selectGfsPath}
              />
            ) : (
              <WaitingPanel
                title={tr("Waiting for group assignment")}
                description={tr("The presenter is setting up the session. Your regulation workspace will appear once your group is ready.")}
                progress={18}
                meta={tr("No action needed yet")}
              />
            )}
          </div>
        )}

        {activeView === 'fleet' && currentMix && outlookMix ? (
          <>
            <div className="participant-view-panel fleet-view">
              <div className="decision-primary-row">
                <OrderStrategyPanel
                  orderUnits={orderUnits}
                  canEdit={canEditStrategy}
                  onChange={setOrderUnits}
                />
              </div>
              <div className="fleet-flow-row">
                <FleetMixPanel title={tr("Current Fleet Mix")} mix={currentMix} />
                <FleetFlowConnector horizonYears={outlookHorizon} />
                <FleetOutlookPanel mix={outlookMix} horizonYears={outlookHorizon} />
              </div>
            </div>
            <RoundSubmissionFooter
              isOpen={isOpen}
              loading={loading}
              hasSubmitted={hasSubmitted}
              canSubmit={canSubmit}
              totalUnits={unitsTotal}
              onSubmit={submit}
            />

            {hasSubmitted && isOpen && (
              <WaitingPanel
                title={tr("Waiting for other decision makers")}
                description={tr("Your strategy is submitted. The round can close once the remaining participants finish their decisions.")}
                progress={participantProgress}
                meta={tr('{count} / {total} submitted', { count: state?.progress.submitted ?? 0, total: state?.progress.total ?? 0 })}
              />
            )}

            {!isOpen && state?.session.status === 'lobby' && (
              <WaitingPanel
                title={tr("Waiting for the first round")}
                description={tr("You can review and draft your fleet strategy now. Submission opens after the presenter starts Round 2026.")}
                progress={12}
                meta={tr("Presenter has not opened the round yet")}
              />
            )}

            {!isOpen && state?.session.status !== 'lobby' && (
              <WaitingPanel
                title={
                  state?.session.status === 'round_locked'
                    ? tr("Waiting for simulation results")
                    : tr("Waiting for presenter")
                }
                description={
                  state?.session.status === 'round_locked'
                    ? tr("The round is locked. The presenter is preparing the model results.")
                    : tr("The presenter will open the next round when the workshop is ready.")
                }
                progress={state?.session.status === 'round_locked' ? 68 : 24}
                meta={state?.session.status === 'round_locked' ? t('roundLocked') : t('waiting')}
              />
            )}
          </>
        ) : activeView === 'fleet' ? (
          <WaitingPanel
            title={tr("Waiting for fleet data")}
            description={tr("Your fleet workspace will appear after the session state finishes loading.")}
            progress={20}
            meta={t('waiting')}
          />
        ) : null}

        {activeView === 'results' && (
          <div className="participant-view-panel results-view">
            {showRanking && groupResults.length ? (
              <ParticipantResultsDashboard
                participantId={participant.id}
                results={groupResults}
              />
            ) : showRanking ? (
              <section className="control-panel dashboard-empty-card">
                <WaitingPanel
                  title={tr("Waiting for simulation")}
                  description={tr("Charts will appear after the presenter runs the model for this round.")}
                  progress={28}
                  meta={tr("No result data yet")}
                />
              </section>
            ) : (
              <section className="control-panel dashboard-empty-card">
                <WaitingPanel
                  title={tr("Waiting for published results")}
                  description={tr("The presenter has not opened the leaderboard yet. Results will appear here once they are shared.")}
                  progress={36}
                  meta={t('privateResults')}
                />
              </section>
            )}
          </div>
        )}

        {activeView === 'report' && (
          <div className="participant-view-panel report-view">
            <section className="control-panel report-card">
              {!reportPublic ? (
                <ReportLockedPanel />
              ) : (
                <EmissionsReport
                  results={groupResults}
                  emissionsPublic={reportEmissionsPublic}
                />
              )}
            </section>
          </div>
        )}
      </section>

      {error && <p className="error floating-error">{tr(error)}</p>}
    </main>
  )
}

function FleetMixPanel({ title, mix }: { title: string; mix: FleetMix }) {
  const { tr } = useLocale()
  return (
    <section className="control-panel fleet-panel">
      <div className="panel-heading compact">
        <h2>{title}</h2>
        <Ship size={19} />
      </div>
      <p className="muted">{tr("What your fleet looks like before this decision.")}</p>
      <FleetIconGrid mix={mix} />
      <FleetMixLegend mix={mix} />
    </section>
  )
}

function FleetFlowConnector({ horizonYears }: { horizonYears: number }) {
  const { tr } = useLocale()
  return (
    <div className="fleet-flow-connector" aria-hidden="true">
      <span>{tr("Decision effect")}</span>
      <ArrowRight size={30} />
      <strong>{horizonYears}{' '}{tr("years")}</strong>
    </div>
  )
}

function OrderStrategyPanel({
  orderUnits,
  canEdit,
  onChange,
}: {
  orderUnits: OrderUnits
  canEdit: boolean
  onChange: (next: OrderUnits) => void
}) {
  const { tr } = useLocale()
  const totalUnits = totalOrderUnits(orderUnits)

  const increment = (id: ShipTypeId) => {
    if (!canEdit) return
    if (totalUnits < ORDER_UNIT_TOTAL) {
      onChange({ ...orderUnits, [id]: orderUnits[id] + 1 })
      return
    }

    const source = SHIP_TYPES
      .filter((shipType) => shipType.id !== id && orderUnits[shipType.id] > 0)
      .sort((a, b) => orderUnits[b.id] - orderUnits[a.id])[0]
    if (!source) return

    onChange({
      ...orderUnits,
      [source.id]: orderUnits[source.id] - 1,
      [id]: orderUnits[id] + 1,
    })
  }

  const decrement = (id: ShipTypeId) => {
    if (!canEdit || orderUnits[id] <= 0) return
    onChange({ ...orderUnits, [id]: orderUnits[id] - 1 })
  }

  return (
    <section className="control-panel order-panel">
      <div className="panel-heading compact">
        <div>
          <h2>{tr("Next Order Strategy")}</h2>
          <p className="muted">{tr('Allocate {count} order units to decide the next ordering phase.', { count: ORDER_UNIT_TOTAL })}</p>
        </div>
        <strong className={totalUnits === ORDER_UNIT_TOTAL ? 'unit-counter ready' : 'unit-counter'}>
          {totalUnits} / {ORDER_UNIT_TOTAL}
        </strong>
      </div>
      <div className="ship-card-grid">
        {SHIP_TYPES.map((shipType) => (
          <ShipOrderCard
            key={shipType.id}
            shipType={shipType}
            value={orderUnits[shipType.id]}
            canIncrement={
              canEdit &&
              (totalUnits < ORDER_UNIT_TOTAL ||
                SHIP_TYPES.some((item) => item.id !== shipType.id && orderUnits[item.id] > 0))
            }
            canDecrement={canEdit && orderUnits[shipType.id] > 0}
            onIncrement={() => increment(shipType.id)}
            onDecrement={() => decrement(shipType.id)}
          />
        ))}
      </div>
      {totalUnits !== ORDER_UNIT_TOTAL && (
        <p className="warning">{tr('Please allocate exactly {count} order units.', { count: ORDER_UNIT_TOTAL })}</p>
      )}
    </section>
  )
}

function ShipOrderCard({
  shipType,
  value,
  canIncrement,
  canDecrement,
  onIncrement,
  onDecrement,
}: {
  shipType: ShipType
  value: number
  canIncrement: boolean
  canDecrement: boolean
  onIncrement: () => void
  onDecrement: () => void
}) {
  const { tr } = useLocale()
  return (
    <article className="ship-order-card" style={{ '--ship-color': shipType.color } as CSSProperties}>
      <div className="ship-card-header">
        <h3>{tr(shipType.label)}</h3>
        <span>{tr(shipType.description)}</span>
      </div>
      <img src={shipType.image} alt={tr('{ship} top-down ship', { ship: tr(shipType.label) })} />
      <ShipCardProfileBars shipType={shipType} />
      <div className="unit-stepper">
        <button onClick={onDecrement} disabled={!canDecrement} aria-label={tr('Decrease {ship}', { ship: tr(shipType.label) })}>
          <Minus size={16} />
        </button>
        <strong>{value}</strong>
        <button onClick={onIncrement} disabled={!canIncrement} aria-label={tr('Increase {ship}', { ship: tr(shipType.label) })}>
          <Plus size={16} />
        </button>
      </div>
    </article>
  )
}

function ShipCardProfileBars({ shipType }: { shipType: ShipType }) {
  const { tr } = useLocale()
  return (
    <div className="ship-card-profile-bars" aria-label={tr('{ship} profile indicators', { ship: tr(shipType.label) })}>
      {SHIP_PROFILE_METRICS.filter((metric) => metric.display === 'bar').map((metric) => {
        const rating = metric.getRating(shipType.profileRatings)
        const impactColor = getCostFactorImpactColor(rating)
        return (
          <div className="ship-card-profile-bar" key={metric.key}>
            <div>
              <span>{tr(metric.label)}</span>
              <strong style={{ '--impact-color': impactColor } as CSSProperties}>
                {tr(PROFILE_RATING_LABELS[rating])}
              </strong>
            </div>
            <div className="profile-rating-track compact">
              <span
                style={
                  {
                    '--rating-color': impactColor,
                    '--rating-width': `${(rating / 5) * 100}%`,
                  } as CSSProperties
                }
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}

function FleetOutlookPanel({ mix, horizonYears }: { mix: FleetMix; horizonYears: number }) {
  const { tr } = useLocale()
  return (
    <section className="control-panel fleet-panel outlook-panel">
      <div className="panel-heading compact">
        <h2>{tr('{years}-Year Fleet Outlook', { years: horizonYears })}</h2>
        <RadioTower size={19} />
      </div>
      <p className="muted">{tr("Directional preview for this ordering phase. Final results may differ depending on demand, retirements, and capacity needs.")}</p>
      <FleetIconGrid mix={mix} />
      <FleetMixLegend mix={mix} />
    </section>
  )
}

function FleetIconGrid({
  mix,
  maxIcons = FLEET_VISUAL_ICON_COUNT,
}: {
  mix: FleetMix
  maxIcons?: number
}) {
  const { tr } = useLocale()
  const icons = fleetMixToIcons(mix, maxIcons)
  return (
    <div
      className="fleet-icon-grid"
      style={{ '--fleet-columns': FLEET_VISUAL_COLUMNS } as CSSProperties}
    >
      {icons.map((id, index) => {
        const shipType = SHIP_TYPES.find((item) => item.id === id)!
        return (
          <img
            key={`${id}-${index}`}
            src={shipType.image}
            alt={tr(shipType.label)}
            title={tr(shipType.label)}
            style={{ '--ship-color': shipType.color } as CSSProperties}
          />
        )
      })}
    </div>
  )
}

function FleetMixLegend({ mix }: { mix: FleetMix }) {
  const { tr } = useLocale()
  const total = SHIP_TYPES.reduce((sum, shipType) => sum + Math.max(0, mix[shipType.id]), 0)

  return (
    <div className="fleet-mix-legend">
      {SHIP_TYPES.map((shipType) => (
        <div key={shipType.id}>
          <span style={{ background: shipType.color }} />
          <strong>{tr(shipType.label)}</strong>
          <em>{formatMixPercent(mix[shipType.id], total)}</em>
        </div>
      ))}
    </div>
  )
}

function GroupGfsNegotiation({
  isOpen,
  loading,
  participant,
  roundYear,
  rule,
  memberCount,
  policyOptions,
  priorScenario,
  onSelect,
}: {
  isOpen: boolean
  loading: boolean
  participant: Participant
  roundYear: number | null | undefined
  rule: GfsRule | undefined
  memberCount: number
  policyOptions: GfsPolicyOption[]
  priorScenario: GfsScenarioId
  onSelect: (scenarioId: GfsScenarioId) => void
}) {
  const { tr } = useLocale()
  const threshold = approvalThreshold(memberCount)
  const ownVote = rule?.votes.find((vote) => vote.participant_id === participant.id)?.vote
  const discussionOpen = isGfsDiscussionRound(roundYear)
  const canNegotiate = Boolean(isOpen && discussionOpen && participant.group_id)
  const ruleScenario = rule?.approved_scenario ?? rule?.proposed_scenario ?? 'steady_tightening'
  const [previewState, setPreviewState] = useState<{
    ruleScenario: GfsScenarioId
    previewScenario: GfsScenarioId
  }>({
    ruleScenario,
    previewScenario: ruleScenario,
  })
  const activeScenario =
    previewState.ruleScenario === ruleScenario
      ? previewState.previewScenario
      : ruleScenario
  const activeOption = findGfsOption(policyOptions, activeScenario)
  const defaultOption = findGfsOption(policyOptions, 'steady_tightening')
  const priorOption = findGfsOption(policyOptions, priorScenario)
  const ownVoteOption = ownVote ? findGfsOption(policyOptions, ownVote) : undefined
  const usedFallback = Boolean(
    rule?.status === 'approved' &&
    rule.approved_scenario &&
    rule.approved_scenario !== rule.proposed_scenario,
  )

  if (!discussionOpen) {
    return (
      <section className="carbon-negotiation locked">
        <div className="panel-heading">
          <div>
            <h3>{tr("Environmental Regulation")}</h3>
            <p className="muted">{tr("First-round regulation discussion is locked. The default pathway applies through 2035; group discussion opens in the 2030 round for 2036-2040 targets.")}</p>
          </div>
          <span className="status-pill lobby">{tr("default path")}</span>
        </div>
        {activeOption && (
          <GfsPathChart
            option={activeOption}
            defaultOption={defaultOption}
            priorOption={priorOption}
            roundYear={roundYear}
          />
        )}
      </section>
    )
  }

  return (
    <section className="carbon-negotiation">
      <div className="panel-heading">
        <div>
          <h3>{tr("Environmental Regulation Negotiation")}</h3>
          <p className="muted">
            {tr('Choose the pathway for {period}. The chart shows the long-term pathway from 2026 through 2050. The approved pathway is applied to this group’s simulation results.', { period: getRegulationWindowLabel(roundYear) })}
          </p>
        </div>
        <span className={`status-pill ${rule?.status ?? 'lobby'}`}>
          {tr(rule?.status ?? 'no proposal')}
        </span>
      </div>

      <div className="carbon-rule-status">
        {rule ? (
          <>
            <strong>
              {usedFallback ? tr("Default fallback") : rule.status === 'approved' ? tr("Approved") : tr("Current leader")}:{' '}
              {tr(findGfsOption(policyOptions, activeScenario)?.label ?? activeScenario)}
            </strong>
            <span>
              {rule.accept_count}/{threshold}{tr("unanimous votes")}</span>
            {usedFallback && <span>{tr("The group was not unanimous; Steady tightening (default) was applied.")}</span>}
            {ownVoteOption && <span>{tr("Your vote:")}{' '}{tr(ownVoteOption.label)}</span>}
          </>
        ) : (
          <>
            <strong>{tr("No regulation pathway selected yet")}</strong>
            <span>{tr("Preview the three pathways below, then vote. The group path needs unanimous agreement. If opinions are split, Steady tightening (default) will be applied.")}</span>
          </>
        )}
      </div>

      {activeOption && (
        <GfsPathChart
          option={activeOption}
          defaultOption={defaultOption}
          priorOption={priorOption}
          roundYear={roundYear}
        />
      )}

      <div className="gfs-options decision-buttons" aria-label={tr("Environmental regulation pathway preview")}>
        {policyOptions.map((option) => {
          const targetYear = getRegulationWindowEnd(roundYear)
          const target = getGfsPreviewPoint(option, targetYear, roundYear, defaultOption, priorOption)
          const voteCount = rule?.scenario_counts?.[option.id] ?? 0
          const selected = activeScenario === option.id
          const hasParticipantBenefit = option.id === 'accelerated_tightening'
          return (
            <button
              key={option.id}
              className={[
                'gfs-option-button',
                `gfs-option-${option.id}`,
                selected ? 'selected' : '',
                hasParticipantBenefit ? 'has-benefit' : '',
              ].filter(Boolean).join(' ')}
              onClick={() => setPreviewState({ ruleScenario, previewScenario: option.id })}
              type="button"
            >
              {hasParticipantBenefit && (
                <i className="gfs-benefit-ribbon" aria-hidden="true">{tr("Benefit")}</i>
              )}
              <strong>{tr(option.label)}</strong>
              <span>
                {targetYear}{' '}{tr("Direct")}{' '}{formatGfi(target?.direct_target)}{' '}{tr("· Base")}{' '}{formatGfi(target?.base_target)}
              </span>
              {option.id === 'accelerated_tightening' && <em>{tr("+10 sales bonus for everyone")}</em>}
              <small>{voteCount}/{threshold}{' '}{tr("votes")}</small>
            </button>
          )
        })}
      </div>
      <div className="gfs-vote-actions">
        <button
          className="primary"
          type="button"
          onClick={() => onSelect(activeScenario)}
          disabled={loading || !canNegotiate || rule?.status === 'approved'}
        >
          {ownVote ? tr("Update vote") : tr("Vote for this pathway")}
        </button>
        {ownVoteOption && <span>{tr("Your current vote:")}{' '}{tr(ownVoteOption.label)}</span>}
      </div>
    </section>
  )
}

function GfsPathChart({
  option,
  defaultOption,
  priorOption,
  roundYear,
}: {
  option: GfsPolicyOption
  defaultOption?: GfsPolicyOption
  priorOption?: GfsPolicyOption
  roundYear: number | null | undefined
}) {
  const { tr } = useLocale()
  const affectedStartYear = getRegulationWindowStart(roundYear)
  const affectedPath = option.path.filter((point) => point.year >= 2026 && point.year <= 2050)
  const data = affectedPath
    .map((point) => {
      const previewPoint = getGfsPreviewPoint(
        option,
        point.year,
        roundYear,
        defaultOption,
        priorOption,
        affectedStartYear,
      )
      return {
        year: point.year,
        direct: previewPoint?.direct_target ?? null,
        base: previewPoint?.base_target ?? null,
      }
    })

  return (
    <div className="gfs-path-chart">
      <div>
        <strong>{tr(option.label)}{' '}{tr("pathway")}</strong>
        <span>
          {tr(option.description)}{tr("Shown from 2026 to 2050.")}</span>
      </div>
      <ResponsiveContainer width="100%" height={250}>
        <LineChart data={data} margin={CHART_MARGIN}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} />
          <ReferenceArea
            x1={2026}
            x2={2028}
            fill="#8fa3b8"
            fillOpacity={0.12}
            label={{
              value: tr("No active regulation"),
              position: 'insideTopLeft',
              fill: '#b7c7d8',
              fontSize: 12,
            }}
          />
          <ReferenceLine
            x={2028}
            stroke="#b7c7d8"
            strokeDasharray="6 5"
            label={{
              value: tr("Regulation starts"),
              position: 'insideTop',
              fill: '#d9e8f7',
              fontSize: 12,
            }}
          />
          <XAxis
            dataKey="year"
            type="number"
            domain={FULL_YEAR_DOMAIN}
            ticks={FULL_YEAR_TICKS}
            interval={0}
            allowDataOverflow
          />
          <YAxis domain={[0, 100]} unit=" g/MJ" />
          <Tooltip formatter={(value) => `${Number(value).toFixed(1)} gCO2eq/MJ`} />
          <Legend />
          <Line
            type="linear"
            dataKey="direct"
            name={tr("Direct target")}
            stroke="#35c2ff"
            strokeWidth={3}
            dot={shouldShowDots(data)}
          />
          <Line
            type="linear"
            dataKey="base"
            name={tr("Base target")}
            stroke="#ffc95c"
            strokeWidth={3}
            dot={shouldShowDots(data)}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

function getGfsPreviewPoint(
  option: GfsPolicyOption,
  year: number,
  roundYear: number | null | undefined,
  defaultOption?: GfsPolicyOption,
  priorOption?: GfsPolicyOption,
  affectedStartYear = getRegulationWindowStart(roundYear),
) {
  const point = gfsPolicyPoint(option, year)
  if (roundYear === 2040) {
    if (year <= 2035) {
      return gfsPolicyPoint(defaultOption, year) ?? point
    }
    if (year <= 2040) {
      return gfsPolicyPoint(priorOption, year) ?? gfsPolicyPoint(defaultOption, year) ?? point
    }
    if (option.id === 'freeze_targets') {
      return gfsPolicyPoint(priorOption, 2040) ?? gfsPolicyPoint(defaultOption, 2040) ?? point
    }
    return getRelativePost2040PreviewPoint(option.id, year, priorOption) ?? point
  }
  if (year < affectedStartYear) {
    return gfsPolicyPoint(defaultOption, year) ?? point
  }
  if (option.id !== 'freeze_targets') {
    return point
  }
  return gfsPolicyPoint(defaultOption, getRegulationFreezeAnchorYear(roundYear)) ?? point
}

function gfsPolicyPoint(option: GfsPolicyOption | undefined, year: number) {
  return option?.path.find((item) => item.year === year)
}

function getRelativePost2040PreviewPoint(
  scenarioId: GfsScenarioId,
  year: number,
  priorOption: GfsPolicyOption | undefined,
) {
  const anchor = gfsPolicyPoint(priorOption, 2040)
  if (!anchor?.direct_target || !anchor?.base_target) return undefined
  const progress = Math.min(1, Math.max(0, (year - 2040) / 10))
  const [directIncrement, baseIncrement] =
    scenarioId === 'accelerated_tightening' ? [0.24, 0.32] : [0.12, 0.16]
  const directStart = 1 - anchor.direct_target / GFS_BASELINE
  const baseStart = 1 - anchor.base_target / GFS_BASELINE
  const directReduction = Math.min(0.98, directStart + directIncrement * progress)
  const baseReduction = Math.min(0.98, baseStart + baseIncrement * progress)
  return {
    year,
    direct_target: GFS_BASELINE * (1 - directReduction),
    base_target: GFS_BASELINE * (1 - baseReduction),
  }
}

function RoundSubmissionFooter({
  isOpen,
  loading,
  hasSubmitted,
  canSubmit,
  totalUnits,
  onSubmit,
}: {
  isOpen: boolean
  loading: boolean
  hasSubmitted: boolean
  canSubmit: boolean
  totalUnits: number
  onSubmit: () => void
}) {
  const { tr } = useLocale()
  return (
    <div className="round-submission-footer">
      <div>
        <strong>{tr("Order Units:")}{' '}{totalUnits} / {ORDER_UNIT_TOTAL}</strong>
        <p className="muted">{tr("The model calculates order volume; your allocation controls the technology mix.")}</p>
        {hasSubmitted && isOpen && (
          <p className="success">{tr("Submitted. You can still update your strategy until the round is locked.")}</p>
        )}
      </div>
      <button className="primary submit-button" onClick={onSubmit} disabled={loading || !canSubmit}>
        {hasSubmitted ? tr("Update strategy") : tr("Submit strategy")}
      </button>
    </div>
  )
}

function WaitingPanel({
  title,
  description,
  progress,
  meta,
  variant,
}: {
  title: string
  description: string
  progress?: number
  meta?: string
  variant?: 'inline' | 'standalone'
}) {
  const { tr } = useLocale()
  const clampedProgress = Math.max(0, Math.min(100, progress ?? 42))
  return (
    <section className={`waiting-panel ${variant === 'standalone' ? 'standalone' : ''}`} aria-live="polite">
      <div className="waiting-animation" aria-hidden="true">
        <span className="waiting-route" />
        <Ship className="waiting-ship" size={24} />
      </div>
      <div className="waiting-copy">
        <strong>{title}</strong>
        <p>{description}</p>
      </div>
      <div className="waiting-progress" aria-label={tr('{value} percent', { value: Math.round(clampedProgress) })}>
        <span style={{ width: `${clampedProgress}%` }} />
      </div>
      {meta && <em>{meta}</em>}
    </section>
  )
}

function PresenterResultReview({ results }: { results: SimulationResult[] }) {
  const { tr } = useLocale()
  const [selectedId, setSelectedId] = useState<number | null>(null)
  if (!results.length) {
    return (
      <WaitingPanel
        title={tr("Waiting for simulation")}
        description={tr("Run the model after locking a round. Participant result packages will appear here once the simulation finishes.")}
        progress={30}
        meta={tr("No simulation results yet")}
      />
    )
  }

  const selected =
    results.find((result) => result.participant_id === selectedId) ?? results[0]

  return (
    <div className="analytics-stack">
      <div className="metric-tabs">
        {results.map((result) => (
          <button
            key={result.participant_id}
            className={result.participant_id === selected.participant_id ? 'active-round' : ''}
            onClick={() => setSelectedId(result.participant_id)}
          >
            {result.participant_name}
          </button>
        ))}
      </div>
      <ResultAnalytics result={selected} />
    </div>
  )
}

type DashboardRange = 'current' | 'long'

function ParticipantResultsDashboard({
  participantId,
  results,
}: {
  participantId: number
  results: SimulationResult[]
}) {
  const { tr, language } = useLocale()
  const [selectedId, setSelectedId] = useState(participantId)
  const [range, setRange] = useState<DashboardRange>('current')
  const sorted = [...results].sort((a, b) => b.profit - a.profit)
  const selected =
    results.find((result) => result.participant_id === selectedId)
    ?? results.find((result) => result.participant_id === participantId)
    ?? sorted[0]
  const rank = sorted.findIndex((result) => result.participant_id === selected.participant_id) + 1
  const window = resultDashboardWindow(selected, range)
  const commonAnnual = results[0]?.result.annual ?? selected.result.annual

  return (
    <div className="results-dashboard">
      <section className="results-panel results-common-panel">
        <div className="results-section-label">
          <span>{tr("Common indicators")}</span>
          <em>{tr("Same information shown to every participant")}</em>
        </div>
        <div className="results-common-layout">
          <aside className="dashboard-leaderboard-card">
            <div className="dashboard-card-title">
              <h2>{tr("Group Leaderboard")}</h2>
              <span className="dashboard-info-dot">i</span>
            </div>
            <ol className="dashboard-rank-list">
              {sorted.map((result, index) => (
                <li
                  className={result.participant_id === selected.participant_id ? 'active' : ''}
                  key={result.id}
                >
                  <button type="button" onClick={() => setSelectedId(result.participant_id)}>
                    <span className={`dashboard-rank-badge ${rankTierClass(index + 1)}`}>#{index + 1}</span>
                    <span>
                      <strong>{result.participant_name}</strong>
                      <em>{formatCurrency(result.profit)}</em>
                    </span>
                    <MiniSparkline annual={result.result.annual} />
                  </button>
                </li>
              ))}
            </ol>
            <button className="dashboard-outline-button" type="button">{tr("View full ranking")}<ArrowRight size={15} />
            </button>
            <div className="dashboard-range-card">
              <span>{tr("Showing results for")}</span>
              <div className="dashboard-segmented">
                <button
                  className={range === 'current' ? 'active' : ''}
                  type="button"
                  onClick={() => setRange('current')}
                >
                  {window.shortLabel}
                </button>
                <button
                  className={range === 'long' ? 'active' : ''}
                  type="button"
                  onClick={() => setRange('long')}
                >{tr("Long-term")}</button>
              </div>
            </div>
          </aside>
          <div className="results-common-grid">
            <DashboardChartCard title={tr("Fuel Prices ($/GJ)")} subtitle={tr("Shared market assumptions over time")} height={null}>
              <div className="fuel-price-chart-fill">
                <ResponsiveContainer width="100%" height="100%">
                  <FuelPriceLineChart annual={commonAnnual} />
                </ResponsiveContainer>
              </div>
            </DashboardChartCard>
          </div>
        </div>
      </section>

      <section className="results-panel results-selected-panel">
        <div className="operator-hero-card">
          <div className="operator-mark">
            <Droplets size={34} />
          </div>
          <div>
            <span>{tr("Selected operator")}</span>
            <h2>
              {selected.participant_name}
              {selected.participant_id === participantId && <em>{tr("You")}</em>}
            </h2>
          </div>
          <div className={`operator-rank-card ${rankTierClass(rank)}`}>
            <span>{tr("Rank")}</span>
            <strong>#{rank}</strong>
            <Trophy size={34} />
          </div>
        </div>

        <div className="dashboard-toolbar">
          <span>{tr("Compare members")}</span>
          <div className="dashboard-member-tabs">
            {results.map((result) => (
              <button
                className={result.participant_id === selected.participant_id ? 'active' : ''}
                key={result.participant_id}
                type="button"
                onClick={() => setSelectedId(result.participant_id)}
              >
                {result.participant_name}
              </button>
            ))}
          </div>
          <div className="dashboard-segmented compact">
            <button
              className={range === 'current' ? 'active' : ''}
              type="button"
              onClick={() => setRange('current')}
            >
              {window.shortLabel}
            </button>
            <button
              className={range === 'long' ? 'active' : ''}
              type="button"
              onClick={() => setRange('long')}
            >{tr("Long-term")}</button>
          </div>
        </div>

        <div className="results-user-grid">
          <DashboardChartCard title={tr("Fleet Mix (%)")} subtitle={tr("Selected operator fleet composition over time")} height={292}>
            <FleetCompositionInnerChart annual={selected.result.annual} />
          </DashboardChartCard>
          <DashboardChartCard title={tr("Costs ($M)")} subtitle={tr("Selected operator cost composition over time")} height={292}>
            <CostBreakdownInnerChart annual={selected.result.annual} />
          </DashboardChartCard>
          <DashboardChartCard title={tr("Profit ($M)")} subtitle={tr("Selected operator annual profit over time")} height={292}>
            <ProfitTimelineInnerChart annual={selected.result.annual} />
          </DashboardChartCard>
        </div>

        <footer className="dashboard-footnote">
          <span>{tr('All values are cumulative for {period}. Baseline shows the no-action scenario defined at the start of the round.', { period: window.label })}</span>
          <span>{tr("Last updated:")}{' '}{formatShortTimestamp(selected.created_at, language)}</span>
        </footer>
      </section>
    </div>
  )
}

function MiniSparkline({ annual }: { annual: AnnualResult[] }) {
  const rows = annual.slice(-5)
  const values = rows.map((row) => compactMillions(row.profit ?? 0))
  const min = Math.min(...values, 0)
  const max = Math.max(...values, 1)
  const points = values.map((value, index) => {
    const x = values.length <= 1 ? 48 : (index / (values.length - 1)) * 96
    const y = 34 - ((value - min) / Math.max(max - min, 1)) * 28
    return `${x},${y}`
  }).join(' ')
  return (
    <svg className="mini-sparkline" viewBox="0 0 100 38" aria-hidden="true">
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
      {points.split(' ').map((point) => {
        const [cx, cy] = point.split(',')
        return <circle key={point} cx={cx} cy={cy} r="2.8" fill="currentColor" />
      })}
    </svg>
  )
}

function DashboardChartCard({
  title,
  subtitle,
  children,
  height = 252,
}: {
  title: string
  subtitle: string
  children: ReactElement
  height?: number | null
}) {
  return (
    <section className="dashboard-chart-card">
      <h3>{title}</h3>
      <p>{subtitle}</p>
      {height === null ? (
        children
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          {children}
        </ResponsiveContainer>
      )}
    </section>
  )
}

function FuelPriceLineChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    vlsfo: row.price_fuel_vlsfo ?? 0,
    lng: row.price_fuel_lng ?? 0,
    methanol: row.price_fuel_methanol ?? 0,
    ammonia: row.price_fuel_ammonia ?? 0,
  }))

  return (
    <LineChart data={data} margin={CHART_MARGIN}>
      <CartesianGrid strokeDasharray="3 3" vertical={false} />
      <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
      <YAxis domain={[0, 90]} unit=" $/GJ" />
      <Tooltip formatter={(value) => `$${Number(value).toLocaleString()}/GJ`} />
      <Legend />
      <Line type="linear" dataKey="vlsfo" name={tr(SHIP_CHART_LABELS.vlsfo)} stroke="#ff7a35" strokeWidth={2.4} dot={shouldShowDots(data)} isAnimationActive={false} />
      <Line type="linear" dataKey="lng" name={tr(SHIP_CHART_LABELS.lng)} stroke="#22d3ee" strokeWidth={2.4} dot={shouldShowDots(data)} isAnimationActive={false} />
      <Line type="linear" dataKey="methanol" name={tr(SHIP_CHART_LABELS.methanol)} stroke="#69e33f" strokeWidth={2.4} dot={shouldShowDots(data)} isAnimationActive={false} />
      <Line type="linear" dataKey="ammonia" name={tr(SHIP_CHART_LABELS.ammonia)} stroke="#b46cff" strokeWidth={2.4} dot={shouldShowDots(data)} isAnimationActive={false} />
    </LineChart>
  )
}

function FleetCompositionInnerChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    vlsfo: percentValue(row.fleet_share_vlsfo),
    lng: percentValue(row.fleet_share_lng),
    methanol: percentValue(row.fleet_share_methanol),
    ammonia: percentValue(row.fleet_share_ammonia),
  }))

  return (
    <BarChart data={data} margin={CHART_MARGIN}>
      <CartesianGrid strokeDasharray="3 3" vertical={false} />
      <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
      <YAxis domain={[0, 100]} ticks={[0, 50, 100]} tickFormatter={(value) => `${Math.round(Number(value))}%`} />
      <Tooltip formatter={(value) => `${Number(value).toFixed(1)}%`} />
      <Legend />
      <Bar dataKey="vlsfo" name={tr(SHIP_CHART_LABELS.vlsfo)} stackId="fleet" fill="#ff7a35" isAnimationActive={false} />
      <Bar dataKey="lng" name={tr(SHIP_CHART_LABELS.lng)} stackId="fleet" fill="#22d3ee" isAnimationActive={false} />
      <Bar dataKey="methanol" name={tr(SHIP_CHART_LABELS.methanol)} stackId="fleet" fill="#69e33f" isAnimationActive={false} />
      <Bar dataKey="ammonia" name={tr(SHIP_CHART_LABELS.ammonia)} stackId="fleet" fill="#b46cff" isAnimationActive={false} />
    </BarChart>
  )
}

function CostBreakdownInnerChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    fuel: compactMillions(row.cost_fuel ?? 0),
    vessel: compactMillions(row.cost_vessel ?? 0),
    variable: compactMillions(row.cost_variable ?? 0),
    other: compactMillions(row.cost_other ?? 0),
    compliance: compactMillions(row.compliance_cost ?? 0),
  }))

  return (
    <BarChart data={data} margin={CHART_MARGIN}>
      <CartesianGrid strokeDasharray="3 3" vertical={false} />
      <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
      <YAxis unit="M" />
      <Tooltip formatter={(value) => `$${Number(value).toLocaleString()}M`} />
      <Legend />
      <Bar dataKey="fuel" stackId="cost" name={tr("Fuel")} fill="#35c2ff" isAnimationActive={false} />
      <Bar dataKey="vessel" stackId="cost" name={tr("Shipbuilding")} fill="#b46cff" isAnimationActive={false} />
      <Bar dataKey="variable" stackId="cost" name={tr("Variable")} fill="#43e895" isAnimationActive={false} />
      <Bar dataKey="other" stackId="cost" name={tr("Other")} fill="#ffc95c" isAnimationActive={false} />
      <Bar dataKey="compliance" stackId="cost" name={tr("Carbon tax")} fill="#ff6f91" isAnimationActive={false} />
    </BarChart>
  )
}

function ProfitTimelineInnerChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    profit: compactMillions(row.profit),
  }))

  return (
    <LineChart data={data} margin={CHART_MARGIN}>
      <CartesianGrid strokeDasharray="3 3" vertical={false} />
      <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
      <YAxis unit="M" />
      <Tooltip formatter={(value) => `$${Number(value).toLocaleString()}M`} />
      <Legend />
      <Line type="linear" dataKey="profit" name={tr("Profit")} stroke="#ff6f91" strokeWidth={2.4} dot={shouldShowDots(data)} isAnimationActive={false} />
    </LineChart>
  )
}

function ReportLockedPanel() {
  const { tr } = useLocale()
  return (
    <WaitingPanel
      title={tr("Report locked")}
      description={tr("The presenter has not opened the emissions report yet.")}
      progress={18}
      meta={tr("Waiting for presenter")}
    />
  )
}

function EmissionsReport({
  results,
  emissionsPublic,
}: {
  results: SimulationResult[]
  emissionsPublic: boolean
}) {
  const { tr } = useLocale()
  const trend = buildReportEmissionTrend(results)
  const firstPoint = trend.find((point) => point.year === 2026) ?? trend[0]
  const finalPoint = trend[trend.length - 1]
  const finalYear = finalPoint?.year ?? 2050
  const changePct =
    firstPoint && finalPoint && firstPoint.emissions > 0
      ? ((finalPoint.emissions - firstPoint.emissions) / firstPoint.emissions) * 100
      : 0

  return (
    <div className="emissions-report report-thank-you">
      <section
        className="report-hero"
        style={{ '--report-hero-image': `url(${reportHeroShipUrl})` } as CSSProperties}
      >
        <div className="report-hero-icon">
          <HandHeart size={42} />
        </div>
        <div className="report-hero-copy">
          <h2>{tr("Thank You for Joining the Workshop")}</h2>
          <strong>{tr("We sincerely appreciate your participation and contribution today.")}</strong>
          <p>{tr("Your insights and decisions help shape a cleaner, more sustainable future for global shipping and our planet.")}</p>
          <div className="report-impact-row">
            <ReportImpactPill
              icon={<Globe2 size={28} />}
              title={tr("Global Impact")}
              text={tr("Better decisions for our ocean")}
            />
            <ReportImpactPill
              icon={<Leaf size={28} />}
              title={tr("Sustainable Future")}
              text={tr("Toward net-zero maritime emissions")}
            />
            <ReportImpactPill
              icon={<Users size={28} />}
              title={tr("Stronger Together")}
              text={tr("Collaboration drives real change")}
            />
          </div>
        </div>
        <div className="report-orbit report-orbit-one"><Leaf size={28} /></div>
        <div className="report-orbit report-orbit-two"><Users size={30} /></div>
        <div className="report-orbit report-orbit-three"><RadioTower size={34} /></div>
      </section>

      {import.meta.env.VITE_WORKSHOP_FORM_URL && (
        <section className="report-form-strip">
          <div className="report-form-status">
            <span><RefreshCw size={34} /></span>
            <div>
              <h3>{tr("Final environmental simulation is being generated.")}</h3>
              <p>{tr("If possible, please help us by filling in a short form.")}</p>
            </div>
          </div>
          <a
            className="report-form-button"
            href={import.meta.env.VITE_WORKSHOP_FORM_URL}
            target="_blank"
            rel="noreferrer"
          >{tr("Open Google Form")}<ExternalLink size={22} />
          </a>
        </section>
      )}

      {(!emissionsPublic || results.length === 0) && (
        <section className="report-emission-placeholder" aria-live="polite">
          <div className="report-loading-mark" aria-hidden="true">
            <RefreshCw size={52} />
          </div>
          <div>
            <h3>{tr("Generating final emissions report")}</h3>
            <p>{tr("The presenter is preparing the global maritime emissions chart and participant contribution share.")}</p>
          </div>
        </section>
      )}

      {emissionsPublic && results.length > 0 && (
        <section className="report-emission-board">
          <div className="report-emission-trend">
            <div className="report-card-heading">
              <h3>{tr("Global Maritime Emissions to 2050")}</h3>
              <p>{tr("Projected emissions stacked by participant contribution share.")}</p>
            </div>
            <div className="report-chart-legend-line">
              <i />{tr("Participant GHG emissions (MtCO2e)")}</div>
            <div className="report-trend-chart-wrap">
              <ResponsiveContainer width="100%" height="100%">
                <ReportStackedEmissionChart results={results} />
              </ResponsiveContainer>
              {finalPoint && (
                <div className="report-projection-card">
                  <span>{finalYear}{' '}{tr("Projection")}</span>
                  <strong>{formatEmissionNumber(finalPoint.emissions)} MtCO2e</strong>
                  <em className={changePct <= 0 ? 'positive' : 'negative'}>
                    {changePct <= 0 ? '▼' : '▲'} {Math.abs(changePct).toFixed(0)}{tr("% vs 2026")}</em>
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      <section className="report-footer-note">
        <div>
          <span><Leaf size={25} /></span>
          <p>
            <strong>{tr("Thank you for being part of the solution.")}</strong>{' '}{tr("Together, we can navigate toward a cleaner, more sustainable maritime future.")}</p>
        </div>
        <div>
          <ShieldCheck size={25} />
          <p>{tr("Your data is secure and used only for workshop purposes.")}</p>
        </div>
      </section>
    </div>
  )
}

function ReportImpactPill({
  icon,
  title,
  text,
}: {
  icon: ReactElement
  title: string
  text: string
}) {
  return (
    <div className="report-impact-pill">
      <span>{icon}</span>
      <div>
        <strong>{title}</strong>
        <em>{text}</em>
      </div>
    </div>
  )
}

function ReportStackedEmissionChart({ results }: { results: SimulationResult[] }) {
  const { data, participants } = buildReportStackedEmissionData(results)

  return (
    <BarChart data={data} margin={{ top: 14, right: 24, bottom: 8, left: 0 }}>
      <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#cddcf0" />
      <XAxis
        dataKey="year"
        type="number"
        domain={FULL_YEAR_DOMAIN}
        ticks={[2026, 2030, 2035, 2040, 2045, 2050]}
        interval={0}
        allowDataOverflow
      />
      <YAxis width={52} domain={[0, 'auto']} tickFormatter={(value) => `${Number(value).toLocaleString()}`} />
      <Tooltip
        formatter={(value, name) => [`${Number(value).toLocaleString()} MtCO2e`, name]}
        labelFormatter={(label) => `${label}`}
      />
      <Legend wrapperStyle={{ paddingTop: 12, fontWeight: 900 }} />
      {participants.map((participant) => (
        <Bar
          key={participant.key}
          dataKey={participant.key}
          name={participant.name}
          stackId="ghg"
          fill={participant.fill}
          maxBarSize={38}
          isAnimationActive={false}
        />
      ))}
    </BarChart>
  )
}

function ResultAnalytics({ result }: { result: SimulationResult }) {
  const { tr } = useLocale()
  const annual = result.result.annual
  if (!annual.length) {
    return <p className="muted">{tr("No annual data available for this result.")}</p>
  }

  return (
    <div className="analytics-stack">
      <div className="analytics-grid">
        <FleetCompositionChart annual={annual} />
        <CostBreakdownChart annual={annual} />
        <FuelPriceChart annual={annual} />
        <ProfitTimelineChart annual={annual} />
      </div>
    </div>
  )
}

function FleetCompositionChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    vlsfo: percentValue(row.fleet_share_vlsfo),
    lng: percentValue(row.fleet_share_lng),
    methanol: percentValue(row.fleet_share_methanol),
    ammonia: percentValue(row.fleet_share_ammonia),
  }))

  return (
    <ChartPanel title={tr("Fleet Mix (%)")}>
      <BarChart data={data} margin={CHART_MARGIN}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
        <YAxis domain={[0, 100]} unit="%" tickFormatter={(value) => `${Math.round(Number(value))}`} />
        <Tooltip formatter={(value) => `${Number(value).toFixed(1)}%`} />
        <Legend />
        <Bar dataKey="vlsfo" name={tr(SHIP_CHART_LABELS.vlsfo)} stackId="fleet" fill="#ff7a35" />
        <Bar dataKey="lng" name={tr(SHIP_CHART_LABELS.lng)} stackId="fleet" fill="#22d3ee" />
        <Bar dataKey="methanol" name={tr(SHIP_CHART_LABELS.methanol)} stackId="fleet" fill="#69e33f" />
        <Bar dataKey="ammonia" name={tr(SHIP_CHART_LABELS.ammonia)} stackId="fleet" fill="#b46cff" />
      </BarChart>
    </ChartPanel>
  )
}

function ProfitTimelineChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    profit: compactMillions(row.profit),
  }))

  return (
    <ChartPanel title={tr("Profit ($M)")}>
      <LineChart data={data} margin={CHART_MARGIN}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
        <YAxis unit="M" />
        <Tooltip formatter={(value) => `$${Number(value).toLocaleString()}M`} />
        <Legend />
        <Line type="linear" dataKey="profit" name={tr("Profit")} stroke="#ff6f91" strokeWidth={2.2} dot={shouldShowDots(data)} />
      </LineChart>
    </ChartPanel>
  )
}

function CostBreakdownChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    fuel: compactMillions(row.cost_fuel ?? 0),
    vessel: compactMillions(row.cost_vessel ?? 0),
    variable: compactMillions(row.cost_variable ?? 0),
    other: compactMillions(row.cost_other ?? 0),
    compliance: compactMillions(row.compliance_cost ?? 0),
  }))

  return (
    <ChartPanel title={tr("Costs ($M)")}>
      <BarChart data={data} margin={CHART_MARGIN}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
        <YAxis unit="M" />
        <Tooltip formatter={(value) => `$${Number(value).toLocaleString()}M`} />
        <Legend />
        <Bar dataKey="fuel" stackId="cost" name={tr("Fuel")} fill="#35c2ff" />
        <Bar dataKey="vessel" stackId="cost" name={tr("Shipbuilding")} fill="#b46cff" />
        <Bar dataKey="variable" stackId="cost" name={tr("Variable")} fill="#43e895" />
        <Bar dataKey="other" stackId="cost" name={tr("Other")} fill="#ffc95c" />
        <Bar dataKey="compliance" stackId="cost" name={tr("Carbon tax")} fill="#ff6f91" />
      </BarChart>
    </ChartPanel>
  )
}

function FuelPriceChart({ annual }: { annual: AnnualResult[] }) {
  const { tr } = useLocale()
  const data = annual.map((row) => ({
    year: row.year,
    vlsfo: row.price_fuel_vlsfo ?? 0,
    lng: row.price_fuel_lng ?? 0,
    methanol: row.price_fuel_methanol ?? 0,
    ammonia: row.price_fuel_ammonia ?? 0,
  }))

  return (
    <ChartPanel title={tr("Fuel Prices ($/GJ)")}>
      <LineChart data={data} margin={CHART_MARGIN}>
        <CartesianGrid strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey="year" type="number" domain={FULL_YEAR_DOMAIN} ticks={FULL_YEAR_TICKS} interval={0} allowDataOverflow />
        <YAxis domain={[0, 90]} unit=" $/GJ" />
        <Tooltip formatter={(value) => `$${Number(value).toLocaleString()}/GJ`} />
        <Legend />
        <Line type="linear" dataKey="vlsfo" name={tr(SHIP_CHART_LABELS.vlsfo)} stroke="#ff7a35" strokeWidth={2.2} dot={shouldShowDots(data)} />
        <Line type="linear" dataKey="lng" name={tr(SHIP_CHART_LABELS.lng)} stroke="#22d3ee" strokeWidth={2.2} dot={shouldShowDots(data)} />
        <Line type="linear" dataKey="methanol" name={tr(SHIP_CHART_LABELS.methanol)} stroke="#69e33f" strokeWidth={2.2} dot={shouldShowDots(data)} />
        <Line type="linear" dataKey="ammonia" name={tr(SHIP_CHART_LABELS.ammonia)} stroke="#b46cff" strokeWidth={2.2} dot={shouldShowDots(data)} />
      </LineChart>
    </ChartPanel>
  )
}

function ChartPanel({ title, children }: { title: string; children: ReactElement }) {
  return (
    <div className="analytics-chart">
      <h3>{title}</h3>
      <ResponsiveContainer width="100%" height={260}>
        {children}
      </ResponsiveContainer>
    </div>
  )
}

function ParticipantList({
  currentRound,
  gfsRules,
  policyOptions,
  groups,
  participants,
  submissions,
  canManageGroups = false,
  onSetGroupCount,
  onAssignGroup,
}: {
  currentRound: number | null
  gfsRules: GfsRule[]
  policyOptions: GfsPolicyOption[]
  groups: WorkshopGroup[]
  participants: Participant[]
  submissions: number
  canManageGroups?: boolean
  onSetGroupCount?: (count: number) => void
  onAssignGroup?: (participantId: number, groupId: number | null) => void
}) {
  const { tr } = useLocale()
  if (!participants.length) {
    return <p className="muted">{tr("No participants yet")}</p>
  }

  const unassigned = participants.filter((participant) => !participant.group_id)

  return (
    <div className="group-list">
      {onSetGroupCount && (
        <div className="group-management">
          <span>{tr("Tables")}</span>
          <div className="debug-count-stepper">
            <button
              type="button"
              onClick={() => onSetGroupCount(Math.max(0, groups.length - 1))}
              disabled={!canManageGroups || groups.length === 0}
              aria-label={tr("Remove one table")}
              title={tr("Remove one table")}
            >
              <Minus size={16} />
            </button>
            <strong>{groups.length}</strong>
            <button
              type="button"
              onClick={() => onSetGroupCount(Math.min(20, groups.length + 1))}
              disabled={!canManageGroups || groups.length >= 20}
              aria-label={tr("Add one table")}
              title={tr("Add one table")}
            >
              <Plus size={16} />
            </button>
          </div>
        </div>
      )}
      {groups.map((group) => {
        const members = participants.filter((participant) => participant.group_id === group.id)
        const eligibleMembers = members.filter((participant) => !participant.is_debug)
        const rule = gfsRules.find(
          (item) => item.group_id === group.id && item.round_year === currentRound,
        )
        return (
          <div className="group-panel" key={group.id}>
            <div className="group-heading">
              <div className="group-title">
                <strong>{group.name}</strong>
	                <GfsPathBadge
	                  rule={rule}
	                  memberCount={eligibleMembers.length}
	                  policyOptions={policyOptions}
	                />
              </div>
              <span>{members.length}/5</span>
            </div>
            <div className="pilot-list">
              {members.map((participant) => (
                <div className="pilot" key={participant.id}>
                  <span>{participant.name}</span>
                  <div className="pilot-controls">
                    {onAssignGroup && (
                      <select
                        value={participant.group_id ?? ''}
                        onChange={(event) =>
                          onAssignGroup(
                            participant.id,
                            event.target.value ? Number(event.target.value) : null,
                          )
                        }
                        disabled={!canManageGroups}
                        aria-label={tr('Assign {name} to a table', { name: participant.name })}
                      >
                        <option value="">{tr("Waiting")}</option>
                        {groups.map((item) => (
                          <option key={item.id} value={item.id}>
                            {item.name}
                          </option>
                        ))}
                      </select>
                    )}
                    <strong>{tr(participant.status)}</strong>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )
      })}
      {unassigned.length > 0 && (
        <div className="group-panel waiting">
          <div className="group-heading">
            <strong>{tr("Waiting")}</strong>
            <span>{unassigned.length}/3</span>
          </div>
          <div className="pilot-list">
            {unassigned.map((participant) => (
              <div className="pilot" key={participant.id}>
                <span>{participant.name}</span>
                <div className="pilot-controls">
                  {onAssignGroup && (
                    <select
                      value=""
                      onChange={(event) =>
                        onAssignGroup(
                          participant.id,
                          event.target.value ? Number(event.target.value) : null,
                        )
                      }
                      disabled={!canManageGroups}
                      aria-label={tr('Assign {name} to a table', { name: participant.name })}
                    >
                      <option value="">{tr("Waiting")}</option>
                      {groups.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name}
                        </option>
                      ))}
                    </select>
                  )}
                  <strong>{tr(participant.status)}</strong>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
      <p className="muted">{submissions}{' '}{tr("total submissions recorded")}</p>
    </div>
  )
}

function GfsPathBadge({
  rule,
  memberCount,
  policyOptions,
}: {
  rule: GfsRule | undefined
  memberCount: number
  policyOptions: GfsPolicyOption[]
}) {
  const { tr } = useLocale()
  const threshold = approvalThreshold(memberCount)
  if (!rule) {
    return <span className="carbon-tax-badge pending">{tr("Regulation path: not proposed")}</span>
  }

  const scenarioId = rule.approved_scenario ?? rule.proposed_scenario
  const option = findGfsOption(policyOptions, scenarioId)
  const detail = rule.status === 'approved'
    ? tr('approved')
    : tr('{votes}/{total} votes', { votes: rule.accept_count, total: threshold })

  return (
    <span className={`carbon-tax-badge ${rule.status}`}>{tr("Regulation path:")}{' '}{tr(option?.label ?? scenarioId)} · {detail}
    </span>
  )
}

function PresenterGroupLeaderboard({
  groups,
  participants,
  results,
}: {
  groups: WorkshopGroup[]
  participants: Participant[]
  results: SimulationResult[]
}) {
  const { tr } = useLocale()
  const [selectedGroupId, setSelectedGroupId] = useState<number | null>(null)
  const activeGroup = groups.find((group) => group.id === selectedGroupId) ?? groups[0]

  if (!activeGroup) {
    return <p className="muted">{tr("No groups available yet.")}</p>
  }

  const memberIds = new Set(
    participants
      .filter((participant) => participant.group_id === activeGroup.id)
      .map((participant) => participant.id),
  )
  const groupResults = results.filter((result) => memberIds.has(result.participant_id))

  return (
    <div className="analytics-stack">
      <div className="metric-tabs">
        {groups.map((group) => (
          <button
            key={group.id}
            className={group.id === activeGroup.id ? 'active-round' : ''}
            onClick={() => setSelectedGroupId(group.id)}
          >
            {group.name}
          </button>
        ))}
      </div>
      <Leaderboard results={groupResults} />
    </div>
  )
}

function Leaderboard({ results }: { results: SimulationResult[] }) {
  const { tr } = useLocale()
  if (!results.length) {
    return <p className="muted">{tr("No results yet")}</p>
  }

  const chartData = results.map((result) => ({
    name: result.participant_name,
    profit: compactMillions(result.profit),
  }))

  return (
    <div className="leaderboard-layout">
      <ol className="leaderboard-list">
        {results.map((result, index) => (
          <li key={result.id}>
            <span className="rank">#{index + 1}</span>
            <strong title={result.participant_name}>{result.participant_name}</strong>
            <span>{formatCurrency(result.profit)}</span>
          </li>
        ))}
      </ol>
      <div className="chart-box">
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="name" hide />
            <YAxis />
            <Tooltip />
            <Bar dataKey="profit" name={tr("Profit")} fill="#35c2ff" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

function compactMillions(value: number) {
  return Math.round(value / 1_000_000)
}

function buildReportEmissionTrend(results: SimulationResult[]) {
  const years = Array.from(
    new Set(results.flatMap((result) => result.result.annual.map((row) => row.year))),
  ).sort((a, b) => a - b)

  return years.map((year) => ({
    year,
    emissions: compactMillions(
      results.reduce((sum, result) => {
        const row = result.result.annual.find((annual) => annual.year === year)
        return sum + (row?.ghg ?? 0)
      }, 0),
    ),
  }))
}

function buildReportStackedEmissionData(results: SimulationResult[]) {
  const years = Array.from(
    new Set(results.flatMap((result) => result.result.annual.map((row) => row.year))),
  ).sort((a, b) => a - b)
  const participants = results.map((result, index) => ({
    key: `participant_${result.participant_id}`,
    name: result.participant_name,
    fill: dashboardPalette(index),
  }))
  const data = years.map((year) => {
    const row: Record<string, number | null> & { year: number } = { year }
    results.forEach((result) => {
      const annual = result.result.annual.find((item) => item.year === year)
      row[`participant_${result.participant_id}`] =
        annual?.ghg === undefined ? null : compactMillions(annual.ghg)
    })
    return row
  })
  return { data, participants }
}

function formatEmissionNumber(value: number) {
  if (value >= 1000) return value.toLocaleString()
  return value.toFixed(value >= 100 ? 0 : 1)
}

function resultDashboardWindow(result: SimulationResult, range: DashboardRange) {
  const years = result.result.annual.map((row) => row.year)
  const maxYear = Math.max(...years, 2030)
  if (range === 'long') {
    return {
      start: 2026,
      end: maxYear,
      label: `2026-${maxYear}`,
      shortLabel: maxYear <= 2030 ? '2026-2030' : `2026-${maxYear}`,
    }
  }
  if (maxYear <= 2030) {
    return { start: 2026, end: 2030, label: '2026-2030', shortLabel: '2026-2030' }
  }
  if (maxYear <= 2040) {
    return { start: 2031, end: 2040, label: '2031-2040', shortLabel: '2031-2040' }
  }
  return { start: 2041, end: 2050, label: '2041-2050', shortLabel: '2041-2050' }
}

function rankTierClass(rank: number) {
  if (rank === 1) return 'rank-tier-1'
  if (rank === 2) return 'rank-tier-2'
  if (rank === 3) return 'rank-tier-3'
  if (rank === 4) return 'rank-tier-4'
  return 'rank-tier-5'
}

function dashboardPalette(index: number) {
  return ['#00847f', '#3b82f6', '#a855f7', '#ff8a2a', '#6b7280', '#2dd4bf', '#ef4444'][index % 7]
}

function percentValue(value: number | undefined) {
  return Math.max(0, Math.min(100, (value ?? 0) * 100))
}

function approvalThreshold(memberCount: number) {
  return Math.max(1, memberCount)
}

function findGfsOption(
  policyOptions: GfsPolicyOption[],
  scenarioId: GfsScenarioId,
) {
  return policyOptions.find((option) => option.id === scenarioId)
}

function formatGfi(value: number | null | undefined) {
  if (value === null || value === undefined) return 'n/a'
  return `${value.toFixed(1)} gCO2eq/MJ`
}

function shouldShowDots(data: Array<{ year: number }>) {
  return data.length <= 6
}

function fleetMixToIcons(mix: FleetMix, maxIcons: number) {
  const mixTotal = SHIP_TYPES.reduce((sum, shipType) => sum + Math.max(0, mix[shipType.id]), 0)
  if (mixTotal <= 0) return []

  const rounded = SHIP_TYPES.map((shipType) => ({
    id: shipType.id,
    target: (Math.max(0, mix[shipType.id]) / mixTotal) * maxIcons,
    count: Math.max(0, Math.round((Math.max(0, mix[shipType.id]) / mixTotal) * maxIcons)),
  }))
  let total = rounded.reduce((sum, item) => sum + item.count, 0)

  while (total > maxIcons) {
    const biggestOverTarget = rounded.reduce((best, item, index, array) =>
      item.count - item.target > array[best].count - array[best].target ? index : best,
    0)
    if (rounded[biggestOverTarget].count <= 0) break
    rounded[biggestOverTarget].count -= 1
    total -= 1
  }

  while (total < maxIcons) {
    const best = rounded.reduce((bestIndex, item, index, array) => {
      const currentGap = item.target - item.count
      const bestGap = array[bestIndex].target - array[bestIndex].count
      return currentGap > bestGap ? index : bestIndex
    }, 0)
    rounded[best].count += 1
    total += 1
  }

  return rounded.flatMap((item) => Array(item.count).fill(item.id)) as ShipTypeId[]
}

function formatMixPercent(value: number, total: number) {
  if (total <= 0) return '0%'
  const percent = (Math.max(0, value) / total) * 100
  return `${percent < 1 && percent > 0 ? percent.toFixed(1) : Math.round(percent)}%`
}

function getPhaseLabel(roundYear: number) {
  if (roundYear === 2026) return 'Phase 1 · 2026-2030'
  if (roundYear === 2030) return 'Phase 2 · 2031-2040'
  if (roundYear === 2040) return 'Phase 3 · 2041-2050'
  return `Round ${roundYear}`
}

function getNextOpenRound(status: string, currentRound: number | null | undefined) {
  if (currentRound === null || currentRound === undefined) {
    return status === 'lobby' ? 2026 : null
  }
  if (status !== 'round_results') return null
  if (currentRound === 2026) return 2030
  if (currentRound === 2030) return 2040
  return null
}

function isGfsDiscussionRound(roundYear: number | null | undefined): roundYear is 2030 | 2040 {
  return roundYear === 2030 || roundYear === 2040
}

function getRulesTabStatus(roundYear: number | null | undefined, rule: GfsRule | undefined) {
  if (!isGfsDiscussionRound(roundYear)) return 'locked'
  return rule?.status === 'approved' ? 'approved' : 'pending'
}

function getRulesTabStatusLabel(status: string) {
  if (status === 'approved') return 'Approved'
  if (status === 'pending') return 'Pending'
  return 'Locked'
}

function getRegulationWindowStart(roundYear: number | null | undefined) {
  if (roundYear === 2030) return 2036
  if (roundYear === 2040) return 2041
  return 2026
}

function getRegulationWindowEnd(roundYear: number | null | undefined) {
  if (roundYear === 2030) return 2040
  if (roundYear === 2040) return 2050
  return 2030
}

function getRegulationWindowLabel(roundYear: number | null | undefined) {
  return `${getRegulationWindowStart(roundYear)}-${getRegulationWindowEnd(roundYear)}`
}

function getRegulationFreezeAnchorYear(roundYear: number | null | undefined) {
  if (roundYear === 2030) return 2035
  if (roundYear === 2040) return 2040
  return getRegulationWindowStart(roundYear)
}

function getOutlookHorizon(roundYear: number) {
  if (roundYear === 2026) return 5
  if (roundYear === 2030 || roundYear === 2040) return 10
  return 5
}

function formatCurrency(value: number) {
  const abs = Math.abs(value)
  const sign = value < 0 ? '-' : ''
  if (abs >= 1_000_000_000) return `${sign}$${(abs / 1_000_000_000).toFixed(3)}B`
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(1)}M`
  return `${sign}$${Math.round(abs).toLocaleString()}`
}

function formatShortTimestamp(value: string, language: Language) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'unknown'
  return date.toLocaleString(language === 'ja' ? 'ja-JP' : 'en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function navigate(path: string) {
  window.history.pushState({}, '', path)
  window.dispatchEvent(new PopStateEvent('popstate'))
}

export default App
