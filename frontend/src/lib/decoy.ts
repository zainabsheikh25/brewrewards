// Dummy data shown to a trapped intruder. Nothing here comes from the real database.
import type { CafeDetail, DashboardData, MemberSummary, UserSummary } from "./types";

const names = ["Alex Rivera", "Jordan Lee", "Sam Patel", "Taylor Kim", "Morgan Cruz", "Riley Shah"];
const stamps = [5, 2, 7, 0, 4, 8];
const day = (ago: number) => new Date(Date.now() - ago * 86400000);

const members: MemberSummary[] = names.map((name, i) => ({
  id: `demo-${i}`, card_token: `BR-DOPPEL-${1000 + i}`, customer_name: name, phone_masked: `+92•••••${100 + i}`,
  email: null, status: stamps[i] >= 8 ? "reward_earned" : "collecting", stamp_balance: stamps[i], stamps_required: 8,
  lifetime_stamps: stamps[i] + 6, lifetime_redemptions: i % 2, marketing_consent: i % 3 !== 0,
  nearby_consent: i % 2 === 0, wallet_sync_status: "synced", wallet_retry_count: 0,
  last_visit_at: day(i * 3).toISOString(), days_since_visit: i * 3, is_inactive: i > 3, created_at: day(60).toISOString(),
}));

const cafe = {
  id: "doppelganger", slug: "doppelganger", name: "Doppelganger", address: "12 Sample Street", city: "Lahore",
  description: "", brand_color: "#3e6254", stamps_required: 8, reward: "Free handcrafted coffee",
  cooldown_minutes: 30, daily_stamp_limit: 3, inactivity_days: 14, nearby_message: "Fresh coffee is waiting for you.",
  latitude: null, longitude: null, wallet_class_id: null, wallet_provider: "google", tier: "starter",
  simulate_wallet_failure: false, is_active: true, created_at: day(90).toISOString(), updated_at: day(1).toISOString(),
} as unknown as CafeDetail;

const analytics: DashboardData = {
  cafe,
  summary: {
    total_members: 6, active_members: 4, inactive_members: 2, rewards_ready: 1, total_stamps: 62,
    total_redemptions: 3, retention_rate: 66.7, repeat_rate: 83.3, consent_rate: 66.7, consented_members: 4,
    messages_sent: 0, wallet_failed_count: 0, pending_outbox_jobs: 0,
  },
  daily_series: Array.from({ length: 14 }, (_, i) => ({
    date: day(13 - i).toISOString().slice(0, 10),
    label: day(13 - i).toLocaleDateString("en-US", { month: "short", day: "numeric" }),
    stamps: 3 + ((i * 5) % 7), redemptions: i % 4 === 0 ? 1 : 0,
  })),
  weekday_demand: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d, i) => ({ day: d, visits: 3 + ((i * 3) % 5) })),
  recent_redemptions: [],
};

const staff: UserSummary[] = [
  { id: "s1", name: "Casey Demo", email: "casey@doppelganger.example", role: "staff", cafe_id: cafe.id, cafe_name: cafe.name, cafe_slug: cafe.slug, is_active: true, last_login_at: day(1).toISOString() },
];

/** Returns what the fake owner board should show, plus the name of the section for the activity log. */
export function decoyResponse(path: string, method: string): { section: string; data: unknown } | null {
  const route = path.split("?")[0];
  if (method !== "GET") return { section: "Tried to change data", data: null };
  if (route.endsWith("/analytics")) return { section: "Overview", data: analytics };
  if (route.endsWith("/settings")) return { section: "Reward rules", data: cafe };
  if (route.endsWith("/members")) return { section: "Member list", data: members };
  if (route.endsWith("/staff")) return { section: "Staff accounts", data: staff };
  if (route.endsWith("/messages") || route.endsWith("/audit-logs")) return { section: "", data: [] };
  return null;
}
