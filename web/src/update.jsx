import { useCallback, useEffect, useState } from 'react';
import { api, phone, useApp } from './lib.js';
import { Act, Wait } from './ui.jsx';

// Версия приложения Android, в Telegram и браузере её нет
const APK = phone ? Number(/ArendaApp\/(\d+)/.exec(navigator.userAgent)?.[1] || 1) : null;
export const hasUpdate = (d) => Boolean(d && (d.changes.length || (APK && APK < d.apk)));

export function Update() {
  const { t, say, setNews } = useApp();
  const [d, setD] = useState(null);
  const [error, setError] = useState(null);
  const [from, setFrom] = useState(null); // версия, с которой начали обновляться
  const look = useCallback(async (fresh) => {
    const x = await api(`/update${fresh ? '?fresh=true' : ''}`);
    setD(x); setError(null); setNews(hasUpdate(x));
    return x;
  }, [setNews]);
  useEffect(() => { look().then((x) => { if (['waiting', 'running'].includes(x.state)) setFrom(x.version); }, (e) => setError(e.message)); }, [look]);
  useEffect(() => {
    if (!from) return undefined;
    // Пока программа перезапускается, она не отвечает: это не ошибка, спрашиваем дальше
    const timer = setInterval(() => look().then((x) => {
      if (x.version !== from) window.location.reload();
      else if (x.state === 'failed') setFrom(null);
    }, () => {}), 4000);
    return () => clearInterval(timer);
  }, [from, look]);

  const start = async () => { await api('/update', { method: 'POST' }); setFrom(d.version); };
  const check = async () => { const x = await look(true); if (!x.net) say(t.updNoNet, true); else if (!x.changes.length) say(t.updLast); };
  if (!d) return <section><h2>{t.upd}</h2><Wait error={error} reload={() => look().catch((e) => setError(e.message))} /></section>;
  const old = APK && APK < d.apk;
  return (
    <section><h2>{t.upd}</h2>
      {from ? <div className="tip" role="status"><b>{t.updRun}</b><br />{t.updRunText}</div> : (
        <>
          {d.state === 'failed' && <div className="tip">{t.updFail[d.why] || t.updFail.install}</div>}
          {d.changes.length > 0 ? <><b>{t.updNew}</b><ul className="news">{d.changes.slice(0, 8).map((c, i) => <li key={i}>{c}</li>)}</ul>{d.changes.length > 8 && <small>{t.updMore(d.changes.length - 8)}</small>}<Act className="main wide" run={start}>{t.updDo}</Act></>
            : <p>{!d.ready ? t.updOff : d.net ? t.updLast : t.updNoNet}</p>}
          {old && <div className="tip">{t.updApk}<Act className="soft wide" run={async () => { await api('/devices/invite', { method: 'POST' }); say(t.phoneSent); }}>{t.updApkDo}</Act></div>}
          {d.ready && !d.changes.length && <Act className="soft wide" run={check}>{t.updCheck}</Act>}
        </>
      )}
      {d.version && <small className="sub">{t.updVersion}: {d.version}</small>}
    </section>
  );
}
