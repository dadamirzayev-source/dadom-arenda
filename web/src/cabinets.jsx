import { useEffect, useState } from 'react';
import { api, phone, useApp } from './lib.js';
import { Icon } from './icons.jsx';
import { Act, Input, Sheet } from './ui.jsx';

/* Выполняется внутри страницы кабинета HET раз в полторы секунды, пока не вернёт ответ.
   Функция уходит в телефон текстом, поэтому не должна пользоваться ничем снаружи.
   Правка здесь доходит до всех телефонов без нового APK. */
export function step(job) {
  const st = window.sessionStorage;
  const answer = (o) => JSON.stringify(o);
  const count = (k) => { const n = Number(st.getItem(k) || 0) + 1; st.setItem(k, n); return n; };
  const pass = document.querySelector('input[type=password]');

  if (window.location.pathname.startsWith('/household') && !pass) {
    if (!st.getItem('arenda_sent')) { // остался вход от другой квартиры
      window.localStorage.clear();
      if (count('arenda_reset') < 4) window.location.href = '/';
      return '';
    }
    const lines = [];
    const walk = document.createTreeWalker(document.body, 4);
    while (walk.nextNode()) {
      const text = walk.currentNode.nodeValue.replace(/\s+/g, ' ').trim();
      if (text && !/^(SCRIPT|STYLE)$/.test(walk.currentNode.parentNode.nodeName)) lines.push(text);
    }
    const i = lines.findIndex((x) => /joriy\s+balans|текущ\S*\s+баланс/i.test(x));
    if (i < 0) return '';
    const near = lines.slice(i, i + 6);
    const at = near.findIndex((x, n) => n && /^[-−]?\d[\d\s]*([.,]\d+)?(\s*(so.?m|сум))?$/i.test(x));
    if (at < 0) return '';
    const value = Number(near[at].replace('−', '-').replace(/[^\d.,-]/g, '').replace(',', '.'));
    // Пока данные грузятся, на странице может стоять ноль: ждём, чтобы число не менялось
    const same = st.getItem('arenda_value') === String(value);
    st.setItem('arenda_value', value);
    if (!same) { st.setItem('arenda_since', Date.now()); return ''; }
    if (Date.now() - st.getItem('arenda_since') < (value ? 2000 : 20000)) return '';
    const mine = String(job.account).replace(/\D/g, '');
    const seen = lines.filter((x) => /^\d{12}$/.test(x));
    if (mine.length > 4 && seen.length && !seen.some((x) => x.endsWith(mine))) return answer({ error: 'account', info: seen[0] });
    const label = near.slice(0, at).join(' ');
    const debt = /qarz|задолж|долг/i.test(label);
    const ahead = /oldindan|предоплат|аванс/i.test(label);
    if (value > 0 && debt === ahead) return answer({ error: 'layout', info: label.slice(0, 150) });
    return answer({ amount: Math.round(debt ? -Math.abs(value) : value) });
  }

  if (!pass) return '';
  if (st.getItem('arenda_sent')) { // отправили один раз и ждём, второй раз не отправляем
    const note = [...document.querySelectorAll('[role=alert],[class*=toast],[class*=alert],[class*=notification-notice],[class*=invalid-feedback]')].map((e) => e.textContent.trim()).filter(Boolean).join(' ').slice(0, 150);
    const wait = count('arenda_wait');
    if (wait > 20 || (wait > 2 && /noto.?g.?ri|topilmadi|неверн|не найден|incorrect|invalid/i.test(note))) return answer({ error: 'login', info: note });
    return '';
  }
  if (document.querySelector('iframe[src*=captcha],img[src*=captcha],[class*=captcha]')) return answer({ error: 'check' });
  const form = pass.closest('form') || document.body;
  const name = [...form.querySelectorAll('input')].find((e) => e !== pass && /^(text|tel|email|number)$/.test(e.type));
  const button = form.querySelector('button[type=submit]') || form.querySelector('button');
  if (!name || !button) return count('arenda_form') > 6 ? answer({ error: 'layout', info: 'form' }) : '';
  if (name.value !== job.login || pass.value !== job.password) {
    const put = (e, v) => {
      Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set.call(e, v);
      ['input', 'change', 'blur'].forEach((k) => e.dispatchEvent(new window.Event(k, { bubbles: true })));
    };
    put(name, job.login);
    put(pass, job.password);
    return count('arenda_form') > 6 ? answer({ error: 'layout', info: 'fill' }) : '';
  }
  if (button.disabled) return count('arenda_form') > 6 ? answer({ error: 'layout', info: 'button' }) : '';
  st.setItem('arenda_sent', 1);
  button.click();
  return '';
}

const PAGES = { electricity: 'https://cabinet.het.uz/' };
const waiting = {};
let busy = false;
window.arendaRead = (id, text) => { waiting[id]?.(text); delete waiting[id]; };

const read = (job) => new Promise((done) => {
  const id = `r${Date.now()}`;
  waiting[id] = (text) => { try { done(JSON.parse(text)); } catch { done({ error: 'timeout' }); } };
  setTimeout(() => window.arendaRead(id, ''), 90_000); // телефон отвечает раньше, это запас
  phone.read(id, PAGES[job.kind], `(${step.toString()})(${JSON.stringify(job)})`);
});

/* Обновить все кабинеты, которым пора, по очереди. flatId: только этот, по кнопке */
export async function refresh(flatId) {
  if (!phone?.read || busy) return false;
  busy = true;
  let n = 0;
  try {
    for (; n < 30; n += 1) {
      const job = await api('/cabinets/next', { method: 'POST', body: flatId ? { flat_id: flatId } : {} });
      if (!job) break;
      await api(`/cabinets/${job.flat_id}/${job.kind}/result`, { method: 'POST', body: await read(job) });
      window.dispatchEvent(new Event('arenda-balance'));
      if (flatId) { n = 1; break; }
    }
  } finally { busy = false; }
  return n > 0;
}

/* Последний баланс и когда его получили */
export function Balance({ b, name }) {
  const { t } = useApp();
  return <div className="row"><span>{name}<small>{t.date(b.at.slice(0, 10))}, {b.at.slice(11, 16)}</small></span><b className={b.amount < 0 ? 'red' : 'blue'}>{b.amount < 0 ? `${t.billDebt} ` : b.amount > 0 ? '+ ' : ''}{t.money(Math.abs(b.amount), 'UZS')}</b></div>;
}

/* Раздел на экране квартиры */
export function Bills({ f, reload }) {
  const { t, say } = useApp();
  const [open, setOpen] = useState(false);
  useEffect(() => { window.addEventListener('arenda-balance', reload); return () => window.removeEventListener('arenda-balance', reload); }, [reload]);
  const b = f.balances.electricity;
  const c = f.cabinets.electricity;
  const stop = c && ['login', 'account'].includes(c.state);
  const now = async () => { say((await refresh(f.id)) ? t.billDone : t.billLater); reload(); };
  return (
    <section><h2>{t.billHead}</h2>
      {b ? <Balance b={b} name={t.electricity} />
        : <p>{c ? t.billWait : t.billNone}</p>}
      {c && stop && <div className="tip">{c.state === 'login' ? t.billLogin : t.billAccount(c.info)}{c.state === 'login' && c.info && <><br /><small>{c.info}</small></>}</div>}
      {c?.state === 'retry' && c.info && <small>{t.billRetry[c.info] || t.billRetry.layout}</small>}
      {c && !stop && phone?.read && <Act className="soft wide" run={now}>{t.billNow}</Act>}
      {c && !phone?.read && <small className="sub">{phone ? t.billOldApp : t.billPhone}</small>}
      <button type="button" className="soft wide" onClick={() => setOpen(true)}><Icon k="settings" s={22} />{c ? t.billEdit : t.billAdd}</button>
      {open && <Key {...{ f, c }} close={() => setOpen(false)} done={() => { setOpen(false); reload(); if (phone?.read) refresh(f.id).then(reload, () => {}); }} />}
    </section>
  );
}

function Key({ f, c, close, done }) {
  const { t, say } = useApp();
  const [login, setLogin] = useState(c?.login || '');
  const [password, setPassword] = useState('');
  const url = `/cabinets/${f.id}/electricity`;
  return (
    <Sheet title={t.billTitle} close={close}>
      <p>{f.title}</p>
      <Input label={t.billLoginField} value={login} set={setLogin} autoComplete="off" autoCapitalize="none" maxLength={100} />
      <Input label={t.billPassword} hint={t.billSafe} type="password" value={password} set={setPassword} autoComplete="new-password" maxLength={200} />
      <Act disabled={!login.trim() || !password} run={async () => { await api(url, { method: 'PUT', body: { login, password } }); say(t.saved); done(); }}>{t.save}</Act>
      {c && <Act className="quiet red" run={async () => { await api(url, { method: 'DELETE' }); done(); }}>{t.billDrop}</Act>}
    </Sheet>
  );
}
