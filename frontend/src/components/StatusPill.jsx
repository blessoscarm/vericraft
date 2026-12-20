import React from 'react'
import { statusLabel } from '../lib/format.js'

// Neutral, reuseable status badge used for contracts, milestones and variations.
export default function StatusPill({ status, className = '' }) {
  return (
    <span className={`badge bg-light border status-pill text-dark ${className}`}>
      {statusLabel(status)}
    </span>
  )
}
