"""Rakkase modelleri_indir.py. TR: ACE-Step 1.5 model dosyalarini (scripts/modeller.json: revizyona sabit adres, boyut, sha256) indirir ve dogrular.
EN: downloads and verifies the ACE-Step 1.5 model files listed in scripts/modeller.json (pinned revision, size, sha256).

Neden / why: modelleri_indir.ps1 Windows PowerShell 5.1 ister; Linux (ROCm) ve PowerShell'siz makinelerde ayni isi ayni
guvenlik kurallariyla yapan bir yol gerekir. Bu betik yalniz standart kutuphane kullanir (pip gerekmez).

Kullanim / usage:
  python scripts/modelleri_indir.py --hedef <ACE_KOK>/checkpoints
  python scripts/modelleri_indir.py --hedef <ACE_KOK>/checkpoints --kuru
  python scripts/modelleri_indir.py --hedef <ACE_KOK>/checkpoints --kaynak <eski checkpoints>
  python scripts/modelleri_indir.py --hedef <ACE_KOK>/checkpoints --dosya vae/config.json
  python scripts/modelleri_indir.py --hedef <ACE_KOK>/checkpoints --ayna hf-mirror

Guvenlik / safety (modelleri_indir.ps1 ile ayni sozlesme):
  - yalniz https; modeller.json'daki izinli konaklar; her yonlendirme sicramasi ayri kontrol edilir (en cok 5 sicrama)
  - URL'de revizyon sabit olmali (main yasak); yol disina cikis yok; sunucu beklenenden fazla veri yollarsa kesilir
  - sha256 tutmayan dosya yerine KONMAZ (.sha256_uyusmadi adiyla birakilir, silinmez); .part + Range ile kaldigi yerden surer
  - --ayna bir yansiyi (ornek hf-mirror.com) acar: konak izinli sayilir AMA icerik yine dosya basina sha256 ile dogrulanir,
    bu yuzden yansidan gelen bozuk ya da degistirilmis dosya yerine konmaz.

Durdurma / stop: <kok>/DUR dosyasi -> DURDU (.part korunur).
Cikis kodlari / exit: 0 tamam, 1 hata (indirme, sha256, tablo), 3 disk yetmiyor, 4 DURDU.
Kodlar / codes: [RK-E-INDIR] [RK-E-DISK] [RK-W-INDIR-KAYNAK]; harita docs/hata_imzalari.json
Test kancasi / test hook: RK_URL_TABAN doluysa https://huggingface.co on eki bununla degisir ve o konak izinli sayilir
(ornek http://127.0.0.1:8099; sha256 yine dogrulanir).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TABAN = "https://huggingface.co"
AYNALAR = {
    "hf-mirror": "https://hf-mirror.com",
}
MB = 1024 * 1024
GIB = 1024 * 1024 * 1024


def say(m=""):
    print(m, flush=True)


def hata(kod, mesaj):
    say("HATA: [{}] {}".format(kod, mesaj))


def uyari(kod, mesaj):
    say("UYARI: [{}] {}".format(kod, mesaj))


def gib(n):
    return round(n / GIB, 2)


def sha256_dosya(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(MB), b""):
            h.update(parca)
    return h.hexdigest()


def konak_izinli(host, izinli, sonek, test_host=""):
    """Allowlist check for one hop; every redirect hop is checked with this. / Her yonlendirme sicramasi bununla denetlenir."""
    h = (host or "").lower()
    if not h:
        return False
    if test_host and h == test_host:
        return True
    if h in izinli:
        return True
    return any(h.endswith(s) for s in sonek)


AYGIT_ADI = re.compile(r"(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(\..*)?", re.IGNORECASE)


def yol_guvenli(hedef_tam, rel):
    """No absolute path, no .. , no drive letter, no Windows device name or trailing dot; must stay under the target folder. / Yol disina cikis yok."""
    if rel.startswith(("/", "\\")) or ":" in rel or os.path.isabs(rel):
        return False
    for parca in re.split(r"[\/]", rel):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", parca or "") or parca.endswith(".") or AYGIT_ADI.fullmatch(parca):
            return False
    tam = os.path.normpath(os.path.join(hedef_tam, rel))
    return tam.startswith(os.path.normpath(hedef_tam) + os.sep)


class Yonlendirme(urllib.request.HTTPRedirectHandler):
    """Redirects are followed by hand so every hop passes the allowlist. / Yonlendirme elde izlenir, her sicrama denetlenir."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def istek_ac(url, offset, zaman_asimi=60):
    """Open one request with an optional Range header. / Istege istege bagli Range basligi ekler."""
    rq = urllib.request.Request(url, headers={"User-Agent": "rakkase-kur"})
    if offset > 0:
        rq.add_header("Range", "bytes={}-".format(offset))
    acici = urllib.request.build_opener(Yonlendirme())
    return acici.open(rq, timeout=zaman_asimi)


def dur_kontrol(dur_dosya):
    if os.path.exists(dur_dosya):
        say("DURDU (DUR dosyasi): .part dosyalari korundu / stopped, .part files kept")
        sys.exit(4)


def dosya_indir(d, hedef_tam, izinli, sonek, url_taban, kaynak, zorla, dur_dosya, test_host=""):
    """One file: local copy, resume, size cap, sha256 gate. True on success. / Tek dosya: kopya, devam, boyut siniri, sha256 kapisi."""
    h = os.path.join(hedef_tam, *d["hedef"].split("/"))
    part = h + ".part"
    boyut = int(d["boyut"])
    os.makedirs(os.path.dirname(h), exist_ok=True)
    if os.path.exists(h):
        if os.path.getsize(h) == boyut and sha256_dosya(h) == d["sha256"]:
            say("  var, sha256 tutuyor, atlandi: {}".format(d["hedef"]))
            return True
        if not zorla:
            hata("RK-E-INDIR", "var olan dosya beklenenden farkli (boyut ya da sha256): {}. Tasiyin/silin ve yeniden "
                               "calistirin, ya da --zorla (eski dosya .eski olarak saklanir)".format(h))
            return False
        os.replace(h, h + ".eski")
    if kaynak:
        k = os.path.join(kaynak, *d["hedef"].split("/"))
        if os.path.exists(k) and os.path.getsize(k) == boyut:
            say("  kaynaktan sha256 bakiliyor: {}".format(d["hedef"]))
            if sha256_dosya(k) == d["sha256"]:
                shutil.copyfile(k, part)
                if sha256_dosya(part) == d["sha256"]:
                    os.replace(part, h)
                    say("  kopyalandi: {}".format(d["hedef"]))
                    return True
            uyari("RK-W-INDIR-KAYNAK", "kaynaktaki dosya sha256 tutmadi, indirilecek: {}".format(d["hedef"]))
    url = d["url"]
    if url_taban.rstrip("/") != TABAN:
        url = re.sub(r"^https://huggingface\.co", url_taban.rstrip("/"), url)
    for _deneme in (1, 2):
        offset = os.path.getsize(part) if os.path.exists(part) else 0
        if offset > boyut:
            os.replace(part, part + ".fazla")
            offset = 0
        if offset == boyut:
            break
        cur = url
        yanit = None
        for _sicrama in range(6):
            u = urllib.parse.urlsplit(cur)
            http_test = bool(test_host) and u.hostname == test_host and u.scheme == "http"
            if u.scheme != "https" and not http_test:
                hata("RK-E-INDIR", "https disi adres reddedildi: {}".format(u.hostname))
                return False
            if not konak_izinli(u.hostname, izinli, sonek, test_host):
                hata("RK-E-INDIR", "izinli olmayan adres/yonlendirme reddedildi: {}".format(u.hostname))
                return False
            try:
                yanit = istek_ac(cur, offset)
                break
            except urllib.error.HTTPError as e:
                if e.code in (301, 302, 303, 307, 308):
                    konum = e.headers.get("Location")
                    if not konum:
                        hata("RK-E-INDIR", "yonlendirme adresi yok")
                        return False
                    cur = urllib.parse.urljoin(cur, konum)
                    continue
                if e.code == 416:
                    if os.path.exists(part):
                        os.replace(part, part + ".416")
                    yanit = None
                    break
                hata("RK-E-INDIR", "sunucu {} dondurdu: {}".format(e.code, d["hedef"]))
                return False
            except (urllib.error.URLError, OSError) as e:
                hata("RK-E-INDIR", "ag hatasi: {} ({}). Baglantiyi kontrol edin, yeniden calistirin: kaldigi yerden surer"
                     .format(e, urllib.parse.urlsplit(cur).hostname))
                return False
        if yanit is None:
            continue
        if yanit.getcode() == 200 and offset > 0:
            offset = 0
        say("  indiriliyor: {} ({:.2f} GiB){}".format(d["hedef"], gib(boyut),
                                                    " kaldigi yerden: {:.2f} GiB".format(gib(offset)) if offset else ""))
        yazilan, son_yuzde, fazla = offset, -1, False
        t0 = time.time()
        try:
            with open(part, "ab" if offset else "wb") as f:
                while True:
                    tampon = yanit.read(MB)
                    if not tampon:
                        break
                    if yazilan + len(tampon) > boyut:
                        f.write(tampon[:max(0, boyut - yazilan + 1)])
                        yazilan = boyut + 1
                        fazla = True
                        break
                    f.write(tampon)
                    yazilan += len(tampon)
                    yuzde = int(100 * yazilan / boyut)
                    if boyut > 100 * MB and yuzde >= son_yuzde + 10:
                        son_yuzde = yuzde - (yuzde % 10)
                        hiz = yazilan / max(0.1, time.time() - t0) / MB
                        say("    %{} ({:.0f} MB/s)".format(son_yuzde, hiz))
        finally:
            yanit.close()
        if fazla:
            os.replace(part, part + ".fazla")
            hata("RK-E-INDIR", "sunucu beklenenden fazla veri gonderdi (beklenen {} bayt): {}. Kesildi, dosya silinmedi: "
                               "{}.fazla".format(boyut, d["hedef"], part))
            return False
        break
    if not os.path.exists(part):
        hata("RK-E-INDIR", "indirme tamamlanamadi: {}".format(d["hedef"]))
        return False
    dur_kontrol(dur_dosya)
    son = os.path.getsize(part)
    if son != boyut:
        hata("RK-E-INDIR", "boyut tutmadi ({} / {} bayt): {}. .part korundu; yeniden calistirin: kaldigi yerden surer"
             .format(son, boyut, d["hedef"]))
        return False
    s = sha256_dosya(part)
    if s != d["sha256"]:
        ad, i = h + ".sha256_uyusmadi", 1
        while os.path.exists(ad):
            i += 1
            ad = h + ".sha256_uyusmadi{}".format(i)
        os.replace(part, ad)
        hata("RK-E-INDIR", "sha256 tutmadi: {} (beklenen {}..., gelen {}...). Dosya silinmedi: {}. Silip yeniden calistirin"
             .format(d["hedef"], d["sha256"][:12], s[:12], ad))
        return False
    os.replace(part, h)
    say("  tamam, sha256 dogrulandi: {}".format(d["hedef"]))
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description="ACE-Step 1.5 model dosyalarini indirir ve sha256 ile dogrular / download and verify")
    ap.add_argument("--hedef", required=True, help="checkpoints klasoru / target checkpoints folder")
    ap.add_argument("--kaynak", default="", help="var olan checkpoints klasoru / existing folder: matching files are copied")
    ap.add_argument("--dosya", default="", help="yalniz yolunda bu alt dize gecen dosyalar / only files whose path contains this")
    ap.add_argument("--kuru", action="store_true", help="hicbir sey yazmaz, ag kullanmaz / dry run: no writes, no network")
    ap.add_argument("--zorla", action="store_true", help="var olan farkli dosyayi .eski olarak saklayip yeniden indirir / replace")
    ap.add_argument("--min-bos-gib", type=float, default=1.0, help="indirmeden once gereken en az bos disk (GiB)")
    ap.add_argument("--ayna", default="", choices=[""] + sorted(AYNALAR), help="yansiyi (ornek hf-mirror) resmi adres yerine kullan")
    ap.add_argument("--url-taban", default="", help="taban adresi degistir (varsayilan: https://huggingface.co)")
    a = ap.parse_args(argv)

    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dur_dosya = os.path.join(kok, "DUR")
    try:
        with open(os.path.join(kok, "scripts", "modeller.json"), encoding="utf-8") as f:
            kayit = json.load(f)
    except (OSError, ValueError) as e:
        hata("RK-E-INDIR", "modeller.json okunamadi ya da bozuk: {}".format(e))
        return 1
    if not kayit.get("dosyalar") or not kayit.get("revizyon"):
        hata("RK-E-INDIR", "modeller.json eksik: dosyalar ya da revizyon yok")
        return 1

    hedef_tam = os.path.abspath(os.path.expanduser(a.hedef))
    izinli = set(kayit.get("izinli_konaklar") or [])
    sonek = tuple(kayit.get("izinli_konak_son_ekleri") or [])
    url_taban = a.url_taban or (AYNALAR[a.ayna] if a.ayna else TABAN)
    test_taban = os.environ.get("RK_URL_TABAN", "").strip()
    test_host = ""
    if test_taban:
        url_taban = test_taban.rstrip("/")
        test_host = urllib.parse.urlsplit(test_taban).hostname or ""
    if url_taban.rstrip("/") != TABAN:
        yu = urllib.parse.urlsplit(url_taban)
        if yu.scheme != "https" and yu.hostname != test_host:
            hata("RK-E-INDIR", "yansiya yalniz https ile baglanilir: {}".format(url_taban))
            return 1
        if yu.hostname:
            izinli.add(yu.hostname)
            sonek = sonek + ("." + ".".join(yu.hostname.split(".")[-2:]),)

    liste = []
    for d in kayit["dosyalar"]:
        if a.dosya and a.dosya not in d["hedef"]:
            continue
        if not yol_guvenli(hedef_tam, d["hedef"]):
            hata("RK-E-INDIR", "modeller.json guvensiz yol: {}".format(d["hedef"]))
            return 1
        if not re.search(r"/resolve/[0-9a-f]{40}/", d["url"]):
            hata("RK-E-INDIR", "URL revizyona sabit degil (main yasak): {}".format(d["url"]))
            return 1
        if not re.fullmatch(r"[0-9a-f]{64}", d.get("sha256", "")):
            hata("RK-E-INDIR", "sha256 gecersiz: {}".format(d["hedef"]))
            return 1
        liste.append(d)
    if not liste:
        hata("RK-E-INDIR", "eslesen dosya yok (--dosya '{}')".format(a.dosya))
        return 1

    toplam = sum(int(d["boyut"]) for d in liste)
    eksik_bayt, var = 0, 0
    for d in liste:
        h = os.path.join(hedef_tam, *d["hedef"].split("/"))
        if os.path.exists(h) and os.path.getsize(h) == int(d["boyut"]):
            var += 1
            continue
        part = h + ".part"
        eksik_bayt += max(0, int(d["boyut"]) - (os.path.getsize(part) if os.path.exists(part) else 0))
    say("== modelleri_indir.py: {} dosya, toplam {:.2f} GiB; hedef {}".format(len(liste), gib(toplam), hedef_tam))
    say("  boyutu tutan (sha256 sonra dogrulanir) {}; indirilecek ya da kopyalanacak en cok {:.2f} GiB; revizyon {}"
        .format(var, gib(eksik_bayt), kayit["revizyon"]))
    if url_taban.rstrip("/") != TABAN and not test_host:
        say("  yansi: {} (sha256 dogrulamasi acik)".format(url_taban))
    if eksik_bayt > 0:
        try:
            kok_disk = hedef_tam if os.path.isdir(hedef_tam) else os.path.dirname(hedef_tam) or "."
            bos = shutil.disk_usage(kok_disk).free
            say("  disk: bos {:.2f} GiB".format(gib(bos)))
            if bos < eksik_bayt + a.min_bos_gib * GIB:
                hata("RK-E-DISK", "hedef diskte bos yer {:.2f} GiB; en az {:.2f} GiB gerekir ({:.2f} GiB model + {:.0f} GiB "
                                  "pay). Yer acin ya da baska diske kurun".format(gib(bos), gib(eksik_bayt) + a.min_bos_gib,
                                                                                  gib(eksik_bayt), a.min_bos_gib))
                return 3
        except OSError:
            pass
    if a.kuru:
        for d in liste:
            h = os.path.join(hedef_tam, *d["hedef"].split("/"))
            if not (os.path.exists(h) and os.path.getsize(h) == int(d["boyut"])):
                say("  [kuru] {}  {} bayt  sha256 {}...".format(d["hedef"], d["boyut"], d["sha256"][:12]))
        say("  KURU: hicbir sey yazilmadi, ag kullanilmadi / dry run: nothing written, no network")
        return 0

    for d in liste:
        dur_kontrol(dur_dosya)
        try:
            if not dosya_indir(d, hedef_tam, izinli, sonek, url_taban, a.kaynak, a.zorla, dur_dosya, test_host):
                return 1
        except KeyboardInterrupt:
            say("DURDU (Ctrl-C): .part dosyalari korundu / stopped, .part files kept")
            return 4
        except OSError as e:
            hata("RK-E-INDIR", "{}: {}".format(d["hedef"], e))
            return 1
    say("MODELLER HAZIR ({} dosya, sha256 dogrulandi) / MODELS READY".format(len(liste)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
