# Windows 11 + RTX 2050 4 GB (Monster laptop)

Turkish first, English below. Evidence labels as elsewhere in `docs/`: **[user-reported]** ran it, **[read]** read it, **[computed]** derived, **[guess]** not checked.

---

## Türkçe

Bu belge `kur.cmd` yolunun **Windows 11 + RTX 2050 4 GB** üzerinde uçtan uca ölçülmüş sonucudur. Test edilen tek yol buydu; `gpu_profil` verilmedi (varsayılan `null`, 4 GB yolu), `kilit: false`.

### 1. Makine

| Ne | Değer |
|---|---|
| İşletim sistemi | Windows 10.0 build 26300 (Windows 11) |
| CPU / RAM | i7-12700H, 31,7 GB (tek kanal SODIMM) |
| Kart | NVIDIA GeForce RTX 2050, **4 096 MiB**, sürücü 566.03, compute capability 8.6 |
| Disk | C: 166,4 GiB boş; kurulum sonrası ~13 GiB tükendi |
| Araçlar | git 2.53.0, Python 3.12.5, **uv 0.13.10** |

`uv` makinede yoktu; `python -m pip install --user uv` ile kuruldu (`%APPDATA%\Python\Python312\Scripts\uv.exe`) ve `RK_UV` değişkeniyle `kur.cmd`'ye verildi. **[user-reported]**

### 2. Kurulum

```
set RK_NO_PAUSE=1
set RK_UV=%APPDATA%\Python\Python312\Scripts\uv.exe
<RAKKASE>\kur.cmd -AceKok <ACE_KOK>
```

| Ölçü | Değer |
|---|---|
| `kur.cmd -Kuru` ön rapor | hata yok, yalnız `RK-W-GPU-DENENMEDI` uyarısı |
| Toplam kurulum (klon → HAZIR) | **56 dk 32 sn** (14:00:53 → 14:57:25) |
| Model indirme | 22 dosya, 5,94 GiB, **sha256 22/22 doğrulandı**; ~1,5 MB/s |
| Çıktı | `HAZIR / READY`, plan denetimi 0 hata 0 uyarı |
| Kurulum çıkış kodu | **0** |

Model indirmesi beklenen ~14 dakika yerine ~40 dakika sürdü: bu hatta HuggingFace indirme hızı ~1,5 MB/s. Kurulum betiği kesilip yeniden çalıştırılabilir olduğu için bu bir sorun değil. **[user-reported]**

### 3. Üretim

Aynı plan, iki tohum; sözler 104 sn'lik Türkçe çocuk şarkısı (`soz_zamani: true`).

| Ölçü | Tohum 2026 | Tohum 2027 |
|---|---|---|
| Üretim (parça) | **28,0 sn** | **26,6 sn** |
| DiT | 9 adım, 1 430,1 ms/adım, toplam 12,87 sn | 9 adım, 1 403,9 ms/adım, toplam 12,63 sn |
| Text encoder | 1,05 sn | 1,10 sn |
| VAE çözme | 6,72 sn (tiled, chunk 128) | 6,53 sn |
| Katman taşıma toplamı | 2,27 sn | 2,09 sn |
| VRAM tepesi / ayrılan | **4 823 / 5 104 MB** | 4 823 / 5 104 MB |
| RSS tepesi | 8 288 MB | 8 387 MB |
| Süreç toplamı | 82,5 sn | 68,9 sn |
| Söz zamanı | `success: true`, 10,39 sn | `success: true`, 5,92 sn |
| Çıktı | 104,000 sn, 48 kHz wav | 104,000 sn, 48 kHz wav |
| Sağlık (mp3 üzerinden) | ortalama −17,5 dB, tepe −1,3 dB | ortalama −18,0 dB, tepe −1,4 dB |

Not (bakımcı): "9 adım" katkıcının sözlü üretim sayımıdır; `rakkase.py test` sözsüz planda 8 adım verir, kalite sabiti 8'dir. Fark muhtemelen söz zamanı için ek bir DiT geçişidir [tahmin, ölçülmedi].

**4 GB kart yetmiyor ama çalışıyor:** VRAM tepesi 4 823 MB, kartın 4 096 MB'ının üstünde. Katman katman taşıma (`tasimalar` alanında 7 giriş) devreye girdi ve 104 sn'lik parça eksiksiz bitti. 120 sn'lik parça bu kartta sınırda; daha uzunu paylaşımlı belleğe taşar. **[user-reported]**

### 4. `rakkase.py test` (15 sn referans, tohum 42, iki koşu)

| Ölçü | Değer |
|---|---|
| Çıkış kodu | **0** |
| 15 sn üretim | 10,8 sn; DiT 8 adım 277,4 ms/adım; VAE 1,08 sn |
| VRAM tepesi / RSS tepesi | 2 351 MB / 8 212 MB |
| Aynı kartta iki koşu | SNR **97,2 dB**, korelasyon **1,000000** (eşik 40 dB / 0,999) |
| Kart-bağımsız sağlık | SAGLAM: 15,00 sn, RMS −22,8 dB, tepe 0,891, sessiz pencere %0 |
| Referans kıyası | **uyarı** `RK-W-REFERANS-DISI`: RTX 2050 referans kartı değil, bayt uyumu kanıtlanmadı |

Not: AMD belgesindeki `--tek-kosu` çağrısı çıkış 7 veriyordu; burada **iki koşu** yapıldığı için tutarlılık kapısı geçti ve çıkış **0** oldu. Uyarı yine basılıyor, yani "kurulum bozuk" değil, "bu kart referans kartı değil" demek. **[user-reported]**

### 5. Windows'ta çıkan tuzaklar

1. **`uv` yok.** `kur.cmd` çıkış 2 verir. Çözüm: `python -m pip install --user uv` + `RK_UV` ile tam yol (kullanıcı PATH'ine dokunmadan). **[user-reported]**
2. **HuggingFace indirmesi yavaş (~1,5 MB/s)** → kurulum 56 dk. Betik yeniden çalıştırılabilir; kesilirse kaldığı yerden sürüyor. **[user-reported]**
3. **`ffmpeg` PATH'te yoksa** mp3 ve panel adımları atlanıyor (`RK-W-FFMPEG`), wav'lar `uretimler/` altında kalıyor. `ffmpeg` kurulduktan sonra `python rakkase.py mp3 <klasor>` ile tamamlanıyor. **[user-reported]**
4. **4 GB VRAM sınırı.** 104 sn parçada tepe 4 823 MB; taşıma mekanizması olmasa koşu düşerdi. Bu kartta 120 sn üstü ölçülmedi. **[user-reported]**
5. **Kurulum çıktısı UTF-8.** `kur.log` dosyasını okuyacak araçlar UTF-8 açmalı; aksi halde Türkçe satırlar bozuk görünür. **[user-reported]**

### 6. Sınırlar

- Ölçülen tek Windows kartı bu: RTX 2050 4 GB. GTX 1050 Ti (referans kart) bu makinede yok.
- 300 sn üstü parça, LM açık yol ve `gpu_profil: "buyuk"` bu makinede denenmedi.
- Aynı tohum + aynı plan iki ayrı koşuda birebir aynı sesi verdi (SNR 97,2 dB, korelasyon 1,000000); farklı tohum farklı yorum üretiyor.

---

## English

End-to-end result of the `kur.cmd` path on **Windows 11 + RTX 2050 4 GB**. Only this path was tested; `gpu_profil` was not set (default `null`, the 4 GB path), `kilit: false`.

**Machine:** Windows 10.0 build 26300, i7-12700H, 31.7 GB RAM, RTX 2050 4 096 MiB (driver 566.03, compute 8.6), git 2.53.0, Python 3.12.5, uv 0.13.10 installed with `pip install --user` and passed through `RK_UV`.

**Install:** `kur.cmd -AceKok <ACE_KOK>` reached `HAZIR / READY`, exit 0, in **56 min 32 s**. Models: 22 files, 5.94 GiB, **22/22 sha256 verified**; download speed ~1.5 MB/s (the expected ~14 minutes became ~40).

**Generation** (104 s Turkish song, two seeds):

| Measure | Seed 2026 | Seed 2027 |
|---|---|---|
| Generation | **28.0 s** | **26.6 s** |
| DiT | 9 steps, 1 430.1 ms/step | 9 steps, 1 403.9 ms/step |
| VAE decode | 6.72 s | 6.53 s |
| Transfer total | 2.27 s | 2.09 s |
| VRAM peak / reserved | **4 823 / 5 104 MB** | 4 823 / 5 104 MB |
| RSS peak | 8 288 MB | 8 387 MB |
| Process total | 82.5 s | 68.9 s |
| Output / health | 104.000 s, mean −17.5 dB, peak −1.3 dB | 104.000 s, mean −18.0 dB, peak −1.4 dB |

Note (maintainers): "9 steps" is the contributor's count for a vocal generation; `rakkase.py test` on an instrumental plan gives 8 steps, and the quality constant is 8. The difference is probably an extra DiT pass for word timing [guess, not measured].

The card does not fit the model: VRAM peak 4 823 MB on a 4 096 MB card, the layer-by-layer transfer path engaged (7 entries in `tasimalar`) and the 104 s piece still finished. Longer pieces are untested above 120 s.

**`rakkase.py test`** (15 s reference, seed 42, two runs): exit **0**, 10.8 s generation, 277.4 ms/step, VRAM 2 351 MB, two-run consistency SNR **97.2 dB** / correlation **1,000000**, card-independent health SAGLAM; reference comparison raises the expected `RK-W-REFERANS-DISI` warning because RTX 2050 is not the reference card.

**Windows pitfalls:** `uv` was missing (exit 2 → `pip install --user uv` + `RK_UV`); the HuggingFace download was slow (~1.5 MB/s), stretching the install to 56 min (re-runnable, resumes); without `ffmpeg` on PATH the mp3 and panel steps are skipped with `RK-W-FFMPEG` and the wav stays under `uretimler/`; read `kur.log` as UTF-8.

**Limits:** only this Windows card was measured; GTX 1050 Ti was not available. Pieces over 300 s, the LM-enabled path and `gpu_profil: "buyuk"` were not run on this machine.
