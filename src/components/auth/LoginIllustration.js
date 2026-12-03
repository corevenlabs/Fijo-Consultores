// Native vector artwork keeps the login sharp and lets individual elements move.
export default function LoginIllustration({ scene }) {
  const prefix = `login-art-${scene}`;
  return (
    <svg className={`login-illustration illustration-${scene}`} viewBox="0 0 660 500" fill="none" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${prefix}-glass`} x1="210" y1="110" x2="465" y2="390" gradientUnits="userSpaceOnUse">
          <stop stopColor="#f5fff5" stopOpacity=".96" /><stop offset="1" stopColor="#b2ddc1" stopOpacity=".65" />
        </linearGradient>
        <linearGradient id={`${prefix}-ribbon`} x1="80" y1="100" x2="550" y2="390" gradientUnits="userSpaceOnUse">
          <stop stopColor="#d8ffcb" stopOpacity=".05" /><stop offset=".48" stopColor="#c9ffc2" stopOpacity=".65" /><stop offset="1" stopColor="#b5f7ce" stopOpacity=".05" />
        </linearGradient>
        <linearGradient id={`${prefix}-tile`} x1="0" y1="0" x2="1" y2="1">
          <stop stopColor="#f0fff0" stopOpacity=".95" /><stop offset="1" stopColor="#d2f1d8" stopOpacity=".64" />
        </linearGradient>
        <filter id={`${prefix}-shadow`} x="-50%" y="-50%" width="200%" height="220%"><feDropShadow dx="0" dy="20" stdDeviation="18" floodColor="#032e20" floodOpacity=".22" /></filter>
      </defs>
      <g className="art-orbits">
        <ellipse cx="333" cy="246" rx="270" ry="126" transform="rotate(-26 333 246)" stroke={`url(#${prefix}-ribbon)`} strokeWidth="34" />
        <ellipse cx="333" cy="246" rx="288" ry="143" transform="rotate(-26 333 246)" stroke="#d1ffd0" strokeOpacity=".24" />
        <ellipse cx="333" cy="246" rx="265" ry="119" transform="rotate(22 333 246)" stroke={`url(#${prefix}-ribbon)`} strokeWidth="17" />
        <ellipse cx="333" cy="246" rx="273" ry="127" transform="rotate(22 333 246)" stroke="#d1ffd0" strokeOpacity=".17" />
      </g>
      <g className="art-paths" stroke="#d0f9da" strokeOpacity=".8" strokeWidth="2" strokeDasharray="5 9" strokeLinecap="round">
        <path d="M101 250C176 243 157 306 239 281" /><path d="M422 277C510 301 499 240 563 247" />
      </g>
      <g className="art-document" filter={`url(#${prefix}-shadow)`}>
        <rect x="253" y="135" width="200" height="240" rx="17" transform="rotate(9 253 135)" fill="#c4efd1" fillOpacity=".15" stroke="#defbe6" strokeOpacity=".28" />
        <rect x="233" y="127" width="200" height="240" rx="17" transform="rotate(2 233 127)" fill="#c4efd1" fillOpacity=".23" stroke="#defbe6" strokeOpacity=".45" />
        <g transform="rotate(-7 330 240)">
          <path d="M245 122H380L419 165V342Q419 357 404 357H245Q230 357 230 342V137Q230 122 245 122Z" fill={`url(#${prefix}-glass)`} stroke="#f0fff0" strokeOpacity=".85" strokeWidth="1.5" />
          <path d="M380 122V150Q380 165 395 165H419" fill="#f1fff0" fillOpacity=".75" stroke="#f5fff4" strokeOpacity=".7" />
          {scene === 'documents' && <g>
            <rect x="251" y="160" width="88" height="7" rx="3.5" fill="#78aa8b" /><rect x="251" y="176" width="66" height="5" rx="2.5" fill="#8eb99c" />
            <rect x="251" y="205" width="145" height="83" rx="4" fill="#c9e6cf" stroke="#8fbb9b" />
            <path d="M252 222H395M252 244H395M252 266H395M300 222V287M351 222V287" stroke="#8fb99a" strokeOpacity=".9" />
            <path d="M251 209Q251 205 255 205H392Q396 205 396 209V222H251Z" fill="#7eae8d" />
            <rect x="251" y="305" width="77" height="5" rx="2.5" fill="#91ba9e" /><rect x="251" y="318" width="56" height="5" rx="2.5" fill="#a5c9af" />
          </g>}
          {scene === 'clients' && <g>
            <rect x="251" y="157" width="95" height="7" rx="3.5" fill="#78aa8b" />
            {[0, 1, 2].map((i) => <g key={i} transform={`translate(0 ${i * 47})`}>
              <rect x="249" y="188" width="150" height="38" rx="8" fill="#eff9ed" fillOpacity=".6" />
              <circle cx="268" cy="207" r="10" fill="#b2d6ba" /><path d="M264 205a4 4 0 1 1 8 0M262 213q6-7 12 0" stroke="#538f66" strokeWidth="1.7" />
              <rect x="287" y="200" width={58 + i * 7} height="4" rx="2" fill="#82ad90" /><rect x="287" y="211" width="35" height="3" rx="1.5" fill="#a2c6ac" />
              <circle cx="385" cy="207" r="5" fill="#6baf7c" />
            </g>)}
          </g>}
          {scene === 'balance' && <g>
            <rect x="251" y="157" width="80" height="7" rx="3.5" fill="#78aa8b" />
            <circle cx="324" cy="239" r="49" stroke="#93bc9d" strokeWidth="1" />
            <circle cx="324" cy="239" r="36" fill="#5d9e71" fillOpacity=".9" />
            <path d="M307 239l11 11 24-26" stroke="#f2fff2" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
            <rect x="272" y="309" width="105" height="5" rx="2.5" fill="#91ba9e" /><rect x="288" y="322" width="73" height="4" rx="2" fill="#a5c9af" />
          </g>}
          {scene === 'documents' && <g><circle cx="377" cy="318" r="19" fill="#5fba76" /><path d="M368 318l6 6 12-13" stroke="white" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" /></g>}
        </g>
      </g>
      <g className="art-side-tile art-side-left" filter={`url(#${prefix}-shadow)`}>
        <rect x="51" y="219" width="71" height="55" rx="12" fill={`url(#${prefix}-tile)`} stroke="#e6ffe6" strokeOpacity=".65" />
        <text x="86" y="253" textAnchor="middle" fill="#195039" fontSize="22" fontWeight="700" fontFamily="inherit">SII</text>
      </g>
      <g className="art-side-tile art-side-right" filter={`url(#${prefix}-shadow)`}>
        <rect x="538" y="219" width="89" height="55" rx="12" fill={`url(#${prefix}-tile)`} stroke="#e6ffe6" strokeOpacity=".65" />
        <text x="582" y="252" textAnchor="middle" fill="#195039" fontSize="17" fontWeight="650" fontFamily="inherit">Laudus</text>
      </g>
      <g className="art-chip art-chip-top" filter={`url(#${prefix}-shadow)`}>
        <g transform="rotate(-4 329 100)"><rect x="220" y="65" width="218" height="45" rx="12" fill={`url(#${prefix}-tile)`} stroke="#e6ffe6" strokeOpacity=".7" />
          <circle cx="244" cy="87" r="10" stroke="#43925c" strokeWidth="2" /><path d="M239 87l3 3 6-7" stroke="#43925c" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          <text x="263" y="93" fill="#25523a" fontSize="15" fontWeight="600" fontFamily="inherit">{scene === 'documents' ? 'Carga completada' : scene === 'clients' ? 'Tu cartera, al día' : 'Cuadratura lista'}</text>
        </g>
      </g>
      <g className="art-chip art-chip-bottom" filter={`url(#${prefix}-shadow)`}>
        <rect x="382" y="344" width="188" height="47" rx="12" fill={`url(#${prefix}-tile)`} stroke="#e6ffe6" strokeOpacity=".7" />
        <path d="M399 367l5 5 10-12" stroke="#397f50" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        <text x="426" y="373" fill="#25523a" fontSize="15" fontWeight="600" fontFamily="inherit">{scene === 'documents' ? 'Todo cuadra' : scene === 'clients' ? 'Todo en un lugar' : 'Sin diferencias'}</text>
      </g>
      <g className="art-particles" fill="#ddffd4"><circle cx="168" cy="113" r="2.1" /><circle cx="177" cy="89" r="1.4" /><circle cx="478" cy="138" r="1.6" /><circle cx="501" cy="404" r="2" /><circle cx="482" cy="421" r="1.3" /></g>
    </svg>
  );
}
