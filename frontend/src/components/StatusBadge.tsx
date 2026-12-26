import React from "react";

const MAP: Record<string, { label: string; cls: string }> = {
  enrolled: { label: "Enrolled", cls: "badge-info" },
  collecting: { label: "Collecting", cls: "badge-sage" },
  reward_earned: { label: "Reward Ready", cls: "badge-warn" },
  redeemed: { label: "Redeemed", cls: "badge-success" },
  synced: { label: "Wallet Synced", cls: "badge-success" },
  pending: { label: "Sync Pending", cls: "badge-info" },
  failed: { label: "Retry Queued", cls: "badge-danger" },
  completed: { label: "Synced", cls: "badge-success" },
  sent: { label: "Sent", cls: "badge-success" },
  skipped_no_consent: { label: "No Consent", cls: "badge-neutral" },
  skipped_cooldown: { label: "Weekly Limit", cls: "badge-info" },
  active: { label: "Active", cls: "badge-success" },
  inactive: { label: "Inactive", cls: "badge-danger" },
  admin: { label: "Admin", cls: "badge-info" },
  owner: { label: "Owner", cls: "badge-sage" },
  staff: { label: "Staff", cls: "badge-neutral" },
};

export function StatusBadge({ value }: { value: string }) {
  const entry = MAP[value] || { label: value, cls: "badge-neutral" };
  return <span className={`badge ${entry.cls}`}>{entry.label}</span>;
}
