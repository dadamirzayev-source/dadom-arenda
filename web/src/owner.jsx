import { useMemo, useState } from 'react';
import { KINDS, billsOf, SHORT, addYear, api, copy, daysBetween, num, parts, phoneView, sendMeters, openTg, useApp, useLoad } from './lib.js';
import { Act, Area, Ask, Check, CopyRow, Input, MeterFields, Meters, Money, Pick, Row, Sheet, Wait } from './ui.jsx';
import { FlatPic, House } from './house.jsx';
import { Calm, Icon, Logo, Skyline } from './icons.jsx';
import building from './img/building.webp';
import { Phones } from './login.jsx';
import { Bills } from './cabinets.jsx';
import { Document, DocumentDraft, sendDocument } from './document.jsx';

export const Sums = ({ v, empty }) => {
  const { t } = useApp();
  const list = [v.UZS && t.money(v.UZS, 'UZS'), v.USD && t.money(v.USD, 'USD')].filter(Boolean);
  return list.length ? list.map((s) => <span key={s} style={{ display: 'block' }}>{s}</span>) : empty;
};

export const sumLoans = (list, side) => list.filter((l) => l.side === side).reduce((o, l) => ({ ...o, [l.currency]: o[l.currency] + l.left }), { UZS: 0, USD: 0 });

export const Back = () => {
  const { t, back } = useApp();
  return <button type="button" className="quiet" style={{ alignSelf: 'flex-start', padding: 0 }} onClick={() => back()}>‹ {t.back}</button>;
};
export const Top = ({ title, sub }) => <header className="top"><div><Back /><h1>{title}</h1>{sub && <small>{sub}</small>}</div></header>;

/* Список дел собирается из договоров: сначала то, что требует ответа */
function todo({ leases, reminders, loans }, t, today) {
  const out = [];
  for (const r of reminders) {
    if (!r.sent && daysBetween(today, r.date) > 14) continue;
    out.push({ key: 'r' + r.id, kind: 'reminder', date: r.date, what: r.text, note: [r.flat, r.sent ? t.undone : `${t.rel(r.date)}, ${r.time}`].filter(Boolean).join(', '), red: r.sent, x: r });
  }
  for (const l of loans) {
    if (l.due && daysBetween(today, l.due) <= 14) out.push({ key: 'l' + l.id, kind: 'loan', date: l.due, what: l.side === 'lent' ? t.toReturn(l.person) : t.youReturn(l.person), note: `${t.money(l.left, l.currency)}, ${t.rel(l.due)}`, red: l.due < today, x: l });
  }
  for (const x of leases) {
    const at = (kind, date, what, note, red) => out.push({ key: kind + x.id, kind, date, what, note, red, x });
    if (x.claim) at('claim', x.claim.paid_on, t.claims(x.tenant_name), `${x.flat}, ${t.money(x.claim.amount, x.currency)}`);
    else if (x.debt) at('debt', x.overdue_since, x.overdue_days ? t.late(x.tenant_name) : t.pays(x.tenant_name), `${t.money(x.debt, x.currency)}, ${x.overdue_days ? t.overdue(t.days(x.overdue_days)) : t.today}`, x.overdue_days > 0);
    if (x.status !== 'active') continue;
    if (!x.debt && x.next_due && daysBetween(today, x.next_due) <= 14) at('next', x.next_due, t.pays(x.tenant_name), `${t.money(x.next_amount, x.currency)}, ${t.rel(x.next_due)}`);
    if (x.end && daysBetween(today, x.end) <= 30) at('end', x.end, x.end < today ? t.expired : t.ends, `${x.flat}, ${t.rel(x.end)}`, x.end < today);
    if (x.registered_until && daysBetween(today, x.registered_until) <= 30) at('reg', x.registered_until, t.regEnds, `${x.flat}, ${t.rel(x.registered_until)}`, x.registered_until < today);
  }
  return out.sort((a, b) => (b.kind === 'claim') - (a.kind === 'claim') || a.date.localeCompare(b.date));
}

export function Home() {
  const { t, me, go } = useApp();
  const { data, error, reload } = useLoad('/home');
  if (!data) return <Wait {...{ error, reload }} />;
  const active = data.leases.filter((x) => x.status === 'active');
  const total = active.length + data.free.length;
  if (!total && !data.leases.length) {
    return <div className="empty"><House /><h1>{t.firstFlat}</h1><p>{t.firstFlatText}</p><button type="button" className="main" onClick={() => go('flat-form')}>{t.addFlat}</button>{me.ai && <button type="button" className="soft" onClick={() => go('notebook')}>{t.bookBtn}</button>}</div>;
  }
  const list = todo(data, t, me.today);
  const few = total <= 2;
  const short = (iso) => `${parts(iso)[2]} ${SHORT[t.lang][parts(iso)[1] - 1]}`;
  const badge = (x) => (x.overdue_days ? ['bad', t.overdue(t.days(x.overdue_days))] : x.debt ? ['pay', t.payOn(t.today)] : ['', x.next_due ? t.payOn(short(x.next_due)) : t.leased]);
  const cards = [
    ...active.map((x) => ({ id: x.flat_id, title: x.flat, photo: x.photo, on: true, who: x.tenant_name, badge: badge(x) })),
    ...data.free.map((f) => ({ id: f.id, title: f.title, photo: f.photo, on: false, badge: ['free', t.free] })),
  ];
  const owes = data.debt.UZS || data.debt.USD;
  return (
    <>
      <header className="brand">
        <img src={building} alt="" />
        <div className="name"><Logo /><b>ARENDA<br />KVARTIR</b></div>
        <p>{t.brand}</p>
      </header>
      <div className="stack">
        <section className="income">
          <span className="tile"><Icon k="calendar" s={32} /></span>
          <div><p>{t.monthly}</p>
            <h1>{data.monthly.UZS || !data.monthly.USD ? t.money(data.monthly.UZS, 'UZS') : ''}{data.monthly.USD ? <em>{data.monthly.UZS ? '+ ' : ''}{t.money(data.monthly.USD, 'USD')}</em> : null}</h1>
            <p>{t.rented(active.length, total)}</p></div>
          <Skyline />
        </section>
        {me.ai && <button type="button" className="main helper" onClick={() => go('assistant')}><Icon k="chat" s={26} />{t.askHelper}</button>}
        <div className={few ? 'homes' : 'homes many'}>
          {cards.map((c) => (
            <button type="button" className="home" key={c.id} onClick={() => go('flat', { id: c.id })}>
              <FlatPic id={c.id} photo={c.photo} on={c.on} />
              <span className="info"><strong>{c.title}</strong>{c.who && <small>{c.who}</small>}<span className={`badge ${c.badge[0]}`}>{c.badge[1]}</span></span>
              <Icon k="next" />
            </button>
          ))}
        </div>
        <div className="twin">
          <button type="button" className={owes ? 'owe' : 'ok'} onClick={() => go('money')}>
            <span className="tile"><Icon k="money" /></span><small>{t.owe}</small>
            <b><Sums v={data.debt} empty={<>{t.noDebts} <span className="tick"><Icon k="check" s={16} w={3} /></span></>} /></b>
          </button>
          <div><span className="tile"><Icon k="shield" /></span><small>{t.deposits}</small><b><Sums v={data.deposits} empty={t.no} /></b></div>
        </div>
        {data.loans.length > 0 && (
          <div className="twin plain">
            {['lent', 'borrowed'].map((side) => <button type="button" key={side} onClick={() => go('money')}><small>{side === 'lent' ? `${t.lentTo}: ${t.byPeople.toLowerCase()}` : t.borrowedFrom}</small><b className={side === 'lent' ? 'blue' : 'red'}><Sums v={sumLoans(data.loans, side)} empty={t.no} /></b></button>)}
          </div>
        )}
        <section className="panel">
          <h2><span className="tile"><Icon k="list" /></span>{t.next}</h2>
          {!list.length && <div className="none"><p>{t.nothing}</p><Calm /></div>}
          {list.map((i) => (
            <button type="button" className="todo" key={i.key} onClick={() => (i.kind === 'claim' ? go('claim', { id: i.x.claim.id }) : i.kind === 'reminder' ? go('reminder', { item: i.x }) : i.kind === 'loan' ? go('loan', { id: i.x.id }) : go('flat', { id: i.x.flat_id }))}>
              <time dateTime={i.date}><b>{parts(i.date)[2]}</b>{SHORT[t.lang][parts(i.date)[1] - 1]}</time>
              <span><strong>{i.what}</strong><small className={i.red ? 'red' : ''}>{i.note}</small></span>
            </button>
          ))}
          <button type="button" className="soft wide" onClick={() => go('reminder')}><Icon k="bell" s={22} />{t.addReminder}</button>
        </section>
      </div>
    </>
  );
}

export function Flats() {
  const { t, me, go } = useApp();
  const { data, error, reload } = useLoad('/flats');
  return (
    <>
      <header className="top"><h1>{t.flats}</h1><button type="button" className="soft" onClick={() => go('flat-form')}>{t.add}</button></header>
      {!data ? <Wait {...{ error, reload }} /> : (
        <div className="cards">
          {me.ai && <button type="button" className="soft" style={{ gap: 10 }} onClick={() => go('notebook')}><Icon k="list" s={24} />{t.bookBtn}</button>}
          {!data.length && <div className="empty"><p>{t.firstFlat}</p></div>}
          {data.map((f) => {
            const x = f.lease;
            return (
              <button type="button" className="card" key={f.id} onClick={() => go('flat', { id: f.id })}>
                <FlatPic id={f.id} photo={f.photo} on={!!x} />
                <div><strong>{f.title}</strong>
                  {x ? (
                    <><span>{x.tenant_name}</span><small>{x.end ? `${t.until}: ${t.date(x.end)}` : t.openEnded}</small>
                      <span className="ends"><span>{x.price ? t.money(x.price, x.currency) : t.noPrice}</span>{x.overdue_days ? <span className="red">{t.debt}</span> : x.next_due && <span className="blue">{t.date(x.next_due)}</span>}</span></>
                  ) : <span className="badge free">{t.free}</span>}
                </div>
              </button>
            );
          })}
        </div>
      )}
    </>
  );
}

export function FlatForm({ flat }) {
  const { t, back, swap, say } = useApp();
  const [f, set] = useState(flat || { title: '', address: '', cadastre: '', note: '', accounts: {} });
  const [bad, setBad] = useState(false);
  const [ask, setAsk] = useState(false);
  const [file, setFile] = useState(null); // null: не трогали, false: убрать, иначе новый файл
  const preview = useMemo(() => (file ? URL.createObjectURL(file) : null), [file]);
  const put = (k) => (v) => set({ ...f, [k]: v });
  const save = async () => {
    if (!f.title.trim()) { setBad(true); say(t.e_required, true); return; }
    const { title, address, cadastre, note, accounts } = f;
    const r = await api(flat ? `/flats/${flat.id}` : '/flats', { method: flat ? 'PUT' : 'POST', body: { title, address, cadastre, note, accounts } });
    try {
      if (file) { const form = new FormData(); form.append('photo', file); await api(`/flats/${r.id}/photo`, { method: 'POST', form }); }
      if (file === false && flat?.photo) await api(`/flats/${r.id}/photo`, { method: 'DELETE' });
    } catch (e) { say(t.err(e.message), true); } // сама квартира уже сохранена
    if (flat) back(); else swap('flat', { id: r.id });
  };
  return (
    <>
      <Top title={flat ? t.editFlat : t.newFlat} />
      <div className="pad">
        <Input label={t.flatTitle} hint={t.flatTitleHint} error={bad && !f.title.trim()} value={f.title} set={put('title')} maxLength={120} />
        <div className="field"><label>{t.flatPhoto}</label>
          <div className="shot">{preview ? <img className="pic" src={preview} alt="" /> : <FlatPic id={flat?.id} photo={file === false ? null : flat?.photo} />}
            <div><label className="soft pickfile"><input type="file" accept="image/*" onChange={(e) => e.target.files[0] && setFile(e.target.files[0])} />{file || (flat?.photo && file !== false) ? t.changePhoto : t.addPhoto}</label>
              {(file || (flat?.photo && file !== false)) && <button type="button" className="quiet red" onClick={() => setFile(false)}>{t.removePhoto}</button>}</div></div></div>
        <Input label={t.address} value={f.address} set={put('address')} maxLength={300} />
        <Input label={t.cadastre} value={f.cadastre} set={put('cadastre')} maxLength={60} />
        <section style={{ display: 'grid', gap: 14 }}><h2>{t.accounts}</h2>
          {(flat?.accounts.hot_water ? [...KINDS, 'hot_water'] : KINDS).map((k) => <Input key={k} label={k === 'sdh' ? <b className="sdh">{t.sdh}</b> : t[k]} value={f.accounts[k]} maxLength={60} set={(v) => set({ ...f, accounts: { ...f.accounts, [k]: v } })} />)}
        </section>
        <Area label={t.note} hint={t.noteOwner} value={f.note} set={put('note')} />
        {flat && !flat.lease && <button type="button" className="quiet red" onClick={() => setAsk(true)}>{t.hideFlat}</button>}
      </div>
      <div className="foot"><Act run={save}>{t.save}</Act></div>
      {ask && <Ask text={t.hideFlatAsk} yes={t.hideFlat} close={() => setAsk(false)} run={async () => { await api(`/flats/${flat.id}`, { method: 'DELETE' }); back(2); }} />}
    </>
  );
}

export function FlatPage({ id }) {
  const { t, go, say } = useApp();
  const { data: f, error, reload } = useLoad(`/flats/${id}`);
  const [sheet, setSheet] = useState(null);
  const [draft, setDraft] = useState({});
  if (!f) return <><header className="top"><Back /></header><Wait {...{ error, reload }} /></>;
  const x = f.lease;
  const done = () => { setSheet(null); reload(); };
  const accounts = billsOf(f.accounts);
  const stages = x ? [['in', t.metersIn], ['out', t.metersOut]].map(([s, name]) => [s, name, x.meters.filter((m) => m.stage === s)]) : [];
  return (
    <>
      <header className="hero"><button type="button" className="quiet" style={{ color: '#dbe3ff', padding: 0 }} onClick={() => go('flats')}>‹ {t.flats}</button><div className="named"><FlatPic id={f.id} photo={f.photo} on={!!x} /><div><h1>{f.title}</h1>{f.address && <p>{f.address}</p>}</div></div></header>
      {x && (
        <div className="tenant">
          <div className="who"><div><strong>{x.tenant_name}</strong>{x.tenant_phone && <>{phoneView(x.tenant_phone)}<br /></>}{x.connected ? t.connected : t.notConnected}</div>
            {x.connected ? <a className="main dark" href={`tel:+${x.tenant_phone}`}>{t.call}</a> : x.tenant_phone ? <button type="button" className="main dark" onClick={() => go('invite', { id, name: x.tenant_name })}>{t.invite}</button> : <button type="button" className="main dark" onClick={() => go('lease', { flat: f, lease: x })}>{t.fillIn}</button>}</div>
          <dl>
            <div><dt>{t.rentOn(x.pay_day)}</dt><dd>{x.price ? t.money(x.price, x.currency) : t.notSet}</dd></div>
            <div><dt>{t.depositYou}</dt><dd>{x.deposit ? t.money(x.deposit, x.currency) : t.no}</dd></div>
            <div><dt>{t.until}</dt><dd>{x.end ? t.date(x.end) : t.openEnded}</dd></div>
            <div><dt>{t.debt}</dt><dd className={x.debt ? 'red' : ''}>{x.debt ? t.money(x.debt, x.currency) : t.no}</dd></div>
            {x.next_due && <div style={{ gridColumn: '1 / -1' }}><dt>{t.nextPay}</dt><dd>{t.date(x.next_due)}, {t.money(x.next_amount, x.currency)}</dd></div>}
          </dl>
          <div className="reg">{x.registered ? `✓ ${t.regYes(x.registered_until && t.date(x.registered_until))}` : t.regNo}</div>
        </div>
      )}
      <div className="pad">
        {x?.claim && <button type="button" className="tip" style={{ textAlign: 'left' }} onClick={() => go('claim', { id: x.claim.id })}><b>{t.claims(x.tenant_name)}</b><br />{t.money(x.claim.amount, x.currency)}</button>}
        {!x && <button type="button" className="main" onClick={() => go('rent', { flat: f })}>{t.rent}</button>}
        {(f.cadastre || accounts.length > 0) && <section><h2>{t.accounts}</h2>{f.cadastre && <CopyRow k={t.cadastre} v={f.cadastre} />}{accounts.map((k) => <CopyRow key={k} k={t[k]} v={f.accounts[k]} />)}{x && <small>{t.tenantSees}</small>}</section>}
        {x && <section><h2>{t.doc}</h2><Document x={x} reload={reload} /></section>}
        <Bills f={f} reload={reload} />
        {x && (
          <section><h2>{t.meters}</h2>
            {!x.meters.length && <p style={{ color: 'var(--soft)' }}>{t.noMeters}</p>}
            {stages.map(([s, name, list]) => list.length > 0 && <div key={s}><small>{name}</small><Meters list={list} remove={(m) => setSheet({ del: m })} /></div>)}
            <button type="button" className="soft" style={{ width: '100%', marginTop: 12 }} onClick={() => { setDraft({}); setSheet('meters'); }}>{t.addMeters}</button>
          </section>
        )}
        <section><h2>{t.works}</h2>
          {!f.reminders.length && <p style={{ color: 'var(--soft)' }}>{t.noWorks}</p>}
          {f.reminders.map((r) => <button type="button" className="row tap" key={r.id} onClick={() => go('reminder', { item: r })}><span>{r.text}</span><b className={r.sent ? 'red' : ''}>{r.sent ? t.undone : `${t.date(r.date)}, ${r.time}`}</b></button>)}
          <button type="button" className="soft wide" onClick={() => go('reminder', { flat: f })}><Icon k="bell" s={22} />{t.addReminder}</button>
        </section>
        <section><h2>{t.spent}</h2>
          {!f.entries.length && <p style={{ color: 'var(--soft)' }}>{t.noRecords}</p>}
          {f.entries.map((e) => <div className="row" key={e.id}><span>{t['c_' + e.category]}<small>{[t.date(e.on), e.note].filter(Boolean).join(', ')}</small></span><b className={e.kind === 'out' ? 'red' : 'blue'}>{e.kind === 'out' ? '− ' : '+ '}{t.money(e.amount, e.currency)}</b></div>)}
          <button type="button" className="soft wide" onClick={() => go('entry', { kind: 'out', flat: f })}>{t.addExpense}</button>
        </section>
        {x?.note && <section><h2>{t.note}</h2><p style={{ whiteSpace: 'pre-line' }}>{x.note}</p></section>}
        {f.note && <section><h2>{t.note}</h2><p style={{ whiteSpace: 'pre-line' }}>{f.note}</p></section>}
        {x && (
          <section><h2>{t.payments}</h2>
            {!x.payments.some((p) => p.status === 'confirmed') && <p style={{ color: 'var(--soft)' }}>{t.noPayments}</p>}
            {x.payments.filter((p) => p.status === 'confirmed').map((p) => <div className="row" key={p.id}><span>{t.date(p.paid_on)}</span><b>{t.money(p.amount, x.currency)}</b><button type="button" className="quiet small" onClick={() => setSheet({ undo: p })}>{t.undo}</button></div>)}
          </section>
        )}
        {f.history.length > 0 && (
          <section><h2>{t.history}</h2>{f.history.map((h) => (
            <details key={h.id}><summary>{h.tenant_name}, {t.date(h.start)} – {t.date(h.ended_on)}</summary>
              {h.tenant_phone && <Row k={t.phone} v={phoneView(h.tenant_phone)} />}<Row k={t.price} v={h.price ? t.money(h.price, h.currency) : t.notSet} />
              {h.debt > 0 && <Row k={t.debt} v={<span className="red">{t.money(h.debt, h.currency)}</span>} />}
              {h.debt > 0 && <button type="button" className="soft" style={{ width: '100%', marginTop: 8 }} onClick={() => setSheet({ pay: h })}>{t.received}</button>}
              <Meters list={h.meters} />
              {h.payments.filter((p) => p.status === 'confirmed').map((p) => <Row key={p.id} k={`${t.date(p.paid_on)}${p.source === 'deposit' ? `, ${t.fromDeposit}` : ''}`} v={t.money(p.amount, h.currency)} />)}
              <Document x={h} reload={reload} past />
              {h.note && <p>{h.note}</p>}
            </details>
          ))}</section>
        )}
        <button type="button" className="quiet" onClick={() => go('flat-form', { flat: f })}>{t.editFlat}</button>
      </div>
      {x && (
        <div className="foot">
          <div className="two" style={{ gridTemplateColumns: '1.5fr 1fr' }}><button type="button" className="main" onClick={() => setSheet({ pay: x })}>{t.received}</button><button type="button" className="line" onClick={() => go('lease', { flat: f, lease: x })}>{t.contract}</button></div>
          <button type="button" className="quiet red" onClick={() => go('end', { lease: x })}>{t.finish}</button>
        </div>
      )}
      {sheet?.pay && <PaySheet x={sheet.pay} close={() => setSheet(null)} done={done} />}
      {sheet?.undo && <Ask text={t.undoAsk} yes={t.undo} close={() => setSheet(null)} run={async () => { await api(`/payments/${sheet.undo.id}`, { method: 'DELETE' }); done(); }} />}
      {sheet?.del && <Ask text={`${t[sheet.del.kind]}: ${sheet.del.value || t.photo}`} yes={t.delete} close={() => setSheet(null)} run={async () => { await api(`/meters/${sheet.del.id}`, { method: 'DELETE' }); done(); }} />}
      {sheet === 'meters' && <Sheet title={t.addMeters} close={() => setSheet(null)}><small>{t.metersHint}</small><MeterFields draft={draft} set={setDraft} /><Act run={async () => { const n = await sendMeters(x.id, 'in', draft); if (n) { setDraft(n); reload(); say(t.e_photo_bad, true); } else done(); }}>{t.save}</Act></Sheet>}
    </>
  );
}

function PaySheet({ x, close, done }) {
  const { t, me, say } = useApp();
  const [amount, setAmount] = useState(x.debt || x.next_amount || x.price || '');
  const [when, setWhen] = useState(me.today);
  return (
    <Sheet title={t.received} close={close}>
      <p>{x.tenant_name}</p>
      <Money label={`${t.howMuch}, ${x.currency === 'USD' ? '$' : t.som}`} hint={t.partHint} value={amount} set={setAmount} />
      <Input label={t.when} type="date" max={me.today} value={when} set={setWhen} />
      <Act disabled={!amount || !when} run={async () => { await api(`/leases/${x.id}/payments`, { method: 'POST', body: { amount, paid_on: when } }); say(t.saved); done(); }}>{t.record}</Act>
    </Sheet>
  );
}

// Так сервер записывает договор, у которого не указали имя
const NONAME = ['Без имени', 'Ismsiz'];

export function LeaseForm({ flat, lease }) {
  const { t, me, say, swap, back } = useApp();
  const [f, set] = useState(() => (lease ? { ...lease, tenant_name: NONAME.includes(lease.tenant_name) ? '' : lease.tenant_name, tenant_phone: lease.tenant_phone ? phoneView(lease.tenant_phone) : '+998 ', price: lease.price || '', deposit: lease.deposit || '' } : {
    tenant_name: '', tenant_phone: '+998 ', start: me.today, end: addYear(me.today), pay_day: parts(me.today)[2], price: '', deposit: '', registered: false, registered_until: '', note: '',
  }));
  const [open, setOpen] = useState(lease ? !lease.end : false);
  const [manual, setManual] = useState(null);
  const [meters, setMeters] = useState({});
  const [doc, setDoc] = useState({});
  const [bad, setBad] = useState(false);
  const put = (k) => (v) => set((o) => ({ ...o, [k]: v }));
  // Валюту можно выбрать, пока по договору не было ни цены, ни оплат
  const choose = !lease || (!lease.price && !lease.payments.length);
  const cur = choose ? manual || ((f.price || f.deposit || 0) <= 10000 ? 'USD' : 'UZS') : lease.currency;
  const unit = cur === 'USD' ? '$' : t.som;
  const typed = String(f.tenant_phone).replace(/\D/g, '');
  const digits = typed === '998' ? '' : typed;
  const day = num(f.pay_day);
  // Пустое поле не ошибка, ошибка только недописанное
  const wrong = { phone: digits && (digits.length < 9 || digits.length === 10 || digits.length > 15), day: String(f.pay_day).trim() && (day < 1 || day > 31), end: !open && f.end && f.start && f.end < f.start };
  const save = async () => {
    if (Object.values(wrong).some(Boolean)) { setBad(true); say(wrong.end ? t.e_dates : wrong.phone ? t.e_phone : t.e_day, true); setTimeout(() => document.querySelector('.bad input')?.scrollIntoView({ block: 'center' })); return; }
    const body = { tenant_name: f.tenant_name, tenant_phone: digits, start: f.start || null, end: (!open && f.end) || null, pay_day: day || null, price: f.price || 0, currency: choose ? cur : null, deposit: f.deposit || 0, registered: f.registered, registered_until: (f.registered && f.registered_until) || null, note: f.note };
    if (lease) { await api(`/leases/${lease.id}`, { method: 'PATCH', body }); say(t.saved); back(); return; }
    const r = await api(`/flats/${flat.id}/lease`, { method: 'POST', body });
    const failed = await sendMeters(r.id, 'in', meters);
    const sent = await sendDocument(r.id, doc);
    if (r.tenant_phone) swap('invite', { id: flat.id, name: r.tenant_name, fresh: true });
    else { swap('flat', { id: flat.id }); if (!failed && sent) say(t.saved); }
    if (!sent) say(t.docFailed, true);
    if (failed) say(t.metersFailed, true);
  };
  return (
    <>
      <Top title={lease ? t.editLease : t.rent} sub={flat.title} />
      <div className="pad">
        <p className="tip">{lease ? t.editLeaseHint : t.rentAny}</p>
        <Input label={t.name} value={f.tenant_name} set={put('tenant_name')} maxLength={200} />
        <Input label={t.phone} hint={lease?.tenant_phone && digits !== lease.tenant_phone ? t.phoneWarn : t.phoneHint} error={bad && wrong.phone} type="tel" value={f.tenant_phone} set={put('tenant_phone')} />
        {!lease && <DocumentDraft draft={doc} set={setDoc} />}
        <div className="field"><label>{t.term}</label><Pick label={t.term} value={open} set={setOpen} options={[[false, t.fixed], [true, t.open]]} /></div>
        <div className={lease || open ? '' : 'two'}>
          {!lease && <Input label={t.start} type="date" value={f.start} set={(v) => set((o) => ({ ...o, start: v, end: v && o.end === (o.start && addYear(o.start)) ? addYear(v) : o.end, pay_day: v && num(o.pay_day) === parts(o.start || v)[2] ? parts(v)[2] : o.pay_day }))} />}
          {!open && <Input label={t.end} type="date" error={bad && wrong.end} min={f.start} value={f.end} set={put('end')} />}
        </div>
        <div className="two" style={{ gridTemplateColumns: '1.5fr 1fr' }}>
          <Money label={choose ? t.price : `${t.price}, ${unit}`} value={f.price} set={(v) => { put('price')(v); setManual(null); }} />
          <Input label={t.payDay} error={bad && wrong.day} inputMode="numeric" maxLength={2} value={f.pay_day} set={put('pay_day')} />
        </div>
        {choose && <div className="field"><Pick label={t.price} value={cur} set={setManual} options={[['USD', t.usd], ['UZS', t.uzs]]} /><small>{t.curHint}</small></div>}
        <Money label={`${t.deposit}, ${unit}`} value={f.deposit} set={put('deposit')} />
        <div className="box"><Check value={f.registered} set={(v) => set((o) => ({ ...o, registered: v, registered_until: v && !o.registered_until && !open ? o.end : o.registered_until }))}>{t.registered}</Check>
          {f.registered && <Input label={t.regUntil} type="date" value={f.registered_until} set={put('registered_until')} />}</div>
        {!lease && <section><h2>{t.meters}</h2><small>{t.metersHint}</small><MeterFields draft={meters} set={setMeters} /></section>}
        <Area label={t.note} hint={t.noteOwner} value={f.note} set={put('note')} />
      </div>
      <div className="foot"><Act run={save}>{lease ? t.save : t.doRent}</Act></div>
    </>
  );
}

export function Invite({ id, name, fresh }) {
  const { t, me, say, back, swap } = useApp();
  const url = `https://t.me/${me.bot}?start=1`;
  const share = `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(t.shareText)}`;
  return (
    <>
      <Top title={fresh ? t.done : t.invite} />
      <div className="pad"><p>{t.sendLink(name)}</p><div className="link">{url}</div>
        <button type="button" className="main" onClick={() => openTg(share)}>{t.send}</button>
        <button type="button" className="soft" onClick={() => copy(url).then(() => say(t.copied))}>{t.copyLink}</button>
        {fresh && <button type="button" className="quiet" onClick={() => swap('flat', { id })}>{t.toFlat}</button>}
        {!fresh && <button type="button" className="quiet" onClick={() => back()}>{t.toFlat}</button>}</div>
    </>
  );
}

export function EndLease({ lease: x }) {
  const { t, go, say } = useApp();
  const [back_, setBack] = useState(x.deposit);
  const [meters, setMeters] = useState({});
  const keep = x.deposit - (back_ || 0);
  const unit = x.currency === 'USD' ? '$' : t.som;
  const run = async () => {
    if (keep < 0) { say(t.e_too_much, true); return; }
    const failed = await sendMeters(x.id, 'out', meters);
    if (failed) { setMeters(failed); say(t.e_photo_bad, true); return; }
    await api(`/leases/${x.id}/end`, { method: 'POST', body: { returned: back_ || 0 } });
    go('flats');
  };
  return (
    <>
      <Top title={t.finishTitle} sub={`${x.flat}, ${x.tenant_name}`} />
      <div className="pad">
        {x.debt > 0 && <Row k={t.debtNow} v={<span className="red">{t.money(x.debt, x.currency)}</span>} />}
        {x.deposit > 0 && <div className="tenant" style={{ borderRadius: 14 }}><div>{t.depositYou}: <b>{t.money(x.deposit, x.currency)}</b></div><Money label={`${t.depReturn}, ${unit}`} error={keep < 0} value={back_} set={setBack} />{keep > 0 && <div>{t.withheld}: <b>{t.money(keep, x.currency)}</b>{x.debt > 0 && <><br />{t.withheldHint}</>}</div>}</div>}
        <section><h2>{t.metersOut}</h2><small>{t.metersHint}</small><MeterFields draft={meters} set={setMeters} /></section>
        <div className="tip"><b>{t.whatHappens}</b><ul>{[t.h1, t.h2, t.h3, t.h4].map((s) => <li key={s}>{s}</li>)}</ul></div>
      </div>
      <div className="foot"><Act className="danger" run={run}>{t.finishBtn}</Act></div>
    </>
  );
}

export function Claim({ id }) {
  const { data, error, reload } = useLoad('/payments');
  const { t } = useApp();
  if (!data) return <><Top title={t.claimTitle} /><Wait {...{ error, reload }} /></>;
  const p = data.find((i) => i.id === Number(id) && i.status === 'claimed');
  return <><Top title={t.claimTitle} />{p ? <ClaimForm p={p} /> : <div className="empty"><p>{t.claimGone}</p></div>}</>;
}

function ClaimForm({ p }) {
  const { t, back, say } = useApp();
  const [amount, setAmount] = useState(p.amount);
  const send = (what, body) => async () => { await api(`/payments/${p.id}/${what}`, { method: 'POST', body }); say(t.saved); back(); };
  return (
    <div className="pad">
      <div className="tenant" style={{ borderRadius: 14 }}><div><b>{p.tenant_name}</b> {t.claimSays}</div><div className="big">{t.money(p.amount, p.currency)}</div><div>{p.flat}, {t.date(p.paid_on)}</div></div>
      <Money label={`${t.howMuch}, ${p.currency === 'USD' ? '$' : t.som}`} hint={t.partHint} value={amount} set={setAmount} />
      <Act disabled={!amount} run={send('confirm', { amount })}>{t.gotAll}{amount ? ` ${t.money(amount, p.currency)}` : ''}</Act>
      <Act className="line" run={send('reject')}>{t.notGot}</Act>
    </div>
  );
}

export function Lang() {
  const { t, me, setMe, say } = useApp();
  return <Pick label={t.language} value={me.lang} options={[['uz', 'O‘zbekcha'], ['ru', 'Русский']]} set={(lang) => api('/me', { method: 'PATCH', body: { lang } }).then(setMe, (e) => say(t.err(e.message), true))} />;
}

export function Settings() {
  const { t } = useApp();
  const { data, error, reload } = useLoad('/settings');
  return <><header className="top"><h1>{t.settings}</h1></header><div className="pad"><section><h2>{t.language}</h2><Lang /></section><TextSize />{data ? <><SettingsForm data={data} /><Phones /></> : <Wait {...{ error, reload }} />}</div></>;
}

function TextSize() {
  const { t, me, setMe, say } = useApp();
  // Меняется сразу, чтобы было видно результат; если не сохранилось, возвращается
  const pick = async (text_size) => {
    setMe({ ...me, text_size });
    try { setMe(await api('/me', { method: 'PATCH', body: { text_size } })); } catch (e) { setMe(me); say(t.err(e.message), true); }
  };
  return (
    <section><h2>{t.textSize}</h2>
      <div className="chips sizes">{[1, 2, 3].map((n) => <button type="button" key={n} aria-pressed={me.text_size === n} onClick={() => pick(n)}><i aria-hidden="true">А</i>{t.sizes[n - 1]}</button>)}</div>
    </section>
  );
}

function SettingsForm({ data }) {
  const { t, say } = useApp();
  const [f, set] = useState({ ...data, phone: data.phone ? phoneView(data.phone) : '+998 ' });
  const save = async () => {
    const phone = f.phone.replace(/\D/g, '');
    await api('/settings', { method: 'PUT', body: { ...f, phone: phone.length < 9 ? '' : phone } });
    say(t.saved);
  };
  return (
    <>
      <section style={{ display: 'grid', gap: 14 }}><h2>{t.digest}</h2><Input type="time" label={t.digestTime} value={f.digest_time} set={(v) => set({ ...f, digest_time: v })} />
        <div><small>{t.sectionsTitle}</small>{Object.keys(f.sections).map((k) => <Check key={k} value={f.sections[k]} set={(v) => set({ ...f, sections: { ...f.sections, [k]: v } })}>{t['s_' + k]}</Check>)}</div></section>
      <Input type="time" label={t.tenantTime} value={f.tenant_time} set={(v) => set({ ...f, tenant_time: v })} />
      <Input type="tel" label={t.myPhone} value={f.phone} set={(v) => set({ ...f, phone: v })} />
      <Act disabled={!f.digest_time || !f.tenant_time} run={save}>{t.save}</Act>
    </>
  );
}
