const ICONS = {
  CONSTITUTION: '📜', LAW: '⚖️', REGULATION: '📋', PRESIDENTIAL_DECREES: '🏛️',
}

export default function Badge({ docType, T }) {
  const valid = ['CONSTITUTION', 'LAW', 'REGULATION', 'PRESIDENTIAL_DECREES']
  const cls   = valid.includes(docType) ? `badge badge-${docType}` : 'badge badge-default'
  const icon  = ICONS[docType] ?? '📄'
  const label = T?.badge_labels?.[docType] ?? docType.replace(/_/g, ' ')
  return <span className={cls}>{icon} {label}</span>
}
