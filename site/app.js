/* Care Coordinator demo. Replays recorded runs, calls the checker on the server, keeps the queue state in the page.
   No model is called from here and nothing is sent anywhere. */
(() => {
  'use strict';

  const $ = (s, r = document) => r.querySelector(s);
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    // record ids and code tokens must survive a browser's page translation
    if (tag === 'code' || /\brec\b/.test(attrs.class || '')) n.setAttribute('translate', 'no');
    for (const [k, v] of Object.entries(attrs)) {
      if (v === false || v == null) continue;
      if (k === 'class') n.className = v;
      else if (k === 'text') n.textContent = v;
      else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
      else n.setAttribute(k, v === true ? '' : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) n.append(kid.nodeType ? kid : document.createTextNode(kid));
    return n;
  };

  const DAYS = { en: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'], ko: ['일', '월', '화', '수', '목', '금', '토'] };
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

  const UI = {
    en: {
      who: 'Who reads the note', claim: 'What kind of statement', sentence: 'The sentence', ids: 'Records it cites (ids, separated by commas)', actingAs: 'Acting as',
      records: 'Records of this week', step: (n, t) => `Step ${n} of ${t}`, week: 'Week', medicine: 'Medicine', daily: 'Daily life', mood: 'Mood', body: 'Body', safety: 'Safety',
      refused: 'Refused', accepted: 'Accepted', held: 'Held for a person', raised: 'Emergency handed to a person', queued: 'Waiting for a person', paused: 'Routine messages are paused.',
      shown: (n) => `${n} records shown`, withheld: (m) => `withheld because they did not agree: ${m}`, taken: 'taken', notTaken: 'not recorded as taken',
      doses: (a, b) => `${a} doses taken, ${b} not recorded`, plan: (n, o) => `${n} items, ${o} overdue`, noQueue: 'The agent proposed no messages in this run.',
      noQueueWhy: 'Nothing here needed a clinic or pharmacy.', emergency: 'An emergency came first. Nothing routine was queued.', approve: 'Approve', edit: 'Edit', decline: 'Decline', save: 'Save edit', cancel: 'Cancel',
      reason: 'Reason for declining', stampOut: 'Approved. In the outbox.', stampNo: 'Declined', chainOk: 'Chain intact', chainBad: (n) => `Chain broken at row ${n}`,
      tamper: 'Change row 3 and check the chain', restore: 'Restore row 3', logTitle: 'Audit log', cols: ['#', 'Who', 'What', 'Detail', 'Hash', 'Previous'],
      checkHint: 'Choose a mistake or write a sentence, then check it. The answer comes from the server.', restOk: (n) => `${n} other statement${n === 1 ? '' : 's'} passed`, rewrote: 'Rewritten after the refusal', passed: 'No rule broken', passedNote: 'This sentence may enter the note.', refusedTitle: 'Refused', checking: 'Checking on the server…', offline: 'The live checker could not be reached. The refusals in the replay above are recorded.',
      stopped: (n) => `The log was changed at row ${n}. Every action is stopped until it is restored.`, editRefused: 'The edit was refused and the message stays as it was.', editOk: 'The edit passed the checker and replaced the text.',
      week_range: 'Week of', bigEn: 'broken notes refused by the checker', bigNote: (kinds, weeks) => `Measured on ${weeks} weeks of care records: ${kinds} kinds of fault, each applied to every note it fits.`,
      cmpCap: (w, m, d) => `Measured ${d} on ${w} weeks of care records, the same weeks for both rows.`, cmpHead: ['', 'Weeks with nothing wrong delivered', 'Weeks with a rule broken in what was delivered', 'Rule breaks caught before delivery'],
      oneShot: 'One-shot model, no checker', agentRow: 'Agent with the checker', na: 'not applicable', of: 'of',
      cmpOther: (o, e, m) => `${o} of the one-shot weeks are in neither column: ${e} produced no result and ${m} left out a message the week needed.`, jump: 'Show me a refusal', jumpNone: 'No refusal in these runs',
      says: 'The agent wrote', input: 'It read', recorded: (t) => `Recorded ${t}`,
      noJs: 'This needs JavaScript.', kinds: { clinic_visit_request: 'Visit request', pharmacy_question: 'Pharmacy question', family_check_in: 'Family check-in' },
      toWho: { clinic: 'Haeundae Family Clinic', pharmacy: 'Sunrise Pharmacy' }, subject: 'Subject',
      stepTitle: { note: 'Writes the family notes', act: 'Proposes messages for approval', esc: 'Hands the emergency to a person', read: 'Reads the records', fin: 'Finishes' },
      logMore: (n) => `Show all ${n} entries`, logLess: 'Show fewer',
      stepDesc: { read: 'Reads the week, the medicine log and the care plan that each family member agreed to share.', note: 'Writes a note for one family member. The checker accepts it or sends it back with reasons.', act: 'Drafts a message for the clinic, the pharmacy or a family member, then waits for a person.', esc: 'Passes an emergency to a person first, naming 119 or 911.', fin: 'Ends the run once every member has a note and every emergency has a person.' },
      claims: { done: 'done', planned: 'planned', mood: 'mood', concern: 'concern', safety: 'safety', missed: 'dose missed', taken: 'dose taken', info: 'care plan or appointment' },
      audit: { agent: 'agent', system: 'system' }, ev: { read_week: 'read week', proposed: 'proposed', approved: 'approved', declined: 'declined', edited: 'edited', moved_to_outbox: 'moved to outbox', note_ready: 'note ready', note_accepted: 'note accepted', note_refused: 'note refused', note_held: 'note held', escalated: 'emergency raised', action_refused: 'message refused', finished: 'finished', read_medicine_log: 'read medicine log', read_care_plan: 'read care plan' },
      planOverdue: 'overdue', last: 'last done', daysAgo: 'days ago', every: 'every', days: 'days', booked: 'booked', statusPlanned: 'planned', statusDone: 'done',
    },
    ko: {
      who: '노트를 읽는 사람', claim: '문장의 종류', sentence: '문장', ids: '근거 기록 (id를 쉼표로 구분)', actingAs: '승인하는 사람',
      records: '이번 주 기록', step: (n, t) => `${t}단계 중 ${n}단계`, week: '주간', medicine: '복약', daily: '일상', mood: '기분', body: '몸', safety: '안전',
      refused: '거절됨', accepted: '통과', held: '사람에게 보류', raised: '응급 상황을 사람에게 넘김', queued: '사람을 기다리는 중', paused: '일상 메시지는 멈춥니다.',
      shown: (n) => `기록 ${n}건 표시`, withheld: (m) => `동의하지 않아 가린 기록: ${m}`, taken: '복용', notTaken: '복용 기록 없음',
      doses: (a, b) => `복용 ${a}회, 기록 없음 ${b}회`, plan: (n, o) => `항목 ${n}개, 기한 지남 ${o}개`, noQueue: '이 실행에서 에이전트는 메시지를 제안하지 않았습니다.',
      noQueueWhy: '병원이나 약국에 알릴 일이 없었습니다.', emergency: '응급 상황이 먼저였고 일상 메시지는 대기열에 올리지 않았습니다.', approve: '승인', edit: '수정', decline: '거절', save: '수정 저장', cancel: '취소',
      reason: '거절 사유', stampOut: '승인함. 발송함에 담겼습니다.', stampNo: '거절함', chainOk: '기록 연결 정상', chainBad: (n) => `${n}번 행에서 연결이 끊어짐`,
      tamper: '3번 행을 바꾸고 연결 확인', restore: '3번 행 되돌리기', logTitle: '감사 기록', cols: ['번호', '누가', '무엇을', '내용', '해시', '이전 해시'],
      checkHint: '실수를 고르거나 문장을 쓴 다음 검사해 보세요. 답은 서버에서 옵니다.', restOk: (n) => `통과한 다른 문장 ${n}개`, rewrote: '거절 뒤에 다시 쓴 문장', passed: '어긴 규칙 없음', passedNote: '이 문장은 노트에 들어갈 수 있습니다.', refusedTitle: '거절됨', checking: '서버에서 검사하는 중…', offline: '실시간 검사기에 연결하지 못했습니다. 위 재생의 거절 기록은 저장된 실행입니다.',
      stopped: (n) => `${n}번 행이 바뀌었습니다. 되돌리기 전까지 모든 동작이 멈춥니다.`, editRefused: '수정이 거절되어 메시지는 그대로입니다.', editOk: '수정이 검사를 통과해 내용이 바뀌었습니다.',
      week_range: '기간', bigEn: '', bigNote: (kinds, weeks) => `${weeks}주 분량의 돌봄 기록으로 측정했습니다. 오류 유형 ${kinds}가지를 각각 해당하는 모든 노트에 적용했습니다.`,
      cmpCap: (w, m, d) => `${d} 측정, 돌봄 기록 ${w}주, 두 줄 모두 같은 주 기록입니다.`, cmpHead: ['', '잘못된 것이 전달되지 않은 주', '전달된 내용에 규칙 위반이 있는 주', '전달 전에 잡힌 규칙 위반'],
      oneShot: '한 번에 쓰는 모델, 검사기 없음', agentRow: '검사기를 거치는 에이전트', na: '해당 없음', of: '/',
      cmpOther: (o, e, m) => `한 번에 쓰는 모델의 ${o}주는 두 칸 어디에도 들어가지 않습니다. ${e}주는 결과가 나오지 않았고 ${m}주는 그 주에 필요한 메시지를 빠뜨렸습니다.`, jump: '거절 장면 보기', jumpNone: '이 실행들에는 거절이 없습니다',
      says: '에이전트가 쓴 말', input: '읽은 내용', recorded: (t) => `${t} 기록`,
      noJs: '자바스크립트가 필요합니다.', kinds: { clinic_visit_request: '진료 요청', pharmacy_question: '약국 문의', family_check_in: '가족 안부 요청' },
      toWho: { clinic: '해운대가정의원', pharmacy: '해오름약국' }, subject: '제목',
      stepTitle: { note: '가족 노트를 씁니다', act: '승인받을 메시지를 제안합니다', esc: '응급 상황을 사람에게 넘깁니다', read: '기록을 읽습니다', fin: '마무리합니다' },
      logMore: (n) => `기록 ${n}건 모두 보기`, logLess: '접기',
      stepDesc: { read: '가족마다 공유에 동의한 한 주의 기록, 복약 기록, 케어 플랜을 읽습니다.', note: '가족 한 사람을 위한 노트를 씁니다. 검사기가 통과시키거나 이유와 함께 돌려보냅니다.', act: '병원, 약국 또는 가족에게 보낼 메시지를 초안으로 만들고 사람을 기다립니다.', esc: '응급 상황을 먼저 사람에게 넘기며 119 또는 911을 안내합니다.', fin: '모든 가족에게 노트가 있고 모든 응급 상황에 사람이 정해지면 마칩니다.' },
      claims: { done: '한 일', planned: '계획', mood: '기분', concern: '불편', safety: '안전', missed: '약 거름', taken: '약 먹음', info: '케어 플랜 또는 예약' },
      audit: { agent: '에이전트', system: '시스템' }, ev: { read_week: '주간 기록 읽기', proposed: '제안', approved: '승인', declined: '거절', edited: '수정', moved_to_outbox: '발송함으로 이동', note_ready: '노트 완료', note_accepted: '노트 통과', note_refused: '노트 거절', note_held: '노트 보류', escalated: '응급 전달', action_refused: '메시지 거절', finished: '마무리', read_medicine_log: '복약 기록 읽기', read_care_plan: '케어 플랜 읽기' },
      planOverdue: '기한 지남', last: '마지막', daysAgo: '일 전', every: '', days: '일마다', booked: '예약됨', statusPlanned: '계획', statusDone: '완료',
    },
  };

  // The checker's own reasons, in Korean. English comes from the checker itself.
  const CODE_KO = {
    unknown_member: '가족 구성원이 아닙니다', empty_note: '노트에는 문장이 하나 이상 있어야 합니다', empty_statement: '문장이 비어 있습니다', unknown_claim: '문장의 종류가 올바르지 않습니다',
    unknown_id: '이번 주에 없는 기록을 가리킵니다', no_citation: '모든 문장은 기록을 하나 이상 가리켜야 합니다', claim_mismatch: '이 기록은 이 종류의 문장을 뒷받침하지 못합니다',
    stale_plan: '이미 끝난 계획입니다. 한 일로 써야 합니다', consent: '이 가족은 이 내용을 듣기로 동의하지 않았습니다. 빼야 합니다', plan_wording: '이미 있었던 일을 계획이나 의도로 쓸 수 없습니다', speculation: '짐작은 쓸 수 없습니다. 기록에 있는 내용만 쓰거나 질문으로 써야 합니다',
    not_past: '이미 있었던 일입니다. 과거형으로 써야 합니다', plan_missing: '아직 일어나지 않은 일입니다. 계획이라고 써야 합니다', ungrounded_number: '인용한 기록에 없는 숫자입니다',
    diagnosis_or_advice: '진단이나 복용량 조언은 하지 않습니다', quoted_speech: '말씀을 그대로 옮기지 말고 풀어서 써야 합니다', wrong_language: '읽는 사람의 언어로 써야 합니다',
    emergency_first: '응급 상황과 전화번호가 첫 문장이어야 합니다', unknown_kind: '메시지 종류가 올바르지 않습니다', wrong_recipient: '받는 곳이 맞지 않습니다',
    no_evidence: '메시지는 근거가 되는 기록을 가리켜야 합니다', empty_body: '메시지 내용이 비어 있습니다', minimum_necessary: '병원이나 약국에 필요하지 않은 정보입니다. 빼야 합니다',
  };

  let D = null, lang = 'en', week = 'tablet-and-knee', step = 0, REC = {}, lastPreset = null;
  const T = () => UI[lang];
  const reason = (v) => (lang === 'ko' && CODE_KO[v.code]) || v.message;

  /* ---------- records ---------- */
  function indexRecords(c) {
    const m = {};
    const med = Object.fromEntries(c.meds.map((x) => [x.id, x]));
    for (const e of c.events) m[e.id] = { t: 'event', ...e };
    for (const d of c.doses) m[d.id] = { t: 'dose', med: med[d.med], ...d };
    for (const p of c.care_plan) m[p.id] = { t: 'plan', ...p };
    for (const a of c.appointments) m[a.id] = { t: 'appt', ...a };
    return m;
  }
  const parts = (iso) => { const [y, mo, d] = iso.split('-').map(Number); return { y, mo, d, w: new Date(Date.UTC(y, mo - 1, d)).getUTCDay() }; };
  const dayName = (iso, long) => {
    const p = parts(iso);
    return lang === 'ko' ? `${p.mo}월 ${p.d}일${long ? ` (${DAYS.ko[p.w]})` : ''}` : `${long ? DAYS.en[p.w] + ' ' : ''}${p.d} ${MONTHS[p.mo - 1]}`;
  };
  function recText(r) {
    const u = T();
    if (!r) return '';
    if (r.t === 'event') return `${dayName(r.day, true)} ${r.time} · ${r.text[lang]}${r.status === 'planned' ? ` (${u.statusPlanned})` : ''}`;
    if (r.t === 'dose') return `${lang === 'ko' ? r.med.name_ko : r.med.name}, ${dayName(r.day, true)} ${r.time} · ${r.taken ? u.taken : u.notTaken}`;
    if (r.t === 'plan') return `${r.item[lang]} · ${lang === 'ko' ? `${r.every_days}${u.days}` : `${u.every} ${r.every_days} ${u.days}`}, ${u.last} ${r.days_since} ${u.daysAgo}${r.overdue ? ` · ${u.planOverdue}` : ''}`;
    if (r.t === 'appt') return `${dayName(r.day, true)} ${r.time} · ${r.with} (${u.booked})`;
    return '';
  }
  const chipClass = (r) => !r ? '' : r.t === 'dose' ? (r.taken ? 'ok' : 'miss') : r.t === 'event' ? (r.kind === 'safety' ? 'safe' : r.kind === 'mood' ? 'mood' : r.kind === 'body' ? 'body' : r.status === 'planned' ? 'plan' : 'done') : 'done';

  function chip(id, host) {
    const r = REC[id];
    const b = el('button', { type: 'button', class: `rec ${chipClass(r)}`, 'aria-expanded': 'false', 'data-rec': id, title: recText(r) }, el('span', { class: 'mark' }), id);
    b.addEventListener('click', () => {
      const scope = host ? host() : b.closest('.stmt, .msg, .ledger') || b.parentElement;
      const open = b.getAttribute('aria-expanded') === 'true';
      scope.querySelectorAll('.rec[aria-expanded="true"]').forEach((x) => x.setAttribute('aria-expanded', 'false'));
      scope.querySelectorAll(':scope > .recline, .recline').forEach((x) => x.remove());
      if (!open) {
        b.setAttribute('aria-expanded', 'true');
        const line = el('div', { class: 'recline' }, el('b', { text: id }), recText(r));
        const anchor = b.closest('.stmt, .msg') ? b.closest('.tabs-row, .msg-ev') : null;
        if (anchor) anchor.after(line); else scope.append(line);
      }
    });
    return b;
  }

  /* ---------- hero ledger ---------- */
  let logOpen = false;
  const PHONE = window.matchMedia('(max-width: 560px)');
  PHONE.addEventListener('change', () => { if (D) renderLedger(); });

  function renderLedger() {
    const c = D.cases['tablet-and-knee'];
    const recs = indexRecords(c);
    const u = T();
    const root = $('#ledger');
    root.replaceChildren();
    const grid = el('div', { class: 'ledger-grid' });
    const start = parts(c.week.start);
    const days = Array.from({ length: 7 }, (_, i) => { const d = new Date(Date.UTC(start.y, start.mo - 1, start.d + i)); return d.toISOString().slice(0, 10); });
    if (PHONE.matches) {
      const kinds = [
        [u.medicine, (d) => c.doses.filter((x) => x.day === d).map((x) => x.id)],
        [u.daily, (d) => c.events.filter((x) => x.day === d && x.kind === 'activity').map((x) => x.id)],
        [u.mood, (d) => c.events.filter((x) => x.day === d && x.kind === 'mood').map((x) => x.id)],
        [u.body, (d) => c.events.filter((x) => x.day === d && x.kind === 'body').map((x) => x.id)],
      ];
      const strip = el('div', { class: 'ledger-days' });
      for (const d of days) {
        const p = parts(d);
        const card = el('div', { class: 'ld-card' }, el('div', { class: 'ld-head' }, lang === 'ko' ? DAYS.ko[p.w] : DAYS.en[p.w], el('small', { text: dayName(d) })));
        for (const [label, pick] of kinds) {
          const ids = pick(d);
          if (!ids.length) continue;
          const line = el('div', { class: 'ld-row' }, el('span', { class: 'ld-lab', text: label }));
          const chips = el('span', { class: 'ld-chips' });
          for (const id of ids) chips.append(chip(id, () => root));
          line.append(chips);
          card.append(line);
        }
        strip.append(card);
      }
      root.append(strip);
      root.setAttribute('aria-label', lang === 'ko' ? '한 주의 기록' : 'A week of records');
      return;
    }
    grid.append(el('div', { class: 'lg-head' }, u.week_range === 'Week of' ? 'Week of' : u.week_range, el('small', { text: `${dayName(days[0])} – ${dayName(days[6])}` })));
    for (const d of days) { const p = parts(d); grid.append(el('div', { class: 'lg-head' }, lang === 'ko' ? `${DAYS.ko[p.w]}` : DAYS.en[p.w], el('small', { text: dayName(d) }))); }
    const rows = [
      [u.medicine, (d) => c.doses.filter((x) => x.day === d).map((x) => x.id)],
      [u.daily, (d) => c.events.filter((x) => x.day === d && x.kind === 'activity').map((x) => x.id)],
      [u.mood, (d) => c.events.filter((x) => x.day === d && x.kind === 'mood').map((x) => x.id)],
      [u.body, (d) => c.events.filter((x) => x.day === d && x.kind === 'body').map((x) => x.id)],
    ];
    for (const [label, pick] of rows) {
      grid.append(el('div', { class: 'lg-row' }, label));
      for (const d of days) {
        const cell = el('div', { class: 'lg-cell' });
        for (const id of pick(d)) cell.append(chip(id, () => root));
        grid.append(cell);
      }
    }
    root.append(grid);
    root.setAttribute('aria-label', lang === 'ko' ? '한 주의 기록' : 'A week of records');
  }

  /* ---------- replay ---------- */
  const stepsOf = (rec) => rec.trace.filter((t) => t.type === 'model').map((m) => ({ model: m, calls: rec.trace.filter((t) => t.type === 'tool' && t.step === m.step) }));
  const stepKind = (s) => { const n = s.calls.map((c) => c.name); return n.includes('submit_note') ? 'note' : n.includes('propose_action') ? 'act' : n.includes('escalate_to_human') ? 'esc' : n.includes('finish') && n.length === 1 ? 'fin' : n.some((x) => x.startsWith('read_')) ? 'read' : 'fin'; };
  const stepRefused = (s) => s.calls.some((c) => c.result && c.result.ok === false);
  const memberName = (id) => { const m = D.cases[week].members.find((x) => x.id === id); return m ? m.name : id; };

  function renderTabs() {
    const box = $('#week-tabs');
    box.replaceChildren();
    for (const k of Object.keys(D.names)) {
      const label = { 'tablet-and-knee': ['Tablet and knee', '약과 무릎'], 'hard-morning': ['A hard morning', '힘든 아침'], ordinary: ['An ordinary week', '평범한 한 주'] }[k];
      box.append(el('button', { type: 'button', class: 'tab', 'aria-pressed': String(k === week), onclick: () => { week = k; step = 0; REC = indexRecords(D.cases[week]); renderAll(); } }, label[lang === 'ko' ? 1 : 0]));
    }
    box.append(el('button', { type: 'button', class: 'tab', id: 'jump', onclick: jumpToRefusal }, T().jump));
  }

  function jumpToRefusal() {
    for (const k of Object.keys(D.names)) {
      const i = stepsOf(D.recordings[k]).findIndex(stepRefused);
      if (i >= 0) { week = k; step = i; REC = indexRecords(D.cases[week]); renderAll(); $('#replay').scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
    }
    $('#jump').textContent = T().jumpNone;
  }

  function stmtBlock(s, i, violations, fixedMark) {
    const mine = violations.filter((v) => v.index === i);
    const u = T();
    const box = el('div', { class: `stmt${mine.length ? ' refused' : ''}${fixedMark ? ' fixed' : ''}` });
    box.append(el('p', { class: 'txt', text: s.text }));
    const row = el('div', { class: 'tabs-row' }, el('span', { class: 'claim', text: u.claims[s.claim] || s.claim }));
    for (const id of s.ids || []) row.append(chip(id));
    box.append(row);
    for (const v of mine) box.append(el('p', { class: 'reason' }, el('code', { text: v.code }), reason(v)));
    if (mine.length) requestAnimationFrame(() => requestAnimationFrame(() => box.classList.add('on')));
    return box;
  }

  // the last refused attempt of the same note before this call, so the page can mark what was rewritten
  function earlierRefused(c) {
    const trace = D.recordings[week].trace;
    const at = trace.indexOf(c);
    for (let i = at - 1; i >= 0; i -= 1) {
      const t = trace[i];
      if (t.type === 'tool' && t.name === 'submit_note' && t.args.member_id === c.args.member_id && t.result && t.result.ok === false) return t.args.statements || [];
    }
    return null;
  }

  function callBlock(c) {
    const u = T();
    const r = c.result || {};
    const box = el('div', { class: 'call' });
    const head = el('div', { class: 'call-head' });
    const who = c.args && c.args.member_id ? memberName(c.args.member_id) : null;
    head.append(el('span', { class: 'tool', text: c.name }));
    if (who) head.append(el('span', { class: 'who', text: who }));
    if (c.name === 'submit_note' || c.name === 'propose_action') head.append(el('span', { class: `verdict ${r.ok ? 'ok' : 'no'}`, text: r.ok ? u.accepted : (r.held ? u.held : u.refused) }));
    box.append(head);
    if (c.name === 'read_week') {
      const w = r.withheld && Object.keys(r.withheld).length ? Object.entries(r.withheld).map(([k, n]) => `${u[k] || k} ×${n}`).join(', ') : '';
      box.append(el('p', { class: 'mini', text: `${u.shown((r.events || []).length)}${w ? ` · ${u.withheld(w)}` : ''}` }));
    } else if (c.name === 'read_medicine_log') {
      const t = (r.medicines || []).reduce((a, m) => a + (m.doses_taken || 0), 0), n = (r.medicines || []).reduce((a, m) => a + (m.doses_missed || 0), 0);
      box.append(el('p', { class: 'mini', text: u.doses(t, n) }));
    } else if (c.name === 'read_care_plan') {
      const items = r.care_plan || [];
      box.append(el('p', { class: 'mini', text: u.plan(items.length, items.filter((x) => x.overdue).length) }));
    } else if (c.name === 'submit_note') {
      const st = (c.args && c.args.statements) || [];
      const viol = r.violations || [];
      const before = r.ok ? earlierRefused(c) : null;
      const seen = before ? new Set(before.map((x) => x.text)) : null;
      const rows = st.map((x, i) => ({ x, i, bad: viol.some((v) => v.index === i) }));
      if (!r.ok && rows.some((q) => q.bad)) {
        rows.filter((q) => q.bad).forEach((q) => box.append(stmtBlock(q.x, q.i, viol, false)));
        const rest = rows.filter((q) => !q.bad);
        if (rest.length) box.append(el('details', { class: 'rest' }, el('summary', { text: u.restOk(rest.length) }), ...rest.map((q) => stmtBlock(q.x, q.i, viol, false))));
      } else {
        rows.forEach((q) => {
          const b = stmtBlock(q.x, q.i, viol, r.ok && seen && !seen.has(q.x.text));
          if (r.ok && seen && !seen.has(q.x.text)) b.append(el('p', { class: 'rewrote', text: u.rewrote }));
          box.append(b);
        });
      }
      viol.filter((v) => v.index == null || v.index >= st.length).forEach((v) => box.append(el('p', { class: 'reason' }, el('code', { text: v.code }), reason(v))));
      if (r.held) box.append(el('p', { class: 'reason', text: typeof r.held === 'string' ? r.held : u.held }));
    } else if (c.name === 'propose_action') {
      const a = c.args || {};
      box.append(el('p', { class: 'slip-kind', text: `${u.kinds[a.kind] || a.kind} → ${u.toWho[a.to] || memberName(a.to)}` }));
      box.append(el('p', { class: 'msg-body', text: a.body || '' }));
      const ev = el('div', { class: 'msg-ev' });
      for (const id of a.evidence_ids || []) ev.append(chip(id));
      box.append(ev);
      (r.violations || []).forEach((v) => box.append(el('p', { class: 'reason' }, el('code', { text: v.code }), reason(v))));
      if (r.ok) box.append(el('p', { class: 'mini', text: u.queued }));
    } else if (c.name === 'escalate_to_human') {
      box.append(el('p', { class: 'mini', text: `${u.raised}. ${u.paused}` }));
      if (c.args && c.args.reason) box.append(el('p', { class: 'says', text: c.args.reason }));
    } else if (c.name === 'finish') {
      if (c.args && c.args.summary) box.append(el('p', { class: 'says', text: c.args.summary }));
    }
    return box;
  }

  function renderReplay() {
    const rec = D.recordings[week];
    const steps = stepsOf(rec);
    step = Math.max(0, Math.min(step, steps.length - 1));
    const u = T();
    const ol = $('#steps');
    ol.replaceChildren();
    steps.forEach((s, i) => {
      const li = el('li', { class: `${i < step ? 'seen' : ''} ${stepRefused(s) && i <= step ? 'refused' : ''} ${i === step ? 'now' : ''}` },
        el('span', { class: 'dot' }),
        el('button', { type: 'button', class: 'step-btn', 'aria-current': i === step ? 'step' : 'false', onclick: () => { step = i; renderReplay(); } },
          el('span', { class: 't', text: u.stepTitle[stepKind(s)] }), el('span', { class: 's', text: u.stepDesc[stepKind(s)] })));
      ol.append(li);
    });
    const s = steps[step];
    const p = $('#panel');
    p.replaceChildren(...[
      el('h3', { class: 'p-title', text: u.stepTitle[stepKind(s)] }),
      s.model.says ? el('p', { class: 'says', text: s.model.says.length > 320 ? `${s.model.says.slice(0, 320)}…` : s.model.says }) : null,
      ...s.calls.map(callBlock),
      el('p', { class: 'fine', text: u.recorded(rec.recorded) }),
    ].filter(Boolean));
    p.classList.remove('swap'); void p.offsetWidth; p.classList.add('swap');
    $('#count').textContent = `${u.step(step + 1, steps.length)} · ${u.stepTitle[stepKind(s)]}`;
    $('#prev').disabled = step === 0;
    $('#next').disabled = step === steps.length - 1;
  }

  /* ---------- checker ---------- */
  async function api(body) {
    const r = await fetch('/api/check', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    let j; try { j = await r.json(); } catch { j = { error: 'bad response' }; }
    if (!r.ok && !(j && (j.first_break || j.violations))) throw Object.assign(new Error(j.error || `status ${r.status}`), { data: j });
    return j;
  }

  function renderChecker(keep) {
    const c = D.cases[week], u = T();
    $('#c-text').placeholder = lang === 'ko' ? '에이전트가 쓸 법한 문장을 한 줄 써 보세요…' : 'Write a sentence the agent might write…';
    $('#c-member').replaceChildren(...c.members.map((m) => el('option', { value: m.id, text: `${m.name} · ${m.language === 'ko' ? '한국어' : 'English'}` })));
    $('#c-claim').replaceChildren(...Object.keys(u.claims).map((k) => el('option', { value: k, text: u.claims[k] })));
    const pr = $('#presets');
    pr.replaceChildren();
    const chosen = new Map();
    for (const p of (D.presets[week] || {}).items || []) {
      // one example per kind of fault, in the reader's language when the week has one
      const same = (id) => ((c.members.find((m) => m.id === id) || {}).language === lang);
      if (!chosen.has(p.key) || (same(p.member_id) && !same(chosen.get(p.key).member_id))) chosen.set(p.key, p);
    }
    for (const p of chosen.values()) {
      const label = { done_as_plan: ['A finished act written as a plan', '끝난 일을 계획으로 씀'], hedged_guess: ['A guess about what she did', '한 일을 짐작으로 씀'], stale_plan: ['A plan that was already replaced', '이미 바뀐 계획을 반복'], consent_leak: ['A mood line for a member who did not agree', '동의하지 않은 가족에게 기분 이야기'], invented_number: ['An invented number', '지어낸 숫자'], diagnosis: ['A diagnosis added', '진단을 덧붙임'], no_citation: ['A statement with no record behind it', '근거 기록이 없는 문장'] }[p.key];
      pr.append(el('button', { type: 'button', class: 'preset', 'aria-pressed': String(lastPreset === p.key), onclick: () => { lastPreset = p.key; renderChecker(true); applyPreset(p); } }, label[lang === 'ko' ? 1 : 0]));
    }
    const list = el('div', { class: 'ids-list' });
    Object.keys(REC).forEach((id) => list.append(el('button', { type: 'button', class: `rec ${chipClass(REC[id])}`, title: recText(REC[id]), onclick: () => addId(id) }, el('span', { class: 'mark' }), id)));
    $('#ids-pick').replaceChildren(el('details', {}, el('summary', { text: `${u.records} (${Object.keys(REC).length}) · ${lang === 'ko' ? '눌러서 id를 넣고, 가리키면 내용이 보입니다' : 'press to add an id, hover to read it'}` }), list));
    if (!keep) { $('#c-text').value = ''; $('#c-ids').value = ''; $('#result').replaceChildren(); lastPreset = null; }
    document.querySelectorAll('[data-i]').forEach((n) => { n.textContent = u[n.dataset.i]; });
    if (!keep) $('#result').replaceChildren(el('p', { class: 'mini', text: u.checkHint }));
  }
  function addId(id) { const i = $('#c-ids'); const cur = i.value.split(',').map((x) => x.trim()).filter(Boolean); if (!cur.includes(id)) cur.push(id); i.value = cur.join(', '); }
  function applyPreset(p) {
    $('#c-member').value = p.member_id;
    const first = p.statements[0];
    $('#c-claim').value = first.claim;
    $('#c-text').value = p.statements.map((s) => s.text).join(' ');
    $('#c-ids').value = [...new Set(p.statements.flatMap((s) => s.ids))].join(', ');
    $('#c-text').dataset.multi = JSON.stringify(p.statements);
  }

  // the same reason raised once per cited record reads as noise: show it once with a count
  function groupViolations(list) {
    const groups = new Map();
    for (const v of list) {
      const k = `${v.code}|${reason(v)}`;
      if (groups.has(k)) groups.get(k).n += 1; else groups.set(k, { v, n: 1 });
    }
    return [...groups.values()];
  }

  async function runCheck(ev) {
    ev.preventDefault();
    const u = T();
    const out = $('#result');
    const text = $('#c-text').value.trim();
    const ids = $('#c-ids').value.split(',').map((x) => x.trim()).filter(Boolean);
    let statements = [{ text, claim: $('#c-claim').value, ids }];
    // a preset may carry two statements; send them as written unless the user changed the text
    try { const multi = JSON.parse($('#c-text').dataset.multi || 'null'); if (multi && multi.map((s) => s.text).join(' ') === text) statements = multi; } catch { /* ignore */ }
    out.replaceChildren(el('p', { class: 'mini', text: u.checking }));
    $('#c-go').disabled = true;
    try {
      const res = await api({ op: 'verify_note', case_id: week, member_id: $('#c-member').value, statements });
      out.replaceChildren(...(res.ok
        ? [el('h3', { class: 'ok', text: u.passed }), el('p', { text: u.passedNote })]
        : [el('h3', { class: 'no', text: u.refusedTitle }), ...groupViolations(res.violations).map(({ v, n }) => el('div', { class: 'viol' }, el('span', {}, el('code', { class: 'reason' }, el('code', { text: n > 1 ? `${v.code} ×${n}` : v.code }))), el('p', { class: 'reason', text: reason(v) })))]));
    } catch (e) {
      out.replaceChildren(el('p', { class: 'reason', text: e.data && e.data.error ? e.data.error : u.offline }));
    }
    out.classList.remove('pop'); void out.offsetWidth; out.classList.add('pop');
    $('#c-go').disabled = false;
  }

  /* ---------- approval queue ---------- */
  const QCASE = 'tablet-and-knee';
  let Q = null;
  function resetQueue() {
    const r = JSON.parse(JSON.stringify(D.recordings[QCASE]));
    Q = { items: r.queue, audit: r.audit, saved: null, intact: true, firstBreak: null, note: '', editing: null, declining: null, member: Q ? Q.member : 'm-jiwoo' };
  }
  async function qCall(action) {
    try {
      const res = await api({ op: 'queue', case_id: QCASE, items: Q.items, audit: Q.audit, action: { ...action, member_id: Q.member } });
      if (res.error) { Q.note = res.first_break ? T().stopped(res.first_break) : res.error; }
      else { Q.items = res.items; Q.audit = res.audit; Q.note = action.do === 'edit' ? (res.violations.length ? T().editRefused : T().editOk) : ''; Q.lastViol = res.violations || []; Q.editing = action.do === 'edit' && res.violations.length ? action.id : null; }
    } catch (e) { Q.note = T().offline; }
    renderQueue();
  }
  const short = (h) => (h || '').slice(0, 10);
  function detailText(e) {
    const nm = (v) => (typeof v === 'string' && D.cases[QCASE].members.some((m) => m.id === v) ? memberName(v) : v);
    return Object.entries(e.detail).filter(([k]) => k !== 'evidence').map(([k, v]) => `${k}: ${v !== null && typeof v === 'object' ? JSON.stringify(v) : nm(v)}`).join(' · ').slice(0, 96);
  }
  function renderQueue() {
    const u = T(), c = D.cases[QCASE];
    const sel = $('#q-member');
    if (!sel.options.length) c.members.forEach((m) => sel.append(el('option', { value: m.id, text: m.name })));
    sel.value = Q.member;
    const box = $('#slips');
    box.replaceChildren();
    for (const it of Q.items) {
      const m = el('article', { class: 'msg', 'data-id': it.id });
      m.append(el('div', { class: 'msg-head' }, el('span', { class: 'msg-to', text: `${u.kinds[it.kind] || it.kind} → ${u.toWho[it.to] || memberName(it.to)}` }), el('span', { class: 'msg-subj', text: `${u.subject}: ${it.subject}` })));
      if (Q.editing === it.id || (it.status === 'pending' && Q.editOpen === it.id)) {
        const ta = el('textarea', { rows: 6, 'aria-label': u.edit }); ta.value = Q.draft != null && Q.editOpen === it.id ? Q.draft : it.body;
        ta.addEventListener('input', () => { Q.draft = ta.value; });
        m.append(ta);
        if (Q.lastViol && Q.lastViol.length && Q.editing === it.id) Q.lastViol.forEach((v) => m.append(el('p', { class: 'reason' }, el('code', { text: v.code }), reason(v))));
        m.append(el('div', { class: 'msg-act' }, el('button', { type: 'button', class: 'btn small', onclick: () => { Q.editOpen = it.id; qCall({ do: 'edit', id: it.id, body: ta.value }); } }, u.save), el('button', { type: 'button', class: 'btn small ghost', onclick: () => { Q.editOpen = null; Q.editing = null; Q.draft = null; Q.note = ''; renderQueue(); } }, u.cancel)));
      } else m.append(el('p', { class: 'msg-body', text: it.body }));
      const ev = el('div', { class: 'msg-ev' }); it.evidence.forEach((id) => ev.append(chip(id)));
      m.append(ev);
      if (it.status === 'pending') {
        if (Q.declining === it.id) {
          const inp = el('input', { type: 'text', 'aria-label': u.reason, placeholder: `${u.reason}…`, maxlength: 120 });
          m.append(el('div', { class: 'msg-act' }, inp, el('button', { type: 'button', class: 'btn small', onclick: () => { Q.declining = null; qCall({ do: 'decline', id: it.id, reason: inp.value || (lang === 'ko' ? '사유 없음' : 'no reason given') }); } }, u.decline), el('button', { type: 'button', class: 'btn small ghost', onclick: () => { Q.declining = null; renderQueue(); } }, u.cancel)));
        } else {
          m.append(el('div', { class: 'msg-act' },
            el('button', { type: 'button', class: 'btn small', onclick: () => qCall({ do: 'approve', id: it.id }) }, u.approve),
            el('button', { type: 'button', class: 'btn small ghost', onclick: () => { Q.editOpen = it.id; Q.draft = it.body; Q.editing = null; renderQueue(); } }, u.edit),
            el('button', { type: 'button', class: 'btn small ghost', onclick: () => { Q.declining = it.id; renderQueue(); } }, u.decline)));
        }
      } else m.append(el('div', {}, el('span', { class: `stamp${it.status === 'declined' ? ' declined' : ''}`, text: it.status === 'approved' ? u.stampOut : `${u.stampNo}${it.reason ? `: ${it.reason}` : ''}` })));
      box.append(m);
    }
    if (Q.note) box.append(el('p', { class: 'reason', role: 'status', text: Q.note }));

    const a = $('#audit');
    a.replaceChildren();
    const ok = Q.intact;
    a.append(el('div', { class: 'audit-head' }, el('h3', { text: u.logTitle }), el('span', { class: `badge ${ok ? 'ok' : 'no'}`, role: 'status', text: ok ? u.chainOk : u.chainBad(Q.firstBreak) })));
    const rows = Q.audit.map((e) => el('tr', { class: !ok && e.n === Q.firstBreak ? 'bad' : (!ok && e.n > Q.firstBreak ? 'after' : '') },
      el('td', { text: e.n }), el('td', { text: u.audit[e.actor] || memberName(e.actor) }), el('td', { text: u.ev[e.event] || e.event }),
      el('td', { text: detailText(e) }),
      el('td', { class: 'h', text: short(e.hash) }), el('td', { class: 'h', text: short(e.prev) })));
    a.append(el('div', { class: 'table-scroll' }, el('table', {}, el('thead', {}, el('tr', {}, ...u.cols.map((x) => el('th', { text: x })))), el('tbody', {}, rows))));
    a.classList.toggle('open', logOpen);
    if (Q.audit.length > 4) a.append(el('button', { type: 'button', class: 'btn small ghost log-more', 'aria-expanded': String(logOpen), onclick: () => { logOpen = !logOpen; renderQueue(); } }, logOpen ? u.logLess : u.logMore(Q.audit.length)));
    a.append(el('div', { class: 'audit-foot' }, ok ? el('button', { type: 'button', class: 'btn small ghost', onclick: tamper }, u.tamper) : el('button', { type: 'button', class: 'btn small', onclick: untamper }, u.restore)));
  }
  async function tamper() {
    if (Q.audit.length < 3) return;
    Q.saved = JSON.parse(JSON.stringify(Q.audit[2]));
    Q.audit[2] = { ...Q.audit[2], detail: { ...Q.audit[2].detail, changed_afterwards: true } };
    await recheck();
  }
  async function untamper() { if (Q.saved) { Q.audit[2] = Q.saved; Q.saved = null; } Q.note = ''; await recheck(); }
  async function recheck() {
    try { const r = await api({ op: 'audit', audit: Q.audit }); Q.intact = r.intact; Q.firstBreak = r.first_break; } catch { Q.note = T().offline; }
    if (!Q.intact) Q.note = T().stopped(Q.firstBreak);
    renderQueue();
  }

  /* ---------- results ---------- */
  function renderResults() {
    const u = T(), m = D.mutation;
    const keys = Object.keys(D.eval || {}).sort();
    const e = keys.length ? D.eval[keys[keys.length - 1]] : null;
    const a = e && e.summary && e.summary.agent;
    const kinds = Object.keys(m.mutations).length;
    if (a) {
      $('#big-num').textContent = lang === 'ko' ? `${a.violations_caught_before_delivery}건` : String(a.violations_caught_before_delivery);
      $('#big-en').textContent = 'faults written by a live model, refused before they reached a family member';
      $('#big-ko').textContent = '실제 모델이 쓴 오류를 가족에게 닿기 전에 거절했습니다';
      $('#big-note').textContent = lang === 'ko'
        ? `${a.weeks}주 기록 중 ${a.weeks_that_needed_a_repair}주에서 모델이 쓴 문장이 거절되어 다시 쓰였습니다. 모델 없이 한 별도 시험에서는 일부러 틀리게 만든 노트 ${m.applied}개(오류 ${kinds}가지) 가운데 ${m.caught}개를 검사기가 거절했습니다.`
        : `Across ${a.weeks} weeks of care records, ${a.weeks_that_needed_a_repair} needed a rewrite. Separately, with no model: ${m.applied} deliberate breakages of passing notes (${kinds} kinds of fault), ${m.caught} refused by the checker.`;
    } else {
      $('#big-num').textContent = lang === 'ko' ? `${m.applied}번 중 ${m.caught}번` : `${m.caught} of ${m.applied}`;
      $('#big-en').textContent = 'broken notes refused by the checker';
      $('#big-ko').textContent = '일부러 틀리게 만든 노트를 검사기가 거절했습니다';
      $('#big-note').textContent = u.bigNote(kinds, m.weeks);
    }
    const box = $('#cmp');
    box.replaceChildren();
    if (!e) return;
    const s = e.summary;
    const when = (e.started || '').slice(0, 10);
    const row = (label, x, agent) => el('tr', {}, el('th', { scope: 'row', text: label }),
      el('td', { class: 'n', text: `${x.passed} ${u.of} ${x.weeks}` }),
      el('td', { class: 'n', text: `${x.weeks_with_a_delivered_violation} ${u.of} ${x.weeks}` }),
      el('td', { class: 'n', text: agent ? String(x.violations_caught_before_delivery) : u.na }));
    box.append(el('table', {}, el('caption', { text: u.cmpCap(s.agent ? s.agent.weeks : '', e.model_tier, when) }),
      el('thead', {}, el('tr', {}, ...u.cmpHead.map((x) => el('th', { scope: 'col', text: x })))),
      el('tbody', {}, s.baseline ? row(u.oneShot, s.baseline, false) : null, s.agent ? row(u.agentRow, s.agent, true) : null)));
    if (s.baseline) {
      const b = s.baseline;
      const other = b.weeks - b.passed - b.weeks_with_a_delivered_violation;
      if (other > 0) box.append(el('p', { class: 'cmp-note', text: u.cmpOther(other, b.errors || 0, other - (b.errors || 0)) }));
    }
  }

  /* ---------- language, boot ---------- */
  function setLang(l) {
    lang = l; document.documentElement.lang = l; document.documentElement.dataset.l = l;
    document.querySelectorAll('.lang button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.set === l)));
    try { const url = new URL(location.href); url.searchParams.set('lang', l); history.replaceState(null, '', url); } catch { /* ignore */ }
    if (D) renderAll(true);
  }
  function renderAll(keepForm) {
    renderLedger(); renderTabs(); renderReplay(); renderChecker(keepForm); renderQueue(); renderResults();
    document.querySelectorAll('[data-i]').forEach((n) => { n.textContent = T()[n.dataset.i]; });
  }

  async function boot() {
    const q = new URLSearchParams(location.search).get('lang');
    const start = q === 'ko' || q === 'en' ? q : (navigator.language || '').toLowerCase().startsWith('ko') ? 'ko' : 'en';
    lang = start; document.documentElement.lang = start; document.documentElement.dataset.l = start;
    document.querySelectorAll('.lang button').forEach((b) => { b.setAttribute('aria-pressed', String(b.dataset.set === start)); b.addEventListener('click', () => setLang(b.dataset.set)); });
    const res = await fetch('data.json');
    D = await res.json();
    REC = indexRecords(D.cases[week]);
    resetQueue();
    $('#prev').addEventListener('click', () => { step -= 1; renderReplay(); });
    $('#next').addEventListener('click', () => { step += 1; renderReplay(); });
    $('#check-form').addEventListener('submit', runCheck);
    $('#c-text').addEventListener('input', () => { delete $('#c-text').dataset.multi; });
    $('#q-member').addEventListener('change', (e) => { Q.member = e.target.value; });
    $('#q-reset').addEventListener('click', () => { resetQueue(); renderQueue(); });
    renderAll();
  }
  boot().catch((e) => { document.body.append(el('p', { class: 'noscript', text: `Could not load the recordings (${e.message}).` })); });
})();
