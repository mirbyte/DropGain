[![License](https://img.shields.io/github/license/mirbyte/DropGain?color=00b4d8&maxAge=604800)](https://github.com/mirbyte/DropGain/blob/main/LICENSE)
[![Latest Release](https://img.shields.io/github/release/mirbyte/DropGain.svg?color=00b4d8)](https://github.com/mirbyte/DropGain/releases/latest)
![Size](https://img.shields.io/github/repo-size/mirbyte/DropGain?label=size&color=00b4d8&maxAge=86400)
![LastCommit](https://img.shields.io/github/last-commit/mirbyte/DropGain?color=00b4d8&label=repo+updated)
[![Download Count](https://img.shields.io/github/downloads/mirbyte/DropGain/total?color=00b4d8&maxAge=86400)](https://github.com/mirbyte/DropGain/releases)
![Views](https://hits.sh/github.com/mirbyte/DropGain.svg?color=00b4d8&label=views)

# DropGain

**The default open-source loudness prep tool for DJs.**

<img width="3750" height="229" alt="waveform" src="https://github.com/user-attachments/assets/6ab33761-a1c6-4881-8fdc-18de8ee541ee" />

*Loudness matching for the loudest part of the track, not the whole-file average.*

EDM- and DJ-library oriented section loudness normalization: analyze the loudest section, suggest gain for a target LUFS band under a true-peak ceiling, write `_DG` copies. Complements DJ software and commercial prep tools. Site: [dropgain.app](https://dropgain.app).

## Status

**Still in active development.** App will contain bugs. Behavior, defaults, and edge cases will change.

- **Tested platform:** Windows only (by the author so far)
- **macOS / Linux:** from source only; may work, not tested. See **Dependencies and launch**.
- Always try on a **copy** of your library first
- Processed files use the `_DG` suffix; originals are not modified

### Track length and memory

Analysis and rendering currently load each file fully into memory; there is no chunked or streaming processing yet.

**Tracks longer than about 10 minutes** may cause high RAM use, long hangs, or the app or process to crash, especially with multiple analysis workers or during batch render plus verification.

If you work with long material:

- Split files before processing
- Lower **Workers** in Preferences, even during a run. The limit applies to analysis and clean-gain rendering; already active files finish normally. Limiter rendering remains single-threaded.
- Wait for updates

### Throughput (author's machine)

On a Ryzen 7 with 4 analysis workers, full analyze + render runs have averaged around 430 tracks/hour (typical EDM-length material, Pro-L2  limiter-assisted mode). I would not go above 2 workers on that CPU even though it has 8 cores. Your numbers will vary with CPU, disk, track length, how many tracks need limiting vs clean gain, and output format.

## What it does

- **Library analysis** - recursive scan; programme and section LUFS, dBTP, sample peak, suggested gain, projections, and processing action per row
- **Section-based targeting** - loudest sliding window (default 20 s / 5 s hop); true-peak ceiling wins over LUFS when they conflict
- **Clean gain or limiter-assisted** - linear gain when the ceiling allows; a limiter engine (FabFilter Pro-L 2 or LoudMax) with `max_reduction` cap when peak control is needed
- **Bass treatment** - Level trim or a low-shelf cut from 30–100 Hz energy in the loudest LUFS window. That window is a loudness pick: LUFS discounts low end, so a heavier section elsewhere is ignored. The trim or shelf still applies to the whole file.
- **`_DG` outputs** - copies beside sources or under a separate root; preserve format, force AIFF/MP3, or decode MP3 to AIFF to avoid double lossy encode
- **Library Tuning** - profile the library and suggest a loudness target
- **Verification** - post-render re-measurement; loudness-normalization tags stripped; optional CSV (`dropgain_report.csv`) and session log

## When DropGain makes sense (and when it doesn't)

Other tools win when you want the library leveled without reviewing the decision. DJ auto gain is already in the app you play from. Platinum Notes is a template and a run. DropGain is the higher-friction option: a target band, a true-peak ceiling, usually a limiter plugin, a results table, and `_DG` files you play with that app's auto gain turned off.

That review step is the product. The level decision stays visible, and the signal path stays linear gain unless a peak needs a limiter.

**Consider DropGain if you:**

- Want **section-based** loudness (drop/chorus), not a whole-file average or a playback-time trim
- Want a defined **true-peak ceiling** (default -1.0 dBTP), with gain reduced when level and peak conflict
- Want **auditable** per-track numbers (LUFS, dBTP, section boundaries, limiter estimate) before batch render
- Want **portable** output that does not depend on one app's auto-gain database
- Prefer a **minimal signal path**: linear gain when possible; limiting only when peak control is required
- Value **inspectability**: open source, tweakable defaults, no black-box batch chain

**Probably not for you if you:**

- Want the library leveled without choosing a target, reading a table, or changing a DJ-software setting
- Want clipped-peak repair, warmth, saturation, or a template, with limiting included and nothing else to install
- Need vendor support and a fully tested app on macOS and Linux (see **Status**)

A packaged Windows build includes FFmpeg. Limiter-assisted prep still needs a VST3: FabFilter Pro-L 2, or the free LoudMax. Analysis and clean-gain render do not.

Commercial tools are the better fit when you want that convenience. DropGain is the alternative when you would rather see the gain decision and keep enhancement out of the path.

## Compared to other tools

### Rekordbox (and DJ app) auto gain

Rekordbox and similar apps remain the right choice for library management and playback. DropGain is render-stage prep (see **When DropGain makes sense**).

DJ auto gain is a **playback-time trim** from library analysis. It does not rewrite audio and generally lacks render-stage true-peak limiting, codec headroom modeling, limiter budgeting, bass-aware trim, or post-render verification. DropGain bakes level into `_DG` files you can load outside that app's database. Disable playback auto gain when using those exports (**DJ software** below).

### Platinum Notes 10 and WaveAlign

Platinum Notes 10 is a broader enhancement product: volume standardization, clipped-peak repair, warmth, multiband processing, and templates (Official, Festival, The Big Boost). DropGain is narrower: measurable loudness matching with minimal color. Scope and trade-offs are in **When DropGain makes sense** above. I don't have enough information about WaveAlign yet; it's not publicly released.

**Use Platinum Notes when** you want repair, warmth/saturation, template voicing, or all-in-one processing without per-track inspection.

**Cost:** DropGain is free for analysis, clean-gain render, Library Tuning, CSV, and verification. **Limiter-assisted** mode needs a limiter VST3: licensed **FabFilter Pro-L 2**, or the free **LoudMax** if you would rather not buy one. Platinum Notes 10 is **98€** one-time with limiting included; the trade-off is upfront suite cost vs. owning your limiter and keeping enhancement out of the path unless you add it.

## Operation

```
Source folder  →  Analyze  →  Review table / waveform  →  Render  →  *_DG outputs
                      ↓
              Library Tuning (optional)
```

1. Set **Source folder**; configure LUFS band, dBTP ceiling, normalization mode.
2. **Analyze Library** (or **Analyze + Create Copies**); review gain, section LUFS, dBTP, peak-control estimate.
3. Optional **Library Tuning**.
4. **Render Analyzed** for a cached batch (sources and settings unchanged).

Analysis caches `ffprobe` metadata per file; render reuses it when source size and mtime are unchanged. Repeat analysis also reuses stored measurements from `data/dropgain_analysis_cache.sqlite` when path, size, mtime, and analysis settings match. Deleting that cache file is safe.

## How it works

Technical detail for developers and curious users. Module roles are at the end of this file.

### Analysis

**Loudness**  
Decode to 48 kHz float64 (ITU-R BS.1770-4 metering rate) and measure with `pyloudnorm`. Programme integrated LUFS is computed on the full file. Section loudness uses a fixed window (default 20 s, min 10 s) stepped by hop (default 5 s, min 5 s); the window with highest integrated LUFS defines the reference section. Section start/end times drive gain decisions and post-render verification.

Files shorter than one window are measured as a single block.

**True peak**  
dBTP via native-rate decode, 4× polyphase oversampling, and peak detection on the oversampled waveform. Section and whole-programme true peaks are measured in one pass; the higher value is retained. Section measurement includes edge padding to capture boundary inter-sample peaks.

Failed true-peak measurement blocks positive gain and flags manual review (overridable via **allow risky true-peak boost**).

**Spectral band strength**  
STFT band energy on the reference section only (48 kHz decode), expressed in dB relative to 400–8000 Hz:

- 30–100 Hz (bass), half-open `[30, 100)`

Hanning window; frame size `N = max(2048, min(32768, 2^floor(log2 n)))` for section length `n` samples; hop `N/2`; per-frame DC removal; band power = sum of bin power over the band mask, accumulated across frames; strength = `10 * log10(band_power / ref_power)` (ratio cancels window/normalization constants between bands). Summing bins instead of averaging makes the value follow total band energy, so the pitch of a bassline inside the band does not change it.

At 48 kHz with `N = 32768`, bin spacing is ~1.46 Hz (~48 bins in the bass band). Noisier when `N` shrinks on short sections.

Band strength affects bass-aware gain trim and Low-end EQ only, not section selection. Reported per track as `bass_strength_db` (results table and CSV).

The window is whichever block scores highest in LUFS, so this is not a search for the bassiest part of the file.

### Gain decision

Computed in `decide_from_measurements` (`analysis.py`). Steps run in order.

**1. LUFS target**  
Map loudest-section LUFS to `[target_low, target_high]`:

- Below band → gain toward `target_low`
- Above band → gain toward `target_high`
- In band → 0 dB (exact; downstream gain comparisons use 0.01 dB epsilon)

**2. Peak reference**  
Mode-dependent peak for initial ceiling evaluation:

- **Clean gain** - whole-programme true peak
- **Limiter-assisted** - section true peak

**3. Clean-gain ceiling** (clean gain mode)  
If `peak_reference + gain` exceeds the dBTP ceiling, gain is clamped. No limiter is modeled.

**4. Bass-aware trim**
Ramp from bass-strength thresholds: one start/full dB pair (defaults +7.5/+14 dB) mapped linearly to trim magnitude ρ ∈ [0, cap]; the cap is `bass_max_reduction` (default 0.8 dB) for Level trim and `low_end_eq_max` (default 6 dB) for Low-end EQ. Both thresholds and the caps are user-configurable in Preferences (Render Rules).

With Low-end EQ, ρ is applied as a low-shelf cut (default corner 80 Hz) before loudness and true peak are re-measured, instead of as a gain trim.

Applied to `suggested_gain` after steps 1–3 (clean-gain mode: peak ceiling clamp from step 3 is already included; limiter-assisted: step 3 skipped, so LUFS-mapped gain only):

- G > 0.01 dB → G' = G − min(G, ρ)
- G < −0.01 dB → G' = G − ρ
- |G| ≤ 0.01 dB (in-band LUFS) → G' = −ρ

|G'| < 0.01 dB is snapped to 0 after trim.

**5. MP3 encode allowance**  
Re-encoded MP3 outputs (non-preserve mode) add +0.8 dB to true-peak projections for encoder inter-sample peak lift. Preserve-format MP3→MP3 omits this allowance.

**6. Limiter budget** (limiter-assisted mode)  
Reference reverts to whole-programme true peak. Estimated limiter depth:

```
estimated_control = max(0, whole_track_TP + gain + mp3_lift - ceiling)
```

`max_reduction` caps acceptable peak control. Over-budget gain is reduced by the excess. Reported as estimated peak control (dB and approximate linear amplitude reduction %).

**7. Engine selection**  
Projected section LUFS, sample peak, and true peak are stored. In limiter-assisted mode, projected true peak is capped at the ceiling when limiting is expected. The selected limiter engine (FabFilter Pro-L 2 or LoudMax) is used when estimated peak control > ~0 dB; otherwise clean gain.

Severity: none / light (≤1 dB) / moderate (≤3 dB) / heavy (>3 dB).

**Render eligibility**  
Skipped when in target range, |gain| below format threshold (default 0.5 dB MP3, 0.1 dB lossless), manual check required, zero-gain MP3 transcode would be lossy with no level change, or valid `_DG` output exists. True-peak safety renders still apply for in-band material that must be attenuated for ceiling compliance.

### Processing

**Clean gain**  
Native-rate decode → linear gain (`10^(gain/20)`) → ffmpeg encode. No DSP.

**Limiter-assisted (FabFilter Pro-L 2)**  
Default limiter engine, when peak control is required. Single-threaded VST3 host (pedalboard); clean-gain renders may run in parallel.

1. Decode float32 at native rate.
2. **Gain split** - `compensated_drive = gain_db - output_level` (output level = peak ceiling minus a 0.1 dB true-peak pad, default ceiling -1.0 dBFS). Negative component: linear pre-gain. Non-negative component: Pro-L gain parameter. Cuts are pre-plugin; boosts pass through the limiter.
3. **Pro-L 2** - Transparent style, 4× oversampling, true-peak limiting enabled, `output_level` = padded ceiling.
4. Buffer processing via pedalboard.
5. **Post-limiter trim** - re-measure section LUFS; if above `target_high`, apply linear correction (peak ceiling met but section still above upper LUFS bound).
6. ffmpeg encode; metadata via mutagen with loudness-normalization tags removed.

**Limiter-assisted (LoudMax)**  
Alternate limiter engine (**Preferences → Limiter engine**), for anyone without a Pro-L 2 license. Same compensated drive as Pro-L 2 (`gain_db - output_level`) applied as linear pre-gain, plus a small LoudMax-only LUFS calibration. `output_db` is the ceiling trim minus a 0.2 dB true-peak pad; drive uses that padded ceiling so LUFS stays matched. Threshold stays neutral. True-peak/ISP catches peaks above the ceiling.

**MP3 retry**  
Post-encode true-peak re-measurement. One retry with reduced limiter output level (limiter path) or gain (clean path) if dBTP exceeds ceiling. Preserve-format MP3→MP3 skips retry.

**Post-render verification**  
Re-decode; compare section LUFS and dBTP to projections (tolerance 0.4 LU / 0.2 dB). Metadata parity check against source.

Gain priority: true-peak ceiling, then loudest-section LUFS, then limiter budget (limiter-assisted). Gain is reduced rather than exceeding `max_reduction`.

## DJ software

Most DJ apps still apply **playback-time auto gain** on load. That stacks on top of level already baked into `_DG` files. Disable it when using DropGain exports:

| Software | Typical setting |
|----------|-----------------|
| **rekordbox** | Preferences → disable **Auto Gain** |
| **Serato DJ** | Preferences → DJ Preferences → uncheck **Use Auto Gain** |
| **TRAKTOR** | Preferences → Mixer → disable **Enable Autogain** |
| **VirtualDJ** | Options → set **autoGain** off (or equivalent; gain is applied on load from the internal analysis DB) |

**Engine DJ** (standalone players) generally has no auto-gain on playback; pre-leveled `_DG` files are usually fine there.

Load `_DG` copies (or your output folder) into the library you play from, not unprocessed originals.

### Dependencies and launch

**Windows (tested)**

Packaged build (`release/DropGain/` from `python build.py`):

- Run `DropGain.exe`. FFmpeg / ffprobe ship in the app `bin/` folder (no PATH install).
- Limiter-assisted mode still needs a VST3: **LoudMax** (free; drop into `plugins/` next to the exe, or system VST3 folder) or **FabFilter Pro-L 2**. See `plugins/README.txt` and `FIRST_RUN.txt` in the release folder.
- Analysis and clean-gain render work without a limiter plugin.

From source:

- **FFmpeg / ffprobe** on `PATH`, or in a `bin/` folder next to the app (same layout as the packaged build)
- Python deps: `pip install -r requirements.txt` (`customtkinter`, `numpy`, `scipy`, `pyloudnorm`, `mutagen`, `pedalboard`, `Pillow`, `cryptography`)
- Limiter VST3 as above (`PROL2_PLUGIN_PATH` / `LOUDMAX_PLUGIN_PATH` or auto-discovery)
- Launch `main.pyw`. **Preferences → Check Limiter / System** validates the toolchain before batch render.

Building a release: put an LGPL FFmpeg essentials tree in `third_party/ffmpeg/` (see `third_party/ffmpeg/README.DropGain.txt`), then `pip install -r requirements-build.txt` and double-click `build.bat` (or run `python build.py`). Output is `release/DropGain/` (`LICENSE` and `README.md` at the root, plus `bin/`, `plugins/`, and third-party `licenses/`) and `release/DropGain-win64.zip`.

**macOS / Linux (not tested)**

No packaged build. From source only:

- Python 3 with Tkinter (on macOS, the python.org installer includes it; Homebrew Python often needs `python-tk`)
- **FFmpeg / ffprobe** on `PATH` (`brew install ffmpeg` on macOS)
- `pip install -r requirements.txt`
- Limiter-assisted mode needs a **native** VST3 for that OS (not a Windows `.vst3`). Analysis and clean-gain work without one. Discovery: `plugins/` next to the app, system VST3 folders, or `PROL2_PLUGIN_PATH` / `LOUDMAX_PLUGIN_PATH`
- Launch: `python3 main.py`. **Preferences → Check Limiter / System** before batch render

### Code layout

| Module | Role |
|--------|------|
| `main.pyw` | Windows entry point |
| `main.py` | macOS / Linux entry (`python3 main.py`) |
| `gui_tk.py` | Main `App` window: navigation, settings I/O, threading, job orchestration, results table |
| `gui_process.py` | Process page UI: source folder, analyze/render actions, metrics, table, log |
| `gui_settings.py` | Preferences page, dependency checks |
| `gui_library_tuning.py` | Library Tuning page, profiling UI |
| `gui_waveform.py` | Waveform preview worker, decode, PIL canvas rendering |
| `gui_theme.py` | Shared colors, typography, layout constants, table column defs |
| `gui_utils.py` | DPI awareness, tooltips, queue log handler, window sizing |
| `supporter.py` | Supporter-code verification |
| `analysis.py` | Measurement, gain logic, discovery, CSV schema |
| `analysis_cache.py` | Persistent per-file measurement cache for repeat analysis |
| `processing.py` | Render paths, limiter (Pro-L 2 / LoudMax) host, metadata |
| `jobs.py` | Analyze / render / batch jobs, worker pools |
| `build.py` | Windows onedir release assembly (PyInstaller + bundled FFmpeg) |
| `optimizer.py` | Library profiling, settings recommendations |

UI invokes `jobs.py`; work runs on background threads with queue-based progress.

## License

DropGain is released under the [GNU Affero General Public License v3.0](LICENSE).

Some third-party assets shipped with the project are covered by separate licenses in the repository.

For legal or compliance questions, contact the maintainer on [GitHub](https://github.com/mirbyte).

<br>
<br>


<img width="3836" height="2030" alt="ui" src="https://github.com/user-attachments/assets/c404b52b-6d42-4460-9bd3-8cfd489f1397" />

<br>

<img width="3839" height="2070" alt="after_analysis_outputs_exist" src="https://github.com/user-attachments/assets/01383b5c-4e1f-419e-8829-3f51d646e6dc" />



<img src="https://api.visitorbadge.io/api/VisitorHit?user=mirbyte&repo=DropGain&label=VIEWS&countColor=%2300b4d8" width="0" height="0" />

