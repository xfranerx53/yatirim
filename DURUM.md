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
| `araclar/analiz.py` | Her gün 07:20 ve 18:40 (TR) çalışan analiz motoru. Çıktılar: `analiz.json` (puan, gerekçe, bilanço, haber, geçmiş testi), `puan_gecmis.json` (geçmiş puanlar), `puan.json` (bildirim için kısa liste), `sicil.json` (o gün gerçekten verilen puan), `gecmis.json` (kapanışlar ve USDTRY) |
| `araclar/veri.py`, `olcut.py`, `puan.py`, `haber.py` | Kaynaklar, ölçütler (enflasyon muhasebesi düzeltmesi dahil), puanlama, haber toplama ve yorumlatma |
| `araclar/arastirma.py`, `arastirma2.py` | Ölçütlerin 154 şirkette sınanması; sonuç `arastirma.md`, `arastirma2.md`. Elle çalıştırılır |
| `araclar/enflasyon.py`, `enflasyon.yml` | Günde iki kez son resmî yıllık enflasyonu alır: `enflasyon.json` (TL: TCMB/TÜİK, dolar: BLS) |
| `database.rules.json` | Firebase kuralları: herkes yalnızca kendi kaydını görür |

Veri: Firebase `users/<uid>/` altında `defter` (tek kaynak), `portfolios` (sepet adı, reel kâr; içindeki `yillik` artık kullanılmıyor; tarih/tutar listeleri defterden türetilir), `ayar` (`hedef`; `enflasyon` {tl, usd, oto}: sepet, para birimine göre birini kullanır), `bildirim`.

**Al-sat puanı:** teknik %50, temel %35, haber %15; eksik parça atlanır. 60 ve üstü al, 40 ve altı sat bölgesi. Teknik ve temel puan, piyasadaki büyük şirketler içindeki yüzdelik sıradır; altın, Bitcoin ve fon kendi geçmişine göre puanlanır. Geçmiş testinde bilanço yalnızca açıklandığı günden sonra kullanılır, işlem ertesi kapanışta yapılır, binde 2 masraf düşülür, haber payı yoktur.

Geri dönüş: v22 commit'i `e55c175`, v20 commit'i `310390f`.
