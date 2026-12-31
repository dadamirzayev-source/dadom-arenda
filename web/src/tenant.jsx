import { useState } from 'react';
import { KINDS, api, phoneView, tg, useApp, useLoad } from './lib.js';
import { Lang } from './owner.jsx';
import { Act, Area, CopyRow, Meters, Money, Pick, Row, Sheet, Wait } from './ui.jsx';

export function Tenant() {
  const { t, me } = useApp();
  const { data, error, reload } = useLoad('/tenant');
  if (!data) return <Wait {...{ error, reload }} />;
  if (!data.leases.length) {
    const url = `https://t.me/${me.bot}?start=1`;
    return <div className="pad"><Lang /><div className="empty"><h1>{t.noFlat}</h1><p>{t.noFlatText}</p><button type="button" className="main" onClick={() => (tg?.openTelegramLink ? tg.openTelegramLink(url) : window.open(url))}>{t.toBot}</button></div></div>;
  }
  return data.leases.map((x, i) => <Rent key={x.id} x={x} first={i === 0} phone={data.owner_phone} reload={reload} />);
}

function Rent({ x, first, phone, reload }) {
  const { t, me, setMe, say } = useApp();
  const [sheet, setSheet] = useState(null);
  const bills = KINDS.filter((k) => x.accounts[k]);
  const date = x.debt ? x.overdue_since : x.next_due;
  return (
    <>
      <header className="tenant">
        {first && <Lang />}
        <div>
          <div>{x.debt ? t.tNow : date ? t.tNext : t.tNone}</div>
          {date && <h1 className={x.overdue_days ? 'big red' : 'big'}>{t.date(date)}</h1>}
          {date && <div style={{ fontSize: 20, fontWeight: 600 }}>{t.money(x.to_pay, x.currency)}, {x.overdue_days ? t.overdue(t.days(x.overdue_days)) : t.rel(date)}</div>}
        </div>
        {x.claim ? <div className="tip">{t.claimSent(t.money(x.claim.amount, x.currency))}</div> : x.to_pay > 0 && <button type="button" className="main dark" style={{ minHeight: 58 }} onClick={() => setSheet('pay')}>{t.iPaid}</button>}
      </header>
      <div className="pad">
        <section><h2>{t.yourDeal}</h2>
          <Row k={t.flat} v={x.flat} />{x.address && <Row k={t.address} v={x.address} />}
          <Row k={t.startRent} v={t.date(x.start)} /><Row k={t.validTo} v={x.end ? t.date(x.end) : t.openEnded} />
          <Row k={t.monthPrice} v={t.money(x.price, x.currency)} />{x.debt > 0 && x.next_due && <Row k={t.tNext} v={t.date(x.next_due)} />}
          <Row k={t.yourDeposit} v={x.deposit ? t.money(x.deposit, x.currency) : t.no} /></section>
        <section><h2>{t.bills}</h2>{bills.length ? bills.map((k) => <CopyRow key={k} k={t[k]} v={x.accounts[k]} />) : <p style={{ color: 'var(--soft)' }}>{t.noBills}</p>}</section>
        {x.meters.length > 0 && <section><h2>{t.meters}</h2><small>{t.metersIn}</small><Meters list={x.meters} /></section>}
        {first && <section><h2>{t.remind}</h2><Pick label={t.remind} value={me.remind_days} options={[1, 3, 5].map((n) => [n, t.before(t.days(n))])} set={(remind_days) => api('/me', { method: 'PATCH', body: { remind_days } }).then(setMe, (e) => say(t.err(e.message), true))} /><small>{t.remindToo}</small></section>}
        {x.payments.length > 0 && <section><h2>{t.payments}</h2>{x.payments.map((p) => <div className="row" key={p.id}><span>{t.date(p.paid_on)}<small className={p.status === 'confirmed' ? '' : 'red'}>{p.status === 'confirmed' ? t.got : t.rejected}</small></span><b>{t.money(p.amount, x.currency)}</b></div>)}</section>}
      </div>
      <div className="foot"><b>{t.owner}</b>
        <div className={phone ? 'two' : ''}><button type="button" className="main" style={{ width: '100%' }} onClick={() => setSheet('msg')}>{t.write}</button>{phone && <a className="line" href={`tel:+${phone}`}>{t.call}</a>}</div>
        {phone && <small style={{ textAlign: 'center' }}>{phoneView(phone)}</small>}
        <button type="button" className="soft" onClick={() => setSheet('broken')}>{t.broken}</button></div>
      {sheet === 'pay' && <PaySheet x={x} close={() => setSheet(null)} done={() => { setSheet(null); reload(); }} />}
      {(sheet === 'msg' || sheet === 'broken') && <MsgSheet id={x.id} broken={sheet === 'broken'} close={() => setSheet(null)} />}
    </>
  );
}

function PaySheet({ x, close, done }) {
  const { t } = useApp();
  const [amount, setAmount] = useState(x.to_pay);
  return <Sheet title={t.iPaid} close={close}><Money label={`${t.iPaidHow}, ${x.currency === 'USD' ? '$' : t.som}`} value={amount} set={setAmount} /><Act disabled={!amount} run={async () => { await api(`/tenant/${x.id}/claim`, { method: 'POST', body: { amount } }); done(); }}>{t.tell}</Act></Sheet>;
}

function MsgSheet({ id, broken, close }) {
  const { t, say } = useApp();
  const [text, setText] = useState('');
  return <Sheet title={broken ? t.broken : t.write} close={close}><Area label={t.yourText} value={text} set={setText} /><Act disabled={!text.trim()} run={async () => { await api(`/tenant/${id}/message`, { method: 'POST', body: { text, broken } }); close(); say(t.msgSent); }}>{t.sendMsg}</Act></Sheet>;
}
