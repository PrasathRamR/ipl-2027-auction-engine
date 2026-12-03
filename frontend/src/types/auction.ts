export type AuctionStatus = "UPCOMING" | "ON_HAMMER" | "SOLD" | "UNSOLD" | "RECALLED";
export type BidHeat = "STEAL" | "UNDERVALUED" | "FAIR" | "STRETCH" | "OVERPAY";
export type RecommendationAction = "STRONG_BUY" | "BID" | "CAUTION" | "WALK_AWAY" | "INELIGIBLE";
export type ThreatLevel = "HIGH" | "MEDIUM" | "LOW" | "OUT";
export type FeedHealthStatus = "LIVE" | "DEGRADED" | "IDLE" | "OFFLINE";
export type EventType =
  | "LOT_OPENED"
  | "BID_PLACED"
  | "PLAYER_SOLD"
  | "PLAYER_UNSOLD"
  | "LOT_RECALLED_ACCELERATED"
  | "EVENT_VOIDED"
  | "EVENT_CORRECTED";

export type FeedSource =
  | "operator_console"
  | "replay_simulator"
  | "external_api"
  | "external_webhook";

export interface BidIncrementSlab {
  up_to_lakhs: number;
  increment_lakhs: number;
}

export interface AuctionConfigData {
  season_code: string;
  auction_name: string;
  auction_date: string;
  venue: string;
  purse_cap_lakhs: number;
  min_squad_size: number;
  max_squad_size: number;
  max_overseas: number;
  min_base_price_lakhs: number;
  rtm_enabled: boolean;
  impact_player_enabled: boolean;
  bid_increment_slabs: BidIncrementSlab[];
  archetypes: string[];
  ideal_starter_targets: Record<string, number>;
}

export interface PlayerMetricsView {
  vorp_overall: number;
  pp_impact: number;
  mid_impact: number;
  death_impact: number;
  availability_factor: number;
  intrinsic_value_lakhs: number;
}

export interface RetainedPlayerView {
  full_name: string;
  nationality: string;
  is_overseas: boolean;
  primary_role: string;
  acquisition_type: string;
  is_captain: boolean;
  vorp_overall: number;
  tactical_archetypes: Record<string, number>;
}

export interface PlayerView {
  id: string;
  lot_number: number;
  set_number: number;
  set_code: string;
  set_category: string;
  full_name: string;
  nationality: string;
  is_overseas: boolean;
  is_capped: boolean;
  primary_role: string;
  tactical_archetypes: Record<string, number>;
  base_price_lakhs: number;
  auction_status: AuctionStatus;
  sold_to_franchise: string | null;
  sold_price_lakhs: number | null;
  metrics: PlayerMetricsView;
  age?: number | null;
  batting_hand?: string;
  bowling_style?: string;
  prev_team_2026?: string;
}

export interface FranchiseStateView {
  code: string;
  name: string;
  primary_color: string;
  home_venue: string;
  retained_spend_lakhs: number;
  remaining_purse_lakhs: number;
  squad_count: number;
  indian_count: number;
  overseas_count: number;
  open_slots: number;
  open_overseas_slots: number;
  max_legal_bid_indian_lakhs: number;
  max_legal_bid_overseas_lakhs: number;
  venue_profile_weights: Record<string, number>;
  archetype_coverage: Record<string, number>;
  archetype_gap_urgency: Record<string, number>;
  retained_players: RetainedPlayerView[];
  acquired_player_ids: string[];
}

export interface RecentBidItem {
  seq_id: number;
  event_id: string;
  franchise_code: string;
  bid_amount_lakhs: number;
  source: string;
  actor_name: string | null;
  occurred_at: string;
}

export interface ActiveLotView {
  player_id: string;
  lot_number: number;
  player_name: string;
  primary_role: string;
  is_overseas: boolean;
  base_price_lakhs: number;
  current_bid_lakhs: number;
  leading_franchise: string | null;
  next_min_bid_lakhs: number;
  bid_count: number;
  round_type: string;
  recent_bids: RecentBidItem[];
}

export interface RivalThreat {
  franchise_code: string;
  franchise_name: string;
  threat_level: ThreatLevel;
  bid_probability: number;
  estimated_ceiling_lakhs: number;
  remaining_purse_lakhs: number;
  max_legal_bid_lakhs: number;
  marginal_gain: number;
  reason: string;
}

export interface FallbackTarget {
  player_id: string;
  lot_number: number;
  full_name: string;
  nationality: string;
  is_overseas: boolean;
  primary_role: string;
  expected_price_lakhs: number;
  projected_savings_lakhs: number;
  similarity_score: number;
  vorp_overall: number;
}

export interface ValuationSnapshotView {
  seq_id: number;
  player_id: string;
  target_franchise_code: string;
  current_bid_lakhs: number;
  next_bid_lakhs: number;
  intrinsic_value_lakhs: number;
  fair_value_lakhs: number;
  max_bid_ceiling_lakhs: number;
  max_legal_bid_lakhs: number;
  scarcity_multiplier: number;
  marginal_squad_gain: number;
  opportunity_cost_lakhs: number;
  bid_heat: BidHeat;
  recommendation: RecommendationAction;
  recommendation_rationale: string;
  solve_time_ms: number;
  rival_threats: RivalThreat[];
  fallback_targets: FallbackTarget[];
}

export interface ArchetypeScarcityItem {
  archetype: string;
  remaining_total: number;
  remaining_indian: number;
  remaining_overseas: number;
  quality_supply: number;
  demand_pressure: number;
  scarcity_index: number;
  inflation_multiplier: number;
  neediest_franchises: string[];
}

export interface ScarcityRadarView {
  seq_id: number;
  liquidity_ratio: number;
  total_remaining_purse_lakhs: number;
  total_open_slots: number;
  total_open_overseas_slots: number;
  remaining_players: number;
  archetypes: ArchetypeScarcityItem[];
}

export interface AuctionEventDraft {
  event_id?: string;
  event_type: EventType;
  source?: FeedSource;
  source_priority?: number;
  actor_name?: string | null;
  occurred_at?: string;
  player_id?: string | null;
  franchise_code?: string | null;
  supersedes_event_id?: string | null;
  payload?: Record<string, unknown>;
}

export interface AuctionEventRecord {
  seq_id: number;
  event_id: string;
  event_type: EventType;
  source: FeedSource;
  source_priority: number;
  actor_name: string | null;
  occurred_at: string;
  ingested_at: string;
  player_id: string | null;
  franchise_code: string | null;
  supersedes_event_id: string | null;
  is_voided: boolean;
  payload: Record<string, unknown>;
}

export interface OnlineUserView {
  client_id: string;
  user_name: string;
  war_room_franchise: string;
  connected_at: string;
  actions_count: number;
}

export interface FeedHealthItem {
  adapter_name: string;
  source: string;
  priority: number;
  status: FeedHealthStatus;
  last_event_at: string | null;
  events_ingested: number;
  errors: number;
}

export interface AuctionSummary {
  season_code: string;
  auction_name: string;
  auction_date: string;
  venue: string;
  total_players: number;
  sold_count: number;
  unsold_count: number;
  remaining_count: number;
  total_auction_spend_lakhs: number;
  total_remaining_purse_lakhs: number;
  highest_sale: {
    player_name: string;
    franchise_code: string;
    price_lakhs: number;
  } | null;
}

export interface WarRoomState {
  seq_id: number;
  target_franchise_code: string;
  storage_mode?: "upstash_redis" | "local_fallback";
  active_lot: ActiveLotView | null;
  active_valuation: ValuationSnapshotView | null;
  franchises: FranchiseStateView[];
  scarcity: ScarcityRadarView;
  recent_events: AuctionEventRecord[];
  feed_health: FeedHealthItem[];
  online_users: OnlineUserView[];
  user_contributions: Record<string, number>;
  auction_summary: AuctionSummary;
}
