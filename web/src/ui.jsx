import { Fragment, useEffect, useId, useRef, useState } from 'react';
import { METERS, api, copy, num, useApp } from './lib.js';

export function Field({ label, hint, error, children }) {
  const id = useId();
  return (
    <div className={error ? 'field bad' : 'field'}>
      <label htmlFor={id}>{label}</label>
      {children(id)}
      {hint && <small>{hint}</small>}
    </div>
  );
}

export const Input = ({ label, hint, error, value, set, ...rest }) => (
  <Field {...{ label, hint, error }}>{(id) => <input id={id} value={value ?? ''} onChange={(e) => set(e.target.value)} {...rest} />}</Field>
);
export const Area = ({ label, hint, error, value, set, ...rest }) => (
  <Field {...{ label, hint, error }}>{(id) => <textarea id={id} rows="3" value={value} onChange={(e) => set(e.target.value)} {...rest} />}</Field>
);
export function Money({ value, set, ...rest }) {
  const { t } = useApp();
  return <Input {...rest} inputMode="numeric" value={value ? t.digits(value) : value === 0 ? '0' : ''} set={(v) => set(v.trim() === '' ? '' : num(v))} />;
}

export const Pick = ({ value, set, options, label }) => (
  <div className="pick" role="group" aria-label={label} style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}>
    {options.map(([v, text]) => <button type="button" key={v} aria-pressed={v === value} onClick={() => set(v)}>{text}</button>)}
  </div>
);
export const Check = ({ value, set, children }) => (
  <label className="check"><input type="checkbox" checked={value} onChange={(e) => set(e.target.checked)} />{children}</label>
);

/* Кнопка сама блокируется, пока идёт запрос: двойное нажатие не запишет оплату дважды */
export function Act({ run, className = 'main', children, disabled }) {
  const { say, t } = useApp();
  const [busy, setBusy] = useState(false);
  const live = useRef(true);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  const go = async () => {
    say(null);
    setBusy(true);
    try { await run(); } catch (e) { say(t.err(e.message), true); }
    if (live.current) setBusy(false);
  };
  return <button type="button" className={className} disabled={busy || disabled} aria-busy={busy} onClick={go}>{children}</button>;
}

export function Sheet({ title, close, children }) {
  const { t } = useApp();
  const ref = useRef();
  useEffect(() => { ref.current.showModal(); }, []);
  return (
    <dialog ref={ref} className="sheet" onClose={close} onClick={(e) => e.target === ref.current && close()}>
      <div>
        <header><h2>{title}</h2><button type="button" className="quiet" onClick={close}>{t.close}</button></header>
        {children}
      </div>
    </dialog>
  );
}

export function Ask({ text, yes, run, close }) {
  const { t } = useApp();
  return <Sheet title={yes} close={close}><p>{text}</p><Act className="danger" run={run}>{yes}</Act></Sheet>;
}

export function Wait({ error, reload }) {
  const { t } = useApp();
  if (!error) return <div className="wait" aria-busy="true"><i /><i /><i /></div>;
  return <div className="empty"><p>{t.err(error)}</p><button type="button" className="soft" onClick={reload}>{t.retry}</button></div>;
}

export const Row = ({ k, v }) => <div className="row"><span>{k}</span><b>{v}</b></div>;

export function CopyRow({ k, v }) {
  const { say, t } = useApp();
  return (
    <div className="row"><div className="number"><span className="sdh">{k}</span>
      {/* Длинный кадастр переносится после двоеточия, а не посреди числа */}
      <b>{String(v).split(/(?<=:)/).map((part, i) => <Fragment key={i}>{part}<wbr /></Fragment>)}</b></div>
      <button type="button" className="icon" aria-label={`${t.copy}: ${k}`} onClick={() => copy(v).then(() => say(t.copied))}>
        <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><rect x="7" y="7" width="10" height="10" rx="2" /><path d="M13 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2" /></svg>
      </button>
    </div>
  );
}

/* Поля для показаний: цифры, фото или и то и другое */
export function MeterFields({ draft, set }) {
  const { t } = useApp();
  const put = (k, v) => set({ ...draft, [k]: { ...draft[k], ...v } });
  return METERS.map((k) => (
    <div className="meter" key={k}>
      <Input label={t[k]} placeholder={t.meterValue} inputMode="decimal" value={draft[k]?.value} set={(value) => put(k, { value })} />
      <label className={draft[k]?.file ? 'photo has' : 'photo'}>
        <input type="file" accept="image/*" onChange={(e) => put(k, { file: e.target.files[0] })} aria-label={`${t.photo}: ${t[k]}`} />
        {draft[k]?.file ? t.photoOk : t.photo}
      </label>
    </div>
  ));
}

export function Meters({ list, remove }) {
  const { t } = useApp();
  const [open, setOpen] = useState(null);
  return (
    <>
      {list.map((m) => (
        <div className="row" key={m.id}><span>{t[m.kind]}</span><b>{m.value || t.photo}</b>
          {m.photo && <button type="button" className="soft small" onClick={() => setOpen(m)}>{t.photo}</button>}
          {remove && <button type="button" className="icon" aria-label={`${t.delete}: ${t[m.kind]}`} onClick={() => remove(m)}><svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d="M4 4l10 10M14 4L4 14" /></svg></button>}
        </div>
      ))}
      {open && <Photo m={open} close={() => setOpen(null)} />}
    </>
  );
}

function Photo({ m, close }) {
  const { t } = useApp();
  const [src, setSrc] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => {
    let url;
    api(`/photos/${m.id}`, { blob: true }).then((b) => setSrc(url = URL.createObjectURL(b)), (e) => setError(e.message));
    return () => url && URL.revokeObjectURL(url);
  }, [m.id]);
  return <Sheet title={`${t[m.kind]}${m.value ? `: ${m.value}` : ''}`} close={close}>{src ? <img src={src} alt={`${t.photo}: ${t[m.kind]}`} /> : <Wait error={error} />}</Sheet>;
}
