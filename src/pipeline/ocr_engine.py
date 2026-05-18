"""OCR engine wrapper with image preprocessing for document digitisation.

Supports Tesseract OCR with adaptive preprocessing to handle scanned
trade-finance documents that are often noisy, skewed, or low-contrast.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

import cv2
import numpy as np
import pytesseract
from PIL import Image

from src.config.settings import settings

logger = logging.getLogger(__name__)


@dataclass
class OCRPage:
    """OCR output for a single page."""

    page_number: int
    text: str
    confidence: float
    word_boxes: list[dict] = field(default_factory=list)


@dataclass
class OCRResult:
    """Aggregate OCR result for an entire document."""

    pages: list[OCRPage]
    full_text: str
    mean_confidence: float
    processing_time_ms: float


class OCREngine:
    """Tesseract-based OCR engine with preprocessing pipeline.

    Preprocessing steps
    -------------------
    1. Convert to greyscale
    2. Adaptive thresholding (Gaussian)
    3. Noise removal via morphological opening
    4. Optional deskew using Hough line detection
    """

    def __init__(self) -> None:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_path
        self._language = settings.ocr_language
        self._dpi = settings.ocr_dpi

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def process_image(self, image_path: str | Path) -> OCRResult:
        """Run OCR on a single image file (PNG, JPG, TIFF)."""
        start = time.perf_counter()
        img = cv2.imread(str(image_path))
        if img is None:
            raise ValueError(f"Unable to read image at {image_path}")

        preprocessed = self._preprocess(img)
        page = self._extract_text(preprocessed, page_number=1)
        elapsed = (time.perf_counter() - start) * 1000

        return OCRResult(
            pages=[page],
            full_text=page.text,
            mean_confidence=page.confidence,
            processing_time_ms=round(elapsed, 2),
        )

    def process_pdf(self, pdf_path: str | Path) -> OCRResult:
        """Convert PDF pages to images and run OCR on each page."""
        from PyPDF2 import PdfReader

        start = time.perf_counter()
        reader = PdfReader(str(pdf_path))
        pages: list[OCRPage] = []

        for idx, pdf_page in enumerate(reader.pages):
            text = pdf_page.extract_text() or ""
            if text.strip():
                # Native text layer present -- no OCR needed
                pages.append(OCRPage(page_number=idx + 1, text=text, confidence=1.0))
            else:
                logger.info("Page %d has no text layer; falling back to image OCR.", idx + 1)
                page_image = self._pdf_page_to_image(pdf_path, idx)
                preprocessed = self._preprocess(page_image)
                pages.append(self._extract_text(preprocessed, page_number=idx + 1))

        full_text = "\n\n".join(p.text for p in pages)
        mean_conf = sum(p.confidence for p in pages) / max(len(pages), 1)
        elapsed = (time.perf_counter() - start) * 1000

        return OCRResult(
            pages=pages,
            full_text=full_text,
            mean_confidence=round(mean_conf, 4),
            processing_time_ms=round(elapsed, 2),
        )

    def process_file(self, file_path: str | Path) -> OCRResult:
        """Auto-detect file type and route to the appropriate processor."""
        path = Path(file_path)
        if path.suffix.lower() == ".pdf":
            return self.process_pdf(path)
        return self.process_image(path)

    def process_bytes(self, data: bytes | BinaryIO, filename: str) -> OCRResult:
        """Process raw bytes (e.g. from an upload stream)."""
        if hasattr(data, "read"):
            data = data.read()

        suffix = Path(filename).suffix.lower()
        tmp_path = settings.storage_path / f"_tmp_ocr{suffix}"
        tmp_path.write_bytes(data)
        try:
            return self.process_file(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)

    # ------------------------------------------------------------------
    # Preprocessing
    # ------------------------------------------------------------------

    def _preprocess(self, image: np.ndarray) -> np.ndarray:
        """Apply preprocessing pipeline to improve OCR accuracy."""
        grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

        # Adaptive threshold
        binary = cv2.adaptiveThreshold(
            grey, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 7
        )

        # Noise removal
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)

        # Deskew
        cleaned = self._deskew(cleaned)

        return cleaned

    @staticmethod
    def _deskew(image: np.ndarray, max_angle: float = 10.0) -> np.ndarray:
        """Correct small rotational skew using Hough line detection."""
        edges = cv2.Canny(image, 50, 150, apertureSize=3)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=100, minLineLength=100, maxLineGap=10)

        if lines is None:
            return image

        angles: list[float] = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            angle = np.degrees(np.arctan2(y2 - y1, x2 - x1))
            if abs(angle) < max_angle:
                angles.append(angle)

        if not angles:
            return image

        median_angle = float(np.median(angles))
        h, w = image.shape[:2]
        rotation_matrix = cv2.getRotationMatrix2D((w / 2, h / 2), median_angle, 1.0)
        rotated = cv2.warpAffine(image, rotation_matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        return rotated

    # ------------------------------------------------------------------
    # Text Extraction
    # ------------------------------------------------------------------

    def _extract_text(self, image: np.ndarray, page_number: int) -> OCRPage:
        """Run Tesseract on a preprocessed image and collect word-level data."""
        custom_config = f"--oem 3 --psm 6 -l {self._language}"
        data = pytesseract.image_to_data(image, config=custom_config, output_type=pytesseract.Output.DICT)

        words: list[str] = []
        confidences: list[float] = []
        word_boxes: list[dict] = []

        for i, text in enumerate(data["text"]):
            conf = int(data["conf"][i])
            if conf < 0 or not text.strip():
                continue
            words.append(text)
            confidences.append(conf / 100.0)
            word_boxes.append({
                "text": text,
                "confidence": conf / 100.0,
                "x": data["left"][i],
                "y": data["top"][i],
                "w": data["width"][i],
                "h": data["height"][i],
            })

        full_text = pytesseract.image_to_string(image, config=custom_config)
        mean_conf = sum(confidences) / max(len(confidences), 1)

        return OCRPage(
            page_number=page_number,
            text=full_text.strip(),
            confidence=round(mean_conf, 4),
            word_boxes=word_boxes,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _pdf_page_to_image(pdf_path: str | Path, page_index: int) -> np.ndarray:
        """Render a single PDF page to an OpenCV image array.

        Uses a simple Pillow-based fallback.  In production, consider
        ``pdf2image`` backed by Poppler for higher fidelity.
        """
        try:
            from pdf2image import convert_from_path

            images = convert_from_path(str(pdf_path), first_page=page_index + 1, last_page=page_index + 1, dpi=300)
            return cv2.cvtColor(np.array(images[0]), cv2.COLOR_RGB2BGR)
        except ImportError:
            logger.warning("pdf2image not installed; creating blank placeholder for page %d", page_index + 1)
            return np.full((2480, 3508), 255, dtype=np.uint8)
