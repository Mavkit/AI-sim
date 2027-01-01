import type { Ecology } from './Ecosystem'
import './wildlife.css'

const inhabitants = [
  ['forest', 'boar', 73, 105, 'Wild boar'],
  ['mountain', 'boar', 183, 83, 'Wild boar'],
  ['fields', 'rabbit', 274, 99, 'Rabbit'],
  ['fields', 'deer', 255, 62, 'Deer'],
  ['beach', 'crab', 103, 198, 'Crab'],
  ['beach', 'fish', 249, 224, 'Fish'],
  ['beach', 'bird', 80, 37, 'Gull'],
  ['lake', 'fish', 78, 148, 'Fish'],
] as const

function Animal({ kind }: { kind: string }) {
  switch (kind) {
    case 'boar':
      return (
        <>
          <path d="M-12 -7q-10 -7 -6 0q3 2 2 -2" fill="none" />
          <g strokeWidth="3.6" stroke="#412d2a" className="wild-legs">
            <path d="M-9 1v7m15 -7v7" />
            <path d="M-5 1v7m15 -7v7" />
          </g>
          <path
            fill="#704332"
            d="M-14 -1Q-17 -9 -9 -12l-2 -3 8 2 -1 -3 9 4Q13 -10 14 -2L10 4H-8Z"
          />
          <g className="wild-sniff">
            <path fill="#a56642" d="M3 -6L2 -14l7 4 4 -3 0 5 5 5 -1 6H7Z" />
            <ellipse cx="17" cy="0" rx="3.5" ry="3" fill="#f9b19b" />
            <circle cx="11" cy="-5" r="1.3" fill="#181a22" stroke="none" />
            <path fill="ivory" d="M9 1q4 1 5 -4q1 9 -5 4" strokeWidth=".7" />
          </g>
        </>
      )
    case 'deer':
      return (
        <>
          <g className="wild-legs" strokeWidth="2.2">
            <path d="M-7 -2v10M4 -2v10" />
            <path d="M-4 -2v10M7 -2v10" />
          </g>
          <path d="M-8 -5l-6 -5 2 6" fill="white" />
          <path
            fill="#c77635"
            d="M-10 -2Q-11 -10 4 -7L8 -17l-3 -5 6 3q4 -2 7 5l-6 2 -4 12Q0 4 -10 -2"
          />
          <path d="M12 -19l-1 -6 -4 -4m4 4 4 -4m-4 8 6 -4" fill="none" />
          <path d="M-7 -4h1m2 -2h1m2 2h1" stroke="ivory" strokeWidth="2" />
          <circle cx="14" cy="-16" r="1" />
        </>
      )
    case 'rabbit':
      return (
        <g fill="#fff4d8" className="wild-hop">
          <circle cx="-9" cy="3" r="3" />
          <path d="M-8 6Q-11 -4 1 -4Q-7 -21 2 -13L5 -6Q6 -21 10 -13L8 -5Q15 0 7 3L8 6Z" />
          <circle cx="7" cy="-1" r="1" />
        </g>
      )
    case 'crab':
      return (
        <g fill="#ff6644" stroke="#852f24">
          <path
            d="M-10 5l4 -5 -5 1m21 4 -4 -5 5 1M-6 0l-6 -6M6 0l6 -6"
            fill="none"
          />
          <path
            className="wild-pinch"
            d="M-10 -4q-8 0 -5 -8l3 4 3 -3q3 4 -1 7M10 -4q8 0 5 -8l-3 4 -3 -3q-3 4 1 7"
          />
          <ellipse rx="7" ry="5" />
          <path d="M-3 -3v1m6 -1v1" strokeWidth="2.5" stroke="#222" />
        </g>
      )
    case 'fish':
      return (
        <>
          <ellipse
            rx="14"
            ry="3"
            className="wild-ripple"
            fill="none"
            stroke="#ddffff"
          />
          <g className="wild-leap">
            <path
              d="M-6 0l-7 -5v10Z M-6 0Q2 -10 11 0Q4 9 -6 0"
              fill="#ffd65a"
              stroke="#944733"
            />
            <circle cx="6" cy="-1" r=".9" />
          </g>
        </>
      )
    default:
      return (
        <g className="wild-wing">
          <path
            d="M-16 -6Q-6 -10 0 0Q6 -10 16 -6Q5 -4 0 5Q-5 -4 -16 -6"
            fill="white"
            stroke="#265572"
          />
        </g>
      )
  }
}

export default function Wildlife({
  ecology,
  coast,
  group,
  phase,
  storm,
}: {
  ecology: Ecology
  coast: string
  group: string
  phase: number
  storm: boolean
}) {
  return (
    <svg
      viewBox="0 0 360 246"
      className="wildlife"
      aria-label={'Wildlife on island ' + group}
      stroke="#412d2a"
      strokeWidth="1.4"
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      {inhabitants.map(([habitat, kind, x, y, label], i) => {
        const count = ecology.sites[habitat + coast.slice(5)]?.stock[kind]
        if (!count) return null
        return (
          <g
            key={habitat + kind}
            transform={'translate(' + x + ' ' + y + ')'}
            style={
              {
                '--phase': -(phase * 2.3 + i * 1.7) + 's',
              } as React.CSSProperties
            }
          >
            <g className={'wild-' + kind}>
              <title>
                {label} · {habitat} · {count}
              </title>
              {!['fish', 'bird'].includes(kind) && (
                <ellipse
                  cy="7"
                  rx={kind === 'boar' ? 16 : 9}
                  ry="3"
                  fill="#162c24"
                  stroke="none"
                  opacity=".32"
                />
              )}
              <Animal kind={kind} />
            </g>
          </g>
        )
      })}
      {storm && (
        <g className="wild-rain" stroke="#ecfaff" opacity=".65">
          {Array.from({ length: 34 }, (_, i) => (
            <path
              key={i}
              d={
                'M' +
                (38 + ((i * 79) % 290)) +
                ' ' +
                (32 + ((i * 43) % 146)) +
                'l-5 11'
              }
            />
          ))}
        </g>
      )}
    </svg>
  )
}
