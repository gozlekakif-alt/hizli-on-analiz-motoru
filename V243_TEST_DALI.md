# V243 çekiliş saati testi
- Yalnız test dalı: `test/v243-cekilis-saati`; ana pano ve eski günlük değişmez.
- Streamlit giriş dosyası: `v240_mobil_bes_havuz.py`. Mevcut GitHub bağlantısıyla ana çekiliş arşivi okunur; tüm yazmalar test dalınadır. Test günlüğü `tahmin_gunlugu_v243_test.json`, yeni deneyim klasörü `v243_tecrube_test/`.
- Yeni kolon, son doğrulanmış satırdan hesaplanan çekiliş saatinden önce yazılabilir. GitHub'ın oluşturduğu commit saati de hedef saatten önceyse ve sonuç zamanı hedefle uyuşursa canlı puana girer. Eski ve doğrulanamayan kayıtlar geriye dönük gösterilir. Eksik sonuç geldiğinde yeniden eşleştirilir. Bu pano otomatik çekiliş kaynağı ya da zamanlayıcı değildir; kayıt pano çalıştığında yapılır.
- Bütün 20 sonuç öğrenme arşivinde kalır. Pembe ve sarının isabetlerinde çekiliş öncesi havuz ve sıra, bant, son rakam, gün içi ve 72 çekiliş sıklığı saklanır. Eksik 72'lik pencereden kesin havuz/frekans türetilmez; günlük sayaç yanında gözlenen çekiliş adedi vardır. Doğrulanmış kolonlar aynı hedefte sabit rastgele ölçümle karşılaştırılır.
- Mavi kolon yok. Pembe ve sarının özellikleri ile rastgele kıyas, yeterli ayrı ileri test oluştuğunda incelenmelidir. İsabetlerin özellikleri tek başına üstünlük kanıtı değildir.
- Test: `python -m unittest -v test_v243_journal_timing`. Uygulama: `streamlit run v240_mobil_bes_havuz.py`.
