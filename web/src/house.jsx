import { useEffect, useState } from 'react';
import { api } from './lib.js';

// Фото закрыто авторизацией, поэтому загружается запросом, а не обычной ссылкой
const loaded = new Map();

export function FlatPic({ id, photo, on }) {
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
  return photo && src ? <img className="pic" src={src} alt="" /> : <span className="pic"><House on={on} /></span>;
}

/* Домик квартиры без фото, у всех одинаковый. У свободной квартиры серый, окна тёмные */
export function House({ on = true }) {
  const color = on ? '#d9583b' : '#7f8aa8';
  const glass = on ? '#ffb52e' : '#4a5673';
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true" className="house">
      <rect width="64" height="64" rx="14" fill={color} />
      <path d="M8 32L32 12l24 20z" fill={on ? '#ffe2a6' : '#c9d0e2'} />
      <rect x="14" y="31" width="36" height="23" fill="#fff" />
      <rect x="19" y="36" width="8" height="8" rx="1" fill={glass} />
      <rect x="37" y="36" width="8" height="8" rx="1" fill={glass} />
      <rect x="29" y="42" width="6" height="12" fill={color} />
    </svg>
  );
}
