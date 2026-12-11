from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


MAX_TEXT_LENGTH = 5000
CONTEXT_RADIUS = 2500
SENTENCE_ENDINGS = ".!?\n"


@dataclass(frozen=True)
class TextSnapshot:
    accessible: Any
    start: int
    end: int
    text: str
    context_start: int
    context_end: int
    context: str
    caret: int


@dataclass(frozen=True)
class UnderlineSpan:
    x: int
    y: int
    width: int
    height: int
    category: str
    message: str
    replacement: str = ""


def sentence_range(text: str, caret: int) -> Optional[Tuple[int, int]]:
    if not text or caret < 0 or caret > len(text):
        return None

    boundary_before = max(
        (text.rfind(mark, 0, caret) for mark in SENTENCE_ENDINGS),
        default=-1,
    )
    start = boundary_before + 1
    end_candidates = [
        position
        for mark in SENTENCE_ENDINGS
        if (position := text.find(mark, caret)) >= 0
    ]
    end = min(end_candidates) + 1 if end_candidates else len(text)

    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1

    if (
        start == end
        and boundary_before >= 0
        and not text[boundary_before + 1 : caret].strip()
    ):
        end = boundary_before + 1
        start = max(
            (text.rfind(mark, 0, boundary_before) for mark in SENTENCE_ENDINGS),
            default=-1,
        ) + 1
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1

    return (start, end) if start < end else None


def _read_int(interface: Any, property_name: str, method_name: str) -> int:
    method = getattr(interface, method_name, None)
    if callable(method):
        return int(method())
    value = getattr(interface, property_name)
    return int(value() if callable(value) else value)


def snapshot_from_accessible(accessible: Any, atspi: Any) -> Optional[TextSnapshot]:
    state = accessible.getState()
    if (
        state.contains(atspi.STATE_PROTECTED)
        or not state.contains(atspi.STATE_EDITABLE)
        or not state.contains(atspi.STATE_FOCUSED)
    ):
        return None

    role = accessible.getRoleName().lower()
    if "password" in role:
        return None

    text_iface = accessible.queryText()
    editable_iface = accessible.queryEditableText()
    del editable_iface

    char_count = _read_int(text_iface, "characterCount", "getCharacterCount")
    caret = _read_int(text_iface, "caretOffset", "getCaretOffset")
    if char_count < 1 or caret < 0 or caret > char_count:
        return None

    selection = None
    try:
        if text_iface.getNSelections() > 0:
            selected_start, selected_end = text_iface.getSelection(0)
            if selected_end > selected_start:
                selection = (int(selected_start), int(selected_end))
    except (AttributeError, NotImplementedError):
        pass

    if selection:
        start, end = selection
        if end - start > MAX_TEXT_LENGTH:
            return None
        context_start = max(0, start - CONTEXT_RADIUS)
        context_end = min(char_count, end + CONTEXT_RADIUS)
    else:
        context_start = max(0, caret - CONTEXT_RADIUS)
        context_end = min(char_count, caret + CONTEXT_RADIUS)

    context = text_iface.getText(context_start, context_end)
    if not isinstance(context, str) or not context:
        return None

    if selection:
        local_start = start - context_start
        local_end = end - context_start
    else:
        bounds = sentence_range(context, caret - context_start)
        if bounds is None:
            return None
        local_start, local_end = bounds
        if (
            local_start == 0
            and context_start > 0
            and not any(mark in context[: caret - context_start] for mark in SENTENCE_ENDINGS)
        ):
            return None
        if (
            local_end == len(context)
            and context_end < char_count
            and not any(mark in context[caret - context_start :] for mark in SENTENCE_ENDINGS)
        ):
            return None

    while local_start < local_end and context[local_start].isspace():
        local_start += 1
    while local_end > local_start and context[local_end - 1].isspace():
        local_end -= 1

    selected_text = context[local_start:local_end]
    if len(selected_text) < 6 or len(selected_text) > MAX_TEXT_LENGTH:
        return None

    return TextSnapshot(
        accessible=accessible,
        start=context_start + local_start,
        end=context_start + local_end,
        text=selected_text,
        context_start=context_start,
        context_end=context_end,
        context=context,
        caret=caret,
    )


def snapshot_is_current(snapshot: TextSnapshot, atspi: Any) -> bool:
    accessible = snapshot.accessible
    state = accessible.getState()
    if (
        state.contains(atspi.STATE_PROTECTED)
        or not state.contains(atspi.STATE_EDITABLE)
        or not state.contains(atspi.STATE_FOCUSED)
    ):
        return False

    text_iface = accessible.queryText()
    _ = accessible.queryEditableText()
    caret = _read_int(text_iface, "caretOffset", "getCaretOffset")
    if caret != snapshot.caret:
        return False
    if text_iface.getText(snapshot.start, snapshot.end) != snapshot.text:
        return False
    return (
        text_iface.getText(snapshot.context_start, snapshot.context_end)
        == snapshot.context
    )


def _unpack_rect(rect: Any) -> Optional[Tuple[int, int, int, int]]:
    if rect is None:
        return None
    if isinstance(rect, (tuple, list)) and len(rect) == 4:
        return int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])
    if all(hasattr(rect, attr) for attr in ("x", "y", "width", "height")):
        return int(rect.x), int(rect.y), int(rect.width), int(rect.height)
    return None


def clip_rect_to_bounds(
    rect: Tuple[int, int, int, int],
    bounds: Optional[Tuple[int, int, int, int]],
) -> Optional[Tuple[int, int, int, int]]:
    x, y, w, h = rect
    if w < 2 or h < 4 or h > 160:
        return None
    if bounds is None:
        return x, y, w, h
    bx, by, bw, bh = bounds
    if bw < 8 or bh < 8:
        return None
    x1 = max(x, bx)
    y1 = max(y, by)
    x2 = min(x + w, bx + bw)
    y2 = min(y + h, by + bh)
    if x2 - x1 < 2 or y2 - y1 < 4:
        return None
    return x1, y1, x2 - x1, y2 - y1


def accessible_bounds(accessible: Any, atspi: Any) -> Optional[Tuple[int, int, int, int]]:
    try:
        component = accessible.queryComponent()
        return _unpack_rect(component.getExtents(atspi.DESKTOP_COORDS))
    except Exception:
        return None


def underline_spans_from_issues(
    snapshot: TextSnapshot,
    issues: List[Dict[str, Any]],
    atspi: Any,
    max_issues: int = 25,
) -> Tuple[Optional[Tuple[int, int, int, int]], List[UnderlineSpan]]:
    bounds = accessible_bounds(snapshot.accessible, atspi)
    if not issues:
        return bounds, []

    try:
        text_iface = snapshot.accessible.queryText()
    except Exception:
        return bounds, []

    spans: List[UnderlineSpan] = []
    for issue in issues[:max_issues]:
        rel_offset = int(issue.get("offset", 0))
        length = int(issue.get("length", 0))
        if rel_offset < 0 or length <= 0 or rel_offset + length > len(snapshot.text):
            continue
        abs_start = snapshot.start + rel_offset
        abs_end = abs_start + length

        rect: Optional[Tuple[int, int, int, int]] = None
        try:
            if hasattr(text_iface, "getRangeExtents"):
                rect = _unpack_rect(
                    text_iface.getRangeExtents(abs_start, abs_end, atspi.DESKTOP_COORDS)
                )
        except Exception:
            rect = None

        if rect is None or rect[2] < 2 or rect[3] < 4:
            try:
                first = _unpack_rect(
                    text_iface.getCharacterExtents(abs_start, atspi.DESKTOP_COORDS)
                )
                last = _unpack_rect(
                    text_iface.getCharacterExtents(abs_end - 1, atspi.DESKTOP_COORDS)
                )
                if first and last and abs(first[1] - last[1]) <= 6:
                    x1 = min(first[0], last[0])
                    x2 = max(first[0] + first[2], last[0] + last[2])
                    y1 = min(first[1], last[1])
                    h = max(first[3], last[3])
                    rect = (x1, y1, x2 - x1, h)
            except Exception:
                rect = None

        if rect is None:
            continue
        clipped = clip_rect_to_bounds(rect, bounds)
        if clipped is None:
            continue
        repls = issue.get("replacements") or []
        spans.append(
            UnderlineSpan(
                x=clipped[0],
                y=clipped[1],
                width=clipped[2],
                height=clipped[3],
                category=str(issue.get("category") or "Correctness"),
                message=str(issue.get("message") or ""),
                replacement=str(repls[0]) if repls else "",
            )
        )
    return bounds, spans
