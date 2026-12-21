// Logowanie (Firebase Auth przez REST). Sesja w localStorage, odświeżana automatycznie.
const Logowanie = (() => {
  let apiKey = null;
  const S = () => JSON.parse(localStorage.getItem('sesja') || 'null');
  const zapisz = s => localStorage.setItem('sesja', JSON.stringify(s));
  async function klucz() {
    if (!apiKey) apiKey = (await (await fetch('/api/konfiguracja')).json()).apiKey;
    return apiKey;
  }
  async function zaloguj(email, haslo) {
    const r = await fetch('https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=' + await klucz(), {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({email, password: haslo, returnSecureToken: true})});
    const d = await r.json();
    if (!r.ok) throw new Error('Zły e-mail lub hasło');
    zapisz({token: d.idToken, refresh: d.refreshToken, do: Date.now() + (d.expiresIn - 60) * 1000});
  }
  async function token() {
    let s = S(); if (!s) return null;
    if (Date.now() > s.do) {
      const r = await fetch('https://securetoken.googleapis.com/v1/token?key=' + await klucz(), {
        method: 'POST', headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: 'grant_type=refresh_token&refresh_token=' + encodeURIComponent(s.refresh)});
      const d = await r.json();
      if (!r.ok) { wyloguj(); return null; }
      s = {token: d.id_token, refresh: d.refresh_token, do: Date.now() + (d.expires_in - 60) * 1000};
      zapisz(s);
    }
    return s.token;
  }
  function wyloguj() { localStorage.removeItem('sesja'); }
  async function api(url, opcje = {}) {
    const t = await token();
    const h = {...(opcje.headers || {}), Authorization: 'Bearer ' + t};
    if (opcje.json !== undefined) { h['Content-Type'] = 'application/json'; opcje = {...opcje, body: JSON.stringify(opcje.json)}; }
    const r = await fetch(url, {...opcje, headers: h});
    if (r.status === 401) { wyloguj(); location.reload(); }
    return r;
  }
  return {zaloguj, wyloguj, api, czyZalogowany: () => !!S()};
})();
