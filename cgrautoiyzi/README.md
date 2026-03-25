# cgrautoiyzi

CGR Tools diye gecen masaustu arayuz. CustomTkinter, karanlik tema, soldan mod secip ortada calisiyorsun. Flask falan yok; acinca dogrudan pencere geliyor.

## ne is yapar

**Iyzico Dorker** — DuckDuckGo uzerinden dork uretip / aratip site topluyor. "Sadece dork" veya "dork + check" modlari var. Dork tarafi ile token tarafi icin thread sayilari ayri ayarlanabiliyor (slider 1–30 civari), proxy'yi mod bazinda acip kapatabiliyorsun. Uzun islerde duraklat / devam var, UI donmasin diye log ve sonuclar kuyruktan geliyor.

**Auto-Iyzi** — Secilen txt listesine gore token cekme, API olusturma, 3DS validate gibi isler. Yine coklu thread, calisirken thread sayisini oynatabiliyorsun, pause/stop mantigi var. Bulunan API kayitlari sqlite'a yaziliyor (`cgr_apis.db`), sonra card checker veya ayarlar tarafinda kullaniliyor.

**Card Checker** — Veritabaninda duran iyzico API kayitlarina karsi kart satirlari deniyor. Platforma gore (woo, opencart vs.) token / odeme akisi farkli yerlere gidiyor; detay kodda. Bazi platformlar bloklu listelenmis, onlar skip.

**Moneris Dorker / Moneris Card** — Ayni mantik ama Moneris tarafi icin ayri pipeline. Dork + verify threadleri, yine pause/resume, proxy toggle.

**Generator** — BIN + mm/yy/cvv ile Luhn uyumlu kart uretip (miktari sen yaziyorsun) istege bagli dis check var; thread ayari var.

**Settings** — Proxy'yi kaydediyor (`cgr_settings.json`). Kayitli API listesini gorebilir, silme, aktif/pasif, gateway filtresi (iyzico / moneris / hepsi). Ayrica toplu 3DS veya CVC2 durum taramasi icin butonlar var.

Mongo tarafi tam zorunlu degil: `mongo_logger` pymongo ile baglanmaya calisiyor, yoksa konsolda uyari verip devre disi kaliyor. Log istiyorsan local mongo + `pip install pymongo`.

## calistirma

```bash
cd cgrautoiyzi
pip install -r requirements.txt
python -m app.main
```

Gereksinimler `requirements.txt` icinde; ekstra olarak sadece mongo log icin pymongo.

## notlar

Proxy kullanman iyi olur, ozellikle cok site geziyorsan rotating mantikli. Ayarlarda genelde `host:port:user:pass` formati gecer; `user:pass@host:port` veya `http://...` da tutuyor.

Kart satiri: `kartno|mm|yyyy|cvv` — yil 4 hane de yazsan kod 2 haneye indiriyor.

`cgr_apis.db` ve `cgr_settings.json` proje kokunde duruyor; uygulamayi kapatip acinca silinmez, elle silmedikce kalir.

---

Kisa ingilizce: desktop CustomTkinter toolkit for Iyzico/Moneris workflows (dorking, tokens/APIs, 3DS, card checks against local DB, BIN gen, Moneris tools). Run: same commands as above.

---

by skzyzskz

disclaimer: this is for educational purposes only. using this on cards you dont own is illegal. i dont take any responsibility for what you do with this. use at your own risk.

sorumluluk reddi: bu sadece egitim amaclidir. size ait olmayan kartlarda kullanmak yasadisidir. bununla ne yaptiginizdan sorumlu degilim. risk size ait.
