const P = {
  home: <><path d="M4 11l8-7 8 7v9H4z" /><path d="M10 20v-6h4v6" /></>,
  flats: <path d="M5 21V4h9v17M14 9h5v12M3 21h18M8 8h3M8 12h3M8 16h3" />,
  money: <><ellipse cx="14" cy="6" rx="6" ry="2.6" /><path d="M8 6v4c0 1.4 2.7 2.6 6 2.6s6-1.2 6-2.6V6" /><ellipse cx="10" cy="15" rx="6" ry="2.6" fill="var(--icbg, #fff)" /><path d="M4 15v3.500c0 1.400 2.700 2.600 6 2.600s6-1.200 6-2.600V15" /></>,
  settings: <><circle cx="12" cy="12" r="3" /><circle cx="12" cy="12" r="6.500" /><path d="M12 2.800v2.700M12 18.500v2.700M2.800 12h2.700M18.500 12h2.700M5.500 5.500l1.900 1.900M16.600 16.600l1.900 1.900M18.500 5.500l-1.900 1.900M7.400 16.600l-1.900 1.900" /></>,
  calendar: <><rect x="4" y="5" width="16" height="16" rx="3" /><path d="M4 10h16M8 3v4M16 3v4" /></>,
  shield: <><path d="M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6z" /><path d="M9 12l2.200 2.200 4-4.200" /></>,
  list: <><rect x="5" y="4" width="14" height="17" rx="2.500" /><path d="M9 4V2.800h6V4M9 10h6M9 14h4" /></>,
  chat: <path d="M4 5h16v11H11l-5 4v-4H4z" />,
  mic: <><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></>,
  stop: <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />,
  send: <path d="M4 12l16-8-6 16-3-7z" />,
  sound: <path d="M4 9v6h4l5 4V5L8 9zM16 9a4 4 0 0 1 0 6M18.500 6.500a8 8 0 0 1 0 11" />,
  bell: <><path d="M6 16V11a6 6 0 0 1 12 0v5l1.500 2h-15z" /><path d="M10 21h4" /></>,
  back: <path d="M15 5l-7 7 7 7" />,
  next: <path d="M9 5l7 7-7 7" />,
  check: <path d="M6 12.500l4 4 8-9" />,
};

export const Icon = ({ k, s = 26, w = 2 }) => (
  <svg width={s} height={s} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="ic">{P[k]}</svg>
);

export const Logo = () => (
  <svg viewBox="0 0 48 48" aria-hidden="true" className="logo">
    <path d="M5 23L24 6l19 17v3h-4v16H9V26H5z" fill="none" stroke="#c9dcff" strokeWidth="4" strokeLinejoin="round" />
    <path d="M20 42V33h8v9" fill="none" stroke="#c9dcff" strokeWidth="4" />
    <path d="M15 23h5v5h-5zM28 23h5v5h-5z" fill="#7db0ff" />
  </svg>
);

const BUILDINGS = [[0, 28, 30, 32, 2], [40, 2, 34, 58, 4], [82, 18, 28, 42, 3]];
export const Skyline = () => (
  <svg viewBox="0 0 112 60" aria-hidden="true" className="skyline" fill="#fff">
    {BUILDINGS.map(([x, y, w, h, rows]) => (
      <g key={x}>
        <rect x={x} y={y} width={w} height={h} rx="3" opacity=".2" />
        {Array.from({ length: rows * 2 }, (_, i) => <rect key={i} x={x + 6 + (i % 2) * (w - 19)} y={y + 7 + Math.floor(i / 2) * 12} width="7" height="6" rx="1" opacity=".35" />)}
      </g>
    ))}
  </svg>
);

const DAYS = [[52, 50], [65, 50], [52, 62], [65, 62], [52, 74], [65, 74]];
export const Calm = () => (
  <svg viewBox="0 0 150 100" aria-hidden="true" className="calm">
    <ellipse cx="78" cy="91" rx="66" ry="7" fill="#dce8ff" />
    <path d="M114 88C102 60 110 26 124 12c10 22 8 54-10 76z" fill="#b8e6c1" />
    <path d="M116 88c4-22 16-38 32-42 0 22-14 38-32 42z" fill="#9bd9a8" />
    <path d="M38 88C26 82 14 66 16 48c14 6 24 22 22 40z" fill="#9bd9a8" />
    <path d="M40 90C24 92 8 82 2 68c16-2 34 8 38 22z" fill="#b8e6c1" />
    <g transform="rotate(8 78 56)">
      <rect x="42" y="24" width="72" height="66" rx="10" fill="#fff" stroke="#cfdfff" strokeWidth="2" />
      <path d="M42 42v-8a10 10 0 0 1 10-10h52a10 10 0 0 1 10 10v8z" fill="#5b93f5" />
      <path d="M58 19v11M98 19v11" stroke="#a9c6ff" strokeWidth="6" strokeLinecap="round" />
      {DAYS.map(([x, y]) => <rect key={`${x} ${y}`} x={x} y={y} width="9" height="8" rx="2" fill="#dbe7ff" />)}
      <circle cx="94" cy="66" r="12" fill="#3f7ff0" />
      <path d="M88 66l4.500 4.500 7.500-8.500" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </g>
  </svg>
);
