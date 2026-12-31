import { useEffect, useState } from 'react';
import { api } from './lib.js';

/* Домик квартиры: 8 цветов и 4 формы. У свободной квартиры домик серый и окна тёмные */
const COLORS = ['#d9583b', '#1d7f93', '#7453c4', '#b8730a', '#35804a', '#b93f77', '#3f74d6', '#80543a'];
export const HOUSES = COLORS.length;

const SHAPES = [
  { roof: 'M8 32L32 12l24 20z', walls: [[14, 31, 36, 23]], win: [[19, 36, 8, 8], [37, 36, 8, 8]], door: [29, 42, 6, 12] },
  { roof: 'M18 14h28v-5H18z', walls: [[20, 14, 24, 40]], win: [[24, 19, 6, 6], [34, 19, 6, 6], [24, 29, 6, 6], [34, 29, 6, 6]], door: [28, 42, 8, 12] },
  { roof: 'M8 23h48v-6H8z', walls: [[10, 23, 44, 31]], win: [[15, 28, 7, 7], [28, 28, 7, 7], [42, 28, 7, 7], [15, 41, 7, 7], [42, 41, 7, 7]], door: [28, 42, 7, 12] },
  { roof: 'M6 30L20 14l14 16zM30 24L44 10l14 14z', walls: [[9, 30, 22, 24], [33, 24, 22, 30]], win: [[16, 34, 8, 7], [37, 29, 6, 7], [46, 29, 6, 7]], door: [40, 42, 8, 12] },
];

// Фото закрыто авторизацией, поэтому загружается запросом, а не обычной ссылкой
const loaded = new Map();

export function FlatPic({ id, photo, n, on }) {
  const [src, setSrc] = useState(loaded.get(photo));
  useEffect(() => {
    if (!photo) { setSrc(undefined); return undefined; }
    if (loaded.has(photo)) { setSrc(loaded.get(photo)); return undefined; }
    let live = true;
    api(`/flats/${id}/photo`, { blob: true }).then((b) => {
      const url = URL.createObjectURL(b);
      loaded.set(photo, url);
      if (live) setSrc(url);
    }, () => {});
    return () => { live = false; };
  }, [id, photo]);
  return photo && src ? <img className="pic" src={src} alt="" /> : <span className="pic"><House n={n} on={on} /></span>;
}

export function House({ n = 0, on = true }) {
  const s = SHAPES[n % SHAPES.length];
  const color = on ? COLORS[n % HOUSES] : '#7f8aa8';
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" className="house">
      <rect width="64" height="64" rx="14" fill={color} />
      <path d={s.roof} fill={on ? '#ffe2a6' : '#c9d0e2'} />
      {s.walls.map(([x, y, w, h]) => <rect key={x} x={x} y={y} width={w} height={h} fill="#fff" />)}
      {s.win.map(([x, y, w, h]) => <rect key={`${x} ${y}`} x={x} y={y} width={w} height={h} rx="1" fill={on ? '#ffb52e' : '#4a5673'} />)}
      <rect x={s.door[0]} y={s.door[1]} width={s.door[2]} height={s.door[3]} fill={color} />
    </svg>
  );
}
