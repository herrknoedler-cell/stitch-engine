"""
STITCH.ENGINE – Python-Prototyp V0.1
Öffentliche API: convert()
"""

from .engine      import convert
from .models      import ValidationResult
from .corrections import CorrectionEvent, record_correction, attach_corrections

__all__ = [
    "convert",
    "ValidationResult",
    "CorrectionEvent",
    "record_correction",
    "attach_corrections",
]
__version__ = "0.1.0"
