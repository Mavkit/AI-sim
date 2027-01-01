export default function Resident({
  i,
  color,
  verb,
}: {
  i: number
  color: string
  verb?: string
}) {
  return (
    <svg viewBox="0 0 40 48" aria-hidden="true" className={verb ?? ''}>
      <ellipse cx="20" cy="43" rx="15" ry="4" fill="#173638" opacity=".32" />
      <g stroke="#273443" strokeWidth="5" strokeLinecap="round">
        <path d="M15 34v8" />
        <path d="M25 34v8" />
      </g>
      <g className="torso" stroke="#263345" strokeWidth="1.6">
        <path d="M11 24L7 33M29 24l4 9" strokeWidth="5" strokeLinecap="round" />
        <path d="M10 35Q9 20 15 20H25Q31 20 30 35Z" fill={color} />
        <rect
          x="8"
          y="4"
          width="24"
          height="20"
          rx="9"
          fill={['#f6bd87', '#ae654a', '#e79e61', '#814638', '#ffdaaa'][i % 5]}
        />
        <path
          d={
            i % 2
              ? 'M7 16Q4 1 20 2Q34 0 33 15L24 9Q20 14 7 16'
              : 'M7 16Q3 2 19 2Q35 1 33 15L28 10L18 13L20 9Z'
          }
          fill={['#47332b', '#302d35', '#974c29', '#f4b94a'][i % 4]}
        />
        <path d="M15 16v2m10-2v2" strokeWidth="2.6" strokeLinecap="round" />
      </g>
    </svg>
  )
}
