// Shared formatting + label helpers used across the VeriCraft UI.

export function money(n) {
  return '₦' + Number(n || 0).toLocaleString('en-NG', { maximumFractionDigits: 2 })
}

export const CONTRACT_STATUS = {
  awaiting_artisan: 'Awaiting artisan',
  awaiting_funding: 'Awaiting funding',
  active: 'In progress',
  completed: 'Completed',
  cancelled: 'Cancelled',
  disputed: 'Disputed',
}

export const MILESTONE_STATUS = {
  pending: 'Pending',
  submitted: 'Submitted',
  approved: 'Approved',
  rejected: 'Rejected',
}

export const VARIATION_STATUS = {
  pending: 'Pending',
  approved: 'Approved',
  rejected: 'Rejected',
  applied: 'Applied',
}

// Returns the best label for a status key across the known enums.
export function statusLabel(key) {
  return (
    CONTRACT_STATUS[key] ||
    MILESTONE_STATUS[key] ||
    VARIATION_STATUS[key] ||
    (key || '').toString().replace(/_/g, ' ')
  )
}

// True for media URLs that should render as <video> rather than <img>.
export function isVideo(url) {
  return /\.(mp4|mov|webm)$/i.test(url || '')
}
