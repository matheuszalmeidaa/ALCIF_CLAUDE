/* ============================================================
   Alcif — UI: renderização das telas e interações
   ============================================================ */
const UI = (() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const el = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstChild; };

  /* -------- Chrome (topbar / level / chips) -------- */
  function refreshChrome() {
    const s = Store.get();
    $('#topHello').textContent = `Olá, ${s.user.name || 'você'}!`;
    $('#topDate').textContent = Dt.prettyDate();
    $('#levelBadge').textContent = s.user.level;
    $('#levelFill').style.width = Game.progressPct() + '%';
    $('#levelXp').textContent = `${s.user.xp} / ${Game.xpForLevel(s.user.level)} XP`;
    $('#chipStreak').querySelector('span').textContent = s.settings.dailyStreak;
    $('#chipCoin').querySelector('span').textContent = s.user.coins;
    $('#topMascot').innerHTML = Mascot.svg('happy');
    document.documentElement.setAttribute('data-theme', s.settings.theme);
    $('#themeToggle').textContent = s.settings.theme === 'dark' ? '☀️' : '🌙';
  }

  /* -------- Toast -------- */
  function toast(msg, kind = '') {
    const t = el(`<div class="toast ${kind ? 'toast--' + kind : ''}">${msg}</div>`);
    $('#toasts').appendChild(t);
    setTimeout(() => { t.style.transition = 'opacity .3s'; t.style.opacity = '0'; setTimeout(() => t.remove(), 300); }, 2200);
  }

  /* -------- Confetti + level up -------- */
  function confetti() {
    const colors = ['#7c3aed', '#ec4899', '#f59e0b', '#22c55e', '#3b82f6', '#fbbf24'];
    const box = el('<div class="confetti"></div>');
    for (let i = 0; i < 80; i++) {
      const c = document.createElement('i');
      c.style.left = Math.random() * 100 + 'vw';
      c.style.background = colors[i % colors.length];
      c.style.animationDuration = 1.6 + Math.random() * 1.4 + 's';
      c.style.animationDelay = Math.random() * .4 + 's';
      c.style.transform = `rotate(${Math.random() * 360}deg)`;
      box.appendChild(c);
    }
    document.body.appendChild(box);
    setTimeout(() => box.remove(), 3200);
  }
  function levelUp(level) {
    confetti();
    openSheet(`
      <div style="text-align:center">
        <div style="width:120px;height:120px;margin:0 auto 6px">${Mascot.svg('celebrate')}</div>
        <h3 style="margin:0">Subiu de nível! 🎉</h3>
        <p class="muted" style="margin:6px 0 16px">Você chegou ao <b>nível ${level}</b> e ganhou <b>🪙 20 moedas</b>. Bora manter o ritmo!</p>
        <button class="btn btn--primary btn--block" data-close>Show!</button>
      </div>`);
  }
  function achievementPopup(a) {
    toast(`🏆 Conquista: ${a.name}`, 'xp');
    confetti();
  }

  /* -------- Sheet / Modal -------- */
  function openSheet(innerHTML) {
    closeSheet();
    const back = el(`<div class="modal-back"><div class="modal"><div class="modal__grab"></div>${innerHTML}</div></div>`);
    back.addEventListener('click', (e) => { if (e.target === back || e.target.hasAttribute('data-close')) closeSheet(); });
    $('#modalRoot').appendChild(back);
    return back;
  }
  function closeSheet() { $('#modalRoot').innerHTML = ''; }

  /* -------- Emoji pickers -------- */
  const HABIT_EMOJI = ['🍬', '🚭', '🍔', '🍺', '📱', '😴', '🏃', '📚', '🧘', '💧', '🥗', '☕'];

  /* ============================================================
     ROTEAMENTO DE TELAS
     ============================================================ */
  const routes = { home, habits, water, finance, board };
  function render(route) {
    const v = $('#view');
    v.innerHTML = '';
    (routes[route] || home)(v);
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('is-active', t.dataset.route === route));
  }

  /* ---------- HOME / DASHBOARD ---------- */
  function home(v) {
    const s = Store.get();
    const spent = Finance.monthSpent();
    const budget = s.finance.monthlyBudget;
    const water = Water.today();
    const bestHabit = s.habits.map(h => ({ h, d: Habits.daysSince(h) })).sort((a, b) => b.d - a.d)[0];

    // Mensagem/humor do mascote baseado no dia
    let mood = 'wave', bubble = `Bom te ver, ${s.user.name || 'você'}! Vamos fazer hoje valer a pena?`;
    if (Water.pct() >= 100) { mood = 'cheer'; bubble = 'Meta de água batida! Você tá voando hoje 💧🎉'; }
    else if (budget && spent > budget) { mood = 'sad'; bubble = 'Passou do orçamento do mês. Bora segurar as pontas 👀'; }
    else if (bestHabit && bestHabit.d >= 3) { mood = 'celebrate'; bubble = `${bestHabit.d} dias firme em "${bestHabit.h.name}"! Orgulho de você 🔥`; }
    else if (Water.pct() < 40) { bubble = 'Já bebeu água hoje? Dá um gás na hidratação 💧'; }

    v.appendChild(el(`
      <div class="card hero row" style="align-items:flex-start">
        <div class="hero__deco"></div>
        <div class="hero__mascot">${Mascot.svg(mood)}</div>
        <div style="flex:1"><div class="hero__bubble">${bubble}</div></div>
      </div>`));

    // Tiles resumo
    const tiles = el(`<div class="tiles"></div>`);
    tiles.appendChild(el(`
      <div class="tile" data-go="water">
        <div class="tile__label">💧 Água hoje</div>
        <div class="tile__value">${water}<span style="font-size:13px"> ml</span></div>
        <div class="tile__sub">${Water.pct()}% da meta</div>
      </div>`));
    tiles.appendChild(el(`
      <div class="tile" data-go="finance">
        <div class="tile__label">💰 Gastos do mês</div>
        <div class="tile__value" style="font-size:19px">${BRL(spent)}</div>
        <div class="tile__sub">${budget ? 'de ' + BRL(budget) : 'sem orçamento'}</div>
      </div>`));
    tiles.appendChild(el(`
      <div class="tile" data-go="habits">
        <div class="tile__label">🔥 Melhor hábito</div>
        <div class="tile__value">${bestHabit ? bestHabit.d : 0}<span style="font-size:13px"> dias</span></div>
        <div class="tile__sub">${bestHabit ? bestHabit.h.name : 'crie um hábito'}</div>
      </div>`));
    const doneCards = s.board.columns.find(c => c.id === 'done')?.cards.length || 0;
    const openCards = s.board.columns.filter(c => c.id !== 'done').reduce((a, c) => a + c.cards.length, 0);
    tiles.appendChild(el(`
      <div class="tile" data-go="board">
        <div class="tile__label">📋 Tarefas</div>
        <div class="tile__value">${openCards}<span style="font-size:13px"> abertas</span></div>
        <div class="tile__sub">${doneCards} concluídas</div>
      </div>`));
    v.appendChild(tiles);

    // Orçamento
    if (budget) {
      const pct = Math.min(100, Math.round((spent / budget) * 100));
      const cls = spent > budget ? 'over' : spent > budget * 0.8 ? 'warn' : '';
      v.appendChild(el(`
        <div class="card">
          <div class="row"><b>Orçamento do mês</b><span class="muted">${pct}%</span></div>
          <div class="pbar" style="margin-top:10px"><div class="pbar__fill ${cls}" style="width:${pct}%"></div></div>
          <div class="row" style="margin-top:8px"><span class="muted">${BRL(spent)}</span><span class="muted">${BRL(budget)}</span></div>
        </div>`));
    }

    // Metas
    if (s.goals.length) {
      v.appendChild(el(`<div class="section-title">🎯 Suas metas</div>`));
      s.goals.slice(0, 3).forEach(g => v.appendChild(goalCard(g)));
    }

    // Conquistas
    v.appendChild(el(`<div class="section-title">🏆 Conquistas</div>`));
    const grid = el(`<div class="ach-grid"></div>`);
    Achievements.all().forEach(a => {
      grid.appendChild(el(`
        <div class="ach ${s.achievements[a.id] ? 'unlocked' : ''}">
          <div class="ach__ico">${a.ico}</div><div class="ach__name">${a.name}</div>
        </div>`));
    });
    v.appendChild(grid);

    v.querySelectorAll('[data-go]').forEach(t => t.addEventListener('click', () => go(t.dataset.go)));

    // FAB para nova meta
    fab('🎯', () => goalForm());
  }

  function goalCard(g) {
    const pct = g.target > 0 ? Math.min(100, Math.round((g.current / g.target) * 100)) : 0;
    const c = el(`
      <div class="card card--tight">
        <div class="goal-head">
          <div class="goal-title">${g.done ? '✅ ' : '🎯 '}${g.title}</div>
          <div class="goal-num">${g.current}/${g.target} ${g.unit || ''}</div>
        </div>
        <div class="pbar"><div class="pbar__fill" style="width:${pct}%"></div></div>
        <div class="row" style="margin-top:10px">
          <button class="btn btn--sm btn--ghost" data-act="edit">Editar</button>
          <button class="btn btn--sm ${g.done ? '' : 'btn--green'}" data-act="add">${g.done ? 'Concluída' : '+1'}</button>
        </div>
      </div>`);
    c.querySelector('[data-act="add"]').addEventListener('click', () => {
      if (g.done) return;
      g.current = Math.min(g.target, g.current + 1);
      if (g.current >= g.target && !g.done) { g.done = true; Game.addXp(40, 'Meta batida!'); confetti(); }
      else Game.addXp(5, 'Progresso na meta');
      Store.save(); refresh();
    });
    c.querySelector('[data-act="edit"]').addEventListener('click', () => goalForm(g));
    return c;
  }

  function goalForm(g) {
    const editing = !!g;
    openSheet(`
      <h3>${editing ? 'Editar meta' : 'Nova meta 🎯'}</h3>
      <label class="field field-lite"><span>Título</span><input id="gTitle" value="${g?.title || ''}" placeholder="Ex.: Ler 12 livros" /></label>
      <div class="grid2">
        <label class="field field-lite"><span>Alvo</span><input id="gTarget" type="number" min="1" value="${g?.target || 10}" /></label>
        <label class="field field-lite"><span>Unidade</span><input id="gUnit" value="${g?.unit || ''}" placeholder="livros, kg..." /></label>
      </div>
      <label class="field field-lite"><span>Progresso atual</span><input id="gCurrent" type="number" min="0" value="${g?.current || 0}" /></label>
      <div class="row" style="gap:10px;margin-top:6px">
        ${editing ? '<button class="btn btn--ghost" data-act="del" style="color:var(--red)">Excluir</button>' : ''}
        <button class="btn btn--primary" style="flex:1" data-act="save">Salvar</button>
      </div>`);
    const root = $('#modalRoot');
    root.querySelector('[data-act="save"]').addEventListener('click', () => {
      const title = $('#gTitle').value.trim(); if (!title) return toast('Dê um nome à meta');
      const target = Math.max(1, +$('#gTarget').value || 1);
      const current = Math.max(0, +$('#gCurrent').value || 0);
      const unit = $('#gUnit').value.trim();
      if (editing) { Object.assign(g, { title, target, current, unit, done: current >= target }); }
      else { Store.get().goals.push({ id: uid(), title, target, current, unit, done: current >= target }); Game.addXp(10, 'Nova meta criada'); }
      Store.save(); closeSheet(); refresh();
    });
    root.querySelector('[data-act="del"]')?.addEventListener('click', () => {
      Store.get().goals = Store.get().goals.filter(x => x.id !== g.id); Store.save(); closeSheet(); refresh();
    });
  }

  /* ---------- HÁBITOS ---------- */
  function habits(v) {
    const s = Store.get();
    v.appendChild(el(`
      <div class="card hero row">
        <div class="hero__mascot" style="width:70px;height:70px">${Mascot.svg(s.habits.some(h => Habits.daysSince(h) >= 7) ? 'celebrate' : 'happy')}</div>
        <div style="flex:1"><div class="hero__bubble">Cada dia limpo conta. Marque ✅ quando mandar bem e ❌ quando furar — sem culpa, é aprendizado!</div></div>
      </div>`));

    if (!s.habits.length) {
      v.appendChild(el(`
        <div class="empty">
          <div class="empty__ico">🌱</div>
          <p>Nenhum hábito ainda.<br>Que tal começar com <b>"0 dias sem furar a dieta do açúcar"</b>?</p>
        </div>`));
    }

    s.habits.forEach(h => {
      const days = Habits.daysSince(h);
      const best = Math.max(Habits.best(h), 0);
      const t = Dt.today();
      const state = h.log[t];
      const card = el(`
        <div class="card">
          <div class="habit">
            <div class="habit__emoji">${h.emoji}</div>
            <div style="flex:1">
              <div class="habit__name">${h.name}</div>
              <div class="habit__streak"><span class="flame">🔥 ${days} dias</span> sem furar · recorde ${best}</div>
            </div>
            <div class="habit__actions">
              <button class="hbtn ${state === 'ok' ? 'done' : ''}" data-mark="ok" title="Mandei bem">✅</button>
              <button class="hbtn ${state === 'fail' ? 'fail' : ''}" data-mark="fail" title="Furei">❌</button>
            </div>
          </div>
          <div class="dots"></div>
        </div>`);
      const dots = card.querySelector('.dots');
      Dt.weekBack(7).forEach(d => {
        const st = h.log[d];
        dots.appendChild(el(`<div class="dot ${st === 'ok' ? 'ok' : st === 'fail' ? 'bad' : ''}" title="${d}"></div>`));
      });
      card.querySelector('[data-mark="ok"]').addEventListener('click', () => markHabit(h, 'ok'));
      card.querySelector('[data-mark="fail"]').addEventListener('click', () => markHabit(h, 'fail'));
      card.querySelector('.habit__emoji').addEventListener('click', () => habitForm(h));
      v.appendChild(card);
    });

    fab('➕', () => habitForm());
  }

  function markHabit(h, val) {
    const t = Dt.today();
    if (h.log[t] === val) { delete h.log[t]; Store.save(); return refresh(); }
    h.log[t] = val;
    if (val === 'ok') { Game.addXp(10, 'Hábito em dia'); Game.pingDaily(); }
    else { toast('Sem crise — amanhã a gente recomeça 💜'); }
    Store.save(); refresh();
  }

  function habitForm(h) {
    const editing = !!h;
    const picks = HABIT_EMOJI.map(e => `<div class="pick ${(h?.emoji || '🍬') === e ? 'sel' : ''}" data-emoji="${e}">${e}</div>`).join('');
    openSheet(`
      <h3>${editing ? 'Editar hábito' : 'Novo hábito 🔥'}</h3>
      <label class="field field-lite"><span>O que você quer controlar?</span><input id="hName" value="${h?.name || ''}" placeholder="Ex.: Sem açúcar" /></label>
      <div class="field field-lite"><span>Ícone</span><div class="chips-pick" id="hEmoji">${picks}</div></div>
      <div class="row" style="gap:10px;margin-top:14px">
        ${editing ? '<button class="btn btn--ghost" data-act="del" style="color:var(--red)">Excluir</button>' : ''}
        <button class="btn btn--primary" style="flex:1" data-act="save">Salvar</button>
      </div>`);
    let emoji = h?.emoji || '🍬';
    const root = $('#modalRoot');
    root.querySelectorAll('[data-emoji]').forEach(p => p.addEventListener('click', () => {
      emoji = p.dataset.emoji; root.querySelectorAll('.pick').forEach(x => x.classList.remove('sel')); p.classList.add('sel');
    }));
    root.querySelector('[data-act="save"]').addEventListener('click', () => {
      const name = $('#hName').value.trim(); if (!name) return toast('Dê um nome ao hábito');
      if (editing) Object.assign(h, { name, emoji });
      else { Store.get().habits.push({ id: uid(), name, emoji, log: {}, createdAt: Date.now() }); Game.addXp(10, 'Novo hábito'); }
      Store.save(); closeSheet(); refresh();
    });
    root.querySelector('[data-act="del"]')?.addEventListener('click', () => {
      Store.get().habits = Store.get().habits.filter(x => x.id !== h.id); Store.save(); closeSheet(); refresh();
    });
  }

  /* ---------- ÁGUA ---------- */
  function water(v) {
    const s = Store.get();
    const cur = Water.today();
    const pct = Water.pct();
    const cups = Math.round(s.water.goalMl / s.water.cupMl);
    const filled = Math.round(cur / s.water.cupMl);

    // ring SVG
    const R = 54, C = 2 * Math.PI * R, off = C - (pct / 100) * C;
    v.appendChild(el(`
      <div class="card water-hero">
        <div class="ring-wrap" style="width:150px;height:150px;margin:0 auto">
          <svg width="150" height="150">
            <circle cx="75" cy="75" r="${R}" fill="none" stroke="var(--ring-track)" stroke-width="14"/>
            <circle cx="75" cy="75" r="${R}" fill="none" stroke="#3b82f6" stroke-width="14" stroke-linecap="round"
              stroke-dasharray="${C}" stroke-dashoffset="${off}" transform="rotate(-90 75 75)" style="transition:stroke-dashoffset .5s"/>
          </svg>
          <div class="ring-center"><b>${cur}</b><small>de ${s.water.goalMl} ml</small></div>
        </div>
        <div class="cups">${Array.from({ length: cups }).map((_, i) => `<div class="cup ${i < filled ? 'full' : ''}"><div class="cup__ico">${i < filled ? '💧' : ''}</div></div>`).join('')}</div>
        <div class="row" style="justify-content:center;gap:10px;margin-top:16px">
          <button class="btn btn--ghost" data-w="-">−1 copo</button>
          <button class="btn btn--primary" data-w="+">+1 copo 💧</button>
        </div>
      </div>`));

    // Lembretes
    const rem = s.water.reminder;
    v.appendChild(el(`
      <div class="card">
        <div class="row"><b>⏰ Lembretes de água</b>
          <label class="switch"><input type="checkbox" id="remOn" ${rem.enabled ? 'checked' : ''}/><span class="knob"></span></label>
        </div>
        <p class="muted" style="font-size:13px;margin:8px 0 12px">Te aviso a cada intervalo dentro do horário. ${window.Notification ? '' : '(notificações não suportadas neste navegador)'}</p>
        <div class="reminder-row">
          <label class="field field-lite" style="flex:1;margin:0"><span>A cada (min)</span><input id="remEvery" type="number" min="15" step="15" value="${rem.everyMin}" /></label>
          <label class="field field-lite" style="flex:1;margin:0"><span>Das</span><input id="remFrom" type="time" value="${rem.from}" /></label>
          <label class="field field-lite" style="flex:1;margin:0"><span>Até</span><input id="remTo" type="time" value="${rem.to}" /></label>
        </div>
        <div class="row" style="margin-top:8px">
          <span class="muted" id="remNext" style="font-size:12px"></span>
          <button class="btn btn--sm btn--ghost" id="remTest">Testar 🔔</button>
        </div>
      </div>`));

    // config meta
    v.appendChild(el(`
      <div class="card row">
        <div><b>Meta diária</b><div class="muted" style="font-size:13px">${s.water.goalMl} ml · copo de ${s.water.cupMl} ml</div></div>
        <button class="btn btn--sm" id="waterCfg">Ajustar</button>
      </div>`));

    v.querySelector('[data-w="+"]').addEventListener('click', () => addWater(+s.water.cupMl));
    v.querySelector('[data-w="-"]').addEventListener('click', () => addWater(-s.water.cupMl));
    $('#remOn').addEventListener('change', (e) => {
      if (e.target.checked) Reminders.enable(); else Reminders.disable();
      refresh();
    });
    ['remEvery', 'remFrom', 'remTo'].forEach(id => $('#' + id).addEventListener('change', () => {
      s.water.reminder.everyMin = Math.max(15, +$('#remEvery').value || 90);
      s.water.reminder.from = $('#remFrom').value; s.water.reminder.to = $('#remTo').value;
      Store.save(); if (s.water.reminder.enabled) Reminders.schedule(); updateNext();
    }));
    $('#remTest').addEventListener('click', () => Reminders.fire(true));
    $('#waterCfg').addEventListener('click', waterConfig);
    updateNext();
    function updateNext() {
      const n = Reminders.nextAt();
      $('#remNext').textContent = s.water.reminder.enabled && n ? `Próximo lembrete ~ ${n}` : '';
    }
  }

  function addWater(delta) {
    const s = Store.get();
    const t = Dt.today();
    const prev = s.water.log[t] || 0;
    const now = Math.max(0, prev + delta);
    s.water.log[t] = now;
    if (delta > 0) {
      Game.addXp(4, 'Hidratou 💧'); Game.pingDaily();
      if (prev < s.water.goalMl && now >= s.water.goalMl) { confetti(); Game.addXp(15, 'Meta de água!'); }
    }
    Store.save(); refresh();
  }

  function waterConfig() {
    const s = Store.get();
    openSheet(`
      <h3>Meta de hidratação 💧</h3>
      <div class="grid2">
        <label class="field field-lite"><span>Meta diária (ml)</span><input id="wGoal" type="number" min="500" step="100" value="${s.water.goalMl}" /></label>
        <label class="field field-lite"><span>Copo (ml)</span><input id="wCup" type="number" min="50" step="50" value="${s.water.cupMl}" /></label>
      </div>
      <button class="btn btn--primary btn--block" data-act="save">Salvar</button>`);
    $('#modalRoot').querySelector('[data-act="save"]').addEventListener('click', () => {
      s.water.goalMl = Math.max(500, +$('#wGoal').value || 2000);
      s.water.cupMl = Math.max(50, +$('#wCup').value || 250);
      Store.save(); closeSheet(); refresh();
    });
  }

  /* ---------- FINANÇAS ---------- */
  function finance(v) {
    const s = Store.get();
    const spent = Finance.monthSpent();
    const income = Finance.monthIncome();
    const budget = s.finance.monthlyBudget;
    const cats = Finance.byCategory();

    // Header saldo/orçamento
    const pct = budget ? Math.min(100, Math.round((spent / budget) * 100)) : 0;
    const cls = budget && spent > budget ? 'over' : budget && spent > budget * 0.8 ? 'warn' : '';
    v.appendChild(el(`
      <div class="card hero">
        <div class="hero__deco"></div>
        <div class="row" style="align-items:flex-start">
          <div>
            <div style="opacity:.85;font-size:13px;font-weight:700">Gastos em ${new Intl.DateTimeFormat('pt-BR',{month:'long'}).format(new Date())}</div>
            <div style="font-size:30px;font-weight:900;margin-top:2px">${BRL(spent)}</div>
            <div style="opacity:.85;font-size:13px">Entradas: ${BRL(income)}</div>
          </div>
          <div class="hero__mascot" style="width:66px;height:66px">${Mascot.svg(budget && spent > budget ? 'sad' : 'happy')}</div>
        </div>
        ${budget ? `<div class="pbar" style="margin-top:14px;background:rgba(255,255,255,.25)"><div class="pbar__fill ${cls}" style="width:${pct}%;background:${cls === 'over' ? '#fecaca' : '#fff'}"></div></div>
        <div class="row" style="margin-top:6px;opacity:.9;font-size:12px"><span>${pct}% do orçamento</span><span>${BRL(budget)}</span></div>` : ''}
      </div>`));

    // Ações
    const acts = el(`<div class="row" style="gap:10px;margin-bottom:14px"></div>`);
    acts.appendChild(mkBtn('➖ Gasto', 'btn--primary', () => txForm('expense')));
    acts.appendChild(mkBtn('➕ Entrada', 'btn--green', () => txForm('income')));
    acts.appendChild(mkBtn('⚙️', 'btn', financeConfig));
    v.appendChild(acts);

    // Meta de economia
    const sv = s.finance.savings;
    if (sv.target > 0) {
      const p = Math.min(100, Math.round((sv.current / sv.target) * 100));
      v.appendChild(el(`
        <div class="card">
          <div class="row"><b>🐷 ${sv.name || 'Meta de economia'}</b><span class="muted">${p}%</span></div>
          <div class="pbar" style="margin-top:10px"><div class="pbar__fill" style="width:${p}%"></div></div>
          <div class="row" style="margin-top:8px"><span class="muted">${BRL(sv.current)}</span><span class="muted">${BRL(sv.target)}</span></div>
          <div class="row" style="gap:8px;margin-top:12px">
            <button class="btn btn--sm btn--green" data-sv="add">Guardar +</button>
            <button class="btn btn--sm btn--ghost" data-sv="cfg">Editar</button>
          </div>
        </div>`));
      v.querySelector('[data-sv="add"]').addEventListener('click', () => savingsAdd());
      v.querySelector('[data-sv="cfg"]').addEventListener('click', savingsConfig);
    } else {
      v.appendChild(el(`<div class="card row"><div><b>🐷 Meta de economia</b><div class="muted" style="font-size:13px">Defina quanto quer guardar</div></div><button class="btn btn--sm btn--green" id="svNew">Criar</button></div>`));
      v.querySelector('#svNew').addEventListener('click', savingsConfig);
    }

    // Por categoria (donut simples via conic-gradient)
    if (cats.length) {
      const total = cats.reduce((a, c) => a + c.val, 0);
      let acc = 0;
      const stops = cats.map(c => { const from = acc / total * 360; acc += c.val; const to = acc / total * 360; return `${c.color} ${from}deg ${to}deg`; }).join(', ');
      const donut = el(`
        <div class="card">
          <div class="section-title" style="margin:0 0 12px">Para onde foi o dinheiro</div>
          <div class="row" style="gap:16px;align-items:center">
            <div style="width:120px;height:120px;border-radius:50%;background:conic-gradient(${stops});position:relative;flex:none">
              <div style="position:absolute;inset:22px;border-radius:50%;background:var(--card);display:grid;place-items:center;text-align:center">
                <div><div style="font-size:11px" class="muted">total</div><b style="font-size:14px">${BRL(total)}</b></div>
              </div>
            </div>
            <div class="donut-legend" style="flex:1"></div>
          </div>
        </div>`);
      const leg = donut.querySelector('.donut-legend');
      cats.forEach(c => leg.appendChild(el(`<div class="legend-item"><span class="legend-dot" style="background:${c.color}"></span>${c.ico} ${c.name}<span style="margin-left:auto;font-weight:800">${BRL(c.val)}</span></div>`)));
      v.appendChild(donut);
    }

    // Extrato
    const txs = Finance.monthTx().sort((a, b) => b.date.localeCompare(a.date) || b.id.localeCompare(a.id));
    v.appendChild(el(`<div class="section-title">Extrato do mês</div>`));
    if (!txs.length) v.appendChild(el(`<div class="empty"><div class="empty__ico">🧾</div><p>Nenhum lançamento ainda.<br>Registre seu primeiro gasto!</p></div>`));
    const list = el(`<div class="card"></div>`);
    txs.slice(0, 30).forEach(t => {
      const c = catById(t.category);
      const row = el(`
        <div class="tx">
          <div class="tx__ico" style="background:${c.color}22">${c.ico}</div>
          <div class="tx__main"><div class="tx__cat">${c.name}</div><div class="tx__note">${t.note || Dt.prettyDate(new Date(t.date + 'T12:00'))}</div></div>
          <div class="tx__amt ${t.type === 'income' ? 'in' : 'out'}">${t.type === 'income' ? '+' : '−'}${BRL(t.amount)}</div>
        </div>`);
      row.addEventListener('click', () => txForm(t.type, t));
      list.appendChild(row);
    });
    if (txs.length) v.appendChild(list);
  }

  function txForm(type, tx) {
    const editing = !!tx;
    const cats = CATEGORIES.filter(c => type === 'income' ? c.id === 'renda' : c.id !== 'renda');
    const picks = cats.map(c => `<div class="pick ${(tx?.category || cats[0].id) === c.id ? 'sel' : ''}" data-cat="${c.id}" title="${c.name}">${c.ico}</div>`).join('');
    openSheet(`
      <h3>${editing ? 'Editar' : type === 'income' ? 'Nova entrada 💵' : 'Novo gasto'}</h3>
      <label class="field field-lite"><span>Valor (R$)</span><input id="txAmt" type="number" inputmode="decimal" min="0" step="0.01" value="${tx?.amount || ''}" placeholder="0,00" autofocus /></label>
      <div class="field field-lite"><span>Categoria</span><div class="chips-pick" id="txCat">${picks}</div></div>
      <label class="field field-lite"><span>Nota (opcional)</span><input id="txNote" value="${tx?.note || ''}" placeholder="Ex.: iFood sábado" /></label>
      <label class="field field-lite"><span>Data</span><input id="txDate" type="date" value="${tx?.date || Dt.today()}" /></label>
      <div class="row" style="gap:10px;margin-top:6px">
        ${editing ? '<button class="btn btn--ghost" data-act="del" style="color:var(--red)">Excluir</button>' : ''}
        <button class="btn btn--primary" style="flex:1" data-act="save">Salvar</button>
      </div>`);
    let cat = tx?.category || cats[0].id;
    const root = $('#modalRoot');
    root.querySelectorAll('[data-cat]').forEach(p => p.addEventListener('click', () => {
      cat = p.dataset.cat; root.querySelectorAll('.pick').forEach(x => x.classList.remove('sel')); p.classList.add('sel');
    }));
    root.querySelector('[data-act="save"]').addEventListener('click', () => {
      const amount = Math.round((parseFloat($('#txAmt').value) || 0) * 100) / 100;
      if (amount <= 0) return toast('Informe um valor');
      const data = { date: $('#txDate').value || Dt.today(), amount, category: cat, note: $('#txNote').value.trim(), type };
      if (editing) Object.assign(tx, data);
      else { Store.get().finance.transactions.push({ id: uid(), ...data }); Game.addXp(3, 'Lançamento registrado'); Game.pingDaily(); }
      Store.save(); closeSheet(); refresh();
    });
    root.querySelector('[data-act="del"]')?.addEventListener('click', () => {
      Store.get().finance.transactions = Store.get().finance.transactions.filter(x => x.id !== tx.id);
      Store.save(); closeSheet(); refresh();
    });
  }

  function financeConfig() {
    const s = Store.get();
    openSheet(`
      <h3>Configurar finanças ⚙️</h3>
      <label class="field field-lite"><span>Orçamento mensal de gastos (R$)</span><input id="fBudget" type="number" min="0" step="50" value="${s.finance.monthlyBudget || ''}" placeholder="Ex.: 2500" /></label>
      <button class="btn btn--primary btn--block" data-act="save">Salvar</button>`);
    $('#modalRoot').querySelector('[data-act="save"]').addEventListener('click', () => {
      s.finance.monthlyBudget = Math.max(0, +$('#fBudget').value || 0);
      Store.save(); closeSheet(); refresh();
    });
  }

  function savingsConfig() {
    const s = Store.get(); const sv = s.finance.savings;
    openSheet(`
      <h3>Meta de economia 🐷</h3>
      <label class="field field-lite"><span>Nome</span><input id="svName" value="${sv.name || ''}" placeholder="Ex.: Viagem, reserva..." /></label>
      <div class="grid2">
        <label class="field field-lite"><span>Alvo (R$)</span><input id="svTarget" type="number" min="0" value="${sv.target || ''}" /></label>
        <label class="field field-lite"><span>Já guardado (R$)</span><input id="svCurrent" type="number" min="0" value="${sv.current || 0}" /></label>
      </div>
      <button class="btn btn--primary btn--block" data-act="save">Salvar</button>`);
    $('#modalRoot').querySelector('[data-act="save"]').addEventListener('click', () => {
      sv.name = $('#svName').value.trim(); sv.target = Math.max(0, +$('#svTarget').value || 0);
      sv.current = Math.max(0, +$('#svCurrent').value || 0);
      Store.save(); closeSheet(); refresh();
    });
  }
  function savingsAdd() {
    const s = Store.get(); const sv = s.finance.savings;
    openSheet(`
      <h3>Guardar dinheiro 🐷</h3>
      <label class="field field-lite"><span>Quanto guardar agora? (R$)</span><input id="svAdd" type="number" min="0" step="10" value="" placeholder="0,00" autofocus /></label>
      <button class="btn btn--green btn--block" data-act="save">Guardar</button>`);
    $('#modalRoot').querySelector('[data-act="save"]').addEventListener('click', () => {
      const add = Math.max(0, parseFloat($('#svAdd').value) || 0);
      const before = sv.current; sv.current += add;
      Game.addXp(8, 'Guardou grana 🐷');
      if (before < sv.target && sv.current >= sv.target) { confetti(); Game.addXp(30, 'Meta de economia batida!'); }
      Store.save(); closeSheet(); refresh();
    });
  }

  /* ---------- QUADRO (KANBAN) ---------- */
  function board(v) {
    const s = Store.get();
    v.appendChild(el(`<div class="section-title" style="margin-top:6px">📋 Suas demandas — arraste os cards</div>`));
    const board = el(`<div class="board"></div>`);
    s.board.columns.forEach(col => {
      const c = el(`
        <div class="column" data-col="${col.id}">
          <div class="column__head"><span>${col.title}</span><span class="column__count">${col.cards.length}</span></div>
          <div class="cards" data-drop="${col.id}"></div>
          <div class="add-card" data-add="${col.id}">+ Adicionar card</div>
        </div>`);
      const holder = c.querySelector('.cards');
      col.cards.forEach(card => holder.appendChild(kcard(card, col.id)));
      c.querySelector('[data-add]').addEventListener('click', () => cardForm(col.id));
      dropZone(holder, col.id);
      board.appendChild(c);
    });
    v.appendChild(board);
    fab('➕', () => cardForm('todo'));
  }

  function kcard(card, colId) {
    const tagsHtml = (card.tags || []).map(t => `<span class="ktag">${t}</span>`).join('');
    const c = el(`
      <div class="kcard" draggable="true" data-card="${card.id}" data-from="${colId}" style="border-left-color:${card.color || 'var(--purple)'}">
        <div class="kcard__title">${card.title}</div>
        ${card.note ? `<div class="kcard__note">${card.note}</div>` : ''}
        ${tagsHtml ? `<div class="kcard__tags">${tagsHtml}</div>` : ''}
      </div>`);
    c.addEventListener('dragstart', (e) => { c.classList.add('dragging'); e.dataTransfer.setData('text/plain', JSON.stringify({ id: card.id, from: colId })); });
    c.addEventListener('dragend', () => c.classList.remove('dragging'));
    c.addEventListener('click', (e) => { if (!c.classList.contains('dragging')) cardForm(colId, card); });
    // touch fallback: tap to move forward
    let touchTimer;
    c.addEventListener('touchstart', () => { touchTimer = setTimeout(() => {}, 0); });
    return c;
  }

  function dropZone(holder, colId) {
    holder.addEventListener('dragover', (e) => { e.preventDefault(); holder.closest('.column').classList.add('drop-hint'); });
    holder.addEventListener('dragleave', () => holder.closest('.column').classList.remove('drop-hint'));
    holder.addEventListener('drop', (e) => {
      e.preventDefault();
      holder.closest('.column').classList.remove('drop-hint');
      let payload; try { payload = JSON.parse(e.dataTransfer.getData('text/plain')); } catch { return; }
      moveCard(payload.id, payload.from, colId);
    });
  }

  function moveCard(cardId, fromCol, toCol) {
    if (fromCol === toCol) return;
    const s = Store.get();
    const from = s.board.columns.find(c => c.id === fromCol);
    const to = s.board.columns.find(c => c.id === toCol);
    const idx = from.cards.findIndex(c => c.id === cardId);
    if (idx < 0) return;
    const [card] = from.cards.splice(idx, 1);
    to.cards.push(card);
    if (toCol === 'done') { Game.addXp(20, 'Tarefa concluída 🎉'); Game.pingDaily(); confetti(); }
    Store.save(); refresh();
  }

  function cardForm(colId, card) {
    const editing = !!card;
    const TAGS = ['🏠 Casa', '💰 Grana', '💪 Saúde', '💼 Trabalho', '🎯 Pessoal'];
    const COLORS = ['#7c3aed', '#22c55e', '#f59e0b', '#3b82f6', '#ec4899'];
    const tagChips = TAGS.map(t => `<div class="pick ${(card?.tags || []).includes(t) ? 'sel' : ''}" data-tag="${t}" style="font-size:13px">${t}</div>`).join('');
    const colChips = COLORS.map(c => `<div class="pick ${(card?.color || COLORS[0]) === c ? 'sel' : ''}" data-color="${c}" style="width:34px;height:34px;background:${c}"></div>`).join('');
    openSheet(`
      <h3>${editing ? 'Editar card' : 'Novo card 📋'}</h3>
      <label class="field field-lite"><span>Título</span><input id="cTitle" value="${card?.title || ''}" placeholder="Ex.: Pagar cartão" autofocus /></label>
      <label class="field field-lite"><span>Detalhe (opcional)</span><textarea id="cNote" rows="2" placeholder="Notas...">${card?.note || ''}</textarea></label>
      <div class="field field-lite"><span>Etiquetas</span><div class="chips-pick" id="cTags">${tagChips}</div></div>
      <div class="field field-lite"><span>Cor</span><div class="chips-pick" id="cColors">${colChips}</div></div>
      <div class="row" style="gap:10px;margin-top:6px">
        ${editing ? '<button class="btn btn--ghost" data-act="del" style="color:var(--red)">Excluir</button>' : ''}
        <button class="btn btn--primary" style="flex:1" data-act="save">Salvar</button>
      </div>`);
    const root = $('#modalRoot');
    let tags = new Set(card?.tags || []);
    let color = card?.color || COLORS[0];
    root.querySelectorAll('[data-tag]').forEach(p => p.addEventListener('click', () => {
      const t = p.dataset.tag; if (tags.has(t)) { tags.delete(t); p.classList.remove('sel'); } else { tags.add(t); p.classList.add('sel'); }
    }));
    root.querySelectorAll('[data-color]').forEach(p => p.addEventListener('click', () => {
      color = p.dataset.color; root.querySelectorAll('[data-color]').forEach(x => x.classList.remove('sel')); p.classList.add('sel');
    }));
    root.querySelector('[data-act="save"]').addEventListener('click', () => {
      const title = $('#cTitle').value.trim(); if (!title) return toast('Dê um título ao card');
      const note = $('#cNote').value.trim();
      if (editing) Object.assign(card, { title, note, tags: [...tags], color });
      else { Store.get().board.columns.find(c => c.id === colId).cards.push({ id: uid(), title, note, tags: [...tags], color }); Game.addXp(5, 'Card criado'); }
      Store.save(); closeSheet(); refresh();
    });
    root.querySelector('[data-act="del"]')?.addEventListener('click', () => {
      const col = Store.get().board.columns.find(c => c.id === colId);
      col.cards = col.cards.filter(x => x.id !== card.id);
      Store.save(); closeSheet(); refresh();
    });
  }

  /* -------- utilidades -------- */
  function mkBtn(label, cls, onClick) { const b = el(`<button class="btn ${cls}" style="flex:1">${label}</button>`); b.addEventListener('click', onClick); return b; }
  function fab(icon, onClick) {
    document.querySelectorAll('.fab').forEach(f => f.remove());
    const b = el(`<button class="fab">${icon}</button>`);
    b.addEventListener('click', onClick);
    document.body.appendChild(b);
  }

  let currentRoute = 'home';
  function go(route) { currentRoute = route; document.querySelectorAll('.fab').forEach(f => f.remove()); render(route); }
  function refresh() { refreshChrome(); render(currentRoute); }

  return { render, go, refresh, refreshChrome, toast, confetti, levelUp, achievementPopup, openSheet, closeSheet, get currentRoute() { return currentRoute; } };
})();
