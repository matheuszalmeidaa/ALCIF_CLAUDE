/* Encaixe automático dos slides.
 *
 * O slide tem tamanho fixo (16:9) e o dado não: nome comprido, 27 UFs, 16 gerentes, valor que
 * dobra de um mês pro outro. Depois de desenhado, cada bloco marcado com data-encaixe se ajusta
 * sozinho, sem ninguém mexer na tela:
 *
 *   data-encaixe="linha"    texto de uma linha: a fonte diminui até caber na largura.
 *                           Com data-linhas="2", se nem com o fator data-min-linha (padrão 0.8)
 *                           couber, quebra em até 2 linhas antes de diminuir mais (título, nome comprido).
 *   data-encaixe="caixa"    bloco de tamanho fixo: a fonte dos filhos diminui até tudo caber.
 *                           data-checar="seletor" também exige que esses elementos internos caibam.
 *   data-encaixe="colunas"  gráfico de colunas: as barras baixam até nenhum valor ou bandeira
 *                           bater na caixa de destaque, no título ou sair por cima.
 *   data-encaixe="fluxo"    listas em um ou mais painéis (data-fluxo="nome"): os itens enchem o
 *                           primeiro painel, passam pro seguinte e o que sobrar vira "+ N".
 *
 *   data-min="0.6"          menor fator de fonte (padrão 0.55). Abaixo disso, o texto ganha reticências.
 *   data-curto="…"          (linha) versão curta do texto, usada se nem no fator mínimo couber
 *                           (ex.: "R$ 1.092.201.952" vira "R$ 1,1 bi").
 *   data-grupo="nome"       todos do grupo no mesmo slide ficam com o mesmo fator (o menor), pra
 *                           os rótulos de um gráfico ou os nomes de uma tabela ficarem iguais.
 *
 * As medidas dos slides são em em, então o fator vale pra qualquer tamanho de tela e pro PDF.
 */
(function () {
  'use strict';

  var PASSOS = 8;     // busca binária: precisão de ~0,2% no fator
  var FOLGA = 1;      // px de tolerância de arredondamento

  function px(v) { return parseFloat(v) || 0; }

  function sobraEl(el) {
    return el.scrollWidth > el.clientWidth + FOLGA || el.scrollHeight > el.clientHeight + FOLGA;
  }

  // Tamanho de fonte original do elemento, em em do pai (lido uma vez, antes de qualquer ajuste).
  function base(el) {
    if (!el.dataset.fsBase) {
      el.style.fontSize = '';
      var pai = px(getComputedStyle(el.parentElement).fontSize) || 1;
      el.dataset.fsBase = String(px(getComputedStyle(el).fontSize) / pai);
    }
    return parseFloat(el.dataset.fsBase);
  }

  function escalar(el, k) {
    if (k >= 1) { el.style.fontSize = ''; return; }
    el.style.fontSize = (base(el) * k).toFixed(4) + 'em';
  }

  // Maior k em [min, 1] em que cabe() é verdade, aplicando aplicar(k) a cada tentativa.
  function maiorFator(aplicar, cabe, min) {
    aplicar(1);
    if (cabe()) return 1;
    aplicar(min);
    if (!cabe()) return min;
    var lo = min, hi = 1;
    for (var i = 0; i < PASSOS; i++) {
      var m = (lo + hi) / 2;
      aplicar(m);
      if (cabe()) lo = m; else hi = m;
    }
    // a medida do navegador é arredondada: 1,5% de respiro evita "…" por fração de pixel
    lo = Math.max(min, lo * 0.985);
    aplicar(lo);
    return lo;
  }

  function filhos(el) {
    return Array.prototype.filter.call(el.children, function (c) { return c.nodeType === 1; });
  }

  // Cada tipo devolve { aplicar(k), ajustar() → k } para um elemento.
  var TIPOS = {
    linha: function (el, min) {
      var linhas = parseInt(el.dataset.linhas || '1', 10);
      var aplicar = function (k) { escalar(el, k); };
      var minLinha = parseFloat(el.dataset.minLinha) || 0.8;
      // Uma linha: só a largura importa. Quebrado: também a altura, com folga de 1/3 de linha
      // (acento e entrelinha justa passam 2–3px da caixa sem existir linha a mais).
      var cabe = function () {
        if (el.scrollWidth > el.clientWidth) return false;
        if (!el.classList.contains('quebra')) return true;
        return el.scrollHeight <= el.clientHeight + px(getComputedStyle(el).fontSize) * 0.35;
      };
      var ajustarTexto = function () {
        el.classList.remove('quebra');
        el.style.webkitLineClamp = '';
        if (linhas < 2) return maiorFator(aplicar, cabe, min);
        var k = maiorFator(aplicar, cabe, Math.max(min, minLinha));
        if (cabe()) return k;
        el.classList.add('quebra');
        el.style.webkitLineClamp = String(linhas);
        return maiorFator(aplicar, cabe, min);
      };
      return {
        aplicar: aplicar,
        ajustar: function () {
          if (el.dataset.longo) el.textContent = el.dataset.longo;
          var k = ajustarTexto();
          if (!cabe() && el.dataset.curto && el.textContent !== el.dataset.curto) {
            el.dataset.longo = el.textContent;
            el.textContent = el.dataset.curto;
            k = ajustarTexto();
          }
          return k;
        }
      };
    },
    caixa: function (el, min) {
      var alvo = filhos(el);
      var sel = el.dataset.checar;
      var aplicar = function (k) { alvo.forEach(function (c) { escalar(c, k); }); };
      var cabe = function () {
        if (sobraEl(el)) return false;
        if (!sel) return true;
        var internos = el.querySelectorAll(sel);
        for (var i = 0; i < internos.length; i++) if (sobraEl(internos[i])) return false;
        return true;
      };
      return { aplicar: aplicar, ajustar: function () { return maiorFator(aplicar, cabe, min); } };
    }
  };

  function encaixarTipo(slide, tipo) {
    var els = slide.querySelectorAll('[data-encaixe="' + tipo + '"]');
    var grupos = {};
    Array.prototype.forEach.call(els, function (el) {
      var t = TIPOS[tipo](el, parseFloat(el.dataset.min) || 0.55);
      var k = t.ajustar();
      var g = el.dataset.grupo;
      if (g) {
        grupos[g] = grupos[g] || { k: 1, itens: [] };
        grupos[g].k = Math.min(grupos[g].k, k);
        grupos[g].itens.push(t);
      }
    });
    Object.keys(grupos).forEach(function (g) {
      grupos[g].itens.forEach(function (t) { t.aplicar(grupos[g].k); });
    });
  }

  function cruza(a, b) {
    return Math.min(a.right, b.right) - Math.max(a.left, b.left) > FOLGA &&
           Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > FOLGA;
  }

  // Gráfico de colunas: as alturas usam calc(var(--f) * X); aqui se acha o maior --f que não colide.
  function encaixarColunas(slide) {
    Array.prototype.forEach.call(slide.querySelectorAll('[data-encaixe="colunas"]'), function (box) {
      var obstaculos = slide.querySelectorAll('.caixa-tech, .faixa-topo');
      var topos = box.querySelectorAll('.col-topo > *');
      var margem = px(getComputedStyle(slide).fontSize) * 0.3; // respiro de 0,3em até a caixa
      maiorFator(
        function (k) { box.style.setProperty('--f', String(k)); },
        function () {
          var B = box.getBoundingClientRect();
          for (var i = 0; i < topos.length; i++) {
            var t = topos[i].getBoundingClientRect();
            if (t.top < B.top - FOLGA) return false;
            for (var j = 0; j < obstaculos.length; j++) {
              var o = obstaculos[j].getBoundingClientRect();
              var perto = { left: o.left - margem, right: o.right + margem, top: o.top - margem, bottom: o.bottom + margem };
              if (cruza(t, perto)) return false;
            }
          }
          return true;
        },
        0.15
      );
    });
  }

  // Listas em painéis: enche o primeiro, passa pro próximo, o resto vira "+ N".
  function encaixarFluxo(slide) {
    var porNome = {};
    Array.prototype.forEach.call(slide.querySelectorAll('[data-encaixe="fluxo"]'), function (p) {
      (porNome[p.dataset.fluxo] = porNome[p.dataset.fluxo] || []).push(p);
    });
    Object.keys(porNome).forEach(function (nome) {
      var paineis = porNome[nome];
      var uls = paineis.map(function (p) { return p.querySelector('ul'); });
      // a lista completa fica guardada: numa segunda rodada, os itens que não couberam antes
      // já saíram da página e precisam voltar pra conta
      if (!paineis[0].itensFluxo) {
        paineis[0].itensFluxo = [];
        uls.forEach(function (ul) {
          Array.prototype.forEach.call(ul.querySelectorAll('li[data-item]'), function (li) { paineis[0].itensFluxo.push(li); });
        });
      }
      var itens = paineis[0].itensFluxo;
      var extra = parseInt(paineis[0].dataset.sobra || '0', 10);
      var rotulo = paineis[0].dataset.rotulo || 'itens';
      // recomeça do zero (o encaixe pode rodar de novo quando chega uma fonte)
      paineis.forEach(function (pn) {
        pn.hidden = false;
        Array.prototype.forEach.call(pn.querySelectorAll('li.sobra'), function (li) { li.remove(); });
      });
      var sobra = document.createElement('li');
      sobra.className = 'sobra';
      itens.forEach(function (li) { li.remove(); });

      var p = 0, i = 0;
      while (i < itens.length && p < uls.length) {
        uls[p].appendChild(itens[i]);
        if (sobraEl(paineis[p])) {
          itens[i].remove();
          if (!uls[p].querySelector('li[data-item]')) break; // nem um item cabe: não adianta seguir
          p++;
          continue;
        }
        i++;
      }
      var resto = itens.length - i + extra;
      if (resto > 0) {
        var ult = uls[Math.min(p, uls.length - 1)];
        ult.appendChild(sobra);
        sobra.textContent = '+ ' + resto + ' ' + rotulo;
        // a linha do "+ N" também precisa caber: devolve itens até caber
        var painel = paineis[Math.min(p, paineis.length - 1)];
        while (sobraEl(painel)) {
          var vivos = ult.querySelectorAll('li[data-item]');
          if (!vivos.length) break;
          vivos[vivos.length - 1].remove();
          resto++;
          sobra.textContent = '+ ' + resto + ' ' + rotulo;
        }
      }
      paineis.forEach(function (pn, j) {
        if (j > 0) pn.hidden = !pn.querySelector('li[data-item], li.sobra');
      });
    });
  }

  function encaixarSlide(slide) {
    encaixarFluxo(slide);
    encaixarTipo(slide, 'caixa');
    encaixarTipo(slide, 'linha');
    encaixarColunas(slide); // depois do texto: os rótulos já estão no tamanho final
  }

  // Mede só com a fonte certa: força o layout (a página pede as fontes que usa), espera elas
  // chegarem e só então ajusta. Se outra fonte chegar depois, ajusta de novo.
  var html = document.documentElement;
  function encaixarTudo() {
    html.dataset.encaixe = 'medindo';
    void document.body.offsetWidth;
    var fontes = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
    return fontes.then(function () {
      Array.prototype.forEach.call(document.querySelectorAll('.slide'), encaixarSlide);
      void document.body.offsetWidth;
      if (document.fonts && document.fonts.status === 'loading') return encaixarTudo();
      html.dataset.encaixe = 'pronto';
    });
  }

  var agendado = null;
  function agendar() {
    clearTimeout(agendado);
    agendado = setTimeout(encaixarTudo, 50);
  }

  window.encaixarSlides = encaixarTudo;
  if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', agendar);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', encaixarTudo);
  else encaixarTudo();
})();
