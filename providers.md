# Providers Reference

**Last reviewed:** 2026-03-24
**Next review recommended:** before starting any new experiment, or if 3+ months have passed

This document is the single source of truth for all transcription provider information: capabilities, pricing, account status, and API setup. Update it whenever anything changes.

---

## Account Status Summary

| Provider | Account | API Key File | Key Configured | Billing | Balance |
|---|---|---|---|---|---|
| OpenAI | ✅ exists | `~/.openai_key` | ✅ yes | ✅ active | ✅ working (2026-03-16) |
| AssemblyAI | ✅ exists | `~/.assemblyai_key` | ✅ yes | ✅ active | ✅ free tier 185 hrs/mo |
| Deepgram | ✅ exists | `~/.deepgram_key` | ✅ yes | ✅ active | ✅ working (2026-03-18) |
| Gladia | ✅ exists | `~/.gladia_key` | ✅ yes | ✅ active | ✅ working (2026-03-18) |
| Speechmatics | ✅ exists | `~/.speechmatics_key` | ✅ yes | ✅ active | ✅ working (2026-03-18) |
| ElevenLabs | ✅ exists | `~/.elevenlabs_key` | ✅ yes | ✅ active | ✅ working (2026-03-18) |
| AWS Transcribe | ✅ exists | `~/.aws/credentials` (default profile) | ✅ yes | ✅ active | Upgraded to Paid plan 2026-03-24. S3 bucket `flexum-transcription-benchmark` (us-east-1). Working. |

---

## Providers

---

### OpenAI

**Status:** Account exists. API key at `~/.openai_key`. Billing and balance to verify.
**Pricing page:** https://openai.com/api/pricing/
**Docs:** https://platform.openai.com/docs/guides/speech-to-text
**Last verified:** 2026-03-16

#### Models

| Model ID | Script provider ID | Price/min | Diarization | Notes |
|---|---|---|---|---|
| `whisper-1` | `openai-whisper-1` | $0.006 | ❌ | Legacy; still works, lower accuracy |
| `gpt-4o-transcribe` | `openai-gpt4o-transcribe` | $0.006 | ❌ | Better WER (8.9% vs 10.6%); 100+ languages |
| `gpt-4o-mini-transcribe` | `openai-gpt4o-mini-transcribe` | $0.003 | ❌ | **Recommended default** — half the cost, similar quality |
| `gpt-4o-transcribe-diarize` | `openai-gpt4o-transcribe-diarize` | $0.006 | ✅ | Built-in speaker diarization; no prompt param; needs chunking_strategy for >30s audio |
| `gpt-realtime-whisper` | `openai-gpt-realtime-whisper` (not yet implemented) | $0.017 | ❓ | **Real-time/streaming only** — WebRTC/WebSocket/SIP via `/v1/realtime/transcription_sessions`; not suitable for batch; use for live call transcription |

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 100+ | Polish ✅, Ukrainian ✅ — strong Slavic support |
| Language detection | ✅ | Auto-detect or specify ISO-639-1 code |
| Diarization | ✅ (one model) | Only `gpt-4o-transcribe-diarize`; others have none |
| Keywords / custom vocab | ⚠️ | Prompt hinting via `prompt` param (not true boosting); NOT available on diarize model |
| Word-level timestamps | ✅ | `timestamp_granularities=["word"]` with `response_format=verbose_json` |
| Segment-level timestamps | ✅ | `timestamp_granularities=["segment"]` |
| Phone call mode | ❌ | No specialized mode |
| Max file size | 25 MB | Files over this need chunking or compression |
| Formats | mp3, mp4, mpeg, mpga, m4a, wav, webm | — |

#### Notes

Strong multilingual baseline. `gpt-4o-mini-transcribe` is the best default for cost-efficiency. Use `gpt-4o-transcribe-diarize` when speaker separation is needed — it's the only OpenAI model with native diarization. Prompt hinting (passing keywords as a prompt string) improves proper noun accuracy but is not true keyword detection.

**Observed issues:** `gpt-4o-transcribe-diarize` produced no speaker labels and switched to English mid-transcript on a degraded Polish call recording (re-recorded from laptop speakers). Avoid on low-quality audio.

---

### AssemblyAI

**Status:** Account exists. API key at `~/.assemblyai_key`. Active (free tier: 185 hrs/month pre-recorded).
**Pricing page:** https://www.assemblyai.com/pricing
**Docs:** https://www.assemblyai.com/docs
**Last verified:** 2026-03-16

#### Models

| API model name | Script provider ID | Price/hr | Diarization | Languages | Notes |
|---|---|---|---|---|---|
| `universal-3-pro` | `assemblyai-universal-3-pro` | $0.21 + $0.05 keyterms | +$0.02/hr | 6 only (EN/ES/FR/DE/IT/PT) | Promptable; best English accuracy; **no Polish/Ukrainian** |
| `universal-2` | `assemblyai-universal-2` | $0.15 | +$0.02/hr | 99+ incl. Polish ✅, Ukrainian ✅ | Best all-round for multilingual; **no keyword support** (see notes) |

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 99+ (Universal-2/Whisper) | Polish ✅, Ukrainian ✅ on Universal-2 and Whisper; Universal-3 Pro is English/major languages only |
| Language detection | ✅ | `language_detection=True` |
| Diarization | ✅ | `speaker_labels=True`; addon pricing; each speaker needs ≥30s uninterrupted speech |
| Keywords | ⚠️ Universal-3 Pro only | `keyterms_prompt` (up to 1,000 terms, +$0.05/hr). `word_boost` deprecated — has had no effect since early 2026, returns error after 2026-05-11. **Universal-2 has no keyword support.** |
| Word-level timestamps | ✅ | — |
| Sentence-level timestamps | ✅ | — |
| Phone call mode | ✅ | Sentiment analysis, entity detection available |
| Max file size | 5 GB (2.2 GB direct upload) | URL-based upload for larger files |
| Formats | mp3, m4a, mp4, wav, flac, ogg, opus, amr, webm, mov | — |

#### Notes

Strong choice for English experiments needing diarization and keywords. For Polish/Ukrainian use Universal-2 (no keyword support) or Whisper (not Universal-3 Pro). Free tier (185 hrs/month) makes it cost-free for benchmarking at reasonable volumes.

**`word_boost` deprecated (2026-05-11):** AssemblyAI notified (2026-04-11) that `word_boost` currently has no effect and will return an error after 2026-05-11. The replacement is `keyterms_prompt`, available on Universal-3 Pro only. Since Universal-3 Pro does not support Polish or Ukrainian, **there is no keyword boosting path for Slavic languages on AssemblyAI**. The script passes `word_boost` for Universal-2 — this must be removed before May 11 to avoid errors. Results from previous Polish experiments that used `word_boost` were already running without keyword effect.

**Observed issues:** Tends to miss the first few seconds of a recording — opening words may be lost. Persistent misrecognition of `doradców` → `wyladców`/`wyradców` on degraded Polish audio.

---

### Deepgram

**Status:** Account exists. API key at `~/.deepgram_key`. Active (verify balance/free credits).
**Pricing page:** https://deepgram.com/pricing
**Docs:** https://developers.deepgram.com/docs
**Last verified:** 2026-03-18

#### Models

| Model | Script provider ID | Price/min | Polish | Ukrainian | Diarization | Keywords | Notes |
|---|---|---|---|---|---|---|---|
| `nova-3` (monolingual) | `deepgram-nova-3` | $0.0077 | ✅ | ✅ | ✅ | `keyterm` param | Best accuracy; specify language explicitly |
| `nova-3` (multilingual / auto-detect) | `deepgram-nova-3-multi` | $0.0092 | ✅ | ✅ | ✅ | `keyterm` param | Higher price when no language specified |
| `nova-2` | `deepgram-nova-2` | $0.0058 | ✅ | ✅ | ✅ | `keywords` param | Cheaper; still solid |

> Note: Nova-3 uses `keyterm` parameter; Nova-2 uses `keywords`. They are not interchangeable.
> Free $200 credit on new account signup — verify if still active.

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 30+ | Polish ✅, Ukrainian ✅ on both Nova-2 and Nova-3 |
| Language detection | ✅ | `detect_language=True` (triggers multilingual pricing on Nova-3) |
| Diarization | ✅ | `diarize=True` |
| Keywords | ✅ | `keyterm` (Nova-3) or `keywords` (Nova-2) |
| Word-level timestamps | ✅ | Included in `words` array |
| Utterance-level timestamps | ✅ | `utterances=True` |
| Smart formatting | ✅ | `smart_format=True` — numbers, phone, currency |
| Phone call mode | ✅ | Nova-2 has `phonecall` variant; strong pedigree |
| Max file size | 2 GB | — |
| Formats | mp3, mp4, m4a, wav, flac, ogg, opus, webm, 40+ total | — |

#### Notes

True per-second billing (no rounding). Fast turnaround. Strong for phone call experiments. Best cost/quality ratio for Polish and Ukrainian among tested providers. Python SDK: `deepgram-sdk` v6+.

**Observed issues:** Can hallucinate a 3rd speaker on 2-speaker calls with degraded mono audio. `keyterm` (Nova-3) accepts plain strings only — no intensity modifier (unlike Nova-2's `keywords:intensity` syntax). Recommended limit: 20–50 terms, 500 tokens max.

---

### Gladia

**Status:** Account exists. API key at `~/.gladia_key`. Active (Starter: 10 free hours/month).
**Pricing page:** https://www.gladia.io/pricing
**Docs:** https://docs.gladia.io
**Last verified:** 2026-03-18

#### Models

| Model | Script provider ID | Price/hr | Notes |
|---|---|---|---|
| Solaria-1 | `gladia-solaria-1` | $0.61/hr (~$0.010/min) | Only model; all features bundled in price |

> Starter plan: 10 free hours/month. No Python SDK — pure REST API.

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 100+ | Polish ✅, Ukrainian ✅ — specifically handles Ukrainian to avoid Russian misidentification |
| Language detection | ✅ | Auto-detected when `languages` array is empty |
| Diarization | ✅ | `diarization: true`; configurable min/max speakers; bundled in price |
| Keywords / custom vocab | ✅ | `custom_vocabulary_config.vocabulary` array; per-term `intensity` (0–1); phonetic hints |
| Word-level timestamps | ✅ | Default on; includes confidence per word |
| Sentence-level output | ✅ | `sentences: true` |
| Phone call mode | ✅ | — |
| Max file size | 1 GB | — |
| Max duration | 135 min (Enterprise: 4h 15m) | — |
| Formats | aac, flac, m4a, mp3, mp4, mov, ogg, opus, wav + video formats | — |

#### API pattern

1. `POST /v2/upload` — upload local file → get `audio_url`
2. `POST /v2/pre-recorded` with `audio_url` + params → get `result_url`
3. `GET {result_url}` — poll until `status: "done"`
Auth header: `x-gladia-key`

#### Script Provider ID

`gladia-solaria-1`

#### Notes

All features bundled in Solaria-1 pricing — no add-on fees. Custom vocabulary supports per-term intensity weighting, more granular than most providers. Ukrainian specifically tuned to avoid Russian misidentification.

**Keyword intensity:** Default is 0.5. Values above 0.5 risk over-injection — keywords get substituted into phonetically similar but unrelated positions. Use `default_intensity: 0.4` as a safe baseline; lower tricky entries to 0.3. Phonetic hints field is called `pronunciations` (not `sounds_like`) — accepts natural spelling strings, not IPA.

---

### Speechmatics

**Status:** Account exists. API key at `~/.speechmatics_key`. Active (free: 480 min/month).
**Pricing page:** https://www.speechmatics.com/pricing
**Docs:** https://docs.speechmatics.com
**Last verified:** 2026-03-18

#### Models

| Model | Script provider ID | Price/min | Notes |
|---|---|---|---|
| `enhanced` | `speechmatics-enhanced` | $0.0083/min | Highest accuracy; default |
| `standard` | `speechmatics-standard` | $0.005/min | Faster, slightly lower accuracy |

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 70+ | Polish ✅, Ukrainian ✅ — excellent European language support |
| Language detection | ⚠️ | **No auto-detect** — explicit language code required |
| Diarization | ✅ | `diarization: "speaker"`; configurable sensitivity |
| Keywords | ✅ | `additional_vocab` array; `content` + optional `sounds_like` per term |
| Word-level timestamps | ✅ | — |
| Phone call mode | ✅ | — |
| Max file size | 1 GB | — |
| Formats | wav, mp3, aac, ogg, mpeg, amr, m4a, mp4, flac | — |

#### Notes

Best-in-class for European/Slavic languages. Free tier: 480 min/month. **Language must be specified explicitly** — no auto-detection. Python SDK: `speechmatics-batch` (async). Processing speed: Enhanced 24x faster than real-time, Standard 44x.

**Keywords:** `sounds_like` is important for alphanumeric terms (e.g. BMW model names) — without phonetic hints, terms like `xDrive20` are frequently missed. Use natural spelling: `["ex drive twenty", "x drive twenty"]`. Max 1,000 entries per job, 6 words per entry.

---

### ElevenLabs Scribe

**Status:** Account exists. API key at `~/.elevenlabs_key`. Active (Starter: 750 min/month).
**Pricing page:** https://elevenlabs.io/pricing/api
**Docs:** https://elevenlabs.io/docs/speech-to-text
**Last verified:** 2026-03-18

#### Models

| Model | Script provider ID | Price/min (overage) | Notes |
|---|---|---|---|
| Scribe v2 | `elevenlabs-scribe-v2` | ~$0.075/min ($4.50/hr) | Current flagship; 99 languages |
| Scribe v1 | `elevenlabs-scribe-v1` | ~$0.075/min | Legacy |

> Starter plan includes 750 min/month. Overage pricing decreases on higher plans (down to ~$0.050/min on Business).

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 99 | Polish ✅, Ukrainian ✅ |
| Language detection | ✅ | Auto-detect when no `language_code` passed |
| Diarization | ✅ | Word-level `speaker_id` |
| Keywords | ✅ | `keyterms` list, up to 100 terms |
| Word-level timestamps | ✅ | `timestamps_granularity="word"` |
| Max file size | 3 GB | — |
| Max duration | 10 hours | 1 hour for multi-channel |
| Formats | mp3, mp4, wav, m4a, ogg, webm, mov | — |

#### Notes

Primarily a TTS company — Scribe STT is newer. Accuracy is competitive (6.5% WER English). Significantly more expensive than Deepgram or OpenAI. Worth benchmarking to validate the hype. Python SDK: `elevenlabs`.

**Diarization response structure:** Speaker labels are in a flat `words` array at the top level of the response (not nested in `chunks`). Each word object has a `speaker_id` field (e.g. `"speaker_0"`). **API key credit limit:** new keys have a low default credit cap — remove the limit in the ElevenLabs dashboard before running on files longer than ~20 seconds.

---

### AWS Transcribe

**Status:** Account active as of 2026-03-24 (upgraded from Free Plan to Paid Plan — Free Tier post-July 2025 blocks Transcribe). Credentials at `~/.aws/credentials` (default profile). S3 bucket `flexum-transcription-benchmark` (us-east-1). Budget action configured: `AWSDenyAll` policy applied to IAM user at $20/mo threshold.
**Pricing page:** https://aws.amazon.com/transcribe/pricing/
**Docs:** https://docs.aws.amazon.com/transcribe/

#### Models / Modes

| Mode | Description | Price (audio min) |
|---|---|---|
| Standard | General transcription | ~$0.024 / min |
| Call Analytics | Phone call specific — sentiment, talk time, interruptions | ~$0.033 / min |
| Medical | Medical domain | higher |

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 100+ | Polish ✅, Ukrainian ⚠️ verify |
| Language detection | ✅ | — |
| Diarization | ✅ | — |
| Keywords | ✅ | Custom vocabulary / vocabulary filters |
| Word-level timestamps | ✅ | — |
| Sentence-level timestamps | ✅ | — |
| Phone call mode | ✅ **strongest** | Call Analytics is purpose-built for this |
| Max file size | 500 MB (S3 required for async) | — |
| Formats | mp3, mp4, wav, flac, ogg, amr, webm | — |

#### Script Provider ID

`aws-transcribe-standard`, `aws-transcribe-call-analytics`

#### Notes

Most complex setup (AWS IAM, region config, S3 bucket for large files). Worth the effort for phone call experiments — Call Analytics provides unique metadata (agent vs. customer, interruptions, silence, sentiment per turn) that no other provider matches. Pricier than alternatives. Use `boto3` Python SDK. **Priority for phone call specific experiments.**

**Language codes:** AWS requires full locale codes — `pl-PL`, `uk-UA`, `en-US` etc. Short codes like `pl` are rejected with a `BadRequestException`. The script maps short codes automatically.

**Keyword boosting:** AWS standard does NOT accept keywords at job submission time. Custom vocabulary must be pre-created in the AWS console (or via API) before running a job and referenced by name. This is a significant workflow difference from other providers. Until a custom vocabulary is created, all automotive model names will be wrong.

**Observed issues (standard mode, Polish voice message):** Verbatim output style — captures filler sounds ("yy", "ee") and speaker self-corrections, similar to ElevenLabs. Correct on proper nouns and "AI". Tends to drop a word mid-sentence, creating grammatical errors. Slow and most expensive non-ElevenLabs provider.

**Observed issues (standard mode, Polish call recording):** Good 2-speaker diarization — one minor attribution error (one agent line merged into customer turn). Without keyword boosting: "Bawari motor" not "Bawaria Motors", model names completely wrong ("EF20", "XRF30", "IX jedynki"). "doradców" → "wyrabców" (same pattern as AssemblyAI). "400 000" instead of "40 tysięcy" — significant price misquote. Verbatim filler capture throughout. $0.1438 for 6-minute call — most expensive non-ElevenLabs option.

**Custom vocabulary without `SoundsLike` (Polish call recording, Run 4):** Adding `bmw-dealership-pl` vocabulary improved domain/program words (`Moje Auto`, `najem długoterminowy`, `dofinansowanie`) but had zero effect on alphanumeric model codes (`iX1`, `xDrive20`, `xDrive30`, `eDrive20`). Root cause: AWS vocabulary requires `Phrase` to be lowercase with no numbers (spelled out in the target language), so `iX1` becomes `ix-jeden` — the phonetic gap between that and what the audio sounds like is too large without a `SoundsLike` entry. Next step: add `SoundsLike` column entries with phonetically accurate Polish spellings (e.g. `iks jeden` for `iX1`).

**Call Analytics IAM role setup:** Call Analytics requires an IAM role that `transcribe.amazonaws.com` can assume, with S3 read+write access on the bucket. Three CLI commands (no console needed):
```bash
# 1. Create the role
aws iam create-role \
  --role-name TranscribeCallAnalyticsRole \
  --assume-role-policy-document '{
    "Version": "2012-10-17",
    "Statement": [{"Effect": "Allow", "Principal": {"Service": "transcribe.amazonaws.com"}, "Action": "sts:AssumeRole"}]
  }'

# 2. Attach S3 access
aws iam put-role-policy \
  --role-name TranscribeCallAnalyticsRole \
  --policy-name S3BucketAccess \
  --policy-document '{
    "Version": "2012-10-17",
    "Statement": [{"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
    "Resource": ["arn:aws:s3:::YOUR-BUCKET", "arn:aws:s3:::YOUR-BUCKET/*"]}]
  }'

# 3. Pass the role ARN when running
AWS_TRANSCRIBE_ROLE_ARN=arn:aws:iam::ACCOUNT_ID:role/TranscribeCallAnalyticsRole \
  .venv/bin/python scripts/transcribe.py ...
```
Current account role ARN: `arn:aws:iam::025681369471:role/TranscribeCallAnalyticsRole`

**Call Analytics:** Tested 2026-03-24. **Does not support Polish** — language detection pool excludes `pl-PL`, auto-detected as `en-GB` (confidence 0.28) and produced English gibberish. Also **requires stereo (dual-channel) audio** — one channel per participant. Mono recordings attribute all audio to one participant (AGENT), making speaker separation and all derived metadata (sentiment, talk time, interruptions) meaningless. Only useful for English and a limited set of supported languages on dual-channel stereo recordings. IAM role `TranscribeCallAnalyticsRole` (ARN: `arn:aws:iam::025681369471:role/TranscribeCallAnalyticsRole`) is configured and working.

**Custom Vocabularies:** Pre-created named resources in AWS. Unlike other providers, keywords cannot be passed at job submission time — the vocabulary must exist before the job runs. To create one, prepare a TSV file with columns `Phrase`, `SoundsLike`, `IPA`, `DisplayAs`. Constraints: `Phrase` must be **lowercase** and **contain no numbers** (spell out numerals in the target language). Use `DisplayAs` for the desired output form. Upload to S3 and register:

```bash
# 1. Create TSV and upload to S3
aws s3 cp my-vocab.txt s3://flexum-transcription-benchmark/vocabularies/my-vocab.txt

# 2. Register the vocabulary
aws transcribe create-custom-vocabulary \
  --vocabulary-name my-vocab-name \
  --language-code pl-PL \
  --vocabulary-file-uri s3://flexum-transcription-benchmark/vocabularies/my-vocab.txt

# 3. Wait for READY state
aws transcribe get-custom-vocabulary --vocabulary-name my-vocab-name

# 4. Use it at run time
AWS_VOCABULARY_NAME=my-vocab-name .venv/bin/python scripts/transcribe.py ...
```

#### Configured Vocabularies

| Name | Language | S3 Path | Keywords | Linked Experiment |
|---|---|---|---|---|
| `bmw-dealership-pl` | `pl-PL` | `s3://flexum-transcription-benchmark/vocabularies/bmw-dealership-pl.txt` | `Bawaria Motors`, `Sebastian Górecki`, `iX1`, `xDrive20`, `xDrive30`, `eDrive20`, `Moje Auto`, `najem długoterminowy`, `dofinansowanie` | `2026-03-18-polish-call-recording` |

---

---

### Cohere Transcribe

> **Candidate — not yet tested**

**Status:** Not yet configured. Account needed at cohere.com. API key location TBD.
**Pricing page:** https://cohere.com/pricing
**Docs:** https://docs.cohere.com
**Blog post:** https://cohere.com/blog/transcribe
**Released:** 2026-03-26

#### Models

| Model ID | Script provider ID | Price | Notes |
|---|---|---|---|
| `cohere-transcribe-03-2026` | `cohere-transcribe` (TBD) | Free tier (rate limited); Model Vault: hour-instance pricing | Open-weight Apache 2.0; also self-hostable via HuggingFace |

#### Capabilities

| Feature | Supported | Notes |
|---|---|---|
| Languages | ✅ 14 | Polish ✅ — English, French, German, Italian, Spanish, Portuguese, Greek, Dutch, Polish, Mandarin, Japanese, Korean, Vietnamese, Arabic. **No Ukrainian.** |
| Language detection | ❓ | Not documented |
| Diarization | ❓ | Not mentioned in launch materials |
| Keywords / custom vocab | ❓ | Not mentioned in launch materials |
| Word-level timestamps | ❓ | Not documented |
| Self-hosting | ✅ | Apache 2.0; downloadable from HuggingFace — no per-minute API cost |
| Max file size | ❓ | Not documented |

#### Notes

#1 on HuggingFace Open ASR Leaderboard at launch (5.42% WER average), beating Whisper Large v3 and ElevenLabs Scribe v2. 2B-parameter Conformer-based encoder-decoder architecture. Primarily an enterprise-focused model — Cohere's main business is B2B, so API reliability should be good.

Two deployment paths: (1) Cohere API — free tier with rate limits, Model Vault for dedicated instances; (2) self-hosted via HuggingFace — eliminates per-minute cost at the expense of infra setup. Self-hosting is worth considering for high-volume Polish experiments given the open license.

**Priority for next experiment:** Polish accuracy benchmark (compare against Speechmatics and Gladia). Diarization and keyword support unknown — check docs when setting up.

---

## Capability Matrix (Quick Reference)

| Provider | Polish | Ukrainian | Diarization | Keywords | Phone calls | Real-time | Approx. price/min |
|---|---|---|---|---|---|---|---|
| OpenAI (mini/standard) | ✅ | ✅ | ❌ | ❌ | — | ❌ | $0.003–0.006 |
| OpenAI (diarize model) | ✅ | ✅ | ✅ | ❌ | — | ❌ | $0.006 |
| OpenAI (realtime-whisper) | ✅ | ✅ | ❓ | ❌ | — | ✅ only | $0.017 |
| AssemblyAI universal-2 | ✅ | ✅ | ✅ | ❌ | ✅ | ❌ | ~$0.0025 |
| AssemblyAI universal-3-pro | ❌ | ❌ | ✅ | ✅ | ✅ | ❌ | ~$0.0035 |
| Deepgram Nova-3 | ✅ | ✅ | ✅ | ✅ | ✅ | ❓ | $0.0077–0.0092 |
| Deepgram Nova-2 | ✅ | ✅ | ✅ | ✅ | ✅ | ❓ | $0.0058 |
| Gladia Solaria-1 | ✅ | ✅ | ✅ | ✅ | ✅ | ❓ | ~$0.010 |
| Speechmatics enhanced | ✅✅ | ✅✅ | ✅ | ✅ | ✅ | ❓ | $0.0083 |
| Speechmatics standard | ✅✅ | ✅✅ | ✅ | ✅ | ✅ | ❓ | $0.005 |
| ElevenLabs Scribe v2 | ✅ | ✅ | ✅ | ✅ | — | ❌ | ~$0.075 |
| Cohere Transcribe | ✅ | ❌ | ❓ | ❓ | ❓ | ❌ | free tier / self-hostable |
| AWS Transcribe (standard) | ✅ | ⚠️ | ✅ | ✅ | ✅ | ❌ | $0.024 |
| AWS Transcribe (call analytics) | ❌ | ❌ | ⚠️ stereo only | ✅ | ✅✅ | ❌ | $0.033 |

---

## Keyword Strategy

### Limits per provider

| Provider | Limit | Unit |
|---|---|---|
| AssemblyAI universal-3-pro | 1,000 | `keyterms_prompt` terms; English/major languages only |
| AssemblyAI universal-2 | ❌ | No keyword support — `word_boost` deprecated (error after 2026-05-11) |
| Speechmatics | 1,000 | entries (max 6 words each) |
| Deepgram Nova-3 | ~500 | **tokens** (character budget, not entry count) |
| Deepgram Nova-2 | no published limit | entries |
| Gladia | no published limit | quality degrades before hard limit |
| ElevenLabs | **100** | terms (hard limit) |

### Phonetic hints

Three providers accept per-term pronunciation guidance alongside the keyword itself:

| Provider | Field | Format | Notes |
|---|---|---|---|
| Speechmatics | `sounds_like` | Array of natural-spelling strings | Important for alphanumeric codes — without hints, terms like `xDrive20` are frequently missed. Use `["ex drive twenty", "x drive twenty"]`. |
| Gladia | `pronunciations` | Array of natural-spelling strings | Field is NOT called `sounds_like`. No IPA — natural spelling only. |
| AWS | `SoundsLike` | Single string in TSV vocabulary file | Effectively required for alphanumeric model codes. Run 4 of the Polish call recording experiment showed that plain vocabulary entries (lowercase spelled-out phrases) had no effect on `iX1`, `xDrive20`, `xDrive30`, `eDrive20` — only domain words (`Moje Auto`, `dofinansowanie`) improved. Without `SoundsLike`, the phonetic gap between the required spelled-out `Phrase` form and actual audio is too large to bridge. |

AssemblyAI, Deepgram, and ElevenLabs accept plain keyword strings only — no phonetic guidance.

### What to boost and what not to

Keyword boosting is designed for terms the model would not recognize from its training data. More keywords = more false positives (phonetically similar common words pulled toward boosted terms). The Gladia over-injection incident (intensity 0.7, excessive keywords) is a concrete example.

**Boost only high-collision terms:**
- Proper names: person names, company/dealership names
- Alphanumeric codes the model tokenizes poorly: `xDrive20d`, `iX1`, `M340i`, `eDrive20`
- Brand-specific jargon absent from general training corpus

**Do not boost what the model already knows:** generic vocabulary (`umowa`, `finansowanie`, `samochód`) will be transcribed correctly without boosting and adding them wastes the token budget and increases false positive risk.

For an automotive dealership use case, applying this filter typically reduces a 100+ keyword list to 20–40 high-value terms. That fits comfortably within all provider limits except ElevenLabs (100 hard cap), and stays well within Deepgram Nova-3's 500-token budget.

For experiments with genuinely large domain vocabularies, consider splitting keyword sets by call type (sales vs. service vs. finance) and only passing the relevant subset per run.

---

## Choosing Providers for an Experiment

Use this decision guide:

- **English only, diarization needed** → Deepgram, AssemblyAI, (AWS for phone calls)
- **Polish or Ukrainian** → OpenAI Whisper, Deepgram, Gladia, Speechmatics (not AssemblyAI)
- **Phone calls with analytics** → AWS Transcribe Call Analytics, Deepgram
- **Keywords / custom vocab** → Deepgram, AssemblyAI, Speechmatics, AWS (not OpenAI natively)
- **Cost-sensitive, English** → Deepgram Nova-3 or OpenAI Whisper
- **Best possible accuracy, Slavic languages** → Speechmatics (benchmark), cross-check with Gladia
- **Real-time / streaming** → OpenAI Realtime Whisper (only confirmed option; check Deepgram/Gladia/Speechmatics docs for streaming APIs — marked ❓ in matrix)

---

*Update the "Last reviewed" date and Account Status table whenever you check in on this document.*
