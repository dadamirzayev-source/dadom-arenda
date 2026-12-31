import { useState } from 'react';
import { api, copy, fromIcon, inTg, iphone, keep, phone, useApp, useLoad } from './lib.js';
import { Icon, Logo } from './icons.jsx';
import { Act, Check, Input } from './ui.jsx';

/* Вход по коду из бота: приложение на телефоне и браузер */
export function Login({ done, setLang }) {
  const { t } = useApp();
  const [code, setCode] = useState('');
  const digits = code.replace(/\D/g, '').slice(0, 8);
  const enter = async () => {
    keep((await api('/login', { method: 'POST', body: { code: digits, name: phone?.device() || (iphone ? 'iPhone' : t.browser) } })).token);
    done();
  };
  return (
    <form className="login" onSubmit={(e) => { e.preventDefault(); e.currentTarget.querySelector('.main').click(); }}>
      <header className="brand"><div className="name"><Logo /><b>Dadom Arenda</b></div></header>
      <div className="stack">
        {iphone && !fromIcon && (
          <section className="panel">
            <h1>{t.toHome}</h1>
            <p>{t.toHomeWhy}</p>
            <ol><li>{t.toHome1}</li><li>{t.toHome2}</li><li>{t.toHome3}</li></ol>
          </section>
        )}
        <section className="panel">
          <h1>{t.login}</h1>
          <ol><li>{t.login1}</li><li>{t.login2}</li><li>{t.login3}</li></ol>
          <Input label={t.code} inputMode="numeric" autoComplete="one-time-code" placeholder="0000 0000" value={digits.replace(/(\d{4})(?=\d)/, '$1 ')} set={setCode} />
          <Act disabled={digits.length < 8} run={enter}>{t.enter}</Act>
        </section>
        <div className="two">{[['uz', 'O‘zbekcha'], ['ru', 'Русский']].map(([k, name]) => <button type="button" key={k} className={t.lang === k ? 'soft' : 'quiet'} aria-pressed={t.lang === k} onClick={() => setLang(k)}>{name}</button>)}</div>
      </div>
    </form>
  );
}

/* Настройки: где выполнен вход, замок и отправка приложения */
export function Phones() {
  const { t, say, leave } = useApp();
  const { data, reload } = useLoad('/devices');
  const [lock, setLock] = useState(Boolean(phone?.locked()));
  const off = (d) => async () => { await api(`/devices/${d.id}`, { method: 'DELETE' }); if (d.current) leave(); else reload(); };
  return (
    <section>
      <h2>{t.phoneApp}</h2>
      {phone && phone.canLock() && <Check value={lock} set={(v) => { phone.setLock(v); setLock(v); }}>{t.lock}</Check>}
      {(data || []).map((d) => (
        <div className="row" key={d.id}><span>{d.name}<small>{d.current ? t.thisPhone : t.seen(t.date(d.seen))}</small></span>
          <Act className="soft small" run={off(d)}>{d.current ? t.leave : t.turnOff}</Act></div>
      ))}
      {inTg && <><small className="sub">{t.iphoneText}</small><Act className="soft wide" run={async () => { await copy(location.origin); say(t.copied); }}>{t.iphoneCopy}</Act></>}
      {!phone && !iphone && <><small className="sub">{t.phoneAppText}</small><Act className="soft wide" run={async () => { await api('/devices/invite', { method: 'POST' }); say(t.phoneSent); }}><Icon k="send" s={22} />{inTg ? t.phoneGet : t.phoneGetWeb}</Act></>}
    </section>
  );
}
