/* Monta todos os gráficos a partir do atributo data-chart (config gerada no servidor). */
(function () {
  'use strict';
  if (!window.Chart) return;

  var num = function (v, casas) {
    return Number(v).toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
  };
  var FMT = {
    int: function (v) { return v == null ? '' : num(v, 0); },
    pct: function (v) { return v == null ? '' : num(v * 100, 1) + '%'; },
    pct2: function (v) { return v == null ? '' : num(v * 100, 2) + '%'; },
    brl: function (v) { return v == null ? '' : 'R$ ' + num(v, 0); },
    brl_curto: function (v) {
      if (v == null) return '';
      var a = Math.abs(v);
      if (a >= 1e9) return 'R$ ' + num(v / 1e9, 1) + ' bi';
      if (a >= 1e6) return 'R$ ' + num(v / 1e6, 1) + ' mi';
      if (a >= 1e3) return 'R$ ' + num(v / 1e3, 0) + ' mil';
      return 'R$ ' + num(v, 0);
    }
  };
  var cssVar = function (n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); };

  // Rótulos de valor em cima das barras, % dentro de cada bloco empilhado, total no topo e linha constante.
  var rotulosPlugin = {
    id: 'aplusRotulos',
    afterDatasetsDraw: function (chart) {
      var cfg = chart.canvas._aplus || {};
      var ctx = chart.ctx;
      var base = Math.max(10, Math.round(chart.width / 70));
      ctx.save();
      ctx.textAlign = 'center';
      chart.data.datasets.forEach(function (ds, i) {
        var meta = chart.getDatasetMeta(i);
        if (meta.hidden || meta.type === 'doughnut' || meta.type === 'line') return;
        var fmt = FMT[(ds.yAxisID === 'y2' ? cfg.fmt_y2 : cfg.fmt)] || FMT.int;
        meta.data.forEach(function (el, j) {
          var v = ds.data[j];
          if (v == null) return;
          if (cfg.rotulos_pct && ds.pct) {
            var p = ds.pct[j];
            if (p == null || p < 0.06) return;
            ctx.fillStyle = '#fff';
            ctx.font = '600 ' + Math.round(base * 0.9) + 'px Segoe UI, sans-serif';
            ctx.fillText(FMT.pct(p).replace(/,\d%$/, '%'), el.x, (el.y + el.base) / 2 + 4);
          } else if (cfg.rotulos) {
            ctx.fillStyle = cssVar('--marinho') || '#0E1B5C';
            ctx.font = '700 ' + base + 'px Segoe UI, sans-serif';
            if (chart.options.indexAxis === 'y') { ctx.textAlign = 'left'; ctx.fillText(fmt(v), el.x + 6, el.y + 4); ctx.textAlign = 'center'; }
            else ctx.fillText(fmt(v), el.x, el.y - 6);
          }
        });
      });
      if (cfg.totais) {
        var meta0 = chart.getDatasetMeta(chart.data.datasets.length - 1);
        ctx.fillStyle = cssVar('--marinho') || '#0E1B5C';
        ctx.font = '800 ' + base + 'px Segoe UI, sans-serif';
        cfg.totais.forEach(function (t, j) {
          var el = meta0.data[j];
          if (el) ctx.fillText((FMT[cfg.fmt] || FMT.int)(t), el.x, chart.scales.y.getPixelForValue(t) - 8);
        });
      }
      if (cfg.sub_rotulos) {
        var m = chart.getDatasetMeta(0);
        ctx.fillStyle = '#5d6b85';
        ctx.font = Math.round(base * 0.85) + 'px Segoe UI, sans-serif';
        cfg.sub_rotulos.forEach(function (s, j) {
          var el = m.data[j];
          if (el) ctx.fillText(s, el.x, chart.chartArea.bottom + base * 2.4);
        });
      }
      if (cfg.linha && cfg.linha.valor != null) {
        var y = chart.scales.y.getPixelForValue(cfg.linha.valor);
        ctx.strokeStyle = cssVar('--ouro') || '#E0A63A';
        ctx.setLineDash([6, 4]); ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(chart.chartArea.left, y); ctx.lineTo(chart.chartArea.right, y); ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = cssVar('--ouro') || '#E0A63A';
        ctx.font = '700 ' + base + 'px Segoe UI, sans-serif';
        ctx.textAlign = 'right';
        ctx.fillText(cfg.linha.rotulo, chart.chartArea.right, y - 6);
      }
      ctx.restore();
    }
  };

  Chart.defaults.font.family = 'Segoe UI, system-ui, sans-serif';
  Chart.defaults.color = '#0E1B5C';
  Chart.defaults.animation = false; // gráfico pronto na hora (impressão em PDF)

  document.querySelectorAll('canvas[data-chart]').forEach(function (canvas) {
    var cfg = JSON.parse(canvas.getAttribute('data-chart'));
    var ap = cfg.aplus || {};
    var fmt = FMT[ap.fmt] || FMT.int;
    var o = cfg.options = cfg.options || {};
    o.responsive = true;
    o.maintainAspectRatio = false;
    o.layout = { padding: { top: 24, bottom: ap.sub_rotulos ? 26 : 0, right: 8 } };
    o.plugins = o.plugins || {};
    o.plugins.tooltip = {
      callbacks: {
        label: function (c) {
          var f = c.dataset.yAxisID === 'y2' ? (FMT[ap.fmt_y2] || fmt) : fmt;
          var v = c.raw;
          return (c.dataset.label ? c.dataset.label + ': ' : (c.label ? c.label + ': ' : '')) + f(v);
        }
      }
    };
    if (cfg.type !== 'doughnut') {
      o.scales = o.scales || {};
      var eixoValor = o.indexAxis === 'y' ? 'x' : 'y';
      o.scales[eixoValor] = Object.assign({ beginAtZero: true, grid: { color: '#e6edf1' } }, o.scales[eixoValor] || {});
      o.scales[eixoValor].ticks = { callback: function (v) { return fmt(v); } };
      if (o.scales.y2) o.scales.y2.ticks = { callback: function (v) { return (FMT[ap.fmt_y2] || fmt)(v); } };
      var eixoCat = o.indexAxis === 'y' ? 'y' : 'x';
      o.scales[eixoCat] = Object.assign({ grid: { display: false } }, o.scales[eixoCat] || {});
    }
    canvas._aplus = ap;
    delete cfg.aplus;
    cfg.plugins = [rotulosPlugin];
    new Chart(canvas, cfg);
  });
})();
