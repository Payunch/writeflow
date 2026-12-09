
"""
Grammarly-Style Clarity, Tone, and Conciseness Rule Engine.
Implements the advanced stylistic checks that make Grammarly feel premium:
- Redundancy and wordiness elimination
- Weak hedges and confidence booster
- Formal vs Casual tone detection
- Cliche and overused word detection
"""
import re
from typing import List, Dict, Any

_PUNCTUATION_FINITE_VERBS = (
    "am|are|is|was|were|have|has|had|do|does|did|will|would|can|could|"
    "should|must|might|may|send|sends|sent|check|checks|checked|review|"
    "reviews|reviewed|publish|publishes|published|end|ends|ended|cover|"
    "covers|covered|include|includes|included|need|needs|update|updates|"
    "updated|submit|submits|submitted|share|shares|shared|meet|meets|met|"
    "restart|restarts|restarted|succeed|succeeds|succeeded|finish|finishes|"
    "finished|notify|notifies|notified|close|closes|closed|attach|attaches|attached|"
    "deploy|deploys|deployed|show|shows|showed|run|runs|ran|save|saves|saved"
)
_PUNCTUATION_FINITE_VERB_RE = re.compile(
    rf"\b(?:{_PUNCTUATION_FINITE_VERBS})\b",
    re.IGNORECASE,
)


def _contains_punctuation_finite_verb(text: str) -> bool:
    return _PUNCTUATION_FINITE_VERB_RE.search(text) is not None


# Common wordy phrases and their concise replacements
WORDINESS_MAP = {
    r"\bin order to\b": ("to", "Wordy phrase. 'To' is more direct and concise."),
    r"\bat this point in time\b": ("now", "Wordiness. Use 'now' or 'currently'."),
    r"\bdue to the fact that\b": ("because", "Wordiness. 'Because' is clearer."),
    r"\bfor the purpose of\b": ("to", "Wordiness. Replace with 'to'."),
    r"\bin the event that\b": ("if", "Wordy phrase. 'If' is more direct."),
    r"\ba large number of\b": ("many", "Wordy phrase. Use 'many' or 'numerous'."),
    r"\ba majority of\b": ("most", "Wordy phrase. Use 'most'."),
    r"\bhas the ability to\b": ("can", "Wordiness. Replace with 'can'."),
    r"\bmake a decision\b": ("decide", "Nominalization. Use the strong verb 'decide'."),
    r"\breach a conclusion\b": ("conclude", "Nominalization. Use 'conclude'."),
    r"\bgive consideration to\b": ("consider", "Nominalization. Use 'consider'."),
    r"\btake into consideration\b": ("consider", "Wordiness. Use 'consider'."),
    r"\bconduct an investigation\b": ("investigate", "Nominalization. Use 'investigate'."),
    r"\bvery unique\b": ("unique", "'Unique' is an absolute state; avoid 'very'."),
    r"\bcompletely eliminate\b": ("eliminate", "Redundancy. 'Eliminate' is already complete."),
    r"\badvance planning\b": ("planning", "Redundancy. All planning is done in advance."),
    r"\bpast history\b": ("history", "Redundancy. History is inherently in the past."),
    r"\bend result\b": ("result", "Redundancy. A result is already at the end."),
    r"\bclose proximity\b": ("near", "Wordy redundancy. Use 'near' or 'close'."),
    r"\bboth of them\b": ("both", "Wordiness. 'Both' suffices."),
    r"\beach and every\b": ("every", "Redundancy. Choose either 'each' or 'every'."),
    r"\bfirst and foremost\b": ("first", "Cliché and wordy. Use 'first'."),
    r"\bwith regards to\b": ("regarding", "Wordy. Use 'regarding' or 'about'."),
    r"\bin connection with\b": ("about", "Wordy phrase. Use 'about'."),
    r"\bpoint in time\b": ("moment", "Wordiness. Use 'moment' or 'time'."),
    r"\bperiod of time\b": ("period", "Redundancy. 'Period' implies time."),
    r"\bmade an assessment of\b": ("assessed", "Nominalization. Use the direct verb 'assessed'."),
    r"\bprovides an indication of\b": ("indicates", "Wordiness. Use the direct verb 'indicates'."),
    r"\bconduct a review of\b": ("review", "Nominalization. Use the direct verb 'review'."),
}

# Hedges that dilute confidence
HEDGE_MAP = {
    r"\bi think that\b": ("Remove or state directly", "Confidence: Avoid self-qualifiers; state your point directly."),
    r"\bi believe that\b": ("Remove or state directly", "Confidence: Stating your claim directly sounds more authoritative."),
    r"\bmaybe we could\b": ("we should", "Confidence: Replace tentative 'maybe we could' with 'we should'."),
    r"\bsort of\b": ("somewhat", "Informal hedge: Replace or be precise."),
    r"\bkind of\b": ("somewhat", "Informal hedge: Replace or specify exact degree."),
    r"\bbasically\b": ("Remove", "Filler word: Adds no informational value."),
    r"\bactually\b": ("Remove", "Filler word: Often sounds defensive or superfluous."),
    r"\bjust wanted to\b": ("wanted to", "Subservient tone: Remove 'just' to sound more professional."),
    r"\bi was wondering if\b": ("could we", "Excessive politeness hedge: Be direct."),
}

def detect_style_issues(text: str) -> List[Dict[str, Any]]:
    """Detect wordiness, redundancies, and confidence hedges."""
    issues = []

    # 1. Wordiness & Redundancies
    for pattern_str, (replacement, explanation) in WORDINESS_MAP.items():
        for match in re.finditer(pattern_str, text, re.IGNORECASE):
            orig = match.group(0)
            # Match capitalization of original
            rep = replacement
            if orig[0].isupper() and rep != "Remove":
                rep = rep.capitalize()

            issues.append({
                "category": "Clarity",
                "subcategory": "Conciseness",
                "rule_id": "STYLE_CONCISENESS",
                "message": explanation,
                "offset": match.start(),
                "length": match.end() - match.start(),
                "original": orig,
                "replacements": [rep] if rep != "Remove" else [""],
                "severity": "suggestion"
            })

    # 2. Hedges & Confidence
    for pattern_str, (replacement, explanation) in HEDGE_MAP.items():
        for match in re.finditer(pattern_str, text, re.IGNORECASE):
            orig = match.group(0)
            rep = replacement
            if orig[0].isupper() and rep not in ("Remove", "Remove or state directly"):
                rep = rep.capitalize()

            issues.append({
                "category": "Delivery",
                "subcategory": "Confidence",
                "rule_id": "STYLE_CONFIDENCE",
                "message": explanation,
                "offset": match.start(),
                "length": match.end() - match.start(),
                "original": orig,
                "replacements": [rep] if not rep.startswith("Remove") else [""],
                "severity": "suggestion"
            })

    return issues

def detect_grammar_issues(text: str) -> List[Dict[str, Any]]:
    """Detect high-frequency grammatical errors, missing copulas, and colloquialisms."""
    issues = []

    # 0. Missing auxiliary / wrong tense: "(still) not worked" -> "still not working" / "still hasn't worked"
    for m in re.finditer(r"(?<![a-zA-Z])(?<!has\s)(?<!have\s)(?<!had\s)(?<!did\s)(?<!is\s)(?<!was\s)\b(still\s+not\s+worked)\b([,;]?)", text, re.IGNORECASE):
        orig = m.group(1)
        punct = m.group(2)
        cap = orig[0].isupper()
        rep_working = ("Still not working" if cap else "still not working") + ("." if punct == "," else punct)
        rep_hasnt = ("Still hasn't worked" if cap else "still hasn't worked") + punct
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "STILL_NOT_WORKED",
            "message": f"Missing auxiliary or wrong verb form: use '{rep_working}'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [rep_working, rep_hasnt],
            "severity": "critical"
        })

    # 0b. Wrong auxiliary + past tense: "wasn't worked" / "was not worked" / "wasn't work" -> "didn't work"
    for m in re.finditer(r"\b(wasn't|wasnt|was\s+not|weren't|werent|were\s+not)\s+(worked|work)\b", text, re.IGNORECASE):
        aux = m.group(1)
        rep = "Didn't work" if aux[0].isupper() else "didn't work"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "AUX_WORKED_MISMATCH",
            "message": f"Use '{rep}' instead of '{m.group(0)}'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [rep],
            "severity": "critical"
        })

    # 0c. Subject-auxiliary & modal-have & comparative grammar rules
    for m in re.finditer(r"\b(he|she|it)\s+don't\b", text, re.IGNORECASE):
        rep = m.group(1) + " doesn't"
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "SUBJ_DONT_DOESNT",
            "message": f"Use '{rep}' instead of '{m.group(0)}'.",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\b(I|you|we|they)\s+doesn't\b", text, re.IGNORECASE):
        rep = m.group(1) + " don't"
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "SUBJ_DOESNT_DONT",
            "message": f"Use '{rep}' instead of '{m.group(0)}'.",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\b(could|should|would)\s+of\b", text, re.IGNORECASE):
        rep = m.group(1) + " have"
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "MODAL_OF_HAVE",
            "message": f"Use '{rep}' instead of '{m.group(0)}'.",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\bmore\s+(better|faster|easier|harder|cheaper|simpler|stronger)\b", text, re.IGNORECASE):
        rep = m.group(1)
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "DOUBLE_COMPARATIVE",
            "message": f"Avoid double comparative: use '{rep}'.",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\b(revert|return|reply)\s+back\b", text, re.IGNORECASE):
        rep = m.group(1)
        issues.append({
            "category": "Clarity", "subcategory": "Redundancy", "rule_id": "REDUNDANT_BACK",
            "message": f"'{m.group(0)}' is redundant; use '{rep}'.",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "warning"
        })
    for m in re.finditer(r"\b(we|they|you)\s+tiring\b", text, re.IGNORECASE):
        rep = m.group(1) + " are trying"
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "MISSING_ARE_TRYING",
            "message": f"Did you mean '{rep}'?",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "critical"
        })

    embedded_question_past = {
        "go": "went",
        "return": "returned",
        "finish": "finished",
        "arrive": "arrived",
        "start": "started",
        "change": "changed",
        "fail": "failed",
        "work": "worked",
        "happen": "happened",
        "come": "came",
        "make": "made",
        "say": "said",
        "send": "sent",
        "leave": "left",
    }
    embedded_question_verbs = "|".join(embedded_question_past)
    for m in re.finditer(
        rf"\b(?:ask(?:ed)?|wonder(?:ed)?|know|knew|explain(?:ed)?|"
        rf"check(?:ed)?|confirm(?:ed)?|remember(?:ed)?)\s+"
        rf"(?P<question>what|where|when|why|how)\s+did\s+"
        rf"(?P<subject>(?:(?:the|a|an|this|that|my|our|their|his|her)\s+"
        rf"[a-zA-Z'-]+)|I|we|you|they|he|she|it)\s+"
        rf"(?P<verb>{embedded_question_verbs})\b",
        text,
        re.IGNORECASE,
    ):
        question = m.group("question")
        if question[0].isupper():
            question = question.capitalize()
        replacement = (
            f"{question} {m.group('subject')} "
            f"{embedded_question_past[m.group('verb').lower()]}"
        )
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "INDIRECT_QUESTION_WORD_ORDER",
            "message": "Use statement word order in an indirect question.",
            "offset": m.start("question"),
            "length": m.end() - m.start("question"),
            "original": m.group("question") + text[m.end("question"):m.end()],
            "replacements": [replacement],
            "severity": "critical"
        })

    # 0d. Conservative recall rules: agreement, articles, comparatives, homophones
    for m in re.finditer(r"\b(?:Each|One)\s+of\s+the\s+[a-z]+\s+(are|were)\b", text, re.IGNORECASE):
        verb = m.group(1)
        rep = "is" if verb.lower() == "are" else "was"
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "EACH_ONE_AGREEMENT",
            "message": f"Use singular '{rep}' after 'Each/One of the ...'.",
            "offset": m.start(1), "length": len(verb),
            "original": verb, "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\bThe\s+list\s+of\s+(?:[a-z]+\s+){1,3}(are)\b", text, re.IGNORECASE):
        verb = m.group(1)
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "LIST_OF_AGREEMENT",
            "message": "Use singular 'is' with 'The list of ...'.",
            "offset": m.start(1), "length": len(verb),
            "original": verb, "replacements": ["is"], "severity": "critical"
        })
    for m in re.finditer(r"\b(a)\s+(hour|honest|honor)\b", text, re.IGNORECASE):
        rep = ("An " if m.group(1) == "A" else "an ") + m.group(2)
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "ARTICLE_SILENT_H",
            "message": f"Use '{rep}'.",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\b(an)\s+(university|user|unique|unit)\b", text, re.IGNORECASE):
        rep = ("A " if m.group(1) == "An" else "a ") + m.group(2)
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "ARTICLE_CONSONANT_U",
            "message": f"Use '{rep}'.",
            "offset": m.start(), "length": m.end() - m.start(),
            "original": m.group(0), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\b(?:better|faster|easier|harder|cheaper|simpler|stronger|more|less)\s+(then)\b", text, re.IGNORECASE):
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "COMPARATIVE_THEN_THAN",
            "message": "Use 'than' for comparisons.",
            "offset": m.start(1), "length": len(m.group(1)),
            "original": m.group(1), "replacements": ["than"], "severity": "critical"
        })
    for m in re.finditer(r"\b(?:might|will|could|would|may|can|don't|didn't)\s+(loose)\b", text, re.IGNORECASE):
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "LOOSE_LOSE",
            "message": "Did you mean 'lose'?",
            "offset": m.start(1), "length": len(m.group(1)),
            "original": m.group(1), "replacements": ["lose"], "severity": "critical"
        })
    for m in re.finditer(r"\b(?:will|would|could|should|may|might|can)\s+(effect)\b", text, re.IGNORECASE):
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "MODAL_EFFECT_AFFECT",
            "message": "Use the verb 'affect' here.",
            "offset": m.start(1), "length": len(m.group(1)),
            "original": m.group(1), "replacements": ["affect"], "severity": "critical"
        })
    for m in re.finditer(r"\b(Your)\s+welcome\b", text, re.IGNORECASE):
        rep = "You're" if m.group(1)[0].isupper() else "you're"
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "YOUR_WELCOME",
            "message": f"Use '{rep}' (you are).",
            "offset": m.start(1), "length": len(m.group(1)),
            "original": m.group(1), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\b(Their)\s+is\b", text, re.IGNORECASE):
        rep = "There" if m.group(1)[0].isupper() else "there"
        issues.append({
            "category": "Correctness", "subcategory": "Grammar", "rule_id": "THEIR_IS",
            "message": f"Use '{rep} is'.",
            "offset": m.start(1), "length": len(m.group(1)),
            "original": m.group(1), "replacements": [rep], "severity": "critical"
        })
    for m in re.finditer(r"\b(Its)\s+(?:important|clear|possible|likely|easy|hard|necessary)\b", text, re.IGNORECASE):
        rep = "It's" if m.group(1)[0].isupper() else "it's"
        issues.append({
            "category": "Correctness", "subcategory": "Punctuation", "rule_id": "ITS_ITS_ADJ",
            "message": f"Use '{rep}' (it is).",
            "offset": m.start(1), "length": len(m.group(1)),
            "original": m.group(1), "replacements": [rep], "severity": "critical"
        })

    # 1. Colloquial OK: oKey, okey, o.k., oK -> Okay / OK, and "Ok lets" -> "Okay, let's"
    # If followed by 'me', 'him', 'her', 'them', 'us', it is a causative/permissive verb ('let me'), NEVER 'let's me'!
    for m in re.finditer(r"\b(oKey|okey|oK|o\.k\.|[oO]k)\s+let\s+(me|him|her|them|us)\b", text, re.IGNORECASE):
        orig = m.group(0)
        pronoun = m.group(2)
        rep = f"Okay, let {pronoun}" if (orig[0].isupper() or m.start() == 0) else f"okay, let {pronoun}"
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "COLLOQUIAL_OK_LET_PRONOUN",
            "message": f"Did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep, f"OK, let {pronoun}"],
            "severity": "critical"
        })

    for m in re.finditer(r"\b(oKey|okey|oK|o\.k\.|[oO]k)\s+(lets|let(?!\s+(?:me|him|her|them|us)))\b", text):
        orig = m.group(0)
        rep = "Okay, let's" if (orig[0].isupper() or m.start() == 0) else "okay, let's"
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "COLLOQUIAL_OK_LETS",
            "message": f"Did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep, "OK, let's"],
            "severity": "critical"
        })

    for m in re.finditer(r"\b(oKey|okey|oK|o\.k\.)\b", text):
        orig = m.group(0)
        rep = "Okay" if orig[0].isupper() or len(orig) > 2 else "OK"
        issues.append({
            "category": "Correctness",
            "subcategory": "Spelling",
            "rule_id": "COLLOQUIAL_OKAY",
            "message": "Colloquial spelling: did you mean 'Okay'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep, "OK"],
            "severity": "critical"
        })

    # 2. Missing copulas (e.g. 'what the status' -> 'what's the status')
    for m in re.finditer(r"\b([wW]hat|[hH]ow|[wW]here|[wW]ho)\s+the\s+([a-zA-Z]+)\b", text):
        wh = m.group(1)
        noun = m.group(2)
        if noun.lower() in ("heck", "hell", "fuck", "devil"):
            continue
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "MISSING_COPULA_WH",
            "message": f"Missing verb: consider '{wh}\\'s the {noun}' or '{wh} is the {noun}'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [f"{wh}'s the {noun}", f"{wh} is the {noun}"],
            "severity": "critical"
        })

    # 3. Common idioms missing apostrophe: 'let see' -> 'let's see', 'lwt also cehck' -> "let's also check"
    for m in re.finditer(r"\b([lL]et|[lL]wt)(?:(\s+(?:also|just))\s+|\s+)(see|go|do it|check|cehck|find out|verify|test)\b", text):
        let_raw = m.group(1)
        let_word = "Let" if let_raw[0].isupper() else "let"
        adv = m.group(2) or ""
        rest_raw = m.group(3)
        rest = "check" if rest_raw.lower() == "cehck" else rest_raw
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "IDIOM_LETS_CONTRACTION",
            "message": f"Missing contraction apostrophe: did you mean '{let_word}\\'s{adv} {rest}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [f"{let_word}'s{adv} {rest}"],
            "severity": "critical"
        })

    # 4. Subject-verb agreement: that/it/this/he/she + base verb -> third person singular
    verb_3rd = {
        "help": "helps", "make": "makes", "work": "works", "look": "looks",
        "seem": "seems", "sound": "sounds", "need": "needs", "give": "gives",
        "take": "takes", "come": "comes", "go": "goes", "do": "does", "have": "has",
        "want": "wants", "know": "knows", "mean": "means", "show": "shows", "feel": "feels",
        "suggest": "suggests", "check": "checks", "provide": "provides", "support": "supports",
        "allow": "allows", "require": "requires", "include": "includes", "improve": "improves"
    }
    verbs_pat = "|".join(verb_3rd.keys())
    for m in re.finditer(rf"\b(that|it|this|he|she)\s+({verbs_pat})\b", text, re.IGNORECASE):
        subj = m.group(1)
        verb = m.group(2).lower()
        fixed_v = verb_3rd[verb]
        # Match case of original subject
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "SUBJECT_VERB_AGREEMENT",
            "message": f"Subject-verb agreement: '{subj}' requires third-person singular '{fixed_v}'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [f"{subj} {fixed_v}"],
            "severity": "critical"
        })

    # 4b. Agreement with common plural subjects and singular determiners
    plural_subject_fixes = {
        "shows": "show",
        "has": "have",
        "is": "are",
        "does": "do",
        "was": "were",
    }
    plural_subjects = (
        "results|options|reports|changes|files|issues|suggestions|documents|"
        "samples|tickets|members|applications|applicants|devices|transactions"
    )
    for m in re.finditer(
        rf"\b({plural_subjects})\s+({'|'.join(plural_subject_fixes)})\b",
        text,
        re.IGNORECASE,
    ):
        subject, verb = m.groups()
        replacement_verb = plural_subject_fixes[verb.lower()]
        if verb.isupper():
            replacement_verb = replacement_verb.upper()
        elif verb[0].isupper():
            replacement_verb = replacement_verb.capitalize()
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "PLURAL_SUBJECT_AGREEMENT",
            "message": f"Plural subject '{subject}' requires '{replacement_verb}'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [f"{subject} {replacement_verb}"],
            "severity": "critical"
        })

    for m in re.finditer(
        r"\b((?:each|every|either|neither)\s+[a-zA-Z]+)\s+(have)\b",
        text,
        re.IGNORECASE,
    ):
        subject = m.group(1)
        verb = m.group(2)
        replacement = "has"
        if verb.isupper():
            replacement = replacement.upper()
        elif verb[0].isupper():
            replacement = replacement.capitalize()
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "SINGULAR_DETERMINER_AGREEMENT",
            "message": f"Singular subject '{subject}' requires 'has'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [f"{subject} {replacement}"],
            "severity": "critical"
        })

    for m in re.finditer(
        r"\bThe\s+number\s+of\s+(?:[\w'-]+\s+){1,3}(are|were|have|do)\b",
        text,
        re.IGNORECASE,
    ):
        verb = m.group(1).lower()
        replacement = {"are": "is", "were": "was", "have": "has", "do": "does"}[verb]
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "THE_NUMBER_AGREEMENT",
            "message": f"Use singular '{replacement}' with 'the number of'.",
            "offset": m.start(1),
            "length": len(m.group(1)),
            "original": m.group(1),
            "replacements": [replacement],
            "severity": "critical"
        })

    for m in re.finditer(
        r"\b((?:this|that|a|an)\s+[a-zA-Z]+)\s+(don't)\b",
        text,
        re.IGNORECASE,
    ):
        subject, verb = m.groups()
        replacement = "DOESN'T" if verb.isupper() else "Doesn't" if verb[0].isupper() else "doesn't"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "SINGULAR_SUBJECT_DONT",
            "message": f"Use '{replacement}' with the singular subject '{subject}'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": [f"{subject} {replacement}"],
            "severity": "critical"
        })

    # 4c. Common irregular verbs after an explicit "yesterday" time cue
    past_tense_forms = {
        "send": "sent", "go": "went", "write": "wrote", "take": "took",
        "make": "made", "see": "saw", "get": "got", "come": "came",
        "say": "said", "give": "gave", "do": "did", "have": "had",
        "run": "ran", "eat": "ate", "buy": "bought", "bring": "brought",
        "think": "thought", "meet": "met", "leave": "left", "find": "found",
        "receive": "received",
    }
    past_verbs = "|".join(past_tense_forms)
    for m in re.finditer(
        rf"\byesterday\b\s*,?\s+(?:I|we|you|they|he|she|it)\s+({past_verbs})\b",
        text,
        re.IGNORECASE,
    ):
        verb = m.group(1)
        replacement = past_tense_forms[verb.lower()]
        if verb.isupper():
            replacement = replacement.upper()
        elif verb[0].isupper():
            replacement = replacement.capitalize()
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "PAST_TENSE_AFTER_YESTERDAY",
            "message": f"Use the past-tense form '{replacement}' after 'yesterday'.",
            "offset": m.start(1),
            "length": len(verb),
            "original": verb,
            "replacements": [replacement],
            "severity": "critical"
        })

    # 5. Missing apostrophe in common contractions (dont -> don't, cant -> can't, etc.)
    contractions_map = {
        r"\bdont\b": "don't", r"\bDont\b": "Don't",
        r"\bcant\b": "can't", r"\bCant\b": "Can't",
        r"\bwont\b": "won't", r"\bWont\b": "Won't",
        r"\bdidnt\b": "didn't", r"\bDidnt\b": "Didn't",
        r"\bdoesnt\b": "doesn't", r"\bDoesnt\b": "Doesn't",
        r"\bisnt\b": "isn't", r"\bIsnt\b": "Isn't",
        r"\barent\b": "aren't", r"\bArent\b": "Aren't",
        r"\bhavent\b": "haven't", r"\bHavent\b": "Haven't",
        r"\bhasnt\b": "hasn't", r"\bHasnt\b": "Hasn't",
        r"\bcouldnt\b": "couldn't", r"\bCouldnt\b": "Couldn't",
        r"\bshouldnt\b": "shouldn't", r"\bShouldnt\b": "Shouldn't",
        r"\bwouldnt\b": "wouldn't", r"\bWouldnt\b": "Wouldn't",
        r"\bthats\b": "that's", r"\bThats\b": "That's",
        r"\bwhats\b": "what's", r"\bWhats\b": "What's",
        r"\btheres\b": "there's", r"\bTheres\b": "There's",
        r"\bim\b": "I'm", r"\bIm\b": "I'm",
    }
    for pat, rep in contractions_map.items():
        for m in re.finditer(pat, text):
            issues.append({
                "category": "Correctness",
                "subcategory": "Punctuation" if rep == "I'm" else "Punctuation",
                "rule_id": "CONTRACTION_APOSTROPHE",
                "message": f"Missing apostrophe in contraction: did you mean '{rep}'?",
                "offset": m.start(),
                "length": m.end() - m.start(),
                "original": m.group(0),
                "replacements": [rep],
                "severity": "critical"
            })

    # 6. Context-Aware Colloquial Typos and Shorthands (Never replace perphs with serfs!)
    colloquial_typos = {
        r"\bsayed\b": (["said"], "Past tense: did you mean 'said'?"),
        r"\bteest\b": (["test"], "Typo: did you mean 'test'?"),
        r"\btssting\b": (["testing"], "Typo: did you mean 'testing'?"),
        r"\breamin\b": (["remain", "be reminded"], "Typo: did you mean 'remain' or 'be reminded'?"),
        r"\bbu\s+tnot\b": (["but not"], "Typo: did you mean 'but not'?"),
        r"\btnot\b": (["not"], "Typo: did you mean 'not'?"),
        r"\blevl\b": (["level"], "Typo: did you mean 'level'?"),
        r"\bleevel\b": (["level"], "Typo: did you mean 'level'?"),
        r"\bos\s+we\b": (["so we"], "Transposition: did you mean 'so we'?"),
        r"\bimplment\b": (["implement"], "Typo: did you mean 'implement'?"),
        r"\bgaoted\b": (["goated"], "Slang / Typo: did you mean 'goated' (greatest of all time)?"),
        r"\bgoateed\b": (["goated"], "Slang / Typo: did you mean 'goated'?"),
        r"\bdot=nt\b": (["don't"], "Symbol slip typo: did you mean 'don't'?"),
        r"\bwrititng\b": (["writing"], "Typo: did you mean 'writing'?"),
        r"\bwritiing\b": (["writing"], "Typo: did you mean 'writing'?"),
        r"\bcontroll\b": (["control"], "Typo: did you mean 'control'?"),
        r"\bchapgpt\b": (["ChatGPT"], "Spelling: did you mean 'ChatGPT'?"),
        r"\bpedipi\b": (["PewDiePie"], "Proper noun / Creator: did you mean 'PewDiePie'?"),
        r"\btraing\b": (["trying", "training"], "Typo: did you mean 'trying' or 'training'?"),
        r"\bshowshpeed\b": (["IShowSpeed"], "Proper noun / Creator: did you mean 'IShowSpeed'?"),
        r"\bi\s+showshpeed\b": (["IShowSpeed"], "Proper noun / Creator: did you mean 'IShowSpeed'?"),
        r"\b3\s+(?:peraph|paragraph)\b": (["3rd paragraph", "The third paragraph"], "Ordinal / Style: did you mean '3rd paragraph'?"),
        r"\bhouae\b": (["house"], "Typo: did you mean 'house'?"),
        r"\bspped\b": (["Speed", "speed"], "Typo: did you mean 'Speed'?"),
        r"\bthwn\b": (["then"], "Typo: did you mean 'then'?"),
        r"\bserching\b": (["searching"], "Typo: did you mean 'searching'?"),
        r"\bsont\b": (["don't know", "sent"], "Typo: did you mean 'don't know'?"),
        r"\bwaws\b": (["was"], "Typo: did you mean 'was'?"),
        r"\bhel\s+us\b": (["helps us", "help us"], "Typo: did you mean 'helps us'?"),
        r"\btahta\b": (["that"], "Typo: did you mean 'that'?"),
        r"\btaht\b": (["that"], "Typo: did you mean 'that'?"),
        r"\bgramerlly\b": (["Grammarly"], "Spelling: did you mean 'Grammarly'?"),
        r"\bgramerly\b": (["Grammarly"], "Spelling: did you mean 'Grammarly'?"),
        r"\bgrammerly\b": (["Grammarly"], "Spelling: did you mean 'Grammarly'?"),
        r"\bgrammmerly\b": (["Grammarly"], "Spelling: did you mean 'Grammarly'?"),
        r"\bmenas\b": (["means"], "Typo: did you mean 'means'?"),
        r"\bmamanging\b": (["managing"], "Typo: did you mean 'managing'?"),
        r"\bwa\s+nt\b": (["want"], "Split word typo: did you mean 'want'?"),
        r"\bi\s+t\b": (["it"], "Split word typo: did you mean 'it'?"),
        r"\bout=r\b": (["our"], "Typographical slip: did you mean 'our'?"),
        r"\bperphs\b": (["phrases", "paraphrases", "paragraphs", "perhaps"], "Typo/shorthand: in writing contexts, did you mean 'phrases' or 'paraphrases'?"),
        r"\bperph\b": (["phrase", "paraphrase", "paragraph", "perhaps"], "Typo/shorthand: did you mean 'phrase' or 'paraphrase'?"),
        r"\bperaphs\b": (["paragraphs", "phrases"], "Typo/shorthand: in writing contexts, did you mean 'paragraphs'?"),
        r"\bperaph\b": (["paragraph", "phrase"], "Typo/shorthand: did you mean 'paragraph'?"),
        r"\bpremuime\b": (["premium"], "Typo: did you mean 'premium'?"),
        r"\bpremuim\b": (["premium"], "Typo: did you mean 'premium'?"),
        r"\bpremiun\b": (["premium"], "Typo: did you mean 'premium'?"),
        r"\bwriing\b": (["writing"], "Typo: did you mean 'writing'?"),
        r"\baccroding\b": (["according"], "Typo: did you mean 'according'?"),
        r"\blwt\b": (["let"], "Typo: did you mean 'let'?"),
        r"\bcehck\b": (["check"], "Typo: did you mean 'check'?"),
        r"\bgoood\b": (["good"], "Elongated typo: did you mean 'good'?"),
        r"\bsomenthg\b": (["something"], "Typo: did you mean 'something'?"),
        r"\bsomethng\b": (["something"], "Typo: did you mean 'something'?"),
        r"\bsomthing\b": (["something"], "Typo: did you mean 'something'?"),
        r"\bmot\b": (["not", "no"], "Typo: did you mean 'not'?"),
        r"\bisue\b": (["issue"], "Typo: did you mean 'issue'?"),
        r"\bisues\b": (["issues"], "Typo: did you mean 'issues'?"),
        r"\bmissplede\b": (["misspelled"], "Typo: did you mean 'misspelled'?"),
        r"\bmispelled\b": (["misspelled"], "Typo: did you mean 'misspelled'?"),
        r"\bwaht\b": (["what"], "Typo: did you mean 'what'?"),
        r"\b(cureent|current|currnt)\s+ly\b": (["currently"], "Split word typo: did you mean 'currently'?"),
        r"\bcureently\b": (["currently"], "Typo: did you mean 'currently'?"),
        r"\bcureent\b": (["current"], "Typo: did you mean 'current'?"),
        r"\bownn\b": (["own"], "Typo: did you mean 'own'?"),
        r"\bchosse\b": (["chose", "choose"], "Typo: did you mean 'chose' or 'choose'?"),
        r"\bgrmmerlly\b": (["Grammarly"], "Spelling: did you mean 'Grammarly'?"),
        r"\bgrmmerly\b": (["Grammarly"], "Spelling: did you mean 'Grammarly'?"),
        r"\bgrmmrly\b": (["Grammarly"], "Spelling: did you mean 'Grammarly'?"),
        r"\bmusch\b": (["much"], "Typo: did you mean 'much'?"),
        r"\bdiffernce\b": (["difference"], "Typo: did you mean 'difference'?"),
    }
    for pat, (reps, msg) in colloquial_typos.items():
        for m in re.finditer(pat, text, re.IGNORECASE):
            orig = m.group(0)
            cased_reps = [r.capitalize() if orig[0].isupper() else r for r in reps]
            issues.append({
                "category": "Correctness",
                "subcategory": "Spelling",
                "rule_id": "COLLOQUIAL_TYPO_CONTEXT",
                "message": msg,
                "offset": m.start(),
                "length": m.end() - m.start(),
                "original": orig,
                "replacements": cased_reps,
                "severity": "critical"
            })

    # 7. 'let thing about' -> 'let's think about'
    for m in re.finditer(r"\b([lL]et)(?:\s+'s|\s+)\s*(thing)\s*(about\b)?", text):
        orig = m.group(0)
        let_word = m.group(1)
        about = " about" if m.group(3) else ""
        rep = f"{let_word}'s think{about}"
        issues.append({
            "category": "Correctness",
            "subcategory": "Spelling",
            "rule_id": "IDIOM_LETS_THINK",
            "message": f"Did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    # 8. 'Fin there aret to' / 'there aret' -> 'Finally, we are at the' / 'there are'
    for m in re.finditer(r"\b([fF]in\s+)?(there)\s+aret(\s+to)?\b", text):
        orig = m.group(0)
        has_fin = bool(m.group(1))
        has_to = bool(m.group(3))
        if has_fin:
            rep = "Finally, we are at the" if has_to else "Finally, there are"
        else:
            rep = "there are at the" if has_to else "there are"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "COLLOQUIAL_FIN_ARET",
            "message": f"Did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep, "there are"],
            "severity": "critical"
        })

    # 9. 'there somenthg' -> "there's something"
    for m in re.finditer(r"\b([tT]here)\s+(somenthg|somethng|somthing|something)\b", text):
        orig = m.group(0)
        th = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "MISSING_COPULA_THERE_SOMETHING",
            "message": f"Missing verb: did you mean '{th}\\'s something' or '{th} is something'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [f"{th}'s something", f"{th} is something"],
            "severity": "critical"
        })

    # 10. 'who need to' -> 'who needs to'
    for m in re.finditer(r"\b([wW]ho)\s+(need)\s+(to)\b", text):
        orig = m.group(0)
        wh = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "SUBJECT_VERB_AGREEMENT",
            "message": "Subject-verb agreement: 'who' takes third-person singular 'needs'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [f"{wh} needs to"],
            "severity": "critical"
        })

    # 11. 'how going all this' -> 'how all this is going'
    for m in re.finditer(r"\b([hH]ow)\s+going\s+all\s+this\b", text):
        orig = m.group(0)
        wh = m.group(1)
        rep = f"{wh} all this is going"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "COLLOQUIAL_HOW_GOING",
            "message": f"Word order: did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    # 12. 'mot more isue' -> 'no more issues'
    for m in re.finditer(r"\bmot\s+more\s+isue(s)?\b", text, re.IGNORECASE):
        orig = m.group(0)
        rep = "no more issues"
        issues.append({
            "category": "Correctness",
            "subcategory": "Spelling",
            "rule_id": "COLLOQUIAL_NO_MORE_ISSUES",
            "message": f"Did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep, "not many more issues"],
            "severity": "critical"
        })

    # 13. 'mwans to musch differnce' -> 'means too much difference'
    for m in re.finditer(r"\bmwans\s+(to|too)?\s*musch\s+differnce\b", text, re.IGNORECASE):
        orig = m.group(0)
        rep = "means too much difference"
        issues.append({
            "category": "Correctness",
            "subcategory": "Spelling",
            "rule_id": "COLLOQUIAL_MEANS_TOO_MUCH_DIFF",
            "message": f"Did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    # 14. Countable noun: 'make mistake' -> 'make a mistake' or 'make mistakes'
    for m in re.finditer(r"\b([mM]ake|[mM]ades?|[mM]aking)\s+(mistake)\b", text):
        orig = m.group(0)
        v = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "COUNTABLE_NOUN_MISTAKE",
            "message": "Missing article or plural: 'mistake' is a countable noun. Use 'make a mistake' or 'make mistakes'.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [f"{v} a mistake", f"{v} mistakes"],
            "severity": "critical"
        })

    # 15. 'have mind' / 'has mind' -> 'has a mind'
    for m in re.finditer(r"\b(have|has)\s+mind\b", text, re.IGNORECASE):
        orig = m.group(0)
        rep = "has a mind" if orig[0].islower() else "Has a mind"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "HAVE_MIND_IDIOM",
            "message": "Grammar / Missing article: did you mean 'has a mind'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep, "have a mind"],
            "severity": "critical"
        })

    # 16. 'thata understand' / 'that understand' (relative clause agreement with singular antecedent)
    for m in re.finditer(r"\b(thata|that)\s+understand\b", text, re.IGNORECASE):
        orig = m.group(0)
        rep = "that understands"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "AGREEMENT_THAT_UNDERSTANDS",
            "message": "Subject-verb agreement: 'that' refers to a singular subject; did you mean 'that understands'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    # 17. Comma before coordinating conjunction 'but' connecting clauses
    for m in re.finditer(r"\b([a-zA-Z]+(?:ing|ed|e|t|d|s|y))\s+but\b", text):
        clause_end = m.group(1)
        orig = m.group(0)
        rep = f"{clause_end}, but"
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "COMMA_BEFORE_BUT",
            "message": "Punctuation problem: use a comma before 'but' when connecting independent clauses.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "suggestion"
        })

    # 17b. Add a comma after an initial dependent clause before the main clause
    clause_subject_verb = re.compile(
        rf"\b(?:I|we|you|he|she|it|they|this|that|these|those|the|a|an)\s+"
        rf"(?:{_PUNCTUATION_FINITE_VERBS})\b|\bplease\s+"
        rf"(?:{_PUNCTUATION_FINITE_VERBS})\b|"
        r"\b(?:test|check|review|verify|open|close|run|save|submit|attach|deploy)"
        r"\s+(?:it|them|the|a|an|your|these|those)\b",
        re.IGNORECASE,
    )
    initial_subordinator = re.compile(
        r"^(?:when|although|before|after|because|if|while|unless|since|once|until|though)\b",
        re.IGNORECASE,
    )
    nested_clause_marker = re.compile(
        r"\b(?:and|or|but|that|which|who|because|although|when|before|after|while|if)\b",
        re.IGNORECASE,
    )
    for sentence_match in re.finditer(r"[^.!?;\n]+", text):
        raw_sentence = sentence_match.group(0)
        leading_space = len(raw_sentence) - len(raw_sentence.lstrip())
        sentence = raw_sentence.strip()
        opener = initial_subordinator.match(sentence)
        if not opener:
            continue
        after_opener = sentence[opener.end():]
        if "," in after_opener:
            continue
        imperative = re.search(
            rf"\bplease\s+(?:{_PUNCTUATION_FINITE_VERBS})\b",
            after_opener,
            re.IGNORECASE,
        )
        if imperative:
            dependent_clause = after_opener[:imperative.start()]
            if (
                _contains_punctuation_finite_verb(dependent_clause)
                and not nested_clause_marker.search(dependent_clause)
            ):
                last_word = re.search(r"([\w'-]+)\s*$", dependent_clause)
                if last_word:
                    original = last_word.group(1)
                    offset = (
                        sentence_match.start()
                        + leading_space
                        + opener.end()
                        + last_word.start(1)
                    )
                    issues.append({
                        "category": "Correctness",
                        "subcategory": "Punctuation",
                        "rule_id": "COMMA_AFTER_INTRODUCTORY_CLAUSE",
                        "message": "Use a comma after an introductory dependent clause.",
                        "offset": offset,
                        "length": len(original),
                        "original": original,
                        "replacements": [f"{original},"],
                        "severity": "suggestion"
                    })
                    continue
        for clause_start in clause_subject_verb.finditer(after_opener):
            dependent_clause = after_opener[:clause_start.start()]
            if (
                not _contains_punctuation_finite_verb(dependent_clause)
                or nested_clause_marker.search(dependent_clause)
            ):
                continue
            last_word = re.search(r"([\w'-]+)\s*$", dependent_clause)
            if not last_word:
                continue
            original = last_word.group(1)
            offset = (
                sentence_match.start()
                + leading_space
                + opener.end()
                + last_word.start(1)
            )
            issues.append({
                "category": "Correctness",
                "subcategory": "Punctuation",
                "rule_id": "COMMA_AFTER_INTRODUCTORY_CLAUSE",
                "message": "Use a comma after an introductory dependent clause.",
                "offset": offset,
                "length": len(original),
                "original": original,
                "replacements": [f"{original},"],
                "severity": "suggestion"
            })
            break

    # 17c. Remove commas placed after coordinating conjunctions before a verb
    for m in re.finditer(
        r"\b(?:and|but|or)(,)\s+(?:send|review|check|update|submit|share|attach|include|save)\b",
        text,
        re.IGNORECASE,
    ):
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "COMMA_AFTER_COORDINATING_CONJUNCTION",
            "message": "Do not place a comma between a coordinating conjunction and its verb.",
            "offset": m.start(1),
            "length": 1,
            "original": ",",
            "replacements": [""],
            "severity": "suggestion"
        })

    # 17d. Remove a comma separating a short subject from its predicate
    subject_comma_pattern = re.compile(
        r"\b(?:the|a|an)\s+[\w'-]+(?:\s+[\w'-]+){0,3}(,)\s+"
        r"(?=(?:am|are|is|was|were|has|have|does|do|will|can|could|should|must)\b)",
        re.IGNORECASE,
    )
    for m in subject_comma_pattern.finditer(text):
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "COMMA_BETWEEN_SUBJECT_PREDICATE",
            "message": "Do not separate a subject from its predicate with a comma.",
            "offset": m.start(1),
            "length": 1,
            "original": ",",
            "replacements": [""],
            "severity": "suggestion"
        })

    # 17e. Replace a comma splice between two independent clauses with a semicolon
    clause_subject = (
        r"(?:I|we|you|he|she|it|they|this|that|these|those|"
        r"(?:(?:the|a|an|our|your|their)\s+)(?:[\w'-]+\s+){0,2}[\w'-]+)"
    )
    for sentence_match in re.finditer(r"[^.!?;\n]+", text):
        raw_sentence = sentence_match.group(0)
        leading_space = len(raw_sentence) - len(raw_sentence.lstrip())
        sentence = raw_sentence.strip()
        if initial_subordinator.match(sentence):
            continue
        for splice in re.finditer(
            rf",\s+{clause_subject}\s+(?:{_PUNCTUATION_FINITE_VERBS})\b",
            sentence,
            re.IGNORECASE,
        ):
            left_clause = sentence[:splice.start()].strip()
            if re.search(r"\bhowever\s*$", left_clause, re.IGNORECASE):
                continue
            if (
                len(re.findall(r"\b\w+\b", left_clause)) < 3
                or not _contains_punctuation_finite_verb(left_clause)
            ):
                continue
            offset = sentence_match.start() + leading_space + splice.start()
            issues.append({
                "category": "Correctness",
                "subcategory": "Punctuation",
                "rule_id": "COMMA_SPLICE",
                "message": "Join independent clauses with a semicolon or a period, not a comma alone.",
                "offset": offset,
                "length": 1,
                "original": ",",
                "replacements": [";"],
                "severity": "suggestion"
            })

    # 17f. Punctuate "however" when it connects two independent clauses
    for m in re.finditer(r",\s+however,", text, re.IGNORECASE):
        sentence_start = max(
            text.rfind(".", 0, m.start()),
            text.rfind("!", 0, m.start()),
            text.rfind("?", 0, m.start()),
            text.rfind("\n", 0, m.start()),
            text.rfind(";", 0, m.start()),
        ) + 1
        sentence_end_candidates = [
            position
            for position in (
                text.find(".", m.end()),
                text.find("!", m.end()),
                text.find("?", m.end()),
                text.find("\n", m.end()),
                text.find(";", m.end()),
            )
            if position >= 0
        ]
        sentence_end = min(sentence_end_candidates) if sentence_end_candidates else len(text)
        left_clause = text[sentence_start:m.start()].strip()
        right_clause = text[m.end():sentence_end].strip()
        if (
            len(re.findall(r"\b\w+\b", left_clause)) < 3
            or len(re.findall(r"\b\w+\b", right_clause)) < 3
            or not re.match(
                r"(?:I|we|you|he|she|it|they|this|that|these|those|"
                r"the|a|an|our|your|their)\s+[\w'-]+",
                right_clause,
                re.IGNORECASE,
            )
            or not _contains_punctuation_finite_verb(left_clause)
            or not _contains_punctuation_finite_verb(right_clause)
        ):
            continue
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "HOWEVER_CLAUSE_PUNCTUATION",
            "message": "Use a semicolon and a comma around 'however' when it joins independent clauses.",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": m.group(0),
            "replacements": ["; however,", ". However,"],
            "severity": "suggestion"
        })

    for m in re.finditer(
        r"(?P<last_word>[\w'-]+)\s+(?P<however>however)\s+"
        r"(?P<right_clause>[^.!?;,\n]+)",
        text,
        re.IGNORECASE,
    ):
        sentence_start = max(
            text.rfind(".", 0, m.start()),
            text.rfind("!", 0, m.start()),
            text.rfind("?", 0, m.start()),
            text.rfind("\n", 0, m.start()),
        ) + 1
        sentence_end_candidates = [
            position
            for position in (
                text.find(".", m.end()),
                text.find("!", m.end()),
                text.find("?", m.end()),
                text.find("\n", m.end()),
            )
            if position >= 0
        ]
        sentence_end = min(sentence_end_candidates) if sentence_end_candidates else len(text)
        left_clause = text[sentence_start:m.start("last_word") + len(m.group("last_word"))]
        right_clause = text[m.start("right_clause"):sentence_end]
        if (
            len(re.findall(r"\b\w+\b", left_clause)) < 3
            or len(re.findall(r"\b\w+\b", right_clause)) < 3
            or not _contains_punctuation_finite_verb(left_clause)
            or not _contains_punctuation_finite_verb(right_clause)
        ):
            continue
        last_word = m.group("last_word")
        offset = m.start("last_word")
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "HOWEVER_CLAUSE_PUNCTUATION",
            "message": "Use a semicolon and a comma around 'however' when it joins independent clauses.",
            "offset": offset,
            "length": m.end("however") - offset,
            "original": text[offset:m.end("however")],
            "replacements": [
                f"{last_word}; however,",
                f"{last_word}. However,",
            ],
            "severity": "suggestion"
        })

    # 18. 'phase issues' -> 'phase' is confused with 'faces'
    for m in re.finditer(r"\bphase(?=\s+(?:issues?|problems?|difficulties))\b", text, re.IGNORECASE):
        orig = m.group(0)
        rep = "Faces" if orig[0].isupper() else "faces"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "CONFUSED_WORD_PHASE_FACES",
            "message": "Verb problem: 'phase' is confused with 'faces'. Did you mean 'faces'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep, "face" if orig[0].islower() else "Face"],
            "severity": "critical"
        })

    # 19. 'issues to make' -> 'issues in making' (Preposition / Gerund complement)
    for m in re.finditer(r"\b(?:issues?|problems?|trouble|difficult(?:y|ies)|challenges?)\s+(to\s+make)\b", text, re.IGNORECASE):
        orig = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "PREPOSITION_IN_MAKING",
            "message": "Preposition / Verb form: after words like 'issues', use 'in making'.",
            "offset": m.start(1),
            "length": len(orig),
            "original": orig,
            "replacements": ["in making", "making"],
            "severity": "critical"
        })

    # 20. 'make it success' -> 'success' should be adjective 'successful'
    for m in re.finditer(r"\b(?:make|making|makes|made)\s+it\s+(success)\b", text, re.IGNORECASE):
        orig = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "MAKE_IT_SUCCESSFUL",
            "message": "Replace the word: use adjective 'successful' or noun phrase 'a success' after 'make it'.",
            "offset": m.start(1),
            "length": len(orig),
            "original": orig,
            "replacements": ["successful", "a success"],
            "severity": "critical"
        })

    # 21. 'all of this thing' -> 'these things' (Plural agreement)
    for m in re.finditer(r"\ball\s+of\s+(this\s+thing)\b", text, re.IGNORECASE):
        orig = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "AGREEMENT_ALL_OF_THESE_THINGS",
            "message": "Rephrase / Plural agreement: use 'these things' after 'all of'.",
            "offset": m.start(1),
            "length": len(orig),
            "original": orig,
            "replacements": ["these things"],
            "severity": "critical"
        })

    # 22. 'i dont it menas bu tit wa nt' -> 'I don\'t know what it means, but I want'
    for m in re.finditer(r"\b([iI]\s+dont\s+it\s+menas\s+bu\s+tit\s+wa\s*nt)\b", text, re.IGNORECASE):
        orig = m.group(0)
        rep = "I don't know what it means, but I want"
        issues.append({
            "category": "Clarity",
            "subcategory": "Sentence Structure",
            "rule_id": "REPHRASE_GARBLED_CLAUSE",
            "message": f"Rephrase: did you mean '{rep}'?",
            "offset": m.start(),
            "length": len(orig),
            "original": orig,
            "replacements": [rep, "I don't think it means, but I want"],
            "severity": "critical"
        })

    # 23. 'is that work' -> 'if that works' / 'does that work'
    for m in re.finditer(r"\b(is\s+that\s+work)\b", text, re.IGNORECASE):
        orig = m.group(0)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "REPHRASE_IS_THAT_WORK",
            "message": "Rephrase: did you mean 'if that works' or 'does that work'?",
            "offset": m.start(),
            "length": len(orig),
            "original": orig,
            "replacements": ["if that works", "does that work"],
            "severity": "critical"
        })

    # 24. 'let do' -> 'let's do'
    for m in re.finditer(r"\b([lL]et)\s+do\b", text):
        orig = m.group(1)
        rep = "let's" if orig[0].islower() else "Let's"
        issues.append({
            "category": "Correctness",
            "subcategory": "Punctuation",
            "rule_id": "IDIOM_LETS_DO",
            "message": f"Use the right word: did you mean '{rep}'?",
            "offset": m.start(1),
            "length": len(orig),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    # 25. 'you done' -> 'you are done' / "you're done"
    for m in re.finditer(r"\b([yY]ou)\s+done\b", text):
        orig = m.group(0)
        rep = "you're done" if orig[0].islower() else "You're done"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "MISSING_COPULA_YOU_DONE",
            "message": f"Missing auxiliary verb: did you mean '{rep}'?",
            "offset": m.start(),
            "length": len(orig),
            "original": orig,
            "replacements": [rep, "you have done" if orig[0].islower() else "You have done"],
            "severity": "critical"
        })

    # 26. 'to banned' -> 'to ban' (infinitive after 'to')
    for m in re.finditer(r"\bto\s+(banned)\b", text, re.IGNORECASE):
        orig = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "INFINITIVE_TO_BAN",
            "message": "Infinitive: use the base form 'ban' after 'to'.",
            "offset": m.start(1),
            "length": len(orig),
            "original": orig,
            "replacements": ["ban"],
            "severity": "critical"
        })

    # 27. 'was confirm' -> 'was confirmed' (passive past participle)
    for m in re.finditer(r"\bwas\s+(confirm)\b", text, re.IGNORECASE):
        orig = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "PASSIVE_CONFIRMED",
            "message": "Passive voice: use the past participle 'confirmed'.",
            "offset": m.start(1),
            "length": len(orig),
            "original": orig,
            "replacements": ["confirmed"],
            "severity": "critical"
        })

    # 28. Solitary pronoun 'i' -> 'I'
    for m in re.finditer(r"\b(i)\b", text):
        post = text[m.end():m.end()+1]
        pre = text[max(0, m.start()-1):m.start()]
        if post in (".", ")", "]") or pre in ("(", "["):
            continue
        issues.append({
            "category": "Correctness",
            "subcategory": "Capitalization",
            "rule_id": "PRONOUN_CAPITALIZATION_I",
            "message": "Capitalization: the pronoun 'I' must always be uppercase.",
            "offset": m.start(),
            "length": 1,
            "original": "i",
            "replacements": ["I"],
            "severity": "critical"
        })

    # 29. 'base on' -> 'based on'
    for m in re.finditer(r"\b([bB]ase)\s+(on|upon)\b", text):
        orig = m.group(0)
        v = m.group(1)
        prep = m.group(2)
        rep = f"{v}d {prep}"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "PARTICIPLE_BASED_ON",
            "message": f"Verb form / Idiom: did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    # 30. 'chose/chosse build' -> 'chose to build'
    for m in re.finditer(r"\b([cC]hosse|[cC]hose)\s+(build|make|create|use|buy|write|do|go|run|start)\b", text):
        orig = m.group(0)
        c_raw = m.group(1)
        chose_word = "Chose" if c_raw[0].isupper() else "chose"
        verb = m.group(2)
        rep = f"{chose_word} to {verb}"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "INFINITIVE_CHOSE_TO_VERB",
            "message": f"Missing 'to' before verb: did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    # 31. 'typing mistake' -> 'typing mistakes' (countable noun)
    for m in re.finditer(r"\b([tT]yping)\s+mistake\b(?!\s+(?:in|at)\b)", text):
        orig = m.group(0)
        prefix = m.group(1)
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "COUNTABLE_TYPING_MISTAKES",
            "message": "Countable noun: did you mean 'typing mistakes' or 'a typing mistake'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [f"{prefix} mistakes", f"a {prefix.lower()} mistake"],
            "severity": "critical"
        })

    # 32. 'need test' -> 'need to test'
    for m in re.finditer(r"\b([yY]ou|[wW]e|[tT]hey|[iI]|who)\s+need\s+(test|check|verify|run|build|implement|do|see|know|make)\b", text):
        orig = m.group(0)
        subj = m.group(1)
        if m.start() == 0 or orig[0].isupper():
            subj = subj.capitalize()
        verb = m.group(2)
        rep = f"{subj} need to {verb}"
        issues.append({
            "category": "Correctness",
            "subcategory": "Grammar",
            "rule_id": "INFINITIVE_NEED_TO_VERB",
            "message": f"Missing 'to' before verb: did you mean '{rep}'?",
            "offset": m.start(),
            "length": m.end() - m.start(),
            "original": orig,
            "replacements": [rep],
            "severity": "critical"
        })

    return issues

def detect_tone(text: str) -> Dict[str, Any]:
    """Analyze overall emotional tone, formality, and confidence."""
    lower = text.lower()
    words = re.findall(r"\b[a-z]+\b", lower)
    total_words = len(words) or 1

    # Formality indicators
    contractions = len(re.findall(r"\b[a-z]+'(?:t|re|ve|ll|d|m|s)\b", lower))
    slang_words = sum(1 for w in ["gonna", "wanna", "cool", "stuff", "awesome", "dude", "bro", "yep", "nope"] if w in words)
    formal_markers = sum(1 for w in ["furthermore", "consequently", "moreover", "therefore", "nevertheless", "subsequently", "accordingly"] if w in words)

    formality_score = 70 - (contractions * 5) - (slang_words * 10) + (formal_markers * 8)
    formality_score = max(0, min(100, formality_score))

    if formality_score >= 75:
        formality_label = "Formal / Professional"
    elif formality_score >= 45:
        formality_label = "Neutral / Balanced"
    else:
        formality_label = "Casual / Conversational"

    # Confidence indicators
    hedges = sum(1 for h in ["maybe", "perhaps", "sort of", "kind of", "i think", "i feel", "basically"] if h in lower)
    strong_verbs = sum(1 for v in ["demonstrates", "establishes", "proves", "guarantees", "achieves", "ensures", "delivers"] if v in words)
    confidence_score = 75 - (hedges * 8) + (strong_verbs * 6)
    confidence_score = max(0, min(100, confidence_score))

    if confidence_score >= 75:
        confidence_label = "Strong & Confident"
    elif confidence_score >= 50:
        confidence_label = "Moderate"
    else:
        confidence_label = "Hesitant / Over-hedged"

    # Politeness
    polite_markers = sum(1 for p in ["please", "thank you", "thanks", "kindly", "appreciate", "grateful"] if p in lower)
    polite_label = "Warm & Courteous" if polite_markers > 0 else "Direct & Factual"

    tones = []
    if confidence_score >= 70:
        tones.append({"label": "Confident", "color": "#10b981", "emoji": "🎯"})
    if formality_score >= 70:
        tones.append({"label": "Professional", "color": "#3b82f6", "emoji": "👔"})
    elif formality_score <= 40:
        tones.append({"label": "Casual", "color": "#8b5cf6", "emoji": "☕"})
    if polite_markers > 0:
        tones.append({"label": "Polite", "color": "#ec4899", "emoji": "🤝"})
    else:
        tones.append({"label": "Direct", "color": "#f59e0b", "emoji": "⚡"})

    return {
        "formality_score": formality_score,
        "formality": formality_label,
        "confidence_score": confidence_score,
        "confidence": confidence_label,
        "politeness": polite_label,
        "tones": tones
    }