#!/usr/bin/env python3
"""
score_document.py — Parse a document, split into sentences, and score each
sentence across three political dimensions using the NLI-based scorers.

Usage:
    python score_document.py <input_file> [--output <output_csv>] [--text-column <col>]

Supported file types: .txt  .md  .csv  .pdf  .docx

Output CSV columns:
    uid                     — <filename_stem>_<index> (e.g. speech_0042)
    sentence                — raw sentence text
    lr_score                — Left–Right economic score (0–10; 'NA' if not relevant)
    lr_interpretation       — label (e.g. "Center Right")
    lr_confidence           — model confidence
    lib_score               — Liberal–Illiberal score (0–10; 'NA' if not relevant)
    lib_interpretation      — label (e.g. "Strong Support")
    lib_confidence          — model confidence
    pop_score               — Populist–Pluralist score (0–10; 'NA' if not relevant)
    pop_interpretation      — label (e.g. "Populist")
    pop_confidence          — model confidence
"""

import sys
import re
import csv
import logging
import argparse
from pathlib import Path

# ── Put the project root on sys.path so `classifier.*` relative imports work ──
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from classifier.alternative import LeftRightEconomicScorer
from classifier.alternativeLib import LiberalIlliberalScorer
from classifier.alternativePop import PopulismPluralismScorer

logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


# ── Sentence splitter ──────────────────────────────────────────────────────────

# Common abbreviations whose trailing period should NOT end a sentence
_ABBREV_RE = re.compile(
    r'\b(Mr|Mrs|Ms|Dr|Prof|Sr|Jr|Lt|Col|Gen|Sgt|Cpl|Pvt'
    r'|Inc|Ltd|Corp|Co|Dept|vs|etc|e\.g|i\.e|pp|St|Ave|Blvd'
    r'|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec'
    r'|U\.S|U\.K|U\.N|E\.U|vol|no|approx)\.',
    re.IGNORECASE,
)

_PLACEHOLDER = '\x00'


def split_sentences(text):
    """Split *text* into sentences using a regex heuristic.

    Protects common abbreviations so they are not split on.
    Returns a list of non-empty strings.
    """
    # Replace abbreviation periods with a safe placeholder
    protected = _ABBREV_RE.sub(lambda m: m.group(0).replace('.', _PLACEHOLDER), text)

    # Split after sentence-ending punctuation followed by whitespace + uppercase/quote/bracket
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z"\'(\[])', protected)

    sentences = []
    for part in parts:
        sentence = part.replace(_PLACEHOLDER, '.').strip()
        if sentence:
            sentences.append(sentence)

    return sentences if sentences else [text.strip()]


# ── File parsers ───────────────────────────────────────────────────────────────

def _parse_txt(path):
    return path.read_text(encoding='utf-8', errors='replace')


def _parse_md(path):
    """Read Markdown and strip the most common formatting characters."""
    text = path.read_text(encoding='utf-8', errors='replace')
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)   # headings
    text = re.sub(r'\*{1,2}([^*]+)\*{1,2}', r'\1', text)         # bold/italic
    text = re.sub(r'_{1,2}([^_]+)_{1,2}', r'\1', text)           # underline
    text = re.sub(r'`[^`]+`', '', text)                            # inline code
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)         # links
    return text


def _parse_csv(path, text_column=None):
    """Concatenate text from a CSV column into a single string."""
    import pandas as pd
    df = pd.read_csv(path)

    if text_column:
        if text_column not in df.columns:
            raise ValueError(
                f"Column '{text_column}' not found. "
                f"Available columns: {list(df.columns)}"
            )
        col = text_column
    else:
        str_cols = df.select_dtypes(include='object').columns.tolist()
        if not str_cols:
            raise ValueError("No text columns found in the CSV.")
        col = max(str_cols, key=lambda c: df[c].dropna().str.len().mean())
        print(f"Auto-selected text column: '{col}'")

    return ' '.join(df[col].dropna().astype(str).tolist())


def _parse_pdf(path):
    """Extract text from a PDF, trying pdfplumber then PyPDF2."""
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            return '\n'.join(page.extract_text() or '' for page in pdf.pages)
    except ImportError:
        pass

    try:
        import PyPDF2
        with open(path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            return '\n'.join(page.extract_text() or '' for page in reader.pages)
    except ImportError as exc:
        raise ImportError(
            "PDF parsing requires 'pdfplumber' or 'PyPDF2'.\n"
            "Install with:  pip install pdfplumber"
        ) from exc


def _parse_docx(path):
    try:
        from docx import Document
    except ImportError as exc:
        raise ImportError(
            "DOCX parsing requires 'python-docx'.\n"
            "Install with:  pip install python-docx"
        ) from exc
    doc = Document(path)
    return '\n'.join(para.text for para in doc.paragraphs)


_PARSERS = {
    '.txt':  _parse_txt,
    '.md':   _parse_md,
    '.csv':  _parse_csv,
    '.pdf':  _parse_pdf,
    '.docx': _parse_docx,
}


def parse_file(path, text_column=None):
    """Dispatch to the correct parser based on file extension."""
    ext = path.suffix.lower()
    if ext not in _PARSERS:
        raise ValueError(
            f"Unsupported file type: '{ext}'.\n"
            f"Supported types: {', '.join(_PARSERS)}"
        )
    if ext == '.csv':
        return _PARSERS[ext](path, text_column)
    return _PARSERS[ext](path)


# ── Scoring ────────────────────────────────────────────────────────────────────

def _fmt(value):
    """Format a numeric score to 4 d.p., or pass through 'NA'/'ERROR'."""
    if isinstance(value, (int, float)):
        return round(float(value), 4)
    return value


def score_sentence(sentence, lr_scorer, lib_scorer, pop_scorer):
    """Return a flat dict of scores for all three dimensions."""
    lr  = lr_scorer.score_left_right(sentence)
    lib = lib_scorer.score_liberal_illiberal(sentence)
    pop = pop_scorer.score_populism_pluralism(sentence)

    return {
        'lr_score':           _fmt(lr['score']),
        'lr_interpretation':  lr['interpretation'],
        'lr_confidence':      _fmt(lr['confidence']) if lr.get('is_relevant') else 'NA',
        'lib_score':          _fmt(lib['score']),
        'lib_interpretation': lib['interpretation'],
        'lib_confidence':     _fmt(lib['confidence']) if lib.get('is_relevant') else 'NA',
        'pop_score':          _fmt(pop['score']),
        'pop_interpretation': pop['interpretation'],
        'pop_confidence':     _fmt(pop['confidence']) if pop.get('is_relevant') else 'NA',
    }


# ── CLI ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description='Score document sentences across three political dimensions.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        'input_file',
        help='Path to the document to analyse (.txt, .md, .csv, .pdf, .docx)',
    )
    parser.add_argument(
        '--output', '-o',
        help='Output CSV file path (default: <input_stem>_scores.csv next to input)',
    )
    parser.add_argument(
        '--text-column', '-c',
        dest='text_column',
        help='Column name containing the text (CSV input only)',
    )
    parser.add_argument(
        '--min-words',
        type=int,
        default=4,
        metavar='N',
        help='Minimum word count to include a sentence (default: 4)',
    )
    args = parser.parse_args()

    input_path = Path(args.input_file).resolve()
    if not input_path.exists():
        print(f"Error: file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    output_path = (
        Path(args.output)
        if args.output
        else input_path.parent / f"{input_path.stem}_scores.csv"
    )

    # ── Parse ──────────────────────────────────────────────────────────────────
    print(f"Parsing '{input_path.name}' (type: {input_path.suffix.lower()}) ...")
    text = parse_file(input_path, text_column=args.text_column)

    # ── Sentence split ─────────────────────────────────────────────────────────
    all_sentences = split_sentences(text)
    sentences = [s for s in all_sentences if len(s.split()) >= args.min_words]
    print(f"{len(sentences)} sentences found "
          f"({len(all_sentences) - len(sentences)} skipped, "
          f"fewer than {args.min_words} words).")

    if not sentences:
        print("No sentences to score. Exiting.", file=sys.stderr)
        sys.exit(1)

    # ── Safe UID stem: replace non-alphanumeric chars with underscores ─────────
    uid_stem = re.sub(r'[^A-Za-z0-9]', '_', input_path.stem)

    # ── Load models (shared cache — loaded once across all three scorers) ──────
    print("Loading models (first run will download weights) ...")
    lr_scorer  = LeftRightEconomicScorer()
    lib_scorer = LiberalIlliberalScorer()
    pop_scorer = PopulismPluralismScorer()
    print("Models ready.\n")

    # ── Score and write CSV ────────────────────────────────────────────────────
    fieldnames = [
        'uid', 'sentence',
        'lr_score', 'lr_interpretation', 'lr_confidence',
        'lib_score', 'lib_interpretation', 'lib_confidence',
        'pop_score', 'pop_interpretation', 'pop_confidence',
    ]

    total = len(sentences)
    errors = 0

    with open(output_path, 'w', newline='', encoding='utf-8') as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()

        for i, sentence in enumerate(sentences, start=1):
            uid = f"{uid_stem}_{i:04d}"
            preview = sentence[:80] + ('...' if len(sentence) > 80 else '')
            print(f"[{i}/{total}] {preview}")

            try:
                scores = score_sentence(sentence, lr_scorer, lib_scorer, pop_scorer)
            except (RuntimeError, ValueError, KeyError) as exc:
                logger.warning("Error scoring %s: %s", uid, exc)
                scores = {k: 'ERROR' for k in fieldnames if k not in ('uid', 'sentence')}
                errors += 1

            writer.writerow({'uid': uid, 'sentence': sentence, **scores})

    print(f"\nFinished. {total - errors}/{total} sentences scored successfully.")
    print(f"Results saved to: {output_path}")


if __name__ == '__main__':
    main()
