import { useState } from 'react';
import { SHORT, addDays, api, parts, useApp, useLoad } from './lib.js';
import { Icon } from './icons.jsx';
import { Sums, Top, sumLoans } from './owner.jsx';
import { Act, Area, Ask, Field, Input, Money, Pick, Row, Sheet, Wait } from './ui.jsx';

const CATS = { in: ['salary', 'sale', 'other'], out: ['repair', 'utility', 'tax', 'furniture', 'family', 'transport', 'other'] };
const guess = (n) => ((n || 0) <= 10000 ? 'USD' : 'UZS');
let lastTab = 'debts'; // после записи возвращаемся на ту же вкладку

/* Сумма с валютой: до 10 000 доллары, больше сумы, выбор можно сменить */
function useMoney() {
  const { t } = useApp();
  const [amount, setAmount] = useState('');
  const [manual, setManual] = useState(null);
  const currency = manual || guess(amount);
  const field = (label, bad) => (
    <div className="field"><Money label={label} error={bad && !amount} value={amount} set={(v) => { setAmount(v); setManual(null); }} />
      <Pick label={t.amount} value={currency} set={setManual} options={[['USD', t.usd], ['UZS', t.uzs]]} /></div>
  );
  return { amount, currency, field };
}

function FlatPick({ value, set }) {
  const { t } = useApp();
  const { data } = useLoad('/flats');
  return <Field label={t.flat}>{(id) => <select id={id} value={value ?? ''} onChange={(e) => set(e.target.value ? Number(e.target.value) : null)}><option value="">{t.noFlatPick}</option>{(data || []).map((f) => <option key={f.id} value={f.id}>{f.title}</option>)}</select>}</Field>;
}

export function MoneyPage() {
  const { t, go } = useApp();
  const [tab, setTab] = useState(lastTab);
  return (
    <>
      <header className="top stackhead"><h1>{t.cash}</h1>
        <div className="two"><button type="button" className="plus" onClick={() => go('entry', { kind: 'in' })}>+ {t.income}</button><button type="button" className="minus" onClick={() => go('entry', { kind: 'out' })}>− {t.expense}</button></div></header>
      <div className="pad"><Pick label={t.cash} value={tab} set={(v) => { lastTab = v; setTab(v); }} options={[['debts', t.debts], ['records', t.records], ['report', t.report]]} />
        {tab === 'debts' ? <Debts /> : tab === 'records' ? <Records /> : <Report />}</div>
    </>
  );
}

const Line = ({ name, note, sum, red, sumRed, onClick }) => (
  <button type="button" className="row tap" onClick={onClick}><span><strong>{name}</strong><small className={red ? 'red' : ''}>{note}</small></span><b className={sumRed ? 'red' : ''}>{sum}</b></button>
);

function Debts() {
  const { t, me, go } = useApp();
  const home = useLoad('/home');
  const all = useLoad('/loans');
  if (!home.data || !all.data) return <Wait error={home.error || all.error} reload={() => { home.reload(); all.reload(); }} />;
  const rent = home.data.leases.filter((x) => x.debt).sort((a, b) => b.overdue_days - a.overdue_days);
  const open = all.data.filter((l) => l.left);
  const closed = all.data.filter((l) => !l.left);
  const lent = sumLoans(open, 'lent');
  const total = { UZS: lent.UZS + home.data.debt.UZS, USD: lent.USD + home.data.debt.USD };
  const loan = (l) => <Line key={l.id} name={l.person} note={l.due ? t.dueTo(t.date(l.due)) : t.noDue} red={l.due && l.due < me.today} sum={t.money(l.left, l.currency)} onClick={() => go('loan', { id: l.id })} />;
  const lentList = open.filter((l) => l.side === 'lent');
  const owed = open.filter((l) => l.side === 'borrowed');
  return (
    <>
      <section><div className="headsum"><h2>{t.lentTo}</h2><b className="blue"><Sums v={total} empty={t.noDebts} /></b></div>
        {rent.length > 0 && <small className="sub">{t.byRent}</small>}
        {rent.map((x) => <Line key={'r' + x.id} name={x.tenant_name} note={`${x.flat}${x.status === 'ended' ? `, ${t.left}` : ''}, ${x.overdue_days ? t.overdue(t.days(x.overdue_days)) : t.today}`} red={x.overdue_days > 0} sum={t.money(x.debt, x.currency)} onClick={() => go('flat', { id: x.flat_id })} />)}
        {lentList.length > 0 && <small className="sub">{t.byPeople}</small>}
        {lentList.map(loan)}
        <button type="button" className="soft wide" onClick={() => go('loan-new', { side: 'lent' })}>{t.lend}</button></section>
      <section><div className="headsum"><h2>{t.borrowedFrom}</h2><b className="red"><Sums v={sumLoans(open, 'borrowed')} empty={t.no} /></b></div>
        {owed.map(loan)}
        <button type="button" className="soft wide" onClick={() => go('loan-new', { side: 'borrowed' })}>{t.borrow}</button></section>
      {closed.length > 0 && <section><details><summary>{t.closedList}</summary>{closed.map((l) => <Line key={l.id} name={l.person} note={l.side === 'lent' ? t.lend : t.borrow} sum={t.money(l.amount, l.currency)} onClick={() => go('loan', { id: l.id })} />)}</details></section>}
    </>
  );
}

function Records() {
  const { t, go } = useApp();
  const { data, error, reload } = useLoad('/ledger');
  const pays = useLoad('/payments');
  const [undo, setUndo] = useState(null);
  if (!data) return <Wait {...{ error, reload }} />;
  const wait = (pays.data || []).filter((p) => p.status === 'claimed');
  return (
    <>
      {wait.length > 0 && <section className="tip"><h2>{t.confirmWait}</h2>{wait.map((p) => <Line key={p.id} name={p.tenant_name} note={`${t.date(p.paid_on)}, ${p.flat}`} sum={t.money(p.amount, p.currency)} onClick={() => go('claim', { id: p.id })} />)}</section>}
      {!data.length ? <div className="empty"><h2>{t.noRecords}</h2></div> : (
        <section>{data.map((r) => {
          const rent = r.type === 'rent';
          return <Line key={r.key} name={rent ? `${t.c_rent}, ${r.name}` : t['c_' + r.category]} note={[t.date(r.on), r.flat, rent ? r.source === 'deposit' && t.fromDeposit : r.note].filter(Boolean).join(', ')} sumRed={r.kind === 'out'} sum={`${r.kind === 'out' ? '−' : '+'} ${t.money(r.amount, r.currency)}`} onClick={() => (rent ? go('flat', { id: r.flat_id }) : setUndo(r))} />;
        })}</section>
      )}
      {undo && (
        <Sheet title={t['c_' + undo.category]} close={() => setUndo(null)}>
          <div><Row k={t.amount} v={t.money(undo.amount, undo.currency)} /><Row k={t.when} v={t.date(undo.on)} />{undo.flat && <Row k={t.flat} v={undo.flat} />}{undo.note && <Row k={t.note} v={undo.note} />}</div>
          <small>{t.cancelRecord}</small>
          <Act className="danger" run={async () => { await api(`/entries/${undo.id}`, { method: 'DELETE' }); setUndo(null); reload(); }}>{t.undo}</Act>
        </Sheet>
      )}
    </>
  );
}

const shift = (ym, n) => { const [y, m] = ym.split('-').map(Number); const k = y * 12 + m - 1 + n; return `${Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, '0')}`; };

function Bars({ months, cur, now }) {
  const { t } = useApp();
  const max = Math.max(...months.flatMap((m) => [m.in[cur], m.out[cur]]), 1);
  const small = (n) => (cur === 'UZS' ? (n / 1e6).toLocaleString('ru', { maximumFractionDigits: 1 }) : t.digits(n));
  return (
    <div className="bars" role="img" aria-label={months.map((m) => `${t.month(m.month)}: ${t.came} ${t.money(m.in[cur], cur)}, ${t.went} ${t.money(m.out[cur], cur)}`).join('; ')}>
      {months.map((m) => (
        <div key={m.month} className={m.month === now ? 'now' : ''}><div className="pairbar">
          {['in', 'out'].map((k) => <span key={k}><em>{m[k][cur] ? small(m[k][cur]) : ''}</em><i className={k} style={{ height: `${Math.round((m[k][cur] / max) * 110)}px` }} /></span>)}</div>
          <small>{SHORT[t.lang][Number(m.month.slice(5)) - 1]}</small></div>
      ))}
    </div>
  );
}

function Report() {
  const { t, me } = useApp();
  const current = me.today.slice(0, 7);
  const [month, setMonth] = useState(current);
  const { data: r, error, reload } = useLoad(`/report?month=${month}`);
  const bar = (
    <div className="monthbar"><button type="button" className="icon" aria-label={t.prevMonth} onClick={() => setMonth(shift(month, -1))}><Icon k="back" /></button><b>{t.month(month)}</b>
      <button type="button" className="icon" aria-label={t.nextMonth} disabled={month >= current} onClick={() => setMonth(shift(month, 1))}><Icon k="next" /></button></div>
  );
  if (!r || r.month !== month) return <>{bar}<Wait {...{ error, reload }} /></>;
  const any = (v) => v.UZS || v.USD;
  const signed = (v) => ['UZS', 'USD'].filter((c) => v[c]).map((c) => <span key={c} style={{ display: 'block' }}>{v[c] < 0 ? '− ' : ''}{t.money(Math.abs(v[c]), c)}</span>);
  const usd = r.months.some((m) => m.in.USD || m.out.USD);
  const uzs = r.months.some((m) => m.in.UZS || m.out.UZS);
  const list = (v) => Object.entries(v).sort(([, a], [, b]) => b.UZS - a.UZS || b.USD - a.USD).map(([k, sum]) => <Row key={k} k={t['c_' + k]} v={<Sums v={sum} />} />);
  const settled = { UZS: r.lent.UZS + r.rent_debt.UZS - r.borrowed.UZS, USD: r.lent.USD + r.rent_debt.USD - r.borrowed.USD };
  return (
    <>
      {bar}
      <div className="tenant netcard"><div>{t.net}</div><div className="big">{any(r.net) ? signed(r.net) : t.money(0, 'UZS')}</div>
        <dl><div><dt>{t.came}</dt><dd><Sums v={r.in} empty={t.no} /></dd></div><div><dt>{t.went}</dt><dd><Sums v={r.out} empty={t.no} /></dd></div></dl></div>
      {!any(r.in) && !any(r.out) && <p style={{ textAlign: 'center', color: 'var(--soft)' }}>{t.emptyMonth}</p>}
      {(uzs || usd) && <section>{uzs && <><h2>{t.byMonth}{t.lang === 'uz' ? ' (mln)' : ' (млн)'}</h2><Bars months={r.months} cur="UZS" now={month} /></>}{usd && <><h2 style={{ marginTop: uzs ? 18 : 0 }}>{t.byMonthUsd}</h2><Bars months={r.months} cur="USD" now={month} /></>}<div className="legend"><span><i className="in" />{t.came}</span><span><i className="out" />{t.went}</span></div></section>}
      {any(r.in) ? <section><h2>{t.whereFrom}</h2>{list(r.income)}</section> : null}
      {any(r.out) ? <section><h2>{t.whereTo}</h2>{list(r.spent)}</section> : null}
      {r.flats.length > 0 && <section><h2>{t.perFlat}</h2>{r.flats.map((f) => <div className="row" key={f.flat}><span>{f.flat}</span><b>{[['in', '+', 'blue'], ['out', '−', 'red']].flatMap(([k, sign, tone]) => ['UZS', 'USD'].filter((c) => f[k][c]).map((c) => <span key={k + c} className={tone} style={{ display: 'block', whiteSpace: 'nowrap' }}>{sign} {t.money(f[k][c], c)}</span>))}</b></div>)}</section>}
      <section><h2>{t.nowState}</h2>
        <Row k={t.expected} v={<Sums v={r.expected} empty={t.no} />} />
        <Row k={`${t.lentTo}: ${t.byRent.toLowerCase()}`} v={<Sums v={r.rent_debt} empty={t.no} />} />
        <Row k={`${t.lentTo}: ${t.byPeople.toLowerCase()}`} v={<Sums v={r.lent} empty={t.no} />} />
        <Row k={t.borrowedFrom} v={<Sums v={r.borrowed} empty={t.no} />} />
        {any(settled) ? <Row k={t.ifSettled} v={signed(settled)} /> : null}
        <Row k={t.deposits} v={<Sums v={r.deposits} empty={t.no} />} /><small>{t.depositNote}</small></section>
    </>
  );
}

export function EntryForm({ kind, flat }) {
  const { t, me, say, back } = useApp();
  const money = useMoney();
  const [f, set] = useState({ category: CATS[kind][0], on: me.today, note: '', flat_id: flat?.id ?? null });
  const [bad, setBad] = useState(false);
  const put = (k) => (v) => set((o) => ({ ...o, [k]: v }));
  const save = async () => {
    if (!money.amount || !f.on) { setBad(true); say(t.e_required, true); return; }
    await api('/entries', { method: 'POST', body: { ...f, kind, amount: money.amount, currency: money.currency } });
    if (!flat) lastTab = 'records';
    say(t.saved); back();
  };
  return (
    <>
      <Top title={kind === 'in' ? t.income : t.expense} sub={flat?.title} />
      <div className="pad">{money.field(t.amount, bad)}
        <div className="field"><label>{kind === 'in' ? t.fromWhat : t.forWhat}</label><div className="chips" role="group">{CATS[kind].map((c) => <button type="button" key={c} aria-pressed={f.category === c} onClick={() => put('category')(c)}>{t['c_' + c]}</button>)}</div></div>
        {!flat && <FlatPick value={f.flat_id} set={put('flat_id')} />}
        <Input label={t.when} type="date" max={me.today} error={bad && !f.on} value={f.on} set={put('on')} />
        <Input label={t.note} value={f.note} set={put('note')} maxLength={1000} /></div>
      <div className="foot"><Act run={save}>{t.record}</Act></div>
    </>
  );
}

export function LoanForm({ side }) {
  const { t, me, say, back } = useApp();
  const money = useMoney();
  const [f, set] = useState({ person: '', on: me.today, due: '', note: '' });
  const [bad, setBad] = useState(false);
  const put = (k) => (v) => set((o) => ({ ...o, [k]: v }));
  const save = async () => {
    if (!money.amount || !f.person.trim() || !f.on) { setBad(true); say(t.e_required, true); return; }
    await api('/loans', { method: 'POST', body: { ...f, side, due: f.due || null, amount: money.amount, currency: money.currency } });
    lastTab = 'debts'; say(t.saved); back();
  };
  return (
    <>
      <Top title={side === 'lent' ? t.lend : t.borrow} />
      <div className="pad"><Input label={t.person} error={bad && !f.person.trim()} value={f.person} set={put('person')} maxLength={200} />
        {money.field(t.amount, bad)}
        <div className="two"><Input label={t.givenOn} type="date" max={me.today} value={f.on} set={put('on')} /><Input label={t.dueBack} hint={t.dueHint} type="date" min={f.on} value={f.due} set={put('due')} /></div>
        <Input label={t.note} value={f.note} set={put('note')} maxLength={1000} /></div>
      <div className="foot"><Act run={save}>{t.record}</Act></div>
    </>
  );
}

export function LoanPage({ id }) {
  const { t, me, say, back } = useApp();
  const { data: x, error, reload } = useLoad(`/loans/${id}`);
  const [sheet, setSheet] = useState(null);
  if (!x) return <><Top title={t.debts} /><Wait {...{ error, reload }} /></>;
  const done = () => { setSheet(null); reload(); };
  const verb = x.side === 'lent' ? t.gotBack : t.gaveBack;
  return (
    <>
      <Top title={x.person} sub={x.side === 'lent' ? t.lentTo : t.borrowedFrom} />
      <div className="pad">
        <div className="tenant"><div>{x.left ? t.leftSum : t.closed}</div><div className="big">{t.money(x.left, x.currency)}</div>
          <dl><div><dt>{t.wasSum}</dt><dd>{t.money(x.amount, x.currency)}</dd></div><div><dt>{t.dueBack}</dt><dd className={x.left && x.due && x.due < me.today ? 'red' : ''}>{x.due ? t.date(x.due) : t.noDue}</dd></div><div><dt>{x.side === 'lent' ? t.lend : t.borrow}</dt><dd>{t.date(x.on)}</dd></div></dl></div>
        {x.note && <section><h2>{t.note}</h2><p>{x.note}</p></section>}
        {x.returns.length > 0 && <section><h2>{t.returnsList}</h2>{x.returns.map((r) => <div className="row" key={r.id}><span>{t.date(r.on)}</span><b>{t.money(r.amount, x.currency)}</b><button type="button" className="quiet small" onClick={() => setSheet({ undo: r })}>{t.undo}</button></div>)}</section>}
        <button type="button" className="quiet red" onClick={() => setSheet('del')}>{t.cancelLoan}</button>
      </div>
      {x.left > 0 && <div className="foot"><button type="button" className="main" onClick={() => setSheet('pay')}>{verb}</button></div>}
      {sheet === 'pay' && <ReturnSheet x={x} title={verb} close={() => setSheet(null)} done={() => { say(t.saved); done(); }} />}
      {sheet?.undo && <Ask text={`${t.date(sheet.undo.on)}: ${t.money(sheet.undo.amount, x.currency)}`} yes={t.undo} close={() => setSheet(null)} run={async () => { await api(`/loans/${x.id}/returns/${sheet.undo.id}`, { method: 'DELETE' }); done(); }} />}
      {sheet === 'del' && <Ask text={t.cancelLoanAsk} yes={t.cancelLoan} close={() => setSheet(null)} run={async () => { await api(`/loans/${x.id}`, { method: 'DELETE' }); back(); }} />}
    </>
  );
}

function ReturnSheet({ x, title, close, done }) {
  const { t, me } = useApp();
  const [amount, setAmount] = useState(x.left);
  const [on, setOn] = useState(me.today);
  return (
    <Sheet title={title} close={close}><p>{x.person}</p>
      <Money label={`${t.amount}, ${x.currency === 'USD' ? '$' : t.som}`} value={amount} set={setAmount} />
      <Input label={t.when} type="date" max={me.today} value={on} set={setOn} />
      <Act disabled={!amount || !on} run={async () => { await api(`/loans/${x.id}/returns`, { method: 'POST', body: { amount, on } }); done(); }}>{t.record}</Act></Sheet>
  );
}

export function ReminderForm({ item, flat }) {
  const { t, me, say, back } = useApp();
  const [f, set] = useState(item ? { text: item.text, date: item.date, time: item.time, repeat: item.repeat, flat_id: item.flat_id } : { text: '', date: addDays(me.today, 1), time: '10:00', repeat: 'none', flat_id: flat?.id ?? null });
  const [bad, setBad] = useState(false);
  const [ask, setAsk] = useState(false);
  const put = (k) => (v) => set((o) => ({ ...o, [k]: v }));
  const save = async () => {
    if (!f.text.trim() || !f.date || !f.time) { setBad(true); say(t.e_required, true); return; }
    await api(item ? `/reminders/${item.id}` : '/reminders', { method: item ? 'PUT' : 'POST', body: f });
    say(t.saved); back();
  };
  return (
    <>
      <Top title={item ? t.reminder : t.newReminder} sub={flat?.title || item?.flat} />
      <div className="pad"><Area label={t.what} hint={t.whatHint} error={bad && !f.text.trim()} value={f.text} set={put('text')} />
        <div className="chips" role="group" aria-label={t.dateLabel}>{[[1, t.tomorrow], [3, t.in3], [7, t.inWeek]].map(([n, label]) => <button type="button" key={n} aria-pressed={f.date === addDays(me.today, n)} onClick={() => put('date')(addDays(me.today, n))}>{label}</button>)}</div>
        <div className="two"><Input label={t.dateLabel} type="date" min={me.today} error={bad && !f.date} value={f.date} set={put('date')} /><Input label={t.time} type="time" error={bad && !f.time} value={f.time} set={put('time')} /></div>
        <div className="field"><label>{t.repeat}</label><Pick label={t.repeat} value={f.repeat} set={put('repeat')} options={['none', 'week', 'month', 'year'].map((k) => [k, t['r_' + k]])} /></div>
        {!flat && <FlatPick value={f.flat_id} set={put('flat_id')} />}
        {item && <button type="button" className="quiet red" onClick={() => setAsk(true)}>{t.delReminder}</button>}</div>
      <div className="foot">{item && item.repeat === 'none' && <Act run={async () => { await api(`/reminders/${item.id}/done`, { method: 'POST' }); say(t.saved); back(); }}>{t.doneBtn}</Act>}<Act className={item && item.repeat === 'none' ? 'line' : 'main'} run={save}>{t.save}</Act></div>
      {ask && <Ask text={item.text} yes={t.delete} close={() => setAsk(false)} run={async () => { await api(`/reminders/${item.id}`, { method: 'DELETE' }); back(); }} />}
    </>
  );
}
