import type {
  ActiveSession,
  GfsScenarioId,
  Language,
  Metadata,
  Participant,
  WorkshopSession,
  WorkshopState,
} from './types'

const API_OVERRIDE_PARAM = 'api'
const API_OVERRIDE_STORAGE_KEY = 'fleet-api-base'

export function getApiBase() {
  const runtimeOverride = getRuntimeApiOverride()
  const envBase = import.meta.env.VITE_API_BASE
  return normalizeApiBase(runtimeOverride ?? envBase ?? '/api')
}

export function getApiShareQuery() {
  const runtimeOverride = getRuntimeApiOverride()
  if (!runtimeOverride) return ''
  return `${API_OVERRIDE_PARAM}=${encodeURIComponent(runtimeOverride)}`
}

function getRuntimeApiOverride() {
  if (typeof window === 'undefined') return null

  const urlOverride = new URLSearchParams(window.location.search).get(API_OVERRIDE_PARAM)
  if (urlOverride) {
    const normalized = normalizeApiBase(urlOverride)
    window.localStorage.setItem(API_OVERRIDE_STORAGE_KEY, normalized)
    return normalized
  }

  return window.localStorage.getItem(API_OVERRIDE_STORAGE_KEY)
}

function normalizeApiBase(value: string) {
  return value.replace(/\/+$/, '')
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${getApiBase()}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
    ...init,
  })

  if (!response.ok) {
    let message = response.statusText
    try {
      const payload = await response.json()
      message = payload.detail ?? message
    } catch {
      // Keep the HTTP status text.
    }
    throw new Error(message)
  }

  return response.json()
}

export const api = {
  metadata: () => request<Metadata>('/metadata'),

  createSession: (payload: { title: string; language: Language; simulation_seed?: number | null }) =>
    request<WorkshopSession>('/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listSessions: () => request<ActiveSession[]>('/sessions'),

  listPresenterSessions: () => request<ActiveSession[]>('/presenter/sessions'),

  getParticipantState: (code: string) => request<WorkshopState>(`/sessions/${code}`),

  getPresenterState: (sessionId: number) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}`),

  deleteSession: (sessionId: number) =>
    request<{ deleted: boolean; session_id: number }>(`/presenter/sessions/${sessionId}`, {
      method: 'DELETE',
    }),

  deleteAllSessions: () =>
    request<{ deleted: number; session_ids: number[] }>('/presenter/sessions', {
      method: 'DELETE',
    }),

  joinSession: (code: string, name: string) =>
    request<{ session: WorkshopSession; participant: Participant }>(`/sessions/${code}/join`, {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),

  openRound: (sessionId: number, roundYear: number) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/open-round`, {
      method: 'POST',
      body: JSON.stringify({ round_year: roundYear }),
    }),

  lockRound: (sessionId: number) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/lock-round`, {
      method: 'POST',
    }),

  setResultsPublic: (sessionId: number, resultsPublic: boolean) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/results-public`, {
      method: 'POST',
      body: JSON.stringify({ results_public: resultsPublic }),
    }),

  setReportPublic: (sessionId: number, reportPublic: boolean) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/report-public`, {
      method: 'POST',
      body: JSON.stringify({ report_public: reportPublic }),
    }),

  setReportEmissionsPublic: (sessionId: number, reportEmissionsPublic: boolean) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/report-emissions-public`, {
      method: 'POST',
      body: JSON.stringify({ report_emissions_public: reportEmissionsPublic }),
    }),

  setDebugParticipantCount: (sessionId: number, count: number) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/debug-participants/count`, {
      method: 'POST',
      body: JSON.stringify({ count }),
    }),

  setGroupCount: (sessionId: number, count: number) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/groups/count`, {
      method: 'POST',
      body: JSON.stringify({ count }),
    }),

  assignParticipantGroup: (sessionId: number, participantId: number, groupId: number | null) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/participants/${participantId}/group`, {
      method: 'POST',
      body: JSON.stringify({ group_id: groupId }),
    }),

  proposeGfsPath: (code: string, participantId: number, scenarioId: GfsScenarioId) =>
    request<WorkshopState>(`/sessions/${code}/gfs-path/propose`, {
      method: 'POST',
      body: JSON.stringify({
        participant_id: participantId,
        scenario_id: scenarioId,
      }),
    }),

  voteGfsPath: (code: string, participantId: number, vote: GfsScenarioId) =>
    request<WorkshopState>(`/sessions/${code}/gfs-path/vote`, {
      method: 'POST',
      body: JSON.stringify({
        participant_id: participantId,
        vote,
      }),
    }),

  submitPortfolio: (code: string, participantId: number, portfolioRow: number[]) =>
    request<WorkshopState>(`/sessions/${code}/submit`, {
      method: 'POST',
      body: JSON.stringify({
        participant_id: participantId,
        portfolio_row: portfolioRow,
      }),
    }),

  simulate: (sessionId: number, seed?: number) =>
    request<WorkshopState>(`/presenter/sessions/${sessionId}/simulate`, {
      method: 'POST',
      body: JSON.stringify(seed === undefined ? {} : { seed }),
    }),
}
