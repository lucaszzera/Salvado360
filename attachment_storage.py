"""Armazenamento local seguro de anexos documentais do Salvado360."""

from __future__ import annotations

import hashlib
import os
import re
import uuid
from pathlib import Path
from typing import Any


ALLOWED_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
}


class AttachmentValidationError(ValueError):
    """Arquivo enviado não atende aos critérios aceitos pelo protótipo."""


def get_upload_root(base_dir: str | Path | None = None) -> Path:
    configured = base_dir or os.getenv("UPLOAD_DIR")
    root = Path(configured) if configured else Path(__file__).resolve().parent / "uploads"
    return root.expanduser().resolve()


def get_max_upload_bytes(max_upload_mb: int | None = None) -> int:
    configured = max_upload_mb if max_upload_mb is not None else int(os.getenv("MAX_UPLOAD_MB", "10"))
    if configured < 1 or configured > 100:
        raise ValueError("MAX_UPLOAD_MB deve estar entre 1 e 100 MB.")
    return configured * 1024 * 1024


def sanitize_original_filename(filename: str) -> str:
    """Mantém apenas o nome-base e remove caracteres de controle."""
    if not isinstance(filename, str) or not filename.strip():
        raise AttachmentValidationError("O arquivo precisa ter um nome válido.")
    # Não confiar em caminhos enviados pelo navegador (Windows ou POSIX).
    name = filename.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip().strip(".")
    if not name:
        raise AttachmentValidationError("O nome do arquivo é inválido.")
    return name[:255]


def validate_attachment(filename: str, content: bytes, max_upload_mb: int | None = None) -> dict[str, Any]:
    if not isinstance(content, (bytes, bytearray)) or not content:
        raise AttachmentValidationError("O arquivo está vazio ou não pôde ser lido.")

    safe_name = sanitize_original_filename(filename)
    extension = Path(safe_name).suffix.lower()
    if extension not in ALLOWED_TYPES:
        raise AttachmentValidationError("Formato não permitido. Envie PDF, PNG ou JPG/JPEG.")

    max_bytes = get_max_upload_bytes(max_upload_mb)
    if len(content) > max_bytes:
        max_mb = max_bytes // (1024 * 1024)
        raise AttachmentValidationError(f"O arquivo excede o limite de {max_mb} MB.")

    mime_type, signature = ALLOWED_TYPES[extension]
    if not bytes(content).startswith(signature):
        raise AttachmentValidationError(
            "O conteúdo do arquivo não corresponde à extensão informada. "
            "Verifique se o documento não foi renomeado incorretamente."
        )

    return {
        "original_name": safe_name,
        "extension": extension,
        "content_type": mime_type,
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


def store_attachment(
    filename: str,
    content: bytes,
    *,
    base_dir: str | Path | None = None,
    max_upload_mb: int | None = None,
) -> dict[str, Any]:
    """Valida e grava o arquivo com nome aleatório, retornando metadados."""
    metadata = validate_attachment(filename, content, max_upload_mb=max_upload_mb)
    root = get_upload_root(base_dir)
    relative_path = Path("documents") / f"{uuid.uuid4().hex}{metadata['extension']}"
    destination = (root / relative_path).resolve()
    if root not in destination.parents:
        raise AttachmentValidationError("Caminho de armazenamento inválido.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open("xb") as handle:
            handle.write(content)
    except OSError as exc:
        raise OSError("Não foi possível gravar o anexo no diretório de armazenamento.") from exc

    metadata["storage_path"] = relative_path.as_posix()
    return metadata


def read_attachment(storage_path: str, *, base_dir: str | Path | None = None) -> bytes:
    """Lê um anexo sem permitir escapar do diretório configurado."""
    root = get_upload_root(base_dir)
    candidate = (root / storage_path).resolve()
    if root not in candidate.parents:
        raise AttachmentValidationError("Caminho do anexo inválido.")
    if not candidate.is_file():
        raise FileNotFoundError("O arquivo anexado não foi encontrado no armazenamento local.")
    return candidate.read_bytes()


def remove_attachment_file(storage_path: str, *, base_dir: str | Path | None = None) -> None:
    """Remove arquivo recém-gravado quando o cadastro no banco falha."""
    root = get_upload_root(base_dir)
    candidate = (root / storage_path).resolve()
    if root not in candidate.parents:
        raise AttachmentValidationError("Caminho do anexo inválido.")
    if candidate.is_file():
        candidate.unlink()
