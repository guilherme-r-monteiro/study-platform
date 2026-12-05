'use strict';
// Plataforma PSCPP — interface (JS puro, sem build). Fala só com /api/*.

const $ = s => document.querySelector(s);
const main = $('#main');
const MATERIAS = {I: 'Manobrabilidade', II: 'Arte naval', III: 'Águas restritas', IV: 'Legislação', V: 'Meteorologia', VI: 'Comunicações', VII: 'Conhecimentos gerais'};

// ---------------------------------------------------------------- utilidades
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const pct = (x, d = 0) => x == null ? '—' : (x * 100).toFixed(d).replace('.', ',') + '%';
const barra = x => `<div class="pct num"><b>${pct(x)}</b><span class="t"><i style="width:${x == null ? 0 : x * 100}%"></i></span></div>`;
const tag = o => `<span class="tag ${o}">${o === 'IA' ? 'IA' : 'Curso'}</span>`;
const dataBR = s => s ? s.slice(8, 10) + '/' + s.slice(5, 7) : '—';
const hhmm = seg => { seg = Math.round(seg || 0); const h = Math.floor(seg / 3600), m = Math.floor(seg / 60) % 60; return h ? `${h}h${String(m).padStart(2, '0')}` : `${m} min`; };
const relogio = seg => [seg / 3600 | 0, seg / 60 % 60 | 0, seg % 60 | 0].map(n => String(n).padStart(2, '0')).join(':');
const DIAS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];

// leitura que volta depois que o usuário já trocou de tela é descartada (não sobrescreve a tela nova)
const OBSOLETO = new Error('obsoleto');
async function buscarJson(url, opts = {}, tent = 3) {
  for (let i = 0; i < tent; i++) {
    try {
      const r = await fetch(url, {...opts, signal: AbortSignal.timeout(20000),
        headers: opts.body ? {'Content-Type': 'application/json'} : undefined});
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.detail || r.status);
      return j;
    } catch (e) { if (i === tent - 1 || opts.method === 'POST') throw e; }
  }
}
// leituras do Desempenho ficam em memória: voltar, trocar a fonte ou descer de novo é instantâneo.
// Qualquer gravação (POST) limpa o cache, então nada fica velho.
const CACHE = new Map();
const cacheavel = url => /^\/api\/(desempenho|mapa-calor)/.test(url);
function buscarCache(url) {
  if (!CACHE.has(url)) {
    if (CACHE.size > 300) CACHE.delete(CACHE.keys().next().value);
    CACHE.set(url, buscarJson(url).catch(e => { CACHE.delete(url); throw e; }));
  }
  return CACHE.get(url);
}
const preCarregar = url => { if (cacheavel(url)) buscarCache(url).catch(() => {}); };
async function api(url, opts = {}) {
  const tela = location.hash;
  const j = !opts.method && cacheavel(url) ? await buscarCache(url) : await buscarJson(url, opts);
  if (opts.method !== 'POST' && location.hash !== tela) throw OBSOLETO;
  return j;
}
const post = (url, body) => { CACHE.clear(); return api(url, {method: 'POST', body: JSON.stringify(body || {})}); };

function toast(msg) { const t = $('#toast'); t.textContent = msg; t.style.display = 'block'; clearTimeout(toast.h); toast.h = setTimeout(() => t.style.display = 'none', 2600); }
function erro(e) { main.innerHTML = `<div class="card pad vazio">Erro: ${esc(e.message || e)}</div>`; }
function segmento(id, opcoes, atual, aoMudar) {
  setTimeout(() => document.querySelectorAll(`#${id} span`).forEach(s => s.onclick = () => aoMudar(s.dataset.v)));
  return `<div class="seg" id="${id}">${opcoes.map(([v, r]) => `<span data-v="${v}" class="${v === atual ? 'on' : ''}">${r}</span>`).join('')}</div>`;
}
function dica(el, txt) { el.onmousemove = e => { const t = $('#tip'); t.innerHTML = txt; t.style.display = 'block'; t.style.left = e.clientX + 12 + 'px'; t.style.top = e.clientY + 12 + 'px'; }; el.onmouseleave = () => $('#tip').style.display = 'none'; }

function spark(v, w = 110, h = 26) {
  if (!v || v.length < 2) return '';
  const pts = v.map((y, i) => `${(i / (v.length - 1) * (w - 4) + 2).toFixed(1)},${(h - 2 - y * (h - 4)).toFixed(1)}`).join(' ');
  return `<svg class="spark" viewBox="0 0 ${w} ${h}"><polyline fill="none" stroke="#2b6cb0" stroke-width="1.6" points="${pts}"/></svg>`;
}

// gráfico de linha (acerto por simulado / dia) com dica ao passar o mouse
function linha(pontos, alt = 160) {
  if (!pontos.length) return '<div class="vazio">sem respostas</div>';
  const W = 600, H = alt, L = 34, B = 18, n = pontos.length;
  const x = i => L + (n === 1 ? (W - L) / 2 : i / (n - 1) * (W - L - 6));
  const y = v => 6 + (1 - v) * (H - B - 6);
  let s = [0.5, 0.75, 1].map(g => `<line x1="${L}" x2="${W}" y1="${y(g)}" y2="${y(g)}" stroke="#eef1f5"/><text x="0" y="${y(g) + 4}" font-size="11" fill="#8696ab">${g * 100}%</text>`).join('');
  s += `<polyline fill="none" stroke="#2b6cb0" stroke-width="2" stroke-linejoin="round" points="${pontos.map((p, i) => `${x(i)},${y(p.acerto)}`).join(' ')}"/>`;
  const marca = [0, Math.floor(n / 2), n - 1].filter((v, i, a) => a.indexOf(v) === i);
  s += marca.map(i => `<text x="${x(i)}" y="${H - 2}" font-size="11" fill="#8696ab" text-anchor="middle">${esc(rotX(pontos[i].x))}</text>`).join('');
  s += pontos.map((p, i) => `<circle class="pt" data-i="${i}" cx="${x(i)}" cy="${y(p.acerto)}" r="${n > 60 ? 2 : 3.5}" fill="#fff" stroke="#2b6cb0" stroke-width="1.6"/><rect class="hit" data-i="${i}" x="${x(i) - Math.max(3, (W - L) / n / 2)}" y="0" width="${Math.max(6, (W - L) / n)}" height="${H - B}" fill="transparent"/>`).join('');
  const id = 'g' + Math.random().toString(36).slice(2, 8);
  setTimeout(() => document.querySelectorAll(`#${id} .hit`).forEach(r => { const p = pontos[r.dataset.i]; dica(r, `${esc(rotX(p.x))} · <b>${pct(p.acerto)}</b> · ${p.n} questões`); }));
  return `<svg id="${id}" viewBox="0 0 ${W} ${H}" style="width:100%;height:${H}px">${s}</svg>`;
}
const rotX = x => x[0] === 'S' ? 'sim. ' + x.slice(1) : dataBR(x);

// ---------------------------------------------------------------- roteador
const rotas = {hoje: telaHoje, plano: telaPlano, simulados: telaSimulados, desempenho: telaDesempenho, matriz: telaMatriz, acervo: telaAcervo,
  sessao: telaSessao, resolver: telaResolver};
let telaAtual = null, rotaN = 0;
async function rotear() {
  fecharLeitura();
  const minha = ++rotaN;
  const [caminho, qs] = (location.hash.slice(1) || 'hoje').split('?');
  const [nome, ...resto] = caminho.split('/');
  const params = Object.fromEntries(new URLSearchParams(qs || ''));
  const secao = {sessao: 'hoje', resolver: params.volta?.startsWith('#sessao') ? 'hoje' : 'simulados'}[nome] || nome;
  document.querySelectorAll('nav a').forEach(a => a.classList.toggle('on', a.dataset.t === secao));
  fecharDrawer();
  const mesmaTela = (nome === 'sessao' ? 'hoje' : nome) === telaAtual;
  telaAtual = nome === 'sessao' ? 'hoje' : nome;
  if (mesmaTela) main.classList.add('esmaecido'); else main.innerHTML = '<div class="vazio">carregando…</div>';
  try { await (rotas[nome] || telaHoje)(decodeURIComponent(resto.join('/')), params); if (!mesmaTela) scrollTo(0, 0); }
  catch (e) { if (e !== OBSOLETO) erro(e); }
  finally { if (minha === rotaN) main.classList.remove('esmaecido'); }
}
window.addEventListener('hashchange', rotear);
api('/api/info').then(i => $('#diasProva').textContent = i.dias_prova).catch(() => {});

// ---------------------------------------------------------------- Giros (uma página: a linha expande com a sessão)
let abaHoje = 'hoje', giroAberto = null, timer = null;
const estadoSessao = () => JSON.parse(sessionStorage.getItem('sessao') || 'null');
const gravarSessao = s => s ? sessionStorage.setItem('sessao', JSON.stringify(s)) : sessionStorage.removeItem('sessao');
const segundosSessao = s => Math.round(s.acumulado + (s.rodando_desde ? (Date.now() - s.rodando_desde) / 1000 : 0));
const RECALL = [[0.2, '20%'], [0.4, '40%'], [0.6, '60%'], [0.8, '80%'], [1.0, '100%']];
const AVAL = [['dificil', 'Difícil'], ['bom', 'Bom'], ['facil', 'Fácil']];

async function telaSessao(id) { giroAberto = +id; return telaHoje(); }  // links antigos (#sessao/N) abrem a linha

async function telaHoje() {
  const d = await api('/api/hoje');
  $('#diasProva').textContent = d.dias_prova;
  const hj = new Date(d.hoje + 'T12:00');
  const listas = {hoje: d.hoje_itens, vencidos: d.vencidos, amanha: d.amanha};
  // tópico pedido por link que não está em nenhuma aba (ex.: chip do Planejamento): entra no topo da aba Hoje
  if (giroAberto && !Object.values(listas).some(l => l.some(t => t.id === giroAberto))) {
    const r = await api('/api/topicos/' + giroAberto).catch(() => null);
    if (r) { d.hoje_itens.unshift(r.topico); abaHoje = 'hoje'; }
  } else if (giroAberto) abaHoje = Object.keys(listas).find(k => listas[k].some(t => t.id === giroAberto));
  const a30 = d.acerto_30d;
  main.innerHTML = `
    <div class="top"><div><div class="eyebrow">${DIAS[hj.getDay()]} · ${hj.getDate()} ${MESES[hj.getMonth()]}</div><h1>Giros</h1></div><span class="sp"></span>
      ${segmento('abaHoje', [['hoje', `Hoje · ${d.hoje_itens.length}`], ['vencidos', `Vencidos · ${d.vencidos.length}`], ['amanha', 'Amanhã']], abaHoje, v => { abaHoje = v; document.querySelectorAll('#abaHoje span').forEach(s => s.classList.toggle('on', s.dataset.v === v)); desenhar(true); })}</div>
    <div class="grid k4 mb">
      <div class="card pad kpi"><div class="v num">${pct(d.acerto_geral, 1)}</div><div class="l">acerto geral</div></div>
      <div class="card pad kpi"><div class="v num">${pct(a30.ult10_acerto, 1)}</div><div class="l">últimos 10 simulados do curso</div></div>
      <div class="card pad kpi"><div class="v num" id="kVenc">${d.vencidos.length + d.hoje_itens.length}</div><div class="l">giros vencidos</div></div>
      <div class="card pad kpi"><div class="v num">${hhmm(d.segundos_semana)}</div><div class="l">estudado em 7 dias</div></div>
    </div>
    <div class="card giros" id="lista"></div>
    ${d.livres && d.livres.length ? `<div class="card pad lx-lig" id="livres" style="margin-top:16px"><div class="lbl">Estudo livre · 7 dias · ${d.livres.length}</div>
      ${d.livres.map(t => `<a class="gl-i" href="#matriz/t:${t.id}" title="leitura, gravação ou cards cobriram o texto do tópico: conta como giro">
        <span class="gl-p">✓</span><span class="gl-n">${esc(t.titulo)}</span>
        <span class="gl-d num">giro ${dataBR(t.livre)} · próximo ${dataBR(t.previsto)}</span></a>`).join('')}</div>` : ''}`;

  function linha(t) {
    const s = estadoSessao(), rodando = s && s.topico === t.id;
    return `<div class="gr ${giroAberto === t.id ? 'aberto' : ''}" data-id="${t.id}">
      <div class="cab"><span class="play ${rodando ? 'on' : ''}">${rodando ? '●' : '▶'}</span>
        <span class="tt">${esc(t.titulo)}</span><span class="ob sub">${esc(t.obra || '—')}${t.capitulo ? ' · ' + esc(t.capitulo) : ''}</span>
        <span class="r num">${t.giro_total + 1}</span>
        <span class="r num ${t.previsto < d.hoje ? 'late' : ''}">${t.previsto === d.hoje ? 'hoje' : dataBR(t.previsto)}</span>
        <span>${barra(t.acerto)}</span><span class="r num sub">${t.recall != null ? 'recall ' + pct(t.recall) : ''}</span></div>
      <div class="corpo"><div class="in"></div></div></div>`;
  }
  function desenhar(animar) {
    const itens = listas[abaHoje];
    const el = $('#lista');
    el.innerHTML = itens.length ? `<div class="gr-h"><span></span><span>Tópico</span><span class="ob">Obra</span><span class="r">Giro</span><span class="r">Previsto</span><span>Acerto</span><span class="r">Recall</span></div>
      ${itens.map(linha).join('')}` : '<div class="vazio">nada aqui</div>';
    if (animar) el.querySelectorAll('.gr').forEach((g, i) => { g.style.animationDelay = Math.min(i, 12) * 18 + 'ms'; g.classList.add('entra'); });
    el.querySelectorAll('.gr .cab').forEach(c => c.onclick = () => alternar(+c.parentNode.dataset.id));
    if (giroAberto) { const g = el.querySelector(`.gr[data-id="${giroAberto}"]`); if (g) { montarPainel(g); setTimeout(() => g.scrollIntoView({block: 'nearest', behavior: 'smooth'}), 60); } }
  }
  function alternar(id) {
    const ant = giroAberto && $(`#lista .gr[data-id="${giroAberto}"]`);
    if (ant) ant.classList.remove('aberto');
    giroAberto = giroAberto === id ? null : id;
    history.replaceState(null, '', giroAberto ? '#sessao/' + giroAberto : '#hoje');
    if (giroAberto) { const g = $(`#lista .gr[data-id="${id}"]`); montarPainel(g); requestAnimationFrame(() => g.classList.add('aberto')); }
  }
  function montarPainel(g) {
    const t = Object.values(listas).flat().find(x => x.id === +g.dataset.id);
    let s = estadoSessao(); if (s && s.topico !== t.id) s = null;
    let recall = null, aval = null;
    const box = g.querySelector('.in');
    box.innerHTML = `<div class="painel">
      <div class="esq">
        <div class="clock num">${relogio(s ? segundosSessao(s) : 0)}</div>
        <div class="row"><button class="btn w" data-a="tempo">${!s ? '▶ Iniciar' : s.rodando_desde ? '❚❚ Pausar' : '▶ Retomar'}</button>
          <button class="btn" data-a="ler">Tópico</button><button class="btn" data-a="revisar">Revisar</button></div>
        <div class="meta"><span>Acerto <b>${pct(t.acerto)}</b> · ${t.n || 0} resp.</span>${t.esperado != null ? `<span>Turma <b>${pct(t.p_turma)}</b> · previsto <b>${pct(t.esperado)}</b>${motivoTag(t)}</span>` : ''}<span>Intervalo <b>${t.intervalo} d</b></span>
          <span>Último giro <b>${dataBR(t.ultimo_total)}</b>${t.recall != null ? ` · recall <b>${pct(t.recall)}</b>` : ''}</span></div>
      </div>
      <div class="dir">
        <div class="lbl">Recall</div><div class="opc" data-g="recall">${RECALL.map(([v, r]) => `<button data-v="${v}">${r}</button>`).join('')}</div>
        <div class="lbl">Giro</div><div class="opc" data-g="aval">${AVAL.map(([v, r]) => `<button data-v="${v}">${r}</button>`).join('')}</div>
        <button class="btn w concluir" data-a="concluir" disabled>✓ Concluir giro</button>
      </div><div class="gl"></div></div>`;
    gravacoesNoPainel(box, t);
    api(`/api/topicos/${t.id}/recall-sugerido`).then(rc => sugerirRecall(box, rc)).catch(() => {});
    const clock = box.querySelector('.clock');
    clearInterval(timer);
    timer = setInterval(() => { if (!document.body.contains(clock)) return clearInterval(timer); const st = estadoSessao(); if (st && st.topico === t.id) clock.textContent = relogio(segundosSessao(st)); }, 1000);
    const iniciar = async () => {
      const outra = estadoSessao();
      if (outra && outra.topico !== t.id) await post(`/api/sessoes/${outra.id}/fim`, {segundos: segundosSessao(outra), concluir_giro: false}).catch(() => {});
      const r = await post('/api/sessoes', {topico: t.id});
      s = {id: r.id, topico: t.id, acumulado: 0, rodando_desde: Date.now()};
      gravarSessao(s);
      document.querySelectorAll('#lista .play.on').forEach(p => { p.classList.remove('on'); p.textContent = '▶'; });
      const pl = g.querySelector('.play'); pl.classList.add('on'); pl.textContent = '●';
      return s;
    };
    box.querySelectorAll('.opc').forEach(o => o.querySelectorAll('button').forEach(b => b.onclick = () => {
      o.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b));
      if (o.dataset.g === 'recall') recall = +b.dataset.v; else aval = b.dataset.v;
      box.querySelector('.concluir').disabled = !(recall && aval);
    }));
    box.querySelectorAll('[data-a]').forEach(b => b.onclick = async e => {
      e.stopPropagation();
      const a = b.dataset.a;
      if (a === 'tempo') {
        if (!s) { await iniciar(); b.textContent = '❚❚ Pausar'; return; }
        const st = estadoSessao();
        if (st.rodando_desde) { st.acumulado = segundosSessao(st); st.rodando_desde = null; b.textContent = '▶ Retomar'; }
        else { st.rodando_desde = Date.now(); b.textContent = '❚❚ Pausar'; }
        gravarSessao(st);
      } else if (a === 'ler') location.hash = '#matriz/t:' + t.id;
      else if (a === 'praticar') praticar(t, n => {  // ao fechar a gaveta: atualiza o acerto mostrado na linha
        if (!n) return;
        api('/api/topicos/' + t.id).then(r => { Object.assign(t, r.topico); g.querySelector('.cab span:nth-child(6)').innerHTML = barra(t.acerto);
          const m = box.querySelector('.meta span'); if (m) m.innerHTML = `Acerto <b>${pct(t.acerto)}</b> · ${t.n || 0} resp.`; }).catch(() => {});
      });
      else if (a === 'revisar') revisarTopico(t, rc => sugerirRecall(box, rc, true));
      else if (a === 'concluir') {
        b.disabled = true;
        const st = s ? estadoSessao() : await iniciar();  // concluir sem cronômetro: giro com 0 min
        await post(`/api/sessoes/${st.id}/fim`, {segundos: segundosSessao(st), concluir_giro: true, recall, avaliacao: aval})
          .catch(err => { b.disabled = false; toast(err.message); throw err; });
        gravarSessao(null); clearInterval(timer);
        const r = await api('/api/topicos/' + t.id).catch(() => null);
        toast(r ? `Giro registrado · próximo ${dataBR(r.topico.previsto)} (${r.topico.intervalo} d)` : 'Giro registrado');
        // a linha sai da lista com animação; os números do topo se atualizam
        giroAberto = null; history.replaceState(null, '', '#hoje');
        g.classList.add('sai');
        setTimeout(() => { Object.keys(listas).forEach(k => listas[k] = listas[k].filter(x => x.id !== t.id)); g.remove();
          const kv = $('#kVenc'); if (kv) kv.textContent = Math.max(0, +kv.textContent - (t.vencido ? 1 : 0));
          document.querySelectorAll('#abaHoje span').forEach(sp => { const n = {hoje: listas.hoje.length, vencidos: listas.vencidos.length}[sp.dataset.v];
            if (n != null) sp.textContent = sp.textContent.replace(/\d+$/, n); }); }, 320);
      }
    });
  }
  desenhar();
}

// recall sugerido pela familiaridade média das revisões de hoje: pré-seleciona (o usuário confirma ao concluir)
function sugerirRecall(box, rc, forcar) {
  if (!rc || rc.recall == null || !document.body.contains(box)) return;
  const grupo = box.querySelector('.opc[data-g="recall"]');
  if (!grupo || (!forcar && grupo.querySelector('.on'))) return;
  const b = grupo.querySelector(`button[data-v="${rc.recall}"]`);
  if (!b) return;
  b.click();
  grupo.querySelectorAll('button').forEach(x => x.classList.toggle('sug', x === b));
  b.title = `sugerido pela revisão de hoje: ${rc.n} cards · familiaridade ${pct(rc.media)}`;
}

// ---------------------------------------------------------------- Revisão em cards (R5): SP · áudio · IA intercalados
const NOTAS = [[1, 'Não lembro'], [2, 'Difícil'], [3, 'Bom'], [4, 'Fácil']];
const NOTA_PCT = {1: 0.2, 2: 0.5, 3: 0.8, 4: 1};
const tagCard = tp => tp === 'AUDIO' ? '<span class="tag au">Áudio</span>' : tag(tp);
// t: tópico do giro ({id, titulo}) ou trecho da bibliografia ({url, ref, titulo, id = tópico de onde veio, se houver})
async function revisarTopico(t, aoFechar) {
  if ($('#drawer').classList.contains('pratica')) return;
  document.activeElement?.blur();
  $('#drawer').classList.add('on', 'pratica');
  $('#dc').innerHTML = '<div class="vazio">montando a revisão…</div>';
  const notas = [];
  let d, i = 0, marcada = null, corr = null, verso = null, t0 = Date.now(), recall = null, fimSessao = false;
  aoFecharGaveta = () => { $('#drawer').classList.remove('pratica'); document.removeEventListener('keydown', teclas); aoFechar(recall); };
  try { d = await api(t.url || `/api/topicos/${t.id}/revisao?n=15`); } catch (e) { $('#dc').innerHTML = `<div class="vazio">${esc(e.message)}</div>`; return; }
  recall = d.recall;
  if (!d.cards.length) { $('#dc').innerHTML = `<div class="pr-fim"><div class="eyebrow">${esc(t.titulo)}</div><p class="sub">Nenhum card aqui ainda.</p></div>`; return; }
  const alts = (q, cls, coment) => (Object.keys(q.alternativas).length ? Object.keys(q.alternativas) : ['A', 'B', 'C', 'D', 'E'])
    .map(l => `<div class="alt ${cls(l)}" data-l="${l}"><span class="l">${l}</span><span>${esc(q.alternativas[l] || '')}${coment && coment[l] ? `<span class="com">${esc(coment[l])}</span>` : ''}</span></div>`).join('');
  const notasHtml = () => `<div class="notas">${NOTAS.map(([v, r]) => `<button class="btn nota n${v}" data-nota="${v}"><b class="num">${v}</b>${r}</button>`).join('')}</div>`;
  function desenhar(entrar) {
    const c = d.cards[i];
    let corpo = '', acoes = '';
    if (c.tipo !== 'AUDIO') {
      const q = c.questao, gab = corr && (corr.gabarito || '').toUpperCase();
      const cls = l => !corr ? (marcada === l ? 'sel' : '') : l === gab ? 'certa' : l === marcada ? 'errada' : '';
      corpo = `<p class="enun">${esc(q.enunciado)}</p>${alts(q, cls, corr && corr.comentarios)}
        ${corr ? `${corr.comentario && !Object.keys(corr.comentarios || {}).length ? `<p class="sub" style="white-space:pre-wrap;margin-top:12px">${esc(corr.comentario)}</p>` : ''}
          ${corr.referencia ? `<p class="sub">${esc(corr.referencia)}</p>` : ''}<div class="ouv"></div>` : ''}`;
      acoes = corr ? notasHtml() : `<div class="pr-acoes"><span class="sub">A–E · Enter</span><span class="sp"></span><button class="btn pri" id="rConf" ${marcada ? '' : 'disabled'}>Confirmar</button></div>`;
    } else {
      const a = c.audio;
      const frente = a.frente_tipo === 'questao' && a.questao
        ? `<p class="enun">${esc(a.questao.enunciado)}</p>${alts(a.questao, l => verso && verso.gabarito && l === (verso.gabarito.gabarito || '').toUpperCase() ? 'certa' : '')}`
        : a.frente_tipo === 'lacuna' ? `<p class="enun lac">${esc(a.frente)}</p>` : `<p class="enun">${esc(a.frente)}</p>`;
      corpo = `<div class="sub au-meta">${esc(a.nome.replace(/\.[^.]+$/, ''))} · ${mmss(a.inicio)}–${mmss(a.fim)}</div>${frente}
        ${verso ? `<div class="verso"><div class="lbl">Gravação</div><p>${esc(verso.texto || '')}</p>
          ${verso.passagem ? `<div class="lbl">${esc(verso.passagem.obra)} · p. ${esc(verso.passagem.rotulo || verso.passagem.pagina)}</div><p class="liv">${esc(verso.passagem.texto)}</p>` : ''}</div>` : ''}`;
      acoes = `<div class="pr-acoes"><button class="btn" id="rOuvir">▶ Ouvir</button><span class="sp"></span>${verso ? '' : '<button class="btn pri" id="rVerso">Mostrar verso</button>'}</div>${verso ? notasHtml() : ''}`;
    }
    $('#dc').innerHTML = `
      <div class="pr-top"><div class="eyebrow">${esc(t.titulo)} · revisão</div>
        <div class="pr-prog">${d.cards.map((x, k) => `<i class="${notas[k] ? 'n' + notas[k] : k === i ? 'cur' : ''}"></i>`).join('')}</div></div>
      <div class="card-q ${entrar ? 'entra' : ''}">
        <div class="eyebrow">${tagCard(c.tipo)} &nbsp; ${c.tipo === 'AUDIO' ? '' : esc(c.ref)}${c.motivo !== 'novo' ? ` · <span class="mot">${esc(c.motivo)}</span>` : ''}</div>
        ${corpo}${acoes}</div>`;
    if (c.tipo !== 'AUDIO') {
      if (!corr) $('#dc').querySelectorAll('.alt').forEach(el => el.onclick = () => { marcada = el.dataset.l; desenhar(); });
      if ($('#rConf')) $('#rConf').onclick = confirmar;
      if (corr) ouvirTrechos($('#dc .ouv'), c.ref);
    } else {
      $('#rOuvir').onclick = () => tocar(c.audio.gid, c.audio.nome.replace(/\.[^.]+$/, ''), c.audio.inicio, c.audio.fim);
      if ($('#rVerso')) $('#rVerso').onclick = mostrarVerso;
    }
    $('#dc').querySelectorAll('[data-nota]').forEach(b => b.onclick = () => avaliar(+b.dataset.nota));
  }
  async function confirmar() {
    const c = d.cards[i];
    if (!marcada || corr) return;
    const r = await post('/api/respostas', {tipo: 'revisao_card', ref: t.ref || 'T' + t.id, modo: 'revisao', sessao: d.sessao,
      respostas: [{questao: c.ref, resposta: marcada, tempo_s: Math.round((Date.now() - t0) / 1000)}]});
    corr = r.correcao[0];
    desenhar();
  }
  async function mostrarVerso() { verso = await api(`/api/cards/${d.cards[i].card}/verso`); desenhar(); }
  async function avaliar(nota) {
    const c = d.cards[i];
    if (notas[i]) return;
    notas[i] = nota;
    const r = await post(`/api/cards/${c.card}/revisar`, {nota, segundos: Math.round((Date.now() - t0) / 1000), sessao: d.sessao, topico: t.id || null})
      .catch(e => { notas[i] = null; toast(e.message); throw e; });
    recall = r.recall;
    if (i < d.cards.length - 1) { i++; marcada = null; corr = null; verso = null; t0 = Date.now(); desenhar(true); } else fim();
  }
  function fim() {
    fimSessao = true;
    const ns = notas.filter(Boolean), med = ns.reduce((a, v) => a + NOTA_PCT[v], 0) / ns.length;
    const cont = v => ns.filter(x => x === v).length;
    $('#dc').innerHTML = `<div class="pr-fim entra"><div class="eyebrow">${esc(t.titulo)} · revisão</div>
      <div class="pr-res num">${pct(med)}</div><div class="sub">familiaridade · ${ns.length} cards</div>
      <div class="dist">${NOTAS.map(([v, r]) => `<span class="n${v}"><b class="num">${cont(v)}</b>${r}</span>`).join('')}</div>
      ${recall && recall.recall != null ? `<p class="sub">Recall sugerido para o giro: <b>${pct(recall.recall)}</b></p>` : ''}
      <div class="pr-acoes"><button class="btn" id="rFech">Fechar</button><span class="sp"></span><button class="btn pri" id="rMais">Mais 15</button></div></div>`;
    $('#rFech').onclick = fecharDrawer;
    $('#rMais').onclick = () => { aoFecharGaveta = null; $('#drawer').classList.remove('on', 'pratica'); document.removeEventListener('keydown', teclas); revisarTopico(t, aoFechar); };
  }
  const teclas = e => {
    if (!$('#drawer').classList.contains('pratica')) return document.removeEventListener('keydown', teclas);
    if (e.target.tagName === 'TEXTAREA' || fimSessao) return;
    const c = d.cards[i], k = e.key.toUpperCase();
    if (e.key === 'Enter') e.preventDefault();
    if ('1234'.includes(e.key) && e.key.length === 1 && $('#dc [data-nota]')) avaliar(+e.key);
    else if (c.tipo !== 'AUDIO' && !corr && k.length === 1 && 'ABCDE'.includes(k)) { marcada = k; desenhar(); }
    else if (e.key === 'Enter' && c.tipo !== 'AUDIO' && !corr) confirmar();
    else if (e.key === 'Enter' && c.tipo === 'AUDIO' && !verso) mostrarVerso();
  };
  document.addEventListener('keydown', teclas);
  desenhar(true);
}

// ---------------------------------------------------------------- Prática em lote (gaveta, um card por vez)
async function praticar(t, aoFechar) {
  if ($('#drawer').classList.contains('pratica')) return;
  document.activeElement?.blur();  // Enter não pode "clicar" de novo no botão que abriu a prática
  const feitas = [], resultado = [];
  let lote = [], qs = {}, i = 0, sessao = null, marcada = null, corr = null, t0 = 0, ini = 0, noFim = false;
  $('#drawer').classList.add('on', 'pratica');
  aoFecharGaveta = () => { $('#drawer').classList.remove('pratica'); aoFechar(resultado.length); };
  async function novoLote() {
    $('#dc').innerHTML = '<div class="vazio">sorteando questões…</div>';
    const r = await api(`/api/topicos/${t.id}/pratica?n=10&excluir=${feitas.join(',')}`);
    lote = r.questoes; i = 0; ini = resultado.length; noFim = false;
    if (!lote.length) { fim(true); return; }
    const d = await api('/api/resolver?ids=' + lote.map(q => q.id).join(','));
    d.questoes.forEach(q => qs[q.id] = q);
    lote = lote.filter(q => qs[q.id]);
    mostrar();
  }
  const MOTIVO = {errada: 'errada antes', nova: 'nova', certa: ''};
  function mostrar() {
    const p = lote[i], q = qs[p.id];
    marcada = null; corr = null; t0 = Date.now();
    desenharCard(p, q, true);
  }
  function desenharCard(p, q, entrar) {
    const letras = Object.keys(q.alternativas).length ? Object.keys(q.alternativas) : ['A', 'B', 'C', 'D', 'E'];
    const gab = corr && (corr.gabarito || '').toUpperCase();
    const cls = l => !corr ? (marcada === l ? 'sel' : '') : l === gab ? 'certa' : l === marcada ? 'errada' : '';
    $('#dc').innerHTML = `
      <div class="pr-top"><div class="eyebrow">${esc(t.titulo)}</div>
        <div class="pr-prog">${lote.map((x, k) => `<i class="${resultado[ini + k] ? (resultado[ini + k].ok ? 'ok' : 'x') : k === i ? 'cur' : ''}"></i>`).join('')}</div></div>
      <div class="card-q ${entrar ? 'entra' : ''}">
        <div class="eyebrow">${tag(q.origem)} &nbsp; ${esc(q.id)}${MOTIVO[p.motivo] ? ` · <span class="mot">${MOTIVO[p.motivo]}</span>` : ''}</div>
        <p class="enun">${esc(q.enunciado)}</p>
        ${letras.map(l => `<div class="alt ${cls(l)}" data-l="${l}"><span class="l">${l}</span><span>${esc(q.alternativas[l] || '')}${corr && corr.comentarios && corr.comentarios[l] ? `<span class="com">${esc(corr.comentarios[l])}</span>` : ''}</span></div>`).join('')}
        ${corr ? `${corr.comentario && !Object.keys(corr.comentarios || {}).length ? `<p class="sub" style="white-space:pre-wrap;margin-top:12px">${esc(corr.comentario)}</p>` : ''}
          ${corr.referencia ? `<p class="sub">${esc(corr.referencia)}</p>` : ''}<div class="ouv"></div>` : ''}
        <div class="pr-acoes">${corr ? `<button class="btn sm" id="pCont">Contestar</button>` : '<span class="sub">A–E · Enter</span>'}<span class="sp"></span>
          ${corr ? `<button class="btn pri" id="pProx">${i < lote.length - 1 ? 'Próxima →' : 'Ver resultado'}</button>` : `<button class="btn pri" id="pConf" ${marcada ? '' : 'disabled'}>Confirmar</button>`}</div>
      </div>`;
    if (corr) ouvirTrechos($('#dc .ouv'), q.id);
    if (!corr) $('#dc').querySelectorAll('.alt').forEach(a => a.onclick = () => { marcada = a.dataset.l; desenharCard(p, q); });
    if ($('#pConf')) $('#pConf').onclick = confirmar;
    if ($('#pProx')) $('#pProx').onclick = proxima;
    if ($('#pCont')) $('#pCont').onclick = () => contestarInline(q.id);
  }
  async function confirmar() {
    if (!marcada || corr) return;
    const p = lote[i], q = qs[p.id];
    const r = await post('/api/respostas', {tipo: 'pratica', ref: 'T' + t.id, modo: 'pratica', sessao,
      respostas: [{questao: q.id, resposta: marcada, tempo_s: Math.round((Date.now() - t0) / 1000)}]});
    sessao = r.sessao; corr = r.correcao[0];
    feitas.push(q.id); resultado.push({id: q.id, ok: corr.acerto >= 1});
    desenharCard(p, q);
  }
  function proxima() { if (i < lote.length - 1) { i++; mostrar(); } else fim(false); }
  function contestarInline(id) {
    const box = $('#dc .pr-acoes');
    box.outerHTML = `<div class="pr-cont"><textarea id="txtCont" rows="3" placeholder="Por que a questão não é válida?"></textarea>
      <div class="pr-acoes"><span class="sp"></span><button class="btn sm" id="pCanc">Cancelar</button><button class="btn sm pri" id="pEnv">Enviar</button></div></div>`;
    $('#txtCont').focus();
    $('#pCanc').onclick = () => desenharCard(lote[i], qs[lote[i].id]);
    $('#pEnv').onclick = async () => { const tx = $('#txtCont').value.trim(); if (!tx) return;
      await post(`/api/questao/${encodeURIComponent(id)}/contestar`, {texto: tx}); toast('Contestada · fora do cálculo'); desenharCard(lote[i], qs[lote[i].id]); };
  }
  function fim(acabou) {
    noFim = true;
    const ok = resultado.filter(r => r.ok).length;
    $('#dc').innerHTML = `<div class="pr-fim entra">
      <div class="eyebrow">${esc(t.titulo)}</div>
      <div class="pr-res num">${resultado.length ? pct(ok / resultado.length) : '—'}</div>
      <div class="sub">${ok} de ${resultado.length} nesta prática</div>
      <div class="pr-dots">${resultado.map(r => `<span class="dot ${r.ok ? 'ok' : 'x'}" data-q="${r.id}" title="${r.id}">${r.ok ? '✓' : '✕'}</span>`).join('')}</div>
      ${acabou ? '<p class="sub">Não há mais questões deste tópico.</p>' : ''}
      <div class="pr-acoes"><button class="btn" id="pFech">Fechar</button><span class="sp"></span>${acabou ? '' : '<button class="btn pri" id="pMais">Mais 10</button>'}</div></div>`;
    $('#pFech').onclick = fecharDrawer;
    if ($('#pMais')) $('#pMais').onclick = novoLote;
    $('#dc').querySelectorAll('.pr-dots .dot').forEach(dd => dd.onclick = () => { aoFecharGaveta = null; mostrarCorrecao(dd.dataset.q); });
  }
  const teclas = e => {
    if (!$('#drawer').classList.contains('pratica')) return document.removeEventListener('keydown', teclas);
    if (e.target.tagName === 'TEXTAREA' || noFim) return;
    if (e.key === 'Enter') e.preventDefault();
    const k = e.key.toUpperCase();
    if (!corr && lote[i] && k.length === 1 && 'ABCDE'.includes(k)) { marcada = k; desenharCard(lote[i], qs[lote[i].id]); }
    else if (e.key === 'Enter' || e.key === 'ArrowRight') { if (!corr && e.key === 'Enter') confirmar(); else if (corr) proxima(); }
  };
  document.addEventListener('keydown', teclas);
  novoLote();
}

// ---------------------------------------------------------------- Gravações do tópico
// Ouvir para testar: a transcrição fica escondida até você pedir; clicar num trecho leva o áudio até ele.
const mmss = s => { if (s == null) return ''; s = Math.round(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), ss = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`; };
const VINC = {mapa_mental: 'mapa mental', revisao: 'revisão', obra: 'obra'};
// Tocador fixo no rodapé: continua tocando ao trocar de tela; velocidade e posição de cada gravação ficam guardadas.
const VELS = [1, 1.25, 1.5, 1.75, 2, 0.75];
const toc = {gid: null, nome: '', tr: null};
function tocadorEl() {
  let el = $('#tocador');
  if (el) return el;
  el = document.createElement('div');
  el.id = 'tocador'; el.hidden = true;
  el.innerHTML = `<div class="tc-tr" hidden></div>
    <input type="range" class="tc-bar" min="0" max="1000" value="0" aria-label="Posição">
    <div class="tc-row">
      <div class="tc-nm"><b></b><span class="tc-t num"></span></div>
      <button class="tc-b" data-c="v15" title="Voltar 15 s">↺15</button>
      <button class="tc-b tc-pp" data-c="pp" title="Tocar / pausar">▶</button>
      <button class="tc-b" data-c="a15" title="Avançar 15 s">15↻</button>
      <button class="tc-b tc-vel num" data-c="vel" title="Velocidade">1×</button>
      <button class="tc-b" data-c="tx" title="Transcrição">T</button>
      <button class="tc-b" data-c="x" title="Fechar">×</button>
    </div><audio preload="metadata"></audio>`;
  document.body.appendChild(el);
  const au = el.querySelector('audio'), bar = el.querySelector('.tc-bar'), pp = el.querySelector('.tc-pp');
  const vel = () => +(localStorage.getItem('vel') || 1);
  const pintar = () => {
    pp.textContent = au.paused ? '▶' : '❚❚';
    el.querySelector('.tc-vel').textContent = String(vel()).replace('.', ',') + '×';
    const d = au.duration || 0;
    el.querySelector('.tc-t').textContent = `${mmss(au.currentTime)} / ${mmss(d)}`;
    if (!bar.matches(':active')) bar.value = d ? au.currentTime / d * 1000 : 0;
    document.querySelectorAll('.gl-i').forEach(b => b.classList.toggle('on', +b.dataset.g === toc.gid));
    document.querySelectorAll('.gl-i .gl-p').forEach(p => p.textContent = +p.parentNode.dataset.g === toc.gid && !au.paused ? '❚❚' : '▶');
  };
  au.addEventListener('timeupdate', () => {
    if (toc.fim != null && au.currentTime >= toc.fim) { au.pause(); toc.fim = null; }
    pintar();
    if (toc.gid && au.currentTime > 5) localStorage.setItem('pos:' + toc.gid, Math.floor(au.currentTime));
    const tr = el.querySelector('.tc-tr');
    if (!tr.hidden) { const segs = tr.querySelectorAll('.tseg'); let atual = null;
      segs.forEach(sg => { const on = au.currentTime >= +sg.dataset.t && au.currentTime < +sg.dataset.f; sg.classList.toggle('agora', on); if (on) atual = sg; });
      if (atual && tr.dataset.seguir !== '0') atual.scrollIntoView({block: 'nearest'}); }
  });
  ['play', 'pause', 'loadedmetadata', 'ratechange'].forEach(ev => au.addEventListener(ev, pintar));
  au.addEventListener('ended', () => localStorage.removeItem('pos:' + toc.gid));
  bar.oninput = () => { if (au.duration) au.currentTime = bar.value / 1000 * au.duration; };
  el.querySelector('.tc-row').onclick = async e => {
    const c = e.target.dataset.c; if (!c) return;
    if (c === 'pp') au.paused ? au.play() : au.pause();
    else if (c === 'v15') au.currentTime = Math.max(0, au.currentTime - 15);
    else if (c === 'a15') au.currentTime = Math.min(au.duration || 1e9, au.currentTime + 15);
    else if (c === 'vel') { const v = VELS[(VELS.indexOf(vel()) + 1) % VELS.length]; localStorage.setItem('vel', v); au.playbackRate = v; }
    else if (c === 'tx') transcricaoTocador();
    else if (c === 'x') { au.pause(); el.hidden = true; document.body.classList.remove('com-tocador'); toc.gid = null; pintar(); }
  };
  if ('mediaSession' in navigator) {
    const ms = navigator.mediaSession;
    ms.setActionHandler('play', () => au.play()); ms.setActionHandler('pause', () => au.pause());
    ms.setActionHandler('seekbackward', () => au.currentTime = Math.max(0, au.currentTime - 15));
    ms.setActionHandler('seekforward', () => au.currentTime += 15);
    try { ms.setActionHandler('seekto', d => au.currentTime = d.seekTime); } catch (e) {}
  }
  toc.pintar = pintar;
  return el;
}
// ini/fim: toca só um trecho (card de áudio, "ouvir o trecho"): começa em ini e pausa em fim
function tocar(gid, nome, ini = null, fim = null) {
  const el = tocadorEl(), au = el.querySelector('audio');
  toc.fim = fim;
  if (toc.gid === gid) { if (ini != null) { au.currentTime = ini; au.play(); } else au.paused ? au.play() : au.pause(); return; }
  toc.gid = gid; toc.nome = nome; toc.tr = null;
  el.querySelector('.tc-nm b').textContent = nome;
  const tr = el.querySelector('.tc-tr'); tr.hidden = true; tr.innerHTML = '';
  au.src = `/api/gravacoes/${gid}/audio`;
  const pos = ini != null ? ini : +(localStorage.getItem('pos:' + gid) || 0);
  au.addEventListener('loadedmetadata', () => { if (ini != null || (pos && pos < au.duration - 10)) au.currentTime = pos; au.playbackRate = +(localStorage.getItem('vel') || 1); }, {once: true});
  au.play().catch(() => {});
  el.hidden = false; document.body.classList.add('com-tocador');
  if ('mediaSession' in navigator) navigator.mediaSession.metadata = new MediaMetadata({title: nome, artist: 'PSCPP · gravações'});
  toc.pintar();
}
// transcrição escondida até pedir (ouvir para testar); tocar num trecho leva o áudio até ele
async function transcricaoTocador() {
  const el = tocadorEl(), tr = el.querySelector('.tc-tr'), au = el.querySelector('audio');
  if (!tr.hidden) { tr.hidden = true; return; }
  if (!toc.tr) toc.tr = await api(`/api/gravacoes/${toc.gid}/transcricao`);
  tr.innerHTML = toc.tr.texto ? toc.tr.segmentos.map(sg => `<span class="tseg" data-t="${sg[0]}" data-f="${sg[1]}">${esc(sg[2])} </span>`).join('')
    : '<p class="sub">Ainda não transcrita. A plataforma transcreve em segundo plano; os tópicos da agenda vêm primeiro.</p>';
  tr.querySelectorAll('.tseg').forEach(sg => sg.onclick = () => { au.currentTime = +sg.dataset.t; au.play(); });
  tr.onscroll = () => { tr.dataset.seguir = '0'; clearTimeout(tr._t); tr._t = setTimeout(() => tr.dataset.seguir = '1', 4000); };
  tr.hidden = false;
}
// lista de gravações dentro do painel do giro
async function gravacoesNoPainel(box, t) {
  const alvo = box.querySelector('.gl'); if (!alvo) return;
  const d = await api(`/api/topicos/${t.id}/gravacoes`);
  const item = g => `<button class="gl-i ${toc.gid === g.id ? 'on' : ''}" data-g="${g.id}" data-n="${esc(g.nome.replace(/\.[^.]+$/, ''))}"><span class="gl-p">▶</span>
    <span class="gl-n">${esc(g.nome.replace(/\.[^.]+$/, ''))}</span><span class="gl-d num">${g.vinculo !== 'topico' ? (VINC[g.vinculo] || '') + ' · ' : ''}${mmss(g.duracao_s)}</span></button>`;
  const cob = d.topico.length ? await api(`/api/topicos/${t.id}/cobertura`).catch(() => null) : null;
  alvo.innerHTML = `<div class="lbl">Gravações${cob && cob.questoes ? ` <span class="gl-cob num" title="questões do tópico que as gravações do tópico cobrem: ${cob.cobertas} de ${cob.questoes}">cobrem ${pct(cob.pct)} das questões</span>` : ''}</div>${d.topico.map(item).join('') || '<div class="gl-v">nenhuma com o número deste tópico</div>'}
    ${d.obra.length ? `<details><summary>da obra ${esc(d.obra_codigo || '')} · ${d.obra.length}</summary>${d.obra.map(item).join('')}</details>` : ''}`;
  alvo.querySelectorAll('.gl-i').forEach(b => b.onclick = e => { e.stopPropagation(); tocar(+b.dataset.g, b.dataset.n); });
  if (toc.pintar) toc.pintar();
}

// ---------------------------------------------------------------- Planejamento
// Fila de giros vencidos projetada (60 dias) no ritmo atual ou simulado; lista completa do dia escolhido.
let planoCap = null, planoDia = 0;
const dm = iso => { const d = new Date(iso + 'T12:00'); return String(d.getDate()).padStart(2, '0') + '/' + String(d.getMonth() + 1).padStart(2, '0'); };
const hm = min => { min = Math.round(min); return min >= 60 ? `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, '0')}` : `${min} min`; };
async function telaPlano() {
  const d = await api('/api/planejamento' + (planoCap ? '?capacidade=' + planoCap : ''));
  $('#diasProva').textContent = d.dias_prova;
  if (planoDia > 13) planoDia = 0;
  const y0 = scrollY;
  const D = d.dias, ini = D[0].fila, fimF = D[D.length - 1].resta, delta = fimF - ini;
  main.innerHTML = `
    <div class="top"><div><h1>Planejamento</h1></div><span class="sp"></span>
      <div class="passo" title="Giros por dia na projeção (não altera nada gravado)">
        <button class="btn" id="capM">−</button><input id="capV" class="num" type="number" min="1" max="60" value="${d.capacidade}"><span class="sub">giros/dia</span><button class="btn" id="capP">+</button>
        ${d.simulacao ? `<a id="capR" class="sub">ritmo atual · ${d.capacidade_media}</a>` : ''}</div></div>
    <div class="grid k3 mb">
      <div class="card pad kpi"><div class="v num">${ini}</div><div class="l">giros vencidos hoje</div></div>
      <div class="card pad kpi"><div class="v num">${fimF} <span class="tend ${delta > 0 ? 'sobe' : 'desce'}">${delta > 0 ? '▲' : '▼'} ${Math.abs(delta)}</span></div><div class="l">na fila em ${D.length} dias</div></div>
      <div class="card pad kpi"><div class="v num">${d.zera_em ? dm(d.zera_em) : '—'}</div><div class="l">${d.zera_em ? 'fila zerada' : `não zera em ${D.length} dias`}</div></div>
    </div>
    <div class="card pad mb"><div class="ttl">Fila de giros vencidos · ${D.length} dias</div><div id="filaG"></div></div>
    <div class="card pad">
      <div class="dstrip">${D.slice(0, 14).map((x, k) => { const dt = new Date(x.dia + 'T12:00'); return `<button class="dp ${k === planoDia ? 'on' : ''}" data-k="${k}">
        <span>${k ? DIAS[dt.getDay()] : 'hoje'}</span><b class="num">${String(dt.getDate()).padStart(2, '0')}</b><small class="num">${x.feitos} · ${hm(x.minutos)}</small></button>`; }).join('')}</div>
      <div id="lista"></div></div>`;
  scrollTo(0, y0);
  grafFila(D);
  desenharDia(D);
  main.querySelectorAll('.dp').forEach(b => b.onclick = () => { planoDia = +b.dataset.k; main.querySelectorAll('.dp').forEach(x => x.classList.toggle('on', x === b)); grafFila(D); desenharDia(D); });
  const mudar = v => { planoCap = Math.max(1, Math.min(60, v)); if (planoCap === d.capacidade_media) planoCap = null; main.classList.add('esmaecido'); telaPlano().finally(() => main.classList.remove('esmaecido')); };
  $('#capM').onclick = () => mudar(d.capacidade - 1);
  $('#capP').onclick = () => mudar(d.capacidade + 1);
  $('#capV').onchange = e => mudar(+e.target.value || d.capacidade);
  if ($('#capR')) $('#capR').onclick = () => mudar(d.capacidade_media);
}

function grafFila(D) {
  const W = 1000, H = 170, L = 34, B = 22, max = Math.max(1, ...D.map(x => x.fila)), bw = (W - L) / D.length;
  const yv = v => H - B - (H - B - 8) * v / max, passo = Math.pow(10, Math.floor(Math.log10(max))) * (max / Math.pow(10, Math.floor(Math.log10(max))) > 5 ? 2 : 1);
  let g = '';
  for (let v = 0; v <= max; v += passo) g += `<line x1="${L}" x2="${W}" y1="${yv(v)}" y2="${yv(v)}" class="gl"/><text x="${L - 6}" y="${yv(v) + 4}" class="ax" text-anchor="end">${v}</text>`;
  D.forEach((x, k) => {
    const x0 = L + k * bw + 1, w = Math.max(1, bw - 2), sel = k === planoDia;
    g += `<g class="b ${k < 14 ? 'clic' : ''} ${sel ? 'sel' : ''}" data-k="${k}">
      <rect x="${L + k * bw}" y="0" width="${bw}" height="${H - B}" fill="transparent"/>
      <rect class="resta" x="${x0}" y="${yv(x.resta)}" width="${w}" height="${yv(0) - yv(x.resta)}"/>
      <rect class="feito" x="${x0}" y="${yv(x.fila)}" width="${w}" height="${Math.max(0, yv(x.resta) - yv(x.fila) - (x.resta ? 2 : 0))}" rx="2"/></g>`;
    if (k % 7 === 0) g += `<text x="${x0 + w / 2}" y="${H - 6}" class="ax" text-anchor="middle">${dm(x.dia)}</text>`;
  });
  $('#filaG').innerHTML = `<svg viewBox="0 0 ${W} ${H}" class="fila">${g}</svg>
    <div class="legend"><span><i style="background:var(--sea)"></i>giros do dia</span><span><i style="background:#c9d6e8"></i>ficam na fila</span></div>`;
  $('#filaG').querySelectorAll('.b').forEach(b => {
    const x = D[+b.dataset.k];
    dica(b, `<b>${dm(x.dia)}</b><br>${x.fila} vencidos · ${x.feitos} giros · ${x.resta} ficam`);
    if (b.classList.contains('clic')) b.onclick = () => main.querySelector(`.dp[data-k="${b.dataset.k}"]`).click();
  });
}

// motivo pela dificuldade da turma: lacuna (erra mais do que o previsto) ou difícil para todos
const motivoTag = t => t.motivo === 'lacuna' ? `<span class="mt lac" title="previsto ${pct(t.esperado)} · estimado ${pct(t.esperado - t.lacuna)}">lacuna</span>`
  : t.motivo === 'dificil' ? `<span class="mt dif" title="previsto ${pct(t.esperado)} para a sua habilidade">difícil</span>` : '';
function desenharDia(D) {
  const x = D[planoDia];
  const atraso = t => Math.round((new Date(x.dia) - new Date(t.desde)) / 864e5);
  $('#lista').innerHTML = `<div class="dl aparece">${x.itens.map(t => { const a = atraso(t); return `<a class="dl-i" href="#sessao/${t.id}">
      <i class="md md-${t.materia}"></i>
      <div class="dl-t"><b>${esc(t.titulo)}${motivoTag(t)}</b><span class="sub">${MATERIAS[t.materia] || 'sem matéria'} · giro ${t.giro}</span></div>
      <span class="dl-m ${a > 0 ? 'atr' : ''}">${a > 0 ? `${a} d de atraso` : 'no prazo'}</span>
      <span class="dl-m num" title="acerto nas questões">${pct(t.acerto)}</span>
      <span class="dl-m num" title="recall do último giro">${t.recall != null ? 'recall ' + pct(t.recall) : ''}</span>
      <span class="dl-m num">${t.minutos ? hm(t.minutos) : ''}</span></a>`; }).join('') || '<p class="sub">Nenhum giro neste dia.</p>'}</div>`;
}

// ---------------------------------------------------------------- Simulados
let filtroSim = 'todas';
async function telaSimulados() {
  const d = await api('/api/simulados?origem=' + filtroSim);
  const res = s => {
    const ult = s.tentativas[s.tentativas.length - 1];
    if (ult) return {v: ult.acertos / ult.n, data: ult.data};
    if (s.planilha) return {v: s.planilha.acertos / s.planilha.n, data: null};
    return null;
  };
  main.innerHTML = `
    <div class="top"><div><h1>Simulados</h1></div><span class="sp"></span>
      ${segmento('fSim', [['todas', 'Todos'], ['curso', 'Curso'], ['ia', 'IA']], filtroSim, v => { filtroSim = v; telaSimulados(); })}</div>
    <div class="card scroll"><table>
      <tr><th>Simulado</th><th>Origem</th><th>Conteúdo</th><th class="r">Questões</th><th class="r">Resultado</th><th class="r">Feito</th><th></th></tr>
      ${d.simulados.map(s => { const r = res(s); return `<tr class="clk" data-ref="${s.ref}"><td class="num">${s.ref}</td><td>${tag(s.origem)}</td>
        <td>${esc(s.conteudo)}</td><td class="r num">${s.n}</td><td>${r ? barra(r.v) : '<div class="r sub">—</div>'}</td>
        <td class="r num sub">${r ? (r.data ? dataBR(r.data) : 'planilha') : '—'}</td>
        <td class="r"><button class="btn sm ${r ? '' : 'pri'}">${r ? 'Refazer' : 'Resolver'}</button></td></tr>`; }).join('')}
    </table></div>`;
  main.querySelectorAll('tr[data-ref]').forEach(tr => tr.onclick = () => location.hash = `#resolver?ref=${tr.dataset.ref}&tipo=simulado&volta=%23simulados`);
}

// ---------------------------------------------------------------- Resolver (simulado, questões do tópico, refazer)
async function telaResolver(_, p) {
  const d = await api(p.ids ? `/api/resolver?ids=${p.ids}` : `/api/resolver?ref=${p.ref}`);
  const qs = d.questoes, resp = {}, tempo = {};
  let i = 0, entrou = Date.now(), t0 = Date.now(), corrigido = null;
  const volta = p.volta ? decodeURIComponent(p.volta) : '#simulados';
  const marcarTempo = () => { const q = qs[i]; tempo[q.id] = (tempo[q.id] || 0) + (Date.now() - entrou) / 1000; entrou = Date.now(); };
  const ir = k => { if (!corrigido) marcarTempo(); i = Math.max(0, Math.min(qs.length - 1, k)); desenhar(); };

  function desenhar() {
    const q = qs[i], c = corrigido && corrigido.correcao.find(x => x.questao === q.id);
    const letras = Object.keys(q.alternativas).length ? Object.keys(q.alternativas) : ['A', 'B', 'C', 'D', 'E'];
    const classe = l => !c ? (resp[q.id] === l ? 'sel' : '') : (l === (c.gabarito || '').toUpperCase() ? 'certa' : (l === c.resposta ? 'errada' : ''));
    main.innerHTML = `
      <div class="top"><div><div class="eyebrow"><a href="${volta}">← voltar</a> &nbsp; ${tag(q.origem)} &nbsp; ${esc(d.ref === 'avulsas' ? (p.ref || '') : d.ref)} · ${esc(q.obra || '')}${q.secao ? ' · ' + esc(q.secao) : ''}</div>
        <h1>Questão ${i + 1} <span class="sub" style="font-size:16px">/ ${qs.length}</span></h1></div><span class="sp"></span>
        ${corrigido ? `<span class="num" style="font-size:20px;font-weight:600">${corrigido.acertos}/${corrigido.total}</span>` : `<span class="num" id="cron" style="font-size:20px;font-weight:600">${relogio((Date.now() - t0) / 1000)}</span>`}</div>
      <div class="grid c21">
        <div class="card pad">
          <p class="enun">${esc(q.enunciado)}</p>
          ${letras.map(l => `<div class="alt ${classe(l)}" data-l="${l}"><span class="l">${l}</span><span>${esc(q.alternativas[l] || '')}${c && c.comentarios && c.comentarios[l] ? `<span class="com">${esc(c.comentarios[l])}</span>` : ''}</span></div>`).join('')}
          ${c ? `<div style="margin-top:14px">${c.comentario && !Object.keys(c.comentarios || {}).length ? `<p class="sub" style="white-space:pre-wrap">${esc(c.comentario)}</p>` : ''}
              <p class="sub">${esc(c.referencia || '')}</p><div class="ouv"></div></div>` : ''}
          <div style="display:flex;gap:10px;margin-top:16px;flex-wrap:wrap"><button class="btn" id="ant">←</button><button class="btn" id="prox">→</button>
            ${c ? `<button class="btn" id="contestar">Contestar</button>` : ''}<span class="sp"></span>
            ${corrigido ? `<a class="btn pri" href="${volta}">Concluir</a>` : `<button class="btn pri" id="submeter">Submeter</button>`}</div>
        </div>
        <div class="card pad" style="align-self:start"><div class="map num">${qs.map((x, k) => { const cc = corrigido && corrigido.correcao.find(y => y.questao === x.id);
          return `<span data-k="${k}" class="${k === i ? 'cur' : ''} ${cc && cc.acerto != null ? (cc.acerto ? 'ok' : 'x') : (resp[x.id] ? 'r' : '')}">${k + 1}</span>`; }).join('')}</div>
          <p class="sub" style="margin:12px 0 0">${Object.keys(resp).length}/${qs.length} respondidas</p></div>
      </div>`;
    if (c) ouvirTrechos(main.querySelector('.ouv'), q.id);
    main.querySelectorAll('.alt').forEach(a => a.onclick = () => { if (corrigido) return; resp[q.id] = a.dataset.l; desenhar(); });
    main.querySelectorAll('.map span').forEach(s => s.onclick = () => ir(+s.dataset.k));
    $('#ant').onclick = () => ir(i - 1);
    $('#prox').onclick = () => ir(i + 1);
    if ($('#contestar')) $('#contestar').onclick = () => contestar(q.id);
    if ($('#submeter')) $('#submeter').onclick = submeter;
  }
  async function submeter() {
    const faltam = qs.length - Object.keys(resp).length;
    if (faltam && !confirm(`${faltam} sem resposta. Submeter mesmo assim?`)) return;
    marcarTempo();
    corrigido = await post('/api/respostas', {tipo: p.tipo || 'simulado', ref: p.ref || d.ref, modo: 'prova',
      respostas: qs.map(q => ({questao: q.id, resposta: resp[q.id] || null, tempo_s: Math.round(tempo[q.id] || 0)}))});
    toast(`${corrigido.acertos}/${corrigido.total} · gravado${corrigido.em_branco ? ` · ${corrigido.em_branco} em branco não contam` : ''}`);
    i = 0; desenhar();
  }
  document.onkeydown = e => {
    if (!location.hash.startsWith('#resolver') || e.target.tagName === 'TEXTAREA') return;
    const k = e.key.toUpperCase();
    if ('ABCDE'.includes(k) && k.length === 1 && !corrigido) { resp[qs[i].id] = k; desenhar(); }
    else if (e.key === 'ArrowRight') ir(i + 1);
    else if (e.key === 'ArrowLeft') ir(i - 1);
  };
  clearInterval(timer);
  timer = setInterval(() => { const c = $('#cron'); if (c) c.textContent = relogio((Date.now() - t0) / 1000); else if (!location.hash.startsWith('#resolver')) clearInterval(timer); }, 1000);
  desenhar();
}

// ---------------------------------------------------------------- Desempenho (drill-down)
const fonteDes = 'curso';  // Desempenho mostra só as questões dos simulados do curso (IA fica de fora)
// Desempenho: só simulados. Modo 'bib' navega pelas obras (da mais cobrada para a menos); 'edital', pelas matérias.
let modoDes = localStorage.getItem('modoDes') || 'bib';
async function telaDesempenho(no, p) {
  no = no || 'geral';
  const d = await api(`/api/desempenho?no=${encodeURIComponent(no)}&fonte=${fonteDes}&modo=${modoDes}${p.pai ? '&pai=' + encodeURIComponent(p.pai) : ''}`);
  const velho = $('#tree') ? capturarDes() : null;
  const tipoTrans = !estadoDes || !velho ? 'novo' : estadoDes.no === no ? 'fonte'
    : d.caminho.length > estadoDes.prof ? 'desce' : d.caminho.length < estadoDes.prof ? 'sobe' : 'lado';
  estadoDes = {no, prof: d.caminho.length, fonte: fonteDes};
  const ir = (n, pai) => location.hash = '#desempenho/' + encodeURIComponent(n) + (pai ? '?pai=' + encodeURIComponent(pai) : '');
  const paiDe = n => n.startsWith('c:') && no.startsWith('e:') ? no : '';
  const suave = mediaMovel(d.serie, 5);
  // tendência: média móvel de agora contra a de 10 simulados atrás (pontos percentuais)
  const tend = suave.length > 10 ? (suave[suave.length - 1].m - suave[suave.length - 11].m) * 100 : null;
  const filhos = (d.filhos || []).filter(f => f.n);
  const perdidos = filhos.map(f => ({...f, pts: (f.peso || 0) * (1 - f.acerto) * 100})).filter(f => f.pts > 0)
    .sort((a, b) => b.pts - a.pts).slice(0, 10);
  const maxPts = Math.max(...perdidos.map(f => f.pts), 0.0001);
  const cab = {materia: 'Matéria', item: 'Item do edital', capitulo: 'Obra · capítulo', obra: 'Obra'}[d.tipo_filhos] || '';
  main.innerHTML = `
    <div class="top"><div><div class="crumb" style="margin:0 0 4px">${d.caminho.map((c, k) => k < d.caminho.length - 1 ? `<a data-no="${esc(c.no)}">${esc(c.rotulo)}</a><span class="s">›</span>` : '').join('')}</div>
      <h1>${esc(d.rotulo)}</h1></div><span class="sp"></span>
      ${segmento('fDes', [['bib', 'Bibliografia'], ['edital', 'Edital']], modoDes, v => { modoDes = v; localStorage.setItem('modoDes', v); history.replaceState(null, '', '#desempenho'); telaDesempenho('geral', {}); })}
</div>
    <div class="hero dz mb">
      <div class="big"><div class="v num" data-tw="acerto" data-val="${d.acerto ?? ''}" data-fmt="p1">${pct(d.acerto, 1)}</div><div class="l">acerto · ${d.n.toLocaleString('pt-BR')} respostas</div></div>
      <div class="st"><b class="num" data-tw="u15" data-val="${d.ultimas15 ?? ''}" data-fmt="p0">${pct(d.ultimas15)}</b><span>últimas 15</span></div>
      <div class="st"><b class="num ${tend == null ? '' : tend >= 0 ? 'up' : 'down'}">${tend == null ? '—' : (tend >= 0 ? '+' : '−') + Math.abs(tend).toFixed(1).replace('.', ',') + ' pp'}</b><span>10 simulados</span></div>
      ${no !== 'geral' ? `<div class="st"><b class="num" data-tw="peso" data-val="${d.peso ?? ''}" data-fmt="p1">${pct(d.peso, 1)}</b><span>da prova</span></div>` : ''}
      <div class="sp"></div>
    </div>
    ${filhos.length ? `<div class="grid c21 mb">
      <div class="card pad"><div class="ttl">Onde estão os pontos <span class="sub lg"><i class="lo"></i>abaixo de ${pct(d.acerto)} <i class="hi"></i>acima</span></div><div class="tree" id="tree"></div></div>
      <div class="card pad"><div class="ttl">Pontos perdidos / 100 questões</div>
        ${perdidos.map(f => `<div class="perd clk" data-no="${esc(f.no)}"><span class="nm">${esc(f.rotulo)}</span>
          <span class="br"><i data-w="${f.pts / maxPts * 100}" style="width:${(velho && velho.barras[f.no]) ?? 0}%"></i></span><b class="num">${f.pts.toFixed(2).replace('.', ',')}</b></div>`).join('') || '<div class="sub">—</div>'}</div>
    </div>` : ''}
    <div class="card pad mb"><div class="ttl">Evolução <span class="sub lg"><i class="ln"></i>média móvel ≥ 15 respostas <i class="dt"></i>simulado</span></div><div id="evo"></div></div>
    ${d.questoes ? `<div class="card scroll"><table><tr><th></th><th>Questão</th><th>Origem</th><th class="r">Marcou</th><th class="r">Gabarito</th><th class="r">Acertos</th><th class="r">Quando</th></tr>
      ${d.questoes.slice().reverse().map(q => `<tr class="clk" data-q="${q.id}"><td><span class="dot ${q.ultima.acerto >= 1 ? 'ok' : 'x'}">${q.ultima.acerto >= 1 ? '✓' : '✕'}</span></td>
        <td><div class="num">${q.id}</div><div class="sub" style="max-width:380px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${esc(q.inicio)}</div></td>
        <td>${tag(q.origem)}</td><td class="r">${esc(q.ultima.resposta || '—')}</td><td class="r">${esc(q.gabarito || '—')}</td>
        <td class="r num">${q.acertos}/${q.tentativas}</td><td class="r num">${q.ultima.origem === 'web' ? dataBR(q.ultima.data) : 'sim. ' + q.ultima.simulado}</td></tr>`).join('')}</table></div>`
    : filhos.length ? `<div class="card scroll mb"><table><tr><th>${cab}</th><th class="r">Questões</th><th class="r">Acerto</th><th class="r">Últimas 15</th><th class="r">Peso</th><th>Evolução</th></tr>
      ${filhos.map(f => `<tr class="clk" data-no="${esc(f.no)}"><td>${esc(f.rotulo)}</td><td class="r num">${f.n.toLocaleString('pt-BR')}</td>
        <td>${barra(f.acerto)}</td><td class="r num">${pct(f.ultimas15)}</td><td class="r num">${pct(f.peso, 1)}</td><td>${spark(f.spark)}</td></tr>`).join('')}</table></div>` : ''}
    ${no === 'geral' && modoDes === 'edital' ? '<div class="card pad"><div class="ttl">Matéria × últimos 24 simulados</div><div id="heat"></div></div>' : ''}`;
  main.querySelectorAll('.crumb a').forEach(a => a.onclick = () => ir(a.dataset.no));
  main.querySelectorAll('[data-no]:not(.crumb a)').forEach(el => el.onclick = () => ir(el.dataset.no, paiDe(el.dataset.no)));
  main.querySelectorAll('tr[data-q]').forEach(tr => tr.onclick = () => abrirQuestao(tr.dataset.q));
  const urlNo = (n, fonte = fonteDes) => `/api/desempenho?no=${encodeURIComponent(n)}&fonte=${fonte}&modo=${modoDes}${paiDe(n) ? '&pai=' + encodeURIComponent(paiDe(n)) : ''}`;
  main.querySelectorAll('[data-no]').forEach(el => el.addEventListener('mouseenter', () => preCarregar(urlNo(el.dataset.no)), {once: true}));
  if (filhos.length) treemap($('#tree'), filhos, d.acerto, (f, el) => zoomBloco(el).then(() => ir(f.no, paiDe(f.no))), f => preCarregar(urlNo(f.no)));
  animarDes(tipoTrans, velho);
  // depois de desenhar, em segundo plano: os 6 filhos mais pesados, o pai e as outras fontes deste nó
  setTimeout(() => { [...filhos].sort((a, b) => (b.peso || 0) - (a.peso || 0)).slice(0, 6).forEach(f => preCarregar(urlNo(f.no)));
    if (d.caminho.length > 1) preCarregar(urlNo(d.caminho[d.caminho.length - 2].no)); }, 150);
  evolucao($('#evo'), d.serie, suave);
  const ln = main.querySelector('#evo .ln');
  if (ln && tipoTrans !== 'fonte') { const L = ln.getTotalLength(); ln.style.strokeDasharray = L; ln.style.strokeDashoffset = L;
    requestAnimationFrame(() => { ln.style.transition = 'stroke-dashoffset .7s ease-out'; ln.style.strokeDashoffset = 0; }); }
  if (no === 'geral' && modoDes === 'edital') mapaCalor(d.acerto);
}

// ---- transições do Desempenho (no lugar, sem recarregar) ----
let estadoDes = null;
function capturarDes() {
  const r = {blocos: {}, barras: {}, nums: {}};
  main.querySelectorAll('#tree .tl').forEach(t => r.blocos[t.dataset.k] = {x: t.offsetLeft, y: t.offsetTop, w: t.offsetWidth, h: t.offsetHeight});
  main.querySelectorAll('.perd').forEach(p => { const i = p.querySelector('.br i'); r.barras[p.dataset.no] = parseFloat(i.dataset.w); });
  main.querySelectorAll('[data-tw]').forEach(e => r.nums[e.dataset.tw] = e.dataset.val === '' ? null : +e.dataset.val);
  return r;
}
function zoomBloco(el) {
  return new Promise(ok => {
    const tree = el.parentNode;
    tree.querySelectorAll('.tl').forEach(t => { if (t !== el) t.classList.add('some'); });
    el.classList.add('zoom');
    Object.assign(el.style, {left: '0px', top: '0px', width: tree.clientWidth + 'px', height: tree.clientHeight + 'px'});
    setTimeout(ok, 230);
  });
}
function animarDes(tipo, velho) {
  const tiles = [...main.querySelectorAll('#tree .tl')];
  if (tipo === 'fonte' || tipo === 'lado') {
    // FLIP: o mesmo bloco desliza/redimensiona da posição antiga para a nova
    tiles.forEach(t => { const a = velho && velho.blocos[t.dataset.k];
      if (!a) { t.classList.add('surge'); return; }
      const sx = a.w / t.offsetWidth, sy = a.h / t.offsetHeight;
      t.style.transformOrigin = '0 0';
      t.style.transform = `translate(${a.x - t.offsetLeft}px,${a.y - t.offsetTop}px) scale(${sx},${sy})`;
      requestAnimationFrame(() => requestAnimationFrame(() => { t.style.transition = 'transform .45s cubic-bezier(.2,.8,.2,1), background .45s'; t.style.transform = ''; }));
    });
  } else if (tipo !== 'novo') {
    tiles.forEach((t, i) => { t.style.animationDelay = Math.min(i, 20) * 16 + 'ms'; t.classList.add(tipo === 'sobe' ? 'recua' : 'surge'); });
  }
  requestAnimationFrame(() => requestAnimationFrame(() => main.querySelectorAll('.perd .br i').forEach(i => i.style.width = i.dataset.w + '%')));
  main.querySelectorAll('[data-tw]').forEach(e => {
    const de = velho && velho.nums[e.dataset.tw], para = e.dataset.val === '' ? null : +e.dataset.val;
    if (de == null || para == null || de === para) return;
    const fmt = e.dataset.fmt === 'p1' ? v => pct(v, 1) : v => pct(v), t0 = performance.now();
    const passo = agora => { const k = Math.min(1, (agora - t0) / 450), ez = 1 - Math.pow(1 - k, 3);
      e.textContent = fmt(de + (para - de) * ez); if (k < 1) requestAnimationFrame(passo); };
    requestAnimationFrame(passo);
  });
  if (tipo !== 'fonte' && tipo !== 'novo') main.querySelectorAll('.perd, .card.scroll tr, .card-evo').forEach((r, i) => { r.style.animationDelay = Math.min(i, 15) * 14 + 'ms'; r.classList.add('aparece'); });
}

// média móvel: volta simulado a simulado até juntar `janela` simulados E pelo menos `minResp` respostas
function mediaMovel(serie, janela, minResp = 15) {
  return serie.map((p, i) => { let n = 0, a = 0, k = i;
    for (; k >= 0 && (i - k < janela || n < minResp); k--) { n += serie[k].n; a += serie[k].acerto * serie[k].n; }
    return {...p, m: n ? a / n : null, mn: n}; });
}

// cor divergente: laranja abaixo da referência, azul acima, cinza perto dela
function corDiv(v, ref) {
  if (v == null) return '#eef1f5';
  const t = Math.max(-1, Math.min(1, (v - ref) / 0.15)), a = 0.10 + 0.55 * Math.abs(t);
  return Math.abs(t) < 0.1 ? '#e9edf2' : t < 0 ? `rgba(194,65,12,${a})` : `rgba(43,108,176,${a})`;
}

// treemap "squarified": área = peso na prova, cor = acerto
function treemap(el, itens, ref, aoClicar, aoPassar = () => {}) {
  const W = el.clientWidth, H = el.clientHeight;
  const dados = itens.map(f => ({f, v: Math.max(f.peso || 0, 0.0005)})).sort((a, b) => b.v - a.v);
  const tot = dados.reduce((s, x) => s + x.v, 0);
  dados.forEach(x => x.a = x.v / tot * W * H);
  const rects = [];
  let x = 0, y = 0, w = W, h = H, fila = [];
  const pior = (fila, lado) => { const s = fila.reduce((t, r) => t + r.a, 0), mx = Math.max(...fila.map(r => r.a)), mn = Math.min(...fila.map(r => r.a));
    return Math.max(lado * lado * mx / (s * s), (s * s) / (lado * lado * mn)); };
  const assentar = fila => { const s = fila.reduce((t, r) => t + r.a, 0);
    if (w >= h) { const lw = s / h; let yy = y; fila.forEach(r => { const rh = r.a / lw; rects.push({...r, x, y: yy, w: lw, h: rh}); yy += rh; }); x += lw; w -= lw; }
    else { const lh = s / w; let xx = x; fila.forEach(r => { const rw = r.a / lh; rects.push({...r, x: xx, y, w: rw, h: lh}); xx += rw; }); y += lh; h -= lh; } };
  for (const r of dados) {
    const lado = Math.min(w, h);
    if (!fila.length || pior([...fila, r], lado) <= pior(fila, lado)) fila.push(r);
    else { assentar(fila); fila = [r]; }
  }
  if (fila.length) assentar(fila);
  el.innerHTML = rects.map((r, i) => `<div class="tl" data-i="${i}" data-k="${esc(r.f.no)}" style="left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px;background:${corDiv(r.f.acerto, ref)}">
    ${r.w > 70 && r.h > 56 ? `<span class="n">${esc(r.f.rotulo)}</span><b class="num">${pct(r.f.acerto)}</b>` : ''}</div>`).join('');
  el.querySelectorAll('.tl').forEach(t => { const f = rects[+t.dataset.i].f;
    dica(t, `<b>${esc(f.rotulo)}</b><br>acerto ${pct(f.acerto, 1)} · ${f.n} respostas<br>${pct(f.peso, 1)} da prova · últimas 15 ${pct(f.ultimas15)}`);
    t.addEventListener('mouseenter', () => aoPassar(f), {once: true});
    t.onclick = () => { $('#tip').style.display = 'none'; aoClicar(f, t); }; });
}

// evolução: pontos de cada simulado (claros) + média móvel (linha), com cursor
function evolucao(el, serie, suave, H = 220) {
  if (!serie.length) { el.innerHTML = '<div class="sub">—</div>'; return; }
  const W = el.clientWidth || 800, pl = 34, pr = 10, pt = 10, pb = 22;
  const X = i => pl + (serie.length === 1 ? (W - pl - pr) / 2 : i * (W - pl - pr) / (serie.length - 1));
  const lo = Math.max(0, Math.floor((Math.min(...serie.map(p => p.acerto)) - 0.02) * 4) / 4);  // eixo começa no quartil abaixo do mínimo
  const Y = v => pt + (1 - (v - lo) / (1 - lo)) * (H - pt - pb);
  const grade = [0, .25, .5, .75, 1].filter(v => v >= lo).map(v => `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" class="gr"/><text x="${pl - 6}" y="${Y(v) + 3}" class="ax" text-anchor="end">${v * 100}%</text>`).join('');
  const rot = [0, Math.floor(serie.length / 2), serie.length - 1].filter((v, i, a) => a.indexOf(v) === i)
    .map(i => `<text x="${X(i)}" y="${H - 6}" class="ax" text-anchor="${i === 0 ? 'start' : i === serie.length - 1 ? 'end' : 'middle'}">${esc(rotX(serie[i].x))}</text>`).join('');
  const pts = serie.map((p, i) => `<circle cx="${X(i)}" cy="${Y(p.acerto)}" r="${Math.min(4, 1.5 + Math.sqrt(p.n) / 4)}" class="pt"/>`).join('');
  const lin = suave.map((p, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)},${Y(p.m).toFixed(1)}`).join('');
  el.innerHTML = `<svg width="${W}" height="${H}" class="evo">${grade}${pts}<path d="${lin}" class="ln"/>${rot}
    <line class="cur" y1="${pt}" y2="${H - pb}" style="display:none"/><circle class="cp" r="4.5" style="display:none"/></svg>`;
  const svg = el.querySelector('svg'), cur = svg.querySelector('.cur'), cp = svg.querySelector('.cp');
  svg.onmousemove = e => { const bx = svg.getBoundingClientRect(), i = Math.max(0, Math.min(serie.length - 1, Math.round((e.clientX - bx.left - pl) / ((W - pl - pr) / Math.max(1, serie.length - 1)))));
    cur.setAttribute('x1', X(i)); cur.setAttribute('x2', X(i)); cur.style.display = cp.style.display = '';
    cp.setAttribute('cx', X(i)); cp.setAttribute('cy', Y(suave[i].m));
    const t = $('#tip'); t.innerHTML = `<b>${esc(rotX(serie[i].x))}</b><br>${pct(serie[i].acerto)} · ${serie[i].n} q<br>média móvel: ${pct(suave[i].m, 1)} (${suave[i].mn} resp.)`;
    t.style.display = 'block'; t.style.left = e.clientX + 12 + 'px'; t.style.top = e.clientY + 12 + 'px'; };
  svg.onmouseleave = () => { cur.style.display = cp.style.display = 'none'; $('#tip').style.display = 'none'; };
}

async function mapaCalor(ref) {
  const m = await api('/api/mapa-calor?fonte=' + fonteDes);
  const el = $('#heat'); if (!el) return;
  el.className = 'heat num';
  el.style.gridTemplateColumns = `170px repeat(${m.simulados.length}, minmax(0,1fr))`;
  el.innerHTML = '<span></span>' + m.simulados.map(s => `<span class="sub" style="text-align:center;font-size:10px">${s}</span>`).join('') +
    m.linhas.map(l => `<span class="lb" data-no="${l.no}">${esc(l.rotulo)}</span>` + l.valores.map(v =>
      `<span class="c" data-t="${esc(l.rotulo)} · sim. ${v.simulado} · ${v.n ? pct(v.acerto) + ' · ' + v.n + ' q' : 'sem questões'}" style="background:${v.n ? corDiv(v.acerto, ref) : '#f7f8fa'}"></span>`).join('')).join('');
  el.querySelectorAll('.c').forEach(c => dica(c, c.dataset.t));
  el.querySelectorAll('.lb').forEach(c => c.onclick = () => location.hash = '#desempenho/' + encodeURIComponent(c.dataset.no));
}

// ---------------------------------------------------------------- detalhe da questão (gaveta)
// abrir uma questão = refazê-la: primeiro sem gabarito; ao confirmar, grava a resposta e só então mostra a correção
let gavetaRespondeu = false;
async function abrirQuestao(id, ctx = {}) {
  const d = await api('/api/resolver?ids=' + encodeURIComponent(id));
  const q = d.questoes[0];
  const letras = Object.keys(q.alternativas).length ? Object.keys(q.alternativas) : ['A', 'B', 'C', 'D', 'E'];
  const t0 = Date.now();
  let marcada = null;
  const desenhar = () => {
    $('#dc').innerHTML = `
      <div class="eyebrow">${tag(q.origem)} &nbsp; ${esc(q.obra || '')}${q.secao ? ' · ' + esc(q.secao) : ''}</div>
      <h2 style="margin:6px 0 14px">${esc(q.id)}</h2>
      <p class="enun">${esc(q.enunciado)}</p>
      ${letras.map(l => `<div class="alt ${marcada === l ? 'sel' : ''}" data-l="${l}"><span class="l">${l}</span><span>${esc(q.alternativas[l] || '')}</span></div>`).join('')}
      <div style="margin-top:16px;display:flex;gap:10px;align-items:center"><span class="sub">A–E · Enter confirma</span><span class="sp"></span>
        <button class="btn pri" id="dConf" ${marcada ? '' : 'disabled'}>Confirmar</button></div>`;
    $('#dc').querySelectorAll('.alt').forEach(a => a.onclick = () => { marcada = a.dataset.l; desenhar(); });
    $('#dConf').onclick = confirmar;
  };
  const confirmar = async () => {
    if (!marcada) return;
    document.removeEventListener('keydown', teclas);
    const r = await post('/api/respostas', {tipo: ctx.tipo || 'revisao', ref: ctx.ref || 'revisao', modo: 'revisao',
      respostas: [{questao: q.id, resposta: marcada, tempo_s: Math.round((Date.now() - t0) / 1000)}]});
    gavetaRespondeu = true;
    toast(r.acertos ? '✓ Certo' : '✕ Errado');
    mostrarCorrecao(q.id, marcada);
  };
  const teclas = e => {
    if (!$('#drawer').classList.contains('on') || !$('#dConf')) return document.removeEventListener('keydown', teclas);
    const k = e.key.toUpperCase();
    if (k.length === 1 && letras.includes(k)) { marcada = k; desenhar(); }
    else if (e.key === 'Enter') confirmar();
  };
  document.addEventListener('keydown', teclas);
  desenhar();
  $('#drawer').classList.add('on');
}

async function mostrarCorrecao(id, marcada) {
  const q = await api('/api/questao/' + encodeURIComponent(id));
  const letras = Object.keys(q.alternativas || {});
  const gab = (q.gabarito || '').toUpperCase();
  $('#dc').innerHTML = `
    <div class="eyebrow">${tag(q.origem)} &nbsp; ${esc(q.obra_nome || q.obra || '')}${q.secao ? ' · ' + esc(q.secao) : ''}${q.edital ? ' · ' + esc(q.edital) : ''}</div>
    <h2 style="margin:6px 0 14px">${esc(q.id)} ${q.invalida ? '<span class="tag" style="background:#fdf3ee;color:var(--bad)">contestada</span>' : ''}</h2>
    <p class="enun">${esc(q.enunciado)}</p>
    ${q.p_turma != null || q.previsto != null ? `<div class="sub num" style="margin:-4px 0 12px">${q.p_turma != null ? `turma <b>${pct(q.p_turma)}</b>` : ''}${q.p_turma != null && q.previsto != null ? ' · ' : ''}${q.previsto != null ? `previsto p/ você <b>${pct(q.previsto)}</b>` : ''}</div>` : ''}
    ${letras.length ? letras.map(l => `<div class="alt ${l === gab ? 'certa' : l === marcada ? 'errada' : ''}" style="cursor:default"><span class="l">${l}</span><span>${esc(q.alternativas[l])}${q.comentarios && q.comentarios[l] ? `<span class="com">${esc(q.comentarios[l])}</span>` : ''}</span></div>`).join('')
      : `<p><b>Gabarito: ${esc(gab)}</b> · você marcou ${esc(marcada)}</p>`}
    ${q.comentario && !Object.keys(q.comentarios || {}).length ? `<div class="ttl" style="margin-top:18px">Comentário</div><p class="sub" style="white-space:pre-wrap">${esc(q.comentario)}</p>` : ''}
    ${q.referencia || q.paginas ? `<div class="ttl" style="margin-top:18px">Referência</div><p class="sub">${esc(q.referencia || '')}${q.paginas ? (q.referencia ? ' · ' : '') + 'p. ' + esc(q.paginas) : ''}</p>` : ''}
    <div class="ouv"></div><button class="btn sm" id="dPdf">Abrir PDF</button>
    <div class="ttl" style="margin-top:18px">Histórico</div>
    ${q.respostas.map(r => `<div class="att num"><span class="dot ${r.acerto >= 1 ? 'ok' : 'x'}">${r.acerto >= 1 ? '✓' : '✕'}</span>
      <span>${r.origem === 'web' ? dataBR(r.data) : 'sim. ' + Math.floor(r.ordem)}</span><span class="sp"></span>
      <span>${esc(r.resposta || '')}</span>${r.tempo_s ? `<span class="sub">${r.tempo_s} s</span>` : ''}</div>`).join('') || '<div class="sub">—</div>'}
    ${q.feedback.length ? `<div class="ttl" style="margin-top:18px">Contestação</div>${q.feedback.map(f => `<p class="sub">${dataBR(f.criado_em)} · ${esc(f.texto)}${f.processado_em ? ' · processado' : ''}</p>`).join('')}` : ''}
    <div style="margin-top:16px;display:flex;gap:10px">${q.invalida ? '<button class="btn sm" id="dReval">Voltar a contar</button>' : '<button class="btn sm" id="dCont">Contestar</button>'}</div>`;
  ouvirTrechos($('#dc .ouv'), q.id);
  $('#dPdf').onclick = () => post('/api/abrir-pdf', {obra: q.obra}).then(() => toast('PDF aberto')).catch(e => toast(e.message));
  if ($('#dCont')) $('#dCont').onclick = () => contestar(q.id);
  if ($('#dReval')) $('#dReval').onclick = () => post(`/api/questao/${encodeURIComponent(q.id)}/revalidar`).then(() => { toast('Questão volta a contar'); mostrarCorrecao(q.id, marcada); });
}

function contestar(id) {
  $('#dc').innerHTML = `<div class="eyebrow">${esc(id)}</div><h2 style="margin:6px 0 14px">Contestar</h2>
    <textarea id="txtCont" rows="7" style="width:100%;font:inherit;padding:10px;border:1px solid var(--line);border-radius:9px" placeholder="Por que a questão não é válida?"></textarea>
    <div style="margin-top:12px;display:flex;gap:10px"><span class="sp"></span><button class="btn pri" id="envCont">Enviar</button></div>`;
  $('#drawer').classList.add('on');
  $('#txtCont').focus();
  $('#envCont').onclick = async () => {
    const t = $('#txtCont').value.trim(); if (!t) return;
    await post(`/api/questao/${encodeURIComponent(id)}/contestar`, {texto: t});
    fecharDrawer(); toast('Contestada · fora do cálculo');
  };
}
let aoFecharGaveta = null;
function fecharDrawer() { const ab = $('#drawer').classList.contains('on'); $('#drawer').classList.remove('on', 'pratica');
  if (ab && aoFecharGaveta) { const f = aoFecharGaveta; aoFecharGaveta = null; gavetaRespondeu = false; f(); }
  else if (ab && gavetaRespondeu) { gavetaRespondeu = false; rotear(); } }
$('#fecharDrawer').onclick = fecharDrawer;
// clicar fora da gaveta também fecha (clicar em outra linha fecha e abre a nova)
main.addEventListener('mousedown', () => { if ($('#drawer').classList.contains('on')) fecharDrawer(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') fecharDrawer(); });

// ---------------------------------------------------------------- Acervo
let abaAcervo = 'obras';
document.addEventListener('click', async e => {
  if (e.target.id !== 'tzB') return;
  const at = e.target.textContent === 'Retomar';
  e.target.disabled = true;
  await post('/api/transcricao', {ativo: at});
  telaAcervo();
});
async function telaAcervo() {
  if (abaAcervo === 'cobertura') abaAcervo = 'obras';  // a cobertura agora é a Matriz
  const [d, tz] = await Promise.all([api('/api/acervo'), api('/api/transcricao')]);
  const g = d.gravacoes;
  const somaPag = d.obras.reduce((a, o) => [a[0] + (o.paginas_estudadas || 0), a[1] + (o.paginas_total || 0)], [0, 0]);
  main.innerHTML = `
    <div class="top"><div><h1>Acervo</h1></div><span class="sp"></span>
      ${segmento('fAc', [['obras', 'Obras'], ['gravacoes', 'Gravações']], abaAcervo, v => { abaAcervo = v; telaAcervo(); })}</div>
    <div class="grid k4 mb">
      <div class="card pad kpi"><div class="v num">${d.obras.length}</div><div class="l">obras</div></div>
      <div class="card pad kpi"><div class="v num">${Math.round(somaPag[0]).toLocaleString('pt-BR')}<span class="sub" style="font-size:14px"> / ${Math.round(somaPag[1]).toLocaleString('pt-BR')}</span></div><div class="l">páginas estudadas</div></div>
      <div class="card pad kpi"><div class="v num">${g.unicas.toLocaleString('pt-BR')}</div><div class="l">gravações · ${Math.round(g.segundos_unicos / 3600).toLocaleString('pt-BR')} h · ${g.arquivos.toLocaleString('pt-BR')} arquivos</div></div>
      <div class="card pad kpi"><div class="v num">${g.transcritas.toLocaleString('pt-BR')}</div><div class="l">transcritas · ${Math.round(g.segundos_transcritos / 3600)} h · ${g.unicas ? Math.round(100 * g.segundos_transcritos / g.segundos_unicos) : 0}%</div>
        <div class="tz"><span class="sub" title="${esc(tz.ultimo || '')}">${!tz.ligado ? 'desligada neste servidor' : !tz.ativo ? 'pausada' : tz.rodando ? 'transcrevendo…' : 'automática'}</span>
          ${tz.ligado ? `<button class="btn" id="tzB">${tz.ativo ? 'Pausar' : 'Retomar'}</button>` : ''}</div></div>
    </div>
    <div class="card scroll" id="acLista"></div>`;
  if (abaAcervo === 'obras') {
    $('#acLista').innerHTML = `<table><tr><th>Obra</th><th>Matéria</th><th class="r">Páginas</th><th class="r">Minutagem</th><th class="r">Tópicos</th><th class="r">Questões</th><th class="r">Acerto</th><th></th></tr>
      ${d.obras.map(o => `<tr class="clk" data-o="${esc(o.obra)}"><td>${esc(o.nome)} <span class="sub">${esc(o.obra)}</span></td><td class="sub">${o.materia ? MATERIAS[o.materia] : '—'}</td>
        <td class="r num">${o.paginas_total ? `${Math.round(o.paginas_estudadas || 0)} / ${Math.round(o.paginas_total)}` : '—'}</td>
        <td class="r num">${o.minutos_planilha ? hhmm(o.minutos_planilha * 60) : '—'}</td><td class="r num">${o.topicos || '—'}</td>
        <td class="r num">${o.n || '—'}</td><td>${o.n ? barra(o.acerto) : '<div class="r sub">—</div>'}</td>
        <td class="r">${o.tem_pdf ? `<button class="btn sm" data-pdf="${esc(o.obra)}">PDF</button>` : ''}</td></tr>`).join('')}</table>`;
    main.querySelectorAll('[data-pdf]').forEach(b => b.onclick = e => { e.stopPropagation(); post('/api/abrir-pdf', {obra: b.dataset.pdf}).then(() => toast('PDF aberto')).catch(er => toast(er.message)); });
    main.querySelectorAll('tr[data-o]').forEach(tr => tr.onclick = () => location.hash = '#desempenho/' + encodeURIComponent('o:' + tr.dataset.o));
  } else {
    const r = await api('/api/gravacoes?limite=300');
    $('#acLista').innerHTML = `<table><tr><th>Gravação</th><th>Tópico</th><th class="r">Duração</th><th class="r">Transcrita</th><th class="r">Modificada</th></tr>
      ${r.gravacoes.map(x => `<tr><td>${esc(x.nome)}<div class="sub">${esc(x.pasta || '')}</div></td><td class="sub">${esc(x.topico_titulo || '—')}</td>
        <td class="r num">${x.duracao_s ? hhmm(x.duracao_s) : '—'}</td><td class="r">${x.transcrita ? '✓' : ''}</td>
        <td class="r num">${x.mtime ? dataBR(new Date(x.mtime * 1000).toISOString()) : ''}</td></tr>`).join('')}</table>`;
  }
}

// ---------------------------------------------------------------- "ouvir o trecho" na correção (R3)
// preenche o elemento com os trechos de gravação que respondem a questão (nada, se não houver)
async function ouvirTrechos(el, qid) {
  if (!el) return;
  const d = await api(`/api/questao/${encodeURIComponent(qid)}/trechos`).catch(() => ({trechos: []}));
  if (!d.trechos.length || !document.body.contains(el)) return;
  el.innerHTML = `<div class="ouvir">${d.trechos.map(t => `<button class="btn sm tb" data-g="${t.gid}" data-n="${esc(t.nome)}" data-i="${t.inicio}" data-f="${t.fim}"
    title="${esc(t.nome)} · ${pct(t.score)}">▶ ouvir o trecho · ${mmss(t.inicio)}</button>`).join('')}</div>`;
  ligarTrechos(el);
}

// ---------------------------------------------------------------- Gravação × livro (R2): trechos, divergências e pares
// para conferir (o limite de "coberto" vem dos pares). Mostrados na Matriz; a antiga aba Acervo › Cobertura saiu.
const trechoBtn = (gid, nome, ini, fim) => `<button class="btn sm tb" data-g="${gid}" data-n="${esc(nome)}" data-i="${ini}" data-f="${fim}">▶ ${mmss(ini)}</button>`;
function ligarTrechos(el) { el.querySelectorAll('.tb').forEach(b => b.onclick = e => { e.stopPropagation();
  tocar(+b.dataset.g, b.dataset.n.replace(/\.[^.]+$/, ''), +b.dataset.i, +b.dataset.f); }); }
const fmtNum = v => String(+v).replace('.', ',');
function desenharCalib(c) {
  const el = $('#calib'); if (!el) return;
  const p = c.par;
  el.innerHTML = `<div class="ttl">Conferir pares <span class="sub num">${c.n}/${c.alvo}${c.calibrado ? ` · limite ${fmtNum(c.limite)} · acerto ${pct(c.acuracia)}` : ''}</span></div>
    ${!p ? '<div class="sub">sem pares para conferir</div>' : c.n >= c.alvo ? `<details><summary class="sub">mais pares</summary>${parHtml(p)}</details>` : parHtml(p)}`;
  ligarTrechos(el);
  el.querySelectorAll('[data-ok]').forEach(b => b.onclick = async () => {
    el.querySelectorAll('[data-ok]').forEach(x => x.disabled = true);
    desenharCalib(await post('/api/calibracao', {janela: p.janela.id, trecho: p.trecho, ok: +b.dataset.ok}));
  });
}
const parHtml = p => `<div class="par">
    <div class="par-c"><div class="eyebrow">${esc(p.janela.nome.replace(/\.[^.]+$/, ''))} ${trechoBtn(p.janela.gid, p.janela.nome, p.janela.inicio, p.janela.fim)}</div><p>${esc(p.janela.texto)}</p></div>
    <div class="par-c"><div class="eyebrow">${esc(p.passagem ? p.passagem.obra : '')} · p. ${esc(p.passagem ? (p.passagem.rotulo || p.passagem.pagina) : '')}</div><p>${esc(p.passagem ? p.passagem.texto : '')}</p></div></div>
  <div class="pr-acoes"><span class="sub">a gravação fala desta passagem?</span><span class="sp"></span><button class="btn" data-ok="0">Não</button><button class="btn pri" data-ok="1">Sim</button></div>`;

rotear();

// ---------------------------------------------------------------- Matriz (bibliografia: obra → capítulo → seção) e leitor
// Estado de leitura pela cor do PowerPoint: azul gravado · cinza pulado · preto pendente (vermelho/roxo = marcas).
// gravado = azul do PPT ∪ ouvido pela transcrição; a parte só ouvida sai do preto (e depois do cinza)
const pilhaCor = (d, cls = '') => {
  const ex = Math.max(0, (d.gravado || 0) - d.azul), pr = Math.max(0, d.preto - ex), ci = Math.max(0, d.cinza - Math.max(0, ex - d.preto));
  const v = {azul: d.azul, ouvido: ex, cinza: ci, vermelho: d.vermelho, roxo: d.roxo, preto: pr};
  return `<span class="mx-bar ${cls}">${Object.keys(v).map(k => v[k] > 0.002 ? `<i class="k-${k}" style="width:${v[k] * 100}%"></i>` : '').join('')}</span>`;
};
const nivelSec = s => s.gravado >= 0.8 ? 'n3' : s.gravado >= 0.4 ? 'n2' : s.gravado >= 0.05 ? 'n1' : s.cinza >= 0.5 ? 'nc' : 'n0';
async function telaMatriz(rota, params = {}) {
  if (rota.startsWith('s:')) return leitorSecao(+rota.slice(2), params.t);
  if (rota.startsWith('t:')) return leitorTopico(+rota.slice(2), params);
  if (rota.startsWith('o:')) return matrizObra(rota.slice(2), params);
  const d = await api('/api/matriz'), t = d.total;
  main.innerHTML = `
    <div class="top"><div><h1>Matriz</h1></div></div>
    <div class="hero dz mb">
      <div class="big"><div class="v num">${pct(t.azul_peso)}</div><div class="l">gravado · ponderado pela prova</div></div>
      <div class="st"><b class="num">${pct(t.peso_ppt)}</b><span>da prova na plataforma</span></div>
      <div class="st"><b class="num">${pct(t.gravado)}</b><span>gravado · texto</span></div>
      <div class="st"><b class="num">${pct(t.preto)}</b><span>pendente</span></div>
      <div class="st"><b class="num">${pct(t.cinza)}</b><span>pulado</span></div>
      <div class="st" title="${d.transcrito.transcritas} de ${d.transcrito.gravacoes} gravações · ${Math.round(d.transcrito.horas_transcritas)} h de ${Math.round(d.transcrito.horas)} h"><b class="num">${pct(d.transcrito.pct)}</b><span>áudio transcrito</span></div>
      <div class="sp"></div>
    </div>
    ${d.lacunas.length ? `<div class="card pad mb"><div class="ttl">Lacunas mais cobradas <span class="sub">peso na prova · gravado</span></div>
      <div class="mx-obras">${d.lacunas.map(x => `<a class="mx-o" href="${x.unidade === 'secao' ? '#matriz/s:' + x.secao : `#matriz/o:${encodeURIComponent(x.obra)}?c=${encodeURIComponent(x.capitulo)}`}"
        title="${x.questoes} questões do curso ligadas ao texto"><span class="nm">${esc(x.rotulo)} <span class="sub">· ${esc(x.capitulo)}</span></span>
        <span class="pp num">${pct(x.peso, 1)}</span><span class="mx-bar"><i class="k-azul" style="width:${x.gravado * 100}%"></i></span><b class="num">${pct(x.gravado)}</b></a>`).join('')}</div></div>` : ''}
    <div class="card pad mb"><div class="ttl">Obras · da mais cobrada <span class="sub lg"><i class="k-azul"></i>gravado <i class="k-ouvido"></i>ouvido <i class="k-cinza"></i>pulado <i class="k-vermelho"></i>marcado <i class="k-preto"></i>pendente</span></div>
      <div class="mx-obras">${d.obras.map(o => `<a class="mx-o" href="#matriz/o:${encodeURIComponent(o.obra)}">
        <span class="nm">${esc(o.rotulo)}${o.incerta ? ' <span class="sub">?</span>' : ''}</span>
        <span class="pp num">${pct(o.peso, 1)}</span>${pilhaCor(o)}<b class="num">${pct(o.gravado)}</b></a>`).join('')}</div></div>
    ${d.fora.length ? `<div class="card pad"><div class="ttl">Fora da plataforma <span class="sub">${pct(t.peso_fora)} da prova</span></div>
      <div class="mx-fora">${d.fora.map(o => `<span class="mx-f"><span>${esc(o.rotulo)}</span><b class="num">${pct(o.peso, 1)}</b></span>`).join('')}</div></div>` : ''}
    <div class="card pad mt16"><details id="calD"><summary class="sub">Conferir pares gravação × livro</summary><div id="calib"></div></details></div>`;
  // calibra o limite de "coberto" (limite_coberto), que também decide o que a transcrição marca como ouvido
  api('/api/calibracao').then(cal => { const s = $('#calD summary'); if (!s) return;
    s.textContent = `Conferir pares gravação × livro · ${cal.n}/${cal.alvo}`; desenharCalib(cal); }).catch(() => {});
}
async function matrizObra(obra, params = {}) {
  const d = await api('/api/matriz/obra/' + encodeURIComponent(obra));
  main.innerHTML = `
    <div class="top"><div><div class="crumb" style="margin:0 0 4px"><a href="#matriz">Matriz</a><span class="s">›</span></div>
      <h1>${esc(d.rotulo)}</h1></div></div>
    <div class="hero dz mb">
      <div class="big"><div class="v num">${pct(d.gravado)}</div><div class="l">gravado · ${(d.chars / 1000).toFixed(0)} mil caracteres</div></div>
      <div class="st"><b class="num">${pct(d.preto)}</b><span>pendente</span></div>
      <div class="st"><b class="num">${pct(d.cinza)}</b><span>pulado</span></div>
      <div class="st"><b class="num">${pct(d.peso, 1)}</b><span>da prova</span></div>
      <div class="sp"></div>
    </div>
    ${d.capitulos.map(c => `<div class="card pad mb mx-cap" data-c="${esc(c.capitulo)}"><div class="ttl">${esc(c.capitulo)} <span class="sub lg">${pct(c.gravado)}</span></div>
      ${pilhaCor(c, 'fina')}
      <div class="mx-cel">${c.secoes.map(s => `<a class="cel ${nivelSec(s)}" href="#matriz/s:${s.id}" title="${esc(s.titulo)} · ${pct(s.gravado)}"></a>`).join('')}</div>
      <div class="mx-lista">${c.secoes.map(s => `<a href="#matriz/s:${s.id}"><i class="cel ${nivelSec(s)}"></i><span>${esc(s.titulo)}</span><b class="num">${pct(s.gravado)}</b></a>`).join('')}</div>
    </div>`).join('')}`;
  main.querySelectorAll('.mx-cap .ttl').forEach(t => t.onclick = () => t.parentNode.classList.toggle('aberto'));
  if (params.c) { const c = [...main.querySelectorAll('.mx-cap')].find(x => x.dataset.c === params.c);
    if (c) { c.classList.add('aberto'); c.scrollIntoView({block: 'start'}); } }
  // divergências: número com a mesma unidade na gravação e no livro, mas valor diferente (pscpp/cobertura.py)
  const cv = await api('/api/cobertura?obra=' + encodeURIComponent(obra)).catch(() => null);
  if (cv && cv.divergencias.length && location.hash.startsWith('#matriz/o:')) {
    const el = document.createElement('div'); el.className = 'card pad mb';
    el.innerHTML = `<details><summary class="ttl">Divergências gravação × livro <span class="sub">${cv.divergencias.length}</span></summary><div class="cob">${cv.divergencias.map(x =>
      `<div class="cob-l"><span class="num">${fmtNum(x.valor_janela)}${esc(x.unidade)} × ${JSON.parse(x.valores_livro).map(fmtNum).join(' / ')}${esc(x.unidade)}</span>
        <span class="sub num">p. ${esc(x.rotulo || x.pagina)}</span>${trechoBtn(x.gid, x.nome, x.inicio, x.fim)}</div>`).join('')}</div></details>`;
    main.appendChild(el); ligarTrechos(el);
  }
}
// tempo de leitura por seção, só com a aba visível; vira `atividade` (pscpp/atividade.py) e conta no plano
var leituraAt = null;  // var: rotear() roda antes desta linha
function fecharLeitura() {
  if (!leituraAt) return;
  const l = leituraAt; leituraAt = null;
  const seg = Math.round((l.acc + (l.t0 ? Date.now() - l.t0 : 0)) / 1000);
  if (seg >= 5) navigator.sendBeacon('/api/leitura', new Blob([JSON.stringify({secao: l.secao, segundos: seg, topico: l.topico})], {type: 'application/json'}));
}
document.addEventListener('visibilitychange', () => {
  if (!leituraAt) return;
  if (document.hidden) { if (leituraAt.t0) { leituraAt.acc += Date.now() - leituraAt.t0; leituraAt.t0 = null; } }
  else if (!leituraAt.t0) leituraAt.t0 = Date.now();
});
window.addEventListener('pagehide', fecharLeitura);
// Gravar em cima da seção (pscpp/gravar.py): barra fixa com tempo; ao parar, envia e a seção conta como gravada.
// O microfone só funciona em origem segura: localhost ou o endereço https do Tailscale.
async function gravarSecao(sid, topico, titulo) {
  if (!navigator.mediaDevices?.getUserMedia) return toast('Microfone indisponível aqui: abra pelo endereço https do Tailscale');
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); } catch (e) { return toast('Sem acesso ao microfone'); }
  const tipo = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'].find(t => window.MediaRecorder?.isTypeSupported?.(t)) || '';
  const rec = new MediaRecorder(stream, tipo ? {mimeType: tipo} : {});
  const partes = []; let cancelado = false; const t0 = Date.now();
  rec.ondataavailable = e => e.data.size && partes.push(e.data);
  const barra = document.createElement('div'); barra.className = 'recbar';
  barra.innerHTML = `<span class="pt"></span><span class="num tm">0:00</span><span class="nm">${esc(titulo)}</span>
    <button class="btn" data-x="cancelar">Cancelar</button><button class="btn w" data-x="parar">■ Parar e salvar</button>`;
  document.body.appendChild(barra);
  const tick = setInterval(() => barra.querySelector('.tm').textContent = mmss((Date.now() - t0) / 1000), 500);
  const fim = new Promise(r => rec.onstop = r);
  barra.querySelector('[data-x=cancelar]').onclick = () => { cancelado = true; rec.stop(); };
  barra.querySelector('[data-x=parar]').onclick = () => rec.stop();
  rec.start(1000);
  await fim;
  clearInterval(tick); stream.getTracks().forEach(t => t.stop()); barra.remove();
  if (cancelado || !partes.length) return toast('Gravação descartada');
  const blob = new Blob(partes, {type: rec.mimeType || tipo || 'audio/webm'});
  try {
    const r = await fetch(`/api/biblio/secao/${sid}/gravacao${topico ? '?t=' + topico : ''}`, {method: 'POST', body: blob,
      headers: {'Content-Type': blob.type.split(';')[0], 'X-Duracao': String((Date.now() - t0) / 1000)}});
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
    toast('Gravado · entra na fila de transcrição');
    if (location.hash.startsWith('#matriz/s:' + sid)) rotear();
  } catch (e) { toast('Falhou ao salvar: ' + e.message + ' · a gravação continua nesta página'); 
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `gravacao-${sid}.webm`; a.textContent = 'baixar a gravação';
    a.className = 'btn'; main.prepend(a); }
}

// nível e histórico da seção, derivados da atividade (pscpp/atividade.py)
const estadoSec = e => !e ? '' : `<div class="lx-est sub"><span class="nv n${e.nivel}">nível ${e.nivel}</span>${e.exposicoes
  ? `<span>estudada ${e.exposicoes}× · ${dataBR(e.ultima)}</span>` : '<span>não estudada</span>'}${e.questoes
  ? `<span>${e.questoes} resp. · ${pct(e.acerto)}</span>` : ''}${e.cards ? `<span>${e.cards} cards</span>` : ''}</div>`;
async function leitorSecao(id, topico = null) {
  const d = await api('/api/biblio/secao/' + id);
  const qt = topico ? '?t=' + topico : '';
  const nomes = Object.fromEntries(d.gravacoes.map(g => [g.gid, g.nome.replace(/\.[^.]+$/, '')]));
  const nav = `<div class="lx-nav">${d.anterior ? `<a href="#matriz/s:${d.anterior}${qt}">‹ anterior</a>` : '<span></span>'}
    <span class="sub num">${d.posicao}/${d.total}</span>${d.proxima ? `<a href="#matriz/s:${d.proxima}${qt}">próxima ›</a>` : '<span></span>'}</div>`;
  const par = p => `<p class="${p.titulo ? 'h' : ''}${p.ouvido ? ' ouv' : ''}">${p.ouvido
    ? `<button class="lx-ouv" data-g="${p.ouvido[0]}" data-i="${p.ouvido[1]}" data-f="${p.ouvido[2]}" title="${esc(nomes[p.ouvido[0]] || '')} · ${mmss(p.ouvido[1])}">▶</button>` : ''}${p.html}</p>`;
  const qa = q => `<a href="#" data-q="${esc(q.id)}">${tag(q.origem)}<span class="lx-q">${esc(q.texto)}</span>${acerto(q)}</a>`;
  const acerto = q => q.respostas ? `<b class="num">${pct(q.acertos / q.respostas)}</b>` : '<span class="sub">nova</span>';
  const minhas = d.minhas.length ? `<div class="card pad mb lx-lig"><div class="lbl">Gravadas aqui</div>${d.minhas.map(g =>
      `<button class="gl-i ${g.ativa ? '' : 'velha'}" data-g="${g.gid}" data-i="0"><span class="gl-p">▶</span><span class="gl-n">${dataBR(g.criado_em)} ${g.criado_em.slice(11, 16)}${g.ativa ? '' : ' · anterior'}</span>
        <span class="gl-d num">${g.transcrita ? '' : 'na fila · '}${mmss(g.segundos)}</span></button>`).join('')}</div>` : '';
  d.minhas.forEach(g => { nomes[g.gid] = g.nome.replace(/\.[^.]+$/, ''); });
  const ligados = minhas + `
    ${d.topicos.length ? `<div class="card pad mb lx-lig"><div class="lbl">Tópicos do giro</div>${d.topicos.map(t =>
      `<a href="#matriz/t:${t.id}"><span class="lx-t">${esc(t.titulo)}</span><span class="sub num">giro ${t.giro ?? '—'}</span></a>`).join('')}</div>` : ''}
    ${d.gravacoes.length ? `<div class="card pad mb lx-lig"><div class="lbl">Gravações</div>${d.gravacoes.map(g =>
      `<button class="gl-i" data-g="${g.gid}" data-i="${g.inicio}"><span class="gl-p">▶</span><span class="gl-n">${esc(nomes[g.gid])}</span><span class="gl-d num">${mmss(g.inicio)}</span></button>`).join('')}</div>` : ''}
    ${d.questoes.length ? `<div class="card pad mb lx-lig"><div class="lbl">Questões · ${d.questoes.length}</div>${d.questoes.slice(0, 6).map(qa).join('')}
      ${d.questoes.length > 6 ? `<details><summary>mais ${d.questoes.length - 6}</summary>${d.questoes.slice(6).map(qa).join('')}</details>` : ''}</div>` : ''}`;
  main.innerHTML = `
    <div class="top"><div><div class="crumb" style="margin:0 0 4px"><a href="#matriz">Matriz</a><span class="s">›</span>
      <a href="#matriz/o:${encodeURIComponent(d.obra)}">${esc(d.rotulo)}</a><span class="s">›</span>${esc(d.capitulo || '')}</div>
      <h1>${esc(d.titulo)}</h1>${estadoSec(d.estado)}</div><span class="sp"></span>${pilhaCor(d, 'curta')}<b class="num">${pct(d.gravado)}</b>
      <button class="btn" id="revSec">Revisar</button><button class="btn" id="revCap">Revisar capítulo</button>
      <button class="btn rec" id="gravar">● ${d.minhas.length ? 'Regravar' : 'Gravar'}</button></div>
    <article class="leitor card pad">${d.paragrafos.map(par).join('')}</article>
    ${nav}${ligados}`;
  leituraAt = {secao: id, topico: topico ? +topico : null, acc: 0, t0: document.hidden ? null : Date.now()};
  main.querySelectorAll('[data-g]').forEach(b => b.onclick = () => tocar(+b.dataset.g, nomes[b.dataset.g] || '', +b.dataset.i, b.dataset.f ? +b.dataset.f : null));
  main.querySelectorAll('[data-q]').forEach(a => a.onclick = e => { e.preventDefault(); abrirQuestao(a.dataset.q); });
  $('#gravar').onclick = () => gravarSecao(id, topico, d.titulo);
  // revisão do trecho: as notas entram na atividade da seção (e no recall do tópico, se veio de um)
  const revisar = (q, ref, titulo) => revisarTopico({url: `/api/biblio/revisao?${q}=${id}&n=15`, ref, titulo, id: topico ? +topico : null},
    () => { if (location.hash.startsWith('#matriz/s:' + id)) rotear(); });
  $('#revSec').onclick = () => revisar('secao', 'S' + id, d.titulo);
  $('#revCap').onclick = () => revisar('capitulo', 'C' + id, `${d.rotulo} · ${d.capitulo || '—'}`);
  document.onkeydown = e => { if (!location.hash.startsWith('#matriz/s:')) return document.onkeydown = null;
    if (e.key === 'ArrowRight' && d.proxima) location.hash = '#matriz/s:' + d.proxima + qt;
    if (e.key === 'ArrowLeft' && d.anterior) location.hash = '#matriz/s:' + d.anterior + qt; };
}

// Tela do tópico (docs/plataforma/MODELO_dados.md §6): tudo para gabaritar o tópico num lugar só.
// Texto (seções ligadas) · Ouvir (gravações do tópico e as que cobrem o texto) · Revisar (cards) · Gravar (seções pendentes).
async function leitorTopico(tid, params = {}) {
  const ABAS_T = [['texto', 'Texto'], ['ouvir', 'Ouvir'], ['revisar', 'Revisar'], ['gravar', 'Gravar']];
  const aba = ABAS_T.some(([k]) => k === params.a) ? params.a : 'texto';
  const [secs, tp] = await Promise.all([api(`/api/topico/${tid}/secoes`), api('/api/topicos/' + tid).catch(() => null)]);
  const t = tp && tp.topico || {id: tid};
  const chars = secs.reduce((a, s) => a + s.chars, 0), grav = secs.reduce((a, s) => a + s.chars * s.gravado, 0);
  const linhaSec = (s, fim = `<b class="num">${pct(s.gravado)}</b>`) => `<a href="#matriz/s:${s.id}?t=${tid}"><i class="cel ${nivelSec(s)}"></i>
    <span>${esc(s.titulo)}<span class="sub"> · ${esc(s.capitulo || '')}</span></span>${fim}</a>`;
  const semSecao = `<div class="gl-v">nenhuma seção ligada · <a href="#matriz/o:${encodeURIComponent(t.obra || '')}">abrir a obra</a></div>`;
  main.innerHTML = `
    <div class="top"><div><div class="crumb" style="margin:0 0 4px"><a href="#matriz">Matriz</a><span class="s">›</span>${esc(t.obra || '')}</div>
      <h1>${esc(t.titulo || 'Tópico')}</h1>
      ${t.giro_total != null ? `<div class="lx-est sub"><span>giro ${t.giro_total}</span><span>último ${dataBR(t.ultimo_total)}</span>
        <span>próximo ${dataBR(t.previsto)}</span><span>acerto ${pct(t.acerto)}</span></div>` : ''}</div>
      <span class="sp"></span><b class="num" title="texto do tópico gravado">${pct(chars ? grav / chars : 0)}</b>
      <a class="btn" href="#sessao/${tid}">✓ Concluir giro</a></div>
    <div class="seg mb" id="abasT">${ABAS_T.map(([k, r]) => `<span data-a="${k}" class="${k === aba ? 'on' : ''}">${r}</span>`).join('')}</div>
    <div id="corpoT"></div>`;
  $('#abasT').querySelectorAll('span').forEach(sp => sp.onclick = () => history.replaceState(null, '', `#matriz/t:${tid}?a=${sp.dataset.a}`) || leitorTopico(tid, {a: sp.dataset.a}));
  const corpo = $('#corpoT');
  if (aba === 'texto') corpo.innerHTML = `<div class="card pad mx-lista aberto">${secs.map(s => linhaSec(s)).join('') || semSecao}</div>`;
  else if (aba === 'ouvir') {
    corpo.innerHTML = `<div class="card pad mb lx-lig"><div class="gl"></div></div><div class="card pad lx-lig" id="ouvT"><div class="lbl">Pelo texto</div><div class="vazio">…</div></div>`;
    gravacoesNoPainel(corpo, t).catch(() => {});
    const gs = await api(`/api/topico/${tid}/ouvir`);
    $('#ouvT').innerHTML = `<div class="lbl">Pelo texto · ${gs.length}</div>${gs.map(g => `<button class="gl-i" data-g="${g.gid}" data-i="${g.inicio}">
      <span class="gl-p">▶</span><span class="gl-n">${esc(g.nome.replace(/\.[^.]+$/, ''))}</span><span class="gl-d num">${mmss(g.inicio)} · ${g.paragrafos} §</span></button>`).join('')
      || '<div class="gl-v">nenhuma gravação transcrita cobre o texto ainda</div>'}`;
    $('#ouvT').querySelectorAll('[data-g]').forEach(b => b.onclick = () => tocar(+b.dataset.g, b.querySelector('.gl-n').textContent, +b.dataset.i));
  } else if (aba === 'revisar') {
    const rc = await api(`/api/topicos/${tid}/recall-sugerido`).catch(() => null);
    corpo.innerHTML = `<div class="card pad lx-lig"><button class="btn w" id="revT">Revisar tópico · 15</button>
      ${rc && rc.n ? `<p class="sub">hoje: ${rc.n} cards · familiaridade ${pct(rc.media)} · recall sugerido ${pct(rc.recall)}</p>` : ''}</div>`;
    $('#revT').onclick = () => revisarTopico(t, () => leitorTopico(tid, {a: 'revisar'}));
  } else {
    const ord = [...secs].sort((a, b) => a.gravado - b.gravado);
    corpo.innerHTML = `<div class="card pad mx-lista aberto grav">${ord.map(s => linhaSec(s, `<b class="num">${pct(s.gravado)}</b>
      <button class="btn rec" data-s="${s.id}">● ${s.gravado >= 0.99 ? 'Regravar' : 'Gravar'}</button>`)).join('') || semSecao}</div>`;
    corpo.querySelectorAll('[data-s]').forEach(b => b.onclick = async e => { e.preventDefault(); e.stopPropagation();
      const s = secs.find(x => x.id === +b.dataset.s); await gravarSecao(s.id, tid, s.titulo);
      if (location.hash.startsWith('#matriz/t:' + tid)) leitorTopico(tid, {a: 'gravar'}); });
  }
}
