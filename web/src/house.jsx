import { useEffect, useState } from 'react';
import { api } from './lib.js';

// Фото закрыто авторизацией, поэтому загружается запросом, а не обычной ссылкой
const loaded = new Map();

export function FlatPic({ id, photo }) {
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
  return photo && src ? <img className="pic" src={src} alt="" /> : <span className="pic"><House /></span>;
}

/* Квартира без фото: белый коттедж, одинаковый у всех. Свободна или сдана, видно по надписи */
export function House() {
  return (
    <svg viewBox="0 0 120 90" preserveAspectRatio="xMidYMid slice" aria-hidden="true" className="house">
      <defs><linearGradient id="sky" x2="0" y2="1"><stop stopColor="#a9cdf3"/><stop offset="1" stopColor="#e9f3fd"/></linearGradient></defs>
      <rect width="120" height="90" fill="url(#sky)"/>
      <path d="M0 62c16-10 34-10 52-5s44 5 68-4v37H0z" fill="#b5d3c0"/>
      <path d="M0 74c30-5 80-5 120 0v16H0z" fill="#7fae8d"/>
      <path d="M14 72V54" stroke="#6b5646" strokeWidth="2"/>
      <path d="M14 28c7 9 9 17 9 23a9 8 0 0 1-18 0c0-6 2-14 9-23z" fill="#4f8a68"/>
      <path d="M108 74V60" stroke="#6b5646" strokeWidth="2"/>
      <path d="M108 38c6 8 8 14 8 19a8 7 0 0 1-16 0c0-5 2-11 8-19z" fill="#5c9674"/>
      <rect x="76" y="20" width="7" height="16" fill="#8996ab"/>
      <rect x="75" y="18" width="9" height="3" fill="#6d7b93"/>
      <path d="M50 46h44v29H50z" fill="#f4f6fa"/>
      <path d="M44 47l12-20h32l12 20z" fill="#2c4470"/>
      <path d="M30 45L47 28l17 17v30H30z" fill="#fff"/>
      <path d="M25 48L47 24l22 24-4 2-18-20-18 20z" fill="#1f3359"/>
      <circle cx="47" cy="41" r="3.500" fill="#7fa6cf"/>
      <path d="M41 75V59a6 6 0 0 1 12 0v16z" fill="#2f5d8c"/>
      <circle cx="50.500" cy="67" r=".9" fill="#fff"/>
      <g fill="#8db4dc" stroke="#2c4470" strokeWidth="1.400">
      <rect x="70" y="53" width="9" height="12"/>
      <rect x="83" y="53" width="9" height="12"/></g>
      <path d="M74.500 53v12M87.500 53v12M70 59h9M83 59h9" stroke="#2c4470" strokeWidth="1"/>
      <path d="M39 75h16l3 4H36z" fill="#d3dae5"/>
      <path d="M36 79h22l6 11H30z" fill="#e6e9ef"/>
      <g fill="#4f8a68">
      <circle cx="72" cy="75" r="5"/>
      <circle cx="81" cy="76" r="5"/>
      <circle cx="90" cy="75" r="5"/>
      <circle cx="31" cy="76" r="4"/></g>
    </svg>
  );
}
