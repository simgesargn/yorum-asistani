# yorum-asistani

Son dönemde viral olan içeriklerin bir kısmı seyirciyi işin içine katıyor: videonun sonunda A, B, C gibi seçenekler veriliyor, izleyici tercihini yorumlara yazıyor. Ben de bu içeriklerden yola çıkarak bir yorum asistanı geliştirdim.

Oylar yorumlara yazıldığı için saymak zor. Biri "A" yazıyor, biri "bence C olsun", biri sonradan fikrini değiştiriyor, arada sorular kaynıyor.

Bu araç yorumları YouTube'un resmi API'siyle çekip SQLite'a kaydediyor, oyları sayıyor, hangi soruların cevapsız kaldığını gösteriyor ve cevap taslağı hazırlıyor. Taslakları okuyup onaylamadan hiçbir cevap gitmiyor.

![Örnek rapor](docs/ornek-rapor.png)

Görseldeki veri temsili. Bu repoda gerçek yorum ya da kullanıcı adı yok.

## Hemen denemek için

API anahtarı gerekmiyor, Python 3.10 ve üstü yeterli.

```bash
git clone https://github.com/simgesargn/yorum-asistani.git
cd yorum-asistani
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
yorum-asistani demo
```

Rapor `demo-cikti/rapor.md` dosyasına yazılıyor.

## Oylar nasıl sayılıyor

- Herkesin bir videoda tek oyu var. Birden fazla yazdıysa sonuncusu geçerli.
- "A ya da B" gibi kararsız yorumlar ve "A mı olacak?" gibi sorular oy sayılmıyor.
- Kanal sahibinin kendi yorumları ve spam sayılmıyor.
- "B olsun, yeni bölüm ne zaman?" hem B oyu sayılıyor hem de cevap bekleyen sorulara giriyor.

Sayım SQL tarafında, `ROW_NUMBER()` ile kişi başına son oyu alarak yapılıyor. Rapor sorgularının hepsi [`sorgular`](src/yorum_asistani/sorgular) klasöründe ayrı dosyalar halinde duruyor.

## Veritabanı

| Tablo | İçinde ne var |
|---|---|
| `videolar` | başlık, tarih, o bölümün şıkları |
| `yorumlar` | yorum metni, beğeni, kategori, oy |
| `taslaklar` | cevap metni ve durumu (bekliyor, onaylandı, reddedildi, gönderiliyor, gönderildi) |
| `ayarlar` | yazar özetlerinde kullanılan rastgele değer |

Kullanıcı adlarını kaydetmiyorum. Aynı kişinin iki kez oy verip vermediğini anlamak için kanal kimliğinin özetini (hash) tutmak yetiyor.

Onay kuralı sadece Python'da değil, veritabanında da var. Onaylanmamış bir taslağı "gönderildi" yapmaya çalışırsan SQLite trigger'ı hata veriyor.

## Kendi kanalında kullanmak

1. [Google Cloud Console](https://console.cloud.google.com/)'da bir proje aç, "YouTube Data API v3"ü etkinleştir, bir API anahtarı oluştur.
2. `cp .env.example .env` ile dosyayı kopyala, `YOUTUBE_API_KEY` ve `KANAL_ID` alanlarını doldur.
3. `pip install -e ".[youtube]"`

```bash
yorum-asistani cek --son 5            # son 5 videonun yorumları
yorum-asistani cek --video VIDEO_ID --secenekler A,B
yorum-asistani rapor                  # raporlar/rapor.md
yorum-asistani taslak                 # cevap taslaklarını hazırla
yorum-asistani onayla                 # tek tek oku, düzenle, onayla ya da reddet
yorum-asistani gonder                 # onayladıklarını listeler, göndermez
yorum-asistani gonder --gercekten     # gönderir
```

Cevap göndermek için API anahtarı yetmiyor. Google Cloud'da "Masaüstü uygulaması" türünde bir OAuth istemcisi oluşturup dosyayı `client_secret.json` adıyla klasöre koymak gerekiyor. İlk gönderimde tarayıcıda Google'ın izin ekranı açılıyor. Giriş yapılan hesap `KANAL_ID` ile aynı değilse araç duruyor.

Taslak cümleleri [`sablonlar.json`](src/yorum_asistani/sablonlar.json) içinde. Kopyalayıp kendine göre değiştirebilir, `.env` içindeki `SABLON_DOSYASI` ile gösterebilirsin. İçinde `[gün ve saat yaz]` gibi köşeli parantez kalan taslak onaylanamıyor.

Günlük ücretsiz kota 10.000 birim. Bir sayfa yorum okumak 1, bir cevap göndermek 50 birim. YouTube verisi yenilenmeden en fazla 30 gün saklanabildiği için `cek` komutu daha eskileri siliyor. Aracı uzun süre kullanmayacaksan `yorum-asistani temizle` komutunu çalıştır.

## Bilerek yapmadığı şeyler

- Başka hesaplardan otomatik izleme, beğeni ya da yorum
- Birden fazla hesap yönetme
- Tarayıcıyı otomatik kullanarak etkileşim üretme
- Taslakları toplu onaylama

İlk üçünü YouTube ve Instagram sahte etkileşim sayıyor ([YouTube'un kuralı](https://support.google.com/youtube/answer/3399767)). Buradaki amaç gerçek izleyicinin yazdığını kaçırmamak.

## Ne kadar doğru çalışıyor

Yorumlar makine öğrenmesiyle değil, elle yazılmış kurallarla sınıflanıyor. `yorum-asistani degerlendir` komutu sonucu elle etiketlenmiş örnek yorumlarla karşılaştırıyor:

| Tür | Adet | Kesinlik | Duyarlılık |
|---|---:|---:|---:|
| Oy | 22 | 1.00 | 0.95 |
| Soru | 7 | 1.00 | 0.86 |
| Övgü | 9 | 1.00 | 0.67 |
| Eleştiri | 6 | 1.00 | 0.83 |
| Spam | 3 | 1.00 | 1.00 |
| Diğer | 7 | 0.54 | 1.00 |

54 yorumun 53 tanesinde oy doğru okundu.

Örnekler az ve uydurma, kurallar da bunlara bakarak yazıldı. Yani bu sayılar gerçek yorumlardaki başarıyı göstermiyor. Komut yanlış bildiklerini de listeliyor, mesela "Bravo" övgü listesinde olmadığı için "diğer"e düşüyor.

## Testler

```bash
pip install -e ".[gelistirme]"
pytest
```

Testler internete çıkmıyor.

## Sırada ne var

- Instagram yorumlarını okumak. Resmi Graph API için [taslak modül](src/yorum_asistani/instagram.py) hazır ama gerçek hesapla denenmedi ve komutlara bağlı değil.
- Oylama için son tarih belirleyebilmek
- Yeterince etiketli yorum birikince kuralları basit bir modelle karşılaştırmak

## In English

A small Python tool for creators who let viewers vote in the comments. It reads comments from your own YouTube videos through the official Data API, stores them in SQLite, counts A/B/C votes (one per viewer, last one wins), and drafts short Turkish replies. Nothing is sent until you approve each reply yourself. It does not automate views, likes or comments from other accounts. Run `yorum-asistani demo` to try it with made-up data, no API key needed.

## Lisans

[MIT](LICENSE)
