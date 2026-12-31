export type Language = 'en' | 'ja'

export type SessionStatus =
  | 'lobby'
  | 'round_open'
  | 'round_locked'
  | 'round_results'
  | 'final_results'

export type WorkshopSession = {
  id: number
  code: string
  title: string
  status: SessionStatus
  current_round: number | null
  language: Language
  results_public: number
  report_public: number
  report_emissions_public: number
  simulation_seed: number | null
  manual_groups: number
  created_at: string
  updated_at: string
}

export type ActiveSession = WorkshopSession & {
  participant_count: number
  group_count?: number
  submission_count?: number
  result_count?: number
}

export type Participant = {
  id: number
  session_id: number
  group_id: number | null
  group_name: string | null
  group_position: number | null
  name: string
  status: 'joined' | 'answering' | 'submitted'
  is_debug: number
  created_at: string
  updated_at: string
}

export type WorkshopGroup = {
  id: number
  session_id: number
  name: string
  position: number
  member_count: number
  created_at: string
  updated_at: string
}

export type GfsRuleVote = {
  id: number
  rule_id: number
  participant_id: number
  participant_name: string
  vote: GfsScenarioId
  created_at: string
  updated_at: string
}

export type GfsRule = {
  id: number
  session_id: number
  group_id: number
  group_name: string
  group_position: number
  round_year: number
  proposed_scenario: GfsScenarioId
  proposed_by_participant_id: number
  proposed_by_name: string
  status: 'voting' | 'approved'
  approved_scenario: GfsScenarioId | null
  approved_at: string | null
  accept_count: number
  reject_count: number
  scenario_counts: Record<GfsScenarioId, number>
  votes: GfsRuleVote[]
  created_at: string
  updated_at: string
}

export type GfsScenarioId =
  | 'steady_tightening'
  | 'accelerated_tightening'
  | 'freeze_targets'

export type GfsPathPoint = {
  year: number
  direct_target: number | null
  base_target: number | null
}

export type GfsPolicyOption = {
  id: GfsScenarioId
  label: string
  ambition_factor: number
  description: string
  path: GfsPathPoint[]
}

export type Submission = {
  id: number
  session_id: number
  participant_id: number
  participant_name: string
  round_year: number
  portfolio_row: number[]
  submitted_at: string
}

export type AnnualResult = {
  year: number
  profit: number
  adjusted_profit: number
  external_carbon_tax: number
  ghg: number
  sales?: number
  cost_fuel?: number
  cost_vessel?: number
  cost_variable?: number
  cost_other?: number
  cost_total?: number
  compliance_cost?: number
  fee1: number
  fee2: number
  rebate: number
  supply: number
  supply_market?: number
  demand?: number
  rate_freight?: number
  price_fuel_vlsfo?: number
  price_fuel_lng?: number
  price_fuel_methanol?: number
  price_fuel_ammonia?: number
  num_vessel_vlsfo?: number
  num_vessel_lng?: number
  num_vessel_methanol?: number
  num_vessel_ammonia?: number
  fleet_share_vlsfo?: number
  fleet_share_lng?: number
  fleet_share_methanol?: number
  fleet_share_ammonia?: number
  num_new_vessel_vlsfo?: number
  num_new_vessel_lng?: number
  num_new_vessel_methanol?: number
  num_new_vessel_ammonia?: number
  gfs_direct_target?: number | null
  gfs_base_target?: number | null
  gfi_vlsfo?: number
  gfi_lng?: number
  gfi_methanol?: number
  gfi_ammonia?: number
}

export type ExternalityResult = {
  year: number
  total_ghg: number
  target_ghg: number
  excess_ghg: number
  tax_pool: number
}

export type SimulationResultPayload = {
  participant_id: number
  participant_name: string
  profit: number
  baseline_profit: number
  external_carbon_tax: number
  gfs_compliance_cost?: number
  ghg: number
  portfolio: number[][]
  gfs_scenarios?: Partial<Record<number, GfsScenarioId>>
  display_start_year?: number
  display_end_year?: number
  annual: AnnualResult[]
  annual_externality: ExternalityResult[]
}

export type SimulationResult = {
  id: number
  session_id: number
  participant_id: number
  participant_name: string
  profit: number
  baseline_profit: number
  external_carbon_tax: number
  ghg: number
  created_at: string
  result: SimulationResultPayload
}

export type WorkshopState = {
  session: WorkshopSession
  groups: WorkshopGroup[]
  gfs_rules: GfsRule[]
  gfs_policy_options: GfsPolicyOption[]
  participants: Participant[]
  submissions: Submission[]
  results: SimulationResult[]
  progress: {
    total: number
    submitted: number
    answering: number
  }
  round_years: number[]
}

export type Metadata = {
  round_years: number[]
  portfolio_options: string[]
  num_portfolio_options: number
  gfs_policy_options: GfsPolicyOption[]
}
