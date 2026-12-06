/* ============================================================
   Zin — o mascote. SVG inline com expressões.
   moods: happy | celebrate | sleepy | sad | wave | cheer
   ============================================================ */
const Mascot = (() => {
  function face(mood) {
    switch (mood) {
      case 'celebrate':
      case 'cheer':
        return `
          <path d="M64 78 q7 -9 14 0" stroke="#3a2b12" stroke-width="4" fill="none" stroke-linecap="round"/>
          <path d="M108 78 q7 -9 14 0" stroke="#3a2b12" stroke-width="4" fill="none" stroke-linecap="round"/>
          <path d="M76 96 q17 22 34 0" stroke="#3a2b12" stroke-width="5" fill="#ffb4c6" stroke-linecap="round"/>`;
      case 'sleepy':
      case 'sleepy':
        return `
          <path d="M62 80 q9 -6 18 0" stroke="#3a2b12" stroke-width="4" fill="none" stroke-linecap="round"/>
          <path d="M106 80 q9 -6 18 0" stroke="#3a2b12" stroke-width="4" fill="none" stroke-linecap="round"/>
          <path d="M82 98 q11 8 22 0" stroke="#3a2b12" stroke-width="4.5" fill="none" stroke-linecap="round"/>
          <text x="130" y="52" font-size="20" fill="#fff" opacity=".85">z</text>`;
      case 'sad':
        return `
          <circle cx="71" cy="80" r="6.5" fill="#3a2b12"/>
          <circle cx="115" cy="80" r="6.5" fill="#3a2b12"/>
          <path d="M78 104 q15 -14 30 0" stroke="#3a2b12" stroke-width="5" fill="none" stroke-linecap="round"/>
          <path d="M126 84 q6 6 2 13" stroke="#7cc7ff" stroke-width="4" fill="none" stroke-linecap="round"/>`;
      default: // happy / wave
        return `
          <circle cx="71" cy="80" r="7" fill="#3a2b12"/>
          <circle cx="115" cy="80" r="7" fill="#3a2b12"/>
          <circle cx="74" cy="77" r="2.4" fill="#fff"/>
          <circle cx="118" cy="77" r="2.4" fill="#fff"/>
          <path d="M78 98 q15 16 30 0" stroke="#3a2b12" stroke-width="5" fill="none" stroke-linecap="round"/>
          <circle cx="56" cy="94" r="7" fill="#ff9db2" opacity=".55"/>
          <circle cx="130" cy="94" r="7" fill="#ff9db2" opacity=".55"/>`;
    }
  }

  function arms(mood) {
    if (mood === 'wave') {
      return `<g class="zin-wave" style="transform-origin:150px 120px">
        <path d="M148 118 q22 -6 26 -26" stroke="#6d28d9" stroke-width="11" fill="none" stroke-linecap="round"/></g>`;
    }
    if (mood === 'celebrate' || mood === 'cheer') {
      return `
        <path d="M40 116 q-16 -14 -14 -34" stroke="#6d28d9" stroke-width="11" fill="none" stroke-linecap="round"/>
        <path d="M148 116 q16 -14 14 -34" stroke="#6d28d9" stroke-width="11" fill="none" stroke-linecap="round"/>`;
    }
    return `
      <path d="M40 118 q-14 6 -16 20" stroke="#6d28d9" stroke-width="11" fill="none" stroke-linecap="round"/>
      <path d="M148 118 q14 6 16 20" stroke="#6d28d9" stroke-width="11" fill="none" stroke-linecap="round"/>`;
  }

  function svg(mood = 'happy') {
    return `
    <svg viewBox="0 0 190 190" xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" aria-label="Zin">
      <defs>
        <linearGradient id="zinBody" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#a855f7"/>
          <stop offset="1" stop-color="#7c3aed"/>
        </linearGradient>
      </defs>
      ${arms(mood)}
      <!-- body -->
      <path d="M95 20
               C135 20 158 46 158 88
               C158 132 132 160 95 160
               C58 160 32 132 32 88
               C32 46 55 20 95 20 Z" fill="url(#zinBody)"/>
      <!-- belly -->
      <ellipse cx="95" cy="104" rx="40" ry="42" fill="#efe4ff" opacity=".55"/>
      <!-- coin emblem -->
      <circle cx="95" cy="46" r="11" fill="#ffd166"/>
      <text x="95" y="52" font-size="14" text-anchor="middle" fill="#b45309" font-weight="900">$</text>
      ${face(mood)}
      <!-- feet -->
      <ellipse cx="74" cy="158" rx="13" ry="8" fill="#6d28d9"/>
      <ellipse cx="116" cy="158" rx="13" ry="8" fill="#6d28d9"/>
    </svg>`;
  }

  return { svg };
})();
