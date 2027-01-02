import '@fontsource/golos-text/400.css';
import '@fontsource/golos-text/500.css';
import '@fontsource/golos-text/600.css';
import '@fontsource/golos-text/700.css';
import './style.css';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Ctx, api, inTg, keep, makeT, signedIn, tg } from './lib.js';
import { Login } from './login.jsx';
import { refresh } from './cabinets.jsx';
import { hasUpdate } from './update.jsx';
import * as Owner from './owner.jsx';
import { Assistant } from './assistant.jsx';
import * as Cash from './money.jsx';
import { Notebook } from './notebook.jsx';
import { Tenant } from './tenant.jsx';
import { Icon } from './icons.jsx';
import { Wait } from './ui.jsx';

const TABS = ['home', 'flats', 'money', 'settings'];
const PAGES = { home: Owner.Home, flats: Owner.Flats, money: Cash.MoneyPage, entry: Cash.EntryForm, 'loan-new': Cash.LoanForm, loan: Cash.LoanPage, reminder: Cash.ReminderForm, assistant: Assistant, notebook: Notebook, settings: Owner.Settings, flat: Owner.FlatPage, 'flat-form': Owner.FlatForm, rent: Owner.LeaseForm, lease: Owner.LeaseForm, end: Owner.EndLease, invite: Owner.Invite, claim: Owner.Claim };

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
  const [news, setNews] = useState(false); // есть обновление: точка на «Настройках»
  const timer = useRef();
  const [inside, setInside] = useState(signedIn);
  const [phoneLang, setLang] = useState((tg?.initDataUnsafe?.user?.language_code || navigator.language).startsWith('uz') ? 'uz' : 'ru');
  const t = useMemo(() => makeT(me?.lang || phoneLang, me?.today || '2000-01-01'), [me, phoneLang]);

  const leave = useCallback(() => { keep(null); setMe(null); setStack([{ page: 'home' }]); setInside(false); }, []);
  // Устройство отключили: показываем вход, а не ошибку на каждом экране
  const failed = useCallback((e) => { if (e.message === 'auth' && !inTg) { leave(); return true; } return false; }, [leave]);
  const load = useCallback(() => { setError(null); api('/me').then(setMe, (e) => failed(e) || setError(e.message)); }, [failed]);
  useEffect(() => { if (inside) load(); }, [load, inside]);
  useEffect(() => {
    // Приложение могут не закрывать сутками: при возвращении обновляем дату и данные
    const seen = () => document.visibilityState === 'visible' && signedIn() && api('/me').then(setMe, failed);
    document.addEventListener('visibilitychange', seen);
    return () => document.removeEventListener('visibilitychange', seen);
  }, [failed]);
  // Открыли приложение на телефоне: обновляем балансы коммуналки, которым пора
  useEffect(() => { if (me?.staff) refresh().catch(() => {}); }, [me]);
  useEffect(() => { document.documentElement.lang = t.lang; }, [t.lang]);
  useEffect(() => { document.documentElement.dataset.size = me?.text_size || 1; }, [me?.text_size]);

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

  useEffect(() => {
    // Кнопка «Назад» телефона: закрывает окно, затем экран. false: приложение сворачивается
    window.arendaBack = () => {
      const sheet = [...document.querySelectorAll('dialog[open]')].pop();
      if (sheet) { sheet.close(); return true; }
      if (stack.length > 1) { back(); return true; }
      if (stack[0].page !== 'home') { go('home'); return true; }
      return false;
    };
  }, [stack, back, go]);

  useEffect(() => { if (me?.staff) api('/update').then((d) => setNews(hasUpdate(d)), () => {}); }, [me?.staff]);

  const ctx = { setNews, t, me, setMe, say, go, back, swap, leave };
  const at = stack[stack.length - 1];
  const Page = PAGES[at.page];
  return (
    <Ctx.Provider value={ctx}>
      <div className="app">
        {!inside ? <main><Login setLang={setLang} done={() => setInside(true)} /></main> : !me ? <main><Wait error={error} reload={load} /></main> : !me.staff ? <main><Tenant /></main> : (
          <>
            <main key={stack.length + at.page + (at.id || '')}><Page {...at} /></main>
            {TABS.includes(at.page) && (
              <nav>{TABS.map((k) => <button type="button" key={k} aria-current={k === at.page ? 'page' : undefined} onClick={() => go(k)}><Icon k={k} s={28} />{k === 'settings' && news && <i className="dot" role="img" aria-label={t.updNew} />}{k === 'money' ? t.cash : t[k]}</button>)}</nav>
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
