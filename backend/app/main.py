from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import difflib
import hashlib
import json
import logging
from pathlib import Path
import re
import secrets
import time
from typing import Optional

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from .auth import create_access_token, get_current_user, hash_password, verify_password
from .config import settings
from .db import CorrectionLog, PasswordResetToken, PersonalDictionaryWord, User, UserPreference, get_db, init_db
from .engine import check_with_languagetool, rewrite_with_llm
from .readability import analyze_readability

logger = logging.getLogger("writeflow")
app = FastAPI(title=settings.APP_NAME, version="0.2.0")

# Simple in-memory sliding-window rate limiter for auth endpoints
_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


def _enforce_rate_limit(request: Request, bucket: str, limit: int = 12, window_sec: int = 60):
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "unknown")).split(",")[0].strip()
    key = f"{bucket}:{ip}"
    now = time.time()
    recent = [t for t in _RATE_BUCKETS[key] if now - t < window_sec]
    if len(recent) >= limit:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests. Please wait a minute.")
    recent.append(now)
    _RATE_BUCKETS[key] = recent

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    init_db()


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    data_improvement_consent: bool = Field(
        ...,
        description="Must be true to use the free tier: anonymized text corrections are used to improve our models.",
    )


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=settings.MAX_TEXT_LENGTH)
    mode: str = Field(default="fluent", pattern="^(fluent|professional|concise|executive|casual|academic)$")
    lang: str = Field(default="en-US", pattern="^(en-US|en-GB)$")
    fast: bool = False


class GuestTryRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    lang: str = Field(default="en-US", pattern="^(en-US|en-GB)$")
    data_improvement_consent: bool = False


class FeedbackRequest(BaseModel):
    log_id: int
    accepted: bool


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class ConsentUpdateRequest(BaseModel):
    data_improvement_consent: bool


class LearnRequest(BaseModel):
    original: str = Field(min_length=1, max_length=settings.MAX_TEXT_LENGTH)
    corrected: str = Field(min_length=1, max_length=settings.MAX_TEXT_LENGTH)
    mode: str = Field(default="fluent", pattern="^(fluent|professional|concise|executive|casual|academic)$")


@app.get("/health")
def health():
    return {"status": "ok", "app": settings.APP_NAME}


@app.post(f"{settings.API_PREFIX}/auth/register")
def register(req: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    _enforce_rate_limit(request, "register", limit=8, window_sec=60)
    if not req.data_improvement_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Free tier requires accepting the data-for-improvement notice.",
        )
    if db.query(User).filter(User.email == req.email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=req.email,
        password_hash=hash_password(req.password),
        data_improvement_consent=True,
        consent_accepted_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email)
    return {"access_token": token, "token_type": "bearer", "email": user.email}


@app.post(f"{settings.API_PREFIX}/auth/login")
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _enforce_rate_limit(request, "login", limit=12, window_sec=60)
    user = db.query(User).filter(User.email == req.email).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = create_access_token(user.id, user.email)
    return {"access_token": token, "token_type": "bearer", "email": user.email}


@app.post(f"{settings.API_PREFIX}/auth/forgot-password")
async def forgot_password(req: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Generate a 15-minute reset token and send it via Resend (never reveals if email exists)."""
    _enforce_rate_limit(request, "forgot", limit=5, window_sec=60)
    user = db.query(User).filter(User.email == req.email).first()
    if user:
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
        db.add(PasswordResetToken(user_id=user.id, token_hash=token_hash, expires_at=expires_at))
        db.commit()

        reset_link = f"{settings.FRONTEND_URL.rstrip('/')}/?reset_token={raw_token}"
        if settings.RESEND_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        "https://api.resend.com/emails",
                        headers={
                            "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "from": settings.RESEND_FROM_EMAIL,
                            "to": [user.email],
                            "subject": "Reset your WriteFlow AI password",
                            "html": (
                                "<p>You requested a password reset for WriteFlow AI.</p>"
                                f"<p><a href='{reset_link}'>Click here to reset your password</a> (valid for 15 minutes).</p>"
                                "<p>If you did not request this, you can safely ignore this email.</p>"
                            ),
                        },
                    )
                    if resp.status_code >= 400:
                        logger.warning("Resend email failed (%s): %s", resp.status_code, resp.text)
            except Exception as e:
                logger.warning("Resend request error: %s", e)
        else:
            logger.warning("RESEND_API_KEY not set; reset email skipped for user_id=%s", user.id)

    return {"status": "ok", "message": "If an account with that email exists, a reset link has been sent."}


@app.post(f"{settings.API_PREFIX}/auth/reset-password")
def reset_password(req: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    _enforce_rate_limit(request, "reset", limit=8, window_sec=60)
    token_hash = hashlib.sha256(req.token.encode("utf-8")).hexdigest()
    record = db.query(PasswordResetToken).filter(
        PasswordResetToken.token_hash == token_hash,
        PasswordResetToken.used == False,  # noqa: E712
    ).first()

    now = datetime.now(timezone.utc)
    if not record:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token")
    exp = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired")

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User not found")

    user.password_hash = hash_password(req.new_password)
    record.used = True
    db.commit()
    return {"status": "ok", "message": "Password updated successfully. You can now log in."}


@app.get(f"{settings.API_PREFIX}/auth/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log_count = db.query(CorrectionLog).filter(CorrectionLog.user_id == user.id).count()
    return {
        "email": user.email,
        "data_improvement_consent": user.data_improvement_consent,
        "consent_accepted_at": user.consent_accepted_at.isoformat() if user.consent_accepted_at else None,
        "saved_logs_count": log_count,
    }


@app.patch(f"{settings.API_PREFIX}/auth/consent")
def update_consent(req: ConsentUpdateRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.data_improvement_consent = req.data_improvement_consent
    user.consent_accepted_at = datetime.now(timezone.utc) if req.data_improvement_consent else None
    db.commit()
    return {"status": "ok", "data_improvement_consent": user.data_improvement_consent}


class PreferencesSyncRequest(BaseModel):
    rules: dict[str, str] = Field(default_factory=dict)
    ignored: list[str] = Field(default_factory=list)


@app.get(f"{settings.API_PREFIX}/preferences")
def get_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        return {"rules": {}, "ignored": []}
    import json
    return {
        "rules": json.loads(pref.rules_json or "{}"),
        "ignored": json.loads(pref.ignored_json or "[]"),
    }


@app.put(f"{settings.API_PREFIX}/preferences")
def put_preferences(req: PreferencesSyncRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    import json
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        pref = UserPreference(user_id=user.id)
        db.add(pref)
    pref.rules_json = json.dumps(req.rules)
    pref.ignored_json = json.dumps(req.ignored)
    pref.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "ok", "rules_count": len(req.rules), "ignored_count": len(req.ignored)}


@app.delete(f"{settings.API_PREFIX}/auth/me")
def delete_my_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Right to Erasure: permanently deletes user, reset tokens, preferences, dictionary, and correction logs."""
    db.query(CorrectionLog).filter(CorrectionLog.user_id == user.id).delete()
    db.query(PasswordResetToken).filter(PasswordResetToken.user_id == user.id).delete()
    db.query(PersonalDictionaryWord).filter(PersonalDictionaryWord.user_id == user.id).delete()
    db.query(UserPreference).filter(UserPreference.user_id == user.id).delete()
    db.delete(user)
    db.commit()
    return {"status": "deleted", "message": "Account and all associated data permanently deleted."}


def _apply_deterministic_fixes(text: str, issues: list[dict]) -> str:
    updated = text
    last_start = float("inf")
    for item in sorted(issues, key=lambda x: x.get("offset", 0), reverse=True):
        repls = item.get("replacements") or []
        if repls:
            start = item.get("offset", 0)
            end = start + item.get("length", 0)
            if 0 <= start <= end <= len(updated) and end <= last_start:
                updated = updated[:start] + repls[0] + updated[end:]
                last_start = start
    return updated


@app.post(f"{settings.API_PREFIX}/check")
async def check_text(
    req: TextRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    issues = await check_with_languagetool(req.text, lang=req.lang)
    custom_words = {
        w.word.lower()
        for w in db.query(PersonalDictionaryWord).filter(PersonalDictionaryWord.user_id == user.id).all()
    }
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if pref:
        try:
            for ignored_word in json.loads(pref.ignored_json or "[]"):
                if isinstance(ignored_word, str) and ignored_word.strip():
                    custom_words.add(ignored_word.strip().lower())
        except Exception:
            pass
    if custom_words:
        issues = [
            i for i in issues
            if req.text[i.get("offset", 0):i.get("offset", 0) + i.get("length", 0)].lower() not in custom_words
        ]
    if pref:
        try:
            personal_rules = json.loads(pref.rules_json or "{}")
            if isinstance(personal_rules, dict):
                for orig_rule, rep_rule in personal_rules.items():
                    if not orig_rule or not rep_rule or orig_rule.lower() == rep_rule.lower():
                        continue
                    for m in re.finditer(rf"\b{re.escape(orig_rule)}\b", req.text, re.IGNORECASE):
                        s, e = m.start(), m.end()
                        issues = [
                            i for i in issues
                            if e <= i.get("offset", 0) or s >= i.get("offset", 0) + i.get("length", 0)
                        ]
                        rep = rep_rule.capitalize() if m.group(0)[0].isupper() and rep_rule[0].islower() else rep_rule
                        issues.append({
                            "offset": s,
                            "length": e - s,
                            "message": f"Personal preference: '{m.group(0)}' → '{rep}'",
                            "replacements": [rep],
                            "rule_id": "PERSONAL_RULE",
                            "category": "Learned",
                        })
                issues.sort(key=lambda x: x.get("offset", 0))
        except Exception:
            pass
    quick_fixed = _apply_deterministic_fixes(req.text, issues)
    corrected = (
        quick_fixed
        if req.fast
        else await rewrite_with_llm(quick_fixed, mode=req.mode, lang=req.lang)
    )

    log_id: Optional[int] = None
    if user.data_improvement_consent:
        log = CorrectionLog(
            user_id=user.id,
            original_text=req.text,
            corrected_text=corrected,
            mode=req.mode,
            accepted=False,
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        log_id = log.id

    return {
        "original": req.text,
        "corrected": corrected,
        "issues": issues,
        "stats": analyze_readability(req.text),
        "log_id": log_id,
    }


@app.post(f"{settings.API_PREFIX}/try")
async def guest_try_check(
    req: GuestTryRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Rate-limited fast check for anonymous visitors to try WriteFlow before signing up."""
    _enforce_rate_limit(request, "guest_try", limit=6, window_sec=60)
    issues = await check_with_languagetool(req.text, lang=req.lang)
    corrected = _apply_deterministic_fixes(req.text, issues)
    if req.data_improvement_consent and corrected != req.text:
        db.add(CorrectionLog(
            user_id=None,
            original_text=req.text,
            corrected_text=corrected,
            mode="fluent",
            accepted=False,
        ))
        db.commit()
    return {
        "original": req.text,
        "corrected": corrected,
        "issues": issues,
        "stats": analyze_readability(req.text),
        "log_id": None,
    }


@app.get(f"{settings.API_PREFIX}/stats")
def get_public_stats(db: Session = Depends(get_db)):
    """Aggregate dataset & user growth metrics (no PII)."""
    users_count = db.query(User).count()
    total_logs = db.query(CorrectionLog).count()
    accepted_logs = db.query(CorrectionLog).filter(CorrectionLog.accepted == True).count()  # noqa: E712
    return {
        "users": users_count,
        "total_logs": total_logs,
        "accepted_logs": accepted_logs,
    }


@app.post(f"{settings.API_PREFIX}/feedback")
def submit_feedback(
    req: FeedbackRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log = db.query(CorrectionLog).filter(CorrectionLog.id == req.log_id, CorrectionLog.user_id == user.id).first()
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Log not found")
    log.accepted = req.accepted
    db.commit()
    return {"status": "ok", "log_id": log.id, "accepted": log.accepted}


@app.post(f"{settings.API_PREFIX}/learn")
def learn_correction(
    req: LearnRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Sync an accepted local/offline correction to the cloud flywheel (respects consent)."""
    if req.original.strip() == req.corrected.strip():
        return {"status": "ignored"}
    if not user.data_improvement_consent:
        return {"status": "skipped", "reason": "consent_disabled"}
    log = CorrectionLog(
        user_id=user.id,
        original_text=req.original.strip(),
        corrected_text=req.corrected.strip(),
        mode=req.mode,
        accepted=True,
    )
    db.add(log)
    db.commit()
    return {"status": "ok", "log_id": log.id}


_BASE_LEARNED_RULES = [
    {"original": "wasn't worked", "replacement": "didn't work", "category": "Correctness"},
    {"original": "wasnt worked", "replacement": "didn't work", "category": "Correctness"},
    {"original": "don't made", "replacement": "don't make", "category": "Correctness"},
    {"original": "still not worked", "replacement": "still not working", "category": "Correctness"},
    {"original": "to teacher", "replacement": "to teach", "category": "Correctness"},
    {"original": "try to solved", "replacement": "tried to solve", "category": "Correctness"},
    {"original": "its wad", "replacement": "it was", "category": "Correctness"},
]


_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "on", "at", "for", "with", "and", "or", "but", "it", "this", "that",
    "we", "you", "they", "he", "she", "i", "my", "our", "your", "their", "so",
}


@app.get(f"{settings.API_PREFIX}/rules")
def get_learned_rules(db: Session = Depends(get_db)):
    """Return curated + community-mined phrase rules for <5ms offline clients."""
    pair_counts: Counter = Counter()
    rows = (
        db.query(CorrectionLog.original_text, CorrectionLog.corrected_text)
        .filter(CorrectionLog.accepted == True)  # noqa: E712
        .order_by(CorrectionLog.id.desc())
        .limit(500)
        .all()
    )
    for orig, corr in rows:
        o_words = orig.split()
        c_words = corr.split()
        if len(o_words) > 60 or len(c_words) > 60:
            continue
        sm = difflib.SequenceMatcher(None, o_words, c_words)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "replace" and 1 <= (i2 - i1) <= 3 and 1 <= (j2 - j1) <= 3:
                src = " ".join(o_words[i1:i2]).strip(".,!?")
                dst = " ".join(c_words[j1:j2]).strip(".,!?")
                if not src or not dst or src.lower() == dst.lower():
                    continue
                if len(src.split()) == 1 and (src.lower() in _STOPWORDS or len(src) < 4 or len(dst.split()) > 1):
                    continue
                pair_counts[(src.lower(), dst)] += 1

    rules = list(_BASE_LEARNED_RULES)
    seen = {r["original"].lower() for r in rules}
    for (src, dst), count in pair_counts.most_common(100):
        if count >= 2 and src not in seen:
            seen.add(src)
            rules.append({"original": src, "replacement": dst, "category": "Learned"})

    return {"version": 1, "count": len(rules), "rules": rules}


class DictionaryWordRequest(BaseModel):
    word: str = Field(min_length=1, max_length=128)


@app.get(f"{settings.API_PREFIX}/dictionary")
def list_dictionary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    words = (
        db.query(PersonalDictionaryWord)
        .filter(PersonalDictionaryWord.user_id == user.id)
        .order_by(PersonalDictionaryWord.word.asc())
        .all()
    )
    return {"words": [w.word for w in words]}


@app.post(f"{settings.API_PREFIX}/dictionary")
def add_dictionary_word(
    req: DictionaryWordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    clean = req.word.strip().lower()
    existing = (
        db.query(PersonalDictionaryWord)
        .filter(PersonalDictionaryWord.user_id == user.id, PersonalDictionaryWord.word == clean)
        .first()
    )
    if not existing:
        db.add(PersonalDictionaryWord(user_id=user.id, word=clean))
        db.commit()
    return {"status": "added", "word": clean}


@app.delete(f"{settings.API_PREFIX}/dictionary/{{word}}")
def remove_dictionary_word(
    word: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    clean = word.strip().lower()
    db.query(PersonalDictionaryWord).filter(
        PersonalDictionaryWord.user_id == user.id,
        PersonalDictionaryWord.word == clean,
    ).delete()
    db.commit()
    return {"status": "deleted", "word": clean}


@app.get(f"{settings.API_PREFIX}/user/stats")
def get_writing_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    logs = (
        db.query(CorrectionLog)
        .filter(CorrectionLog.user_id == user.id)
        .order_by(CorrectionLog.id.desc())
        .limit(500)
        .all()
    )
    total_checks = db.query(CorrectionLog).filter(CorrectionLog.user_id == user.id).count()
    accepted_fixes = (
        db.query(CorrectionLog)
        .filter(CorrectionLog.user_id == user.id, CorrectionLog.accepted == True)  # noqa: E712
        .count()
    )
    total_words = sum(len((l.original_text or "").split()) for l in logs)

    mode_counts: Counter = Counter()
    pattern_counts: Counter = Counter()
    for log in logs:
        if log.mode:
            mode_counts[log.mode] += 1
        orig = (log.original_text or "").strip()
        corr = (log.corrected_text or "").strip()
        if not orig or not corr or orig == corr:
            continue
        o_words = orig.split()
        c_words = corr.split()
        if len(o_words) > 60 or len(c_words) > 60:
            continue
        sm = difflib.SequenceMatcher(None, o_words, c_words)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "replace" and 1 <= (i2 - i1) <= 3 and 1 <= (j2 - j1) <= 3:
                src = " ".join(o_words[i1:i2]).strip(".,!?")
                dst = " ".join(c_words[j1:j2]).strip(".,!?")
                if not src or not dst or src.lower() == dst.lower():
                    continue
                if len(src.split()) == 1 and (src.lower() in _STOPWORDS or len(src) < 3):
                    continue
                pattern_counts[(src.lower(), dst)] += 1

    recurring_patterns = [
        {
            "original": src,
            "replacement": dst,
            "count": count,
            "tip": f"You frequently replace '{src}' with '{dst}'.",
        }
        for (src, dst), count in pattern_counts.most_common(8)
    ]

    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    saved_rules = {}
    ignored_words = []
    if pref:
        try:
            saved_rules = json.loads(pref.rules_json or "{}")
            ignored_words = json.loads(pref.ignored_json or "[]")
        except Exception:
            pass
    dict_count = (
        db.query(PersonalDictionaryWord).filter(PersonalDictionaryWord.user_id == user.id).count()
        + len(ignored_words)
    )

    watch_out_tip = (
        f"Top recurring pattern: '{recurring_patterns[0]['original']}' → '{recurring_patterns[0]['replacement']}' ({recurring_patterns[0]['count']}×)."
        if recurring_patterns
        else "Keep checking & accepting fixes to build your personal mistake-pattern profile."
    )

    return {
        "total_checks": total_checks,
        "accepted_fixes": accepted_fixes,
        "total_words_checked": total_words,
        "acceptance_rate": round((accepted_fixes / total_checks) * 100, 1) if total_checks else 0.0,
        "top_modes": [{"mode": m, "count": c} for m, c in mode_counts.most_common(6)],
        "recurring_patterns": recurring_patterns,
        "saved_rules_count": len(saved_rules),
        "dictionary_count": dict_count,
        "watch_out_tip": watch_out_tip,
        "consent_enabled": user.data_improvement_consent,
    }


@app.post(f"{settings.API_PREFIX}/try-check")
async def try_check_public(req: TextRequest, request: Request):
    """Public rate-limited check (5 req / 60s per IP) for Try-Now web onboarding."""
    _enforce_rate_limit(request, "try_check", limit=5, window_sec=60)
    issues = await check_with_languagetool(req.text, lang=req.lang)
    corrected = _apply_deterministic_fixes(req.text, issues)
    return {"original": req.text, "corrected": corrected, "issues": issues}


_WEB_DIR = Path(__file__).resolve().parents[2] / "web"
if (_WEB_DIR / "index.html").is_file():
    app.mount("/", StaticFiles(directory=str(_WEB_DIR), html=True), name="web")

