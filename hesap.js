/* Hesap çekirdeği: tüm rakamlar yalnızca işlem defterinden türetilir. Ekran ve ağ kodu içermez. */
(function (kok, kur) {
  if (typeof module === 'object' && module.exports) module.exports = kur(); else kok.Hesap = kur();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  var NAKIT = 'NAKİT USD', GUN = 86400000, EPS = 1e-9;
  var no = function (x) { var n = Number(x); return isFinite(n) ? n : 0; };
  var gunNo = function (t) { var p = String(t).split('-'); return Math.round(Date.UTC(+p[0], +p[1] - 1, +p[2]) / GUN); };
  var gunStr = function (n) { return new Date(n * GUN).toISOString().slice(0, 10); };
  var sirala = function (d) {
    return d.slice().sort(function (a, b) { return a.t < b.t ? -1 : a.t > b.t ? 1 : a.id < b.id ? -1 : a.id > b.id ? 1 : 0; });
  };
  var liste = function (x) { return (Array.isArray(x) ? x : Object.keys(x || {}).map(function (k) { return x[k]; })).filter(Boolean); };

  function lotDus(lotlar, tutar) {           // en eski alımdan başlayarak maliyet düş
    while (tutar > EPS && lotlar.length) {
      var k = Math.min(lotlar[0].m, tutar); lotlar[0].m -= k; tutar -= k;
      if (lotlar[0].m <= EPS) lotlar.shift();
    }
  }

  /* Varlık başına pozisyon. k: al | sat | tem (temettü). adet=0 alım kaydı = aracı kurumla maliyet uyumu. */
  function pozisyonlar(defter, sonTarih) {
    var o = {};
    sirala(defter).forEach(function (e) {
      if (sonTarih && e.t > sonTarih) return;
      var r = o[e.a] || (o[e.a] = { ad: e.a, adet: 0, mal: 0, real: 0, tem: 0, kom: 0, tah: false, lotlar: [], akis: [], sonAlim: null });
      var a = no(e.adet), t = no(e.tutar), k = no(e.kom);
      if (e.k === 'tem') { r.tem += t - k; r.akis.push({ t: e.t, tutar: t - k }); return; }
      r.kom += k;
      if (e.k === 'sat') {
        var q = Math.min(a, r.adet), mal = r.adet > 0 ? q * r.mal / r.adet : 0;
        r.real += t - k - mal; r.mal -= mal; r.adet -= q; lotDus(r.lotlar, mal);
        r.akis.push({ t: e.t, tutar: t - k });
        if (r.adet < EPS) { r.adet = 0; r.mal = 0; r.lotlar = []; r.tah = false; }
      } else if (a === 0) {                  // maliyet uyumu: nakit hareketi yok, kâr ile maliyet arasında aktarım
        r.mal += t; r.real += t;
        if (t < 0) lotDus(r.lotlar, -t); else r.lotlar.push({ t: e.t, m: t });
      } else {
        r.adet += a; r.mal += t + k; r.lotlar.push({ t: e.t, m: t + k });
        if (t > 0) { r.akis.push({ t: e.t, tutar: -(t + k) }); r.sonAlim = e.t; }
        if (e.tah) r.tah = true;
      }
    });
    return o;
  }

  function xirr(akis) {                      // ikiye bölme: her zaman yakınsar
    if (akis.length < 2) return null;
    var arti = akis.some(function (x) { return x.tutar > 0; }), eksi = akis.some(function (x) { return x.tutar < 0; });
    if (!arti || !eksi) return null;
    var g0 = Math.min.apply(null, akis.map(function (x) { return gunNo(x.t); }));
    var f = function (r) { return akis.reduce(function (s, x) { return s + x.tutar / Math.pow(1 + r, (gunNo(x.t) - g0) / 365); }, 0); };
    var a = -0.9999, b = 100, fa = f(a), fb = f(b);
    if (fa * fb > 0) return null;
    for (var i = 0; i < 200; i++) { var m = (a + b) / 2, fm = f(m); if (fa * fm <= 0) { b = m; fb = fm; } else { a = m; fa = fm; } }
    return (a + b) / 2;
  }

  var sepetVarliklari = function (s) { return s.oto ? (Array.isArray(s.oto) ? s.oto : [s.oto]) : []; };

  /* Sepet özeti: kalan maliyet, enflasyon başabaşı, hedef satış, değer, verim. fiyat(ad) -> sayı|null */
  function sepetOzet(s, poz, fiyat, bugun) {
    var enf = Math.pow(1 + no(s.yillik) / 100, 1 / 365), kar = Math.pow(1 + no(s.hedef) / 100, 1 / 365), b = gunNo(bugun);
    var r = { mal: 0, basabas: 0, hedef: 0, deger: 0, real: 0, tem: 0, eksik: false, sonAlim: null, kalemler: [], vade: 0, xirr: null };
    var agir = 0, akis = [];
    sepetVarliklari(s).forEach(function (ad) {
      var p = poz[ad]; if (!p) return;
      r.real += p.real; r.tem += p.tem; akis = akis.concat(p.akis);
      if (p.sonAlim && (!r.sonAlim || p.sonAlim > r.sonAlim)) r.sonAlim = p.sonAlim;
      if (!(p.adet > 0)) return;
      p.lotlar.forEach(function (l) {
        var g = Math.max(0, b - gunNo(l.t)), e = Math.pow(enf, g);
        r.mal += l.m; r.basabas += l.m * e; r.hedef += l.m * e * Math.pow(kar, g); agir += l.m * g;
      });
      var f = fiyat(ad); if (f > 0) r.deger += p.adet * f; else r.eksik = true;
      r.kalemler.push(ad);
    });
    r.vade = r.mal > 0 ? Math.round(agir / r.mal) : 0;
    if (!r.eksik && r.deger > 0 && r.vade >= 30) r.xirr = xirr(akis.concat([{ t: bugun, tutar: r.deger }]));
    return r;
  }

  /* Eski sürümün okuduğu sepet listeleri (tarih/tutar), defterden türetilir. */
  function sepetListeleri(s, defter) {
    var V = sepetVarliklari(s), al = {}, sat = {}, mal = {}, poz = {};
    sirala(defter).forEach(function (e) {
      if (V.indexOf(e.a) < 0 || e.k === 'tem') return;
      var p = poz[e.a] || (poz[e.a] = { adet: 0, mal: 0 }), a = no(e.adet), t = no(e.tutar), k = no(e.kom);
      if (e.k === 'sat') {
        var q = Math.min(a, p.adet), m = p.adet > 0 ? q * p.mal / p.adet : 0; p.adet -= q; p.mal -= m;
        sat[e.t] = (sat[e.t] || 0) + t - k; mal[e.t] = (mal[e.t] || 0) + m;
      } else if (a === 0) { p.mal += t; if (sat[e.t] != null) mal[e.t] -= t; else al[e.t] = (al[e.t] || 0) + t; }
      else { p.adet += a; p.mal += t + k; al[e.t] = (al[e.t] || 0) + t + k; }
    });
    var y = function (x) { return String(Math.round(x * 100) / 100); };
    var A = Object.keys(al).filter(function (t) { return Math.abs(al[t]) >= 0.005; }).sort(), S = Object.keys(sat).sort();
    return { dates: A, amts: A.map(function (t) { return y(al[t]); }), sDates: S, sAmts: S.map(function (t) { return y(sat[t]); }), sCosts: S.map(function (t) { return y(mal[t]); }) };
  }

  function fiyatGun(g, t) {                  // t günündeki ya da öncesindeki son kapanış
    if (!g) return null;
    var ks = g._k || Object.defineProperty(g, '_k', { value: Object.keys(g).sort() })._k, a = 0, b = ks.length - 1, son = null;
    while (a <= b) { var m = (a + b) >> 1; if (ks[m] <= t) { son = ks[m]; a = m + 1; } else b = m - 1; }
    return son ? g[son] : null;
  }

  /* Geçmiş her gün için portföyün TL değeri ve kalan maliyeti (o günkü kurla). */
  function degerSerisi(defter, gecmis, para, bugun) {
    if (!defter.length) return [];
    var ilk = gunNo(sirala(defter)[0].t), son = gunNo(bugun), out = [], kesik = {};
    defter.forEach(function (e) { kesik[e.t] = 1; });
    var poz = null;
    for (var n = ilk; n < son; n++) {
      var t = gunStr(n); if (!poz || kesik[t]) poz = pozisyonlar(defter, t);
      var kur = fiyatGun(gecmis.USDTRY, t), d = 0, m = 0, tamam = true;
      for (var ad in poz) {
        var p = poz[ad]; if (!(p.adet > 0)) continue;
        var usd = para(ad) === 'USD', f = ad === NAKIT ? 1 : fiyatGun(gecmis[ad], t);
        if (!(f > 0) || (usd && !(kur > 0))) { tamam = false; break; }
        d += p.adet * f * (usd ? kur : 1); m += p.mal * (usd ? kur : 1);
      }
      if (tamam && d > 0) out.push({ t: t, d: d, m: m }); else out = [];   // kesintisiz son dönem
    }
    return out;
  }

  /* Para bölüştürme: yalnızca maliyetinin altındakilere, düşüş^guc ağırlığıyla.
     kalem: {ad, para, fiyat, ort, adet, mal, tam}  tam=true ise adet tam sayı (BIST lotu, fon payı) */
  function bolustur(kalemler, butce, guc) {
    var K = kalemler.filter(function (k) { return k.fiyat > 0 && k.ort > 0 && k.fiyat < k.ort; }).map(function (k) {
      return Object.assign({}, k, { dusus: 1 - k.fiyat / k.ort });
    }).sort(function (a, b) { return b.dusus - a.dusus; });
    var W = K.reduce(function (s, k) { return s + Math.pow(k.dusus, guc); }, 0);
    K.forEach(function (k) { k.oran = W ? Math.pow(k.dusus, guc) / W : 0; k.ideal = butce * k.oran; });
    var tam = K.filter(function (k) { return k.tam; }), kes = K.filter(function (k) { return !k.tam; });
    var kasa = tam.reduce(function (s, k) { return s + k.ideal; }, 0);
    tam.forEach(function (k) { k.al = Math.round(k.ideal / k.fiyatB); kasa -= k.al * k.fiyatB; });   // en yakın tam adet
    var sapma = function (k, d) { return Math.abs(k.ideal - (k.al + d) * k.fiyatB) - Math.abs(k.ideal - k.al * k.fiyatB); };   // d adet oynatınca paydan sapma artışı (TL)
    while (kasa < -EPS) {                    // bütçe aşıldıysa payları en az bozandan birer adet geri al
      var cok = null; tam.forEach(function (k) { if (k.al > 0 && (!cok || sapma(k, -1) < sapma(cok, -1))) cok = k; });
      cok.al--; kasa += cok.fiyatB;
    }
    for (;;) {                               // artan yetiyorsa payına en çok yaklaşana ekle
      var en = null;
      tam.forEach(function (k) { if (k.fiyatB <= kasa + EPS && (sapma(k, 1) < 0 || !kes.length) && (!en || sapma(k, 1) < sapma(en, 1))) en = k; });
      if (!en) break; en.al++; kasa -= en.fiyatB;
    }
    if (kes.length && kasa > EPS) {          // tam adete sığmayan para küsuratlı alınabilenlere
      var wk = kes.reduce(function (s, k) { return s + k.oran; }, 0);
      kes.forEach(function (k) { k.ideal += kasa * k.oran / wk; }); kasa = 0;
    }
    kes.forEach(function (k) { k.al = k.ideal / k.fiyatB; });
    K.forEach(function (k) { k.tutarB = k.al * k.fiyatB; k.tutar = k.al * k.fiyat; k.yeniOrt = k.adet + k.al > 0 ? (k.mal + k.tutar) / (k.adet + k.al) : k.ort; });
    return { kalemler: K, artan: Math.max(0, kasa) };
  }

  /* Hedefe kaç ay: reel (enflasyondan arındırılmış) yıllık getiri; aylık katkının enflasyonla arttığı varsayılır. */
  function hedefAy(deger, aylik, reel, hedef) {
    if (deger >= hedef) return 0;
    var i = Math.pow(1 + reel, 1 / 12) - 1;
    if (Math.abs(i) < 1e-12) return aylik > 0 ? (hedef - deger) / aylik : Infinity;
    var n = Math.log((hedef * i + aylik) / (deger * i + aylik)) / Math.log(1 + i);
    return isFinite(n) && n > 0 ? n : Infinity;
  }
  function gerekliAylik(deger, ay, reel, hedef) {
    var i = Math.pow(1 + reel, 1 / 12) - 1, b = Math.pow(1 + i, ay);
    return Math.max(0, i ? (hedef - deger * b) * i / (b - 1) : (hedef - deger) / ay);
  }

  return { NAKIT: NAKIT, liste: liste, gunNo: gunNo, gunStr: gunStr, sirala: sirala, pozisyonlar: pozisyonlar, xirr: xirr, sepetVarliklari: sepetVarliklari,
    sepetOzet: sepetOzet, sepetListeleri: sepetListeleri, fiyatGun: fiyatGun, degerSerisi: degerSerisi, bolustur: bolustur, hedefAy: hedefAy, gerekliAylik: gerekliAylik };
});
