"""
Utility functions for the Invoice Parser application.
"""

import os
import re
from typing import Dict, List, Optional
from config import MAX_FILE_SIZE_MB, ALLOWED_EXTENSIONS, MIN_VALUE, MAX_VALUE, EXCLUDED_VALUES

def validate_pdf_file(file_path: str) -> bool:
    """
    Validates if the file is a valid PDF and within size limits.

    Args:
        file_path (str): Path to the file.

    Returns:
        bool: True if valid, False otherwise.
    """
    if not os.path.isfile(file_path):
        return False

    # Check extension
    _, ext = os.path.splitext(file_path)
    if ext.lower() not in ALLOWED_EXTENSIONS:
        return False

    # Check file size
    file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
    if file_size_mb > MAX_FILE_SIZE_MB:
        return False

    return True

def sanitize_string(text: str) -> str:
    """
    Sanitizes a string by removing or replacing potentially harmful characters.

    Args:
        text (str): Input string.

    Returns:
        str: Sanitized string.
    """
    # Replace accented characters
    replacements = {
        "Â": "A",
        "À": "A",
        "Á": "A",
        "Ã": "A",
        "â": "a",
        "à": "a",
        "á": "a",
        "ã": "a",
        "Ê": "E",
        "È": "E",
        "É": "E",
        "ê": "e",
        "è": "e",
        "é": "e",
        "Î": "I",
        "Ì": "I",
        "Í": "I",
        "î": "i",
        "ì": "i",
        "í": "i",
        "Ô": "O",
        "Ò": "O",
        "Ó": "O",
        "Õ": "O",
        "ô": "o",
        "ò": "o",
        "ó": "o",
        "õ": "o",
        "Û": "U",
        "Ù": "U",
        "Ú": "U",
        "û": "u",
        "ù": "u",
        "ú": "u",
        "Ç": "C",
        "ç": "c"
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text

def parse_monetary_value(val_str: str) -> float:
    """
    Parses a string representing a monetary value into a float.

    Args:
        val_str (str): String to parse.

    Returns:
        float: Parsed float value, or 0.0 if parsing fails.
    """
    try:
        clean = val_str.replace(" ", "")
        if "," in clean and "." in clean:
            clean = clean.replace(".", "").replace(",", ".")
        elif "," in clean:
            clean = clean.replace(",", ".")
        elif "." in clean:
            parts = clean.split('.')
            if len(parts) > 1 and len(parts[-1]) != 2:
                clean = clean.replace(".", "")
        return float(clean)
    except ValueError:
        return 0.0

def filter_valid_values(values: List[float]) -> List[float]:
    """
    Filters a list of float values to include only valid monetary values.

    Args:
        values (List[float]): List of values to filter.

    Returns:
        List[float]: Filtered list of valid values.
    """
    return [v for v in values if MIN_VALUE < v < MAX_VALUE and v not in EXCLUDED_VALUES]

def find_best_value(candidates: List[float]) -> tuple[float, str]:
    """
    Finds the best monetary value from a list of candidates based on frequency and magnitude.

    Args:
        candidates (List[float]): List of candidate values.

    Returns:
        tuple[float, str]: Best value and detection method.
    """
    if not candidates:
        return 0.0, "Nenhum valor encontrado"

    from collections import Counter
    counts = Counter(candidates)
    sorted_candidates = sorted(counts.items(), key=lambda x: (x[1], x[0]), reverse=True)

    best_val, freq = sorted_candidates[0]
    max_val = max(candidates)

    if best_val < 20.0 and max_val > best_val:
        return max_val, "Maior Valor Absoluto (Frequência ignorada por valor baixo)"

    return best_val, f"Moda + Maior Valor (Apareceu {freq}x)"

def validate_cnpj(cnpj: str) -> bool:
    """
    Validates a CNPJ number using checksum algorithm.

    Args:
        cnpj (str): CNPJ string to validate.

    Returns:
        bool: True if valid, False otherwise.
    """
    cnpj = ''.join(filter(str.isdigit, cnpj))

    if len(cnpj) != 14:
        return False

    # Check if all digits are the same
    if cnpj == cnpj[0] * 14:
        return False

    # Calculate first digit
    weights = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    total = sum(int(cnpj[i]) * weights[i] for i in range(12))
    remainder = total % 11
    first_digit = 0 if remainder < 2 else 11 - remainder

    if int(cnpj[12]) != first_digit:
        return False

    # Calculate second digit
    weights = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    total = sum(int(cnpj[i]) * weights[i] for i in range(13))
    remainder = total % 11
    second_digit = 0 if remainder < 2 else 11 - remainder

    return int(cnpj[13]) == second_digit

def validate_cpf(cpf: str) -> bool:
    """
    Validates a CPF number using checksum algorithm.

    Args:
        cpf (str): CPF string to validate.

    Returns:
        bool: True if valid, False otherwise.
    """
    cpf = ''.join(filter(str.isdigit, cpf))

    if len(cpf) != 11:
        return False

    # Check if all digits are the same
    if cpf == cpf[0] * 11:
        return False

    # Calculate first digit
    total = sum(int(cpf[i]) * (10 - i) for i in range(9))
    remainder = total % 11
    first_digit = 0 if remainder < 2 else 11 - remainder

    if int(cpf[9]) != first_digit:
        return False

    # Calculate second digit
    total = sum(int(cpf[i]) * (11 - i) for i in range(10))
    remainder = total % 11
    second_digit = 0 if remainder < 2 else 11 - remainder

    return int(cpf[10]) == second_digit

def extract_multiple_values(text: str) -> List[float]:
    """
    Extracts monetary values using multiple regex patterns for better coverage.

    Args:
        text (str): Text to search for values.

    Returns:
        List[float]: List of extracted values.
    """
    patterns = [
        r'R\$\s*(\d{1,3}(?:[.,]\d{3})*[.,]\d{2})',  # R$ 1.000,00
        r'(\d{1,3}(?:[.,]\d{3})*[.,]\d{2})\s*R\$',  # 1.000,00 R$
        r'VALOR\s*TOTAL[:\s]*(\d{1,3}(?:[.,]\d{3})*[.,]\d{2})',  # VALOR TOTAL: 1.000,00
        r'TOTAL\s*[:\s]*(\d{1,3}(?:[.,]\d{3})*[.,]\d{2})',  # TOTAL: 1.000,00
        r'(\d{1,3}(?:[.,]\d{3})*[.,]\d{2})',  # General pattern
    ]

    values = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            val = parse_monetary_value(match)
            if val > 0:
                values.append(val)

    return values

def cross_validate_emitter_info(digital_text: str, ocr_text: str) -> dict[str, str]:
    """
    Cross-validates emitter information between digital and OCR text.

    Args:
        digital_text (str): Text from digital extraction.
        ocr_text (str): Text from OCR extraction.

    Returns:
        Dict[str, str]: Validated emitter information.
    """
    from config import EMITTER_KEYWORDS, CNPJ_PATTERN, CPF_PATTERN

    # Extract from both sources
    digital_info = _extract_emitter_from_text(digital_text, EMITTER_KEYWORDS, CNPJ_PATTERN, CPF_PATTERN)
    ocr_info = _extract_emitter_from_text(ocr_text, EMITTER_KEYWORDS, CNPJ_PATTERN, CPF_PATTERN)

    # Cross-validate
    result = {"razao_social": "Não encontrado", "cnpj_cpf": "Não encontrado"}

    # Prefer digital text for company name, but check OCR if not found
    if digital_info["razao_social"] != "Não encontrado":
        result["razao_social"] = digital_info["razao_social"]
    elif ocr_info["razao_social"] != "Não encontrado":
        result["razao_social"] = ocr_info["razao_social"]

    # Validate CNPJ/CPF
    cnpj_cpf_candidates = []
    if digital_info["cnpj_cpf"] != "Não encontrado":
        cnpj_cpf_candidates.append(digital_info["cnpj_cpf"])
    if ocr_info["cnpj_cpf"] != "Não encontrado":
        cnpj_cpf_candidates.append(ocr_info["cnpj_cpf"])

    for candidate in cnpj_cpf_candidates:
        if validate_cnpj(candidate) or validate_cpf(candidate):
            result["cnpj_cpf"] = candidate
            break

    return result

def _extract_emitter_from_text(text: str, keywords: List[str], cnpj_pattern: str, cpf_pattern: str) -> Dict[str, str]:
    """
    Helper function to extract emitter info from a single text source.
    """
    lines = text.split('\n')
    razao = "Não encontrado"
    cnpj_cpf = "Não encontrado"

    # Extract CNPJ/CPF
    cnpj_match = re.search(cnpj_pattern, text)
    cpf_match = re.search(cpf_pattern, text)

    if cnpj_match:
        cnpj_cpf = cnpj_match.group(1)
    elif cpf_match:
        cnpj_cpf = cpf_match.group(1)

    # Extract company name
    for i, line in enumerate(lines[:50]):
        for keyword in keywords:
            if keyword in line.upper():
                for j in range(1, 8):
                    if i + j < len(lines):
                        cand = lines[i + j].strip()
                        if len(cand) > 3 and not any(skip in cand.upper() for skip in ["CNPJ", "CPF", "RG", "ENDEREÇO", "TELEFONE", "TEL", "FONE"]):
                            if not re.match(r'^[\d\s\.\-/\(\)]+$', cand):
                                razao = cand
                                break
                if razao != "Não encontrado":
                    break
        if razao != "Não encontrado":
            break

    return {"razao_social": sanitize_string(razao), "cnpj_cpf": cnpj_cpf}
