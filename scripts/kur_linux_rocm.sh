#!/usr/bin/env bash
# Rakkase kur_linux_rocm.sh - Linux (AMD ROCm) kurulumu / Linux (AMD ROCm) install.
# TR: ACE-Step 1.5'i denenen commit'te kurar, ROCm PyTorch tekerlegini kurar, modelleri indirip sha256 ile dogrular,
#     ayarlar.json'u yazar. kur.cmd (Windows/kur.ps1) ile ayni isi Linux'ta yapar; NVIDIA/CUDA yolu degismez.
# EN: installs ACE-Step 1.5 at the tested commit, the ROCm PyTorch wheel, downloads and verifies the model files and
#     writes ayarlar.json. Same job as kur.cmd on Windows; the NVIDIA/CUDA path is untouched.
# Kullanim / usage:
#   bash scripts/kur_linux_rocm.sh --ace-kok <ACE_KOK>
#   bash scripts/kur_linux_rocm.sh --ace-kok <ACE_KOK> --kuru            # only report: no writes, no network
#   bash scripts/kur_linux_rocm.sh --ace-kok <ACE_KOK> --kaynak <eski>/checkpoints
#   bash scripts/kur_linux_rocm.sh --ace-kok <ACE_KOK> --ayna hf-mirror  # huggingface.co blocked on this machine
# Cikis / exit: 0 HAZIR, 1 hata, 2 girdi/arac eksik (git, python3.12, uv?), 3 donanim/disk yetmiyor, 4 DURDU
set -euo pipefail

ACE_COMMIT="ca1e85f"                 # KURULUM.md ile ayni sabit commit / same pinned commit as KURULUM.md
ACE_URL="https://github.com/ACE-Step/ACE-Step-1.5"
TORCH_INDEX="https://download.pytorch.org/whl/rocm7.0"   # torch 2.10.0+rocm7.0: ACE-Step linux pinli surumun aynisi
ACE_KOK=""; VENV=""; KAYNAK=""; AYNA=""; KURU=0
while [ $# -gt 0 ]; do
  case "$1" in
    --ace-kok) ACE_KOK="${2:-}"; shift 2 ;;
    --venv) VENV="${2:-}"; shift 2 ;;
    --kaynak) KAYNAK="${2:-}"; shift 2 ;;
    --ayna) AYNA="${2:-}"; shift 2 ;;
    --kuru) KURU=1; shift ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "bilinmeyen arguman / unknown argument: $1"; exit 2 ;;
  esac
done
KOK="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
say() { printf '%s\n' "$*"; }
hata() { say "HATA: [$1] $2"; exit "${3:-1}"; }
[ -n "$ACE_KOK" ] || hata RK-E-GIRDI "--ace-kok verilmedi (ornek: --ace-kok /workspace/rk/ace) / --ace-kok is required" 2
ACE_KOK="$(mkdir -p "$(dirname "$ACE_KOK")" 2>/dev/null; cd "$(dirname "$ACE_KOK")" && pwd)/$(basename "$ACE_KOK")"
VENV="${VENV:-$ACE_KOK/.venv}"

say "== Rakkase Linux/ROCm kurulumu / install"
say "  depo / repo: $KOK"
say "  ACE-Step: $ACE_KOK (commit $ACE_COMMIT)"
say "  venv: $VENV"

# --- 1) Ortam / environment
[ "$(uname -s)" = "Linux" ] || hata RK-E-OS "bu betik Linux icindir; Windows'ta kur.cmd kullanin / this script is for Linux; use kur.cmd on Windows" 3
command -v git >/dev/null || hata RK-E-ARAC "git yok: sudo apt install git / git is missing" 2
PY=""
for aday in python3.12 python3.11 python3; do
  if command -v "$aday" >/dev/null; then
    v="$("$aday" -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null || echo "")"
    case "$v" in 3.11|3.12) PY="$aday"; break ;; esac
  fi
done
[ -n "$PY" ] || hata RK-E-ARAC "Python 3.11 ya da 3.12 gerekir (ACE-Step siniri >=3.11,<3.13) / Python 3.11 or 3.12 is required" 2
say "  python: $PY ($("$PY" -V 2>&1))"

# ROCm var mi? / is ROCm present? (torch tekerlegi kendi kutuphanelerini tasir, ancak surucu gerekir)
if [ -e /opt/rocm/.info/version ]; then
  say "  ROCm: $(cat /opt/rocm/.info/version)"
elif command -v rocminfo >/dev/null; then
  say "  ROCm: rocminfo bulundu / rocminfo found"
else
  say "UYARI: [RK-W-ROCM] /opt/rocm ve rocminfo yok; torch ROCm tekerlegi yine kurulur ama surucu olmadan GPU gorunmez"
fi

# --- 2) ACE-Step kaynagi / source
if [ -d "$ACE_KOK/.git" ]; then
  say "  ACE-Step zaten var, commit denetleniyor / already present, checking commit"
  ( cd "$ACE_KOK" && git fetch -q --all 2>/dev/null || true; git checkout -q "$ACE_COMMIT" )
else
  [ "$KURU" -eq 1 ] || { say "  klonlaniyor / cloning"; git clone -q "$ACE_URL" "$ACE_KOK"; ( cd "$ACE_KOK" && git checkout -q "$ACE_COMMIT" ); }
  say "  klonlanacak / would clone: $ACE_URL -> $ACE_KOK"
fi
[ "$KURU" -eq 1 ] || ( cd "$ACE_KOK" && git log --oneline -1 )

# --- 3) venv + PyTorch ROCm + bagimliliklar / deps
if [ "$KURU" -eq 0 ]; then
  [ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV"
  export TMPDIR="${TMPDIR:-$(dirname "$VENV")/piptmp}"   # /tmp kucuk tmpfs ise 4,8 GB tekerlek acilmaz / small tmpfs breaks unpack
  mkdir -p "$TMPDIR"
  say "  PyTorch (ROCm) kuruluyor / installing: $TORCH_INDEX"
  "$VENV/bin/pip" -q install --upgrade pip wheel >/dev/null
  "$VENV/bin/pip" install --no-cache-dir torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url "$TORCH_INDEX" \
    || hata RK-E-PIP "PyTorch ROCm kurulamadi (TMPDIR=$TMPDIR disk bos mu?) / PyTorch ROCm install failed" 1
  # Surum catismasi (olculdu 2026-11-30): diffusers 0.43 huggingface_hub>=1.0 ister, ACE-Step transformers<4.58 ise <1.0.
  # Cozum: diffusers 0.39 + huggingface_hub 0.36.2 (ikisi de ACE-Step alt siniriyla uyumlu, olculdu).
  "$VENV/bin/pip" install --no-cache-dir "diffusers>=0.37,<0.40" "huggingface_hub>=0.34,<1.0" \
    || hata RK-E-PIP "diffusers/huggingface_hub sabitlemesi yapilamadi / could not pin them" 1
  say "  ACE-Step bagimliliklari / requirements-rocm-linux.txt"
  "$VENV/bin/pip" install --no-cache-dir -r "$ACE_KOK/requirements-rocm-linux.txt" \
    || hata RK-E-PIP "ACE-Step bagimliliklari kurulamadi / ACE-Step requirements failed" 1
  # LM kapali oldugu icin nano-vllm kurulmaz (kalite cizgisi: DiT-only). Gerekirse:
  #   pip install -e "$ACE_KOK/acestep/third_parts/nano-vllm"
fi

# --- 4) Modeller / models (sha256 ile dogrulanir / verified by sha256)
INDIR=("$PY" "$KOK/scripts/modelleri_indir.py" --hedef "$ACE_KOK/checkpoints")
[ -n "$KAYNAK" ] && INDIR+=(--kaynak "$KAYNAK")
[ -n "$AYNA" ] && INDIR+=(--ayna "$AYNA")
[ "$KURU" -eq 1 ] && INDIR+=(--kuru)
say "  modeller / models: ${INDIR[*]}"
"${INDIR[@]}" || hata RK-E-MODEL "model indirme/dogrulama basarisiz / model download or sha256 failed" 1

# --- 5) ayarlar.json (git disi / git-ignored)
AYAR="$KOK/ayarlar.json"
if [ "$KURU" -eq 0 ]; then
  "$VENV/bin/python" - "$AYAR" "$ACE_KOK" "$VENV" <<'PYEOF'
import json, os, sys
yol, ace, venv = sys.argv[1], sys.argv[2], sys.argv[3]
ayar = {}
if os.path.exists(yol):
    with open(yol, encoding="utf-8") as f:
        ayar = json.load(f)
ayar["ace_kok"] = ace
ayar["venv"] = venv
ayar.setdefault("kilit", False)
# 24 GB ve uzeri kartta katman katman tasima gereksiz: tek parca fp32 (olculdu: docs/AMD_ROCM.md)
try:
    import torch
    gb = round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1) if torch.cuda.is_available() else 0
    if gb >= 24:
        ayar["gpu_profil"] = "buyuk"
        print("  gpu_profil=buyuk (VRAM %.1f GB)" % gb)
    elif gb:
        print("  gpu_profil yazilmadi (VRAM %.1f GB < 24 GB): 4 GB yolu / default path" % gb)
    else:
        print("UYARI: [RK-W-ROCM] torch GPU gormedi; surucu izinlerini denetleyin / torch sees no GPU")
except Exception as _e:
    print("UYARI: [RK-W-ROCM] VRAM okunamadi: %r" % (_e,))
with open(yol, "w", encoding="utf-8") as f:
    json.dump(ayar, f, ensure_ascii=False, indent=2)
print("  ayarlar.json yazildi / written:", yol)
PYEOF
fi
say "HAZIR (Linux/ROCm). Ilk komut / first command: python rakkase.py test"
say "  ONEMLI: MIOPEN_FIND_MODE=FAST ve kalici MIOpen onbellegi kullanin; yoksa ilk VAE cozumu dakikalarca surer"
say "  (olculdu: FAST olmadan 6 dk sonunda hala cozuyordu; FAST ile 2,2 sn). Ornek:"
say "    MIOPEN_FIND_MODE=FAST MIOPEN_USER_DB_PATH=/$HOME/.cache/miopen python rakkase.py uret --plan <plan>.json"
exit 0
