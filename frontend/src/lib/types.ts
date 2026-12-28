export type Role = "admin" | "owner" | "staff";

export interface UserSummary {
  id: string;
  name: string;
  email: string;
  role: Role;
  cafe_id: string | null;
  cafe_name: string | null;
  cafe_slug: string | null;
  is_active: boolean;
  last_login_at: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserSummary;
}

export interface CafePublic {
  id: string;
  name: string;
  slug: string;
  description: string;
  address: string;
  stamps_required: number;
  reward: string;
  cooldown_minutes: number;
  daily_stamp_limit: number;
  brand_color: string;
  is_active: boolean;
  nearby_message: string;
}

export interface CafeDetail extends CafePublic {
  inactivity_days: number;
  latitude: number | null;
  longitude: number | null;
  wallet_class_id: string | null;
  wallet_provider: string;
  tier: string;
  simulate_wallet_failure: boolean;
  created_at: string;
  updated_at: string;
}

export interface CardData {
  membership_id: string;
  card_token: string;
  cafe_id: string;
  cafe_name: string;
  cafe_slug: string;
  cafe_address: string;
  brand_color: string;
  customer_name: string;
  customer_phone_masked: string;
  status: "enrolled" | "collecting" | "reward_earned" | "redeemed";
  stamp_balance: number;
  stamps_required: number;
  reward: string;
  reward_available: boolean;
  lifetime_stamps: number;
  lifetime_redemptions: number;
  marketing_consent: boolean;
  nearby_consent: boolean;
  opted_out_at: string | null;
  wallet_sync_status: "pending" | "synced" | "failed";
  wallet_object_id: string | null;
  wallet_last_error: string | null;
  wallet_retry_count: number;
  last_visit_at: string | null;
  created_at: string;
  save_to_wallet_url: string;
  web_card_url: string;
  wallet_mode: string;
  customer_token?: string | null;
  already_member: boolean;
}

export interface WalletLinkData {
  mode: "google_wallet_live" | "google_wallet_sandbox";
  save_url: string;
  object_id: string;
  class_id: string;
  payload_preview: Record<string, unknown>;
  apple_wallet_status: string;
  note: string;
}

export interface ScanLookupData {
  membership_id: string;
  card_token: string;
  customer_name: string;
  customer_phone_masked: string;
  status: string;
  stamp_balance: number;
  stamps_required: number;
  reward: string;
  reward_available: boolean;
  can_stamp: boolean;
  can_redeem: boolean;
  cooldown_remaining_seconds: number;
  stamps_today: number;
  daily_stamp_limit: number;
  block_reason: string | null;
  last_visit_at: string | null;
  wallet_sync_status: string;
  wallet_retry_count: number;
  recent_events: { kind: string; label: string; at: string }[];
}

export interface StampResult {
  id: string;
  membership_id: string;
  card_token: string;
  customer_name: string;
  stamp_balance: number;
  stamps_required: number;
  status: string;
  reward_available: boolean;
  idempotent_replay: boolean;
  wallet_sync_status: string;
  wallet_error: string | null;
  latency_ms: number;
  created_at: string;
}

export interface RedeemResult {
  id: string;
  membership_id: string;
  card_token: string;
  customer_name: string;
  stamps_spent: number;
  reward_label: string;
  stamp_balance: number;
  stamps_required: number;
  status: string;
  idempotent_replay: boolean;
  wallet_sync_status: string;
  wallet_error: string | null;
  latency_ms: number;
  redeemed_at: string;
}

export interface MemberSummary {
  id: string;
  card_token: string;
  customer_name: string;
  phone_masked: string;
  email: string | null;
  status: string;
  stamp_balance: number;
  stamps_required: number;
  lifetime_stamps: number;
  lifetime_redemptions: number;
  marketing_consent: boolean;
  nearby_consent: boolean;
  wallet_sync_status: string;
  wallet_retry_count: number;
  last_visit_at: string | null;
  days_since_visit: number | null;
  is_inactive: boolean;
  created_at: string;
}

export interface DashboardData {
  cafe: {
    id: string;
    name: string;
    slug: string;
    stamps_required: number;
    reward: string;
    cooldown_minutes: number;
    daily_stamp_limit: number;
    inactivity_days: number;
    simulate_wallet_failure: boolean;
    brand_color: string;
  };
  summary: {
    total_members: number;
    active_members: number;
    inactive_members: number;
    rewards_ready: number;
    total_stamps: number;
    total_redemptions: number;
    retention_rate: number;
    repeat_rate: number;
    consent_rate: number;
    consented_members: number;
    messages_sent: number;
    wallet_failed_count: number;
    pending_outbox_jobs: number;
  };
  daily_series: { date: string; label: string; stamps: number; redemptions: number }[];
  weekday_demand: { day: string; visits: number }[];
  recent_redemptions: { id: string; reward_label: string; stamps_spent: number; redeemed_at: string }[];
}

export interface EngagementRunResult {
  job_type: string;
  sent: number;
  skipped_no_consent: number;
  skipped_cooldown: number;
  total_considered: number;
  week_key: string;
  messages: { membership_id: string; customer_name: string; status: string; content?: string; reason?: string }[];
}

export interface AuditLogEntry {
  id: string;
  cafe_id?: string | null;
  action: string;
  actor_label: string;
  entity_type: string;
  entity_id?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export interface OutboxJob {
  id: string;
  membership_id: string;
  operation: string;
  status: string;
  attempts: number;
  last_error: string | null;
  next_retry_at: string;
  created_at: string;
}

export interface MessageEntry {
  id: string;
  membership_id: string;
  type: string;
  channel: string;
  status: string;
  content: string;
  idempotency_key: string | null;
  sent_at: string;
}

export interface AdminOverview {
  summary: {
    total_cafes: number;
    active_cafes: number;
    total_members: number;
    total_stamps: number;
    total_redemptions: number;
  };
  cafes: {
    id: string;
    name: string;
    slug: string;
    address: string;
    tier: string;
    is_active: boolean;
    stamps_required: number;
    reward: string;
    brand_color: string;
    simulate_wallet_failure: boolean;
    member_count: number;
    stamp_count: number;
    redemption_count: number;
    staff_count: number;
    failed_wallet_jobs: number;
    created_at: string;
  }[];
}
