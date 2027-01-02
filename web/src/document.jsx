import { useEffect, useMemo, useState } from 'react';
import { api, useApp } from './lib.js';
import { Act, Sheet, Wait } from './ui.jsx';

const SIDES = ['front', 'back'];
const Pickfile = ({ label, run, children, className = 'soft' }) => (
  <label className={`${className} pickfile`}><input type="file" accept="image/*" aria-label={label} onChange={(e) => { const f = e.target.files[0]; e.target.value = ''; if (f) run(f); }} />{children}</label>
);

export async function sendDocument(leaseId, draft) {
  let ok = true;
  for (const side of SIDES) {
    if (!draft[side]) continue;
    const form = new FormData();
    form.append('photo', draft[side]);
    try { await api(`/leases/${leaseId}/document/${side}`, { method: 'PUT', form }); } catch { ok = false; }
  }
  return ok;
}

/* В форме сдачи: договора ещё нет, снимки ждут сохранения */
export function DocumentDraft({ draft, set }) {
  const { t } = useApp();
  return (
    <section><h2>{t.doc}</h2><small>{t.docHint}</small>
      <div className="two sides">{SIDES.map((k) => (
        <div key={k}><Pickfile label={t.docSide[k]} run={(f) => set({ ...draft, [k]: f })}>{draft[k] ? <Shot file={draft[k]} /> : <><b aria-hidden="true">+</b>{t.docSide[k]}</>}</Pickfile>
          {draft[k] && <button type="button" className="quiet red small" onClick={() => set({ ...draft, [k]: null })}>{t.removePhoto}</button>}</div>
      ))}</div>
    </section>
  );
}

function Shot({ file }) {
  const src = useMemo(() => URL.createObjectURL(file), [file]);
  useEffect(() => () => URL.revokeObjectURL(src), [src]);
  return <img src={src} alt="" />;
}

/* На экране квартиры: снимок виден только после нажатия, рядом могут быть посторонние */
export function Document({ x, reload, past }) {
  const { t, say } = useApp();
  const [open, setOpen] = useState(null);
  const [busy, setBusy] = useState(null);
  const put = (side) => async (f) => {
    setBusy(side);
    if (await sendDocument(x.id, { [side]: f })) { setOpen(null); say(t.saved); reload(); } else say(t.e_photo_bad, true);
    setBusy(null);
  };
  const sides = past ? SIDES.filter((k) => x.document[k]) : SIDES;
  if (!sides.length) return null;
  return (
    <>
      <div className="two sides">{sides.map((k) => (x.document[k]
        ? <button type="button" key={k} className="soft has" onClick={() => setOpen(k)}><b aria-hidden="true">✓</b>{t.docSide[k]}</button>
        : <Pickfile key={k} label={t.docSide[k]} run={put(k)}>{busy === k ? t.docSending : <><b aria-hidden="true">+</b>{t.docSide[k]}</>}</Pickfile>))}</div>
      {open && <View {...{ x, past }} side={open} close={() => setOpen(null)} put={put(open)} done={() => { setOpen(null); reload(); }} />}
    </>
  );
}

function View({ x, side, past, close, put, done }) {
  const { t } = useApp();
  const [src, setSrc] = useState(null);
  const [error, setError] = useState(null);
  const [sure, setSure] = useState(false);
  const url = `/leases/${x.id}/document/${side}`;
  useEffect(() => {
    let made;
    let live = true;
    api(url, { blob: true }).then((b) => { if (live) setSrc(made = URL.createObjectURL(b)); }, (e) => live && setError(e.message));
    return () => { live = false; if (made) URL.revokeObjectURL(made); };
  }, [url]);
  return (
    <Sheet title={t.docSide[side]} close={close}>
      <p>{x.tenant_name}</p>
      {src ? <img src={src} alt={t.docSide[side]} /> : <Wait error={error} />}
      {!past && <Pickfile label={t.docReplace} run={put}>{t.docReplace}</Pickfile>}
      {sure ? <Act className="danger" run={async () => { await api(url, { method: 'DELETE' }); done(); }}>{t.docDropSure}</Act>
        : <button type="button" className="quiet red" onClick={() => setSure(true)}>{t.removePhoto}</button>}
    </Sheet>
  );
}
