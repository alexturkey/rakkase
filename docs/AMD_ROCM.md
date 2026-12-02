# AMD ROCm (Linux) / AMD ROCm on Linux

Turkish first, English below. Evidence labels as in the rest of `docs/`: **[user-reported]** ran it, **[read]** read it, **[computed]** derived, **[guess]** not checked.

---

## Türkçe

Rakkase'nin 4 GB NVIDIA ayarı Windows için yazıldı (`KURULUM.md`). Bu belge aynı hattı **Linux + AMD ROCm** üzerinde çalıştırmanın ölçülmüş yolunu verir: kurulum betiği, bağımlılık tuzakları, büyük VRAM profili ve sayılar.

Bu yolda **kalite ayarları değişmez**: turbo 8 adım, yalnız decoder'da int8 (torchao Int8WeightOnly), fp32 hesap, LM kapalı. Değişen tek şey, 24 GB ve üzeri kartta **taşıma düzeni**: kart sığdığı için katman katman GPU'ya alıp geri koyma yapılmaz, model bir kez GPU'da kalır (`gpu_profil: "buyuk"`). Aynı tarif, daha kısa yol.

### 1. Gereken

| Ne | Ölçülen değer |
|---|---|
| İşletim sistemi | Linux x86_64 |
| Sürücü | ROCm 7.2 (torch tekerleği ROCm 7.0 için derlenmiş, 7.2 sürücüde çalıştı) **[user-reported]** |
| Python | 3.12 (3.11 de ACE-Step sınırı içinde) |
| Kart | Radeon PRO W7900D 48 GB, `gfx1100`; `HSA_OVERRIDE_GFX_VERSION` **gerekmedi** **[user-reported]** |
| Disk | model 5,94 GiB + venv (torch tekerleği 4,83 GB indirme) + ACE-Step kaynağı; 25 GiB üstü rahat **[user-reported]** |
| RAM | 6 GB civarı yetti (RSS tepesi 5,3 GB) **[user-reported]** |

### 2. Kurulum

Tek komut (depo kökünden):

```
bash scripts/kur_linux_rocm.sh --ace-kok /workspace/rk/ace
```

Betik sırayla: ACE-Step'i `ca1e85f` commit'inde klonlar, venv kurar, **ROCm PyTorch** tekerleğini kurar (`torch 2.10.0+rocm7.0`; ACE-Step'in Linux için pinlediği sürümün aynısı), `requirements-rocm-linux.txt` bağımlılıklarını kurar, çakışan iki paketi sabitler, modelleri indirip **sha256 ile doğrular** ve `ayarlar.json`'u yazar. 24 GB ve üzeri kartta `gpu_profil: "buyuk"` değerini kendisi yazar. Kesilirse yeniden çalıştırın: kaldığı yerden sürer. `kur_linux_rocm.sh --kuru` kurulum adımlarını atlar, ama ACE-Step klasörü zaten varsa içinde `git fetch` ve `git checkout` yine çalışır ve klasör oluşturulabilir; `modelleri_indir.py --kuru` ise hiçbir şey yazmaz, ağ kullanmaz [ölçtüm: bakımcı, 2026-12-02]. Bağımlılık notu: `torch==2.10.0` sürüme sabit, `diffusers` ve `huggingface_hub` sürüm aralıklı, hash yok; aynı komut ileride farklı paket kurabilir (model indiricisinin sha256 kapısıyla karıştırmayın).

`huggingface.co` erişilemiyorsa (bazı bulut notebook'larında kapalı):

```
bash scripts/kur_linux_rocm.sh --ace-kok /workspace/rk/ace --ayna hf-mirror
```

Yansı **isteğe bağlıdır ve güvenliği bozmaz**: `scripts/modelleri_indir.py` her dosyayı yine `scripts/modeller.json`'daki sha256 ile doğrular, tutmayan dosya yerine konmaz. Yansıyı açıkça istemezseniz `hf-mirror.com` izinli konak sayılmaz; yönlendirme izinsiz bir konağa giderse indirme reddedilir.

### 3. Ölçülen tuzaklar (hepsi bu makinede çıktı)

1. **`/tmp` küçük tmpfs ise pip patlar.** 4,8 GB'lık torch tekerleği açılırken `No space left on device` verdi (`/tmp` 4 GB tmpfs). Çözüm: `TMPDIR` büyük diske (betik kendisi ayarlar). **[user-reported]**
2. **MIOpen çekirdek araması.** `MIOPEN_FIND_MODE=FAST` olmadan ilk VAE çözümü 6 dakika sonunda hâlâ sürüyordu (GPU %100, ilerleme yok); `FAST` + kalıcı MIOpen önbelleği ile aynı çözüm **2,24 sn**. Üretimde bu iki değişkeni verin. **[user-reported]**
3. **diffusers / huggingface_hub çatışması.** `diffusers 0.43` `huggingface_hub>=1.0` ister, ACE-Step'in `transformers<4.58` sınırı ise `<1.0` ister; pip çözücüsü sürümler arasında geri dönüp duruyor (ölçümde üç kez indirme tekrarlandı). Ölçülen çalışan çift: **diffusers 0.39 + huggingface_hub 0.36.2**. Betik bunu sabitler. **[user-reported]**
4. **Eski motor yolu torch 2.10'da hata verir.** 4 GB ayarının katman katman taşıması (`t_.data = <başka cihaz>`) torch 2.10'da `Attempted to set the storage of a tensor on device "cuda:0" to a storage on different device "cpu"` hatası üretir. Bu yüzden `gpu_profil: "buyuk"` eklendi; varsayılan (`null`) yol **değişmedi**, 1050 Ti davranışı aynı kalır. **[user-reported]**
5. **Windows'a özgü bayraklar.** `araclar/kiyas_muzik.py` ve `araclar/olc_lufs.py` `creationflags` değerine koşulsuz Windows sabiti veriyordu; Linux'ta `ValueError: creationflags is only supported on Windows platforms`. Düzeltildi (`os.name == "nt"` koşulu; Windows davranışı aynı). **[user-reported]**

### 4. Üretim ve ölçüm

```
export MIOPEN_FIND_MODE=FAST
export MIOPEN_USER_DB_PATH=$HOME/.cache/miopen
python rakkase.py denetle --plan <plan>.json
python rakkase.py uret    --plan <plan>.json
```

80 sn, Türkçe sözlü, tohum 2026 (plan bu depo için yazıldı):

| Ölçü | Değer |
|---|---|
| Yükleme (DiT akışlı + int8, VAE, text encoder) | **38,1 sn** (DiT 31,0 sn) |
| Üretim, 80 sn parça | **8,5 sn** (ses süresinin 0,11 katı) |
| DiT adımı (8 adım) | 437,7 ms |
| VAE çözme | 2,24 sn |
| Söz zamanı (kelime zamanları) | 1,64 sn, `success: true` |
| VRAM tepesi / ayrılan | **13 068 / 16 622 MB** |
| RAM (RSS) tepesi | 5 282 MB |
| Süreç toplamı (yükleme + üretim + mp3 + panel + arşiv) | 48,2 sn |
| Sağlık | 80,00 sn, RMS −18,1 dB, tepe 0,891, sessiz pencere %0, LUFS −15,7 → **SAGLAM** |
| Aynı plan + aynı tohum, iki ayrı koşu | SNR **98,3 dB**, korelasyon **1,000000**, LUFS eşit |

15 sn'lik referans planı (`python rakkase.py test --tek-kosu`): üretim 4,0 sn, DiT adımı 119,7 ms, VAE 0,29 sn, VRAM tepesi 11 694 MB, kart-bağımsız sağlık **SAGLAM** (15,00 sn, RMS −26,0 dB, sessiz %0). Referansla kıyas beklendiği gibi tutmadı (SNR −1,1 dB, korelasyon 0,089: kart farklı, sayısal yol farklı) ve komut **çıkış 7** (`RK-W-REFERANS-DISI`) verdi: `AGENTS.md` 6. adımdaki tanımlı durum, kurulum bozuk demek değil.

### 5. Sınırlar

- **LM kapalı.** 48 GB'da LM sığar ama kalite çizgisi (DiT-only) her kartta aynı; bu yol LM'i açmaz. Açmak ayrı bir karar ve ayrı ölçüm ister.
- **`rakkase.py test` çıkış 7** bu kartta normaldir; "kurulum kanıtlandı" demek için 1050 Ti gerekir.
- 300 sn üstü parçalar bu kartta ölçülmedi.
- Sürücü ile tekerlek sürümü uyuşmazsa hata çıkabilir; burada 7.2 sürücü + 7.0 tekerlek çalıştı.

### 6. Denenmeyen

- `kur_linux_rocm.sh` uçtan uca tek koşuda koşulmadı: adımları aynı sırayla elle koştum, betiğin kendisi `--kuru` ve sözdizimi denetiminden geçti. **[read]**
- Model indirmesi `huggingface.co` üzerinden denenmedi (bu makinede kapalı); `hf-mirror` yolu 22/22 dosyada sha256 doğrulamasıyla geçti. **[user-reported]**
- NVIDIA kartta bu değişikliklerin hiçbiri çalışmaz: `gpu_profil` varsayılanı eski yol.

---

## English

Rakkase's 4 GB NVIDIA tuning was written for Windows (`KURULUM.md`). This page is the measured way to run the same pipeline on **Linux + AMD ROCm**: installer, dependency traps, a big-VRAM profile and the numbers.

Quality settings do not change on this path: turbo 8 steps, int8 only in the decoder (torchao Int8WeightOnly), fp32 compute, LM off. What changes is the **transfer layout** on cards with 24 GB or more: the model is not pulled to the GPU layer by layer and pushed back, it stays on the card (`gpu_profil: "buyuk"`). Same recipe, shorter path.

**Requirements** [user-reported]: Linux x86_64, ROCm 7.2 driver (the wheel is built for ROCm 7.0), Python 3.12, a `gfx1100` card (no `HSA_OVERRIDE_GFX_VERSION` needed), about 25 GiB disk, ~6 GB RAM (RSS peak 5.3 GB).

**Install:** `bash scripts/kur_linux_rocm.sh --ace-kok <ACE_KOK>`; add `--ayna hf-mirror` when `huggingface.co` is blocked — files are still verified against the sha256 table, so the mirror cannot inject content, and without the flag that host is not allowed at all. The script clones ACE-Step at the pinned commit, builds the venv, installs the ROCm PyTorch wheel (the same torch version ACE-Step pins for Linux), installs `requirements-rocm-linux.txt`, pins the two packages that otherwise fight each other, downloads and verifies the models, and writes `ayarlar.json` (with `gpu_profil: "buyuk"` on cards with 24 GB or more). Re-run it after an interruption: it continues.

**Measured traps:** pip needs `TMPDIR` on a big disk (a 4 GB tmpfs cannot unpack the 4.8 GB wheel); `MIOPEN_FIND_MODE=FAST` plus a persistent MIOpen cache turns the first VAE decode from still-running-after-6-minutes into 2.24 s; diffusers 0.43 needs huggingface_hub 1.x which transformers<4.58 forbids (measured working pair: diffusers 0.39 + huggingface_hub 0.36.2); the 4 GB transfer path raises a device-storage error on torch 2.10, hence the opt-in big profile; two tools passed a Windows-only `creationflags` and crashed on Linux (fixed, Windows unchanged).

**Measured output** (80 s Turkish vocal track, seed 2026): load 38.1 s, generation **8.5 s** (0.11x real time), DiT step 437.7 ms, VAE 2.24 s, lyric timestamps 1.64 s, VRAM peak 13 068 MB (reserved 16 622 MB), RSS peak 5 282 MB, whole process 48.2 s, health SAGLAM (80.00 s, RMS −18.1 dB, 0% silence, LUFS −15.7). Two runs of the same plan and seed: SNR 98.3 dB, correlation 1.000000.

`python rakkase.py test --tek-kosu` on this card: generation 4.0 s, VRAM peak 11 694 MB, card-independent health SAGLAM, the reference comparison fails as expected on a non-reference card, and the command **exits 7** (`RK-W-REFERANS-DISI`) — the state described in `AGENTS.md` step 6, not a broken install.

**Limits:** the language model stays off (the DiT-only quality line is the same on every card); exit 7 is normal here, "proven" still needs the 1050 Ti; nothing longer than 300 s was measured on this card.

**Not tested:** `kur_linux_rocm.sh` was not run end to end in one go — I ran its steps by hand in the same order, and the script passed `--kuru` and a syntax check [read]. The download was not exercised against `huggingface.co` (blocked on this machine); the `hf-mirror` path verified 22/22 files by sha256 [user-reported].

Maintainers' note: `kur_linux_rocm.sh --kuru` skips the install steps, but when the ACE-Step folder already exists `git fetch` and `git checkout` still run there and a folder can be created; `modelleri_indir.py --kuru` writes nothing and uses no network [measured: maintainers, 2026-12-02]. `torch==2.10.0` is pinned, `diffusers` and `huggingface_hub` are version ranges, nothing is hash-pinned: the same command can install different packages later (not the same as the sha256 gate of the model downloader).
