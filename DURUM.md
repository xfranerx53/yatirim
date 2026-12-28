# yatirim: kişisel portföy uygulaması (PWA)
Adres: https://xfranerx53.github.io/yatirim/ (GitHub Pages, `main` dalı)

**Bu depo herkese açık.** Adet, maliyet, tutar, kullanıcı kimliği, şifre buraya yazılmaz. Çalışma notları özel yönetim deposundadır.

| Dosya | Görev |
|---|---|
| `index.html`, `stil.css` | Ekran iskeleti ve görünüm |
| `hesap.js` | Hesap çekirdeği. Bütün rakamlar işlem defterinden türetilir; ağ ve ekran kodu içermez |
| `uygulama.js` | Ekranlar, Firebase, canlı fiyat, bildirim aboneliği |
| `sw.js` | Çevrimdışı kabuk ve gelen bildirimler. Her yayında `VERSION` artırılır |
| `semboller.json` | Takip edilen varlıklar. Yeni varlık = buraya satır |
| `araclar/skor.py` | Hafta içi günlük: `skor.json` (teknik puan, haber), `gecmis.json` (kapanışlar ve USDTRY) |
| `database.rules.json` | Firebase kuralları: herkes yalnızca kendi kaydını görür |

Veri: Firebase `users/<uid>/` altında `defter` (tek kaynak), `portfolios` (sepet adı, enflasyon, reel kâr; tarih/tutar listeleri defterden türetilir), `ayar`, `bildirim`.
Eski sürüm (v20) commit'i: `310390f`.
