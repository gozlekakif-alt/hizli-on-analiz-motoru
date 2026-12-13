# V252 — Saatin ilk 3 + ikinci 3 çekilişi: 70 günlük ileri test

Kaynak: veri.txt. 70 takvim günü 05.08–13.10.2026. Tam 12 çekilişli saatler: 1253. İlk 50 gün: 900 saat eğitim; son 20 gün: 353 saat test. Her saatte 02,07,12 / 17,22,27 öğrenme; 32,37,42,47,52,57 hedef. Her sayı için iki üçlüde 0/3,1/3,2/3,3/3 sayılır. Tablo test dönemi 6 hedef çekilişinin toplam tek-sayı isabet yüzdesini gösterir. Her sayının rastgele temel beklentisi %25'tir.

| İlk üçlü / ikinci üçlü | Eğitimde örnek sayı-saat | Eğitim isabet % | Testte örnek sayı-saat | Test isabet % |
|---|---:|---:|---:|---:|
| 0/3–0/3 | 12861 | 25.23 | 5003 | 25.10 |
| 0/3–1/3 | 12873 | 24.65 | 5036 | 25.35 |
| 0/3–2/3 | 4221 | 25.33 | 1633 | 25.35 |
| 0/3–3/3 | 474 | 24.12 | 176 | 23.86 |
| 1/3–0/3 | 12727 | 24.93 | 5007 | 24.78 |
| 1/3–1/3 | 12727 | 24.96 | 5164 | 25.13 |
| 1/3–2/3 | 4365 | 25.44 | 1676 | 24.85 |
| 1/3–3/3 | 478 | 24.27 | 176 | 22.35 |
| 2/3–0/3 | 4266 | 25.23 | 1644 | 24.09 |
| 2/3–1/3 | 4309 | 24.92 | 1667 | 24.99 |
| 2/3–2/3 | 1411 | 24.27 | 579 | 24.64 |
| 2/3–3/3 | 134 | 25.87 | 60 | 29.17 |
| 3/3–0/3 | 514 | 27.40 | 184 | 25.18 |
| 3/3–1/3 | 456 | 23.50 | 174 | 24.81 |
| 3/3–2/3 | 169 | 25.84 | 56 | 24.70 |
| 3/3–3/3 | 15 | 24.44 | 5 | 23.33 |

0/3–0/3 grubunun son 6 hedefte test oranları sırasıyla 32: %24.01; 37: %25.48; 42: %24.39; 47: %26.88; 52: %25.14; 57: %24.69. Bunlar altı pozisyondan seçilerek avantaj sayılmamalı.

## Sonraki deney için ön-kayıtlı karma model tasarımı

1. Gün başında G=0 ile 5×16 havuz, her çekiliş sonrasında günlük G ile kararlı sıralama; her hedef öncesinde güncel havuz ve 72Ç frekansı.
2. Her saat 02–27 ilk altı çekilişten sayı başına (a,b) 0..3 çifti, ilk altı toplam, son görülme, ilk altıda hiç gelmeyen bayrağı.
3. Hedef 32,37,42,47,52,57 öncesinde yalnızca gerçekleşmiş önceki hedef çekilişler kullanılabilir.
4. “72 saat” son 72 takvim saati olarak tanımlanır; 72 çekilişle karıştırılmaz. G havuzu gün başından devam eder, 72 saat geçmişi yalnızca ayrı özniteliktir.
5. Her sayı için skorun gerçek hedefe dönük 0/1 tahmini ayrı günler üzerinde kronolojik sınanır. Hedef: 10 sayılık kolon için ortalama isabet, log-loss/Brier; kontrol: %25 olasılık ve rastgele 10 sayı (ortalama 2.5 isabet). Eğitimde seçilen hiperparametreler test döneminde değişmez.
6. Saatlik altı hedef için aynı sayı ve saat gözlemleri bağımlı olduğundan güven aralıkları gün bazında hesaplanmalı.
7. Şimdiki tablo **yalnızca üçlü sınıflarının analizi**; havuzla harmanlanmış modelin çalıştığını kanıtlamaz.

## İlk bulgu

0/3–0/3 grubunun test isabeti %25.10: sırf ilk altıda gelmemek sonraki altıda artış sağlamıyor. Nadir 2/3–3/3 test oranı %29.17, sadece 60 sayı-saat örneği var; doğrulanmış avantaj değil.
