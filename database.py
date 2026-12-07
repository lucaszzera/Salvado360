"""Conexão e funções simples de acesso ao MySQL."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Any, Iterator

import mysql.connector
from dotenv import load_dotenv
from mysql.connector import Error

load_dotenv()


class DatabaseUnavailable(RuntimeError):
    """Erro de configuração ou indisponibilidade da conexão com o banco."""


def get_connection():
    required = ["DB_HOST", "DB_USER", "DB_NAME"]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise DatabaseUnavailable(
            "Configuração do MySQL incompleta. Defina no arquivo .env: " + ", ".join(missing)
        )

    try:
        return mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "salvado360"),
            connection_timeout=8,
            autocommit=False,
        )
    except Error as exc:
        raise DatabaseUnavailable(
            "Não foi possível conectar ao MySQL. Confira se o serviço está ativo "
            "e se as credenciais do arquivo .env estão corretas."
        ) from exc


def fetch_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        cursor.close()
        return rows
    finally:
        conn.close()


def fetch_one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    conn = get_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        row = cursor.fetchone()
        cursor.close()
        return row
    finally:
        conn.close()


def execute(sql: str, params: tuple[Any, ...] = ()) -> int:
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        conn.commit()
        last_id = int(cursor.lastrowid or 0)
        cursor.close()
        return last_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
