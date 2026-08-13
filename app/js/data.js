/* ============================================================
   Alcif — Estado, persistência e gamificação
   Tudo salvo localmente (localStorage). Zero backend.
   ============================================================ */
const STORE_KEY = 'alcif.v1';

/* ---------- Helpers de data ---------- */
const Dt = {
  key(d = new Date()) {
    const x = new Date(d);
    return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`;
  },
  today() { return Dt.key(); },
  addDays(dateKey, n) {
    const [y, m, d] = dateKey.split('-').map(Number);
    const x = new Date(y, m - 1, d + n);
    return Dt.key(x);
  },
  monthKey(d = new Date()) {
    const x = new Date(d);
    return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}`;
  },
  prettyDate(d = new Date()) {
    return new Intl.DateTimeFormat('pt-BR', { weekday: 'long', day: 'numeric', month: 'long' }).format(d);
  },
  weekBack(n = 7) {
    const out = [];
    for (let i = n - 1; i >= 0; i--) out.push(Dt.addDays(Dt.today(), -i));
    return out;
  }
};

const BRL = (v) => (v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

/* ---------- Estado inicial ---------- */
function seedState() {
  return {
    createdAt: Date.now(),
    user: { name: '', xp: 0, level: 1, coins: 0 },
    settings: { theme: 'light', dailyStreak: 0, lastActiveDay: '' },
    habits: [],
    water: {
      goalMl: 2000, cupMl: 250,
      reminder: { enabled: false, from: '08:00', to: '22:00', everyMin: 90 },
      log: {} // { 'YYYY-MM-DD': ml }
    },
    finance: {
      monthlyBudget: 0,
      savings: { name: '', target: 0, current: 0 },
      transactions: [] // {id, date, type:'expense'|'income', amount, category, note}
    },
    goals: [],  // {id, title, current, target, unit, done}
    board: {
      columns: [
        { id: 'todo', title: 'A fazer', cards: [] },
        { id: 'doing', title: 'Fazendo', cards: [] },
        { id: 'done', title: 'Feito', cards: [] }
      ]
    },
    achievements: {} // { id: timestamp }
  };
}

/* ---------- Store ---------- */
const Store = (() => {
  let state = load();

  function load() {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (!raw) return seedState();
      return Object.assign(seedState(), JSON.parse(raw));
    } catch (e) { return seedState(); }
  }
  function save() {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (e) {}
  }
  function get() { return state; }
  function reset() { state = seedState(); save(); }
  return { get, save, reset };
})();

/* ---------- Categorias de finanças ---------- */
const CATEGORIES = [
  { id: 'mercado', name: 'Mercado', ico: '🛒', color: '#22c55e' },
  { id: 'comida', name: 'Comer fora', ico: '🍔', color: '#f59e0b' },
  { id: 'transporte', name: 'Transporte', ico: '🚗', color: '#3b82f6' },
  { id: 'lazer', name: 'Lazer', ico: '🎮', color: '#ec4899' },
  { id: 'casa', name: 'Casa', ico: '🏠', color: '#8b5cf6' },
  { id: 'saude', name: 'Saúde', ico: '💊', color: '#ef4444' },
  { id: 'assinatura', name: 'Assinaturas', ico: '📺', color: '#06b6d4' },
  { id: 'outros', name: 'Outros', ico: '✨', color: '#64748b' },
  { id: 'renda', name: 'Renda', ico: '💵', color: '#16a34a' }
];
const catById = (id) => CATEGORIES.find(c => c.id === id) || CATEGORIES.find(c => c.id === 'outros');

/* ---------- Gamificação ---------- */
const Game = (() => {
  const xpForLevel = (lvl) => 60 + (lvl - 1) * 40; // XP necessário para subir do nível lvl

  function addXp(amount, reason) {
    const s = Store.get();
    s.user.xp += amount;
    let leveled = false;
    while (s.user.xp >= xpForLevel(s.user.level)) {
      s.user.xp -= xpForLevel(s.user.level);
      s.user.level++;
      s.user.coins += 20;
      leveled = true;
    }
    Store.save();
    if (typeof UI !== 'undefined') {
      UI.toast(`+${amount} XP · ${reason}`, 'xp');
      if (leveled) UI.levelUp(s.user.level);
      UI.refreshChrome();
    }
    Achievements.check();
    return leveled;
  }

  function addCoins(n) { Store.get().user.coins += n; Store.save(); }

  function progressPct() {
    const s = Store.get();
    return Math.min(100, Math.round((s.user.xp / xpForLevel(s.user.level)) * 100));
  }

  // Marca atividade do dia -> ofensiva diária
  function pingDaily() {
    const s = Store.get();
    const t = Dt.today();
    if (s.settings.lastActiveDay === t) return;
    const yesterday = Dt.addDays(t, -1);
    if (s.settings.lastActiveDay === yesterday) s.settings.dailyStreak++;
    else s.settings.dailyStreak = 1;
    s.settings.lastActiveDay = t;
    Store.save();
  }

  return { addXp, addCoins, progressPct, xpForLevel, pingDaily };
})();

/* ---------- Hábitos: cálculo de streak ---------- */
const Habits = {
  // dias consecutivos de sucesso até hoje (hábito de "abster" conta dias limpos)
  streak(habit) {
    let n = 0;
    let cur = Dt.today();
    // se hoje ainda não marcou, começa de hoje mas não quebra
    // conta para trás enquanto for 'ok'
    // Para hábito abstain: cada dia sem 'fail' e não vazio conta; falha zera.
    // Simplificação: conta dias 'ok' consecutivos terminando hoje/ontem.
    if (!habit.log[cur] && !habit.log[Dt.addDays(cur, -1)]) return 0;
    // se hoje vazio, começa de ontem
    if (!habit.log[cur]) cur = Dt.addDays(cur, -1);
    while (habit.log[cur] === 'ok') { n++; cur = Dt.addDays(cur, -1); }
    return n;
  },
  // "dias sem furar": dias corridos desde a última falha, limitado à data de criação do hábito
  daysSince(habit) {
    const start = Dt.key(new Date(habit.createdAt || Date.now())); // não conta antes de existir
    let cur = Dt.today();
    let n = 0;
    while (cur >= start && n < 3650) {
      if (habit.log[cur] === 'fail') break;
      n++; cur = Dt.addDays(cur, -1);
    }
    return n;
  },
  best(habit) {
    // maior sequência de 'ok'
    const days = Object.keys(habit.log).sort();
    let best = 0, run = 0, prev = null;
    for (const d of days) {
      if (habit.log[d] !== 'ok') { run = 0; prev = d; continue; }
      if (prev && Dt.addDays(prev, 1) === d) run++; else run = 1;
      best = Math.max(best, run); prev = d;
    }
    return best;
  }
};

/* ---------- Conquistas ---------- */
const ACHIEVEMENTS = [
  { id: 'first_step', ico: '👟', name: 'Primeiro passo', test: (s) => s.user.xp > 0 || s.user.level > 1 },
  { id: 'level5', ico: '⭐', name: 'Nível 5', test: (s) => s.user.level >= 5 },
  { id: 'level10', ico: '🌟', name: 'Nível 10', test: (s) => s.user.level >= 10 },
  { id: 'streak7', ico: '🔥', name: '7 dias seguidos', test: (s) => s.settings.dailyStreak >= 7 },
  { id: 'habit_hero', ico: '💪', name: '30 dias limpo', test: (s) => s.habits.some(h => Habits.daysSince(h) >= 30) },
  { id: 'hydrated', ico: '💧', name: 'Meta de água', test: (s) => Object.values(s.water.log).some(ml => ml >= s.water.goalMl) },
  { id: 'aqua_week', ico: '🌊', name: 'Semana hidratada', test: (s) => Dt.weekBack(7).every(d => (s.water.log[d] || 0) >= s.water.goalMl) },
  { id: 'saver', ico: '🐷', name: 'Guardou grana', test: (s) => s.finance.savings.current > 0 },
  { id: 'goal_getter', ico: '🎯', name: 'Meta batida', test: (s) => s.goals.some(g => g.done) },
  { id: 'organized', ico: '📋', name: 'Tarefa concluída', test: (s) => (s.board.columns.find(c => c.id === 'done')?.cards.length || 0) > 0 },
  { id: 'rich_habits', ico: '🧠', name: '3 hábitos ativos', test: (s) => s.habits.length >= 3 },
  { id: 'budget_boss', ico: '👑', name: 'Dentro do orçamento', test: (s) => s.finance.monthlyBudget > 0 && Finance.monthSpent() > 0 && Finance.monthSpent() <= s.finance.monthlyBudget }
];

const Achievements = {
  check() {
    const s = Store.get();
    let unlockedNow = null;
    for (const a of ACHIEVEMENTS) {
      if (!s.achievements[a.id] && a.test(s)) {
        s.achievements[a.id] = Date.now();
        unlockedNow = a;
      }
    }
    if (unlockedNow) {
      Store.save();
      if (typeof UI !== 'undefined') UI.achievementPopup(unlockedNow);
    }
  },
  all() { return ACHIEVEMENTS; }
};

/* ---------- Finanças: agregados ---------- */
const Finance = {
  monthTx() {
    const m = Dt.monthKey();
    return Store.get().finance.transactions.filter(t => t.date.startsWith(m));
  },
  monthSpent() {
    return Finance.monthTx().filter(t => t.type === 'expense').reduce((a, t) => a + t.amount, 0);
  },
  monthIncome() {
    return Finance.monthTx().filter(t => t.type === 'income').reduce((a, t) => a + t.amount, 0);
  },
  byCategory() {
    const map = {};
    for (const t of Finance.monthTx()) {
      if (t.type !== 'expense') continue;
      map[t.category] = (map[t.category] || 0) + t.amount;
    }
    return Object.entries(map).map(([id, val]) => ({ ...catById(id), val }))
      .sort((a, b) => b.val - a.val);
  }
};

/* ---------- Água ---------- */
const Water = {
  today() { return Store.get().water.log[Dt.today()] || 0; },
  pct() {
    const s = Store.get();
    return Math.min(100, Math.round((Water.today() / s.water.goalMl) * 100));
  }
};

const uid = () => Math.random().toString(36).slice(2, 9);
