// 관리 화면: 등록과 분석을 서버(Gemini)에서 처리한다
$('r-sub').closest('label').remove(); $('r-note').textContent = '영화는 이 컴퓨터에 저장돼요. 분석할 때만 Gemini로 보내고, 끝나면 보낸 파일을 지워요.';
$('r-file').required = false; $('r-file').accept += ',.mkv'; $('r-file').closest('label').firstChild.textContent = '영화 파일 (MP4, WebM, MKV)';
$('r-file').closest('label').insertAdjacentHTML('beforebegin', '<label>유튜브 링크 (파일이 없을 때)<input id="r-yt" type="url" placeholder="https://www.youtube.com/watch?v=..."></label>');
async function addYoutube(vid) { const p = await ytProbe(vid); return api('youtube', 'POST', { vid, duration: p.duration, title: $('r-title').value.trim(), year: +$('r-year').value || null, genre: $('r-genre').value.trim(), kind: $('r-lic').value, credit: $('r-credit').value.trim() }) }
$('reg').onsubmit = async e => { e.preventDefault(); const f = $('r-file').files[0], b = $('r-go'); yt = $('r-yt').value.trim(); if (!f && !yt) return toast('영화 파일이나 유튜브 링크를 넣어주세요.'); b.disabled = true;
  try { if (!f) { const vid = ytId(yt); if (!vid) throw { message: '유튜브 주소를 확인해주세요.' }; b.textContent = '영상 확인 중'; await addYoutube(vid) } else { const mkv = /\.mkv$/i.test(f.name), url = URL.createObjectURL(f), dur = mkv ? 0 : await new Promise((ok, no) => { const v = document.createElement('video'); v.preload = 'metadata'; v.onloadedmetadata = () => ok(v.duration); v.onerror = () => no({ message: '이 브라우저가 열 수 없는 영상이에요. H.264 MP4로 바꿔주세요.' }); v.src = url }); URL.revokeObjectURL(url);
    const q = new URLSearchParams({ title: $('r-title').value.trim(), duration: Number.isFinite(dur) ? dur : 0, ext: mkv ? 'mkv' : f.type === 'video/webm' ? 'webm' : 'mp4', genre: $('r-genre').value.trim(), kind: $('r-lic').value, credit: $('r-credit').value.trim() }); if (+$('r-year').value) q.set('year', +$('r-year').value);
    await new Promise((ok, no) => { const x = new XMLHttpRequest(); x.open('POST', '/api/movies?' + q); x.upload.onprogress = p => b.textContent = p.loaded < p.total ? `저장 중 ${Math.round(p.loaded / p.total * 100)}%` : mkv ? 'MP4로 바꾸는 중' : '저장 중'; x.onload = () => x.status < 300 ? ok() : no({ message: '영화를 저장하지 못했어요.' }); x.onerror = () => no({ message: '서버에 연결하지 못했어요.' }); x.send(f) }) }
    e.target.reset(); await refresh(); toast('데이터베이스에 등록했어요. 이제 AI 분석을 시작할 수 있어요.') } catch (x) { toast(x.message || '등록하지 못했어요.') } finally { b.disabled = false; b.textContent = '데이터베이스에 등록' } };
analyze = async id => { try { await api(`movies/${id}/analyze`, 'POST'); await refresh() } catch (e) { toast(e.message) } };
const was = {}; window.onLocalState = s => { for (const m of s.movies) { if (m.status === 'analyzing') run[m.id] = { text: m.stage, p: m.progress, ctl: { abort: () => api(`movies/${m.id}/stop`, 'POST') } }; else delete run[m.id];
    if (was[m.id] === 'analyzing' && m.status !== 'analyzing') toast(m.error || (m.status === 'done' ? `${m.title} 분석이 끝났어요.` : '분석을 중단했어요.')); was[m.id] = m.status }
  $('nodb').hidden = s.key; $('nodb').textContent = 'settings.txt에 Gemini API 키를 넣고 저장하면 AI 기능을 쓸 수 있어요.' };
const drawAll = window.drawStudio; window.drawStudio = () => { drawAll(); $('nodb').hidden = LOCAL.key; $('nodb').textContent = 'settings.txt에 Gemini API 키를 넣고 저장하면 AI 기능을 쓸 수 있어요.' };

// 유튜브로 등록한 영화에 파일을 연결하면 진짜 장면 사진이 생긴다
const attaching = {}; window.attachButton = (id, m) => !ytId(m.url) || !S.scenes.some(s => s.movieId === id) ? '' : attaching[id] ? `<span class="sm dim">${esc(attaching[id])}</span>` : `<label class="btn q" style="display:inline-grid;align-content:center;cursor:pointer">파일 연결해 장면 사진 만들기<input type="file" accept="video/mp4,video/webm,.mkv" data-attach="${esc(id)}" style="position:absolute;opacity:0;width:1px;min-height:0;height:1px;padding:0"></label>`;
$('jobs').addEventListener('change', async e => { const id = e.target.dataset.attach, f = e.target.files?.[0]; if (!id || !f) return; e.target.blur(); const say = t => { attaching[id] = t; drawJobs() }; say('파일 저장 중');
  try { const ext = f.name.split('.').pop().toLowerCase(); await new Promise((ok, no) => { const x = new XMLHttpRequest(); x.open('POST', `/api/movies/${id}/file?ext=${encodeURIComponent(ext)}`); x.upload.onload = () => say('장면 사진 만드는 중'); x.onload = () => { if (x.status < 300) return ok(); let d; try { d = JSON.parse(x.responseText).detail } catch {} no({ message: typeof d === 'string' ? d : '파일을 연결하지 못했어요.' }) }; x.onerror = () => no({ message: '서버에 연결하지 못했어요.' }); x.send(f) }); delete attaching[id]; await refresh(); toast('장면 사진을 만들었어요.') } catch (x) { toast(x.message) } finally { delete attaching[id]; drawJobs() } });

// 비슷한 말이 얼마나 채워졌는지 관리 화면에 보여준다
$('dbt').insertAdjacentHTML('beforebegin', '<div class="row" style="margin-top:10px"><p class="sm dim" id="simtext"></p><button class="btn q" id="simgo" hidden>비슷한 말 채우기</button></div>');
$('simgo').onclick = async () => { $('simgo').hidden = true; try { await api('similar', 'POST'); await refresh() } catch (e) { toast(e.message) } };
const before = window.onLocalState; window.onLocalState = s => { before(s); const m = s.similar; if (!m) return; $('simgo').hidden = m.busy || !m.missing || !s.key;
  $('simtext').textContent = m.busy ? `키워드에 비슷한 말을 붙이는 중이에요. ${m.missing}개 남았어요.` : m.error ? `비슷한 말을 붙이다가 멈췄어요. ${m.error}` : m.missing ? `비슷한 말이 없는 키워드가 ${m.missing}개 있어요.` : '모든 키워드에 비슷한 말이 붙어 있어요.' };

// 유튜브 링크는 파일을 연결한 뒤에도 데이터베이스에 남긴다
const attachOnly = window.attachButton; window.attachButton = (id, m) => attachOnly(id, m) + `<button class="btn q" data-link="${esc(id)}">${m.source ? '링크 수정' : '유튜브 링크 저장'}</button>`;
$('jobs').addEventListener('click', e => { const id = e.target.dataset.link; if (!id) return; sheet('유튜브 링크', `<form class="ask"><input id="srcq" type="url" aria-label="유튜브 링크" placeholder="https://www.youtube.com/watch?v=..." value="${esc(S.movies[id].source || '')}"><button class="btn">저장</button></form>`);
  $('shbody').querySelector('form').onsubmit = async x => { x.preventDefault(); const v = ytId($('srcq').value.trim()); if (!v) return toast('유튜브 주소를 확인해주세요.'); try { await S.db.doc('movies/' + id).update({ source: 'https://www.youtube.com/watch?v=' + v }); $('sheet').close(); toast('링크를 데이터베이스에 저장했어요.') } catch (err) { toast(err.message) } } });

// 재생이 안 될 때 진짜 이유를 확인해서 알려준다
window.playTrouble = async (s, v, e) => { const m = S.movies[s.movieId]; if (ytId(m.url)) return sheet('유튜브 영상을 재생하지 못했어요', `<p>${esc(e?.message || '인터넷 연결을 확인해주세요.')}</p><p class="dim sm" style="margin-top:10px">관리 화면에서 영화 파일을 연결하면 유튜브 없이 재생할 수 있어요.</p>`);
  const code = v?.error?.code || 0, detail = [code, v?.error?.message, e?.name].filter(Boolean).join(' '); let r; try { r = await fetch('/' + m.url, { headers: { Range: 'bytes=0-1' }, cache: 'no-store' }) } catch { return sheet('서버가 꺼져 있어요', '<p>검은 창이 닫혔는지 확인하고 start_windows.bat을 다시 실행해주세요.</p>') }
  if (r.status === 404) return sheet('영화 파일을 찾을 수 없어요', `<p>SceneFinder 폴더의 <b>${esc(m.url)}</b> 파일이 없어요. 폴더를 새로 풀었다면 예전 폴더의 films 폴더 안 파일들을 지금 폴더로 옮겨주세요.</p>`);
  sheet('브라우저가 이 영상을 열지 못했어요', `<p>영상 형식을 바꾸면 재생될 수 있어요. 15분짜리 영화는 몇 분 걸려요. 분석 결과는 그대로 남아요.</p><p class="dim sm" style="margin-top:8px">오류 정보: ${esc(detail || '없음')} / ${r.status} ${esc(r.headers.get('content-type') || '')}</p><button class="btn" id="fixgo" style="margin-top:14px">재생되게 바꾸기</button>`);
  $('fixgo').onclick = async () => { const b = $('fixgo'); b.disabled = true; b.textContent = '바꾸는 중이에요'; try { await api(`movies/${s.movieId}/repair`, 'POST'); await refresh(); $('sheet').close(); toast('바꿨어요. 쇼츠를 다시 열어주세요.') } catch (x) { toast(x.message); b.disabled = false; b.textContent = '다시 시도' } } };

// AI로 찾기: 장면을 훑지 않고 저장된 키워드 목록에서 뜻이 같은 것만 고른다
let searching = 0; $('aifind').onclick = async () => { const q = $('q').value.trim(); if (!q) { $('q').focus(); return toast('떠오르는 단어를 적어주세요.') } const run = ++searching, b = $('aifind'), direct = textHits(q);
  b.disabled = true; b.textContent = '찾는 중'; setHits(q, direct, '비슷한 뜻의 키워드를 찾고 있어요.');
  try { const { keywords } = await api('search', 'POST', { q }); if (run !== searching) return; const seen = new Set(direct.map(x => x.s.id)), more = [];
    for (const w of keywords) for (const s of shown()) if (!seen.has(s.id) && s.keywords.some(k => same(k.w, w))) { seen.add(s.id); more.push({ s, why: '키워드 ' + w }) }
    const all = [...direct, ...more]; setHits(q, all, all.length ? `${all.length}개 장면을 찾았어요.` : '뜻이 비슷한 키워드가 아직 없어요.') }
  catch (e) { $('rnote').textContent = e.message || '찾지 못했어요. 다시 눌러주세요.' } finally { b.disabled = false; b.textContent = 'AI로 찾기' } };
