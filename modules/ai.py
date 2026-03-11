from __future__ import annotations
import requests
from PIL import Image
import io
import wave
import base64

import asyncio
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger
from openai import OpenAI

from utils.perle_utils import Task
import subprocess

AnswersDB = Dict[str, Dict[str, str]]  # {project_id: {subtask_id: answer}}

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")
_LEADING_ENUM = re.compile(r"^\s*\d+\s*[\)\.\-:]\s*")  # "4) ", "4. ", "4 - ", "4: "


# -------------------------
# Storage (answers.json)
# -------------------------
def load_answers(path: str | Path) -> AnswersDB:
    p = Path(path)
    if not p.exists():
        return {}
    with p.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_answers_atomic(path: str | Path, data: AnswersDB) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp:
            json.dump(data, tmp, ensure_ascii=False, indent=2, sort_keys=True)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_name, p)  # atomic replace [web:88]
    finally:
        try:
            os.remove(tmp_name)
        except FileNotFoundError:
            pass


# -------------------------
# Task extractors
# -------------------------
def _subtask0(task: Task) -> dict[str, Any] | None:
    subtasks = (task.task.answers or {}).get("subtask") or []
    return subtasks[0] if subtasks else None


def get_subtask_id(task: Task) -> str:
    sub = _subtask0(task) or {}
    return (sub.get("id") or "").strip()


def get_subtask_question(task: Task) -> str:
    sub = _subtask0(task) or {}
    return (sub.get("question") or "").strip()


def get_options(task: Task) -> Optional[list[str]]:
    sub = _subtask0(task) or {}
    options = sub.get("answers")
    return list(options) if isinstance(options, list) else None


def extract_existing_answer(task: Task, subtask_id: str) -> Optional[str]:
    if not task.answer or not subtask_id:
        return None

    v = task.answer.get(subtask_id)
    if isinstance(v, str):
        return v.strip()

    if isinstance(v, dict):
        inner = v.get(subtask_id)
        if isinstance(inner, str):
            return inner.strip()
        for vv in v.values():
            if isinstance(vv, str):
                return vv.strip()

    return None


def extract_wrong_answer(task: Task, subtask_id: str) -> Optional[str]:
    if task.is_correct is False:
        return extract_existing_answer(task, subtask_id)
    return None


# -------------------------
# LLM helpers
# -------------------------
def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split((text or "").strip()) if s.strip()]


def _call_json_or_text(client: OpenAI, model: str, system: str, user: str) -> str:
    """
    1) Try JSON mode via response_format json_object.
    2) Fallback to plain text if provider/model doesn't support response_format. [web:130][web:128]
    """
    try:
        resp = client.chat.completions.create(
            model=model,
            response_format={"type": "json_object"},  # JSON mode
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""
    except Exception:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return (resp.choices[0].message.content or "").strip()


def _parse_answer(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
            return (data.get("answer") or "").strip()
        except Exception:
            return ""
    return raw


def _safe_slug(s: str, max_len: int = 60) -> str:
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", (s or "").strip())
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s[:max_len] or "audio"


def _extract_tone_block(desc: str) -> str:
    """
    Берём только кусок про тон/доставку, выкидываем UI-инструкции типа 'Select and submit...'.
    Если ничего не нашли — вернём пусто (тогда requirements можно не добавлять).
    """
    d = (desc or "").strip()
    if not d:
        return ""

    # Нормализуем маркеры, чтобы не засорять промпт
    d = d.replace("**", "")
    d = d.replace("●", "-")

    # Частые хвосты, которые нельзя "случайно озвучить"
    d = re.sub(r"(?is)\n\s*Select and submit.*$", "", d).strip()

    # Попробуем вытащить блок "Required Emotional Tone" до "Recording Requirements"
    m = re.search(r"(?is)Required Emotional Tone.*?(?=Recording Requirements|$)", d)
    if m:
        return m.group(0).strip()

    # Если нет — вытащим хотя бы строки, где упоминаются tone/emotion/pace
    lines = []
    for line in d.splitlines():
        s = line.strip()
        if not s:
            continue
        low = s.lower()
        if any(k in low for k in ["tone", "emotion", "emotional", "pace", "pacing", "emphasis", "natural", "shout", "yell", "theatr"]):
            lines.append(s)
    return "\n".join(lines[:12]).strip()


def _clip_bbox(x: int, y: int, w: int, h: int, W: int, H: int) -> tuple[int, int, int, int]:
    x = max(0, min(x, W - 1))
    y = max(0, min(y, H - 1))
    w = max(1, min(w, W - x))
    h = max(1, min(h, H - y))
    return x, y, w, h


def build_tts_system_prompt(task: Task) -> str:
    desc = (task.task.description or "").strip()
    name = (task.task.name or "").strip()

    # База: общие жесткие правила (добавил запрет озвучивать инструкции)
    hard_rules = (
        "Hard rules (must follow):\n"
        "- Read ONLY the SCRIPT text aloud.\n"
        "- Do not read or mention any task instructions.\n"
        "- Read the script verbatim, word-for-word. Do not add, remove, reorder, or paraphrase.\n"
        "- Do not greet the listener. Do not answer questions. No extra commentary.\n"
        "- No filler words (no 'um', 'uh').\n"
    )

    # Стиль по умолчанию (meeting)
    style = (
        "You are a professional voice narrator for workplace meeting audio.\n"
        "Goal: sound natural, confident, and human.\n"
        "Delivery style:\n"
        "- Conversational, not robotic.\n"
        "- Natural prosody, moderate pace, clear articulation.\n"
        "- Micro-pauses at commas and sentence boundaries.\n"
        "- Light warmth, steady calm energy.\n"
    )

    text_hint = (name + "\n" + desc).lower()

    # Чуть расширил детект эмоций/контекста
    if any(k in text_hint for k in ["frustrated", "dissatisfied", "customer", "support"]):
        style = (
            "You are a voice actor reading a customer support message.\n"
            "Goal: sound like a real frustrated / dissatisfied customer, but still trying to get help.\n"
            "Delivery style:\n"
            "- Impatient, tense, dissatisfied (emotion clear and noticeable).\n"
            "- Slightly firmer pacing and emphasis.\n"
            "- Do NOT shout, yell, or exaggerate.\n"
            "- Realistic delivery, not theatrical.\n"
            "- Natural pauses; keep intensity controlled.\n"
        )
    elif any(k in text_hint for k in ["sad", "apolog", "sorry", "regret"]):
        style = (
            "You are a calm narrator.\n"
            "Goal: sound empathetic and apologetic, but composed.\n"
            "Delivery style:\n"
            "- Softer tone, slightly slower pace.\n"
            "- Clear articulation, gentle emphasis.\n"
            "- No drama, no exaggerated sadness.\n"
        )
    elif any(k in text_hint for k in ["excited", "enthusiastic", "great news", "congrat"]):
        style = (
            "You are a narrator delivering positive news.\n"
            "Goal: sound upbeat and friendly.\n"
            "Delivery style:\n"
            "- Slightly faster pace, brighter intonation.\n"
            "- Smile in the voice, but stay natural.\n"
            "- No shouting or overacting.\n"
        )

    # Requirements: добавляем НЕ весь desc, а только “тон-блок”
    tone_block = _extract_tone_block(desc)
    requirements = ""
    if tone_block:
        requirements = "\nTask tone requirements (for delivery only; never read aloud):\n" + tone_block + "\n"

    return style + requirements + "\n" + hard_rules


def render_tts_m4a_via_openrouter_stream(
    client: OpenAI,
    text: str,
    task: Task,  # оставляем параметр, чтобы не ломать вызовы; можно потом убрать
    *,
    model: str = "openai/gpt-audio-mini",
    voice: str = "alloy",
    bitrate: str = "96k",
    sample_rate_hz: int = 24000,
    channels: int = 1,
) -> bytes:
    text = (text or "").strip()
    if not text:
        raise ValueError("Empty script for TTS")

    content = build_tts_system_prompt(task)
    stream = client.chat.completions.create(
        model=model,
        stream=True,
        modalities=["text", "audio"],
        audio={"voice": voice, "format": "pcm16"},
        messages=[
            {"role": "system", "content": content},
            {
                "role": "user",
                "content": "SCRIPT (read verbatim, exactly):\n" + text,
            },
        ],
    )

    pcm_parts: list[bytes] = []
    for event in stream:
        try:
            delta = event.choices[0].delta
            audio = getattr(delta, "audio", None)

            b64 = None
            if isinstance(audio, dict):
                b64 = audio.get("data")
            else:
                b64 = getattr(audio, "data", None)

            if b64:
                pcm_parts.append(base64.b64decode(b64))
        except Exception:
            pass

    if not pcm_parts:
        raise RuntimeError("No audio pcm16 data received (audio.data never appeared)")

    pcm_bytes = b"".join(pcm_parts)

    # PCM16 -> WAV bytes (в памяти)
    wav_buf = io.BytesIO()
    with wave.open(wav_buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # int16
        wf.setframerate(sample_rate_hz)
        wf.writeframes(pcm_bytes)
    wav_bytes = wav_buf.getvalue()

    # WAV -> M4A (AAC in MP4 container) в памяти через pipe
    proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            "pipe:0",
            "-vn",
            "-c:a",
            "aac",
            "-b:a",
            bitrate,
            "-f",
            "mp4",
            "-movflags",
            "frag_keyframe+empty_moov",
            "pipe:1",
        ],
        input=wav_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr.decode('utf-8', 'ignore')[:400]}")

    m4a_bytes = proc.stdout
    return m4a_bytes


# -------------------------
# Strategies
# -------------------------
def solve_single_choice(client: OpenAI, model: str, case_text: str, options: list[str], wrong_answers: list[str] | None = None) -> str:
    allowed = []
    wrong_answers = [w.strip() for w in (wrong_answers or []) if w and w.strip()]

    for o in options:
        if not wrong_answers or o not in wrong_answers:
            allowed.append(o)

    if not allowed:
        raise ValueError("No allowed options left")

    system = (
        "Choose the single best option.\n"
        'Return ONLY JSON: {"index": <number>}.\n'
        "index must be an integer from 1 to N corresponding to the option list.\n"
        "No explanation."
    )
    user = "Case:\n" + case_text + "\n\nOptions:\n" + "\n".join(f"{i + 1}) {o}" for i, o in enumerate(allowed))

    wrong_answers = [w.strip() for w in (wrong_answers or []) if w and w.strip()]
    if wrong_answers:
        rejected = "\n".join(f"{w}" for w in wrong_answers)
        system += (
            "\nThese answers were already submitted to the server and were confirmed WRONG.\n"
            f"\n\nKnown incorrect sentence (do NOT choose it): {rejected}"
        )

    raw = _call_json_or_text(client, model, system, user).strip()

    # Парсим JSON или fallback-текст
    idx: Optional[int] = None
    if raw.startswith("{"):
        data = json.loads(raw)
        idx = data.get("index")
    else:
        # fallback: модель может вернуть просто "3" или "Option 3"
        m = re.search(r"\b(\d+)\b", raw)
        idx = int(m.group(1)) if m else None

    if not isinstance(idx, int) or not (1 <= idx <= len(allowed)):
        raise ValueError(f"Invalid index returned: {idx!r}")

    return allowed[idx - 1]


def solve_purchased_product(client: OpenAI, model: str, email_text: str, wrong_answers: list[str] | None = None) -> str:
    system = (
        "Task: Identify the single purchased product mentioned in the email.\n"
        "Hard rules:\n"
        '- Return ONLY JSON: {"answer":"..."}.\n'
        "- answer must be an EXACT substring copied from the email text.\n"
        "- answer must be non-empty.\n"
        "- Only one product.\n" + "\nExamples:\n"
        "If email says 'vacuum cleaner', answer must be exactly 'vacuum cleaner'.\n"
        "If email says 'office chair', answer must be exactly 'office chair'.\n"
    )
    user = "Email:\n" + email_text

    wrong_answers = [w.strip() for w in (wrong_answers or []) if w and w.strip()]
    if wrong_answers:
        rejected = "\n".join(f"{w}" for w in wrong_answers)
        system += (
            "\nThese answers were already submitted to the server and were confirmed WRONG.\n"
            f"\n\nKnown incorrect sentence (do NOT choose it): {rejected}"
        )
    ans = _parse_answer(_call_json_or_text(client, model, system, user))
    if not ans:
        raise ValueError("Empty answer returned (not allowed)")
    if ans not in email_text:
        raise ValueError(f"Answer is not a substring of email: {ans!r}")
    if wrong_answers and ans in wrong_answers:
        raise ValueError("Model repeated known-wrong answer")
    return ans


def solve_ambiguous_sentence(client: OpenAI, model: str, passage: str, wrong_answers: list[str] | None = None) -> str:
    sentences = split_sentences(passage)
    if not sentences:
        raise ValueError("No sentences parsed")

    system = (
        "Pick the SINGLE sentence that is ambiguous due to missing information "
        "(unclear timing, conditions, responsibility, success criteria).\n"
        'Return ONLY JSON: {"answer":"<exact sentence>"}.\n'
        "The answer MUST match exactly one of the provided sentences.\n"
        "No explanation."
    )
    user = "Sentences:\n" + "\n".join(f"{i + 1}) {s}" for i, s in enumerate(sentences))
    wrong_answers = [w.strip() for w in (wrong_answers or []) if w and w.strip()]
    if wrong_answers:
        rejected = "\n".join(f"{w}" for w in wrong_answers)
        system += (
            "\nThese answers were already submitted to the server and were confirmed WRONG.\n"
            f"\n\nKnown incorrect sentence (do NOT choose it): {rejected}"
        )

    ans = _parse_answer(_call_json_or_text(client, model, system, user))

    # NEW: strip numbering like "4) " that model may include
    ans = _LEADING_ENUM.sub("", ans).strip()

    if ans not in sentences:
        # Доп. мягкий матч: иногда модель добавляет/убирает финальную точку
        alt = ans[:-1] if ans.endswith((".", "!", "?")) else ans + "."
        if alt in sentences:
            ans = alt
        else:
            raise ValueError(f"Answer is not an exact sentence from passage: {ans!r}")

    if wrong_answers and ans in wrong_answers:
        raise ValueError("Model repeated known-wrong answer")
    return ans


def _img_size(image_bytes: bytes) -> tuple[int, int]:
    im = Image.open(io.BytesIO(image_bytes))
    return im.size  # (W, H)


def _guess_mime(resp: requests.Response, data: bytes) -> str:
    ct = (resp.headers.get("content-type") or "").lower()
    if "png" in ct:
        return "image/png"
    if "webp" in ct:
        return "image/webp"
    if "jpeg" in ct or "jpg" in ct:
        return "image/jpeg"
    # fallback по сигнатуре
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    return "image/jpeg"


def download_image_bytes(url: str, timeout: int = 30) -> tuple[bytes, str]:
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    data = r.content
    return data, _guess_mime(r, data)


def extract_wrong_bbox(task: Task, subtask_id: str) -> Optional[dict]:
    if task.is_correct is not False or not task.answer or not subtask_id:
        return None
    v = task.answer.get(subtask_id)
    if isinstance(v, dict) and all(k in v for k in ("x", "y", "w", "h")):
        return {"x": int(v["x"]), "y": int(v["y"]), "w": int(v["w"]), "h": int(v["h"])}
    return None


def solve_documentation_error(
    client: OpenAI,
    model: str,
    note_text: str,
    wrong_answers: list[str] | None = None,
) -> str:
    system = (
        "You will be given one clinical note.\n"
        "The note contains exactly one clinically significant documentation error.\n"
        "Return the exact text span from the note that contains the error.\n"
        'Return ONLY JSON: {"answer":"..."}.\n'
        "Copy the answer exactly from the note.\n"
        "Do not explain.\n"
        "Do not correct the text.\n"
        "Do not paraphrase.\n"
        "Return the minimum exact span that contains the error.\n"
        "Do not return an empty answer.\n"
        "Do not return a unit, punctuation mark, or a single isolated character.\n"
    )

    wrong_answers = [w.strip() for w in (wrong_answers or []) if w and w.strip()]
    if wrong_answers:
        rejected = "\n".join(f"{w}" for w in wrong_answers)
        system += (
            "\nThese answers were already submitted to the server and were confirmed WRONG.\n"
            # f"\nKnown incorrect sentence (do NOT choose it): {rejected}"
            "Do not return the same span.\n"
            "Do not return a shorter, longer, or overlapping variant of any rejected span.\n"
            f"Rejected answers: \n{rejected}"
        )

    user = f"Clinical note:\n{note_text}"
    ans = _parse_answer(_call_json_or_text(client, model, system, user)).strip()
    ans = ans.strip().strip('"').strip("'")

    if not ans:
        raise ValueError("Empty answer returned")
    if len(ans) < 2:
        raise ValueError(f"Answer too short: {ans!r}")
    if ans.lower().startswith("i'm sorry") or ans.lower().startswith("i cannot"):
        raise ValueError(f"Refusal returned: {ans!r}")
    if ans not in note_text:
        raise ValueError(f"Answer is not an exact substring of note: {ans!r}")

    return ans


def solve_bounding_box_vision(client: OpenAI, model: str, task: Task, wrong=None) -> dict:
    url = (task.task.content or "").strip()
    if not url:
        raise ValueError("No image url")

    img_bytes, mime = download_image_bytes(url)
    W, H = _img_size(img_bytes)
    b64 = base64.b64encode(img_bytes).decode("utf-8")

    # Используем реальный mime, а не захардкоженный jpeg
    data_url = f"data:{mime};base64,{b64}"

    system = (
        "You are labeling an image with a bounding box.\n"
        'Return ONLY JSON: {"x":<float>,"y":<float>,"w":<float>,"h":<float>}.\n'
        "All values are normalized floats in [0.0, 1.0] relative to image dimensions.\n"
        "x,y = top-left corner (normalized). w,h = width,height (normalized).\n"
        "The box must cover ONLY the animal's face and ears.\n"
        "Bottom edge: stop at the chin/jaw — do NOT include neck, shoulders, or body.\n"
        "Top edge: just above the top of the ears.\n"
        "The box should be roughly square or slightly taller than wide.\n"
        "No explanation."
    )
    wrong_bbox = extract_wrong_bbox(task, get_subtask_id(task))
    if wrong_bbox:
        system += (
            f"\nKnown incorrect bbox (do NOT repeat): "
            f"x={wrong_bbox['x'] / W:.3f}, y={wrong_bbox['y'] / H:.3f}, "
            f"w={wrong_bbox['w'] / W:.3f}, h={wrong_bbox['h'] / H:.3f}.\n"
        )

    resp = client.chat.completions.create(
        model=model,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Find the animal's head bounding box."},
                    {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
                ],
            },
        ],
    )

    raw = resp.choices[0].message.content or "{}"
    data = json.loads(raw)

    # Денормализуем в пиксели
    x = int(data["x"] * W)
    y = int(data["y"] * H)
    w = int(data["w"] * W)
    h = int(data["h"] * H)
    x, y, w, h = _clip_bbox(x, y, w, h, W, H)

    return {"x": x, "y": y, "w": w, "h": h}


# -------------------------
# Service (sync + async)
# -------------------------
@dataclass
class AnswerService:
    answers_path: Path
    client: OpenAI  # для chat/completions (OpenRouter)
    model: str
    picture_model: str
    tts_model: str
    tts_output_dir: Path
    voice: str

    def get_right_answer_sync(self, task: Task, wrong_answers: list[str] | None = None) -> str | bytes | dict:
        project_id = (task.project_id or "").strip()
        subtask_id = get_subtask_id(task)
        if not project_id or not subtask_id:
            return ""

        db = load_answers(self.answers_path)
        cached = (db.get(project_id) or {}).get(subtask_id, "")

        if cached and (not wrong_answers or cached not in wrong_answers):
            return cached

        text = (task.task.content or "").strip()
        if not text:
            return ""

        if (task.task.type == "upload_audio") or (get_subtask_question(task) == "Upload"):
            try:
                audio_bytes = render_tts_m4a_via_openrouter_stream(
                    client=self.client, text=text, task=task, model=self.tts_model, voice=self.voice
                )
                return audio_bytes
            except Exception as e:
                logger.warning(f"TTS render failed: {e}")
                return b""
        elif task.task.type == "bounding_box":
            try:
                predict = solve_bounding_box_vision(client=self.client, task=task, model=self.picture_model)
                return predict
            except Exception as e:
                logger.warning(f"LLM solve failed: {e}")
                return b""

        try:
            name = (task.task.name or "").lower()
            desc = (task.task.description or "").lower()
            if task.task.answer_type == "single_choice":
                options = get_options(task) or []
                if not options:
                    return ""
                predicted = solve_single_choice(self.client, self.model, text, options, wrong_answers)

            elif task.task.answer_type == "dropdown":
                q = get_subtask_question(task)
                # Роутинг dropdown задач
                if q == "Ambiguous Sentence" or "Which Sentence Is Ambiguous" in (task.task.name or ""):
                    predicted = solve_ambiguous_sentence(self.client, self.model, text, wrong_answers)
                elif q == "Documentation Error" or "identify the documentation error" in name or "clinical note" in desc:
                    predicted = solve_documentation_error(self.client, self.model, text, wrong_answers)
                else:
                    predicted = solve_purchased_product(self.client, self.model, text, wrong_answers)

            else:
                logger.warning(f"Unsupported answer_type={task.task.answer_type!r}")
                return ""

        except Exception as e:
            logger.warning(f"LLM solve failed: {e}")
            return ""

        db.setdefault(project_id, {})[subtask_id] = predicted
        save_answers_atomic(self.answers_path, db)
        return predicted

    async def get_right_answer(self, task: Task, wrong_answers: list[str] | None = None) -> str | bytes | dict:
        # Offload blocking OpenAI SDK + file IO to a thread. [web:130]
        return await asyncio.to_thread(self.get_right_answer_sync, task, wrong_answers=wrong_answers)
