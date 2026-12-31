import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { ru, uz } from './strings.js';

export const tg = window.Telegram?.WebApp;
export const inTg = Boolean(tg?.initData);
// Мост с приложением Android. В Telegram и браузере его нет
export const phone = window.Arenda;

// iPad представляется компьютером Mac, но у Mac нет сенсорного экрана
export const iphone = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
export const fromIcon = Boolean(navigator.standalone) || matchMedia('(display-mode: standalone)').matches;

// В приложении и браузере вход по коду из бота, в Telegram он не нужен
const KEY = 'arenda_token';
let token = null;
try { token = localStorage.getItem(KEY); } catch { /* хранилище закрыто: вход до закрытия страницы */ }
export const signedIn = () => inTg || Boolean(token);
export function keep(value) {
  token = value;
  try { if (value) localStorage.setItem(KEY, value); else localStorage.removeItem(KEY); } catch { /* см. выше */ }
}
export const KINDS = ['electricity', 'gas', 'water', 'sdh', 'waste', 'other'];
// Горячую воду больше не спрашиваем, но записанный раньше номер остаётся виден
export const billsOf = (accounts) => [...KINDS, 'hot_water'].filter((k) => accounts[k]);
export const METERS = ['electricity', 'gas', 'water'];

export class ApiError extends Error {}

export async function api(path, { method = 'GET', body, form, blob } = {}) {
  let r;
  try {
    r = await fetch('/api' + path, {
      method,
      headers: { Authorization: inTg ? 'tma ' + tg.initData : 'app ' + (token || ''), ...(body ? { 'Content-Type': 'application/json' } : {}) },
      body: form || (body ? JSON.stringify(body) : undefined),
    });
  } catch {
    throw new ApiError('net');
  }
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail;
    throw new ApiError(typeof d === 'string' ? d : r.status === 422 ? '422' : 'server');
  }
  return blob ? r.blob() : r.json();
}

export const openTg = (url) => (inTg && tg.openTelegramLink ? tg.openTelegramLink(url) : window.open(url));

export const Ctx = createContext(null);
export const useApp = () => useContext(Ctx);

export function useLoad(path) {
  const [state, set] = useState({ data: null, error: null });
  const load = useCallback(() => {
    let live = true;
    api(path).then((data) => live && set({ data, error: null }), (e) => live && set({ data: null, error: e.message }));
    return () => { live = false; };
  }, [path]);
  useEffect(load, [load]);
  return { ...state, reload: load };
}

const MONTHS = {
  ru: 'января февраля марта апреля мая июня июля августа сентября октября ноября декабря'.split(' '),
  uz: 'yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr'.split(' '),
};
const NAMES = 'Январь Февраль Март Апрель Май Июнь Июль Август Сентябрь Октябрь Ноябрь Декабрь'.split(' ');
export const SHORT = {
  ru: 'янв фев мар апр мая июн июл авг сен окт ноя дек'.split(' '),
  uz: 'yan fev mar apr may iyn iyl avg sen okt noy dek'.split(' '),
};

// Даты приходят как «2027-01-05» и нигде не переводятся в часовой пояс телефона
export const parts = (iso) => iso.split('-').map(Number);
export const daysBetween = (a, b) => Math.round((Date.UTC(...ymd(b)) - Date.UTC(...ymd(a))) / 864e5);
const ymd = (iso) => { const [y, m, d] = parts(iso); return [y, m - 1, d]; };
export const addDays = (iso, n) => new Date(Date.UTC(...ymd(iso)) + n * 864e5).toISOString().slice(0, 10);
export const addYear = (iso) => {
  const [y, m, d] = ymd(iso);
  return new Date(Date.UTC(y + 1, m, d - 1)).toISOString().slice(0, 10);
};

export function makeT(lang, today) {
  const s = lang === 'uz' ? uz : ru;
  const month = (ym) => {
    const [y, m] = ym.split('-').map(Number);
    return lang === 'uz' ? `${y}-yil ${MONTHS.uz[m - 1]}` : `${NAMES[m - 1]} ${y}`;
  };
  const digits = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u00a0');
  const money = (n, cur) => `${digits(n)}\u00a0${cur === 'USD' ? '$' : lang === 'uz' ? 'so‘m' : 'сум'}`;
  const date = (iso) => {
    const [y, m, d] = parts(iso);
    const other = y !== parts(today)[0];
    if (lang === 'uz') return `${other ? `${y}-yil ` : ''}${d}-${MONTHS.uz[m - 1]}`;
    return `${d} ${MONTHS.ru[m - 1]}${other ? ` ${y}` : ''}`;
  };
  const days = (n) => {
    if (lang === 'uz') return `${n} kun`;
    const w = n % 10 === 1 && n % 100 !== 11 ? 'день' : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? 'дня' : 'дней';
    return `${n} ${w}`;
  };
  const rel = (iso) => { const n = daysBetween(today, iso); return n === 0 ? s.today : n > 0 ? s.inDays(days(n)) : s.ago(days(-n)); };
  const err = (e) => s['e_' + e] || s.e_server;
  return { ...s, lang, month, digits, money, date, days, rel, err };
}

export const phoneView = (p) => (p.length === 12 && p.startsWith('998')
  ? `+998 ${p.slice(3, 5)} ${p.slice(5, 8)} ${p.slice(8, 10)} ${p.slice(10)}` : `+${p}`);
export const num = (s) => Number(String(s).replace(/\D/g, '')) || 0;

export async function copy(text) {
  try { await navigator.clipboard.writeText(text); } catch {
    const el = Object.assign(document.createElement('textarea'), { value: text });
    document.body.append(el); el.select(); document.execCommand('copy'); el.remove();
  }
}

export async function sendMeters(leaseId, stage, draft) {
  const failed = {};
  for (const kind of METERS) {
    const m = draft[kind];
    if (!m || !(m.value?.trim() || m.file)) continue;
    const form = new FormData();
    form.append('kind', kind); form.append('stage', stage); form.append('value', m.value?.trim() || '');
    if (m.file) form.append('photo', m.file);
    try { await api(`/leases/${leaseId}/meters`, { method: 'POST', form }); } catch { failed[kind] = m; }
  }
  return Object.keys(failed).length ? failed : null; // не сохранившееся можно отправить ещё раз
}
