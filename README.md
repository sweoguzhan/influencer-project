# 🎯 TikTok Micro-Influencer Avcısı

Belirli keyword'lerde (örn. "Diyete Giriyorum", "Kilo Verdim") içerik üreten,
**az takipçili ama yüksek etkileşimli** TikTok creator'larını bulup marketing
için listeleyen dashboard.

## Mantık
Anahtar metrik **etkileşim oranı** (`ortalama etkileşim / ortalama izlenme`).
Skor, yüksek etkileşimi ödüllendirir ve ~10k takipçi civarındaki micro-influencer'ları
üste taşır. Büyük hesaplar hafifçe cezalandırılır — çünkü amaç "gizli cevher" bulmak.

## Kurulum & çalıştırma
```bash
pip install -r requirements.txt
streamlit run app.py
```
Tarayıcıda açılır → keyword'leri kontrol et → **Tara** → filtrele → **CSV indir**.

## Veri kaynakları
- **Örnek veri (varsayılan):** API/internet gerekmez. Dashboard'u ve skorlamayı
  anında test etmek için. Sayılar deterministiktir (rastgele değil).
- **Canlı TikTok (deneysel):** ücretsiz `TikTokApi` kütüphanesi. Çalışması için:
  ```bash
  pip install TikTokApi playwright
  python -m playwright install chromium
  ```
  ve bir `ms_token` cookie değeri (tiktok.com > DevTools > Application > Cookies > ms_token).
  TikTok bot koruması nedeniyle bloklanabilir.

## Dosyalar
| Dosya | Görev |
|-------|-------|
| `app.py` | Streamlit dashboard (arayüz + akış) |
| `tiktok_client.py` | Veri çekme katmanı — kaynak burada soyutlanır |
| `scoring.py` | Etkileşim oranı, skor, micro-influencer filtresi |

## İleride büyütme
Ücretli ama sağlam bir kaynağa (Apify / EnsembleData / RapidAPI) geçmek için
**sadece** `tiktok_client.py` içine yeni bir `BaseClient` alt sınıfı ekle ve
`get_client()`'a bağla — `app.py` ve `scoring.py` aynı kalır.
