/* Portföy ekranları. Rakamlar hesap.js'ten, işlemler Firebase'deki defterden, fiyatlar Worker'dan gelir. */
(function () {
  'use strict';
  var H = window.Hesap, NAKIT = H.NAKIT;
  var FIYAT_URL = 'https://fiyat.xfranerxx.workers.dev/', BILDIRIM_URL = 'https://yatirim-bildirim.xfranerxx.workers.dev';
  var $ = function (i) { return document.getElementById(i); };
  var D = { sepetler: [], defter: [], ayar: {}, bildirim: {}, tanim: [], skor: null, gecmis: {}, fiyat: {}, kur: null, kurKaynak: '', canli: null,
    sepetHazir: false, defterHazir: false, sayfa: 'ozet', acik: {}, duzen: null, hepsi: false, puanAcik: null, haric: {}, mod: 'tek', guc: 1, aboneMi: null, bDurum: null };
  var POZ = {};
  try { var yt = JSON.parse(localStorage.getItem('tercih') || '{}'); ['mod', 'guc', 'haric'].forEach(function (k) { if (yt[k] != null) D[k] = yt[k]; }); } catch (e) {}
  function tercih() { try { localStorage.setItem('tercih', JSON.stringify({ mod: D.mod, guc: D.guc, haric: D.haric })); } catch (e) {} }

  /* ---------- biçim ---------- */
  var esc = function (x) { return String(x == null ? '' : x).replace(/[&<>"']/g, function (c) { return '&#' + c.charCodeAt(0) + ';'; }); };
  var sayi = function (n, d) { d = d || 0; var s = Math.abs(n).toLocaleString('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d }); return (n < 0 && /[1-9]/.test(s) ? '−' : '') + s; };
  var birim = function (p) { return p === 'USD' ? ' $' : ' ₺'; };
  var para = function (n, p, d) { return sayi(n, d) + birim(p); };
  var arti = function (n, f) { return (n > 0 && /[1-9]/.test(f(n)) ? '+' : '') + f(n); };
  var yuzde = function (x, d) { d = d == null ? 1 : d; var s = sayi(Math.abs(x) * 100, d); return (/[1-9]/.test(s) ? (x < 0 ? '−' : '+') : '') + '%' + s; };
  var oran = function (x, d) { return '%' + sayi(x * 100, d == null ? 1 : d); };
  var renk = function (n) { return n > 0 ? 'arti' : n < 0 ? 'eksi' : ''; };
  var adetY = function (n) { return n.toLocaleString('tr-TR', { maximumFractionDigits: n >= 100 ? 2 : 4 }); };
  var fiyatY = function (n, p) { return para(n, p, 2); };
  var bugun = function () { var t = new Date(); return t.getFullYear() + '-' + String(t.getMonth() + 1).padStart(2, '0') + '-' + String(t.getDate()).padStart(2, '0'); };
  var tarihY = function (t, yil) { var p = t.split('-'); return new Date(+p[0], +p[1] - 1, +p[2]).toLocaleDateString('tr-TR', yil === false ? { day: 'numeric', month: 'short' } : { day: 'numeric', month: 'short', year: 'numeric' }); };
  function okuAdet(x) { x = String(x || '').replace(/\s/g, ''); return x.indexOf(',') >= 0 ? oku(x) : (parseFloat(x) || 0); }   // adette nokta her zaman ondalık
  function oku(x) {                           // "1.234,56", "1234.56", "32.000" hepsi
    x = String(x == null ? '' : x).replace(/[\s₺$]/g, ''); if (!x) return 0;
    if (x.indexOf(',') >= 0) x = x.replace(/\./g, '').replace(',', '.'); else if (/^[1-9]\d{0,2}(\.\d{3})+$/.test(x)) x = x.replace(/\./g, '');
    var n = parseFloat(x); return isFinite(n) ? n : 0;
  }
  var mz; function mesaj(m, sure) { var t = $('mesaj'); t.textContent = m; t.className = 'gor'; clearTimeout(mz); mz = setTimeout(function () { t.className = ''; }, sure || 4500); }

  /* ---------- varlık bilgisi ---------- */
  var tanim = function (ad) { return D.tanim.find(function (x) { return x.ad === ad; }) || {}; };
  var paraB = function (ad) { return ad === NAKIT ? 'USD' : (tanim(ad).para || 'TL'); };
  var kisa = function (ad) { return ad === NAKIT ? 'Nakit dolar' : ad.replace(' (fon)', ' fonu').replace(/ \((altın|Nvidia|Alphabet)\)$/, ''); };
  var tamAdet = function (ad) { var t = tanim(ad).tip; return t === 'BIST' || t === 'fon'; };
  function fiyat(ad) {
    if (ad === NAKIT) return 1;
    var c = D.fiyat[ad]; if (c && c.p > 0) return c.p;
    var v = D.skor && D.skor.varliklar.find(function (x) { return x.ad === ad; }); if (v && v.fiyat > 0) return v.fiyat;
    return H.fiyatGun(D.gecmis[ad], bugun());
  }
  function degisim(ad) {
    var c = D.fiyat[ad]; if (c && c.p > 0 && c.o > 0) return c.p / c.o - 1;
    var v = D.skor && D.skor.varliklar.find(function (x) { return x.ad === ad; }); return v && v.gun_degisim != null ? v.gun_degisim / 100 : null;
  }
  var tl = function (n, p) { return p === 'USD' ? n * (D.kur || 0) : n; };
  /* Enflasyon tek yerden: ayar/enflasyon {tl, usd, oto}. Sepet, alım para birimine göre birini kullanır. oto: son açıklanan resmî oran. */
  function enfOran(b) {
    var e = D.ayar.enflasyon || {}, k = b === 'USD' ? 'usd' : 'tl', r = D.resmi && D.resmi[k];
    return e.oto && r ? +r.oran : e[k] != null ? +e[k] : k === 'usd' ? 5 : 50;
  }
  function sepetler() {
    var bagli = {}, L = D.sepetler.map(function (s) { return Object.assign({}, s, { yillik: enfOran(s.currency) }); }); L.forEach(function (s) { H.sepetVarliklari(s).forEach(function (a) { bagli[a] = 1; }); });
    Object.keys(POZ).forEach(function (a) { if (!bagli[a] && POZ[a].adet > 0) L.push({ id: '_' + a, name: a, currency: paraB(a), oto: a, yillik: enfOran(paraB(a)), hedef: paraB(a) === 'USD' ? 5 : 15 }); });
    return L;
  }
  var sepetBul = function (ad) { return sepetler().find(function (s) { return H.sepetVarliklari(s).indexOf(ad) >= 0; }) || {}; };
  var sepetAd = function (s) { return s.name === NAKIT ? 'Nakit dolar' : s.name; };
  var hazir = function () { return D.sepetHazir && D.defterHazir && D.ayarHazir && (D.resmi || D.resmiYok || !(D.ayar.enflasyon || {}).oto) && D.tanim.length && D.kur && (D.skor || D.canli); };

  /* ---------- toplam ---------- */
  function toplam() {
    var r = { deger: 0, mal: 0, seans: 0, seansVar: false, real: 0, tem: 0, kom: 0, basabas: 0, hedef: 0, usd: 0, eksik: [], s: [] };
    Object.keys(POZ).forEach(function (ad) {
      var p = POZ[ad], b = paraB(ad); r.real += tl(p.real, b); r.tem += tl(p.tem, b); r.kom += tl(p.kom, b);
      if (!(p.adet > 0)) return;
      var f = fiyat(ad); if (!f) { r.eksik.push(ad); return; }
      var v = tl(p.adet * f, b), d = ad === NAKIT ? 0 : degisim(ad); r.deger += v; r.mal += tl(p.mal, b); if (b === 'USD') r.usd += v;
      if (d) { r.seans += v - v / (1 + d); r.seansVar = true; }
    });
    sepetler().forEach(function (s) {
      var o = H.sepetOzet(s, POZ, fiyat, bugun()), b = s.currency === 'USD' ? 'USD' : 'TL';
      r.basabas += tl(o.basabas, b); r.hedef += tl(o.hedef, b); r.s.push({ s: s, o: o, b: b, tl: tl(o.deger, b) });
    });
    return r;
  }

  /* ---------- Özet ---------- */
  function cizOzet() {
    var T = toplam(), kz = T.deger - T.mal, sat = function (ad, deger, ek) { return '<div><dt>' + ad + '</dt><dd>' + deger + (ek ? '<small>' + ek + '</small>' : '') + '</dd></div>'; };
    var P = function (n) { return para(n, 'TL'); };
    $('oToplam').innerHTML = '<p class="soluk">Toplam değer</p><p class="toplam">' + P(T.deger) + '</p><p class="soluk">' + para(T.deger / D.kur, 'USD') + ', kur ' + sayi(D.kur, 2) + '</p><dl class="kunye">' +
      sat('Kâr / zarar', '<span class="' + renk(kz) + '">' + arti(kz, P) + '</span>', '<span class="' + renk(kz) + '">' + yuzde(kz / T.mal) + '</span>') +
      (T.seansVar ? sat('Son seans', '<span class="' + renk(T.seans) + '">' + arti(T.seans, P) + '</span>', '<span class="' + renk(T.seans) + '">' + yuzde(T.seans / (T.deger - T.seans)) + '</span>') : '') +
      sat('Kalan maliyet', P(T.mal)) + sat('Gerçekleşen kâr', '<span class="' + renk(T.real) + '">' + arti(T.real, P) + '</span>') +
      (T.tem ? sat('Temettü', P(T.tem)) : '') + (T.kom ? sat('Ödenen komisyon', P(T.kom)) : '') +
      sat('Enflasyon başabaşı', P(T.basabas), yuzde(T.deger / T.basabas - 1)) + sat('Hedef satış', P(T.hedef), yuzde(T.deger / T.hedef - 1)) + '</dl>' +
      '<p class="not" style="margin-top:10px">Dolar varlıklar bugünkü kurla çevrildi, kur kazancı kâra dahil değil.' + (T.eksik.length ? ' Fiyatı alınamayan: ' + esc(T.eksik.map(kisa).join(', ')) + '.' : '') + '</p>';
    cizDukkan(T.deger);
    var enb = Math.max.apply(null, T.s.map(function (x) { return x.tl; }).concat([1]));
    $('oDagilim').innerHTML = '<h2>Dağılım</h2>' + T.s.filter(function (x) { return x.tl > 0; }).sort(function (a, b) { return b.tl - a.tl; }).map(function (x) {
      var k = x.o.deger / x.o.mal - 1;
      return '<div class="pay"><span class="kalin">' + esc(sepetAd(x.s)) + '</span><span>' + P(x.tl) + '</span><span class="soluk">' + oran(x.tl / T.deger) + '</span><span class="' + renk(k) + '">' + (x.s.oto === NAKIT ? '' : yuzde(k)) + '</span><div class="cubuk"><i style="width:' + (100 * x.tl / enb).toFixed(1) + '%"></i></div></div>';
    }).join('') + '<p class="not">Dolar varlıklar ' + oran(T.usd / T.deger, 0) + ', TL varlıklar ' + oran(1 - T.usd / T.deger, 0) + '.</p>';
    $('oFiyat').innerHTML = '<h2>Fiyatlar</h2><div class="fiyatlar">' + D.tanim.map(function (v) {
      var f = fiyat(v.ad), d = degisim(v.ad); if (!f) return '';
      return '<div><span>' + esc(kisa(v.ad)) + '</span><span>' + fiyatY(f, v.para) + '</span><span class="' + renk(d) + '">' + (d == null ? '' : yuzde(d)) + '</span></div>';
    }).join('') + '</div><p class="not">Hisseler yaklaşık 15 dakika gecikmeli, YAY günde bir kez güncellenir. NVDAB ve GOOGLB için Nvidia ve Alphabet hisse fiyatı kullanılır.</p>';
    if ($('oGecmis').open) cizGecmis();
  }

  function dukkanSvg(p) {
    p = Math.max(0, Math.min(1, p)); var ust = 40, alt = 136, h = (alt - ust) * (1 - p), y = ust + h, d = '';
    for (var i = ust + 8; i < y - 1; i += 8) d += 'M20 ' + i + 'H160';
    return '<svg viewBox="0 0 180 146" role="img" aria-label="Kepengi ' + oran(p) + ' açılmış dükkân"><rect x="8" y="6" width="164" height="134" fill="#2a3f4b"/><rect x="20" y="' + ust + '" width="140" height="' + (alt - ust) + '" fill="#f7d58a"/>' +
      '<path d="M32 ' + alt + 'V112h34v24M78 ' + alt + 'v-34h24v34M114 ' + alt + 'V108h34v28" fill="#c98f2b"/>' +
      '<rect x="20" y="' + ust + '" width="140" height="' + h.toFixed(1) + '" fill="#7d929d"/><path d="' + d + '" stroke="#5f7480" stroke-width="1.5"/><rect x="20" y="' + (y - 4).toFixed(1) + '" width="140" height="4" fill="#4a5e69"/>' +
      '<rect x="4" y="10" width="172" height="25" rx="2" fill="#f2b640"/><text x="90" y="28" text-anchor="middle" font-family="Archivo" font-weight="800" font-size="16" fill="#22190a" style="font-stretch:118%">Dükkân</text><rect x="0" y="136" width="180" height="6" fill="#3d5460"/></svg>';
  }
  var milyon = function (n) { return (n / 1e6).toLocaleString('tr-TR', { maximumFractionDigits: 2 }) + ' milyon ₺'; };
  function cizDukkan(deger) {
    var h = D.ayar.hedef || {}, alt = +h.alt || 0, ust = +h.ust || alt, ay = +h.aylik || 0, el = $('oDukkan');
    if (!alt) { el.innerHTML = '<h2>Dükkân hedefi</h2><p class="not">Hedef tutarını Ayarlar bölümünden gir, ne kadar yol kaldığı burada görünsün.</p>'; return; }
    var sure = function (r, t) { var n = H.hedefAy(deger, ay, r, t); return n === Infinity ? 'ulaşmaz' : n < 1 ? 'ulaşıldı' : sayi(n / 12, n < 120 ? 1 : 0) + ' yıl'; }, iki = ust > alt;
    el.innerHTML = '<h2>Dükkân hedefi</h2><div class="dukkan">' + dukkanSvg(deger / alt) + '<div><p class="oran">' + oran(deger / alt) + '</p><p>' + milyon(alt) + ' hedefinin</p><p class="soluk">Kalan ' + milyon(Math.max(0, alt - deger)) + (iki ? '<br>' + milyon(ust) + ' için ' + oran(deger / ust) : '') + '</p></div></div>' +
      '<table style="margin-top:14px"><thead><tr><th>Enflasyon üstü yıllık getiri</th><th>' + milyon(alt).replace(' ₺', '') + '</th>' + (iki ? '<th>' + milyon(ust).replace(' ₺', '') + '</th>' : '') + '</tr></thead><tbody>' +
      [0, 0.05, 0.1, 0.15].map(function (r) { return '<tr><td>' + (r ? oran(r, 0) : 'Yok, yalnızca enflasyon kadar') + '</td><td>' + sure(r, alt) + '</td>' + (iki ? '<td>' + sure(r, ust) + '</td>' : '') + '</tr>'; }).join('') + '</tbody></table>' +
      '<p class="not" style="margin-top:10px">Ayda ' + para(ay, 'TL') + ' ile, bu tutarın da enflasyon kadar arttığı varsayımıyla. Hedef bugünkü parayla. %5 getiriyle 10 yılda ulaşmak için ayda ' + para(Math.ceil(H.gerekliAylik(deger, 120, 0.05, alt) / 500) * 500, 'TL') + ' gerekir. Tahmindir, garanti değildir.</p>';
  }
  function cizGecmis() {
    var s = H.degerSerisi(D.defter, D.gecmis, paraB, bugun()), T = toplam(); s.push({ t: bugun(), d: T.deger, m: T.mal });
    if (s.length < 3) { $('oGecmisIc').innerHTML = '<p class="not">Geçmiş fiyat verisi henüz yüklenmedi.</p>'; return; }
    grafik($('oGecmisIc'), s.map(function (x) { return x.t; }), [{ ad: 'Değer', renk: 'var(--s1)', v: s.map(function (x) { return x.d; }) }, { ad: 'Kalan maliyet', renk: 'var(--soluk)', kesik: 1, v: s.map(function (x) { return x.m; }) }], 'TL');
    $('oGecmisIc').insertAdjacentHTML('beforeend', '<p class="not">Defterdeki adetlerle o günün kapanış fiyatı ve kurundan hesaplanır. YAY fiyat geçmişi ' + tarihY(s[0].t) + ' tarihinde başladığı için öncesi yok.</p>');
  }

  /* ---------- çizgi grafik ---------- */
  function grafik(el, T, S, b, isaret) {
    var W = Math.max(300, Math.min(el.clientWidth || 360, 1048)), HH = W > 600 ? 260 : 210, sol = 8, sag = 8, ust = 12, alt = 24, n = T.length;
    var hep = [].concat.apply([], S.map(function (s) { return s.v; })).filter(function (x) { return x != null; }), mn = Math.min.apply(null, hep), mx = Math.max.apply(null, hep), pay = (mx - mn || mx * 0.1 || 1) * 0.08; mn -= pay; mx += pay;
    var ham = (mx - mn) / 4.5, us = Math.pow(10, Math.floor(Math.log10(ham))), adim = [1, 2, 2.5, 5, 10].map(function (k) { return k * us; }).find(function (k) { return k >= ham; });
    var x = function (i) { return sol + (W - sol - sag) * (n > 1 ? i / (n - 1) : 0); }, y = function (v) { return ust + (HH - ust - alt) * (1 - (v - mn) / (mx - mn)); };
    var g = '', yazi = ''; for (var v = Math.ceil(mn / adim) * adim; v <= mx; v += adim) g += '<path d="M' + sol + ' ' + y(v).toFixed(1) + 'H' + (W - sag) + '" stroke="var(--cizgi)"/>', yazi += '<text x="' + sol + '" y="' + (y(v) - 4).toFixed(1) + '">' + sayi(v) + '</text>';
    var et = W > 600 ? 6 : 3, uzun = H.gunNo(T[n - 1]) - H.gunNo(T[0]) > 400; for (var i = 0; i <= et; i++) { var j = Math.round(i * (n - 1) / et); g += '<text x="' + x(j).toFixed(1) + '" y="' + (HH - 6) + '" text-anchor="' + (i === 0 ? 'start' : i === et ? 'end' : 'middle') + '">' + (uzun ? new Date(T[j] + 'T12:00').toLocaleDateString('tr-TR', { month: 'short', year: 'numeric' }) : tarihY(T[j], false)) + '</text>'; }
    S.forEach(function (s) { var d = '', kalk = true; s.v.forEach(function (v, i) { if (v == null) { kalk = true; return; } d += (kalk ? 'M' : 'L') + x(i).toFixed(1) + ' ' + y(v).toFixed(1); kalk = false; }); g += '<path d="' + d + '" fill="none" stroke="' + s.renk + '" stroke-width="2" stroke-linejoin="round"' + (s.kesik ? ' stroke-dasharray="5 4"' : '') + '/>'; });
    (isaret || []).forEach(function (m) { var X = x(m.i), Y = y(S[0].v[m.i]), u = m.tur === 'al'; g += '<path d="M' + X.toFixed(1) + ' ' + (u ? Y + 5 : Y - 5).toFixed(1) + 'l5 ' + (u ? 9 : -9) + 'h-10z" fill="var(--' + (u ? 'arti' : 'eksi') + ')" stroke="var(--zemin)" stroke-width="1.5"/>'; }); g += yazi;
    el.innerHTML = '<div class="lejant">' + S.map(function (s) { return '<span style="--r:' + s.renk + '">' + s.ad + '</span>'; }).join('') + (isaret && isaret.length ? '<span style="--r:var(--arti)">Al bölgesine giriş ▲</span><span style="--r:var(--eksi)">Sat bölgesine giriş ▼</span>' : '') + '</div><div class="grafik"><svg viewBox="0 0 ' + W + ' ' + HH + '" role="img" aria-label="' + S.map(function (s) { return s.ad + ' ' + para(s.v[n - 1], b); }).join(', ') + '">' + g + '<path class="im" stroke="var(--yazi)" stroke-width="1" d=""/></svg><div class="ipucu" hidden></div></div>';
    var k = el.querySelector('.grafik'), ip = k.querySelector('.ipucu'), im = k.querySelector('.im');
    k.onpointermove = k.onpointerdown = function (e) {
      var r = k.getBoundingClientRect(), i = Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left) / r.width * W - sol) / (W - sol - sag) * (n - 1))));
      im.setAttribute('d', 'M' + x(i) + ' ' + ust + 'V' + (HH - alt)); ip.hidden = false;
      ip.innerHTML = '<b>' + tarihY(T[i]) + '</b>' + S.map(function (s) { return s.v[i] == null ? '' : '<br>' + s.ad + ' ' + para(s.v[i], b); }).join('');
      if (i > n / 2) { ip.style.left = 'auto'; ip.style.right = (r.width - x(i) / W * r.width + 8) + 'px'; } else { ip.style.right = 'auto'; ip.style.left = (x(i) / W * r.width + 8) + 'px'; }
    };
    k.onpointerleave = function () { ip.hidden = true; im.setAttribute('d', ''); };
  }

  /* ---------- Varlıklar ---------- */
  function cizVarlik() {
    var L = toplam().s.filter(function (x) { return x.o.mal > 0 || x.o.real; }), sira = $('vSira').value;
    L.sort(function (a, b) { return sira === 'deger' ? b.tl - a.tl : sira === 'zarar' ? a.o.deger / a.o.mal - b.o.deger / b.o.mal : a.o.deger / a.o.hedef - b.o.deger / b.o.hedef; });
    $('vListe').innerHTML = L.map(function (x) {
      var s = x.s, o = x.o, b = x.b, kz = o.deger - o.mal, nakit = s.oto === NAKIT, acik = !!D.acik[s.id], u = Math.max(o.hedef, o.deger, 1);
      return '<article class="sepet"><button data-sepet="' + esc(s.id) + '" aria-expanded="' + acik + '"><span class="ad">' + esc(sepetAd(s)) + '</span><span class="sag kalin">' + para(o.deger, b, b === 'USD' ? 2 : 0) + '</span><span class="soluk">' + esc(s.platform || '') + '</span><span class="sag">' +
        (nakit ? '' : '<span class="' + renk(kz) + '">' + arti(kz, function (n) { return para(n, b); }) + ' ' + yuzde(kz / o.mal) + '</span>') + '</span>' +
        (nakit ? '' : '<span class="olcek" aria-hidden="true"><i style="width:' + (100 * o.deger / u).toFixed(1) + '%"></i><b style="left:' + (100 * o.basabas / u).toFixed(1) + '%"></b><b class="h" style="left:calc(' + (100 * o.hedef / u).toFixed(1) + '% - 2px)"></b></span><span class="soluk">Hedefe göre ' + yuzde(o.deger / o.hedef - 1) + '</span><span class="soluk sag">Son alım ' + (o.sonAlim ? tarihY(o.sonAlim, o.sonAlim.slice(0, 4) !== bugun().slice(0, 4)) : 'yok') + '</span>') + '</button>' + (acik ? '<div class="ic">' + sepetIc(s, o, b, nakit) + '</div>' : '') + '</article>';
    }).join('');
    L.forEach(function (x) { var el = document.querySelector('[data-grafik="' + CSS.escape(x.s.id) + '"]'); if (el) sepetGrafik(el, x.s, x.b); });
    cizIslem();
  }
  function sepetIc(s, o, b, nakit) {
    var P = function (n) { return para(n, b, 2); }, sat = function (a, d) { return '<div><dt>' + a + '</dt><dd>' + d + '</dd></div>'; };
    var t = nakit ? '' : '<div class="kaydir"><table><thead><tr><th>Varlık</th><th>Adet</th><th>Ort. maliyet</th><th>Fiyat</th><th>Fark</th></tr></thead><tbody>' + o.kalemler.map(function (ad) {
      var p = POZ[ad], f = fiyat(ad), k = p.mal > 0 && f ? p.adet * f / p.mal - 1 : null;
      return '<tr><td class="kalin">' + esc(kisa(ad)) + (p.tah ? ' <span class="soluk">tahmini</span>' : '') + '</td><td>' + adetY(p.adet) + '</td><td>' + sayi(p.mal / p.adet, 2) + '</td><td>' + (f ? sayi(f, 2) : 'yok') + '</td><td class="' + renk(k) + '">' + (k == null ? '' : yuzde(k)) + '</td></tr>';
    }).join('') + '</tbody></table></div>';
    return t + '<dl class="kunye">' + sat('Kalan maliyet', P(o.mal)) + (nakit ? '' : sat('Enflasyon başabaşı', P(o.basabas) + ' <small class="' + renk(o.deger - o.basabas) + '">' + yuzde(o.deger / o.basabas - 1) + '</small>') +
      sat('Hedef satış', P(o.hedef) + ' <small class="' + renk(o.deger - o.hedef) + '">' + yuzde(o.deger / o.hedef - 1) + '</small>') + (o.deger < o.hedef ? sat('Hedefe ulaşmak için gereken artış', yuzde(o.hedef / o.deger - 1)) : '') +
      (b === 'USD' ? sat('Hedefin TL karşılığı', para(tl(o.hedef, b), 'TL')) : '') + sat('Ağırlıklı ortalama süre', o.vade + ' gün') + (o.xirr != null ? sat('Yıllık verim (XIRR)', '<span class="' + renk(o.xirr) + '">' + yuzde(o.xirr) + '</span>') : '')) +
      (Math.abs(o.real) > 0.005 ? sat('Gerçekleşen kâr', '<span class="' + renk(o.real) + '">' + arti(o.real, P) + '</span>') : '') + (o.tem ? sat('Temettü', P(o.tem)) : '') + '</dl>' + (nakit ? '' : '<div data-grafik="' + esc(s.id) + '" style="margin-top:16px"></div>');
  }
  function sepetGrafik(el, s, b) {
    var V = H.sepetVarliklari(s), d = D.defter.filter(function (e) { return V.indexOf(e.a) >= 0; }); if (!d.length) return;
    var a = H.gunNo(H.sirala(d)[0].t), z = H.gunNo(bugun()), adim = Math.max(1, Math.ceil((z - a) / 80)), T = []; for (var n = z; n >= a; n -= adim) T.unshift(H.gunStr(n));
    var dg = [], bb = [], hd = [];
    T.forEach(function (t) { var son = t === bugun(), o = H.sepetOzet(s, H.pozisyonlar(d, t), function (ad) { return son ? fiyat(ad) : H.fiyatGun(D.gecmis[ad], t); }, t); dg.push(o.eksik || !o.deger ? null : o.deger); bb.push(o.basabas); hd.push(o.hedef); });
    if (T.length > 2) grafik(el, T, [{ ad: 'Değer', renk: 'var(--s1)', v: dg }, { ad: 'Başabaş', renk: 'var(--s3)', v: bb }, { ad: 'Hedef satış', renk: 'var(--s2)', v: hd }], b);
  }
  var TUR = { al: 'Alım', sat: 'Satım', tem: 'Temettü' };
  function cizIslem() {                       // aynı gün aynı varlıkta parça parça gerçekleşen emirler tek satırda toplanır
    var G = [], M = {}; H.sirala(D.defter).reverse().forEach(function (e) {
      var k = e.t + '|' + e.a + '|' + e.k, uyum = e.k === 'al' && !Number(e.adet); if (!uyum && M[k]) M[k].push(e); else { var g = [e]; if (!uyum) M[k] = g; G.push(g); }
    });
    var topla = function (g, x) { return g.reduce(function (s, e) { return s + Number(e[x] || 0); }, 0); };
    var satir = function (e, n, alt, sinif, ozl) { return '<button class="islem' + (sinif || '') + '" ' + ozl + '><span>' + alt.ad + '</span><span class="sag kalin">' + para(alt.tutar, paraB(e.a), 2) + '</span><small>' + alt.not + '</small><small class="sag">' + (n || !alt.adet ? '' : adetY(alt.adet) + ' × ' + sayi(alt.fiyat, 2)) + '</small></button>'; };
    var tek = function (e, sinif) {
      var n = e.a === NAKIT, ad = n ? (e.k === 'sat' ? 'Nakit çıkışı' : 'Nakit girişi') : (!Number(e.adet) && e.k === 'al' ? 'Maliyet uyumu' : TUR[e.k]) + ', ' + kisa(e.a);
      return satir(e, n, { ad: esc(ad) + (e.tah ? ' <small>tahmini</small>' : ''), tutar: Number(e.tutar), not: tarihY(e.t) + (e.not ? ', ' + esc(e.not) : ''), adet: Number(e.adet), fiyat: Number(e.fiyat) }, sinif, 'data-islem="' + esc(e.id) + '"') +
        (D.duzen === e.id ? '<div class="duzen">' + (n || !Number(e.adet) || e.k === 'tem' ? '' : '<label style="flex:1;min-width:130px">Fiyatı düzelt<input inputmode="decimal" id="dFiyat" value="' + String(e.fiyat).replace('.', ',') + '"></label><button class="dugme" data-fiyat="' + esc(e.id) + '">Kaydet</button>') + '<button class="dugme sil" data-sil="' + esc(e.id) + '">İşlemi sil</button></div>' : '');
    };
    $('vIslem').innerHTML = (D.hepsi ? G : G.slice(0, 12)).map(function (g) {
      if (g.length === 1) return tek(g[0]); var e = g[0], n = e.a === NAKIT, k = 'g' + e.t + e.a + e.k, ad = topla(g, 'adet'), t = topla(g, 'tutar');
      return satir(e, n, { ad: esc(n ? (e.k === 'sat' ? 'Nakit çıkışı' : 'Nakit girişi') : TUR[e.k] + ', ' + kisa(e.a)), tutar: t, not: tarihY(e.t) + ', ' + g.length + ' parça', adet: ad, fiyat: ad ? t / ad : 0 }, '', 'data-grup="' + esc(k) + '" aria-expanded="' + !!D.acik[k] + '"') + (D.acik[k] ? '<div class="parca">' + g.map(function (x) { return tek(x); }).join('') + '</div>' : '');
    }).join('') + (G.length > 12 ? '<div class="dugmeler"><button class="dugme" data-hepsi>' + (D.hepsi ? 'Son işlemleri göster' : 'Tümünü göster (' + D.defter.length + ' kayıt)') + '</button></div>' : '');
  }

  /* ---------- işlem ekleme ---------- */
  var yol = function (k) { return database.ref('users/' + auth.currentUser.uid + '/' + k); };
  function defterYaz(fn) {                    // eşzamanlı eklemeleri ezmemek için sunucudaki son hâl üzerinde çalışır
    return yol('defter').transaction(function (c) { if (c === null && D.defter.length) return null; return fn(H.liste(c)); }).then(function (r) { if (!r.committed) throw new Error('yazılamadı'); });
  }
  function formOku() {
    var ad = $('fVarlik').value, k = $('fTur').value, t = $('fTarih').value || bugun(), tutar = oku($('fTutar').value), f = oku($('fFiyat').value), a = okuAdet($('fAdet').value), kom = oku($('fKom').value), tah = 0, n = ad === NAKIT;
    if (n) return { a: ad, k: k === 'sat' ? 'sat' : 'al', t: t, tutar: tutar, adet: tutar, fiyat: 1, kom: 0, tah: 0, tamam: tutar > 0 };
    if (k === 'tem') return { a: ad, k: k, t: t, tutar: tutar, adet: 0, fiyat: 0, kom: kom, tah: 0, tamam: tutar > 0 };
    if (!f && tutar && a) f = tutar / a;
    if (!f) { f = (t < bugun() ? H.fiyatGun(D.gecmis[ad], t) : null) || fiyat(ad) || 0; tah = 1; }
    if (tutar && !a && f) { a = tutar / f; if (tamAdet(ad)) { a = Math.round(a); if (a) f = tutar / a; } } else if (a && !tutar) tutar = a * f;
    return { a: ad, k: k, t: t, tutar: Math.round(tutar * 1e6) / 1e6, adet: Math.round(a * 1e8) / 1e8, fiyat: Math.round(f * 1e6) / 1e6, kom: kom, tah: tah, tamam: tutar > 0 && a > 0 && f > 0 };
  }
  function formCiz() {
    var ad = $('fVarlik').value, k = $('fTur').value, n = ad === NAKIT, b = paraB(ad), o = $('fTur').options;
    o[0].text = n ? 'Para girişi' : 'Alım'; o[1].text = n ? 'Para çıkışı' : 'Satım'; o[2].hidden = n; if (n && k === 'tem') $('fTur').value = k = 'al';
    $('fTutarL').firstChild.data = 'Tutar (' + birim(b).trim() + ')'; $('fFiyatL').hidden = $('fAdetL').hidden = n || k === 'tem';
    $('fNakitL').hidden = n || b !== 'USD'; var e = formOku();
    if (!e.tamam) { $('fOzet').textContent = n || k === 'tem' ? '' : 'Tutar veya adet yaz. Fiyat boşsa o günün kapanışı kullanılır ve kayıt tahmini olur.'; return; }
    var y = ''; if (k === 'sat' && !n && POZ[ad] && e.adet > POZ[ad].adet + 1e-8) y = ' Elindeki adetten fazla: ' + adetY(POZ[ad].adet) + '.';
    $('fOzet').textContent = n || k === 'tem' ? para(e.tutar, b, 2) + ', ' + tarihY(e.t) : adetY(e.adet) + ' adet × ' + fiyatY(e.fiyat, b) + ' = ' + para(e.tutar, b, 2) + (e.tah ? ' (fiyat tahmini)' : '') + '.' + y;
  }
  function formKaydet(ev) {
    ev.preventDefault(); var e = formOku(), p = POZ[e.a];
    if (!e.tamam) return mesaj('Tutar veya adet yaz.');
    if (e.k === 'sat' && (!p || e.adet > p.adet + 1e-8)) return mesaj('Elindeki miktardan fazla satış girilemez.');
    var ayni = D.defter.find(function (x) { return x.a === e.a && x.k === e.k && x.t === e.t && Math.abs(x.tutar - e.tutar) < 0.01; });
    if (ayni && !confirm('Aynı gün, aynı tutarda bir işlem zaten var. Yine de eklensin mi?')) return;
    delete e.tamam; e.id = 'u' + Date.now().toString(36); var yeni = [e];
    if (paraB(e.a) === 'USD' && e.a !== NAKIT && $('fNakit').checked) {
      var net = e.k === 'al' ? e.tutar + e.kom : e.tutar - e.kom;
      yeni.push({ id: e.id + 'n', t: e.t, a: NAKIT, k: e.k === 'al' ? 'sat' : 'al', tutar: net, adet: net, fiyat: 1, kom: 0, tah: 0, bag: e.id, not: kisa(e.a) + ' ' + { al: 'alımı', sat: 'satışı', tem: 'temettüsü' }[e.k] });
    }
    defterYaz(function (L) { var v = {}; L.forEach(function (x) { v[x.id] = 1; }); return L.concat(yeni.filter(function (x) { return !v[x.id]; })); }).then(function () {
      ['fTutar', 'fFiyat', 'fAdet', 'fKom'].forEach(function (i) { $(i).value = ''; }); formAc(false); mesaj('İşlem kaydedildi.');
    }).catch(function () { mesaj('İşlem kaydedilemedi. Bağlantını kontrol edip yeniden dene.'); });
  }
  function formAc(a) { $('vForm').hidden = !a; $('vEkleAc').setAttribute('aria-expanded', a); if (a) { $('fTarih').value = bugun(); formCiz(); $('fVarlik').focus(); } }
  function islemSil(id) {
    var n = D.defter.filter(function (x) { return x.bag === id; }).length;
    if (!confirm(n ? 'İşlem ve bağlı nakit kaydı silinsin mi?' : 'Bu işlem silinsin mi?')) return;
    defterYaz(function (L) { return L.filter(function (x) { return x.id !== id && x.bag !== id; }); }).then(function () { D.duzen = null; mesaj('İşlem silindi.'); }).catch(function () { mesaj('Silinemedi. Bağlantını kontrol et.'); });
  }
  function fiyatDuzelt(id, v) {
    v = oku(v); if (!(v > 0)) return mesaj('Geçerli bir fiyat yaz.');
    defterYaz(function (L) { return L.map(function (x) { if (x.id !== id) return x; x = Object.assign({}, x, { fiyat: v, tah: 0 }); if (tamAdet(x.a)) x.tutar = Math.round(x.adet * v * 100) / 100; else x.adet = Math.round(x.tutar / v * 1e8) / 1e8; return x; }); })
      .then(function () { D.duzen = null; mesaj('Fiyat düzeltildi.'); }).catch(function () { mesaj('Kaydedilemedi. Bağlantını kontrol et.'); });
  }

  /* ---------- Maaş günü ---------- */
  function puanK(ad) { var v = puanV(ad); return v.puan == null ? '' : ' <small style="display:inline">puan ' + v.puan + '</small>'; }
  function cizMaas() {
    var tek = D.mod === 'tek'; $('mTekL').hidden = !tek; $('mTLL').hidden = $('mUSDL').hidden = tek;
    document.querySelectorAll('[data-mod]').forEach(function (x) { x.setAttribute('aria-pressed', x.dataset.mod === D.mod); }); document.querySelectorAll('[data-guc]').forEach(function (x) { x.setAttribute('aria-pressed', +x.dataset.guc === D.guc); });
    if (!hazir()) return;
    var hep = Object.keys(POZ).filter(function (a) { return a !== NAKIT && POZ[a].adet > 0 && POZ[a].mal > 0 && fiyat(a); }).map(function (a) { var p = POZ[a], b = paraB(a), f = fiyat(a); return { ad: a, para: b, fiyat: f, fiyatB: tek ? tl(f, b) : f, ort: p.mal / p.adet, adet: p.adet, mal: p.mal, tam: tamAdet(a) }; });
    var K = hep.filter(function (k) { return !D.haric[k.ad]; }), R = [];
    if (tek) R.push({ b: 'TL', butce: oku($('mTek').value), r: H.bolustur(K, oku($('mTek').value), D.guc) });
    else [['TL', 'mTL'], ['USD', 'mUSD']].forEach(function (g) { var t = oku($(g[1]).value); R.push({ b: g[0], butce: t, r: H.bolustur(K.filter(function (k) { return k.para === g[0]; }), t, D.guc) }); });
    var plat = {}, satir = '', artan = '';
    R.forEach(function (x) {
      x.r.kalemler.forEach(function (k) {
        var s = sepetBul(k.ad), pl = s.platform || 'Diğer', q = plat[pl] || (plat[pl] = { TL: 0, USD: 0 }); q[k.para] += k.tutar;
        satir += '<div class="alis"><input type="checkbox" checked data-haric="' + esc(k.ad) + '" aria-label="' + esc(kisa(k.ad)) + ' pay alsın"><div><b>' + esc(kisa(k.ad)) + '</b> <span class="eksi">' + yuzde(-k.dusus) + '</span>' + puanK(k.ad) + '<small>' + (x.butce > 0 ? (k.al > 0 ? 'Ort. maliyet ' + sayi(k.ort, 2) + ', alımdan sonra ' + sayi(k.yeniOrt, 2) : 'Payı bir adede yetmiyor') : 'Fiyat ' + fiyatY(k.fiyat, k.para) + ', maliyet ' + fiyatY(k.ort, k.para)) + '</small></div><div class="sag">' +
          (x.butce > 0 ? '<span class="miktar">' + (k.tam ? k.al + ' adet' : para(k.tutar, k.para, 2)) + '</span><small>' + (k.tam ? para(k.tutar, 'TL', 0) : adetY(k.al) + ' adet' + (tek ? ', ' + para(k.tutarB, 'TL', 0) : '')) + '</small>' : '<span class="miktar">' + oran(k.oran, 0) + '</span><small>pay</small>') + '</div></div>';
      });
      if (x.r.artan >= 0.01 && x.butce > 0) artan += '<p class="not">Alıma yetmeyip artan: ' + para(x.r.artan, x.b, 2) + '</p>';
    });
    var haric = hep.filter(function (k) { return D.haric[k.ad]; }), kar = K.filter(function (k) { return k.fiyat >= k.ort; }), nk = POZ[NAKIT] ? POZ[NAKIT].adet : 0, bn = plat.Binance && plat.Binance.USD || 0;
    $('mSonuc').innerHTML = '<h2>Alım listesi</h2>' + (satir || '<p class="not">Maliyetinin altında varlık yok, bu ay bölüştürülecek bir şey çıkmadı.</p>') +
      haric.map(function (k) { return '<div class="alis"><input type="checkbox" data-haric="' + esc(k.ad) + '" aria-label="' + esc(kisa(k.ad)) + ' pay alsın"><div class="soluk">' + esc(kisa(k.ad)) + '<small>Listeden çıkardın</small></div><span></span></div>'; }).join('') + artan +
      (R.some(function (x) { return x.butce > 0; }) ? '<dl class="kunye">' + Object.keys(plat).filter(function (p) { return plat[p].TL + plat[p].USD > 0; }).map(function (p) { return '<div><dt>' + esc(p) + '</dt><dd>' + [plat[p].TL ? para(plat[p].TL, 'TL') : '', plat[p].USD ? para(plat[p].USD, 'USD', 2) + (tek ? ' <small class="soluk">' + para(tl(plat[p].USD, 'USD'), 'TL') + '</small>' : '') : ''].filter(Boolean).join(', ') + '</dd></div>'; }).join('') + '</dl>' : '') +
      (bn && nk >= 1 ? '<p class="not">Binance\'te ' + para(nk, 'USD', 2) + ' nakit görünüyor' + (POZ[NAKIT].tah ? ' (tahmini)' : '') + '. Önce onu kullanırsan göndereceğin tutar azalır.</p>' : '') +
      (kar.length ? '<p class="not">Kârda olduğu için pay almayanlar: ' + esc(kar.map(function (k) { return kisa(k.ad); }).join(', ')) + '.</p>' : '') + '<p class="not">Hisse ve fonlar tam adede yuvarlanır. Komisyon dahil değildir. Kendi kuralına göre yapılmış bir hesaptır, yatırım tavsiyesi değildir.</p>';
  }

  /* ---------- Analiz ---------- */
  var BOLGE = { al: 'Al bölgesi', bekle: 'Bekle', sat: 'Sat bölgesi' };
  var yz = function (x, d) { return x == null ? '<span class="soluk">yok</span>' : '<span class="tek ' + renk(x) + '">' + yuzde(x / 100, d) + '</span>'; };
  var puanV = function (ad) { return D.skor && D.skor.varliklar.find(function (x) { return x.ad === ad; }) || {}; };
  function cizAnaliz() {
    var S = D.skor; if (!S || !S.esik) { $('aListe').innerHTML = '<p class="not">Analiz yüklenemedi. Bağlantını kontrol edip yenile.</p>'; return; }
    if (!D.puanSeri && !D.puanIstek) { D.puanIstek = 1; al('puan_gecmis.json').then(function (x) { D.puanSeri = x; ciz(); }).catch(function () { D.puanIstek = 0; }); al('sicil.json').then(function (x) { D.sicil = x; ciz(); }).catch(function () {}); }
    $('aListe').innerHTML = S.varliklar.map(function (v) {
      if (v.puan == null) return '<div class="puan"><span class="kalin">' + esc(kisa(v.ad)) + '</span><span class="soluk">Bugün hesaplanamadı</span></div>';
      var a = D.puanAcik === v.ad, k = function (ad, x) { return '<span>' + ad + ' <b>' + (x == null ? 'yok' : x) + '</b></span>'; };
      return '<button class="puan" data-puan="' + esc(v.ad) + '" aria-expanded="' + a + '"><span class="kalin">' + esc(kisa(v.ad)) + (v.eski ? ' <small class="soluk">' + tarihY(v.eski) + ' puanı</small>' : '') + '</span><span class="bolge ' + v.bolge + '">' + BOLGE[v.bolge] + '</span><span class="no">' + v.puan + '</span><span class="iz"><i style="left:' + v.puan + '%"></i></span><span class="uc">' + k('Teknik', v.teknik) + k(v.tip === 'kripto' || v.tip === 'fon' ? v.temel_ad : 'Temel', v.temel) + k('Haber', v.haber) + '</span></button>' + (a ? '<div class="ayrinti">' + puanIc(v) + '</div>' : '');
    }).join('') + (Date.now() - new Date(S.guncelleme) > 40 * 3600e3 ? '<p class="uyari">Puanlar eskidi, son güncelleme iki güne yaklaştı. Karar verirken bunu hesaba kat.</p>' : '') + '<p class="not" style="margin-top:10px">Güncelleme ' + esc(new Date(S.guncelleme).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })) + '. Sabah ve akşam yenilenir. Kural tabanlı bir hesaptır, yatırım tavsiyesi değildir.</p>';
    var el = $('aGrafik'); if (el && D.puanAcik) puanGrafik(el, puanV(D.puanAcik)); cizTest(S); cizGuven(S);
    var hb = []; S.varliklar.forEach(function (v) { (v.haber_detay && v.haber_detay.haberler || []).forEach(function (h) { if (h.ilgili && h.etki && h.onem >= 2) hb.push([v.ad, h]); }); });
    var g = {}; hb = hb.filter(function (x) { if (g[x[1].link]) return false; g[x[1].link] = 1; return true; }).sort(function (a, b) { return a[1].t < b[1].t ? 1 : -1; }).slice(0, 14);
    $('aHaber').innerHTML = hb.map(function (x) { return haberSatir(x[1], x[0]); }).join('') || '<p class="not">Önemli haber yok.</p>';
  }
  var ETKI = { '2': 'Çok olumlu', '1': 'Olumlu', '0': 'Etkisiz', '-1': 'Olumsuz', '-2': 'Çok olumsuz' };
  function haberSatir(h, ad) {
    if (!/^https?:\/\//.test(h.link || '')) return '';
    return '<a class="haber" target="_blank" rel="noopener noreferrer" href="' + esc(h.link) + '"><span class="etki ' + renk(h.etki) + '">' + (h.ilgili === false ? 'İlgisiz' : ETKI[h.etki] || '') + '</span>' + esc(h.tr || h.baslik) + '<small>' + (ad ? esc(kisa(ad)) + ', ' : '') + esc(h.kaynak || '') + ', ' + new Date(h.t).toLocaleDateString('tr-TR', { day: 'numeric', month: 'short' }) + (h.neden && h.etki ? '. ' + esc(h.neden) : '') + '</small></a>';
  }
  var GRUP = { deger: 'Değer', karlilik: 'Kârlılık', buyume: 'Büyüme', saglamlik: 'Sağlamlık', zincir: 'Zincir verisi', makro: 'Dolar ve faiz', icerik: 'Fonun en büyük hisseleri' };
  function siraY(q) { return q == null ? '' : '<span class="sirali" role="img" aria-label="100 üzerinden ' + q + '"><i style="width:' + q + '%"></i></span>'; }
  function puanIc(v) {
    var o = '', t = v.temel_detay, h = v.haber_detay || {}, ul = function (L, c) { return L && L.length ? '<ul class="' + c + '">' + L.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>' : ''; }, b = v.para;
    o += '<h3>Puanı ne belirliyor?</h3>' + ul(v.arti, 'iyi') + ul(v.eksi, 'kotu');
    if (v.sirket_n) o += '<p class="not" style="margin-top:8px">Teknik ve temel puan, ' + (v.piyasa === 'BIST' ? "BIST'teki " : "ABD'deki ") + v.sirket_n + ' büyük şirketle kıyaslamadır: 80, şirketlerin %80\'inden iyi demektir. Bütün borsa düşerken de yüksek puan çıkabilir.</p>';
    if (v.kisa) o += '<p class="not" style="margin-top:8px">Yalnızca ' + v.kisa + ' günlük fiyat geçmişi var. Teknik puan kaba, geçmiş testi yapılamıyor.</p>';
    if (v.benzer) o += '<p class="not" style="margin-top:8px">Fonun fiyat geçmişi ' + tarihY(v.gercek_bas) + ' tarihinde başlıyor. Öncesi için fonu yakından izleyen ABD teknoloji ve çip endeksleri karışımı kullanıldı. Geçmişte hangi hisseleri tuttuğu bilinmediğinden geçmiş testinde yalnızca teknik puan var.</p>';
    if (h.ozet) o += '<h3>Haberler ne diyor?</h3><p style="max-width:64ch">' + esc(h.ozet) + '</p>' + ul(h.olumlu ? [h.olumlu] : [], 'iyi') + ul(h.risk ? [h.risk] : [], 'kotu') + '<p class="not" style="margin-top:6px">Başlıkları yapay zekâ okuyup yorumladı, yanılabilir.</p>';
    if (h.haberler && h.haberler.length) o += '<details style="margin-top:8px"><summary>Haberleri göster (' + h.haberler.length + ')</summary><div>' + h.haberler.map(function (x) { return haberSatir(x); }).join('') + '</div></details>';
    if (t && t.tablo && t.tablo.length) {
      var sirket = v.tip === 'BIST' || v.tip === 'ABD', son = '', pv = t.tablo.some(function (x) { return x[4] != null; });
      o += '<h3>' + (sirket ? 'Bilanço ve değerleme' : esc(v.temel_ad)) + '</h3>' + (sirket ? '<p class="not" style="margin-bottom:6px">' + tarihY(t.donem) + ' bilançosu' + (t.yayin ? ', açıklanma ' + tarihY(t.yayin) : '') + '. Son 12 ayda satış ' + esc(t.satis) + ', net ' + (t.net.indexOf('-') === 0 ? 'zarar ' + esc(t.net.slice(1)) : 'kâr ' + esc(t.net)) + (t.pd ? ', piyasa değeri ' + esc(t.pd) : '') + '.' + (t.tahmini ? ' Son 12 ay tahminidir, eldeki dönem yıla oranlandı.' : '') + '</p>' : '') +
        '<table><thead><tr><th>Ölçüt</th><th>' + (v.tip === 'fon' ? 'Ağırlık' : 'Değer') + '</th>' + (sirket || v.ad === 'BTC' ? '<th>Ortanca</th>' : '') + (pv ? '<th>Puan</th>' : '') + '</tr></thead><tbody>' + t.tablo.map(function (x) {
          var g = sirket && x[0] !== son ? '<tr class="grup"><td colspan="3">' + GRUP[x[0]] + '</td><td>' + (t.sutun && t.sutun[x[0]] != null ? t.sutun[x[0]] : '') + '</td></tr>' : ''; son = x[0];
          return g + '<tr><td>' + esc(x[1]) + '</td><td>' + esc(x[2]) + '</td>' + (sirket || v.ad === 'BTC' ? '<td class="soluk">' + esc(x[3]) + '</td>' : '') + (pv ? '<td>' + siraY(x[4]) + '</td>' : '') + '</tr>'; }).join('') + '</tbody></table>';
      if (v.tip === 'fon' && t.kapsam) o += '<p class="not" style="margin-top:6px">Kaynak yalnızca en büyük 5 hisseyi gösteriyor, bunlar fonun %' + t.kapsam + '\'i.</p>';
      if (t.seri && t.seri.length > 1) { var sr = t.seri.slice(-5).reverse(); o += '<table style="margin-top:12px"><thead><tr><th>Son 12 ay, milyon $</th><th>Satış</th><th>Net kâr</th></tr></thead><tbody>' + sr.map(function (x) { var p = x[0].split('-'); return '<tr><td>' + ['', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'][+p[1]] + ' ' + p[0] + '</td><td>' + sayi(x[1]) + '</td><td class="' + (x[2] < 0 ? 'eksi' : '') + '">' + sayi(x[2]) + '</td></tr>'; }).join('') + '</tbody></table>'; }
    }
    o += '<h3>Teknik görünüm</h3>' + (v.yon && v.yon.length ? '<table><thead><tr><th>Yön ölçütü (puana girer)</th><th>Değer</th><th>Puan</th></tr></thead><tbody>' + v.yon.map(function (x) { var y = x[0].indexOf('zirve') >= 0 ? x[1] - 1 : x[1]; return '<tr><td>' + esc(x[0]) + '</td><td class="' + renk(y) + '">' + yuzde(y) + '</td><td>' + siraY(x[2]) + '</td></tr>'; }).join('') + '</tbody></table>' : '') +
      (v.destek ? '<p class="not" style="margin-top:8px">Son 3 ayın dibi ' + fiyatY(v.destek, b) + ', tepesi ' + fiyatY(v.direnc, b) + '. Yıllık oynaklık %' + v.oynaklik + '.</p>' : '') +
      '<details style="margin-top:8px"><summary>Klasik göstergeler (puana girmez)</summary><div><table><tbody>' + v.klasik.map(function (x) { return '<tr><td>' + esc(x[0]) + '</td><td>' + (typeof x[1] === 'number' ? sayi(x[1], Math.abs(x[1]) < 10 && x[1] % 1 ? 2 : 0) : esc(x[1])) + '</td><td class="' + (x[2] === 'AL' ? 'arti' : x[2] === 'SAT' ? 'eksi' : 'soluk') + '">' + ({ AL: 'Al', SAT: 'Sat' }[x[2]] || 'Nötr') + '</td></tr>'; }).join('') + '</tbody></table><p class="not" style="margin-top:8px">150 şirkette 2014\'ten beri yapılan denemede bu göstergeler sonraki getiriyi anlamlı biçimde öngörmedi. Bilgi için duruyorlar.</p></div></details>';
    o += testIc(v); return o;
  }
  function testIc(v) {
    var t = v.test, b = v.para, o = ''; if (!t) return o; var A = t.al, H_ = t.hep, s = t.sim, dl = function (x, y) { return y != null && b === 'TL' ? ' <span class="soluk">(dolar bazında ' + yuzde(y / 100, 0) + ')</span>' : ''; };
    o += '<h3>Bu puanlarda alsaydın</h3><p class="sonuc">' + (A.ort == null ? tarihY(t.bas) + ' tarihinden beri puan al bölgesine hiç girmedi.' : 'Puan al bölgesindeyken alanlar bugün ortalama <b>' + yz(A.ort, 0) + '</b>' + dl(A.ort, A.ort_usd) + ', herhangi bir günde alanlar <b>' + yz(H_.ort, 0) + '</b>' + dl(H_.ort, H_.ort_usd) + ' durumda.') + '</p>' +
      '<div id="aGrafik" style="margin-top:12px"></div><table style="margin-top:10px"><thead><tr><th>' + tarihY(t.bas) + ' tarihinden bugüne</th><th>Sonuç</th><th>En büyük düşüş</th></tr></thead><tbody><tr><td>Puana göre al, puana göre sat</td><td>' + yz(s.getiri, 0) + '</td><td>−%' + Math.abs(s.dusus) + '</td></tr><tr><td>Al ve hiç satma</td><td>' + yz(s.altut, 0) + '</td><td>−%' + Math.abs(s.altut_dusus) + '</td></tr></tbody></table>' +
      (s.islem.length ? '<details style="margin-top:8px"><summary>Puanın yaptığı işlemler (' + s.islem_n + ')</summary><div><table><thead><tr><th>Alış</th><th>Satış</th><th>Sonuç</th></tr></thead><tbody>' + s.islem.map(function (x) { return '<tr><td>' + tarihY(x[0]) + '</td><td>' + (x[1] ? tarihY(x[1]) : 'elde') + '</td><td>' + yz(x[2], 0) + '</td></tr>'; }).join('') + '</tbody></table></div></details>' : '') + alimlarin(v);
    return o;
  }
  function alimlarin(v) {                     // kendi alımların: o günkü puan ve bugünkü sonuç
    var S = D.puanSeri && D.puanSeri[v.ad], f = fiyat(v.ad); if (!S || !f) return ''; var G = {};
    D.defter.forEach(function (e) { if (e.a === v.ad && e.k === 'al' && Number(e.adet) > 0 && Number(e.tutar) > 0) { var g = G[e.t] || (G[e.t] = [0, 0]); g[0] += Number(e.adet); g[1] += Number(e.tutar); } });
    var L = Object.keys(G).sort().reverse().map(function (t) { var i = -1; for (var k = S.t.length - 1; k >= 0; k--) if (S.t[k] <= t) { i = k; break; } return i < 0 || H.gunNo(t) - H.gunNo(S.t[i]) > 7 ? null : [t, S.p[i], (f / (G[t][1] / G[t][0]) - 1) * 100]; }).filter(Boolean).slice(0, 10); if (!L.length) return '';
    return '<h3>Senin alımların o gün kaç puandı?</h3><table><thead><tr><th>Alım</th><th>O günkü puan</th><th>Bugün</th></tr></thead><tbody>' + L.map(function (x) { var z = x[1] >= 60 ? 'al' : x[1] <= 40 ? 'sat' : 'bekle'; return '<tr><td>' + tarihY(x[0]) + '</td><td>' + x[1] + ' <span class="bolge ' + z + '">' + BOLGE[z] + '</span></td><td>' + yz(x[2], 0) + '</td></tr>'; }).join('') + '</tbody></table><p class="not" style="margin-top:6px">Geçmiş puanlarda haber payı yok, yalnızca teknik ve temel var.</p>';
  }
  function puanGrafik(el, v) {
    var g = D.gecmis[v.ad], S = D.puanSeri && D.puanSeri[v.ad]; if (!g || !S || S.t.length < 30) return; var T = [], F = [], m = [], son = null, ad = Math.max(1, Math.floor(S.t.length / 260));
    S.t.forEach(function (t, i) { var z = S.p[i] >= 60 ? 'al' : S.p[i] <= 40 ? 'sat' : null, d = z && z !== son; if (z) son = z; if (i % ad && !d && i < S.t.length - 1) return; var f = H.fiyatGun(g, t); if (f == null) return; T.push(t); F.push(f); if (d) m.push({ i: T.length - 1, tur: z }); });
    if (T.length > 10) grafik(el, T, [{ ad: 'Fiyat', renk: 'var(--s1)', v: F }], v.para, m);
  }
  function cizTest(S) {
    var L = S.varliklar.filter(function (v) { return v.test; }); if (!L.length) { $('aTest').innerHTML = '<p class="not">Geçmiş testi yüklenemedi.</p>'; return; }
    var u = function (v, x, k) { var o = v.test[x]; return v.para === 'TL' ? o[k + '_usd'] : o[k]; }, ort = function (f) { var q = L.map(f).filter(function (x) { return x != null; }); return q.length ? q.reduce(function (a, b) { return a + b; }, 0) / q.length : null; };
    var a = ort(function (v) { return u(v, 'sim', 'getiri'); }), t = ort(function (v) { return u(v, 'sim', 'altut'); }), iyi = L.filter(function (v) { return v.test.sim.getiri > v.test.sim.altut + 1; }).length;
    $('aTest').innerHTML = '<p class="sonuc">Son 3 yılda her varlığı puanı al bölgesine girince alıp sat bölgesine inince satsaydın, bugün dolar bazında ortalama <b>' + yz(a, 0) + '</b> olurdu. Alıp hiç satmasaydın <b>' + yz(t, 0) + '</b>.</p>' +
      '<table style="margin-top:12px"><thead><tr><th>Dolar bazında</th><th>Puanla al-sat</th><th>Al ve tut</th><th>Al bölgesinde alımlar</th></tr></thead><tbody>' + L.map(function (v) { return '<tr><td>' + esc(kisa(v.ad)) + (v.benzer ? ' <span class="soluk">*</span>' : '') + '</td><td>' + yz(u(v, 'sim', 'getiri'), 0) + '</td><td>' + yz(u(v, 'sim', 'altut'), 0) + '</td><td>' + yz(u(v, 'al', 'ort'), 0) + '</td></tr>'; }).join('') + '</tbody></table>' +
      '<p class="not" style="margin-top:10px">Puan ' + L.length + ' varlığın ' + iyi + ' tanesinde al ve tuttan iyi sonuç verdi. Son sütun, al bölgesindeki her gün eşit tutar alınsaydı bugünkü ortalama sonuç. Bilançolar yalnızca açıklandıkları günden sonra kullanıldı, her işlemde binde 2 masraf düşüldü, haber payı yok.' + (L.some(function (v) { return v.benzer; }) ? ' * Fonun kısa geçmişi benzer endekslerle tamamlandı.' : '') + '</p>';
  }
  function cizGuven(S) {
    var B = S.sinama.BIST, A = S.sinama.ABD, y = S.aylik, o = '', f = function (x) { return x ? '<span class="' + renk(x.fark) + '">' + (x.fark > 0 ? '+' : x.fark < 0 ? '−' : '') + sayi(Math.abs(x.fark), 1) + ' puan</span>' : 'yok'; };
    o += '<p style="max-width:64ch;margin-bottom:10px">Puan yalnızca senin varlıklarında değil, ' + (B.sirket + A.sirket) + ' şirkette 2021\'den beri ay ay denendi. Tablo, sonraki 3 ayda piyasa ortalamasına göre farkı gösterir.</p><table><thead><tr><th>Puan bölgesi</th><th>BIST</th><th>ABD</th></tr></thead><tbody>' + ['al', 'bekle', 'sat'].map(function (k) { return '<tr><td>' + BOLGE[k] + '</td><td>' + f(B[k]) + '</td><td>' + f(A[k]) + '</td></tr>'; }).join('') + '</tbody></table>';
    o += '<p style="max-width:64ch;margin-top:12px">' + (B.al.fark > 1 && B.sat.fark < -1 ? 'BIST\'te işe yarıyor, en çok da zayıf hisseyi ayıklamada.' : 'BIST\'te belirgin üstünlüğü yok.') + ' ' + (Math.abs(A.al.fark - A.sat.fark) < 2 ? 'ABD hisselerinde puanın belirgin bir üstünlüğü çıkmadı, orada daha az güven.' : A.al.fark > A.sat.fark ? 'ABD hisselerinde de yönü doğru.' : 'ABD hisselerinde ters sonuç verdi, orada güvenme.') + ' Altın, Bitcoin ve fon tek varlık olduğu için denemeleri zayıf kanıttır. Deneme bugünün büyük şirketleriyle yapıldığından sonuçlar olduğundan biraz iyi görünebilir.</p>';
    if (y) { var K = [['kural', 'Senin kuralın: çok düşene çok'], ['puan', 'Yalnızca al bölgesindekilere'], ['karma', 'Senin kuralın, sat bölgesindekiler hariç'], ['esit', 'Hepsine eşit']].sort(function (p, q) { return y[q[0]] - y[p[0]]; }); o += '<h3 style="font-size:15px;margin:20px 0 6px">Aylık alımı hangi kurala göre yapmalı?</h3><table><thead><tr><th>' + y.ay + ' ay boyunca eşit dolar yatırsaydın</th><th>Bugün</th></tr></thead><tbody>' + K.map(function (k) { return '<tr><td>' + k[1] + '</td><td>' + yz(y[k[0]]) + '</td></tr>'; }).join('') + '</tbody></table><p class="not" style="margin-top:8px">' + tarihY(y.bas) + ' tarihinden beri, bugünkü ' + y.varlik + ' varlığınla, dolar bazında. ' + (K[0][0] !== 'kural' && y[K[0][0]] - y.kural < 5 ? 'Kendi kuralınla en iyisi arasındaki fark küçük, değiştirmek için yeterli kanıt değil.' : K[0][0] === 'kural' ? 'En iyi sonucu kendi kuralın verdi, puan için değiştirmene gerek görünmüyor.' : 'Tek bir dönem, tek başına kural değiştirmek için yeterli değil.') + '</p>'; }
    var c = D.sicil; if (c) {
      var n = 0, tp = 0, m = 0, tq = 0, gun = Object.keys(c.gun).sort(), ilk = gun[0]; gun.slice(0, -1).forEach(function (t) { Object.keys(c.gun[t]).forEach(function (ad) { var x = c.gun[t][ad], f = fiyat(ad); if (!f || !x[4]) return; var q = (f / x[4] - 1) * 100; m++; tq += q; if (x[0] >= 60) { n++; tp += q; } }); });
      o += '<h3 style="font-size:15px;margin:20px 0 6px">Canlı sicil</h3><p style="max-width:64ch">' + tarihY(ilk) + ' tarihinden beri verilen her puan, haber payıyla birlikte değiştirilmeden saklanıyor. ' + (gun.length < 10 ? 'Şu an ' + gun.length + ' günlük kayıt var, sonuç birkaç hafta sonra anlam kazanır.' : 'Al bölgesindeyken alanlar bugün ortalama ' + (n ? yz(tp / n) : 'yok') + ', herhangi bir günde alanlar ' + yz(tq / m) + '.') + '</p>';
    }
    $('aGuven').innerHTML = o;
  }

  /* ---------- Ayarlar ---------- */
  function cizAyar() {
    var h = D.ayar.hedef || {}; [['hAlt', 'alt'], ['hUst', 'ust'], ['hAylik', 'aylik']].forEach(function (x) { if (document.activeElement !== $(x[0])) $(x[0]).value = h[x[1]] ? sayi(+h[x[1]]) : ''; });
    var en = D.ayar.enflasyon || {}, rs = D.resmi; [['eTl', 'TL'], ['eUsd', 'USD']].forEach(function (x) { var i = $(x[0]); if (document.activeElement !== i) i.value = String(enfOran(x[1])).replace('.', ','); i.disabled = !!(en.oto && rs); });
    $('eOto').checked = !!en.oto; $('eOto').disabled = !rs;
    $('eNot').textContent = rs ? 'Son açıklanan resmî yıllık oran: TL ' + oran(rs.tl.oran / 100, 2) + ' (' + ayY(rs.tl.ay) + '), dolar ' + oran(rs.usd.oran / 100, 1) + ' (' + ayY(rs.usd.ay) + ').' : '';
    if (!$('ySepet').contains(document.activeElement)) $('ySepet').innerHTML = sepetler().filter(function (s) { return s._k != null; }).map(function (s) {
      return '<details class="sepet" style="padding:12px 0"><summary><span class="kalin">' + esc(sepetAd(s)) + '</span><span class="soluk" style="font-size:13px">' + (s.currency === 'USD' ? 'dolar' : 'TL') + ' enflasyonu %' + esc(String(s.yillik).replace('.', ',')) + ', reel kâr %' + esc(String(s.hedef).replace('.', ',')) + '</span></summary><div class="izgara" data-ayar="' + esc(s.id) + '"><label>Ad<input data-alan="name" value="' + esc(s.name) + '"></label><label>Platform<select data-alan="platform">' + ['', 'Binance', 'QNB Yatırım', 'Midas', 'Diğer'].map(function (p) { return '<option value="' + p + '"' + (p === (s.platform || '') ? ' selected' : '') + '>' + (p || 'Seçilmedi') + '</option>'; }).join('') + '</select></label><label class="tam">Yıllık reel kâr (%)<input data-alan="hedef" inputmode="decimal" value="' + esc(String(s.hedef).replace('.', ',')) + '"></label></div></details>';
    }).join('');
    cizBildirim();
  }
  var ayY = function (a) { return new Date(a + '-15T12:00').toLocaleDateString('tr-TR', { month: 'long', year: 'numeric' }); };
  function enfKaydet(k, v) {
    var once = D.ayar.enflasyon || {}, y = { tl: once.tl != null ? +once.tl : 50, usd: once.usd != null ? +once.usd : 5, oto: !!once.oto };
    if (k !== 'oto') { v = /^\s*\d[\d.,]*\s*$/.test(v) ? oku(v) : NaN; if (!(v >= 0 && v <= 300)) { mesaj('0 ile 300 arası bir oran yaz.'); return cizAyar(); } }
    if (y[k] === v && D.ayar.enflasyon) return; y[k] = v;
    yol('ayar/enflasyon').set(y).then(function () { mesaj('Kaydedildi, bütün sepetlere uygulandı.'); }).catch(function () { mesaj('Kaydedilemedi.'); });
  }
  function sepetAyar(id, alan, v) {
    var s = D.sepetler.find(function (x) { return x.id === id; }); if (!s) return;
    if (alan === 'hedef') v = String(oku(v)); else if (alan === 'name') { v = v.trim(); if (!v) return mesaj('Sepet adı boş olamaz.'); }
    if (String(s[alan] || '') === v) return;
    yol('portfolios/' + s._k + '/' + alan).set(v).then(function () { mesaj('Kaydedildi.'); }).catch(function () { mesaj('Kaydedilemedi.'); });
  }
  function indir(ad, icerik, tip) { var a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([icerik], { type: tip })); a.download = ad; a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 5000); }
  function yedekIndir() { indir('portfoy-yedek-' + bugun() + '.json', JSON.stringify({ tur: 'portfoy-yedek', tarih: new Date().toISOString(), portfolios: D.sepetler.map(temiz), defter: D.defter, ayar: D.ayar, bildirim: D.bildirim }, null, 1), 'application/json'); }
  var temiz = function (s) { s = Object.assign({}, s); delete s._k; return s; };
  function yedekBul(x) {                      // yeni yedek, eski yedekler ve özel depodaki günlük yedek
    if (Array.isArray(x)) return x.length && x.every(function (s) { return s && s.id && s.name; }) ? { portfolios: x } : null;
    if (!x || typeof x !== 'object') return null; if (x.sepetler) x = Object.assign({}, x, { portfolios: x.sepetler });
    if (x.portfolios) return x; var k = Object.keys(x); return k.length === 1 ? yedekBul(x[k[0]]) : null;
  }
  function yedekYukle(f) {
    f.text().then(function (m) {
      var y = yedekBul(JSON.parse(m)); if (!y) throw 0; var d = H.liste(y.defter), s = H.liste(y.portfolios);
      if (!s.length || !d.every(function (e) { return e.id && e.a && e.k && /^\d{4}-\d\d-\d\d$/.test(e.t); })) throw 0;
      if (!confirm((d.length ? d.length + ' işlem ve ' : 'Dosyada defter yok, yalnızca ') + s.length + ' sepet geri yüklenecek ve şu anki kayıtların yerini alacak. Önce bugünkü hâlin yedeği indirilir. Devam edilsin mi?')) return;
      yedekIndir(); var g = { portfolios: s.map(temiz) }; if (d.length) g.defter = d; if (y.ayar) g.ayar = y.ayar; if (y.bildirim) g.bildirim = y.bildirim;
      return database.ref('users/' + auth.currentUser.uid).update(g).then(function () { mesaj('Yedek geri yüklendi.'); });
    }).catch(function () { mesaj('Bu dosya geri yüklenemedi. Uygulamadan ya da günlük yedekten alınmış bir JSON dosyası seç.'); });
  }
  function csv() {
    var q = function (x) { return '"' + String(x == null ? '' : x).replace(/"/g, '""') + '"'; }, n = function (x) { return String(x == null ? '' : x).replace('.', ','); };
    indir('islemler-' + bugun() + '.csv', '\ufeff' + [['Tarih', 'Varlık', 'Tür', 'Adet', 'Fiyat', 'Tutar', 'Para birimi', 'Komisyon', 'Tahmini', 'Not']].concat(H.sirala(D.defter).map(function (e) { return [e.t, e.a, TUR[e.k], n(e.adet), n(e.fiyat), n(e.tutar), paraB(e.a), n(e.kom), e.tah ? 'evet' : '', e.not]; })).map(function (r) { return r.map(q).join(';'); }).join('\r\n'), 'text/csv');
  }

  /* ---------- bildirim ---------- */
  var destek = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
  function sunucu(y, v) { return auth.currentUser.getIdToken().then(function (t) { return fetch(BILDIRIM_URL + y, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + t }, body: JSON.stringify(v || {}) }); }).then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.hata || r.status); return j; }); }); }
  function cizBildirim() {
    var el = $('yBildirim'), b = D.bildirim, A = H.liste(b.alarmlar), izin = destek ? Notification.permission : 'yok'; if (el.contains(document.activeElement) && document.activeElement.matches('input:not([type=checkbox]),select')) return;
    var ust = !destek ? '<p class="not">Bu tarayıcı bildirim desteklemiyor. Telefonda ana ekrana eklediğin uygulamadan aç.</p>' : izin === 'denied' ? '<p class="not">Bildirim izni kapalı. Telefonun uygulama ayarlarından Portföy için bildirimlere izin ver, sonra bu sayfayı yeniden aç.</p>' :
      D.aboneMi ? '<p class="not">Bu cihazda bildirimler açık.</p><div class="dugmeler"><button class="dugme" data-b="dene">Deneme bildirimi gönder</button><button class="dugme" data-b="kapat">Bu cihazda kapat</button></div>' : '<p class="not">Uygulama kapalıyken de haber verir. Bir kez izin vermen yeterli.</p><div class="dugmeler"><button class="dugme ana" data-b="ac">Bildirimleri aç</button></div>';
    var cal = D.bDurum && D.bDurum.calan || {};
    el.innerHTML = ust + '<label class="onay" style="margin-top:14px"><input type="checkbox" data-bk="maasAcik"' + (b.maasAcik ? ' checked' : '') + '> <span>Maaş gününü hatırlat</span></label>' + (b.maasAcik ? '<label style="max-width:200px;margin-bottom:8px">Ayın kaçı?<input data-bk="maasGunu" inputmode="numeric" value="' + esc(b.maasGunu || '') + '" placeholder="1 ile 31 arası"></label>' : '') +
      '<label class="onay"><input type="checkbox" data-bk="hedefAcik"' + (b.hedefAcik ? ' checked' : '') + '> <span>Bir sepet hedef satışa ulaşınca haber ver</span></label>' +
      '<label class="onay"><input type="checkbox" data-bk="puanAcik"' + (b.puanAcik ? ' checked' : '') + '> <span>Al-sat puanı bölge değiştirince haber ver</span></label>' +
      '<label class="onay"><input type="checkbox" data-bk="oynakAcik"' + (b.oynakAcik ? ' checked' : '') + '> <span>Bir varlık bir seansta sert oynayınca haber ver</span></label>' + (b.oynakAcik ? '<label style="max-width:200px;margin-bottom:8px">En az yüzde kaç?<input data-bk="oynak" inputmode="decimal" value="' + esc(String(b.oynak || 7).replace('.', ',')) + '"></label>' : '') +
      '<h3 style="font-size:15px;margin:18px 0 6px">Fiyat alarmları</h3>' + (A.map(function (a) { var t = cal[a.id]; return '<div class="islem" style="cursor:default"><span>' + esc(kisa(a.ad)) + ' ' + fiyatY(+a.f, paraB(a.ad)) + (a.y === 'ust' ? ' ve üstü' : ' ve altı') + '</span><button class="metin eksi" data-asil="' + esc(a.id) + '">Sil</button><small>' + (t ? 'Haber verildi: ' + new Date(t).toLocaleString('tr-TR', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : 'Bekliyor, şu an ' + fiyatY(fiyat(a.ad) || 0, paraB(a.ad))) + '</small></div>'; }).join('') || '<p class="not">Henüz alarm yok.</p>') +
      '<form id="alarmForm" class="izgara" style="margin-top:12px"><label class="tam">Varlık<select id="aAd">' + D.tanim.map(function (v) { return '<option value="' + esc(v.ad) + '">' + esc(kisa(v.ad)) + '</option>'; }).join('') + '</select></label><label>Koşul<select id="aYon"><option value="alt">Altına inerse</option><option value="ust">Üstüne çıkarsa</option></select></label><label>Fiyat<input id="aFiyat" inputmode="decimal" autocomplete="off"></label><div class="tam"><button class="dugme">Alarm ekle</button></div></form>';
    alarmIpucu();
  }
  function alarmIpucu() { var f = $('aFiyat'); if (f) f.placeholder = 'Şu an ' + sayi(fiyat($('aAd').value) || 0, 2); }
  function bKaydet(d) { Object.assign(D.bildirim, d); return yol('bildirim').set(D.bildirim).then(function () { cizBildirim(); senkron(true); }).catch(function () { mesaj('Kaydedilemedi. Bağlantını kontrol et.'); }); }
  function aboneBak() { if (!destek) return Promise.resolve(); return navigator.serviceWorker.ready.then(function (r) { return r.pushManager.getSubscription(); }).then(function (s) { D.aboneMi = !!s && Notification.permission === 'granted'; if (D.sayfa === 'ayar') cizBildirim(); return s; }); }
  function bildirimAc() {
    Notification.requestPermission().then(function (i) {
      if (i !== 'granted') { cizBildirim(); throw new Error('İzin verilmedi.'); }
      return Promise.all([navigator.serviceWorker.ready, fetch(BILDIRIM_URL + '/anahtar').then(function (r) { return r.json(); })]);
    }).then(function (x) { var s = x[1].anahtar.replace(/-/g, '+').replace(/_/g, '/'); return x[0].pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: Uint8Array.from(atob(s), function (c) { return c.charCodeAt(0); }) }); })
      .then(function (s) { return sunucu('/abone', { abonelik: s.toJSON() }); }).then(function () { D.aboneMi = true; return senkron(true); }).then(function () { cizBildirim(); mesaj('Bildirimler açıldı.'); })
      .catch(function (e) { mesaj('Bildirimler açılamadı. ' + (e.message || '')); });
  }
  function bildirimKapat() { navigator.serviceWorker.ready.then(function (r) { return r.pushManager.getSubscription(); }).then(function (s) { if (!s) return; return sunucu('/ayril', { endpoint: s.endpoint }).then(function () { return s.unsubscribe(); }); }).then(function () { D.aboneMi = false; cizBildirim(); mesaj('Bu cihazda bildirimler kapatıldı.'); }).catch(function () { mesaj('Kapatılamadı. Bağlantını kontrol et.'); }); }
  var sz; function senkron(hemen) {           // sunucunun alarm için ihtiyaç duyduğu özet: adet, ortalama maliyet, hedef
    clearTimeout(sz); if (!hazir() || !D.aboneMi) return Promise.resolve();
    if (!hemen) { sz = setTimeout(function () { senkron(true).catch(function () {}); }, 4000); return Promise.resolve(); }
    var b = D.bildirim, v = { alarmlar: H.liste(b.alarmlar).map(function (a) { return { id: a.id, ad: a.ad, y: a.y, f: +a.f }; }), maasGunu: b.maasAcik ? +b.maasGunu || 0 : 0, hedefAcik: !!b.hedefAcik, puanAcik: !!b.puanAcik, oynak: b.oynakAcik ? oku(b.oynak || 7) : 0,
      varliklar: Object.keys(POZ).filter(function (a) { return a !== NAKIT && POZ[a].adet > 0; }).map(function (a) { var t = tanim(a); return { ad: a, kisa: kisa(a), sem: t.yahoo || null, kod: t.kod || null, para: paraB(a), ort: +(POZ[a].mal / POZ[a].adet).toFixed(4), adet: POZ[a].adet }; }),
      sepetler: sepetler().filter(function (s) { return s.oto !== NAKIT; }).map(function (s) { var o = H.sepetOzet(s, POZ, fiyat, bugun()); return { ad: sepetAd(s), varliklar: o.kalemler, hedef: +o.hedef.toFixed(2) }; }).filter(function (s) { return s.hedef > 0; }) };
    D.tanim.forEach(function (t) { if (!v.varliklar.some(function (x) { return x.ad === t.ad; })) v.varliklar.push({ ad: t.ad, kisa: kisa(t.ad), sem: t.yahoo || null, kod: t.kod || null, para: t.para, ort: 0, adet: 0 }); });
    return sunucu('/ayar', v).then(function (r) { D.bDurum = r; if (D.sayfa === 'ayar') cizBildirim(); });
  }

  /* ---------- akış ---------- */
  function ciz() {
    if (!hazir()) return; var p = D.sayfa;
    if (p === 'ozet') cizOzet(); else if (p === 'varlik') cizVarlik(); else if (p === 'maas') cizMaas(); else if (p === 'analiz') cizAnaliz(); else cizAyar();
  }
  function git(p, gecmisYok) {
    if (!$('s-' + p)) p = 'ozet'; D.sayfa = p; ['ozet', 'varlik', 'maas', 'analiz', 'ayar'].forEach(function (x) { $('s-' + x).hidden = x !== p; });
    document.querySelectorAll('[data-sayfa]').forEach(function (b) { if (b.dataset.sayfa === p) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current'); });
    if (!gecmisYok) history.replaceState(null, '', '#' + p); window.scrollTo(0, 0); ciz();
  }
  function degisti() {
    POZ = H.pozisyonlar(D.defter); var s = $('fVarlik'), v = s.value; s.innerHTML = D.tanim.map(function (t) { return t.ad; }).concat([NAKIT]).map(function (a) { return '<option value="' + esc(a) + '">' + esc(kisa(a)) + '</option>'; }).join(''); if (v) s.value = v;
    if (!$('mTek').value && D.ayar.hedef && D.ayar.hedef.aylik) $('mTek').value = sayi(+D.ayar.hedef.aylik);
    ciz(); turetilen(); senkron();
  }
  /* Sepet listeleri ve değeri defterden türetilip saklanır (raporlar ve eski sürüme dönüş için). Değer oturumda bir kez yazılır. */
  var degerYazildi = false;
  function turetilen() {
    if (!hazir() || !D.defter.length || !D.canli) return; var g = {};
    D.sepetler.forEach(function (s) {
      if (!s.oto) return; var y = H.sepetListeleri(s, D.defter), f = false;
      Object.keys(y).forEach(function (k) { if (JSON.stringify((s[k] || []).map(String)) !== JSON.stringify(y[k])) { g[s._k + '/' + k] = y[k]; f = true; } });
      if (f || !degerYazildi) { var o = H.sepetOzet(s, POZ, fiyat, bugun()), v = Math.round(o.deger * 100) / 100; if (!o.eksik && Number(s.guncelDeger) !== v) g[s._k + '/guncelDeger'] = v; }
    });
    degerYazildi = true; if (Object.keys(g).length) yol('portfolios').update(g).catch(function () {});
  }
  function durumYaz() { $('durum').textContent = D.canli ? 'Fiyatlar ' + D.canli.toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }) : D.skor ? 'Canlı fiyat yok, son kapanış' : 'Fiyat bekleniyor'; }
  var mesgul = false;
  function fiyatCek() {
    if (mesgul || !D.tanim.length) return; mesgul = true;
    var S = D.tanim.filter(function (t) { return t.yahoo; }), F = D.tanim.filter(function (t) { return t.kod; });
    fetch(FIYAT_URL + '?v=2&s=' + S.map(function (t) { return encodeURIComponent(t.yahoo); }).join(',') + ',USDTRY%3DX&f=' + F.map(function (t) { return t.kod; }).join(','), { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (d) {
      var n = 0; S.forEach(function (t) { var x = d[t.yahoo]; if (x && x.p > 0) { D.fiyat[t.ad] = x; n++; } }); F.forEach(function (t) { var x = d[t.kod]; if (x && x.p > 0) { D.fiyat[t.ad] = x; n++; } });
      var k = d['USDTRY=X']; if (k && k.p > 0) { D.kur = k.p; try { localStorage.setItem('sonKur', k.p); } catch (e) {} } else if (!D.canli) return kurYedek().then(function () { return n; }); return n;
    }).then(function (n) { if (n) { D.canli = new Date(); } }).catch(function () { return D.kur ? null : kurYedek(); }).then(function () { mesgul = false; durumYaz(); ciz(); turetilen(); });
  }
  function kurYedek() {
    return fetch('https://api.frankfurter.dev/v1/latest?base=USD&symbols=TRY').then(function (r) { return r.json(); }).then(function (j) { D.kur = j.rates.TRY; })
      .catch(function () { var k = null; try { k = parseFloat(localStorage.getItem('sonKur')); } catch (e) {} D.kur = k > 0 ? k : H.fiyatGun(D.gecmis.USDTRY, bugun()); });
  }
  var al = function (f) { return fetch(f + '?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { if (!r.ok) throw 0; return r.json(); }); };
  al('semboller.json').then(function (j) { D.tanim = j.liste.map(function (x) { return { ad: x.ad, yahoo: x.yahoo, tip: x.tip, para: x.para }; }).concat((j.fonlar || []).map(function (x) { return { ad: x.ad, kod: x.kod, tip: 'fon', para: x.para }; })); fiyatCek(); degisti(); }).catch(function () { mesaj('Varlık listesi yüklenemedi. Sayfayı yenile.'); });
  al('analiz.json').then(function (j) { D.skor = j; durumYaz(); ciz(); }).catch(function () {});
  al('enflasyon.json').then(function (j) { if (j && j.tl && j.usd) D.resmi = j; else D.resmiYok = 1; degisti(); }).catch(function () { D.resmiYok = 1; degisti(); });
  al('gecmis.json').then(function (j) { D.gecmis = j; ciz(); }).catch(function () {});
  setInterval(function () { if (!document.hidden) fiyatCek(); }, 60000);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) fiyatCek(); });

  /* ---------- Firebase ---------- */
  firebase.initializeApp({ apiKey: 'AIzaSyBLX94o6Gp606KAxSvcy5kzLAaPqxt-N7s', authDomain: 'yatirim-a5ba0.firebaseapp.com', databaseURL: 'https://yatirim-a5ba0-default-rtdb.firebaseio.com', projectId: 'yatirim-a5ba0', appId: '1:337571063262:web:713cc5dca2d7825fcfa94f' });
  var database = firebase.database(), auth = firebase.auth(), dinliyor = false;
  function dinle() {
    var hata = function () { mesaj('Veriler okunamadı. Bağlantını kontrol et, kayıtların değişmedi.', 8000); };
    yol('portfolios').on('value', function (s) { var v = s.val() || []; D.sepetler = Object.keys(v).filter(function (k) { return v[k] && v[k].id; }).map(function (k) { return Object.assign({ _k: k }, v[k]); }); D.sepetHazir = true; degisti(); }, hata);
    yol('defter').on('value', function (s) { D.defter = H.liste(s.val()); D.defterHazir = true; degisti(); }, hata);
    yol('ayar').on('value', function (s) { D.ayar = s.val() || {}; D.ayarHazir = true; degisti(); }, hata);
    yol('bildirim').on('value', function (s) { D.bildirim = s.val() || {}; ciz(); }, hata);
    aboneBak().then(function () { senkron(); }).catch(function () {});
  }
  auth.onAuthStateChanged(function (u) { $('giris').hidden = !!u; if (u && !dinliyor) { dinliyor = true; dinle(); } });
  var EK = '@yatirim.app', kayit = false;
  try { $('gAd').value = localStorage.getItem('kayitliKullanici') || ''; } catch (e) {}
  $('gMod').onclick = function () { kayit = !kayit; $('gSifre2Kutu').hidden = !kayit; $('gDugme').textContent = kayit ? 'Kayıt ol' : 'Giriş yap'; $('gMod').textContent = kayit ? 'Hesabın var mı? Giriş yap' : 'Hesabın yok mu? Kayıt ol'; $('gSifre').autocomplete = kayit ? 'new-password' : 'current-password'; $('gMesaj').textContent = ''; };
  $('gUnut').onclick = function () { var k = $('gAd').value.trim().toLowerCase(); if (k.indexOf('@') < 0) { $('gMesaj').textContent = 'Sıfırlama yalnızca e-postayla açılmış hesaplarda çalışır. E-postanı yaz.'; return; } auth.sendPasswordResetEmail(k).then(function () { $('gMesaj').textContent = 'Sıfırlama bağlantısı e-postana gönderildi.'; }).catch(function () { $('gMesaj').textContent = 'Gönderilemedi. E-posta adresini kontrol et.'; }); };
  $('girisForm').onsubmit = function (ev) {
    ev.preventDefault(); var k = $('gAd').value.trim().toLowerCase(), p = $('gSifre').value, m = function (x) { $('gMesaj').textContent = x; };
    if (!k || !p) return m('Kullanıcı adını ve şifreni yaz.');
    if (kayit) { if (k.indexOf('@') < 0 && !/^[a-z0-9._-]{3,30}$/.test(k)) return m('Kullanıcı adı 3 ile 30 karakter olmalı: harf, rakam, nokta, tire.'); if (p.length < 6) return m('Şifre en az 6 karakter olmalı.'); if (p !== $('gSifre2').value) return m('Şifreler eşleşmiyor.'); }
    var e = k.indexOf('@') >= 0 ? k : k + EK, P = firebase.auth.Auth.Persistence; m('');
    auth.setPersistence($('gAcik').checked ? P.LOCAL : P.SESSION).then(function () { return kayit ? auth.createUserWithEmailAndPassword(e, p) : auth.signInWithEmailAndPassword(e, p); }).then(function () { try { localStorage.setItem('kayitliKullanici', k); } catch (x) {} })
      .catch(function (x) { m({ 'auth/invalid-credential': 'Kullanıcı adı veya şifre hatalı.', 'auth/wrong-password': 'Şifre hatalı.', 'auth/user-not-found': 'Kullanıcı bulunamadı.', 'auth/email-already-in-use': 'Bu kullanıcı adı alınmış.', 'auth/too-many-requests': 'Çok fazla deneme yapıldı, biraz bekle.', 'auth/network-request-failed': 'Bağlantı kurulamadı.' }[x.code] || 'Giriş yapılamadı (' + x.code + ').'); });
  };

  /* ---------- olaylar ---------- */
  document.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return; var d = b.dataset;
    if (d.sayfa) git(d.sayfa); else if (d.sepet) { D.acik[d.sepet] = !D.acik[d.sepet]; cizVarlik(); } else if (d.islem) { D.duzen = D.duzen === d.islem ? null : d.islem; cizIslem(); }
    else if (d.grup) { D.acik[d.grup] = !D.acik[d.grup]; cizIslem(); } else if (d.sil) islemSil(d.sil); else if (d.fiyat) fiyatDuzelt(d.fiyat, $('dFiyat').value); else if ('hepsi' in d) { D.hepsi = !D.hepsi; cizIslem(); }
    else if (d.mod) { D.mod = d.mod; tercih(); cizMaas(); } else if (d.guc) { D.guc = +d.guc; tercih(); cizMaas(); }
    else if (d.puan) { D.puanAcik = D.puanAcik === d.puan ? null : d.puan; cizAnaliz(); } else if (d.asil) bKaydet({ alarmlar: H.liste(D.bildirim.alarmlar).filter(function (a) { return a.id !== d.asil; }) });
    else if (d.b === 'ac') bildirimAc(); else if (d.b === 'kapat') bildirimKapat(); else if (d.b === 'dene') sunucu('/deneme').then(function () { mesaj('Deneme bildirimi gönderildi.'); }).catch(function (x) { mesaj('Gönderilemedi: ' + x.message); });
  });
  document.addEventListener('change', function (e) {
    var t = e.target, d = t.dataset;
    if (d.haric) { if (t.checked) delete D.haric[d.haric]; else D.haric[d.haric] = 1; tercih(); cizMaas(); } else if (d.enf) { t.blur(); enfKaydet(d.enf, t.type === 'checkbox' ? t.checked : t.value); } else if (d.alan) sepetAyar(t.closest('[data-ayar]').dataset.ayar, d.alan, t.value); else if (t.id === 'aAd') alarmIpucu();
    else if (d.bk) { var g = {}; if (t.type === 'checkbox') g[d.bk] = t.checked; else if (d.bk === 'maasGunu') { var n = Math.round(oku(t.value)); if (n < 1 || n > 31) return mesaj('1 ile 31 arası bir gün yaz.'); g.maasGunu = n; } else { var y = oku(t.value); if (!(y >= 1)) return mesaj('En az 1 yaz.'); g.oynak = y; } t.blur(); bKaydet(g); }
  });
  document.addEventListener('submit', function (e) {
    if (e.target.id !== 'alarmForm') return; e.preventDefault(); var f = oku($('aFiyat').value), ad = $('aAd').value, y = $('aYon').value, s = fiyat(ad); if (!(f > 0)) return mesaj('Alarm fiyatını yaz.');
    if (s && (y === 'alt' ? s <= f : s >= f)) return mesaj('Fiyat zaten bu seviyede: ' + fiyatY(s, paraB(ad)) + '.');
    $('aFiyat').value = ''; document.activeElement.blur(); bKaydet({ alarmlar: H.liste(D.bildirim.alarmlar).concat([{ id: 'a' + Date.now().toString(36), ad: ad, y: y, f: f }]) }).then(function () { mesaj(D.aboneMi ? 'Alarm kuruldu.' : 'Alarm kaydedildi. Çalması için bildirimleri aç.'); });
  });
  $('vSira').onchange = cizVarlik; $('vEkleAc').onclick = function () { formAc($('vForm').hidden); }; $('fVazgec').onclick = function () { formAc(false); }; $('vForm').onsubmit = formKaydet; $('vForm').oninput = formCiz;
  ['mTek', 'mTL', 'mUSD'].forEach(function (i) { $(i).oninput = cizMaas; });
  $('oGecmis').addEventListener('toggle', function () { if (this.open && hazir()) cizGecmis(); });
  $('yHedef').onsubmit = function (e) { e.preventDefault(); var a = oku($('hAlt').value), u = oku($('hUst').value), m = oku($('hAylik').value); if (!(a > 0)) return mesaj('Hedef tutarını yaz.'); document.activeElement.blur(); yol('ayar/hedef').set({ alt: a, ust: Math.max(a, u), aylik: m }).then(function () { mesaj('Hedef kaydedildi.'); }).catch(function () { mesaj('Kaydedilemedi.'); }); };
  $('yIndir').onclick = yedekIndir; $('yCsv').onclick = csv; $('yYukle').onclick = function () { $('yDosya').click(); }; $('yDosya').onchange = function () { if (this.files[0]) yedekYukle(this.files[0]); this.value = ''; };
  $('yCikis').onclick = function () { auth.signOut().then(function () { location.reload(); }); };
  var rz; window.addEventListener('resize', function () { clearTimeout(rz); rz = setTimeout(ciz, 200); });
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(function () {});
  git(location.hash.slice(1) || 'ozet', true); window.addEventListener('hashchange', function () { git(location.hash.slice(1), true); });
})();
