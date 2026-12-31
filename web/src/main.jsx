import '@fontsource/golos-text/400.css';
import '@fontsource/golos-text/500.css';
import '@fontsource/golos-text/600.css';
import '@fontsource/golos-text/700.css';
import './style.css';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Ctx, api, makeT, tg } from './lib.js';
import * as Owner from './owner.jsx';
import { Assistant } from './assistant.jsx';
import * as Cash from './money.jsx';
import { Tenant } from './tenant.jsx';
import { Icon } from './icons.jsx';
import { Wait } from './ui.jsx';

const TABS = ['home', 'flats', 'money', 'settings'];
const PAGES = { home: Owner.Home, flats: Owner.Flats, money: Cash.MoneyPage, entry: Cash.EntryForm, 'loan-new': Cash.LoanForm, loan: Cash.LoanPage, reminder: Cash.ReminderForm, assistant: Assistant, settings: Owner.Settings, flat: Owner.FlatPage, 'flat-form': Owner.FlatForm, rent: Owner.LeaseForm, lease: Owner.LeaseForm, end: Owner.EndLease, invite: Owner.Invite, claim: Owner.Claim };

// popover поднимает сообщение над открытым окном, иначе ошибка в окне была бы не видна
const Toast = ({ text, bad }) => <div popover="manual" ref={(el) => { el?.showPopover?.(); }} className={bad ? 'toast bad' : 'toast'}>{text}</div>;

function first() {
  const open = new URLSearchParams(location.search).get('open') || '';
  const [page, id] = open.split('/');
  return ['claim', 'flat'].includes(page) && /^\d+$/.test(id) ? [{ page: 'home' }, { page, id }] : [{ page: 'home' }];
}

function App() {
  const [me, setMe] = useState(null);
  const [error, setError] = useState(null);
  const [stack, setStack] = useState(first);
  const [toast, setToast] = useState(null);
  const timer = useRef();
  const phoneLang = tg?.initDataUnsafe?.user?.language_code === 'uz' ? 'uz' : 'ru';
  const t = useMemo(() => makeT(me?.lang || phoneLang, me?.today || '2000-01-01'), [me, phoneLang]);

  const load = useCallback(() => { setError(null); api('/me').then(setMe, (e) => setError(e.message)); }, []);
  useEffect(load, [load]);
  useEffect(() => {
    // Приложение могут не закрывать сутками: при возвращении обновляем дату и данные
    const seen = () => document.visibilityState === 'visible' && api('/me').then(setMe, () => {});
    document.addEventListener('visibilitychange', seen);
    return () => document.removeEventListener('visibilitychange', seen);
  }, []);
  useEffect(() => { document.documentElement.lang = t.lang; }, [t.lang]);

  const say = useCallback((text, bad = false) => {
    clearTimeout(timer.current);
    setToast(text ? { text, bad, n: Date.now() } : null);
    timer.current = setTimeout(() => setToast(null), bad ? 5000 : 2500);
  }, []);
  const go = useCallback((page, extra = {}) => { setToast(null); window.scrollTo(0, 0); setStack((s) => (TABS.includes(page) ? [{ page }] : [...s, { page, ...extra }])); }, []);
  const back = useCallback((n = 1) => { window.scrollTo(0, 0); setStack((s) => (s.length > n ? s.slice(0, -n) : [{ page: 'home' }])); }, []);
  const swap = useCallback((page, extra = {}) => { window.scrollTo(0, 0); setStack((s) => [...s.slice(0, -1), { page, ...extra }]); }, []);

  useEffect(() => {
    const b = tg?.BackButton;
    if (!b) return undefined;
    const press = () => back();
    if (stack.length > 1) b.show(); else b.hide();
    b.onClick(press);
    return () => b.offClick(press);
  }, [stack.length, back]);

  const ctx = { t, me, setMe, say, go, back, swap };
  const at = stack[stack.length - 1];
  const Page = PAGES[at.page];
  return (
    <Ctx.Provider value={ctx}>
      <div className="app">
        {!me ? <main><Wait error={error} reload={load} /></main> : !me.staff ? <main><Tenant /></main> : (
          <>
            <main key={stack.length + at.page + (at.id || '')}><Page {...at} /></main>
            {TABS.includes(at.page) && (
              <nav>{TABS.map((k) => <button type="button" key={k} aria-current={k === at.page ? 'page' : undefined} onClick={() => go(k)}><Icon k={k} s={28} />{k === 'money' ? t.cash : t[k]}</button>)}</nav>
            )}
          </>
        )}
        <div role="status">{toast && <Toast key={toast.n} {...toast} />}</div>
      </div>
    </Ctx.Provider>
  );
}

tg?.ready();
tg?.expand();
createRoot(document.getElementById('root')).render(<App />);
