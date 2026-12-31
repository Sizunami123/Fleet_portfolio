import ammoniaImage from './assets/ships/ship-ammonia-cutout.png'
import lngImage from './assets/ships/ship-lng-cutout.png'
import methanolImage from './assets/ships/ship-methanol-cutout.png'
import vlsfoImage from './assets/ships/ship-vlsfo-cutout.png'
import ammoniaProfileImage from './assets/profiles/ammonia-profile.jpg'
import lngProfileImage from './assets/profiles/lng-profile.jpg'
import methanolProfileImage from './assets/profiles/methanol-profile.jpg'
import vlsfoProfileImage from './assets/profiles/vlsfo-profile.jpg'
import type { Submission } from './types'

export const ORDER_UNIT_TOTAL = 10
export const RETENTION_WEIGHT = 0.75
export const NEW_ORDER_WEIGHT = 0.25

export type ShipTypeId = 'vlsfo' | 'lng' | 'methanol' | 'ammonia'
export type OrderUnits = Record<ShipTypeId, number>
export type FleetMix = Record<ShipTypeId, number>
export type ShipProfileRating = 1 | 2 | 3 | 4 | 5

export type ShipProfileRatings = {
  purchaseAffordability: ShipProfileRating
  fuelAffordability: ShipProfileRating
  costStability: ShipProfileRating
  lowCarbonPerformance: ShipProfileRating
}

export type ShipType = {
  id: ShipTypeId
  label: string
  color: string
  description: string
  profileDescription: string
  profileImage: string
  profileRatings: ShipProfileRatings
  backendIndex: number
  image: string
}

export const SHIP_TYPES: ShipType[] = [
  {
    id: 'vlsfo',
    label: 'Very low sulfur fuel oil',
    color: '#ff7a35',
    description: 'Conventional fuel pathway',
    profileDescription:
      'Very low sulfur fuel oil is a conventional marine fuel with mature technology and well-established supply infrastructure. It is easy to operate and involves relatively low initial uncertainty, but its lifecycle greenhouse gas intensity is high. Under stricter environmental regulation, these vessels are more likely to face compliance costs and profit pressure.',
    profileImage: vlsfoProfileImage,
    profileRatings: {
      purchaseAffordability: 5,
      fuelAffordability: 5,
      costStability: 5,
      lowCarbonPerformance: 1,
    },
    backendIndex: 0,
    image: vlsfoImage,
  },
  {
    id: 'lng',
    label: 'Liquefied natural gas',
    color: '#22d3ee',
    description: 'Lower-carbon transitional fuel',
    profileDescription:
      'Liquefied natural gas is often viewed as a transitional marine fuel. It can reduce some emissions compared with traditional fuel oil, but it remains a fossil fuel and its climate impact depends partly on methane leakage and fuel supply chains. It may perform well under moderate regulation, but its long-term advantage becomes less certain as environmental targets become stricter.',
    profileImage: lngProfileImage,
    profileRatings: {
      purchaseAffordability: 2,
      fuelAffordability: 5,
      costStability: 5,
      lowCarbonPerformance: 3,
    },
    backendIndex: 4,
    image: lngImage,
  },
  {
    id: 'methanol',
    label: 'Methanol',
    color: '#69e33f',
    description: 'Alternative fuel pathway',
    profileDescription:
      'Methanol is a liquid alternative fuel that can be integrated into ship fuel systems more easily than some gas-based options. Its decarbonization potential depends strongly on how the methanol is produced: fossil-based methanol offers limited benefits, while bio-methanol or e-methanol can significantly reduce lifecycle emissions. It represents a flexible but supply-dependent low-carbon pathway.',
    profileImage: methanolProfileImage,
    profileRatings: {
      purchaseAffordability: 4,
      fuelAffordability: 1,
      costStability: 1,
      lowCarbonPerformance: 5,
    },
    backendIndex: 7,
    image: methanolImage,
  },
  {
    id: 'ammonia',
    label: 'Ammonia',
    color: '#b46cff',
    description: 'Future zero-carbon fuel pathway',
    profileDescription:
      'Ammonia is a promising candidate for deep decarbonization because it contains no carbon and does not directly emit CO2 when used as fuel. However, it requires more complex fuel handling, safety management, and engine adaptation due to its toxicity and technical challenges. Its overall climate benefit also depends on whether the ammonia is produced through low-carbon or renewable pathways.',
    profileImage: ammoniaProfileImage,
    profileRatings: {
      purchaseAffordability: 3,
      fuelAffordability: 2,
      costStability: 1,
      lowCarbonPerformance: 5,
    },
    backendIndex: 8,
    image: ammoniaImage,
  },
]

export const DEFAULT_ORDER_UNITS: OrderUnits = {
  vlsfo: ORDER_UNIT_TOTAL,
  lng: 0,
  methanol: 0,
  ammonia: 0,
}

export const BASELINE_FLEET_MIX: FleetMix = {
  vlsfo: 7,
  lng: 2,
  methanol: 1,
  ammonia: 0,
}

export function totalOrderUnits(orderUnits: OrderUnits) {
  return SHIP_TYPES.reduce((sum, shipType) => sum + orderUnits[shipType.id], 0)
}

export function orderUnitsToMix(orderUnits: OrderUnits): FleetMix {
  return Object.fromEntries(
    SHIP_TYPES.map((shipType) => [
      shipType.id,
      orderUnits[shipType.id] / ORDER_UNIT_TOTAL,
    ]),
  ) as FleetMix
}

export function orderUnitsToCanonicalPortfolioRow(orderUnits: OrderUnits): number[] {
  const row = Array(9).fill(0)
  for (const shipType of SHIP_TYPES) {
    row[shipType.backendIndex] = orderUnits[shipType.id] / ORDER_UNIT_TOTAL
  }
  return row
}

export function canonicalPortfolioRowToOrderUnits(row: number[]): OrderUnits {
  const values = Object.fromEntries(
    SHIP_TYPES.map((shipType) => [
      shipType.id,
      Math.round((row[shipType.backendIndex] ?? 0) * ORDER_UNIT_TOTAL),
    ]),
  ) as OrderUnits
  return normalizeOrderUnits(values)
}

export function estimateFleetOutlook(
  currentMix: FleetMix,
  orderUnits: OrderUnits,
  options = { retentionWeight: RETENTION_WEIGHT, newOrderWeight: NEW_ORDER_WEIGHT },
): FleetMix {
  const orderMix = orderUnitsToMix(orderUnits)
  const estimated = Object.fromEntries(
    SHIP_TYPES.map((shipType) => {
      const id = shipType.id
      const value =
        currentMix[id] * options.retentionWeight +
        orderMix[id] * ORDER_UNIT_TOTAL * options.newOrderWeight
      return [id, value]
    }),
  ) as FleetMix
  return normalizeFleetMixToUnits(estimated, ORDER_UNIT_TOTAL)
}

export function currentFleetMixForRound(
  participantId: number,
  currentRound: number | null | undefined,
  submissions: Submission[],
): FleetMix {
  let mix = { ...BASELINE_FLEET_MIX }
  if (!currentRound) return mix

  const previousSubmissions = submissions
    .filter(
      (submission) =>
        submission.participant_id === participantId &&
        submission.round_year < currentRound,
    )
    .sort((a, b) => a.round_year - b.round_year)

  for (const submission of previousSubmissions) {
    mix = estimateFleetOutlook(mix, canonicalPortfolioRowToOrderUnits(submission.portfolio_row))
  }

  return mix
}

export function normalizeOrderUnits(orderUnits: OrderUnits): OrderUnits {
  const entries = SHIP_TYPES.map((shipType) => [
    shipType.id,
    Math.max(0, Math.round(orderUnits[shipType.id] ?? 0)),
  ]) as [ShipTypeId, number][]
  const total = entries.reduce((sum, [, value]) => sum + value, 0)
  if (total === ORDER_UNIT_TOTAL) return Object.fromEntries(entries) as OrderUnits
  if (total === 0) return { ...DEFAULT_ORDER_UNITS }

  const scaled = entries.map(([id, value]) => [
    id,
    Math.round((value / total) * ORDER_UNIT_TOTAL),
  ]) as [ShipTypeId, number][]
  let diff = ORDER_UNIT_TOTAL - scaled.reduce((sum, [, value]) => sum + value, 0)
  const sorted = [...scaled].sort((a, b) => b[1] - a[1])

  while (diff !== 0) {
    for (const [id] of sorted) {
      if (diff === 0) break
      const item = scaled.find(([itemId]) => itemId === id)
      if (!item) continue
      if (diff > 0) {
        item[1] += 1
        diff -= 1
      } else if (item[1] > 0) {
        item[1] -= 1
        diff += 1
      }
    }
  }

  return Object.fromEntries(scaled) as OrderUnits
}

function normalizeFleetMixToUnits(mix: FleetMix, targetTotal: number): FleetMix {
  const total = SHIP_TYPES.reduce((sum, shipType) => sum + mix[shipType.id], 0)
  if (total <= 0) return { ...BASELINE_FLEET_MIX }
  return Object.fromEntries(
    SHIP_TYPES.map((shipType) => [
      shipType.id,
      (mix[shipType.id] / total) * targetTotal,
    ]),
  ) as FleetMix
}
