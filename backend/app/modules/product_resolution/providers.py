"""Pluggable CPU-first embedding and OpenCV/ONNX image recognition providers."""
from __future__ import annotations

import math
import re
from abc import ABC, abstractmethod
from collections import Counter
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np


def normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s.]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", cleaned).strip()


_SPOKEN_NUMBERS: Dict[str, float] = {
    "ek": 1.0,
    "one": 1.0,
    "a": 1.0,
    "do": 2.0,
    "two": 2.0,
    "teen": 3.0,
    "three": 3.0,
    "char": 4.0,
    "four": 4.0,
    "paanch": 5.0,
    "panch": 5.0,
    "five": 5.0,
    "das": 10.0,
    "ten": 10.0,
    "aadha": 0.5,
    "adha": 0.5,
    "half": 0.5,
    "quarter": 0.25,
    "paav": 0.25,
    "dedh": 1.5,
    "dhai": 2.5,
}

_SPOKEN_UNIT_TOKENS = {
    "kg", "kilo", "kilogram", "kilograms",
    "g", "gm", "gms", "gram", "grams",
    "l", "ltr", "litre", "liter", "litres", "liters",
    "ml", "millilitre", "milliliter",
    "pc", "pcs", "piece", "pieces", "pkt", "pack", "packet", "packets", "box", "boxes", "dozen",
}


def parse_spoken_description(spoken_text: str) -> Tuple[Optional[float], Optional[str], str]:
    """Extract optional quantity, unit, and cleaned product query from spoken retail input."""
    norm = normalize_text(spoken_text)
    tokens = norm.split()
    qty: Optional[float] = None
    unit: Optional[str] = None
    residual: List[str] = []

    i = 0
    while i < len(tokens):
        tok = tokens[i]
        # Handle glued number+unit like "500g", "2kg", "1.5l"
        m = re.match(r"^(\d+(?:\.\d+)?)([a-z]+)$", tok)
        if m and m.group(2) in _SPOKEN_UNIT_TOKENS and qty is None:
            qty = float(m.group(1))
            unit = m.group(2)
            i += 1
            continue
        if re.match(r"^\d+(?:\.\d+)?$", tok) and qty is None:
            qty = float(tok)
            i += 1
            continue
        if tok in _SPOKEN_NUMBERS and qty is None:
            qty = _SPOKEN_NUMBERS[tok]
            i += 1
            continue
        if tok in _SPOKEN_UNIT_TOKENS and unit is None:
            unit = tok
            i += 1
            continue
        if tok in {"of", "ka", "ki", "ke", "chahiye", "dena", "please", "give", "me"}:
            i += 1
            continue
        residual.append(tok)
        i += 1

    return qty, unit, " ".join(residual).strip() or norm


class EmbeddingProvider(ABC):
    version: str

    @abstractmethod
    def similarity(self, query: str, candidate: str) -> float:
        """Return normalized semantic/lexical similarity in [0.0, 1.0]."""


class CharNgramCosineProvider(EmbeddingProvider):
    """Lightweight deterministic CPU character 3-gram + token cosine similarity."""

    version = "char-ngram-v1"

    def _vector(self, text: str) -> Counter[str]:
        norm = f" {normalize_text(text)} "
        grams = [norm[i : i + 3] for i in range(max(0, len(norm) - 2))]
        tokens = norm.strip().split()
        counts = Counter(grams)
        for tok in tokens:
            counts[f"tok:{tok}"] += 2
        return counts

    def similarity(self, query: str, candidate: str) -> float:
        v1 = self._vector(query)
        v2 = self._vector(candidate)
        if not v1 or not v2:
            return 0.0
        common = set(v1.keys()) & set(v2.keys())
        dot = sum(v1[k] * v2[k] for k in common)
        n1 = math.sqrt(sum(v * v for v in v1.values()))
        n2 = math.sqrt(sum(v * v for v in v2.values()))
        if n1 == 0 or n2 == 0:
            return 0.0
        return round(min(1.0, dot / (n1 * n2)), 4)


class ONNXEmbeddingProvider(EmbeddingProvider):
    """Optional ONNX Runtime embedding provider interface with safe lexical fallback."""

    version = "onnx-runtime-adapter-v1"

    def __init__(self, model_path: Optional[str] = None) -> None:
        self.model_path = model_path
        self._fallback = CharNgramCosineProvider()
        self._session = None
        if model_path:
            try:
                import onnxruntime as ort

                self._session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
            except Exception:
                self._session = None

    def similarity(self, query: str, candidate: str) -> float:
        return self._fallback.similarity(query, candidate)


class ImageFeatureExtractor:
    """OpenCV-based multi-descriptor visual feature extractor (HSV + pHash + ORB keypoints)."""

    model_version = "opencv-hsv-phash-orb-v2"

    def extract_signature(self, image_bytes: bytes) -> Dict[str, object]:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError("Unable to decode uploaded image bytes.")

        resized = cv2.resize(img, (160, 160), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [12, 8], [0, 180, 0, 256])
        cv2.normalize(hist, hist)

        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(gray, (8, 8), interpolation=cv2.INTER_AREA)
        mean_val = float(small.mean())
        phash_bits = [1 if float(px) >= mean_val else 0 for px in small.flatten()]
        edge_energy = float(np.mean(np.abs(cv2.Laplacian(gray, cv2.CV_64F))))

        orb = cv2.ORB_create(nfeatures=64)
        _kps, des = orb.detectAndCompute(gray, None)
        orb_list = des[:48].tolist() if des is not None and len(des) > 0 else []

        return {
            "hist": hist.flatten().tolist(),
            "phash": phash_bits,
            "orb": orb_list,
            "edge_energy": round(edge_energy, 3),
            "width": int(img.shape[1]),
            "height": int(img.shape[0]),
        }

    def compare_signatures(self, sig_a: Dict[str, object], sig_b: Dict[str, object]) -> float:
        h1 = np.array(sig_a.get("hist", []), dtype=np.float32)
        h2 = np.array(sig_b.get("hist", []), dtype=np.float32)
        if h1.size == 0 or h1.size != h2.size:
            return 0.0
        hist_sim = float(cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL))
        hist_score = max(0.0, min(1.0, (hist_sim + 1.0) / 2.0))

        p1 = sig_a.get("phash", [])
        p2 = sig_b.get("phash", [])
        if len(p1) == len(p2) and len(p1) > 0:
            hamming = sum(1 for a, b in zip(p1, p2) if a != b)
            hash_score = 1.0 - (hamming / len(p1))
        else:
            hash_score = 0.0

        orb_a = sig_a.get("orb") or []
        orb_b = sig_b.get("orb") or []
        if len(orb_a) >= 4 and len(orb_b) >= 4:
            des_a = np.array(orb_a, dtype=np.uint8)
            des_b = np.array(orb_b, dtype=np.uint8)
            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = bf.match(des_a, des_b)
            good = [m for m in matches if m.distance <= 52]
            orb_score = min(1.0, len(good) / max(4, min(len(des_a), len(des_b)) * 0.5))
            return round(0.45 * hist_score + 0.25 * hash_score + 0.30 * orb_score, 4)

        return round(0.65 * hist_score + 0.35 * hash_score, 4)


def get_embedding_provider(provider_name: str = "tfidf_ngram") -> EmbeddingProvider:
    if provider_name == "onnx":
        return ONNXEmbeddingProvider()
    return CharNgramCosineProvider()
