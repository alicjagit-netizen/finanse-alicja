const KOLORY = ['#7a3b5e', '#e0a96d', '#4f8a8b', '#c1666b', '#7d8cc4', '#8fb339', '#d9772b', '#5b5f97', '#b5838d'];
const $ = id => document.getElementById(id);
const zl = n => new Intl.NumberFormat('pl-PL', {style: 'currency', currency: 'PLN'}).format(n);
const MIES = ['styczeń','luty','marzec','kwiecień','maj','czerwiec','lipiec','sierpień','wrzesień','październik','listopad','grudzień'];
function el(tag, wlasc = {}, ...dzieci) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(wlasc)) {
    if (k === 'klasa') e.className = v; else if (k.startsWith('on') && typeof v === 'function') e[k] = v; else if (v !== undefined && v !== null) e.setAttribute(k, v);
  }
  dzieci.flat().forEach(d => e.append(d instanceof Node ? d : document.createTextNode(d ?? '')));
  return e;
}
const stan = {miesiac: new Date().toISOString().slice(0, 7), zakladka: 'przeglad', kolo: 'obow', tydzien: new Date().toISOString().slice(0, 10), otwarta: null, alerty: 0};
const ZAKLADKI = [['przeglad', '◔', 'Przegląd'], ['wplywy', '⬇', 'Wpływy'], ['wydatki', '⬆', 'Wydatki'], ['odkladanie', '◑', 'Odkładanie'], ['alerty', '❗', 'Alerty'], ['support', '✦', 'AI support'], ['wiecej', '☰', 'Więcej']];

async function get(url) { const r = await Logowanie.api(url); if (!r.ok) throw new Error((await r.json()).detail || 'Błąd'); return r.json(); }
async function wyslij(url, metoda, json) {
  const r = await Logowanie.api(url, {method: metoda, json});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Coś poszło nie tak');
  return d;
}
function blad(e) { alert(e.message); }

function donut(kawalki) {
  const razem = kawalki.reduce((s, k) => s + k.kwota, 0);
  const NS = 'http://www.w3.org/2000/svg', R = 70, O = 2 * Math.PI * R;
  const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('viewBox', '0 0 200 200'); svg.setAttribute('class', 'kolo');
  let przes = 0;
  kawalki.forEach((k, i) => {
    const c = document.createElementNS(NS, 'circle'); const d = razem ? O * k.kwota / razem : 0;
    for (const [a, v] of Object.entries({cx: 100, cy: 100, r: R, fill: 'none', stroke: k.kolor, 'stroke-width': 34,
      'stroke-dasharray': `${d} ${O - d}`, 'stroke-dashoffset': -przes, transform: 'rotate(-90 100 100)'})) c.setAttribute(a, v);
    svg.append(c); przes += d;
  });
  const t = document.createElementNS(NS, 'text'); t.setAttribute('x', 100); t.setAttribute('y', 106); t.setAttribute('text-anchor', 'middle');
  t.setAttribute('font-size', '17'); t.setAttribute('font-weight', '700'); t.setAttribute('fill', '#2b2230'); t.textContent = zl(razem);
  svg.append(t); return svg;
}

function wierszOperacji(t, pokazGrupe = true) {
  return el('div', {klasa: 'wiersz'}, el('div', {}, t.opis, el('small', {}, t.data + (pokazGrupe && t.grupa ? ' · ' + t.grupa : t.status === 'alert' ? ' · do przypisania' : ''))),
    el('b', {klasa: t.kwota > 0 ? 'plus' : 'minus'}, zl(t.kwota)));
}

function wierszZPrzeniesieniem(t, grupy) {
  const sel = el('select', {'aria-label': 'Przenieś do grupy', onchange: async ev => {
    if (!ev.target.value) return;
    try { await wyslij(`/api/transakcje/${t.id}/grupa`, 'POST', {grupa_id: ev.target.value}); rysuj(); } catch (e) { blad(e); } }},
    el('option', {value: ''}, 'Przenieś do…'), grupy.filter(g => g.id !== t.grupa_id).map(g => el('option', {value: g.id}, g.nazwa)));
  const w = wierszOperacji(t, false); w.append(el('div', {style: 'flex-basis:100%'}, sel)); w.style.flexWrap = 'wrap'; return w;
}

async function przeglad() {
  const s = await get('/api/stan?miesiac=' + stan.miesiac); stan.alerty = s.alerty;
  const kawalki = (stan.kolo === 'obow' ? s.kolo_obowiazkowosc : s.kolo_grupy)
    .map((k, i) => ({...k, kolor: k.nazwa === 'Do przypisania' ? '#c9c2c4' : k.nazwa === 'Obowiązkowe' ? '#7a3b5e' : k.nazwa === 'Nieobowiązkowe' ? '#e0a96d' : KOLORY[i % KOLORY.length]}));
  const kont = el('div', {},
    s.alerty ? el('div', {klasa: 'baner'}, `Masz ${s.alerty} ${s.alerty === 1 ? 'operację' : 'operacji'} do przypisania.`, el('button', {klasa: 'maly', onclick: () => idz('alerty')}, 'Zobacz alerty')) : '',
    el('div', {klasa: 'kafle'},
      el('div', {klasa: 'kafel'}, el('small', {}, 'Wpływy'), el('b', {klasa: 'plus'}, zl(s.wplywy.razem))),
      el('div', {klasa: 'kafel'}, el('small', {}, 'Wydatki'), el('b', {klasa: 'minus'}, zl(s.wydatki.razem))),
      el('div', {klasa: 'kafel'}, el('small', {}, 'Zostaje'), el('b', {klasa: s.bilans >= 0 ? 'plus' : 'minus'}, zl(s.bilans)))),
    el('div', {klasa: 'karta'}, el('h2', {}, 'Na co idą pieniądze'),
      el('div', {klasa: 'przelacznik'}, el('button', {klasa: stan.kolo === 'obow' ? 'on' : '', onclick: () => {stan.kolo = 'obow'; rysuj();}}, 'Obowiązkowe'),
        el('button', {klasa: stan.kolo === 'grupy' ? 'on' : '', onclick: () => {stan.kolo = 'grupy'; rysuj();}}, 'Wg grup')),
      kawalki.length ? donut(kawalki) : el('p', {klasa: 'info'}, 'Brak wydatków w tym miesiącu. Dodaj dane w zakładce Więcej → Import.'),
      kawalki.map(k => el('div', {klasa: 'leg'}, el('i', {style: 'background:' + k.kolor}), el('span', {}, k.nazwa), el('b', {}, zl(k.kwota)), el('em', {}, k.procent.toLocaleString('pl-PL') + '%')))),
    s.zaplanowane ? el('div', {klasa: 'karta'}, el('h2', {}, 'Budżet'), el('p', {klasa: 'info'}, `Zaplanowano w grupach: ${zl(s.zaplanowane)}. Z wpływów zostaje do rozdysponowania: `, el('b', {klasa: s.do_rozdysponowania >= 0 ? 'plus' : 'minus'}, zl(s.do_rozdysponowania)), '.')) : '');
  return kont;
}

async function listaGrup(typ) {
  const [s, op, wszystkie] = await Promise.all([get('/api/stan?miesiac=' + stan.miesiac), get(`/api/transakcje?miesiac=${stan.miesiac}&typ=${typ}`), get('/api/grupy')]);
  const grupyTypu = wszystkie.filter(g => g.typ === typ);
  stan.alerty = s.alerty;
  const dane = typ === 'wplyw' ? s.wplywy : s.wydatki;
  const kont = el('div', {}, el('div', {klasa: 'kafle'},
    el('div', {klasa: 'kafel'}, el('small', {}, 'Razem'), el('b', {}, zl(dane.razem))),
    typ === 'wydatek' ? el('div', {klasa: 'kafel'}, el('small', {}, 'Obowiązkowe'), el('b', {}, zl(dane.obowiazkowe))) : el('div'),
    typ === 'wydatek' ? el('div', {klasa: 'kafel'}, el('small', {}, 'Reszta'), el('b', {}, zl(dane.nieobowiazkowe))) : el('div')));
  dane.grupy.forEach(g => {
    const ops = op.filter(o => o.grupa_id === g.id), otw = stan.otwarta === g.id;
    kont.append(el('div', {klasa: 'karta'},
      el('div', {klasa: 'grupa-naglowek', onclick: () => {stan.otwarta = otw ? null : g.id; rysuj();}},
        el('b', {}, g.nazwa, g.obowiazkowa ? el('span', {klasa: 'znacznik'}, 'obowiązkowe') : ''), el('b', {}, zl(g.suma))),
      g.budzet ? [el('div', {klasa: 'pasek'}, el('div', {klasa: g.procent_budzetu > 100 ? 'za' : '', style: `width:${Math.min(100, g.procent_budzetu)}%`})),
        el('small', {klasa: 'info'}, `${typ === 'wplyw' ? 'Plan' : 'Budżet'}: ${zl(g.budzet)} (${g.procent_budzetu.toLocaleString('pl-PL')}%)`)] : '',
      otw ? (ops.length ? ops.map(o => wierszZPrzeniesieniem(o, grupyTypu)) : el('p', {klasa: 'info'}, 'Brak operacji w tej grupie.')) : ''));
  });
  const bez = op.filter(o => o.status === 'alert' || !o.grupa_id);
  if (bez.length) kont.append(el('div', {klasa: 'karta'}, el('h2', {}, 'Do przypisania'), bez.map(o => wierszOperacji(o, false)),
    el('button', {klasa: 'duzy jasny', onclick: () => idz('alerty')}, 'Przypisz w Alertach')));
  return kont;
}

const DNI = d => { const [r, m, dz] = d.split('-').map(Number); return `${dz} ${MIES[m - 1].slice(0, 3)}`; };
function przesunTydzien(dni) { const d = new Date(stan.tydzien + 'T12:00:00'); d.setDate(d.getDate() + dni); stan.tydzien = d.toISOString().slice(0, 10); rysuj(); }

async function odkladanie() {
  const w = await get('/api/tydzien?data=' + stan.tydzien);
  const kawalki = w.kawalki.map((k, i) => ({...k, kolor: KOLORY[i % KOLORY.length]}));
  return el('div', {},
    el('div', {klasa: 'karta'},
      el('div', {klasa: 'rzad', style: 'justify-content:space-between'},
        el('button', {klasa: 'maly waski', onclick: () => przesunTydzien(-7), 'aria-label': 'Poprzedni tydzień'}, '‹'),
        el('b', {}, `Tydzień ${DNI(w.od)} – ${DNI(w.do)}`),
        el('button', {klasa: 'maly waski', onclick: () => przesunTydzien(7), 'aria-label': 'Następny tydzień'}, '›'))),
    el('div', {klasa: 'karta'}, el('h2', {}, 'Na co odkładasz'),
      kawalki.length ? donut(kawalki) : el('p', {klasa: 'info'}, 'W tym tygodniu nic nie odłożono.'),
      kawalki.map(k => el('div', {klasa: 'leg'}, el('i', {style: 'background:' + k.kolor}), el('span', {}, k.nazwa), el('b', {}, zl(k.kwota)), el('em', {}, k.procent.toLocaleString('pl-PL') + '%'))),
      w.razem ? el('p', {klasa: 'info', style: 'margin-bottom:0'}, `Razem odłożono ${zl(w.razem)}` + (w.wplywy ? `, czyli ${w.procent_wplywow.toLocaleString('pl-PL')}% wpływów z tego tygodnia (${zl(w.wplywy)}).` : '. W tym tygodniu nie było wpływów.')) : ''),
    el('p', {klasa: 'info'}, 'Liczą się grupy: ' + (w.grupy_odkladania.join(', ') || 'żadna') + '. Zmienisz to w Więcej, przy każdej grupie wydatków.'));
}

// ---- AI support i dostosowania strony ----
const poRysowaniu = [];
let wstrzyknieteStyle = null, wstrzyknietyJs = null;
function zastosuj(css, js) {
  if (wstrzyknieteStyle) wstrzyknieteStyle.remove();
  wstrzyknieteStyle = el('style', {}); wstrzyknieteStyle.textContent = css || ''; document.head.append(wstrzyknieteStyle);
  if (wstrzyknietyJs) wstrzyknietyJs.remove();
  if (js) {
    const url = URL.createObjectURL(new Blob([`try{\n${js}\n}catch(e){console.error('Dostosowanie:',e)}`], {type: 'text/javascript'}));
    wstrzyknietyJs = el('script', {src: url}); wstrzyknietyJs.onload = () => URL.revokeObjectURL(url); document.head.append(wstrzyknietyJs);
  }
}
async function wczytajDostosowania() {
  if (location.search.includes('bez-zmian')) return;     // tryb awaryjny: adres z ?bez-zmian wyłącza dostosowania
  try { const d = await get('/api/dostosowania'); if (d.aktywna) zastosuj(d.aktywna.css, d.aktywna.js); } catch (e) { /* aplikacja działa bez dostosowań */ }
}
window.finanse = {
  get stan() { return stan; }, idz: z => idz(z), rysuj: () => rysuj(), get, wyslij, el,
  poRysowaniu: fn => poRysowaniu.push(fn),
  dodajZakladke(klucz, ikona, nazwa, widok) {
    if (!ZAKLADKI.some(z => z[0] === klucz)) ZAKLADKI.splice(ZAKLADKI.length - 1, 0, [klucz, ikona, nazwa]);
    WIDOKI[klucz] = widok; menu();
  },
};

let propozycja = null;
async function support() {
  const d = await get('/api/dostosowania');
  const pole = el('textarea', {rows: 4, placeholder: 'Np. „Wpłaciłam dziś 300 zł na oszczędności”, „Zrób ciemny motyw”, „Usuń ostatnią operację z Ubera”'});
  const komunikat = el('p', {klasa: 'info'});
  const przycisk = el('button', {klasa: 'duzy', onclick: async () => {
    if (pole.value.trim().length < 3) return;
    przycisk.disabled = true; komunikat.textContent = 'AI przygotowuje zmianę… (to chwilę potrwa)';
    try {
      propozycja = await wyslij('/api/support/zapytaj', 'POST', {prosba: pole.value});
      if (propozycja.zmiana_wygladu) zastosuj(propozycja.css, propozycja.js); pokazPodglad(propozycja);
    } catch (e) { komunikat.textContent = e.message; przycisk.disabled = false; }
  }}, 'Przygotuj zmianę');
  return el('div', {},
    el('div', {klasa: 'karta'}, el('h2', {}, 'AI support'),
      el('p', {klasa: 'info', style: 'margin-top:0'}, 'Opisz zwykłymi słowami, co chcesz zmienić: wygląd lub działanie aplikacji albo kwoty (np. „wpłaciłam 300 zł na oszczędności”, „popraw kwotę kawy na 14 zł”, „ustaw budżet na Wyjścia 400 zł”). AI przygotuje zmianę i pokaże ją do zatwierdzenia, niczego nie zmieni bez Twojego kliknięcia.'),
      pole, el('div', {style: 'height:8px'}), przycisk, komunikat),
    el('div', {klasa: 'karta'}, el('h2', {}, 'Wprowadzone zmiany'),
      d.wersje.length ? d.wersje.map(w => el('div', {klasa: 'leg'},
        el('span', {}, w.nazwa + (w.aktywna ? ' (włączona)' : '')),
        w.aktywna ? '' : el('button', {klasa: 'maly', onclick: async () => { await wyslij('/api/dostosowania/aktywuj', 'POST', {id: w.id}); location.reload(); }}, 'Włącz'))) : el('p', {klasa: 'info'}, 'Jeszcze nic nie zmieniałaś.'),
      d.aktywna ? el('button', {klasa: 'duzy jasny', style: 'margin-top:10px', onclick: async () => { await wyslij('/api/dostosowania/aktywuj', 'POST', {id: null}); location.reload(); }}, 'Wróć do wyglądu podstawowego') : ''),
    el('p', {klasa: 'info'}, 'Gdyby coś przestało działać, otwórz aplikację z dopiskiem ?bez-zmian na końcu adresu: zmiany będą wtedy wyłączone.'));
}
function pokazPodglad(p) {
  const akcje = p.akcje || [];
  const przyciskOk = el('button', {klasa: 'duzy'}, akcje.length ? 'Zatwierdź zmiany' : 'Zostaw zmianę');
  const pasek = el('div', {klasa: 'podglad'}, el('b', {}, (p.zmiana_wygladu ? 'Podgląd: ' : '') + p.nazwa), el('p', {}, p.wyjasnienie),
    akcje.length ? el('div', {klasa: 'akcje'}, el('b', {}, 'Zmiany w danych (nic jeszcze nie zapisano):'), el('ul', {}, ...akcje.map(a => el('li', {}, a.tekst)))) : '',
    el('div', {klasa: 'rzad'}, przyciskOk, el('button', {klasa: 'duzy jasny', onclick: () => location.reload()}, 'Odrzuć')));
  przyciskOk.onclick = async () => {
    przyciskOk.disabled = true;
    try {
      if (p.zmiana_wygladu) await wyslij('/api/dostosowania', 'POST', {nazwa: p.nazwa, css: p.css, js: p.js});
      if (akcje.length) {
        const w = await wyslij('/api/support/wykonaj', 'POST', {akcje: akcje.map(({tekst, ...a}) => a)});
        pasek.replaceChildren(el('b', {}, 'Zrobione:'), el('ul', {}, ...w.zrobiono.map(t => el('li', {}, t))),
          el('button', {klasa: 'duzy', onclick: () => location.reload()}, 'OK'));
      } else location.reload();
    } catch (e) { blad(e); przyciskOk.disabled = false; }
  };
  document.body.append(pasek);
}

async function alerty() {
  const lista = await get('/api/alerty'); stan.alerty = lista.length;
  const kont = el('div', {}, el('p', {klasa: 'info'}, 'Tu trafiają operacje, co do których nie mam pewności. Wybierz grupę. Przy drugim takim samym wyborze zapamiętam to na przyszłość.'));
  if (!lista.length) kont.append(el('div', {klasa: 'karta'}, 'Nic nie czeka na Twoją decyzję. ✨'));
  lista.forEach(a => {
    const wybor = async gid => { try { await wyslij(`/api/transakcje/${a.id}/grupa`, 'POST', {grupa_id: gid}); rysuj(); } catch (e) { blad(e); } };
    const inne = el('select', {onchange: ev => ev.target.value && wybor(ev.target.value)}, el('option', {value: ''}, 'Inna grupa…'),
      a.wszystkie_grupy.map(g => el('option', {value: g.id}, g.nazwa)));
    kont.append(el('div', {klasa: 'karta alert'}, el('div', {klasa: 'wiersz', style: 'border:0;padding:0'}, el('div', {}, a.opis, el('small', {}, a.data)),
      el('b', {klasa: a.kwota > 0 ? 'plus' : 'minus'}, zl(a.kwota))),
      a.propozycje.map(p => el('button', {klasa: 'duzy', onclick: () => wybor(p.id)}, p.nazwa)), inne));
  });
  if (lista.some(a => !a.propozycje.length)) kont.append(el('button', {klasa: 'duzy jasny', onclick: async () => {
    try { const w = await wyslij('/api/przetworz', 'POST'); if (w.komunikat) alert(w.komunikat); rysuj(); } catch (e) { blad(e); } }}, 'Poproś agenta AI o podpowiedzi'));
  return kont;
}

async function wiecej() {
  const [gr, reg] = await Promise.all([get('/api/grupy'), get('/api/reguly')]);
  const kont = el('div', {});
  const plik = el('input', {type: 'file', accept: '.csv,.txt,text/csv,text/plain'}), tekst = el('textarea', {rows: '4', placeholder: 'albo wklej tu zawartość pliku'});
  plik.onchange = async () => { tekst.value = plik.files[0] ? await plik.files[0].text() : ''; };
  const wynik = el('p', {klasa: 'info'});
  kont.append(el('div', {klasa: 'karta'}, el('h2', {}, 'Import z banku'), el('p', {klasa: 'info'}, 'Plik CSV: data; opis; kwota (wydatki z minusem). Ten sam plik można wgrać drugi raz, nic się nie zdubluje.'), plik, tekst,
    el('button', {klasa: 'duzy', onclick: async ev => {
      ev.target.disabled = true; wynik.textContent = 'Czytam i przypisuję… to może chwilę potrwać.';
      try { const w = await wyslij('/api/import', 'POST', {tekst: tekst.value});
        wynik.textContent = `Nowych: ${w.nowe}, już były: ${w.juz_byly}. Przypisane automatycznie: ${w.przypisane_regula + w.przypisane_ai}, do Twojej decyzji: ${w.alerty}.` +
          (w.pozostalo ? ` Zostało ${w.pozostalo} do przetworzenia (kliknij Import ponownie).` : '') + (w.komunikat ? ' ' + w.komunikat : '') + ' ' + w.ostrzezenia.join(' ');
        stan.alerty = w.alerty; tekst.value = ''; plik.value = '';
      } catch (e) { wynik.textContent = e.message; } ev.target.disabled = false; }}, 'Importuj'), wynik));
  const d = el('input', {type: 'date', value: new Date().toISOString().slice(0, 10)}), o = el('input', {placeholder: 'Opis, np. Kino'}), k = el('input', {type: 'number', step: '0.01', placeholder: 'Kwota (wydatek z minusem)', inputmode: 'decimal'});
  kont.append(el('div', {klasa: 'karta'}, el('h2', {}, 'Dodaj ręcznie'), d, el('div', {style: 'height:6px'}), o, el('div', {style: 'height:6px'}), k,
    el('button', {klasa: 'duzy', onclick: async () => { try { await wyslij('/api/transakcje', 'POST', {data: d.value, opis: o.value, kwota: parseFloat(k.value)}); o.value = k.value = ''; alert('Dodane'); } catch (e) { blad(e); } }}, 'Dodaj')));
  ['wydatek', 'wplyw'].forEach(typ => {
    const karta = el('div', {klasa: 'karta'}, el('h2', {}, typ === 'wydatek' ? 'Grupy wydatków i budżety' : 'Grupy wpływów'));
    gr.filter(g => g.typ === typ).forEach(g => {
      const n = el('input', {value: g.nazwa, 'aria-label': 'Nazwa grupy'}), b = el('input', {type: 'number', step: '1', min: '0', value: g.budzet ?? '', placeholder: typ === 'wydatek' ? 'Budżet' : 'Plan', inputmode: 'decimal'});
      const ob = el('input', {type: 'checkbox', style: 'width:auto'}); ob.checked = !!g.obowiazkowa;
      const od = el('input', {type: 'checkbox', style: 'width:auto'}); od.checked = !!g.odkladanie;
      karta.append(el('div', {style: 'border-top:1px solid var(--linia);padding:10px 0'}, n, el('div', {style: 'height:6px'}), el('div', {klasa: 'rzad'}, b,
        typ === 'wydatek' ? el('label', {style: 'margin:0;flex:none;display:flex;gap:6px;align-items:center'}, ob, 'obowiązkowa') : ''),
        typ === 'wydatek' ? el('label', {style: 'margin:6px 0 0;display:flex;gap:6px;align-items:center'}, od, 'liczy się do odkładania (zakładka Odkładanie)') : '',
        el('div', {klasa: 'rzad', style: 'margin-top:8px'}, el('button', {klasa: 'maly', onclick: async () => { try {
          await wyslij('/api/grupy/' + g.id, 'PUT', {nazwa: n.value, obowiazkowa: ob.checked, odkladanie: od.checked, budzet: b.value === '' ? null : parseFloat(b.value), bez_budzetu: b.value === ''}); rysuj(); } catch (e) { blad(e); } }}, 'Zapisz'),
          el('button', {klasa: 'maly groza', onclick: async () => { if (confirm(`Usunąć grupę „${g.nazwa}”? Jej operacje wrócą do Alertów.`)) { try { await wyslij('/api/grupy/' + g.id, 'DELETE'); rysuj(); } catch (e) { blad(e); } } }}, 'Usuń'))));
    });
    const nowa = el('input', {placeholder: 'Nazwa nowej grupy'});
    karta.append(el('div', {klasa: 'rzad', style: 'margin-top:10px'}, nowa, el('button', {klasa: 'maly waski', onclick: async () => { try { await wyslij('/api/grupy', 'POST', {nazwa: nowa.value, typ}); rysuj(); } catch (e) { blad(e); } }}, 'Dodaj')));
    kont.append(karta);
  });
  const fraza = el('input', {placeholder: 'Sprzedawca, np. Żabka'}), gsel = el('select', {}, gr.filter(g => g.typ === 'wydatek').map(g => el('option', {value: g.id}, g.nazwa)));
  kont.append(el('div', {klasa: 'karta'}, el('h2', {}, 'Moje reguły'), el('p', {klasa: 'info'}, 'Sprzedawca → grupa, bez pytania. Dodajesz sama albo powstają, gdy dwa razy wybierzesz to samo.'),
    reg.map(r => el('div', {klasa: 'wiersz'}, el('div', {}, r.fraza, el('small', {}, `→ ${r.grupa}${r.aktywna ? '' : ' (uczę się, ' + r.potwierdzenia + '/2)'}`)),
      el('button', {klasa: 'maly groza', onclick: async () => { await wyslij('/api/reguly/' + r.id, 'DELETE'); rysuj(); }}, 'Usuń'))),
    el('div', {style: 'height:8px'}), fraza, el('div', {style: 'height:6px'}), gsel,
    el('button', {klasa: 'duzy jasny', onclick: async () => { try { await wyslij('/api/reguly', 'POST', {fraza: fraza.value, grupa_id: gsel.value}); rysuj(); } catch (e) { blad(e); } }}, 'Dodaj regułę')));
  kont.append(el('button', {klasa: 'duzy jasny', onclick: () => {Logowanie.wyloguj(); start();}}, 'Wyloguj'));
  return kont;
}

const WIDOKI = {przeglad, wplywy: () => listaGrup('wplyw'), wydatki: () => listaGrup('wydatek'), odkladanie, alerty, support, wiecej};
function idz(z) { stan.zakladka = z; stan.otwarta = null; rysuj(); window.scrollTo(0, 0); }
function menu() {
  $('menu').replaceChildren(...ZAKLADKI.map(([k, ik, nazwa]) => el('button', {klasa: stan.zakladka === k ? 'on' : '', onclick: () => idz(k)},
    el('span', {klasa: 'ik'}, ik), nazwa, k === 'alerty' && stan.alerty ? el('span', {klasa: 'odznaka'}, String(stan.alerty)) : '')));
}
async function rysuj() {
  document.querySelector('.miesiac').hidden = stan.zakladka === 'odkladanie';
  const [r, m] = stan.miesiac.split('-'); $('mies').textContent = `${MIES[+m - 1]} ${r}`; menu();
  try { $('tresc').replaceChildren(await WIDOKI[stan.zakladka]()); menu(); poRysowaniu.forEach(f => { try { f(); } catch (e) { console.error(e); } }); } catch (e) { $('tresc').replaceChildren(el('div', {klasa: 'karta blad'}, e.message)); }
}
function zmienMiesiac(d) { const [r, m] = stan.miesiac.split('-').map(Number); const n = new Date(r, m - 1 + d, 1); stan.miesiac = `${n.getFullYear()}-${String(n.getMonth() + 1).padStart(2, '0')}`; rysuj(); }
function start() {
  const zal = Logowanie.czyZalogowany(); $('logowanie').hidden = zal; $('aplikacja').hidden = !zal; if (zal) { rysuj(); wczytajDostosowania(); }
}
$('fl').onsubmit = async e => { e.preventDefault(); $('blad').textContent = '';
  try { await Logowanie.zaloguj($('e').value, $('h').value); $('h').value = ''; start(); } catch (x) { $('blad').textContent = x.message; } };
$('poprz').onclick = () => zmienMiesiac(-1); $('nast').onclick = () => zmienMiesiac(1);
start();
