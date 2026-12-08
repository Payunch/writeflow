"""
Offline ONNX Grammar Corrector using T5-tiny INT8 quantized model.
Lazy-loads on first call so startup remains instant.
"""
from typing import Optional

_TOKENIZER = None
_MODEL = None
_LOAD_FAILED = False
MODEL_ID = "visheratin/t5-tiny-grammar-correction-onnx-int8"


def correct_sentence_onnx(text: str) -> Optional[str]:
    """Return grammar-corrected text using local ONNX T5 model, or None if unavailable."""
    global _TOKENIZER, _MODEL, _LOAD_FAILED
    import sys
    if "PyQt5" in sys.modules:
        return None
    if _LOAD_FAILED or not text or not text.strip():
        return None

    try:
        if _MODEL is None or _TOKENIZER is None:
            from transformers import AutoTokenizer
            from optimum.onnxruntime import ORTModelForSeq2SeqLM

            _TOKENIZER = AutoTokenizer.from_pretrained(MODEL_ID)
            _MODEL = ORTModelForSeq2SeqLM.from_pretrained(MODEL_ID)

        inputs = _TOKENIZER(f"grammar: {text}", return_tensors="pt", padding=True, truncation=True, max_length=256)
        outputs = _MODEL.generate(**inputs, max_length=256, num_beams=4, early_stopping=True)
        corrected = _TOKENIZER.decode(outputs[0], skip_special_tokens=True).strip()
        return corrected or None
    except Exception:
        _LOAD_FAILED = True
        return None
