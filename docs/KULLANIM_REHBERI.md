# BURIGMA Motion — Türkçe Kullanım Rehberi

BURIGMA Motion; bir seslendirme dosyası, marka referansları ve kısa bir prompt ile kısa, bilgilendirici,
animasyonlu sosyal medya videoları üretir. Tüm kareler Python (Pillow + NumPy) ile çizilir, FFmpeg ile MP4'e
kodlanır. **Tarayıcı önizlemesi, localhost sunucusu veya API anahtarı gerekmez**; Claude Code veya Codex mevcut
aboneliğinizle yönetmen rolünü üstlenir.

## 1. Kurulum

1. Python 3.10+ ve FFmpeg kurun:
   - Windows: `winget install Gyan.FFmpeg`
   - macOS: `brew install ffmpeg`
   - Ubuntu/Debian: `sudo apt install ffmpeg`
2. Depo klasöründe:
   ```sh
   python install.py              # Pillow + NumPy, araç takımı ve Claude Code/Codex skill'leri
   python install.py --agent claude   # yalnızca Claude Code
   python install.py --skip-pip       # Python ortamına dokunmadan yalnızca skill kopyala
   python install.py --dry-run        # ne yapılacağını göster
   ```
3. Kontrol: `burigma-motion doctor` — `[FAIL]` satırı kalmamalı. Windows'ta winget ile kurulan FFmpeg PATH'te
   olmasa bile otomatik bulunur; libx264 içeren (GPL) derleme tercih edilir, yoksa libopenh264 kullanılır.
4. İsteğe bağlı: `python install.py --whisper` → senaryo olmadan da kelime düzeyinde zamanlama (yerel çalışır).

## 2. İlk deneme

```sh
burigma-motion demo
```
Örnek senaryo yerel TTS ile seslendirilir, duraklamalar temizlenir, sahneler planlanır, müzik ve efektler
senkronlanır; `demo-output/out/` altında MP4 ve kapak PNG oluşur.

## 3. Kendi videonuz

```sh
burigma-motion new videom --voice ses.wav --prompt "Uyku kalitesi için 3 öneri, sakin ton" --formats 9:16,4:5 --lang tr
burigma-motion brand logo.png --name "Markam" --out videom/brand.json
```

- `videom/script.txt`: Seslendirmenin birebir metni, her satıra bir cümle. Zamanlamayı belirgin şekilde iyileştirir.
- `videom/project.json` önemli alanlar:
  - `voice_processing.speed`: 1.05–1.15 (perde korunarak hızlandırma)
  - `voice_processing.max_pause` / `keep_pause`: 0.35 sn'den uzun duraklamalar 0.2 sn'ye kısaltılır
  - `formats`: `9:16`, `16:9`, `4:5`, `1:1`
  - `audio.music`: `"auto"` (koddan üretilen özgün müzik), `"none"` veya lisanslı bir müzik dosyası yolu
  - `visual.mascot`, `visual.enable_3d`, `visual.style` (pulse, grid, orbit, bold, signal, radar, beam)
  - `cover.title`: kapak başlığı (videonun içine gömülmez)

```sh
burigma-motion plan videom      # videom/build/plan.json
burigma-motion frames videom    # kontrol için kontak sayfası PNG (kırmızı çerçeve = güvenli alan)
burigma-motion make videom      # ses miksi, her format için MP4, kapak PNG
```

Ham seslendirme asla değiştirilmez; işlenmiş sürüm `build/voice_clean.wav` olarak yazılır.

## 4. Ajanla çalışma

Claude Code veya Codex'e örneğin şunu yazın:

> burigma-motion ile `ses.wav` dosyasını marka renklerimizle 9:16 bir açıklayıcı videoya dönüştür. Konu: yapay
> zekâ ajanları. Kapak da üret.

Skill ajana şu akışı öğretir: brief'i topla → projeyi kur → plan üret → **planı yönet** (sahne tipleri,
vurgular, tonlar, maskot pozları, efektler) → kareleri PNG olarak kontrol et → render et → sonucu raporla.
Plan şeması: `skills/burigma-motion/references/plan-schema.md`. Düzenlediğiniz planı korumak için
`plan.json` içine `"locked": true` ekleyin.

## 5. Plan nasıl çalışır?

- Her cümle seslendirmedeki duraklamalara oturtulur; kelimeler söylendikleri anda ekrana gelir.
- İçeriğe göre sahne tipi seçilir: sayı → `stat`, "yerine / değil / ama" → `compare`, virgüllü sıralama → `list`,
  soru → `question`, selamlama → `mascot`, ilk cümle → `hook`, son cümle → `outro`.
- Ekranda yalnızca söylenen sayılar gösterilir; veri uydurulmaz. Karşılaştırılabilir sayılar için
  `data.chart: true` ile çubuk grafik açılabilir.
- Aynı şablon zinciri tekrar etmesin diye `~/.burigma_motion/history.json` son 20 videoyu tutar; yeni plan
  bunlardan uzaklaşır. `--seed N` ile tamamen farklı bir plan alınır.

## 6. Ses

- Müzik konuşma sırasında ~18 dB kısılır (ducking), konuşmasız anlarda yükselir, sonda yumuşakça biter.
- Efektler dakikada en fazla ~22 adet, seviyeleri ≤ 0.35; aynı efekt art arda kullanılmaz; ritme yakınsa vuruşa oturur.
- Final miks iki geçişli loudnorm ile −14 LUFS, true peak ≈ −1.5 dBTP. Ölçüm: `build/mix.json`.

## 7. Marka ve maskot

`brand.json` → `colors` (dark, light, accent, accent2, ink), `fonts` (rol başına .ttf/.otf yolu), `logo`,
`handle`, `mascot`. Varsayılan maskot **Bit** özgün, koddan çizilen bir robottur: göz kırpar, seslendirmeye göre
ağız hareketi yapar, el sallar, işaret eder, düşünür. Renkleri, gövde şekli (`capsule`, `box`, `round`) ve anteni
değiştirilebilir; kendi şeffaf PNG maskotunuzu `mascot.image` ile verebilirsiniz.
**Özel markaları ve maskotları depoya koymayın**: git tarafından yok sayılan `brands/` klasörünü veya proje
klasörünü kullanın.

## 8. Sorun giderme

| Belirti | Çözüm |
|---|---|
| `FFmpeg was not found` | FFmpeg'i kurun veya `BURIGMA_FFMPEG` ortam değişkenine tam yolunu yazın |
| Sahnelerde metin yok | `script.txt` ekleyin veya `pip install faster-whisper` |
| Zamanlama kayık | `script.txt` cümlelerinin seslendirmeyle birebir aynı olduğundan emin olun; `burigma-motion voice <dir>` |
| Türkçe karakter hatalı | `brand.json` → `fonts` alanına Türkçe destekli bir font verin; `language: "tr"` |
| Render yavaş | `render --preview` (yarı boyut, 15 fps) veya `--from/--to` ile yalnızca bir bölüm |

## 9. V2: Film modu (seslendirme gerekmez)

Hazır sahne şablonlarını art arda dizmek yerine, konuya özel animasyonu doğrudan kodla tasarlarsınız. Ajan bir
`film.py` yazar; motor vektör şekilleri, morph geçişlerini, maskeleri (track matte), katmanları, variable font ile
harf bazlı kinetik tipografiyi, hareket bulanıklığını, greni ve özgün müziği üretir.

```sh
burigma-motion fonts --install inter                        # isteğe bağlı: Inter (OFL) fontu, resmî sürümden indirilir
burigma-motion film examples/promo/film.py --frames 1,6,16  # seçili anların kontak sayfası (PNG)
burigma-motion film examples/promo/film.py --preview        # yarı boyut, 30 fps
burigma-motion film examples/promo/film.py                  # final: 1920×1080, 60 fps MP4 → examples/promo/out/
burigma-motion brandmark --out isaret.png                   # marka sembolünü PNG olarak dışa aktar
```

- Örnek tanıtım filmi: `examples/promo/film.py` (22 sn, seslendirmesiz, müzik ve dengeli SFX).
- API: `docs/FILM_API.md` · Hareket dili ve ilkeler: `docs/MOTION_LANGUAGE.md`.
- Ses efektleri `score.sfx(t, "whoosh", pan=…)` ile yerleştirilir ve o andaki müzik seviyesine göre otomatik
  dengelenir; müziği bastırmaz, kaybolmaz.
- V1 açıklama hattında da seslendirme artık isteğe bağlı: yalnızca `script.txt` verirseniz okuma hızına göre
  zamanlanır (`project.json` → `reading_speed`, saniyede kelime).

### Yeni teknikler (V2.1)

- **Ağırlıklı tipografi:** `drop` (yer çekimi + sekme), `squash` (esneme/basılma), `impulse` (çarpışma tepkisi);
  harf efektlerinde `sx`, `sy`, `pivot="baseline"`.
- **Metamorfoz:** `cv.metamorph(a, b, k, …)` iki çizimi (harf → harf, logo → ikon) mesafe alanı üzerinden akıtır.
- **Organik:** `cv.goo` (metaball), `blob`, `splash` (boya sıçraması), `Particles`, `flow_points`, `Texture` (kâğıt/doku).
- **Kamera ve 3D:** `Persp` ile her düz katman (arayüz, kart, yazı) perspektifte hareket eder; `extrude` + `draw_mesh` ile 3D katı cisimler.
- Tarifler: `skills/burigma-motion/references/techniques.md` · Dikey örnek: `examples/showcase/film.py`.
- V1 hattında altyazı isteğe bağlı: `project.json` → `visual.captions: true` (kelime senkronlu).
