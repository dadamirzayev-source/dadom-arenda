import { useEffect, useMemo, useState } from 'react';
import { KINDS, api, useApp, useLoad } from './lib.js';
import { Icon } from './icons.jsx';
import { Top } from './owner.jsx';
import { Act, Area, Field, Input, Wait } from './ui.jsx';

const MAX = 6;

/* Блокнот: текст или фото становятся готовыми квартирами, человек проверяет и сохраняет */
export function Notebook() {
  const { t, say, go } = useApp();
  const { data: flats, error, reload } = useLoad('/flats');
  const [text, setText] = useState('');
  const [files, setFiles] = useState([]);
  const [rows, setRows] = useState(null);
  const shots = useMemo(() => files.map((f) => URL.createObjectURL(f)), [files]);
  useEffect(() => () => shots.forEach((u) => URL.revokeObjectURL(u)), [shots]);

  const read = async () => {
    const form = new FormData();
    form.append('text', text);
    files.forEach((f) => form.append('pictures', f));
    setRows((await api('/notebook', { method: 'POST', form })).map((r, key) => ({ ...r, key })));
    window.scrollTo(0, 0);
  };
  const save = async () => {
    await api('/notebook/save', { method: 'POST', body: { flats: rows.map(({ key, doubts, ...r }) => r) } });
    go('flats');
    say(t.saved);
  };
  const edit = (key, change) => setRows((all) => all.map((r) => (r.key === key ? { ...r, ...change } : r)));

  if (!flats) return <><Top title={t.book} /><Wait {...{ error, reload }} /></>;
  if (rows) {
    return (
      <>
        <Top title={t.bookCheck} sub={t.bookFound(rows.length)} />
        <div className="pad">
          <div className="tip">{t.bookTip}</div>
          {rows.map((r) => <Found key={r.key} {...{ r, flats }} set={(c) => edit(r.key, c)} drop={() => setRows(rows.filter((x) => x !== r))} />)}
        </div>
        <div className="foot"><Act disabled={!rows.length} run={save}>{t.bookSave(rows.length)}</Act><button type="button" className="quiet" onClick={() => setRows(null)}>{t.back}</button></div>
      </>
    );
  }
  return (
    <>
      <Top title={t.book} />
      <div className="pad">
        <p>{t.bookHow}</p>
        <Area label={t.bookText} rows={8} placeholder={t.bookExample} value={text} set={setText} />
        <div className="field"><label>{t.bookPhotos}</label>
          <div className="shots">
            {shots.map((u, i) => <button type="button" key={u} aria-label={`${t.removePhoto} ${i + 1}`} onClick={() => setFiles(files.filter((_, n) => n !== i))}><img src={u} alt="" /><i aria-hidden="true">×</i></button>)}
          </div>
          {files.length < MAX && <label className="soft pickfile"><input type="file" accept="image/*" multiple onChange={(e) => { setFiles([...files, ...e.target.files].slice(0, MAX)); e.target.value = ''; }} />{files.length ? t.bookMore : t.addPhoto}</label>}
        </div>
        <small>{t.bookPrivate}</small>
      </div>
      <div className="foot"><Act disabled={!text.trim() && !files.length} run={read}><Busy /></Act></div>
    </>
  );
}

const Busy = () => { const { t } = useApp(); return <span className="busy"><Icon k="list" s={24} /><span>{t.bookRead}</span><em>{t.bookWait}</em></span>; };

function Found({ r, flats, set, drop }) {
  const { t } = useApp();
  const old = flats.find((f) => f.id === r.flat_id);
  // Подсказка под полем: что сомнительно и что записано сейчас
  const about = (k, now, value) => {
    const doubt = r.doubts.includes(k);
    const other = now && now !== value;
    return { error: doubt, hint: [doubt && t.bookDoubt, other && t.bookNow(now)].filter(Boolean).join(' ') };
  };
  const put = (k) => (v) => set({ [k]: v, doubts: r.doubts.filter((d) => d !== k) });
  const bill = (k) => (v) => set({ accounts: { ...r.accounts, [k]: v }, doubts: r.doubts.filter((d) => d !== k) });
  return (
    <section className="found">
      <Field label={t.bookWhere}>{(id) => (
        <select id={id} value={r.flat_id ?? ''} onChange={(e) => set({ flat_id: Number(e.target.value) || null })}>
          <option value="">{t.bookNew}</option>
          {flats.map((f) => <option key={f.id} value={f.id}>{t.bookAdd(f.title)}</option>)}
        </select>
      )}</Field>
      {!old && <Input label={t.flatTitle} error={!r.title.trim()} value={r.title} set={put('title')} maxLength={120} />}
      <Input label={t.address} {...about('address', old?.address, r.address)} value={r.address} set={put('address')} maxLength={300} />
      <Input label={t.cadastre} {...about('cadastre', old?.cadastre, r.cadastre)} value={r.cadastre} set={put('cadastre')} maxLength={60} />
      {KINDS.map((k) => <Input key={k} label={t[k]} {...about(k, old?.accounts[k], r.accounts[k])} value={r.accounts[k]} set={bill(k)} maxLength={60} />)}
      <Area label={t.note} value={r.note} set={put('note')} />
      <button type="button" className="quiet red" onClick={drop}>{t.bookDrop}</button>
    </section>
  );
}
