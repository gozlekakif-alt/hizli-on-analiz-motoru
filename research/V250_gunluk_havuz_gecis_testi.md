# V250 — Gün başından oluşan 5×16 havuzların bağımsız testi

## Kesin havuz kuralı
- Her yeni takvim gününde G(1..80)=0 ve sıralama 1..80.
- Her çekiliş **öncesi** mevcut sıralamadan H1..H5 (16 sayı) belirlenir ve 20 gerçek sayının dağılımı puanlanır.
- Çekilişten **sonra** 20 sayının günlük G değeri +1; sıralama azalan G ile **kararlı sıralama** (eşitlikte önceki sıra korunur) ile yenilenir.
- Gün bitene kadar her çekilişte bu işlem tekrarlanır; saat başında sıfırlama yok.
- 72Ç bilgi amaçlıdır, havuz yerleşimini etkilemez.

## Arşivden geleceğe test (13.12.2026)
- Eğitim: veri.txt, 16.007 çekiliş (Ağustos–Ekim 2026).
- Test: veri_yeni.txt, 609 çekiliş (10–12 Aralık 2026).
- Girdi: önceki 3 veya 6 çekilişin H1..H5 20 sayı dağılımı (15/30 boyutlu).
- Yöntem: Eğitimdeki en yakın K=30 veya 100 hareket dizisinin sonraki havuz dağılımı ortalaması. L1 uzaklık.
- Testte bir dizinin tüm çekilişleri aynı takvim gününden olmalı; yalnızca sonraki çekiliş hedef alınır. Eğitim ve test ayrıdır.
- Hata: 5 havuz üzerinde mutlak sapma ortalaması (MAE). Basit kıyas: her havuz için 4 sayı.

| Önceki çekiliş | Komşu | Eğitim örneği | Test | Model MAE | Sabit-4 MAE | En yüksek tahminli havuzda gerçekleşen ortalama |
|---|---:|---:|---:|---:|---:|---:|
| 3 | 30 | 15782 | 598 | 1.2697 | 1.2114 | 4.0151 |
| 6 | 30 | 15560 | 589 | 1.2751 | 1.2122 | 3.9457 |
| 3 | 100 | 15782 | 598 | 1.2440 | 1.2114 | 3.9866 |
| 6 | 100 | 15560 | 589 | 1.2473 | 1.2122 | 3.9389 |

**Sonuç:** Testte dört öğrenme ayarı da sabit-4 beklentisinden daha kötü. Havuzların hareketleri kaydedilebilir; şu an kupon seçiminde doğrulanmış avantaj yok.

**Sınırlar:** Eski arşiv ve canlı arşiv arasında zaman boşluğu var; günlük arşivin başlangıcı günün gerçek ilk çekilişi olmayabilir. Bu durumda başlangıç G=0 yalnızca dosyada gözlenen ilk çekilişten itibaren doğrudur. Model seçimi aynı test kümesi üzerinde yapıldığından ileriye dönük yeni günlerle tekrar sınanmalıdır. Havuzlar rastgele çekilişin olasılıklarını değiştirmez.
