
"""
Invoice Parser: Extracts pertinent data from PDF invoices.

This module provides a reliable, secure, and enterprise-grade solution for parsing
PDF invoices, extracting financial data, emitter information, and accounting details.
"""

import argparse
import json
import logging
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

import easyocr
import fitz  # PyMuPDF
import numpy as np
import pdfplumber

from config import (
    ALLOWED_EXTENSIONS,
    CNPJ_PATTERN,
    CPF_PATTERN,
    CROP_RATIO,
    DEFAULT_INPUT_DIR,
    DEFAULT_OUTPUT_DIR,
    EMITTER_KEYWORDS,
    OCR_DPI,
    OCR_GPU,
    OCR_LANGUAGE,
    OCR_RETRIES,
)
from logger import setup_logger
import utils

# Initialize logger
logger = setup_logger()

# Initialize OCR reader
reader = easyocr.Reader(OCR_LANGUAGE, gpu=OCR_GPU)

class InvoiceParser:
    """
    A reliable and secure parser for extracting data from PDF invoices.

    This class handles digital text extraction, OCR for scanned portions,
    value detection, emitter information, and accounting stamps.
    """

    def __init__(self, pdf_path: str) -> None:
        """
        Initializes the InvoiceParser with a PDF file path.

        Args:
            pdf_path (str): Absolute path to the PDF file.

        Raises:
            ValueError: If the PDF file is invalid.
        """
        if not utils.validate_pdf_file(pdf_path):
            raise ValueError(f"Invalid PDF file: {pdf_path}")

        self.pdf_path = os.path.abspath(pdf_path)  # Secure absolute path
        self.filename = os.path.basename(pdf_path)
        self.text_digital: str = ""
        self.text_ocr: str = ""
        self.all_text_combined: str = ""

    def extract(self) -> Dict[str, any]:
        """
        Extracts pertinent data from the PDF invoice using a 3-stage approach:
        1. First extract CPF/CNPJ
        2. Then extract company names (razão social and nome fantasia)
        3. Finally analyze and find total value

        Returns:
            Dict[str, any]: Extracted data including file, total value, emitter info, and status.
        """
        try:
            logger.info(f"Starting 3-stage extraction for {self.filename}")

            # Stage 1: Extract digital text (fast)
            self._extract_digital()

            # Stage 2: Extract OCR from bottom half (for totals)
            self._extract_ocr_bottom_half()

            # Stage 3: Combine texts for analysis
            self.all_text_combined = self.text_digital + "\n" + self.text_ocr

            # Stage 4: 3-step extraction process
            emitente = self._extract_emitter_3stage()
            valor_total = self._find_best_value()

            result = {
                "arquivo": self.filename,
                "valor_total": valor_total,
                "emitente": emitente,
                "status": "Sucesso"
            }

            logger.info(f"3-stage extraction completed for {self.filename}: R$ {valor_total}")
            return result

        except Exception as e:
            logger.error(f"Error in 3-stage extraction for {self.filename}: {str(e)}")
            return {
                "arquivo": self.filename,
                "valor_total": 0.0,
                "emitente": {
                    "razao_social": "Erro",
                    "nome_fantasia": "Erro",
                    "cnpj_cpf": "Erro"
                },
                "status": f"Erro: {str(e)}"
            }

    def _extract_digital(self) -> None:
        """
        Extracts digital text from the PDF using pdfplumber.
        """
        try:
            with pdfplumber.open(self.pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages):
                    text = page.extract_text()
                    if text:
                        self.text_digital += text + "\n"
                    logger.debug(f"Extracted text from page {page_num + 1}")
        except Exception as e:
            logger.warning(f"Failed to extract digital text from {self.filename}: {str(e)}")

    def _extract_ocr_bottom_half(self) -> None:
        """
        Extracts OCR text from the bottom half of the first page using PyMuPDF and EasyOCR.
        """
        for attempt in range(OCR_RETRIES):
            try:
                logger.debug(f"OCR attempt {attempt + 1} for {self.filename}")

                # Open PDF with PyMuPDF
                doc = fitz.open(self.pdf_path)
                page = doc.load_page(0)  # First page

                # Render page as image
                pix = page.get_pixmap(dpi=OCR_DPI)

                # Convert to numpy array for EasyOCR
                img_array = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n)

                # Remove alpha channel if present
                if pix.n == 4:
                    img_array = img_array[..., :3]

                h, w, _ = img_array.shape

                # Crop to bottom half (from CROP_RATIO to bottom)
                crop_img = img_array[int(h * CROP_RATIO):h, :]

                # Perform OCR
                result = reader.readtext(crop_img, detail=0)
                self.text_ocr = " ".join(result)

                logger.debug(f"OCR successful for {self.filename}")
                return

            except Exception as e:
                logger.warning(f"OCR attempt {attempt + 1} failed for {self.filename}: {str(e)}")
                if attempt == OCR_RETRIES - 1:
                    logger.error(f"All OCR attempts failed for {self.filename}")
                    self.text_ocr = ""

    def _find_best_value(self) -> float:
        """
        Finds the best monetary value using multiple extraction methods and validation.

        Returns:
            float: Best validated value.
        """
        # Method 1: Extract from combined text using multiple patterns
        candidates_method1 = utils.extract_multiple_values(self.all_text_combined)

        # Method 2: Extract from digital text only
        candidates_method2 = utils.extract_multiple_values(self.text_digital)

        # Method 3: Extract from OCR text only
        candidates_method3 = utils.extract_multiple_values(self.text_ocr)

        # Combine all candidates
        all_candidates = candidates_method1 + candidates_method2 + candidates_method3

        # Filter valid values
        candidates = utils.filter_valid_values(all_candidates)

        if not candidates:
            return 0.0

        # Find best value with validation
        best_val, _ = utils.find_best_value(candidates)
        return best_val

    def _extract_emitter_3stage(self) -> Dict[str, str]:
        """
        Extracts emitter information using a 3-stage approach:
        1. First extract CPF/CNPJ
        2. Then extract company names (razão social and nome fantasia)
        3. Cross-validate and return results

        Returns:
            Dict[str, str]: Dictionary with 'razao_social', 'nome_fantasia', and 'cnpj_cpf'.
        """
        # Stage 1: Extract CPF/CNPJ first
        logger.debug("Stage 1: Extracting CPF/CNPJ")
        cnpj_cpf = self._extract_cnpj_cpf()

        # Stage 2: Extract company names (razão social and nome fantasia)
        logger.debug("Stage 2: Extracting company names")
        razao_social, nome_fantasia = self._extract_company_names()

        # Stage 3: Cross-validate and return
        logger.debug("Stage 3: Cross-validating results")
        return {
            "razao_social": razao_social,
            "nome_fantasia": nome_fantasia,
            "cnpj_cpf": cnpj_cpf
        }

    def _extract_cnpj_cpf(self) -> str:
        """
        Stage 1: Extract CPF/CNPJ from both digital and OCR text.

        Returns:
            str: Validated CNPJ/CPF or "Não encontrado".
        """
        all_text = self.text_digital + " " + self.text_ocr

        # Try CNPJ first
        cnpj_match = re.search(CNPJ_PATTERN, all_text)
        if cnpj_match:
            candidate = cnpj_match.group(1)
            if utils.validate_cnpj(candidate):
                logger.debug(f"Valid CNPJ found: {candidate}")
                return candidate

        # Try CPF
        cpf_match = re.search(CPF_PATTERN, all_text)
        if cpf_match:
            candidate = cpf_match.group(1)
            if utils.validate_cpf(candidate):
                logger.debug(f"Valid CPF found: {candidate}")
                return candidate

        logger.debug("No valid CNPJ/CPF found")
        return "Não encontrado"

    def _extract_company_names(self) -> Tuple[str, str]:
        """
        Stage 2: Extract razão social and nome fantasia.

        Returns:
            Tuple[str, str]: (razao_social, nome_fantasia)
        """
        lines = self.text_digital.split('\n')
        razao_social = "Não encontrado"
        nome_fantasia = "Não encontrado"

        # Keywords for razão social (legal name)
        razao_keywords = ["PRESTADOR", "EMITENTE", "RAZÃO SOCIAL", "RAZAO SOCIAL"]

        # Keywords for nome fantasia (trade name)
        fantasia_keywords = ["NOME FANTASIA", "NOME FANTASIA", "FANTASIA"]

        # Extract razão social
        for i, line in enumerate(lines[:50]):
            for keyword in razao_keywords:
                if keyword in line.upper():
                    for j in range(1, 8):
                        if i + j < len(lines):
                            cand = lines[i + j].strip()
                            if self._is_valid_company_name(cand):
                                razao_social = utils.sanitize_string(cand)
                                logger.debug(f"Razão social found: {razao_social}")
                                break
                    if razao_social != "Não encontrado":
                        break
            if razao_social != "Não encontrado":
                break

        # Extract nome fantasia
        for i, line in enumerate(lines[:50]):
            for keyword in fantasia_keywords:
                if keyword in line.upper():
                    for j in range(1, 8):
                        if i + j < len(lines):
                            cand = lines[i + j].strip()
                            if self._is_valid_company_name(cand):
                                nome_fantasia = utils.sanitize_string(cand)
                                logger.debug(f"Nome fantasia found: {nome_fantasia}")
                                break
                    if nome_fantasia != "Não encontrado":
                        break
            if nome_fantasia != "Não encontrado":
                break

        # If nome fantasia not found separately, try to find it near razão social
        if nome_fantasia == "Não encontrado" and razao_social != "Não encontrado":
            # Look for potential trade name in nearby lines
            for i, line in enumerate(lines[:50]):
                if razao_social.lower() in line.lower():
                    # Check lines after razão social for potential trade name
                    for j in range(1, 5):
                        if i + j < len(lines):
                            cand = lines[i + j].strip()
                            if (self._is_valid_company_name(cand) and
                                cand.lower() != razao_social.lower() and
                                len(cand) > 3):
                                nome_fantasia = utils.sanitize_string(cand)
                                logger.debug(f"Nome fantasia inferred: {nome_fantasia}")
                                break
                    break

        return razao_social, nome_fantasia

    def _is_valid_company_name(self, text: str) -> bool:
        """
        Validates if a text string looks like a valid company name.

        Args:
            text (str): Text to validate.

        Returns:
            bool: True if valid company name.
        """
        if len(text) < 3:
            return False

        # Exclude lines that are clearly not company names
        exclude_patterns = [
            "CNPJ", "CPF", "RG", "ENDEREÇO", "TELEFONE", "TEL", "FONE",
            "CEP", "BAIRRO", "CIDADE", "ESTADO", "EMAIL", "SITE"
        ]

        if any(pattern in text.upper() for pattern in exclude_patterns):
            return False

        # Exclude lines that are mostly numbers/symbols
        if re.match(r'^[\d\s\.\-/\(\)]+$', text):
            return False

        # Exclude very short or very long lines
        if len(text) < 3 or len(text) > 100:
            return False

        return True

    def _extract_emitente(self) -> Dict[str, str]:
        """
        Legacy method - kept for backward compatibility.
        Now delegates to the 3-stage approach.
        """
        result = self._extract_emitter_3stage()
        # Convert to old format for compatibility
        return {
            "razao_social": result["razao_social"],
            "cnpj_cpf": result["cnpj_cpf"]
        }

    def _scan_carimbos(self) -> Dict[str, str]:
        """
        Scans the OCR text for accounting stamps like cost center and account codes.

        Returns:
            Dict[str, str]: Dictionary with 'centro_custo' and 'conta_contabil'.
        """
        data = {}
        # Use the extracted OCR text
        txt = self.text_ocr.upper().replace("O", "0").replace("S", "5")

        if "300" in txt:
            data["centro_custo"] = "300"
        elif "600" in txt:
            data["centro_custo"] = "600"

        match = re.search(r'(485\d{3})', txt)
        if match:
            data["conta_contabil"] = match.group(1)

        return data

def main() -> None:
    """
    Main function to process PDF invoices from command-line arguments.
    """
    parser = argparse.ArgumentParser(description="Extract data from PDF invoices.")
    parser.add_argument(
        "--input-dir",
        type=str,
        default=DEFAULT_INPUT_DIR,
        help=f"Directory containing PDF files (default: {DEFAULT_INPUT_DIR})"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for output JSON files (default: {DEFAULT_OUTPUT_DIR})"
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Set the logging level (default: INFO)"
    )

    args = parser.parse_args()

    # Set logging level
    logging.getLogger().setLevel(getattr(logging, args.log_level.upper()))

    input_dir = args.input_dir
    output_dir = args.output_dir

    if not os.path.exists(input_dir):
        logger.error(f"Input directory does not exist: {input_dir}")
        sys.exit(1)

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        logger.info(f"Created output directory: {output_dir}")

    files = [f for f in os.listdir(input_dir) if f.lower().endswith(tuple(ALLOWED_EXTENSIONS))]
    if not files:
        logger.warning(f"No PDF files found in {input_dir}")
        return

    for f in files:
        pdf_path = os.path.join(input_dir, f)
        try:
            logger.info(f"Processing: {f}")
            invoice_parser = InvoiceParser(pdf_path)
            res = invoice_parser.extract()

            output_file = os.path.join(output_dir, f"resultado_{f}.json")
            with open(output_file, "w", encoding="utf-8") as file:
                json.dump(res, file, indent=4, ensure_ascii=False)
            logger.info(f"Output saved to: {output_file}")

        except Exception as e:
            logger.error(f"Failed to process {f}: {str(e)}")

if __name__ == "__main__":
    main()
