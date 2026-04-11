#!/usr/bin/env python3
"""
Transcription Benchmark Runner

Usage:
    python scripts/transcribe.py --experiment SLUG --provider PROVIDER_ID [options]
    python scripts/transcribe.py --experiment SLUG --all [options]

Provider IDs:
    openai-whisper-1
    assemblyai-best, assemblyai-nano
    deepgram-nova-3, deepgram-nova-2
    gladia-solaria-1
    speechmatics-enhanced, speechmatics-fast
    aws-transcribe-standard, aws-transcribe-call-analytics

Options:
    --language LANG         BCP-47 language code (e.g. en, pl, uk) or 'auto'. Default: auto
    --diarize               Enable speaker diarization (if supported by provider)
    --keywords KW [KW ...]  Custom vocabulary / keywords to boost
    --file FILE             Specific audio filename in audio/ (default: all files)
    --force                 Re-run even if transcript already exists (overwrite)

Output:
    experiments/{slug}/transcripts/{provider-id}/{stem}.raw.json   raw API response
    experiments/{slug}/transcripts/{provider-id}/{stem}.txt        plain text transcript
    experiments/{slug}/results.md                                  timing + cost log (appended)

Recovery:
    The script is idempotent. If a .txt transcript already exists for a file+provider pair,
    that combination is skipped. Run with --force to overwrite existing transcripts.
    Failures are logged to results.md so you can see what needs to be retried.
"""

import argparse
import json
import os
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent.parent

AUDIO_EXTENSIONS = {".mp3", ".mp4", ".m4a", ".wav", ".flac", ".ogg", ".webm", ".mpeg", ".mpga", ".opus"}


def audio_duration_seconds(file: Path) -> float | None:
    """Best-effort audio duration via ffprobe or wave module."""
    import subprocess
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(file)],
            capture_output=True, text=True, timeout=10,
        )
        if result.returncode == 0:
            return float(result.stdout.strip())
    except (FileNotFoundError, ValueError, subprocess.TimeoutExpired):
        pass
    if file.suffix.lower() == ".wav":
        import wave
        try:
            with wave.open(str(file)) as wf:
                return wf.getnframes() / wf.getframerate()
        except Exception:
            pass
    return None

MIMETYPES = {
    ".mp3": "audio/mpeg", ".mp4": "audio/mp4", ".m4a": "audio/mp4",
    ".wav": "audio/wav",  ".flac": "audio/flac", ".ogg": "audio/ogg",
    ".webm": "audio/webm", ".mpeg": "audio/mpeg", ".mpga": "audio/mpeg",
}


# ─────────────────────────────────────────────────────────────────────────────
# Utilities
# ─────────────────────────────────────────────────────────────────────────────

def read_key(filename: str) -> str:
    path = Path.home() / filename
    if not path.exists():
        raise FileNotFoundError(
            f"API key file not found: {path}\n"
            f"  Create it with: echo 'YOUR_KEY' > {path}"
        )
    key = path.read_text().strip()
    if not key:
        raise ValueError(f"API key file is empty: {path}")
    return key


def get_experiment(slug: str) -> Path:
    p = ROOT / "experiments" / slug
    if not p.exists():
        raise FileNotFoundError(
            f"Experiment folder not found: {p}\n"
            f"  Create it first (see README.md for the experiment template)"
        )
    return p


def get_audio_files(exp: Path, specific: str | None) -> list[Path]:
    audio_dir = exp / "audio"
    if not audio_dir.exists():
        raise FileNotFoundError(f"No audio/ folder in experiment: {exp}")
    if specific:
        f = audio_dir / specific
        if not f.exists():
            raise FileNotFoundError(f"Audio file not found: {f}")
        return [f]
    files = [f for f in sorted(audio_dir.iterdir()) if f.suffix.lower() in AUDIO_EXTENSIONS]
    if not files:
        raise FileNotFoundError(f"No supported audio files found in {audio_dir}")
    return files


def transcripts_dir(exp: Path, run: str | None, provider_id: str) -> Path:
    if run:
        return exp / "transcripts" / run / provider_id
    return exp / "transcripts" / provider_id


def transcript_exists(exp: Path, run: str | None, provider_id: str, audio_file: Path) -> bool:
    return (transcripts_dir(exp, run, provider_id) / f"{audio_file.stem}.txt").exists()


def append_results(exp: Path, run: str | None, audio_file: Path, provider_id: str, status: str, elapsed_s: float | None, cost_estimate: float | None):
    results_file = exp / "results.md"
    if not results_file.exists():
        results_file.write_text(
            "# Results\n\n"
            "| File | Provider | Run | Status | Wall time | Est. cost | Timestamp |\n"
            "|---|---|---|---|---|---|---|\n"
        )
    cost_str = f"${cost_estimate:.4f}" if cost_estimate is not None else "—"
    time_str = f"{elapsed_s:.1f}s" if elapsed_s is not None else "—"
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    run_str = run or "—"
    with results_file.open("a") as f:
        f.write(f"| {audio_file.name} | {provider_id} | {run_str} | {status} | {time_str} | {cost_str} | {ts} |\n")


def save_outputs(
    exp: Path,
    run: str | None,
    provider_id: str,
    audio_file: Path,
    raw: dict,
    text: str,
    elapsed_s: float,
    cost_estimate: float | None,
):
    out_dir = transcripts_dir(exp, run, provider_id)
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = audio_file.stem
    (out_dir / f"{stem}.raw.json").write_text(json.dumps(raw, indent=2, ensure_ascii=False, default=str))
    (out_dir / f"{stem}.txt").write_text(text.strip())

    append_results(exp, run, audio_file, provider_id, "✓ ok", elapsed_s, cost_estimate)
    cost_str = f"${cost_estimate:.4f}" if cost_estimate is not None else "—"
    print(f"  Saved → {out_dir.relative_to(ROOT)}/{stem}.txt  ({elapsed_s:.1f}s, {cost_str})")


# ─────────────────────────────────────────────────────────────────────────────
# Provider: OpenAI Whisper
# ─────────────────────────────────────────────────────────────────────────────

def transcribe_openai(file: Path, language: str | None, diarize: bool, keywords: list[str], model: str = "whisper-1") -> tuple[dict, str, float | None]:
    try:
        from openai import OpenAI
    except ImportError:
        sys.exit("Missing dependency — install with: pip install openai")

    client = OpenAI(api_key=read_key(".openai_key"))

    is_whisper = model == "whisper-1"
    is_diarize_model = model == "gpt-4o-transcribe-diarize"

    if diarize and not is_diarize_model:
        print(f"  ⚠  {model} has no native diarization — speaker labels will be absent")

    kwargs: dict = dict(model=model)

    if is_whisper:
        # whisper-1 supports verbose_json with granular timestamps
        kwargs["response_format"] = "verbose_json"
        kwargs["timestamp_granularities"] = ["word", "segment"]
    else:
        # gpt-4o models only support json or text
        kwargs["response_format"] = "json"

    if language and language != "auto":
        kwargs["language"] = language
    if keywords and not is_diarize_model:
        # prompt hinting not supported on diarize model
        kwargs["prompt"] = ", ".join(keywords)
    if is_diarize_model:
        # required for audio >30s on the diarize model
        kwargs["chunking_strategy"] = "auto"

    with file.open("rb") as f:
        response = client.audio.transcriptions.create(file=f, **kwargs)

    raw = response.model_dump()

    if is_diarize_model and hasattr(response, "utterances") and response.utterances:
        text = "\n".join(f"[Speaker {u.speaker}] {u.text}" for u in response.utterances)
    else:
        text = response.text

    duration_s = raw.get("duration") or audio_duration_seconds(file) or 0
    duration_min = duration_s / 60
    rate = 0.003 if model == "gpt-4o-mini-transcribe" else 0.006
    cost = duration_min * rate

    return raw, text, cost


# ─────────────────────────────────────────────────────────────────────────────
# Provider: AssemblyAI
# ─────────────────────────────────────────────────────────────────────────────

def transcribe_assemblyai(file: Path, language: str | None, diarize: bool, keywords: list[str], model: str = "universal-2") -> tuple[dict, str, float | None]:
    """
    model: API model name — one of: universal-3-pro, universal-2
      universal-3-pro = best English accuracy, promptable; EN/ES/FR/DE/IT/PT only (no Polish/Ukrainian)
      universal-2     = 99+ languages incl. Polish and Ukrainian; good accuracy
    """
    try:
        import assemblyai as aai
    except ImportError:
        sys.exit("Missing dependency — install with: pip install assemblyai")

    aai.settings.api_key = read_key(".assemblyai_key")

    # universal-3-pro only supports 6 languages
    pro_languages = {"en", "es", "fr", "de", "it", "pt"}
    if model == "universal-3-pro" and language and language != "auto" and language not in pro_languages:
        print(f"  ⚠  universal-3-pro does not support '{language}' — use assemblyai-universal-2 instead")

    lang_code = language if (language and language != "auto") else None

    config_kwargs: dict = dict(
        speech_models=[model],
        speaker_labels=diarize,
        language_code=lang_code,
        language_detection=(lang_code is None),
    )
    if keywords:
        if model == "universal-3-pro":
            config_kwargs["keyterms_prompt"] = [kw[0] if isinstance(kw, tuple) else kw for kw in keywords[:100]]
        else:
            # word_boost deprecated by AssemblyAI (2026-04-11) — has no effect and errors after 2026-05-11.
            # keyterms_prompt is Universal-3 Pro only. Universal-2 has no keyword support path.
            print("  ⚠  AssemblyAI Universal-2 does not support keyword boosting (word_boost deprecated; keyterms_prompt is Universal-3 Pro only) — keywords ignored")

    config = aai.TranscriptionConfig(**config_kwargs)

    print(f"  Transcribing via AssemblyAI ({model})...", end="", flush=True)
    transcript = aai.Transcriber(config=config).transcribe(str(file))
    print(" done")

    if transcript.status == aai.TranscriptStatus.error:
        raise RuntimeError(f"AssemblyAI transcription failed: {transcript.error}")

    raw = transcript.json_response

    if diarize and transcript.utterances:
        text = "\n".join(f"[Speaker {u.speaker}] {u.text}" for u in transcript.utterances)
    else:
        text = transcript.text or ""

    # Pricing per hour (converted to per min); diarization is an addon:
    # universal-3-pro: $0.21/hr; universal-2: $0.15/hr; diarize: +$0.02/hr
    base_rates = {"universal-3-pro": 0.21, "universal-2": 0.15}
    diarize_addon = 0.02 if diarize else 0
    rate_per_min = (base_rates.get(model, 0.15) + diarize_addon) / 60
    duration_min = (transcript.audio_duration or 0) / 60
    cost = duration_min * rate_per_min

    return raw, text, cost


# ─────────────────────────────────────────────────────────────────────────────
# Provider: Deepgram
# ─────────────────────────────────────────────────────────────────────────────

def transcribe_deepgram(file: Path, language: str | None, diarize: bool, keywords: list[str], model: str = "nova-3") -> tuple[dict, str, float | None]:
    """
    model: nova-3, nova-2
    Nova-3 uses `keyterm` for keyword boosting; Nova-2 uses `keywords`. Different pricing:
      nova-3 monolingual (language specified): $0.0077/min
      nova-3 multilingual (auto-detect):       $0.0092/min
      nova-2:                                  $0.0058/min
    SDK v6: no PrerecordedOptions class — params passed directly to transcribe_file().
    """
    try:
        from deepgram import DeepgramClient
    except ImportError:
        sys.exit("Missing dependency — install with: pip install deepgram-sdk")

    client = DeepgramClient(api_key=read_key(".deepgram_key"))

    detect_language = not (language and language != "auto")
    is_nova3 = model.startswith("nova-3")

    call_kwargs: dict = dict(
        model=model,
        language=language if not detect_language else None,
        detect_language=detect_language,
        diarize=diarize,
        punctuate=True,
        utterances=diarize,
        smart_format=True,
    )
    if keywords:
        if is_nova3:
            call_kwargs["keyterm"] = keywords   # Nova-3 uses keyterm
        else:
            call_kwargs["keywords"] = keywords  # Nova-2 and older use keywords

    print(f"  Transcribing via Deepgram {model}...", end="", flush=True)
    audio_bytes = file.read_bytes()
    response = client.listen.v1.media.transcribe_file(request=audio_bytes, **call_kwargs)
    print(" done")

    raw = response.dict()
    channel = raw["results"]["channels"][0]["alternatives"][0]

    if diarize and raw["results"].get("utterances"):
        text = "\n".join(
            f"[Speaker {u['speaker']}] {u['transcript']}"
            for u in raw["results"]["utterances"]
        )
    else:
        text = channel.get("transcript", "")

    duration_min = raw["metadata"]["duration"] / 60
    if model == "nova-2":
        rate = 0.0058
    elif is_nova3 and detect_language:
        rate = 0.0092
    else:
        rate = 0.0077
    cost = duration_min * rate

    return raw, text, cost


# ─────────────────────────────────────────────────────────────────────────────
# Provider: Gladia
# ─────────────────────────────────────────────────────────────────────────────

def transcribe_gladia(file: Path, language: str | None, diarize: bool, keywords: list[str]) -> tuple[dict, str, float | None]:
    try:
        import requests
    except ImportError:
        sys.exit("Missing dependency — install with: pip install requests")

    key = read_key(".gladia_key")
    headers = {"x-gladia-key": key}

    # 1. Upload audio
    print("  Uploading to Gladia...", end="", flush=True)
    with file.open("rb") as f:
        upload = requests.post(
            "https://api.gladia.io/v2/upload",
            headers=headers,
            files={"audio": (file.name, f, MIMETYPES.get(file.suffix.lower(), "audio/mpeg"))},
            timeout=120,
        )
    upload.raise_for_status()
    audio_url = upload.json()["audio_url"]
    print(" done")

    # 2. Submit transcription job
    payload: dict = {
        "audio_url": audio_url,
        "diarization": diarize,
        "sentences": True,
    }
    if language and language != "auto":
        payload["language_config"] = {"languages": [language], "code_switching": False}
    if keywords:
        payload["custom_vocabulary"] = True
        payload["custom_vocabulary_config"] = {
            # intensity 0.4: conservative — docs warn of false positives above 0.5.
            # Pass keywords as {"value": kw} plain strings; pass tuples (kw, [pronunciations])
            # for phonetic hints (natural spelling, not IPA — e.g. "ex drive twenty").
            "vocabulary": [
                {"value": kw[0], "pronunciations": kw[1], "intensity": 0.4}
                if isinstance(kw, tuple) else {"value": kw, "intensity": 0.4}
                for kw in keywords
            ],
            "default_intensity": 0.4,
        }

    submit = requests.post(
        "https://api.gladia.io/v2/pre-recorded",
        headers={**headers, "Content-Type": "application/json"},
        json=payload,
        timeout=30,
    )
    submit.raise_for_status()
    result_url = submit.json()["result_url"]

    # 3. Poll
    print("  Gladia processing", end="", flush=True)
    while True:
        poll = requests.get(result_url, headers=headers, timeout=30)
        poll.raise_for_status()
        data = poll.json()
        status = data.get("status")
        if status == "done":
            print(" done")
            break
        if status == "error":
            raise RuntimeError(f"Gladia error: {data}")
        print(".", end="", flush=True)
        time.sleep(3)

    raw = data
    transcription = raw["result"]["transcription"]

    if diarize and transcription.get("utterances"):
        text = "\n".join(
            f"[Speaker {u.get('speaker', '?')}] {u['text']}"
            for u in transcription["utterances"]
        )
    else:
        text = transcription.get("full_transcript", "")

    duration_min = raw["result"]["metadata"].get("audio_duration", 0) / 60
    cost = duration_min * 0.010167  # $0.61/hr = ~$0.010167/min

    return raw, text, cost


# ─────────────────────────────────────────────────────────────────────────────
# Provider: Speechmatics
# ─────────────────────────────────────────────────────────────────────────────

def transcribe_speechmatics(file: Path, language: str | None, diarize: bool, keywords: list[str], model: str = "enhanced") -> tuple[dict, str, float | None]:
    """
    model: enhanced ($0.0083/min) or standard ($0.005/min)
    Package: speechmatics-batch (async SDK); run synchronously via asyncio.run()
    Free tier: 480 min/month
    """
    import asyncio
    import dataclasses
    try:
        from speechmatics.batch import AsyncClient, TranscriptionConfig
    except ImportError:
        sys.exit("Missing dependency — install with: pip install speechmatics-batch")

    key = read_key(".speechmatics_key")
    lang = language if (language and language != "auto") else "en"  # no true auto-detect; default to en

    if language == "auto" or not language:
        print("  ⚠  Speechmatics requires an explicit language code — defaulting to 'en'. Pass --language to override.")

    config = TranscriptionConfig(
        language=lang,
        operating_point=model,
        diarization="speaker" if diarize else None,
        # keywords may be plain strings or (term, [sounds_like]) tuples
        additional_vocab=[
            {"content": kw[0], "sounds_like": kw[1]} if isinstance(kw, tuple) else {"content": kw}
            for kw in keywords
        ] if keywords else None,
    )

    print(f"  Transcribing via Speechmatics ({model}, lang={lang})...", end="", flush=True)

    async def _run():
        async with AsyncClient(api_key=key) as client:
            return await client.transcribe(audio_file=str(file), transcription_config=config)

    transcript = asyncio.run(_run())
    print(" done")

    # transcript_text handles diarization automatically ("SPEAKER X: ..." format)
    text = transcript.transcript_text

    # Serialize to dict for raw JSON storage
    raw = dataclasses.asdict(transcript)

    duration_min = (audio_duration_seconds(file) or 0) / 60
    rate = 0.0083 if model == "enhanced" else 0.005
    cost = duration_min * rate

    return raw, text, cost


# ─────────────────────────────────────────────────────────────────────────────
# Provider: ElevenLabs Scribe
# ─────────────────────────────────────────────────────────────────────────────

def transcribe_elevenlabs(file: Path, language: str | None, diarize: bool, keywords: list[str], model: str = "scribe_v2") -> tuple[dict, str, float | None]:
    """
    model: scribe_v2 (current) or scribe_v1 (legacy)
    Pricing: ~$0.075/min (Starter overage $4.50/hr); 750 min/month included on Starter plan.
    Note: Pydantic v1 compatibility warning on Python 3.14 is cosmetic — SDK still works.
    """
    try:
        from elevenlabs.client import ElevenLabs
    except ImportError:
        sys.exit("Missing dependency — install with: pip install elevenlabs")

    client = ElevenLabs(api_key=read_key(".elevenlabs_key"))

    lang = language if (language and language != "auto") else None

    call_kwargs: dict = dict(
        model_id=model,
        timestamps_granularity="word",
        diarize=diarize,
    )
    if lang:
        call_kwargs["language_code"] = lang
    if keywords:
        call_kwargs["keyterms"] = keywords[:100]

    print(f"  Transcribing via ElevenLabs {model}...", end="", flush=True)
    with file.open("rb") as f:
        response = client.speech_to_text.convert(file=f, **call_kwargs)
    print(" done")

    # Serialize response — it's a Pydantic model
    try:
        raw = response.dict()
    except Exception:
        raw = {"text": getattr(response, "text", ""), "words": []}

    # Extract text — response has a flat `words` array at top level, each word has speaker_id
    words = raw.get("words") or []
    if diarize and words:
        lines: list[str] = []
        current_speaker: str | None = None
        current_words: list[str] = []
        for word in words:
            if word.get("type") == "spacing":
                continue
            speaker = word.get("speaker_id") or "?"
            word_text = word.get("text", "")
            if speaker != current_speaker:
                if current_words:
                    lines.append(f"[Speaker {current_speaker}] {' '.join(current_words)}")
                current_speaker = speaker
                current_words = [word_text]
            else:
                current_words.append(word_text)
        if current_words:
            lines.append(f"[Speaker {current_speaker}] {' '.join(current_words)}")
        text = "\n".join(lines)
    else:
        text = raw.get("text") or ""

    duration_min = (audio_duration_seconds(file) or 0) / 60
    cost = duration_min * 0.075  # $4.50/hr overage on Starter = $0.075/min

    return raw, text, cost


# ─────────────────────────────────────────────────────────────────────────────
# Provider: AWS Transcribe
# ─────────────────────────────────────────────────────────────────────────────

def transcribe_aws(file: Path, language: str | None, diarize: bool, keywords: list[str], mode: str = "standard") -> tuple[dict, str, float | None]:
    """
    Requires:
      - AWS credentials configured (~/.aws/credentials or env vars)
      - AWS_TRANSCRIBE_BUCKET env var pointing to an existing S3 bucket
      - For Call Analytics: AWS_TRANSCRIBE_ROLE_ARN env var (IAM role with Transcribe + S3 access)
    """
    try:
        import boto3
        import botocore
    except ImportError:
        sys.exit("Missing dependency — install with: pip install boto3")

    import uuid

    bucket = os.environ.get("AWS_TRANSCRIBE_BUCKET", "flexum-transcription-benchmark")
    if not bucket:
        raise RuntimeError(
            "AWS_TRANSCRIBE_BUCKET environment variable not set.\n"
            "  export AWS_TRANSCRIBE_BUCKET=your-s3-bucket-name"
        )

    region = os.environ.get("AWS_DEFAULT_REGION", "us-east-1")
    s3 = boto3.client("s3", region_name=region)
    transcribe_client = boto3.client("transcribe", region_name=region)

    # Upload to S3
    s3_key = f"transcription-benchmark/{uuid.uuid4().hex}/{file.name}"
    print(f"  Uploading to s3://{bucket}/{s3_key}...", end="", flush=True)
    s3.upload_file(str(file), bucket, s3_key)
    print(" done")
    audio_uri = f"s3://{bucket}/{s3_key}"

    job_name = f"bench-{uuid.uuid4().hex[:12]}"
    # AWS requires full locale codes (e.g. pl-PL, not pl)
    _aws_lang_map = {
        "pl": "pl-PL", "uk": "uk-UA", "en": "en-US", "de": "de-DE",
        "fr": "fr-FR", "es": "es-ES", "it": "it-IT", "ru": "ru-RU",
        "pt": "pt-PT", "nl": "nl-NL", "ja": "ja-JP", "ko": "ko-KR",
        "zh": "zh-CN",
    }
    raw_lang = language if (language and language != "auto") else "en"
    lang_code = _aws_lang_map.get(raw_lang, raw_lang)

    try:
        if mode == "call-analytics":
            role_arn = os.environ.get("AWS_TRANSCRIBE_ROLE_ARN", "")
            if not role_arn:
                raise RuntimeError(
                    "AWS_TRANSCRIBE_ROLE_ARN env var required for Call Analytics mode.\n"
                    "  export AWS_TRANSCRIBE_ROLE_ARN=arn:aws:iam::ACCOUNT:role/ROLE"
                )
            transcribe_client.start_call_analytics_job(
                CallAnalyticsJobName=job_name,
                Media={"MediaFileUri": audio_uri},
                DataAccessRoleArn=role_arn,
                ChannelDefinitions=[
                    {"ChannelId": 0, "ParticipantRole": "AGENT"},
                    {"ChannelId": 1, "ParticipantRole": "CUSTOMER"},
                ],
            )
            print(f"  AWS Call Analytics job {job_name}, polling", end="", flush=True)
            while True:
                job = transcribe_client.get_call_analytics_job(CallAnalyticsJobName=job_name)
                status = job["CallAnalyticsJob"]["CallAnalyticsJobStatus"]
                if status == "COMPLETED":
                    print(" done")
                    break
                if status == "FAILED":
                    raise RuntimeError(f"AWS Call Analytics job failed: {job['CallAnalyticsJob'].get('FailureReason')}")
                print(".", end="", flush=True)
                time.sleep(5)
            transcript_uri = job["CallAnalyticsJob"]["Transcript"]["TranscriptFileUri"]
        else:
            kwargs: dict = dict(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": audio_uri},
                MediaFormat=file.suffix.lstrip(".").lower().replace("m4a", "mp4"),
                LanguageCode=lang_code,
            )
            settings: dict = {}
            if diarize:
                settings.update({"ShowSpeakerLabels": True, "MaxSpeakerLabels": 10})
            vocab_name = os.environ.get("AWS_VOCABULARY_NAME", "")
            if vocab_name:
                settings["VocabularyName"] = vocab_name
                print(f"  Using custom vocabulary: {vocab_name}")
            elif keywords:
                print("  ⚠  AWS keyword boosting requires a pre-created custom vocabulary — pass its name via AWS_VOCABULARY_NAME env var")
            if settings:
                kwargs["Settings"] = settings

            transcribe_client.start_transcription_job(**kwargs)
            print(f"  AWS Transcribe job {job_name}, polling", end="", flush=True)
            while True:
                job = transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
                status = job["TranscriptionJob"]["TranscriptionJobStatus"]
                if status == "COMPLETED":
                    print(" done")
                    break
                if status == "FAILED":
                    raise RuntimeError(f"AWS Transcribe job failed: {job['TranscriptionJob'].get('FailureReason')}")
                print(".", end="", flush=True)
                time.sleep(5)
            transcript_uri = job["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]

        # Fetch JSON result
        with urllib.request.urlopen(transcript_uri) as resp:
            raw = json.loads(resp.read())

        text = extract_text_from_raw(f"aws-transcribe-{mode}", raw, diarize)

        # Cost estimate
        rate = 0.033 if mode == "call-analytics" else 0.024  # $/min — verify at aws.amazon.com/transcribe/pricing
        duration_s = audio_duration_seconds(file) or 0
        cost = (duration_s / 60) * rate if duration_s else None

    finally:
        # Always clean up S3 object
        try:
            s3.delete_object(Bucket=bucket, Key=s3_key)
        except Exception:
            pass

    return raw, text, cost


# ─────────────────────────────────────────────────────────────────────────────
# Text extraction (shared between live transcription and --reparse)
# ─────────────────────────────────────────────────────────────────────────────

def extract_text_from_raw(provider_id: str, raw: dict, diarize: bool) -> str:
    """Convert a saved .raw.json back to a .txt without any API calls."""

    if provider_id.startswith("openai-"):
        is_diarize = "diarize" in provider_id
        if is_diarize and raw.get("utterances"):
            return "\n".join(f"[Speaker {u['speaker']}] {u['text']}" for u in raw["utterances"])
        return raw.get("text", "")

    if provider_id.startswith("assemblyai-"):
        if diarize and raw.get("utterances"):
            return "\n".join(f"[Speaker {u['speaker']}] {u['text']}" for u in raw["utterances"])
        return raw.get("text") or ""

    if provider_id.startswith("deepgram-"):
        channel = raw.get("results", {}).get("channels", [{}])[0].get("alternatives", [{}])[0]
        if diarize and raw.get("results", {}).get("utterances"):
            return "\n".join(
                f"[Speaker {u['speaker']}] {u['transcript']}"
                for u in raw["results"]["utterances"]
            )
        return channel.get("transcript", "")

    if provider_id.startswith("gladia-"):
        transcription = raw.get("result", {}).get("transcription", {})
        if diarize and transcription.get("utterances"):
            return "\n".join(
                f"[Speaker {u.get('speaker', '?')}] {u['text']}"
                for u in transcription["utterances"]
            )
        return transcription.get("full_transcript", "")

    if provider_id.startswith("speechmatics-"):
        # Raw is the Speechmatics API JSON: results is a list of word-level items
        items = raw.get("results", [])
        if diarize:
            lines: list[str] = []
            current_speaker: str | None = None
            current_words: list[str] = []
            for item in items:
                alt = (item.get("alternatives") or [{}])[0]
                content = alt.get("content", "")
                speaker = alt.get("speaker", "UU")
                if item.get("type") == "punctuation":
                    if current_words:
                        current_words[-1] += content
                else:
                    if speaker != current_speaker:
                        if current_words:
                            lines.append(f"SPEAKER {current_speaker}: {' '.join(current_words)}")
                        current_speaker = speaker
                        current_words = [content]
                    else:
                        current_words.append(content)
            if current_words and current_speaker:
                lines.append(f"SPEAKER {current_speaker}: {' '.join(current_words)}")
            return "\n".join(lines)
        words = [
            (item.get("alternatives") or [{}])[0].get("content", "")
            for item in items
            if (item.get("alternatives") or [{}])[0].get("content")
        ]
        return " ".join(words)

    if provider_id.startswith("elevenlabs-"):
        words = raw.get("words") or []
        if diarize and words:
            lines: list[str] = []
            current_speaker: str | None = None
            current_words: list[str] = []
            for word in words:
                if word.get("type") == "spacing":
                    continue
                speaker = word.get("speaker_id") or "?"
                word_text = word.get("text", "")
                if speaker != current_speaker:
                    if current_words:
                        lines.append(f"[Speaker {current_speaker}] {' '.join(current_words)}")
                    current_speaker = speaker
                    current_words = [word_text]
                else:
                    current_words.append(word_text)
            if current_words:
                lines.append(f"[Speaker {current_speaker}] {' '.join(current_words)}")
            return "\n".join(lines)
        return raw.get("text") or ""

    if provider_id.startswith("aws-transcribe-"):
        if "call-analytics" in provider_id:
            return "\n".join(
                f"[{item.get('ParticipantRole', '?')}] {item.get('Content', '')}"
                for item in raw.get("Transcript", [])
                if item.get("Content")
            )
        results_data = raw.get("results", {})
        speaker_labels = results_data.get("speaker_labels")
        if diarize and speaker_labels:
            time_to_speaker: dict[str, str] = {}
            for seg in speaker_labels.get("segments", []):
                for item in seg.get("items", []):
                    if "start_time" in item:
                        time_to_speaker[item["start_time"]] = seg["speaker_label"]
            lines: list[str] = []
            current_speaker: str | None = None
            current_words: list[str] = []
            for item in results_data.get("items", []):
                content = (item.get("alternatives") or [{}])[0].get("content", "")
                if item.get("type") == "punctuation":
                    if current_words:
                        current_words[-1] += content
                else:
                    speaker = time_to_speaker.get(item.get("start_time", ""), current_speaker or "spk_?")
                    if speaker != current_speaker:
                        if current_words:
                            label = current_speaker.replace("spk_", "Speaker ").replace("Speaker 0", "Speaker A").replace("Speaker 1", "Speaker B")
                            lines.append(f"[{label}] {' '.join(current_words)}")
                        current_speaker = speaker
                        current_words = [content]
                    else:
                        current_words.append(content)
            if current_words and current_speaker:
                label = current_speaker.replace("spk_", "Speaker ").replace("Speaker 0", "Speaker A").replace("Speaker 1", "Speaker B")
                lines.append(f"[{label}] {' '.join(current_words)}")
            return "\n".join(lines)
        transcripts = results_data.get("transcripts", [])
        return transcripts[0]["transcript"] if transcripts else ""

    return ""


# ─────────────────────────────────────────────────────────────────────────────
# Provider registry
# ─────────────────────────────────────────────────────────────────────────────

PROVIDERS: dict = {
    "openai-whisper-1":               lambda f, l, d, k: transcribe_openai(f, l, d, k, "whisper-1"),
    "openai-gpt4o-transcribe":        lambda f, l, d, k: transcribe_openai(f, l, d, k, "gpt-4o-transcribe"),
    "openai-gpt4o-mini-transcribe":   lambda f, l, d, k: transcribe_openai(f, l, d, k, "gpt-4o-mini-transcribe"),
    "openai-gpt4o-transcribe-diarize":lambda f, l, d, k: transcribe_openai(f, l, d, k, "gpt-4o-transcribe-diarize"),
    "assemblyai-universal-3-pro":     lambda f, l, d, k: transcribe_assemblyai(f, l, d, k, "universal-3-pro"),
    "assemblyai-universal-2":         lambda f, l, d, k: transcribe_assemblyai(f, l, d, k, "universal-2"),
    "deepgram-nova-3":                lambda f, l, d, k: transcribe_deepgram(f, l, d, k, "nova-3"),
    "deepgram-nova-3-multi":          lambda f, l, d, k: transcribe_deepgram(f, l, d, k, "nova-3"),  # forces auto-detect
    "deepgram-nova-2":                lambda f, l, d, k: transcribe_deepgram(f, l, d, k, "nova-2"),
    "gladia-solaria-1":               lambda f, l, d, k: transcribe_gladia(f, l, d, k),
    "elevenlabs-scribe-v2":           lambda f, l, d, k: transcribe_elevenlabs(f, l, d, k, "scribe_v2"),
    "elevenlabs-scribe-v1":           lambda f, l, d, k: transcribe_elevenlabs(f, l, d, k, "scribe_v1"),
    "speechmatics-enhanced":          lambda f, l, d, k: transcribe_speechmatics(f, l, d, k, "enhanced"),
    "speechmatics-standard":          lambda f, l, d, k: transcribe_speechmatics(f, l, d, k, "standard"),
    "aws-transcribe-standard":        lambda f, l, d, k: transcribe_aws(f, l, d, k, "standard"),
    "aws-transcribe-call-analytics":  lambda f, l, d, k: transcribe_aws(f, l, d, k, "call-analytics"),
}


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Transcription Benchmark Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"Provider IDs:\n  " + "\n  ".join(PROVIDERS),
    )
    parser.add_argument("--experiment", "-e", required=True,
                        help="Experiment slug (folder name under experiments/)")
    parser.add_argument("--provider", "-p",
                        help="Provider ID to use")
    parser.add_argument("--all", dest="all_providers", action="store_true",
                        help="Run all providers")
    parser.add_argument("--language", "-l", default="auto",
                        help="Language code (e.g. en, pl, uk) or 'auto' (default: auto)")
    parser.add_argument("--diarize", action="store_true",
                        help="Enable speaker diarization")
    parser.add_argument("--keywords", nargs="+", default=[],
                        help="Keywords / vocabulary to boost (space-separated)")
    parser.add_argument("--file", "-f",
                        help="Specific audio filename in audio/ (default: all files)")
    parser.add_argument("--run", "-r",
                        help="Run name — transcripts saved under transcripts/{run}/{provider}/ to preserve previous results")
    parser.add_argument("--force", action="store_true",
                        help="Re-run even if transcript already exists (overwrite)")
    parser.add_argument("--reparse", action="store_true",
                        help="Re-extract .txt from saved .raw.json files — no API calls, no cost")

    args = parser.parse_args()

    if not args.provider and not args.all_providers:
        parser.error("Specify --provider PROVIDER_ID or --all")

    providers_to_run = list(PROVIDERS) if args.all_providers else [args.provider]

    for pid in providers_to_run:
        if pid not in PROVIDERS:
            sys.exit(f"Unknown provider: {pid}\nAvailable: {', '.join(PROVIDERS)}")

    exp = get_experiment(args.experiment)
    files = get_audio_files(exp, args.file)

    print(f"\nExperiment : {args.experiment}")
    print(f"Providers  : {', '.join(providers_to_run)}")
    print(f"Files      : {len(files)} audio file(s)")
    print(f"Language   : {args.language}")
    print(f"Diarize    : {args.diarize}")
    print(f"Keywords   : {args.keywords or '—'}")
    print(f"Run        : {args.run or '— (default)'}\n")

    if args.reparse:
        for pid in providers_to_run:
            print(f"── {pid} {'─' * max(0, 50 - len(pid))}")
            out_dir = transcripts_dir(exp, args.run, pid)
            for f in files:
                raw_path = out_dir / f"{f.stem}.raw.json"
                txt_path = out_dir / f"{f.stem}.txt"
                if not raw_path.exists():
                    print(f"  {f.name}: no raw.json at {raw_path} — skipping")
                    continue
                raw = json.loads(raw_path.read_text())
                text = extract_text_from_raw(pid, raw, args.diarize)
                txt_path.write_text(text)
                print(f"  {f.name}: reparsed → {txt_path}")
        return

    failed: list[str] = []

    for pid in providers_to_run:
        print(f"── {pid} {'─' * max(0, 50 - len(pid))}")
        for f in files:
            # Idempotency: skip if transcript already exists (unless --force)
            if not args.force and transcript_exists(exp, args.run, pid, f):
                print(f"  Skipped (already done): {f.name}  — use --force to overwrite")
                continue

            print(f"  {f.name}")
            t0 = time.time()
            try:
                raw, text, cost = PROVIDERS[pid](f, args.language, args.diarize, args.keywords)
                elapsed = time.time() - t0
                save_outputs(exp, args.run, pid, f, raw, text, elapsed, cost)
            except Exception as err:
                elapsed = time.time() - t0
                label = f"✗ {type(err).__name__}"
                print(f"  {label}: {err}")
                append_results(exp, args.run, f, pid, label, elapsed, None)
                failed.append(f"{pid} / {f.name}")
                if not args.all_providers:
                    # Single-provider mode: raise so the user sees the full traceback
                    raise

    if failed:
        print(f"\n{'─' * 52}")
        print(f"  {len(failed)} failed (logged to results.md):")
        for entry in failed:
            print(f"    ✗ {entry}")
        print("  Fix the issue and re-run — completed transcripts will be skipped automatically.")


if __name__ == "__main__":
    main()
