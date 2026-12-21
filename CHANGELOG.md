# Changelog

## Unreleased

## v0.1.0 - 2026-12-22

- CI: the report-only period is over; a failing check in `.github/workflows/denetim.yml` now fails the run.
- Model downloaders (`modelleri_indir.ps1` and `.py`) now reject Windows device names such as `CON.txt` in `modeller.json` paths themselves instead of relying on the Windows version to do it; the Python one also rejects a trailing dot. No file in the shipped table is affected.
- Linux + AMD ROCm support (PR #3, @mstf-svndk; experimental; one 48 GB card reported by the contributor [user-reported, PR #3], the maintainers did not repeat it, and the installer was not run end to end): `scripts/kur_linux_rocm.sh` installs the ROCm PyTorch wheel and the model files, the new `scripts/modelleri_indir.py` downloads and verifies the same pinned files on any platform (optional mirror, sha256 still enforced), `ayarlar.json` gains `gpu_profil: "buyuk"` for cards with 24 GB or more (one transfer instead of layer by layer; default stays `null`, the 4 GB path and its output are unchanged), and two tools no longer pass a Windows-only `creationflags` on Linux. 80 s Turkish vocal track: 38.1 s load, 8.5 s generation, VRAM peak 13 068 MB, two runs SNR 98.3 dB / correlation 1.000000; `rakkase.py test` exits 7 as expected on a non-reference card. Details: `docs/AMD_ROCM.md`. The contributor also reported a Windows 11 + RTX 2050 4 GB laptop run (`docs/OLCUMLER.md` section 10) [user-reported, PR #3]. Our own GTX 1050 Ti self-test passed on the PR branch and on main (SNR 45.4 dB and 43.7 dB against the reference, not byte-identical) [measured: maintainers, 2026-12-02].
- GTX 16xx fp16 VAE NaN fix (issue #1, reported by @ertenemirarif on a GTX 1650): the VAE stays fp32 on the GPU (or set `vae_fp32` in `ayarlar.json`), `RK-E-NAN` (exit 8) for NaN/inf audio, and `rakkase.py test` exits 7 (`RK-W-REFERANS-DISI`) on another card when the reference differs but the card-independent health checks pass (commit 739f694). Not verified on a 16xx card by us.
- Agent onboarding (kit KL-23): a do-this-first block at the top of `AGENTS_HIZLI.md` and `AGENTS.md` (run `scripts\tani.ps1` first, git-ignored `DURUM.md` notebook, NEVER / ASK lists, same error twice stop), a one-sentence "give this to your agent" block in `README.md` and `README.tr.md`, and a read-only DEVIATIONS section in `scripts\tani.ps1`. Quality and run behaviour unchanged.
- Share-ready panel video: after every `uret`, `<name>_panel.mp4` (1080x1080 LED spectrum with the track's audio) is made next to the track, because X, Instagram and WhatsApp do not accept audio files. One run on a 100 s track: 49 s, 8.5 MB, CPU [measured by the maintainers]. Docs: README, `docs/KULLANIM.md`, `AGENTS_HIZLI.md`.
- Seed trial: rule for AI agents to explain the seed before the first track and offer 3 seeds, `ornekler/tohum_denemesi.json`, README and `docs/KULLANIM.md` sections.

First public release preparation.

- Public repository created from a clean history; the earlier private development history is not carried over.
- LICENSE (MIT) and NOTICE (ACE-Step 1.5 MIT, Qwen3-Embedding-0.6B Apache-2.0; nothing of them is distributed here).
- English `README.md` with `README.tr.md`, `AGENTS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `SUPPORT.md`, `PRIVACY.md`, issue forms and PR template, CI in report-only mode for the first two weeks.
- The default producer name in the recipe archive is now `rakkase` (was an internal label).
- Quality settings unchanged: turbo 8 steps, int8 decoder only, fp32 compute, language model off.
- Example plans in `ornekler/` were neutralized for publication: a slang word and a personal first name in the lyrics were replaced with neutral words and the `not` fields lost internal notes. The measurements in `docs/OLCUMLER.md` and `docs/TARIFLER.md` were taken with the earlier wording [not re-measured].
