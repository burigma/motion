# BURIGMA Motion: Türkçe Kullanım Rehberi

BURIGMA Motion, Claude Code ve Codex için açık kaynaklı bir hareketli grafik (motion design) araç takımıdır.
Videoyu siz tarif edersiniz; ajan onu Python koduyla yazar. Araç takımı her kareyi Pillow + NumPy ile çizer,
koddan üretilen özgün müzik ve ses efektleriyle seslendirir, FFmpeg ile MP4'e kodlar.

- **Tarayıcı, localhost sunucusu veya API anahtarı gerekmez.** Render tamamen bilgisayarınızda ve deterministik
  çalışır: aynı dosya her seferinde aynı videoyu verir. Ajan mevcut aboneliğinizle çalışır.
- **Kendi markanız.** Renkler, fontlar, logo, ürün görselleri ve maskot sizin `brand.json` dosyanızdan ve
  görsellerinizden gelir. BURIGMA görünümü yalnızca varsayılandır.
- **Her şey isteğe bağlı.** Seslendirme, maskot, altyazı, müzik ve ses efektlerinin her biri kapatılabilir.
- **Lisans açısından temiz çıktı.** Müzik ve efektler koddan sentezlenir; depoda üçüncü taraf medya yoktur.

## 1. İki mod

| | **Film** (konuya özel motion design) | **Açıklayıcı video hattı** (hızlı sosyal medya videoları) |
|---|---|---|
| Ne için | lansman filmi, tanıtım, reklam, logo açılışı, kinetik tipografi, başlık kartı | ses kaydından veya metinden çok sayıda kısa bilgilendirici video |
| Girdi | bir brief; ajan `film.py` yazar | `voice.wav` ve/veya `script.txt` + kısa bir prompt |
| Sonuç | vektör şekiller ve morph, maskeler ve katmanlar, fizikli kinetik tipografi (düşme, sekme, esneme), harften harfe dönüşüm, goo, boya sıçraması, parçacıklar, perspektif kamera, 3D, hareket bulanıklığı, özgün müzik | temizlenmiş ve hızlandırılmış ses, kelimeyle senkron yazı, düzenlenebilir sahne planı, isteğe bağlı maskot ve altyazı, müzik ve efekt, kapak görseli |
| Format | her boyut ve kare hızı (ör. 1920×1080 veya 1080×1920, 60 fps) | 9:16, 16:9, 4:5, 1:1 (güvenli alanlarla) |

## 2. Kurulum

**Gerekenler:** Python 3.10+ ve FFmpeg (ffprobe ile birlikte).

| İşletim sistemi | FFmpeg |
|---|---|
| Windows | `winget install Gyan.FFmpeg` (PATH'te olmasa bile otomatik bulunur) |
| macOS | `brew install ffmpeg` |
| Debian / Ubuntu | `sudo apt install ffmpeg` (minimal sistemlerde `fonts-dejavu-core` da) |

```sh
git clone https://github.com/burigma/motion.git burigma-motion && cd burigma-motion
python install.py            # Windows. macOS / Linux'ta python3 install.py
```

`install.py` araç takımını kurar (bağımlılık yalnızca Pillow ve NumPy), Claude Code ve Codex için skill'i kopyalar
ve sonunda `burigma-motion doctor` çalıştırır. Seçenekler:

| Seçenek | Ne yapar |
|---|---|
| `--venv` | `./.venv` sanal ortamını oluşturup oraya kurar. Debian/Ubuntu veya Homebrew Python'da pip sisteme kurmayı reddeder ("externally-managed-environment"); bu durumda yükleyici sizi uyarır |
| `--agent claude` / `--agent codex` / `--agent none` | skill'i yalnızca bir ajana kurar ya da hiç kurmaz (varsayılan: ikisi de) |
| `--skip-pip` | Python ortamına dokunmadan yalnızca skill'i kopyalar |
| `--whisper` | senaryo olmadan kelime zamanlaması için faster-whisper (isteğe bağlı, yerel çalışır) |
| `--dry-run` | yalnızca ne yapılacağını gösterir |

### Claude Code

- **Eklenti olarak:** Claude Code içinde `/plugin marketplace add burigma/motion`, ardından
  `/plugin install burigma-motion@burigma-motion`.
- **Skill kopyası olarak:** `python install.py --agent claude` (`~/.claude/skills/burigma-motion`).

### Codex

- **Eklenti olarak:** `codex plugin marketplace add burigma/motion`, ardından `codex plugin add burigma-motion@burigma-motion`.
- **Skill kopyası olarak:** `python install.py --agent codex` (`~/.agents/skills/burigma-motion`).

Eklenti kurulumunda `burigma-motion` komutu henüz yoksa skill, ajana araç takımını eklenti klasöründen nasıl
kuracağını anlatır. Kontrol için: `burigma-motion doctor`. `[FAIL]` satırı kalmamalı.

## 3. İsteğe bağlı özellikler

| Özellik | Varsayılan | Nasıl değiştirilir |
|---|---|---|
| Seslendirme | filmlerde yok; açıklayıcı videoda verirseniz kullanılır | açıklayıcı: `--voice` vermeyin, yalnızca `script.txt` verin. Okuma hızı `project.json` → `reading_speed` (saniyede kelime) |
| Maskot | filmlerde yok; açıklayıcı videoda açık (koddan çizilen "Bit") | `project.json` → `visual.mascot: false`; kendi PNG'niz için `brand.json` → `mascot.image` |
| Altyazı | kapalı | açıklayıcı: `visual.captions: true` (kelime senkronlu); film: `cv.text` ile kendiniz çizin |
| Müzik | koddan sentezlenen özgün müzik | açıklayıcı: `audio.music: "none"` veya lisanslı bir dosya yolu; film: `film.score` atamayın ya da `film.music_file` verin |
| Ses efektleri | açık, müziğin altında otomatik dengelenir | açıklayıcı: `audio.sfx: false`; film: `score.sfx` çağırmayın |

Hepsi kapalıyken de (sessiz, maskotsuz, yalnızca metin ve altyazı) eksiksiz bir video üretilir; bu durum testlerle
doğrulanır.

## 4. Kendi markanız ve görselleriniz

`brand.json` alanları: `colors` (dark, light, accent, accent2, ink), `fonts` (display, bold, regular, mono için
.ttf/.otf yolu; verilmezse sistem fontları), `logo`, `handle`, `mascot`. Yollar, brand dosyasının bulunduğu
klasöre göre çözülür.

```sh
burigma-motion brand logo.png --name "Markam" --out markam/brand.json   # logodan başlangıç paleti
```

- **Açıklayıcı videolar:** `burigma-motion new videom --brand markam/brand.json …`
- **Filmler:** `load_brand(...)` ile markanızı yükleyin, `cv.image(yol, x, y, w=…)` ile logo, ekran görüntüsü veya
  ürün fotoğrafı yerleştirin. Perspektif katman içinde de çalışır. Ayrıntı: [Film API](FILM_API.md#your-brand-and-images).

```python
import os
from burigma_motion.motion import *

HERE = os.path.dirname(os.path.abspath(__file__))
B = load_brand(os.path.join(HERE, "brand.json"))
film = Film(1920, 1080, fps=60, duration=6, background=B["colors"]["light"], title="markam-outro")

@film.layer(0, 6)
def kapanis(cv, t):
    k = seg(t, 0.5, 1.1, SNAP)
    cv.image(B["logo"], 960, 470, h=220, opacity=k)
    cv.text("Bugün yayında", 960, 800, 96, B["colors"]["ink"], family=B["fonts"]["display"] or "sans",
            align="center", opacity=k)
```

BURIGMA adı ve logosu (`docs/media/logo.png`) MIT lisansına dahil değildir; kendi ürünlerinizde, videolarınızda
veya fork'larınızda kullanmayın. Örnek filmlerin kapanışında kendi logonuzu kullanmak için
`examples/showcase/film.py` ve `examples/promo/film.py` içindeki `LOGO_FILE` değerini değiştirin.

**Müşteri markalarını, logoları, görüntüleri ve özel maskotları depoya koymayın.** Git tarafından yok sayılan
`brands/` ve `private/` klasörlerini ya da depo dışındaki bir klasörü kullanın. Yalnızca kullanım hakkınız olan
font, görsel, müzik ve görüntüleri kullanın.

## 5. Ajanla çalışma

Skill ajana şu akışı öğretir: brief'i topla → modu seç → (film) beat sheet ve görsel kural / (açıklayıcı) plan
üret ve yönet → PNG kontak sayfasıyla kontrol et → önizleme → final render → sonucu raporla (dosya, süre,
çözünürlük, fps, ses seviyesi). Ajan tarayıcı açmaz, sunucu başlatmaz, API anahtarı istemez.

## 6. Örnek promptlar

`<köşeli parantez>` içindeki kısımları değiştirin. İstemediğiniz şeyi açıkça yazın: "seslendirme yok", "maskot yok",
"altyazı yok", "müzik yok". İngilizce örnekler: [PROMPTS.md](PROMPTS.md).

**Ürün tanıtımı**

> burigma-motion ile `<ürün>` için 20 saniyelik bir lansman filmi yap: 1920×1080, 60 fps. `<yol>/brand.json`
> marka kitimi ve `<yol>/logo.png` logomu kullan. Kurgu: 3 saniyede sorun, ürünün çözümü, animasyonlu arayüz
> kartlarıyla üç özellik, logo kapanışı. Logoda vuruşlu özgün müzik. Seslendirme ve maskot yok.

**Kinetik tipografi**

> "`<alıntı>`" sözü için 12 saniyelik kinetik tipografi yap. Harfler ağırlıklı düşsün, seksin, esnesin; bir kelime
> diğerine dönüşsün. Kırık beyaz kâğıt dokusu, siyah yazı, tek vurgu rengi. 1080×1920, 60 fps, yalnızca müzik,
> altyazı yok. Türkçe karakterleri kontrol et.

**Eğitim videosu**

> Bu metni `<konu>` hakkında 45 saniyelik 9:16 bir açıklayıcı videoya dönüştür: `<metin>`. Seslendirme yok,
> tempo metinden gelsin. Kelime senkronlu altyazı açık, maskot kapalı, sakin ton, müzik düşük. Dil: Türkçe.

> "`<kavram>` nasıl çalışır?" sorusunu 30 saniyelik özel bir filmle anlat: tek bir diyagramı adım adım kur
> (şekiller bir sonraki adıma dönüşsün), her parçayı kinetik yazıyla etiketle, 16:9. Ekrana koyacağın
> sayıları doğrula.

**Reklam**

> `<ürün>` için 9:16 ve 4:5 formatında, farklı açılış cümleleriyle üç adet 10 saniyelik reklam yap:
> "`<kanca 1>`", "`<kanca 2>`", "`<kanca 3>`". Marka renkleri `<hex kodları>`, sonda fiyat `<fiyat>` ve
> "`<eylem çağrısı>`". Enerjik müzik, seslendirme ve maskot yok.

**Seslendirmeli içerik**

> burigma-motion ile `<yol>/ses.wav` dosyasını marka renklerimizle 9:16 açıklayıcı videoya dönüştür. Metnin
> birebir hali `<yol>/script.txt` içinde. Uzun duraklamaları kısalt, hafif hızlandır, kelimeyle senkron yazı,
> altyazı açık, maskot kapalı, müzik sesin altında kısılsın; kapak görseli de üret. Dil: Türkçe.

**Marka ve formatlar**

> `<yol>/logo.png` dosyasından "`<Marka>`" adıyla bir marka kiti oluştur, paleti göster, sonra bu klasördeki
> tüm videolarda onu kullan.

> `<klasör>/film.py` filmini 9:16, 4:5 ve 1:1 olarak da hazırla; her formatı kırpmadan, kendi düzeniyle tasarla.

## 7. Film modu (komutlar)

```sh
burigma-motion fonts --install inter                          # isteğe bağlı: Inter (OFL), resmî sürümden indirilir
burigma-motion film examples/showcase/film.py --frames 2,9,18  # seçili anların kontak sayfası (PNG)
burigma-motion film examples/showcase/film.py --preview        # yarı boyut, 30 fps
burigma-motion film examples/showcase/film.py                  # final: 1080×1920, 60 fps → examples/showcase/out/
burigma-motion film examples/promo/film.py --from 6 --to 9     # yalnızca bir bölüm
burigma-motion brandmark --out motif.png                       # örnek filmlerdeki dört karolu motif (resmî logo değildir)
```

API: [FILM_API.md](FILM_API.md) · Teknik tarifler: `skills/burigma-motion/references/techniques.md` ·
Hareket dili: [MOTION_LANGUAGE.md](MOTION_LANGUAGE.md). Örnekler: `examples/showcase/film.py` (dikey, 34 sn) ve
`examples/promo/film.py` (yatay, 22 sn).

## 8. Açıklayıcı video hattı (komutlar)

```sh
burigma-motion demo                 # örnek projeyi uçtan uca üretir (ses: işletim sisteminin TTS'i) → demo-output/
burigma-motion new videom --voice ses.wav --prompt "Uyku kalitesi için 3 öneri, sakin ton" --formats 9:16,4:5 --lang tr
burigma-motion plan videom          # videom/build/plan.json: sahne planı; okuyun, düzenleyin
burigma-motion frames videom        # kontak sayfası PNG (kırmızı çerçeve = güvenli alan)
burigma-motion make videom          # ses miksi, her format için MP4, kapak PNG → videom/out/
```

- `script.txt`: seslendirmenin birebir metni, her satıra bir cümle. Zamanlamayı belirgin şekilde iyileştirir.
- `project.json`: `voice_processing.speed` (1.05–1.15, perde korunur), `max_pause` / `keep_pause` (0.35 sn'den
  uzun duraklamalar 0.2 sn'ye iner), `formats`, `audio.music`, `audio.sfx`, `visual.mascot`, `visual.captions`,
  `visual.enable_3d`, `visual.style` (pulse, grid, orbit, bold, signal, radar, beam), `cover.title`.
- Plan: sayı → `stat`, "yerine / değil / ama" → `compare`, virgüllü sıralama → `list`, soru → `question`,
  ilk cümle → `hook`, son cümle → `outro`. Ekranda yalnızca söylenen sayılar gösterilir. Düzenlediğiniz planı
  korumak için `"locked": true`; tamamen farklı bir plan için `plan --seed N`.
- Ses: müzik konuşma sırasında ~18 dB kısılır; final miks −14 LUFS, true peak ≈ −1.5 dBTP (`build/mix.json`).
- Ham seslendirme asla değiştirilmez; işlenmiş sürüm `build/voice_clean.wav` olarak yazılır.

## 9. Performans

Kareler paralel işçi süreçlerinde çizilir; toplam süre işlemci çekirdeği sayısına bağlıdır. Güncel bir masaüstü
bilgisayarda (Windows, Python 3.12) tek işçi, iki örnek filmde 1080p kare başına ortalama ~0,6 sn harcar.
2.2 sürümünde dikey showcase, 2.1'e göre yaklaşık 2,3 kat hızlandı; çıktı piksel piksel aynı.

İşçi sayısı boş RAM'e göre ayarlanır. 1080p'de her işçi en fazla ~0,4–0,5 GB kullanır; bellek azalırsa aynı anda
daha az parça çizilir. Yarıda kalan render, biten ~2 saniyelik parçalardan devam eder. Çözünürlük, kare hızı ve
kalite hiçbir zaman düşürülmez.

## 10. Sorun giderme

| Belirti | Çözüm |
|---|---|
| `FFmpeg was not found` | FFmpeg'i kurun veya `BURIGMA_FFMPEG` ortam değişkenine tam yolunu yazın |
| pip `externally-managed-environment` hatası | `python3 install.py --venv` |
| Kurulumdan sonra `burigma-motion` bulunamıyor | yeni bir terminal açın veya `python -m burigma_motion …` kullanın |
| Doctor H.264 kodlayıcı uyarısı veriyor | çalışır (libopenh264); libx264 içeren bir FFmpeg daha küçük ve net dosya üretir |
| Türkçe karakterler hatalı | `brand.json` → `fonts` alanına Türkçe destekli bir font verin; `--lang tr` |
| Sahnelerde metin yok / zamanlama kayık | `script.txt` ekleyin ve seslendirmeyle birebir aynı olduğundan emin olun; veya `--whisper` |
| `No usable font found` (minimal Linux) | `sudo apt install fonts-dejavu-core` veya `brand.json` → `fonts` |
| Render beklenenden yavaş | açılışta yazan işçi sayısına bakın; bellek kullanan uygulamaları kapatın; hareket bulanıklığı kare maliyetini katlar |
