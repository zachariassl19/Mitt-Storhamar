import type { AttendancePlan, Game, GameDayRecord, Trip } from '../types'

export type GameFeatureKey = 'chl' | 'classic' | 'rivalry' | 'superfriday'

export interface GameFeature {
  key: GameFeatureKey
  label: string
}

function hasTeam(game: Game, team: string) {
  return game.homeTeam === team || game.awayTeam === team
}

export function isFridayGame(game: Game) {
  return new Intl.DateTimeFormat('en-US', {
    weekday: 'short',
    timeZone: 'Europe/Oslo',
  }).format(new Date(game.startsAt)) === 'Fri'
}

export function gameFeatures(game: Game): GameFeature[] {
  const features: GameFeature[] = []

  if (game.competition === 'CHL') {
    features.push({ key: 'chl', label: 'CHL · EUROPA' })
  }

  if (game.arena === 'Håkons Hall' || game.special?.toLowerCase().includes('håkons')) {
    features.push({ key: 'classic', label: 'HOCKEY CLASSIC' })
  }

  if (hasTeam(game, 'Vålerenga')) {
    features.push({ key: 'rivalry', label: 'RIVALOPPGJØR' })
  }

  // Presentasjonsregel i Mitt Storhamar: EHL-kamper på fredag får Superfredag-preg.
  if (game.competition === 'EHL' && isFridayGame(game)) {
    features.push({ key: 'superfriday', label: 'SUPERFREDAG' })
  }

  return features
}

export function gameFeatureClassNames(game: Game) {
  return gameFeatures(game).map((feature) => `event-${feature.key}`).join(' ')
}

export function gameStatusClass(
  game: Game,
  plan: AttendancePlan,
  record?: GameDayRecord,
  nowMs = Date.now(),
) {
  if (record?.completed) {
    if (record.attendanceActual === 'attended') return 'status-attended'
    if (record.attendanceActual === 'not_attended') return 'status-not-attended'
  }

  if (new Date(game.startsAt).getTime() < nowMs) return 'status-history-unset'

  if (plan === 'yes') return 'status-going'
  if (plan === 'maybe') return 'status-maybe'
  if (plan === 'no') return 'status-not-going'
  return 'status-unset'
}

/** Only confirmed attended games show whether their travel route has been saved. */
export function travelRegistrationStatus(
  gameId: string,
  record: GameDayRecord | undefined,
  trips: Trip[],
): 'saved' | 'missing' | null {
  if (!record?.completed || record.attendanceActual !== 'attended') return null
  return trips.some((trip) => trip.gameId === gameId) ? 'saved' : 'missing'
}

/** Scores are stored in official home-away order, never supporter order. */
export function storhamarResult(game: Game) {
  const home = game.homeTeam === 'Storhamar'
  if (!home && game.awayTeam !== 'Storhamar') return null
  if (typeof game.homeScore !== 'number' || typeof game.awayScore !== 'number') return null
  const goalsFor = home ? game.homeScore : game.awayScore
  const goalsAgainst = home ? game.awayScore : game.homeScore
  const win = goalsFor > goalsAgainst
  const tie = goalsFor === goalsAgainst
  const extra = game.decisionType === 'OT' || game.decisionType === 'SO'
  const known = extra || game.decisionType === 'REG' || Math.abs(goalsFor - goalsAgainst) > 1
  const points = game.competition !== 'EHL' || tie || !known ? null : win ? (extra ? 2 : 3) : (extra ? 1 : 0)
  const suffix = game.decisionType === 'OT' ? ' etter OT' : game.decisionType === 'SO' ? ' etter straffer' : ''
  return {
    goalsFor, goalsAgainst, points,
    tone: tie ? 'unknown' : win ? 'win' : extra ? 'extra-loss' : known ? 'loss' : 'unknown',
    label: tie ? 'Uavgjort' : (win ? 'Seier' : 'Tap') + suffix + (!known ? ' · avgjørelse ukjent' : ''),
  }
}
