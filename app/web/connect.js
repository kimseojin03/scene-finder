// 화면(app.js, studio.js)이 쓰는 데이터베이스와 AI를 이 컴퓨터의 서버에 연결한다
const api = async (path, method = 'GET', body) => { let r; try { r = await fetch('/api/' + path, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body && JSON.stringify(body) }) } catch { throw { local: 1, message: '서버가 꺼져 있어요. 시작 파일을 다시 실행해주세요.' } }
  const d = await r.json().catch(() => ({})); if (!r.ok) throw { local: 1, message: typeof d.detail === 'string' ? d.detail : '요청을 처리하지 못했어요.' }; return d };
const LOCAL = { subs: [], last: {}, state: null, key: true };
const snap = (id, d) => ({ id, exists: d != null, data: () => d });
async function refresh() { let s; try { s = await api('state') } catch { return } LOCAL.state = s; LOCAL.key = s.key;
  for (const x of LOCAL.subs) { const t = JSON.stringify(s[x.c]); if (x.last !== t) { x.last = t; x.f({ docs: s[x.c].map(d => snap(d.id, d)) }) } } window.onLocalState?.(s) }
const localDb = { collection: c => ({ onSnapshot: f => { LOCAL.subs.push({ c, f }); refresh() } }), doc: p => { const me = p.startsWith('data/'), [t, id] = me ? ['me', 'me'] : p.split('/'); const put = async d => { await api(`doc/${t}/${encodeURIComponent(id)}`, 'PUT', d); await refresh() };
  return { get: async () => { if (!LOCAL.state) await refresh(); return snap('me', LOCAL.state?.me) }, set: put, update: put, delete: async () => { if (t === 'movies') { await api('movies/' + id, 'DELETE'); await refresh() } } } } };
const turnsOf = i => typeof i === 'string' ? [{ role: 'user', content: i }] : i;
const gemini = async (i, o) => { const r = await api('ai', 'POST', { turns: turnsOf(i) }); if (o?.signal?.aborted) throw { code: 'cancelled' }; o?.onText?.({ text: r.text }); return r };
gemini.json = async i => { const r = await api('ai', 'POST', { turns: turnsOf(i), json: true }); try { return JSON.parse(r.text) } catch { throw { local: 1, message: 'AI 답을 읽지 못했어요. 다시 눌러주세요.' } } };
window.claude = { use: async n => ({ db: localDb, sample: gemini, user: { id: async () => 'me' } })[n] || null };
setInterval(refresh, 1200);
