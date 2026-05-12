# Transcription Benchmark

A system for evaluating transcription API providers across different use cases, languages, and feature requirements. Designed to be picked up at any point — by a human or an AI assistant — and continued with minimal ramp-up.

---

## Purpose

Different projects have different transcription needs: language, diarization, keyword spotting, phone call analytics, real-time vs. batch processing, cost sensitivity. Rather than committing to a single provider, this system lets us run structured experiments and make evidence-based decisions per project.

---

## Repository Structure

```
transcription-benchmark/
├── README.md                        # this file — full context and workflow
├── providers.md                     # master reference: all providers, capabilities, pricing, account status
├── experiments/
│   └── {slug}/                      # one folder per experiment
│       ├── experiment.md            # goals, scope, which providers are included and why
│       ├── audio/                   # input audio files (gitignored if sensitive)
│       ├── transcripts/
│       │   └── {provider-model}/    # raw API response (JSON) + extracted plain text (.txt)
│       ├── results.md               # per-provider summary: duration, estimated cost, notes
│       └── analysis.md              # cross-provider comparison and conclusions
└── scripts/
    └── transcribe.py                # main transcription runner (see Scripts section below)
```

Experiment slugs should be descriptive and datestamped, e.g. `2026-03-18-polish-interviews` or `2026-04-02-phone-calls-en`.

---

## Providers

Full detail is in `providers.md`. Summary of why each provider is in scope:

| Provider | Strengths | Weaknesses |
|---|---|---|
| OpenAI Whisper / GPT-4o | Best-in-class multilingual (Polish, Ukrainian), cheap, widely trusted | No native diarization on most models |
| OpenAI Realtime Whisper | Low-latency streaming transcription via WebRTC/WebSocket | Batch only — streaming-only API, 3× more expensive than batch models |
| Deepgram Nova-3 | Fast, cheap, strong English + multilingual, diarization + keywords | Less tested on Slavic languages |
| AssemblyAI | Good diarization, keyword spotting, phone call features | Weak on Polish/Ukrainian (Universal-3 Pro only) |
| Gladia | Strong multilingual incl. Slavic, diarization, keywords | Pricier than Deepgram/OpenAI |
| Speechmatics | Excellent European/Slavic language accuracy | No auto language detection |
| ElevenLabs Scribe | Competitive accuracy, 99 languages, diarization | Most expensive per minute |
| AWS Transcribe | Dedicated Call Analytics mode for phone calls, custom vocabulary | Complex setup; account activation required |

When starting a new experiment, consult `providers.md` to check which providers support the required language and features before deciding who participates.

---

## Workflow

### Phase 1 — Research & Setup (do once, refresh occasionally)

1. Review `providers.md` to check if information is current (pricing changes, new models)
2. Verify account status for each provider (API key present, billing active, remaining balance)
3. Update `providers.md` with any changes
4. If a new provider is being added: create an account, obtain an API key, store it at `~/{provider}_key`, document everything in `providers.md`

API keys are stored locally as files in `~/`:
- `~/.openai_key`
- `~/.assemblyai_key`
- Add others as we onboard them (see `providers.md` for the expected filename per provider)

### Phase 2 — Setting Up an Experiment

1. Decide on the experiment: what are we testing? (language, diarization, keywords, cost, etc.)
2. Create the experiment folder: `experiments/{slug}/`
3. Create `experiments/{slug}/experiment.md` (see template below)
4. Place audio files in `experiments/{slug}/audio/`
5. Decide which providers will participate based on feature/language requirements — document this in `experiment.md`

**Audio file requirements:**
- Accepted formats: mp3, mp4, m4a, wav, flac, ogg, webm
- No strict size limit, but be mindful of per-provider limits (documented in `providers.md`)
- Files should be named descriptively, e.g. `interview-jan-kowalski.mp3`

### Phase 3 — Running Transcriptions

```bash
# Transcribe all audio files in an experiment through a specific provider
.venv/bin/python scripts/transcribe.py --experiment {slug} --provider {provider-id}

# Transcribe through all providers at once (continues on failure, logs to results.md)
.venv/bin/python scripts/transcribe.py --experiment {slug} --all

# Rerun with a named run (preserves previous transcripts)
.venv/bin/python scripts/transcribe.py --experiment {slug} --provider {provider-id} --run {run-name}

# Re-extract .txt from saved raw JSON — no API call, no cost (use after fixing a parsing bug)
.venv/bin/python scripts/transcribe.py --experiment {slug} --provider {provider-id} --reparse [--diarize]
```

The script:
- Reads the API key from `~/.{provider}_key`
- Calls the provider API with settings appropriate for the experiment (set in `experiment.md`)
- Saves raw JSON and plain text to `transcripts/{provider-model}/` (or `transcripts/{run}/{provider-model}/` if `--run` is used)
- Appends timing, cost, and run name to `results.md`

**For the AI assistant:** Always use `--run` when rerunning an experiment with different parameters (keywords, intensity, bug fixes, etc.) so previous results are preserved. Choose a short descriptive run name that captures what changed, e.g. `run2-9kw`, `run3-gladia-fix`, `run2-tuned-intensity`. The first run of any experiment needs no `--run` flag.

Provider IDs used in the script match the folder names under `transcripts/`. Full list in `providers.md` — e.g. `openai-whisper-1`, `openai-gpt4o-mini-transcribe`, `deepgram-nova-3`, `assemblyai-universal-2`, `gladia-solaria-1`, `speechmatics-enhanced`, `elevenlabs-scribe-v2`, `aws-transcribe-standard`.

### Phase 4 — Analysis

Once all transcriptions are complete:

1. Review `results.md` to get an overview of timing and cost
2. Read all transcripts manually if needed
3. Ask the AI assistant to perform comparative analysis (see Analysis section below)
4. Document findings in `analysis.md`

**Prompting the AI for analysis:**
The AI assistant should be asked to read all transcript files in the experiment and compare them across:
- Accuracy (spot-check against known content if available, or cross-compare)
- Handling of proper nouns, names, technical terms
- Language consistency (for non-English: correct language detection, no mixed-language artifacts)
- Diarization quality (if applicable): speaker boundaries, label consistency
- Keyword detection (if applicable): recall and precision
- Formatting: punctuation, paragraph breaks, readability

Conclusions should be documented in `analysis.md` with explicit provider recommendations for the tested use case.

---

## Experiment Document Template

When creating a new experiment, use this template for `experiment.md`:

```markdown
# Experiment: {title}

**Date:** YYYY-MM-DD
**Slug:** YYYY-MM-DD-{slug}
**Goal:** One sentence — what question are we trying to answer?

## Audio Files

| File | Duration | Language | Notes |
|---|---|---|---|
| filename.mp3 | ~15 min | Polish | Interview, 2 speakers |

## Requirements

- Languages:
- Diarization: yes/no
- Real-time: yes/no — if yes, batch providers are excluded
- Keywords: yes/no — if yes, list them
- Special features: (e.g. phone call analytics)

## Participating Providers

| Provider | Model/Mode | Reason included | Reason excluded (if N/A) |
|---|---|---|---|
| openai-whisper-1 | whisper-1 | strong Polish support | — |

## Notes

Any additional context about this experiment.
```

---

## Key Decisions & Rationale

- **Python for scripts**: better SDK ecosystem across all providers vs. Node
- **Raw JSON always saved**: allows re-parsing without re-calling the API
- **Per-provider subfolders** under `transcripts/`: clean separation, easy to add/remove providers
- **results.md auto-updated by script**: cost and timing captured at run time, not reconstructed later
- **API keys as `~/.*_key` files**: consistent with existing setup (`~/.openai_key`, `~/.assemblyai_key`), keeps secrets out of the repo
- **No `.env` file**: avoids accidental commits; key files are outside the repo directory
- **Experiment slugs are datestamped**: makes chronological ordering natural and avoids collisions

---

## Refreshing the Research (Returning After a Gap)

When returning to this project after weeks or months:

1. Read this README and `providers.md` to restore context
2. Check each provider's changelog or pricing page for updates (URLs in `providers.md`)
3. Verify API key files still exist and accounts are still active
4. Check account balances / billing status
5. Update `providers.md` — note the refresh date at the top of the file
6. Only then proceed to set up new experiments

---

## What Is Not In This Repo

- Audio files (typically too large; gitignore the `audio/` folders if files are sensitive)
- API keys (stored in `~/` outside the repo)
- Conclusions about which provider to use for production — those live in the relevant project's own documentation; this repo is a reference and lab

---

*Owner: Myron Mavko / Flexum (flexum.io)*
