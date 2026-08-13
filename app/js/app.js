/* ============================================================
   Alcif — Bootstrap: onboarding, navegação, tema, lembretes
   ============================================================ */

/* -------- Lembretes de água (Notification API + timer) -------- */
const Reminders = (() => {
  let timer = null;

  function within(now = new Date()) {
    const s = Store.get().water.reminder;
    const [fh, fm] = s.from.split(':').map(Number);
    const [th, tm] = s.to.split(':').map(Number);
    const mins = now.getHours() * 60 + now.getMinutes();
    return mins >= fh * 60 + fm && mins <= th * 60 + tm;
  }

  function schedule() {
    clearTimeout(timer);
    const s = Store.get().water.reminder;
    if (!s.enabled) return;
    timer = setTimeout(() => { if (within()) fire(false); schedule(); }, Math.max(15, s.everyMin) * 60 * 1000);
  }

  function fire(test) {
    const cur = Water.today(), goal = Store.get().water.goalMl;
    if (!test && cur >= goal) return; // já bateu a meta
    const msg = `💧 Hora de beber água! Você está em ${cur}/${goal} ml hoje.`;
    if (window.Notification && Notification.permission === 'granted') {
      try { new Notification('Alcif · Hidratação', { body: msg, icon: 'icons/icon-192.png' }); }
      catch (e) { UI.toast(msg); }
    } else {
      UI.toast(msg);
    }
  }

  function enable() {
    const s = Store.get().water.reminder;
    s.enabled = true; Store.save();
    if (window.Notification && Notification.permission === 'default') {
      Notification.requestPermission().then(() => { UI.toast('Lembretes ligados 🔔'); });
    } else { UI.toast('Lembretes ligados 🔔'); }
    schedule();
  }
  function disable() { Store.get().water.reminder.enabled = false; Store.save(); clearTimeout(timer); }

  function nextAt() {
    const s = Store.get().water.reminder;
    if (!s.enabled) return null;
    const n = new Date(Date.now() + Math.max(15, s.everyMin) * 60000);
    return `${String(n.getHours()).padStart(2, '0')}:${String(n.getMinutes()).padStart(2, '0')}`;
  }

  return { schedule, fire, enable, disable, nextAt, within };
})();

/* -------- Boot -------- */
function boot() {
  const s = Store.get();
  const onboarding = document.getElementById('onboarding');
  const app = document.getElementById('app');

  document.getElementById('onboardMascot').innerHTML = Mascot.svg('wave');

  if (!s.user.name) {
    onboarding.classList.remove('hidden');
    const start = () => {
      const name = document.getElementById('onboardName').value.trim() || 'você';
      s.user.name = name; Store.save();
      onboarding.classList.add('hidden');
      launch();
    };
    document.getElementById('onboardStart').addEventListener('click', start);
    document.getElementById('onboardName').addEventListener('keydown', (e) => { if (e.key === 'Enter') start(); });
  } else {
    launch();
  }

  function launch() {
    app.classList.remove('hidden');
    UI.refreshChrome();
    Achievements.check();
    UI.render('home');
    if (Store.get().water.reminder.enabled) Reminders.schedule();
  }

  // Navegação
  document.querySelectorAll('.tab').forEach(tab => {
    tab.addEventListener('click', () => UI.go(tab.dataset.route));
  });

  // Tema
  document.getElementById('themeToggle').addEventListener('click', () => {
    const st = Store.get();
    st.settings.theme = st.settings.theme === 'dark' ? 'light' : 'dark';
    Store.save(); UI.refreshChrome();
  });

  // Service worker (só quando servido por http/https)
  if ('serviceWorker' in navigator && location.protocol.startsWith('http')) {
    navigator.serviceWorker.register('sw.js').catch(() => {});
  }
}

document.addEventListener('DOMContentLoaded', boot);
