# V253 — 70 günlük sayı bazlı üçlü + günlük havuz + 72 saat testi

Kaynak: veri.txt, 05.08–13.10.2026 son 70 takvim günü. İlk 50 gün eğitim, sonraki 20 gün test. Tam 12 çekilişli saatlerde 02,07,12 ve 17,22,27 ilk altı; 32,37,42,47,52,57 hedef. Eğitim 900 saat × 6 = 5400 hedef çekiliş; test 353 saat × 6 = 2118 hedef çekiliş. Her hedefte 80 sayının tamamı puanlanıp 10 sayı seçilir; sonuç öncesi bilgi kullanılır.

Öznitelikler: İlk 3 ve ikinci 3 çekilişteki sayı görülme adedi a,b (0..3); günlük G ile her çekiliş sonrası kararlı yeniden sıralanan beş 16'lık havuzdan hedef öncesi havuz (H1..H5); hedef anından önceki son 72 takvim saatinde sayının kaç kez geldiği (6'lık bant, son bant 72+). İlk altıda hiç çıkmayanlar a=0,b=0 olarak ayrıca temsil edilir.

Eğitimde her kategori için sayı başına sonraki çekiliş isabet oranı; Laplace/önsel düzeltme p=(isabet+25)/(örnek+100). Skor eşitliğinde küçük sayı önce. Modeller: yalnız a,b; yalnız havuz; yalnız 72 saat; tüm kategorilerin birleşimi. Bunlar dört ayrı basit tablo-tabanlı öğrenicidir, gelişmiş makine öğrenmesi değildir.

| Model | Son 20 gün 2118 çekilişte toplam isabet | 10 sayıda çekiliş başına ortalama |
|---|---:|---:|
| Teorik rastgele beklenti | 5295 | 2.5000 |
| Üçlü a,b | 5298 | 2.5014 |
| Günlük havuz | 5334 | 2.5184 |
| 72 saatlik frekans | 5385 | 2.5425 |
| Birleşik a,b,havuz,72 saat | 5296 | 2.5005 |

Not: Rastgele satırı gerçek kupon deneyi değil, 2118×2.5=5295 matematiksel beklentidir. Bu veri üzerinde dört modelin karşılaştırılması sonrası en yüksek görünen modelin seçilmesi seçim yanlılığı doğurur. 72 saatlik frekansın +0.0425 avantajı çok küçüktür; istatistiksel güvenilirlik ve gelecekte devamlılık gösterilmedi. Birleşik kategoriler veri seyrekliği nedeniyle genellenmeyebilir. Hedef anına kadar olan önceki hedef sonuçları hem G hem 72 saat frekansına dahildir; gelecek sonuçlar kullanılmaz. Günlük G gün değişiminde sıfırlanır; 72 saat frekansı gün sınırında sıfırlanmaz. Veri başlangıcındaki ilk 72 saat frekansı eksiktir ancak test dönemi öncesinde yeterli geçmiş mevcuttur.

Sonraki araştırma: üçlü×havuz×72 saat ilişkisini doğrudan büyük kategorilerle bölmek yerine düzenlileştirilmiş eklemeli skorlar ve gün bazlı ileri doğrulama; 0/6 grubunu ve son altı hedefte önceki isabetleri ayrı kontrol; yeni bağımsız tarihlerle test. Bu raporun sonuçları gerçek kupon avantajı göstermez.
