"""
Configuration settings for the Invoice Parser application.
"""

import os

# Paths
DEFAULT_INPUT_DIR = "notas"
DEFAULT_OUTPUT_DIR = "."

# File limits
MAX_FILE_SIZE_MB = 10  # Maximum PDF file size in MB
ALLOWED_EXTENSIONS = {'.pdf'}

# OCR settings
OCR_DPI = 300
OCR_LANGUAGE = ['pt']
OCR_GPU = False
OCR_RETRIES = 3  # Number of retries for OCR extraction

# Value extraction settings
MIN_VALUE = 0.01
MAX_VALUE = 1000000.0
EXCLUDED_VALUES = [2024.0, 2025.0, 2026.0]  # Common years to exclude
FREQUENCY_THRESHOLD = 1  # Minimum frequency for value selection

# Logging
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# Text extraction patterns (configurable for different PDF formats)
EMITTER_KEYWORDS = ["PRESTADOR", "EMITENTE", "FORNECEDOR", "SERVIÇOS PRESTADOS POR", "TOMADOR", "DESTINATÁRIO"]
CNPJ_PATTERN = r'(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})'
CPF_PATTERN = r'(\d{3}\.\d{3}\.\d{3}-\d{2})'

# Other
CROP_RATIO = 0.45  # Ratio for cropping bottom half (from 0.45 to bottom)
