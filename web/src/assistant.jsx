import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, api, useApp, useLoad } from './lib.js';
import { Icon } from './icons.jsx';
import { Top } from './owner.jsx';
import { Act, Wait } from './ui.jsx';

const MAX = 120; // секунд
// Секунда тишины: iPhone разрешает звук, только если он начат прямо в момент нажатия
const SILENT = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';
const TYPES = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus'];

/* Запись голоса: первое нажатие начинает, второе отправляет */
function useVoice(send) {
  const [sec, setSec] = useState(null);
  const rec = useRef(null);
  const timer = useRef();
  const stop = useCallback(() => { clearInterval(timer.current); if (rec.current?.state === 'recording') rec.current.stop(); }, []);
  const start = async () => {
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch { throw new ApiError('mic'); }
    const type = TYPES.find((k) => window.MediaRecorder?.isTypeSupported(k));
    if (!type) { stream.getTracks().forEach((x) => x.stop()); throw new ApiError('mic'); }
    const chunks = [];
    const r = new MediaRecorder(stream, { mimeType: type });
    rec.current = r;
    r.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    r.onstop = () => { stream.getTracks().forEach((x) => x.stop()); setSec(null); if (!r.dropped) send(new Blob(chunks, { type: type.split(';')[0] })); };
    r.start();
    setSec(0);
    let n = 0;
    timer.current = setInterval(() => { n += 1; setSec(n); if (n >= MAX) stop(); }, 1000);
  };
  useEffect(() => () => { if (rec.current) rec.current.dropped = true; stop(); }, [stop]);
  return { sec, start, stop };
}

export function Assistant() {
  const { t, say } = useApp();
  const { data, error, reload } = useLoad('/assistant');
  const [extra, setExtra] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(null);
  const [marks, setMarks] = useState({});
  const end = useRef();
  const player = useRef();
  const list = [...(data || []), ...extra];
  useEffect(() => { end.current?.scrollIntoView({ block: 'end' }); }, [list.length, busy]);
  useEffect(() => () => player.current?.pause(), []);

  const ask = async (question) => {
    const q = question.trim();
    if (!q) return;
    setText('');
    setExtra((x) => [...x, { id: `q${Date.now()}`, role: 'user', text: q, drafts: [] }]);
    setBusy(t.thinking);
    try {
      const a = await api('/assistant', { method: 'POST', body: { text: q } });
      if (a.drafts.length) setMarks((m) => Object.fromEntries([...Object.entries(m), ...list.flatMap((c) => c.drafts).filter((d) => (m[d.id] || d.status) === 'wait').map((d) => [d.id, 'replaced'])]));
      setExtra((x) => [...x, a]);
    } catch (e) { say(t.err(e.message), true); setText(q); }
    setBusy(null);
  };
  const voice = useVoice(async (blob) => {
    setBusy(t.hearing);
    const form = new FormData();
    form.append('audio', blob, 'voice');
    try { await ask((await api('/assistant/voice', { method: 'POST', form })).text); } catch (e) { say(t.err(e.message), true); setBusy(null); }
  });
  const decide = (d, answer) => async () => { const r = await api(`/assistant/drafts/${d.id}/${answer}`, { method: 'POST' }); setMarks((m) => ({ ...m, [d.id]: r.status })); };
  const speak = (id) => async () => {
    player.current?.pause();
    player.current = new Audio(SILENT);
    player.current.play().catch(() => {});
    const url = URL.createObjectURL(await api(`/assistant/${id}/speak`, { method: 'POST', blob: true }));
    player.current.src = url;
    player.current.onended = () => URL.revokeObjectURL(url);
    await player.current.play();
  };

  if (!data) return <><Top title={t.assistant} /><Wait {...{ error, reload }} /></>;
  const typing = text.trim().length > 0;
  return (
    <>
      <Top title={t.assistant} />
      <div className="talk" aria-live="polite">
        {!list.length && <><div className="say">{t.helperHello}</div><div className="chips">{[t.q1, t.q2, t.q3, t.q4].map((q) => <button type="button" key={q} disabled={!!busy} onClick={() => ask(q)}>{q}</button>)}</div></>}
        {list.map((c) => (
          <div key={c.id} style={{ display: 'contents' }}>
            <div className={c.role === 'user' ? 'say me' : 'say'}>{c.text}{c.role !== 'user' && !c.drafts.length && <div><Act className="quiet" run={speak(c.id)}><Icon k="sound" s={20} />{t.listen}</Act></div>}</div>
            {c.drafts.map((d) => {
              const status = marks[d.id] || d.status;
              return <div className="draft" key={d.id}>{d.text}{status === 'wait' ? <div className="two"><Act run={decide(d, 'yes')}>{t.right}</Act><Act className="soft" run={decide(d, 'no')}>{t.wrong}</Act></div> : <small>{t['d_' + status]}</small>}</div>;
            })}
          </div>
        ))}
        {busy && <div className="say">{busy}</div>}
        <div ref={end} />
      </div>
      <div className="asker">
        {voice.sec === null ? <textarea rows="1" aria-label={t.askHint} placeholder={t.askHint} value={text} maxLength={1500} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (!busy) ask(text); } }} />
          : <div className="live" role="status"><span>{t.recording}</span><b>{Math.floor(voice.sec / 60)}:{String(voice.sec % 60).padStart(2, '0')}</b></div>}
        {typing && voice.sec === null ? <button type="button" className="round" aria-label={t.sendMsgBtn} disabled={!!busy} onClick={() => ask(text)}><Icon k="send" s={28} /></button>
          : <button type="button" className={voice.sec === null ? 'round' : 'round rec'} aria-label={voice.sec === null ? t.recVoice : t.recStop} disabled={!!busy} onClick={() => (voice.sec === null ? voice.start().catch((e) => say(t.err(e.message), true)) : voice.stop())}><Icon k={voice.sec === null ? 'mic' : 'stop'} s={28} /></button>}
      </div>
    </>
  );
}
