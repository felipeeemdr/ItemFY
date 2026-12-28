from __future__ import annotations

import difflib
import hashlib
import hmac
import math
import json
import logging
import os
import re
import secrets
import socket
import sqlite3
import threading
import time as monotonic_time
import urllib.parse
import urllib.request
import urllib.error
import unicodedata
import uuid
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pathlib import Path
from typing import Iterator

import bcrypt
from flask import (
    Flask, abort, flash, redirect, render_template, request, session,
    url_for, jsonify, send_file
)
from werkzeug.utils import secure_filename
from cryptography.fernet import Fernet, InvalidToken

ROOT = Path(__file__).resolve().parent
INSTANCE_DIR = ROOT / "instance"
UPLOAD_DIR = ROOT / "static" / "uploads"
PROFILE_DIR = UPLOAD_DIR / "profiles"
ITEM_DIR = ROOT / "private_uploads" / "items"
CHAT_DIR = ROOT / "private_uploads" / "chat"
for folder in (INSTANCE_DIR, PROFILE_DIR, ITEM_DIR, CHAT_DIR):
    folder.mkdir(parents=True, exist_ok=True)

SCHEMA_PATH = ROOT / "schema_itemfy.sql"
_SCHEMA_LOCK = threading.Lock()
_SCHEMA_READY = False
MATCH_SUGGESTION_THRESHOLD = 35
MATCH_CHAT_THRESHOLD = 65
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_CHAT_ATTACHMENT_BYTES = 8 * 1024 * 1024
# Windows nem sempre inclui a base IANA de fusos horários. Quando o pacote
# opcional tzdata não está instalado, usa o fuso civil atual de Recife (UTC-3).
# Isso evita que a ausência de tzdata impeça a própria inicialização do SQLite.
try:
    LOCAL_TZ = ZoneInfo("America/Recife")
except ZoneInfoNotFoundError:
    LOCAL_TZ = timezone(timedelta(hours=-3), name="America/Recife")
ITEM_CATEGORIES = [
    "Acessórios pessoais",
    "Bolsas, mochilas e malas",
    "Chaves e controles",
    "Documentos e cartões",
    "Eletrônicos",
    "Esporte e lazer",
    "Ferramentas",
    "Itens domésticos",
    "Joias e relógios",
    "Material escolar e escritório",
    "Pets",
    "Roupas e calçados",
    "Saúde e cuidados pessoais",
    "Veículos e acessórios",
    "Outros",
]

# Geocodificação pública de uso moderado: as consultas são iniciadas pelo usuário,
# limitadas globalmente, identificadas e armazenadas em cache no SQLite.
_NOMINATIM_LOCK = threading.Lock()
_NOMINATIM_LAST_REQUEST = 0.0
NOMINATIM_BASE_URL = os.getenv("ITEMFY_NOMINATIM_URL", "https://nominatim.openstreetmap.org")
NOMINATIM_USER_AGENT = os.getenv("ITEMFY_MAP_USER_AGENT", "ItemFY/1.0 (local address picker)")


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv(ROOT / ".env")
_database_setting = Path(os.getenv("ITEMFY_DATABASE_PATH", "instance/itemfy.sqlite3")).expanduser()
DATABASE_PATH = _database_setting if _database_setting.is_absolute() else ROOT / _database_setting


def get_secret_key() -> str:
    env_key = os.getenv("ITEMFY_SECRET_KEY")
    if env_key:
        return env_key
    key_file = INSTANCE_DIR / "secret_key.txt"
    if key_file.exists():
        return key_file.read_text(encoding="utf-8").strip()
    key = secrets.token_urlsafe(48)
    key_file.write_text(key, encoding="utf-8")
    try:
        key_file.chmod(0o600)
    except OSError:
        pass
    return key


TERMS_VERSION = "2026-12-28-v1"

app = Flask(__name__, static_folder="static", template_folder="templates")
app.config.update(
    SECRET_KEY=get_secret_key(),
    SESSION_COOKIE_NAME="__Host-itemfy_session" if os.getenv("ITEMFY_COOKIE_SECURE", "0") == "1" else "itemfy_session",
    SESSION_COOKIE_PATH="/",
    SESSION_COOKIE_DOMAIN=None,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("ITEMFY_COOKIE_SECURE", "0") == "1",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
    MAX_CONTENT_LENGTH=10 * 1024 * 1024,
)
# Hash fictício para manter custo semelhante quando o e-mail não existe.
# Evita que a resposta de login denuncie contas válidas por diferença grosseira de tempo.
_DUMMY_PASSWORD_HASH = bcrypt.hashpw(secrets.token_bytes(32), bcrypt.gensalt(rounds=12))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(ROOT / "itemfy.log", encoding="utf-8"), logging.StreamHandler()],
)
logger = logging.getLogger("itemfy")


class DatabaseUnavailable(RuntimeError):
    pass


def _dict_row(cursor: sqlite3.Cursor, row: tuple) -> dict[str, object]:
    return {column[0]: row[index] for index, column in enumerate(cursor.description or ())}


def _add_missing_columns(connection: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    existing = {row[1] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, declaration in columns.items():
        if name not in existing:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}")


def initialize_database() -> None:
    """Initialize new SQLite features and migrate older ItemFY SQLite files in place."""
    global _SCHEMA_READY
    if _SCHEMA_READY:
        return
    with _SCHEMA_LOCK:
        if _SCHEMA_READY:
            return
        try:
            DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(DATABASE_PATH, timeout=20)
            try:
                connection.execute("PRAGMA foreign_keys = ON")
                connection.execute("PRAGMA journal_mode = WAL")
                connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
                _add_missing_columns(connection, "usuario", {
                    "NOME_EXIBICAO": "TEXT NOT NULL DEFAULT ''",
                    "FOTO_PERFIL": "TEXT",
                    "TEMA": "TEXT NOT NULL DEFAULT 'light'",
                    "MODO_COMPACTO": "INTEGER NOT NULL DEFAULT 0",
                    "MOVIMENTO_REDUZIDO": "INTEGER NOT NULL DEFAULT 0",
                    "NOTIF_MATCH": "INTEGER NOT NULL DEFAULT 1",
                    "NOTIF_MENSAGEM": "INTEGER NOT NULL DEFAULT 1",
                    "NOTIF_SISTEMA": "INTEGER NOT NULL DEFAULT 1",
                    "COMPARTILHAR_CONTATO": "INTEGER NOT NULL DEFAULT 0",
                    "ACEITE_TERMOS_EM": "TEXT",
                    "VERSAO_TERMOS": "TEXT",
                    "CONSENTIMENTO_EMAIL": "INTEGER NOT NULL DEFAULT 0",
                    "CONSENTIMENTO_EMAIL_EM": "TEXT",
                    "SESSAO_VERSAO": "INTEGER NOT NULL DEFAULT 1",
                })
                _add_missing_columns(connection, "item", {
                    "CATEGORIA": "TEXT NOT NULL DEFAULT 'Outros'",
                    "MARCA": "TEXT NOT NULL DEFAULT ''",
                    "COR": "TEXT NOT NULL DEFAULT ''",
                    "DATA_OCORRENCIA": "TEXT NOT NULL DEFAULT ''",
                    "LOCAL_OCORRENCIA": "TEXT NOT NULL DEFAULT ''",
                    "DETALHES_PRIVADOS": "TEXT NOT NULL DEFAULT ''",
                    "DETALHES_PUBLICOS": "TEXT NOT NULL DEFAULT ''",
                    "FOTO": "TEXT",
                    "STATUS": "TEXT NOT NULL DEFAULT 'ATIVO'",
                    "DATA_CRIACAO": "TEXT NOT NULL DEFAULT ''",
                })
                connection.executescript("""
                    CREATE TABLE IF NOT EXISTS correspondencia (
                        ID_MATCH INTEGER PRIMARY KEY AUTOINCREMENT,
                        ID_ITEM_PERDIDO INTEGER NOT NULL,
                        ID_ITEM_ACHADO INTEGER NOT NULL,
                        ID_USUARIO INTEGER NOT NULL,
                        ID_EMPRESA INTEGER NOT NULL,
                        PONTUACAO INTEGER NOT NULL,
                        MOTIVOS TEXT NOT NULL DEFAULT '[]',
                        CALCULO TEXT NOT NULL DEFAULT '[]',
                        STATUS TEXT NOT NULL DEFAULT 'SUGESTAO',
                        CHAT_LIBERADO INTEGER NOT NULL DEFAULT 0,
                        DATA_CRIACAO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(ID_ITEM_PERDIDO, ID_ITEM_ACHADO),
                        FOREIGN KEY(ID_ITEM_PERDIDO) REFERENCES item(ID_ITEM) ON DELETE CASCADE,
                        FOREIGN KEY(ID_ITEM_ACHADO) REFERENCES item(ID_ITEM) ON DELETE CASCADE,
                        FOREIGN KEY(ID_USUARIO) REFERENCES usuario(ID_USUARIO) ON DELETE CASCADE,
                        FOREIGN KEY(ID_EMPRESA) REFERENCES usuario(ID_USUARIO) ON DELETE CASCADE
                    );
                    CREATE TABLE IF NOT EXISTS notificacao (
                        ID_NOTIFICACAO INTEGER PRIMARY KEY AUTOINCREMENT,
                        ID_USUARIO INTEGER NOT NULL,
                        TIPO TEXT NOT NULL,
                        TITULO TEXT NOT NULL,
                        MENSAGEM TEXT NOT NULL,
                        LINK TEXT NOT NULL DEFAULT '/painel',
                        LIDA INTEGER NOT NULL DEFAULT 0,
                        DATA_CRIACAO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(ID_USUARIO) REFERENCES usuario(ID_USUARIO) ON DELETE CASCADE
                    );
                    CREATE TABLE IF NOT EXISTS conversa (
                        ID_CONVERSA INTEGER PRIMARY KEY AUTOINCREMENT,
                        ID_MATCH INTEGER NOT NULL UNIQUE,
                        DATA_CRIACAO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        ULTIMA_MENSAGEM_EM TEXT,
                        FOREIGN KEY(ID_MATCH) REFERENCES correspondencia(ID_MATCH) ON DELETE CASCADE
                    );
                    CREATE TABLE IF NOT EXISTS mensagem (
                        ID_MENSAGEM INTEGER PRIMARY KEY AUTOINCREMENT,
                        ID_CONVERSA INTEGER NOT NULL,
                        ID_REMETENTE INTEGER NOT NULL,
                        TEXTO TEXT NOT NULL,
                        DATA_CRIACAO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        LIDA INTEGER NOT NULL DEFAULT 0,
                        FOREIGN KEY(ID_CONVERSA) REFERENCES conversa(ID_CONVERSA) ON DELETE CASCADE,
                        FOREIGN KEY(ID_REMETENTE) REFERENCES usuario(ID_USUARIO) ON DELETE CASCADE
                    );
                    CREATE INDEX IF NOT EXISTS idx_item_tipo_status ON item(TIPO, STATUS, ID_ITEM DESC);
                    CREATE INDEX IF NOT EXISTS idx_match_user ON correspondencia(ID_USUARIO, DATA_CRIACAO DESC);
                    CREATE INDEX IF NOT EXISTS idx_match_company ON correspondencia(ID_EMPRESA, DATA_CRIACAO DESC);
                    CREATE INDEX IF NOT EXISTS idx_notificacao_user ON notificacao(ID_USUARIO, LIDA, DATA_CRIACAO DESC);
                    CREATE INDEX IF NOT EXISTS idx_mensagem_conversa ON mensagem(ID_CONVERSA, ID_MENSAGEM);
                """)
                _add_missing_columns(connection, "correspondencia", {
                    "CALCULO": "TEXT NOT NULL DEFAULT '[]'",
                    "CONFIRMACAO_USUARIO": "INTEGER NOT NULL DEFAULT 0",
                    "CONFIRMACAO_EMPRESA": "INTEGER NOT NULL DEFAULT 0",
                    "ACORDO_EM": "TEXT",
                })
                _add_missing_columns(connection, "mensagem", {
                    "ANEXO_CAMINHO": "TEXT",
                    "ANEXO_NOME": "TEXT",
                    "ANEXO_MIME": "TEXT",
                    "ANEXO_TAMANHO": "INTEGER",
                })
                connection.executescript("""
                    CREATE TABLE IF NOT EXISTS entregador (
                        ID_ENTREGADOR INTEGER PRIMARY KEY AUTOINCREMENT,
                        ID_USUARIO INTEGER NOT NULL UNIQUE,
                        DATA_NASCIMENTO TEXT NOT NULL,
                        CNH_CATEGORIA TEXT NOT NULL,
                        CNH_DECLARADA_VALIDA INTEGER NOT NULL DEFAULT 0,
                        VEICULO TEXT NOT NULL,
                        PLACA TEXT NOT NULL,
                        STATUS_VERIFICACAO TEXT NOT NULL DEFAULT 'PENDENTE',
                        EXPEDIENTE_ATIVO INTEGER NOT NULL DEFAULT 0,
                        LATITUDE REAL,
                        LONGITUDE REAL,
                        ULTIMO_SINAL TEXT,
                        DATA_CADASTRO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(ID_USUARIO) REFERENCES usuario(ID_USUARIO) ON DELETE CASCADE
                    );
                    CREATE TABLE IF NOT EXISTS devolucao (
                        ID_DEVOLUCAO INTEGER PRIMARY KEY AUTOINCREMENT,
                        ID_MATCH INTEGER NOT NULL UNIQUE,
                        ID_SOLICITANTE INTEGER NOT NULL,
                        MODO TEXT NOT NULL CHECK(MODO IN ('RETIRADA','ENTREGA')),
                        STATUS TEXT NOT NULL,
                        DATA_RETIRADA TEXT,
                        HORA_RETIRADA TEXT,
                        LOCAL_COLETA TEXT NOT NULL DEFAULT '',
                        LAT_COLETA REAL,
                        LON_COLETA REAL,
                        LOCAL_DESTINO TEXT NOT NULL DEFAULT '',
                        LAT_DESTINO REAL,
                        LON_DESTINO REAL,
                        DISTANCIA_KM REAL,
                        VALOR_TOTAL REAL,
                        VALOR_ENTREGADOR REAL,
                        TAXA_OPERACAO REAL,
                        DETALHE_PRECO TEXT NOT NULL DEFAULT '{}',
                        ID_ENTREGADOR INTEGER,
                        CODIGO_RETIRADA_HASH TEXT,
                        CODIGO_RETIRADA_CIFRADO TEXT,
                        CODIGO_COLETA_HASH TEXT,
                        CODIGO_COLETA_CIFRADO TEXT,
                        CODIGO_ENTREGA_HASH TEXT,
                        CODIGO_ENTREGA_CIFRADO TEXT,
                        DATA_CRIACAO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        ATUALIZADO_EM TEXT,
                        FOREIGN KEY(ID_MATCH) REFERENCES correspondencia(ID_MATCH) ON DELETE CASCADE,
                        FOREIGN KEY(ID_SOLICITANTE) REFERENCES usuario(ID_USUARIO) ON DELETE CASCADE,
                        FOREIGN KEY(ID_ENTREGADOR) REFERENCES entregador(ID_ENTREGADOR) ON DELETE SET NULL
                    );
                    CREATE TABLE IF NOT EXISTS devolucao_evento (
                        ID_EVENTO INTEGER PRIMARY KEY AUTOINCREMENT,
                        ID_DEVOLUCAO INTEGER NOT NULL,
                        ID_USUARIO INTEGER,
                        EVENTO TEXT NOT NULL,
                        DESCRICAO TEXT NOT NULL,
                        DATA_CRIACAO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(ID_DEVOLUCAO) REFERENCES devolucao(ID_DEVOLUCAO) ON DELETE CASCADE,
                        FOREIGN KEY(ID_USUARIO) REFERENCES usuario(ID_USUARIO) ON DELETE SET NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_entregador_online ON entregador(STATUS_VERIFICACAO, EXPEDIENTE_ATIVO);
                    CREATE INDEX IF NOT EXISTS idx_devolucao_status ON devolucao(MODO, STATUS, ID_ENTREGADOR);
                    CREATE INDEX IF NOT EXISTS idx_devolucao_evento ON devolucao_evento(ID_DEVOLUCAO, ID_EVENTO);
                """)
                _add_missing_columns(connection, "entregador", {
                    "MOTO_MARCA": "TEXT NOT NULL DEFAULT ''",
                    "MOTO_MODELO": "TEXT NOT NULL DEFAULT ''",
                    "MOTO_COR": "TEXT NOT NULL DEFAULT ''",
                    "MOTO_ANO": "INTEGER",
                    "CNH_VALIDADE": "TEXT NOT NULL DEFAULT ''",
                    "CNH_FINAL": "TEXT NOT NULL DEFAULT ''",
                    "CONTATO_EMERGENCIA_NOME": "TEXT NOT NULL DEFAULT ''",
                    "CONTATO_EMERGENCIA_TELEFONE": "TEXT NOT NULL DEFAULT ''",
                    "TERMO_ACEITO_EM": "TEXT",
                })
                _add_missing_columns(connection, "devolucao", {
                    "PAGAMENTO_METODO": "TEXT NOT NULL DEFAULT 'A_COMBINAR'",
                    "PAGAMENTO_STATUS": "TEXT NOT NULL DEFAULT 'A_COMBINAR'",
                    "REFERENCIA_COLETA": "TEXT NOT NULL DEFAULT ''",
                    "REFERENCIA_DESTINO": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_NOME": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_TELEFONE": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_FOTO": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_MOTO_MARCA": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_MOTO_MODELO": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_MOTO_COR": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_PLACA": "TEXT NOT NULL DEFAULT ''",
                    "ENTREGADOR_ACEITO_EM": "TEXT",
                    "PIN_RETIRADA_FALHAS": "INTEGER NOT NULL DEFAULT 0",
                    "PIN_RETIRADA_BLOQUEADO_ATE": "TEXT",
                    "PIN_COLETA_FALHAS": "INTEGER NOT NULL DEFAULT 0",
                    "PIN_COLETA_BLOQUEADO_ATE": "TEXT",
                    "PIN_ENTREGA_FALHAS": "INTEGER NOT NULL DEFAULT 0",
                    "PIN_ENTREGA_BLOQUEADO_ATE": "TEXT",
                })
                connection.executescript("""
                    CREATE TRIGGER IF NOT EXISTS trg_one_active_delivery_insert
                    BEFORE INSERT ON devolucao
                    WHEN NEW.ID_ENTREGADOR IS NOT NULL
                         AND NEW.STATUS IN ('ACEITA','COLETADO','EM_ROTA')
                         AND EXISTS (
                            SELECT 1 FROM devolucao d
                            WHERE d.ID_ENTREGADOR = NEW.ID_ENTREGADOR
                              AND d.STATUS IN ('ACEITA','COLETADO','EM_ROTA')
                         )
                    BEGIN
                        SELECT RAISE(ABORT, 'courier already has an active delivery');
                    END;
                    CREATE TRIGGER IF NOT EXISTS trg_one_active_delivery_update
                    BEFORE UPDATE OF ID_ENTREGADOR, STATUS ON devolucao
                    WHEN NEW.ID_ENTREGADOR IS NOT NULL
                         AND NEW.STATUS IN ('ACEITA','COLETADO','EM_ROTA')
                         AND EXISTS (
                            SELECT 1 FROM devolucao d
                            WHERE d.ID_ENTREGADOR = NEW.ID_ENTREGADOR
                              AND d.ID_DEVOLUCAO <> NEW.ID_DEVOLUCAO
                              AND d.STATUS IN ('ACEITA','COLETADO','EM_ROTA')
                         )
                    BEGIN
                        SELECT RAISE(ABORT, 'courier already has an active delivery');
                    END;
                    CREATE TABLE IF NOT EXISTS perfil_empresa (
                        ID_USUARIO INTEGER PRIMARY KEY,
                        RAZAO_SOCIAL TEXT NOT NULL,
                        NOME_FANTASIA TEXT NOT NULL,
                        RESPONSAVEL_NOME TEXT NOT NULL,
                        RESPONSAVEL_CPF_FINAL TEXT NOT NULL DEFAULT '',
                        ATIVIDADE TEXT NOT NULL,
                        EMAIL_COMERCIAL TEXT NOT NULL,
                        TELEFONE_COMERCIAL TEXT NOT NULL,
                        CEP TEXT NOT NULL DEFAULT '',
                        CIDADE TEXT NOT NULL,
                        UF TEXT NOT NULL,
                        SITE TEXT NOT NULL DEFAULT '',
                        DATA_CADASTRO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(ID_USUARIO) REFERENCES usuario(ID_USUARIO) ON DELETE CASCADE
                    );
                    CREATE TABLE IF NOT EXISTS geocode_cache (
                        CACHE_KEY TEXT PRIMARY KEY,
                        RESULTADO TEXT NOT NULL,
                        DATA_CRIACAO TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE INDEX IF NOT EXISTS idx_perfil_empresa_nome ON perfil_empresa(NOME_FANTASIA);
                    CREATE TABLE IF NOT EXISTS app_migration (
                        MIGRATION_KEY TEXT PRIMARY KEY,
                        APPLIED_AT TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                    );
                    CREATE TABLE IF NOT EXISTS auth_throttle (
                        KEY_HASH TEXT PRIMARY KEY,
                        FAILURES INTEGER NOT NULL DEFAULT 0,
                        WINDOW_STARTED_AT TEXT NOT NULL,
                        BLOCKED_UNTIL TEXT,
                        UPDATED_AT TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_auth_throttle_updated ON auth_throttle(UPDATED_AT);
                """)
                # Perfis antigos foram criados em uma edição de teste com aprovação automática.
                # Uma única migração exige verificação explícita antes de novos expedientes.
                verified_migration = connection.execute(
                    "SELECT 1 FROM app_migration WHERE MIGRATION_KEY = ?",
                    ("courier_manual_verification_v1",),
                ).fetchone()
                if not verified_migration:
                    connection.execute("UPDATE entregador SET STATUS_VERIFICACAO = 'PENDENTE', EXPEDIENTE_ATIVO = 0")
                    connection.execute(
                        "INSERT INTO app_migration (MIGRATION_KEY) VALUES (?)",
                        ("courier_manual_verification_v1",),
                    )
                # Retirada passa a ser definida e confirmada pela pessoa usuária;
                # pedidos antigos que aguardavam a empresa são efetivados uma única vez.
                pickup_migration = connection.execute(
                    "SELECT 1 FROM app_migration WHERE MIGRATION_KEY = ?",
                    ("pickup_user_confirmation_v1",),
                ).fetchone()
                if not pickup_migration:
                    pending_pickups = connection.execute(
                        "SELECT ID_DEVOLUCAO, ID_SOLICITANTE FROM devolucao "
                        "WHERE MODO = 'RETIRADA' AND STATUS = 'AGUARDANDO_CONFIRMACAO'"
                    ).fetchall()
                    for pickup in pending_pickups:
                        connection.execute(
                            "INSERT INTO devolucao_evento (ID_DEVOLUCAO, ID_USUARIO, EVENTO, DESCRICAO) "
                            "VALUES (?, ?, 'AGENDAMENTO_CONFIRMADO', 'Agendamento mantido conforme a escolha da pessoa solicitante.')",
                            (pickup[0], pickup[1]),
                        )
                    connection.execute(
                        "UPDATE devolucao SET STATUS = 'AGENDADA', ATUALIZADO_EM = CURRENT_TIMESTAMP "
                        "WHERE MODO = 'RETIRADA' AND STATUS = 'AGUARDANDO_CONFIRMACAO'"
                    )
                    connection.execute(
                        "INSERT INTO app_migration (MIGRATION_KEY) VALUES (?)",
                        ("pickup_user_confirmation_v1",),
                    )
                # Mantém três contas de acesso prontas para a demonstração, sem criar
                # itens, correspondências, conversas ou pedidos fictícios. A senha é
                # definida uma única vez; alterações posteriores feitas pelo usuário
                # não são sobrescritas em inicializações futuras.
                access_seed = connection.execute(
                    "SELECT 1 FROM app_migration WHERE MIGRATION_KEY = ?",
                    ("access_accounts_only_v1",),
                ).fetchone()
                if not access_seed:
                    # Se alguma versão anterior deixou ocorrências de teste ligadas
                    # às contas reservadas, limpa somente esses registros. As contas
                    # e os perfis continuam existindo; dados de outras contas não são tocados.
                    reserved_emails = (
                        "usuario@itemfy.test", "empresa@itemfy.test", "entregador@itemfy.test"
                    )
                    reserved_rows = connection.execute(
                        "SELECT ID_USUARIO FROM usuario WHERE EMAIL IN (?, ?, ?)", reserved_emails
                    ).fetchall()
                    reserved_ids = tuple(int(row[0]) for row in reserved_rows)
                    if reserved_ids:
                        marks = ",".join("?" for _ in reserved_ids)
                        match_rows = connection.execute(
                            f"SELECT ID_MATCH FROM correspondencia WHERE ID_USUARIO IN ({marks}) "
                            f"OR ID_EMPRESA IN ({marks}) "
                            f"OR ID_ITEM_PERDIDO IN (SELECT ID_ITEM FROM item WHERE ID_USUARIO IN ({marks})) "
                            f"OR ID_ITEM_ACHADO IN (SELECT ID_ITEM FROM item WHERE ID_USUARIO IN ({marks}))",
                            reserved_ids * 4,
                        ).fetchall()
                        match_ids = tuple(int(row[0]) for row in match_rows)
                        if match_ids:
                            match_marks = ",".join("?" for _ in match_ids)
                            connection.execute(
                                f"DELETE FROM devolucao_evento WHERE ID_DEVOLUCAO IN "
                                f"(SELECT ID_DEVOLUCAO FROM devolucao WHERE ID_MATCH IN ({match_marks}))",
                                match_ids,
                            )
                            connection.execute(
                                f"DELETE FROM devolucao WHERE ID_MATCH IN ({match_marks})", match_ids
                            )
                            connection.execute(
                                f"DELETE FROM mensagem WHERE ID_CONVERSA IN "
                                f"(SELECT ID_CONVERSA FROM conversa WHERE ID_MATCH IN ({match_marks}))",
                                match_ids,
                            )
                            connection.execute(
                                f"DELETE FROM conversa WHERE ID_MATCH IN ({match_marks})", match_ids
                            )
                            connection.execute(
                                f"DELETE FROM correspondencia WHERE ID_MATCH IN ({match_marks})", match_ids
                            )
                        connection.execute(
                            f"DELETE FROM notificacao WHERE ID_USUARIO IN ({marks})", reserved_ids
                        )
                        connection.execute(
                            f"DELETE FROM item WHERE ID_USUARIO IN ({marks})", reserved_ids
                        )

                    demo_password = "ItemFY@2026"

                    def ensure_access_user(email: str, name: str, account_type: str,
                                           document: str, phone: str) -> int:
                        password_hash = bcrypt.hashpw(
                            demo_password.encode("utf-8"), bcrypt.gensalt(rounds=12)
                        ).decode("utf-8").replace("$2b$", "$2y$", 1)
                        existing = connection.execute(
                            "SELECT ID_USUARIO FROM usuario WHERE EMAIL = ?", (email,)
                        ).fetchone()
                        if existing:
                            user_id = int(existing[0])
                            connection.execute(
                                "UPDATE usuario SET NOME = ?, NOME_EXIBICAO = ?, TIPO_USUARIO = ?, "
                                "CPF_CNPJ = ?, AVALIACAO = 'Nova', ENDERECO = ?, SENHA = ?, TELEFONE = ? "
                                "WHERE ID_USUARIO = ?",
                                (name, name, account_type, document,
                                 "Recife - PE (conta de demonstração)", password_hash, phone, user_id),
                            )
                            return user_id
                        cursor = connection.execute(
                            "INSERT INTO usuario (NOME, NOME_EXIBICAO, TIPO_USUARIO, CPF_CNPJ, "
                            "AVALIACAO, ENDERECO, EMAIL, SENHA, TELEFONE) "
                            "VALUES (?, ?, ?, ?, 'Nova', ?, ?, ?, ?)",
                            (name, name, account_type, document,
                             "Recife - PE (conta de demonstração)", email, password_hash, phone),
                        )
                        return int(cursor.lastrowid)

                    demo_user_id = ensure_access_user(
                        "usuario@itemfy.test", "Usuário de demonstração", "USUARIO",
                        "DEMO-CPF-USUARIO-001", "81999990001",
                    )
                    demo_company_id = ensure_access_user(
                        "empresa@itemfy.test", "Empresa de demonstração", "EMPRESA",
                        "DEMO-CNPJ-EMPRESA-001", "81999990002",
                    )
                    demo_courier_user_id = ensure_access_user(
                        "entregador@itemfy.test", "Entregador de demonstração", "USUARIO",
                        "DEMO-CPF-ENTREGADOR-001", "81999990003",
                    )

                    connection.execute(
                        "INSERT INTO perfil_empresa (ID_USUARIO, RAZAO_SOCIAL, NOME_FANTASIA, "
                        "RESPONSAVEL_NOME, RESPONSAVEL_CPF_FINAL, ATIVIDADE, EMAIL_COMERCIAL, "
                        "TELEFONE_COMERCIAL, CEP, CIDADE, UF, SITE) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                        "ON CONFLICT(ID_USUARIO) DO UPDATE SET "
                        "RAZAO_SOCIAL=excluded.RAZAO_SOCIAL, NOME_FANTASIA=excluded.NOME_FANTASIA, "
                        "RESPONSAVEL_NOME=excluded.RESPONSAVEL_NOME, RESPONSAVEL_CPF_FINAL=excluded.RESPONSAVEL_CPF_FINAL, "
                        "ATIVIDADE=excluded.ATIVIDADE, EMAIL_COMERCIAL=excluded.EMAIL_COMERCIAL, "
                        "TELEFONE_COMERCIAL=excluded.TELEFONE_COMERCIAL, CEP=excluded.CEP, "
                        "CIDADE=excluded.CIDADE, UF=excluded.UF, SITE=excluded.SITE",
                        (demo_company_id, "Empresa de Demonstração ItemFY Ltda.",
                         "Empresa de Teste ItemFY", "Responsável de demonstração", "0000",
                         "Achados e perdidos (demonstração)", "empresa@itemfy.test",
                         "81999990002", "50000-000", "Recife", "PE", ""),
                    )

                    courier = connection.execute(
                        "SELECT ID_ENTREGADOR FROM entregador WHERE ID_USUARIO = ?",
                        (demo_courier_user_id,),
                    ).fetchone()
                    if courier:
                        connection.execute(
                            "UPDATE entregador SET DATA_NASCIMENTO = ?, CNH_CATEGORIA = 'AB', "
                            "CNH_DECLARADA_VALIDA = 1, VEICULO = ?, PLACA = ?, STATUS_VERIFICACAO = 'APROVADO', "
                            "EXPEDIENTE_ATIVO = 0, MOTO_MARCA = ?, MOTO_MODELO = ?, MOTO_COR = ?, "
                            "MOTO_ANO = ?, CNH_VALIDADE = ?, CNH_FINAL = '0000', "
                            "CONTATO_EMERGENCIA_NOME = ?, CONTATO_EMERGENCIA_TELEFONE = ?, "
                            "TERMO_ACEITO_EM = COALESCE(TERMO_ACEITO_EM, CURRENT_TIMESTAMP) "
                            "WHERE ID_ENTREGADOR = ?",
                            ("1995-06-10", "Motocicleta de demonstração", "TST0A00",
                             "ItemFY", "Moto de teste", "Laranja", 2024, "2030-12-31",
                             "Contato de demonstração", "81999990009", int(courier[0])),
                        )
                    else:
                        connection.execute(
                            "INSERT INTO entregador (ID_USUARIO, DATA_NASCIMENTO, CNH_CATEGORIA, "
                            "CNH_DECLARADA_VALIDA, VEICULO, PLACA, STATUS_VERIFICACAO, EXPEDIENTE_ATIVO, "
                            "MOTO_MARCA, MOTO_MODELO, MOTO_COR, MOTO_ANO, CNH_VALIDADE, CNH_FINAL, "
                            "CONTATO_EMERGENCIA_NOME, CONTATO_EMERGENCIA_TELEFONE, TERMO_ACEITO_EM) "
                            "VALUES (?, '1995-06-10', 'AB', 1, 'Motocicleta de demonstração', 'TST0A00', "
                            "'APROVADO', 0, 'ItemFY', 'Moto de teste', 'Laranja', 2024, '2030-12-31', "
                            "'0000', 'Contato de demonstração', '81999990009', CURRENT_TIMESTAMP)",
                            (demo_courier_user_id,),
                        )
                    connection.execute(
                        "INSERT INTO app_migration (MIGRATION_KEY) VALUES (?)",
                        ("access_accounts_only_v1",),
                    )
                # Move existing item photos outside /static so they require an authorized route.
                ITEM_DIR.mkdir(parents=True, exist_ok=True)
                legacy_photos = connection.execute(
                    "SELECT ID_ITEM, FOTO FROM item WHERE FOTO LIKE 'uploads/items/%'"
                ).fetchall()
                for photo_row in legacy_photos:
                    old_relative = str(photo_row[1] or '')
                    filename = Path(old_relative).name
                    if not filename or filename in {'.', '..'}:
                        continue
                    source = (ROOT / 'static' / old_relative).resolve()
                    destination = (ITEM_DIR / filename).resolve()
                    try:
                        if source.is_relative_to((ROOT / 'static' / 'uploads' / 'items').resolve()) and source.is_file():
                            if not destination.exists():
                                source.replace(destination)
                            if destination.is_file():
                                connection.execute(
                                    "UPDATE item SET FOTO = ? WHERE ID_ITEM = ?",
                                    (f'private_items/{filename}', int(photo_row[0])),
                                )
                    except OSError:
                        logger.warning("Não foi possível migrar foto privada do item %s", photo_row[0])

                connection.execute("DELETE FROM auth_throttle WHERE UPDATED_AT < datetime('now', '-2 days')")
                connection.execute("UPDATE usuario SET NOME_EXIBICAO = NOME WHERE TRIM(NOME_EXIBICAO) = ''")
                connection.execute("UPDATE usuario SET TEMA = 'light' WHERE TEMA NOT IN ('light', 'dark') OR TEMA IS NULL")
                connection.execute("UPDATE item SET DATA_CRIACAO = CURRENT_TIMESTAMP WHERE TRIM(DATA_CRIACAO) = ''")
                connection.commit()
            finally:
                connection.close()
            _SCHEMA_READY = True
            logger.info("SQLite pronto: %s", DATABASE_PATH)
        except (OSError, sqlite3.Error) as exc:
            logger.exception("Não foi possível inicializar o SQLite")
            raise DatabaseUnavailable from exc


def db_connect() -> sqlite3.Connection:
    try:
        initialize_database()
        connection = sqlite3.connect(DATABASE_PATH, timeout=20)
        connection.row_factory = _dict_row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 20000")
        return connection
    except (sqlite3.Error, OSError) as exc:
        logger.warning("Falha ao abrir SQLite: %s", exc)
        raise DatabaseUnavailable from exc


@contextmanager
def database() -> Iterator[tuple[sqlite3.Connection, sqlite3.Cursor]]:
    connection = db_connect()
    cursor = connection.cursor()
    try:
        yield connection, cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


def clean(value: object) -> str:
    return str(value or "").strip()


def logged_in() -> bool:
    return bool(session.get("usuario_id"))


def require_login():
    if not logged_in():
        return redirect(url_for("login"))
    return None


def csrf_valid() -> bool:
    supplied = request.form.get("csrf_token", "")
    stored = session.get("csrf_token", "")
    return bool(supplied and stored and secrets.compare_digest(supplied, stored))


def utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _throttle_digest(scope: str, value: str) -> str:
    material = f"{scope}|{value}".encode("utf-8", errors="replace")
    return hmac.new(app.config["SECRET_KEY"].encode("utf-8"), material, hashlib.sha256).hexdigest()


def login_throttle_key(email: str, remote_addr: str | None) -> str:
    return _throttle_digest("account", f"{email.casefold()}|{remote_addr or 'unknown'}")


def login_ip_throttle_key(remote_addr: str | None) -> str:
    return _throttle_digest("source", remote_addr or "unknown")


def login_key_is_blocked(cursor: sqlite3.Cursor, key_hash: str, now: datetime) -> bool:
    cursor.execute("SELECT BLOCKED_UNTIL FROM auth_throttle WHERE KEY_HASH = ?", (key_hash,))
    row = cursor.fetchone()
    if not row or not row.get("BLOCKED_UNTIL"):
        return False
    try:
        return datetime.fromisoformat(str(row["BLOCKED_UNTIL"])) > now
    except (TypeError, ValueError):
        return False


def register_login_failure(
    cursor: sqlite3.Cursor, key_hash: str, now: datetime, threshold: int = 5
) -> tuple[int, bool]:
    now_text = now.isoformat(sep=" ", timespec="seconds")
    cursor.execute("SELECT FAILURES, WINDOW_STARTED_AT, BLOCKED_UNTIL FROM auth_throttle WHERE KEY_HASH = ?", (key_hash,))
    row = cursor.fetchone()
    failures = 0
    window_start = now
    if row:
        try:
            window_start = datetime.fromisoformat(str(row["WINDOW_STARTED_AT"]))
        except (TypeError, ValueError):
            window_start = now
        if now - window_start <= timedelta(minutes=15):
            try:
                if row.get("BLOCKED_UNTIL") and datetime.fromisoformat(str(row["BLOCKED_UNTIL"])) > now:
                    return int(row["FAILURES"] or 0), True
            except (TypeError, ValueError):
                pass
            failures = int(row["FAILURES"] or 0)
        else:
            window_start = now
    failures += 1
    blocked_until = (now + timedelta(minutes=15)).isoformat(sep=" ", timespec="seconds") if failures >= threshold else None
    cursor.execute(
        "INSERT INTO auth_throttle (KEY_HASH, FAILURES, WINDOW_STARTED_AT, BLOCKED_UNTIL, UPDATED_AT) "
        "VALUES (?, ?, ?, ?, ?) ON CONFLICT(KEY_HASH) DO UPDATE SET "
        "FAILURES=excluded.FAILURES, WINDOW_STARTED_AT=excluded.WINDOW_STARTED_AT, "
        "BLOCKED_UNTIL=excluded.BLOCKED_UNTIL, UPDATED_AT=excluded.UPDATED_AT",
        (key_hash, failures, window_start.isoformat(sep=" ", timespec="seconds"), blocked_until, now_text),
    )
    return failures, bool(blocked_until)


_PIN_GUARDS = {
    "RETIRADA": ("PIN_RETIRADA_FALHAS", "PIN_RETIRADA_BLOQUEADO_ATE", "CODIGO_RETIRADA_HASH"),
    "COLETA": ("PIN_COLETA_FALHAS", "PIN_COLETA_BLOQUEADO_ATE", "CODIGO_COLETA_HASH"),
    "ENTREGA": ("PIN_ENTREGA_FALHAS", "PIN_ENTREGA_BLOQUEADO_ATE", "CODIGO_ENTREGA_HASH"),
}

def verify_pin_with_throttle(cursor: sqlite3.Cursor, row: dict, pin: str, purpose: str) -> tuple[bool, bool]:
    failures_column, blocked_column, hash_column = _PIN_GUARDS[purpose]
    now = utc_now_naive()
    blocked_value = row.get(blocked_column)
    if blocked_value:
        try:
            blocked_until = datetime.fromisoformat(str(blocked_value))
            if blocked_until > now:
                return False, True
        except (TypeError, ValueError):
            pass
        cursor.execute(
            f"UPDATE devolucao SET {failures_column} = 0, {blocked_column} = NULL WHERE ID_DEVOLUCAO = ?",
            (row["ID_DEVOLUCAO"],),
        )
        failures = 0
    else:
        failures = int(row.get(failures_column) or 0)
    if verify_pin(pin, row.get(hash_column)):
        cursor.execute(
            f"UPDATE devolucao SET {failures_column} = 0, {blocked_column} = NULL WHERE ID_DEVOLUCAO = ?",
            (row["ID_DEVOLUCAO"],),
        )
        return True, False
    failures += 1
    blocked_until = (now + timedelta(minutes=15)).isoformat(sep=" ", timespec="seconds") if failures >= 5 else None
    cursor.execute(
        f"UPDATE devolucao SET {failures_column} = ?, {blocked_column} = ? WHERE ID_DEVOLUCAO = ?",
        (failures, blocked_until, row["ID_DEVOLUCAO"]),
    )
    return False, bool(blocked_until)


@app.before_request
def protect_posts():
    if request.method == "POST" and not csrf_valid():
        abort(400, description="A validação de segurança expirou. Atualize a página e tente novamente.")


@app.before_request
def validate_session_version():
    if not session.get("usuario_id"):
        return None
    try:
        with database() as (_, cursor):
            cursor.execute("SELECT SESSAO_VERSAO FROM usuario WHERE ID_USUARIO = ?", (int(session["usuario_id"]),))
            row = cursor.fetchone()
    except (DatabaseUnavailable, sqlite3.Error):
        return None
    if not row:
        session.clear()
        return redirect(url_for("login"))
    current_version = int(row.get("SESSAO_VERSAO") or 1)
    session_version = session.get("sessao_versao")
    if session_version is None:
        session["sessao_versao"] = current_version
    elif int(session_version) != current_version:
        session.clear()
        flash("Sua sessão foi encerrada porque as credenciais da conta foram alteradas. Entre novamente.", "info")
        return redirect(url_for("login"))
    return None


COURIER_PORTAL_ENDPOINTS = {
    "index", "login", "logout", "courier_portal", "courier_shift", "courier_jobs",
    "courier_jobs_api", "courier_accept_job", "courier_collect_job", "courier_start_route",
    "courier_finish_job", "settings", "save_all_settings", "security_settings",
    "change_password", "notifications", "mark_all_notifications", "mark_notification",
    "health", "static",
}

@app.before_request
def keep_couriers_in_their_portal():
    uid = session.get("usuario_id")
    endpoint = request.endpoint
    if not uid or not endpoint or endpoint in COURIER_PORTAL_ENDPOINTS:
        return None
    try:
        with database() as (_, cursor):
            cursor.execute("SELECT 1 FROM entregador WHERE ID_USUARIO = ? LIMIT 1", (int(uid),))
            is_courier = bool(cursor.fetchone())
    except (DatabaseUnavailable, sqlite3.Error):
        return None
    if is_courier:
        return redirect(url_for("courier_portal"))
    return None


@app.after_request
def harden_response(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(self)")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; "
        "script-src 'self' https://unpkg.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://unpkg.com; "
        "font-src 'self' https://fonts.gstatic.com https://unpkg.com; img-src 'self' data: blob: https://*.tile.openstreetmap.org; "
        "connect-src 'self' https://nominatim.openstreetmap.org"
    )
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    if app.config.get("SESSION_COOKIE_SECURE"):
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if session.get("usuario_id") or request.endpoint in {"message_attachment", "item_photo"}:
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["Pragma"] = "no-cache"
    return response


def current_user() -> dict | None:
    if not logged_in():
        return None
    try:
        with database() as (_, cursor):
            cursor.execute("SELECT * FROM usuario WHERE ID_USUARIO = ?", (int(session["usuario_id"]),))
            user = cursor.fetchone()
        if not user:
            session.clear()
        return user
    except (DatabaseUnavailable, sqlite3.Error):
        return None


@app.context_processor
def inject_template_helpers():
    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_urlsafe(32)
    user = current_user() if logged_in() else None
    unread = 0
    courier_profile = None
    if user:
        try:
            with database() as (_, cursor):
                cursor.execute("SELECT COUNT(*) AS total FROM notificacao WHERE ID_USUARIO = ? AND LIDA = 0", (user["ID_USUARIO"],))
                unread = int(cursor.fetchone()["total"])
                cursor.execute("SELECT * FROM entregador WHERE ID_USUARIO = ?", (user["ID_USUARIO"],))
                courier_profile = cursor.fetchone()
        except (DatabaseUnavailable, sqlite3.Error):
            unread = 0
    return {
        "csrf_token": session["csrf_token"],
        "current_year": datetime.now(LOCAL_TZ).year,
        "current_date": datetime.now(LOCAL_TZ).date().isoformat(),
        "logged_in": logged_in(),
        "nav_user": user,
        "unread_notifications": unread,
        "display_name": (user.get("NOME_EXIBICAO") or user.get("NOME")) if user else "",
        "user_theme": "dark" if user and user.get("TEMA") == "dark" else "light",
        "compact_mode": False,
        "nav_courier": courier_profile,
    }


def safe_database_operation(fn):
    try:
        return fn()
    except DatabaseUnavailable:
        return render_template("database_error.html"), 503
    except sqlite3.Error:
        logger.exception("Falha em operação SQLite")
        return render_template("database_error.html"), 503


def create_notification(cursor: sqlite3.Cursor, user_id: int, kind: str, title: str, message: str, link: str) -> None:
    cursor.execute("SELECT NOTIF_MATCH, NOTIF_MENSAGEM, NOTIF_SISTEMA FROM usuario WHERE ID_USUARIO = ?", (user_id,))
    prefs = cursor.fetchone()
    if not prefs:
        return
    allowed = {
        "match": bool(prefs["NOTIF_MATCH"]),
        "message": bool(prefs["NOTIF_MENSAGEM"]),
        "system": bool(prefs["NOTIF_SISTEMA"]),
    }.get(kind, True)
    if not allowed:
        return
    cursor.execute(
        "INSERT INTO notificacao (ID_USUARIO, TIPO, TITULO, MENSAGEM, LINK) VALUES (?, ?, ?, ?, ?)",
        (user_id, kind, title, message, link),
    )


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", clean(value).lower())
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return " ".join(value.split())


def similarity(left: str, right: str) -> float:
    a, b = normalize_text(left), normalize_text(right)
    if not a or not b:
        return -1.0
    sequence = difflib.SequenceMatcher(None, a, b).ratio()
    tokens_a, tokens_b = set(a.split()), set(b.split())
    jaccard = len(tokens_a & tokens_b) / max(1, len(tokens_a | tokens_b))
    return max(sequence, (sequence * 0.65) + (jaccard * 0.35))


def date_similarity(left: str, right: str) -> float:
    try:
        a, b = date.fromisoformat(left), date.fromisoformat(right)
    except (TypeError, ValueError):
        return -1.0
    days = abs((a - b).days)
    if days <= 1:
        return 1.0
    if days <= 7:
        return 0.90
    if days <= 15:
        return 0.75
    if days <= 30:
        return 0.55
    if days <= 60:
        return 0.30
    if days <= 120:
        return 0.12
    return 0.0


def calculate_match(lost: dict, found: dict) -> tuple[int, list[str], list[dict[str, object]]]:
    """Weighted comparison with an explainable breakdown and missing-field normalization."""
    weighted: list[tuple[float, float]] = []
    reasons: list[str] = []
    breakdown: list[dict[str, object]] = []

    def add(label: str, left: str, right: str, weight: float, exact: bool = False) -> None:
        if not clean(left) or not clean(right):
            return
        score = (1.0 if normalize_text(left) == normalize_text(right) else 0.0) if exact else similarity(left, right)
        weighted.append((score, weight))
        breakdown.append({"criterio": label, "peso": int(weight), "similaridade": round(score * 100)})
        if score >= 0.72:
            reasons.append(label)

    category_lost = clean(lost.get("CATEGORIA", ""))
    category_found = clean(found.get("CATEGORIA", ""))
    category_aliases = {
        "acessorios": "acessorios pessoais",
        "oculos": "acessorios pessoais",
        "chaves": "chaves e controles",
        "bagagem e bolsas": "bolsas mochilas e malas",
        "documentos": "documentos e cartoes",
        "material escolar": "material escolar e escritorio",
        "joias e relogios": "joias e relogios",
        "bebe e infantil": "roupas e calcados",
    }
    category_left_key = normalize_text(category_lost)
    category_right_key = normalize_text(category_found)
    category_left_key = category_aliases.get(category_left_key, category_left_key)
    category_right_key = category_aliases.get(category_right_key, category_right_key)
    # "Outros" is a legacy/default bucket, not evidence that two objects differ.
    if category_left_key != "outros" and category_right_key != "outros":
        weighted.append((1.0 if category_left_key == category_right_key else 0.0, 25))
        breakdown.append({"criterio": "Categoria", "peso": 25, "similaridade": 100 if category_left_key == category_right_key else 0})
        if category_left_key == category_right_key:
            reasons.append("Categoria")
    add("Nome do objeto", lost.get("NOME", ""), found.get("NOME", ""), 20)
    add("Marca", lost.get("MARCA", ""), found.get("MARCA", ""), 10)
    add("Cor", lost.get("COR", ""), found.get("COR", ""), 8)
    public_lost = " ".join([clean(lost.get("DESCRICAO")), clean(lost.get("DETALHES_PUBLICOS"))])
    public_found = " ".join([clean(found.get("DESCRICAO")), clean(found.get("DETALHES_PUBLICOS"))])
    add("Características", public_lost, public_found, 17)
    add("Localização", lost.get("LOCAL_OCORRENCIA", ""), found.get("LOCAL_OCORRENCIA", ""), 12)
    dscore = date_similarity(clean(lost.get("DATA_OCORRENCIA")), clean(found.get("DATA_OCORRENCIA")))
    if dscore >= 0:
        weighted.append((dscore, 8))
        breakdown.append({"criterio": "Data", "peso": 8, "similaridade": round(dscore * 100)})
        if dscore >= 0.75:
            reasons.append("Datas próximas")
    if not weighted:
        return 0, [], []
    possible_weight = sum(weight for _, weight in weighted)
    final = round((sum(score * weight for score, weight in weighted) / possible_weight) * 100)
    for part in breakdown:
        part["peso_efetivo"] = round((float(part["peso"]) / possible_weight) * 100, 1)
        part["contribuicao"] = round((float(part["similaridade"]) / 100) * float(part["peso_efetivo"]), 1)
    return max(0, min(100, final)), reasons, breakdown


def maybe_create_matches(cursor: sqlite3.Cursor, new_item_id: int) -> None:
    cursor.execute("SELECT * FROM item WHERE ID_ITEM = ?", (new_item_id,))
    new_item = cursor.fetchone()
    if not new_item:
        return
    new_type = new_item["TIPO"]
    opposite_type = "ACHADO" if new_type == "PERDIDO" else "PERDIDO"
    cursor.execute(
        "SELECT i.*, u.TIPO_USUARIO FROM item i JOIN usuario u ON u.ID_USUARIO = i.ID_USUARIO "
        "WHERE i.TIPO = ? AND i.STATUS = 'ATIVO' AND i.ID_USUARIO <> ? ORDER BY i.ID_ITEM DESC",
        (opposite_type, new_item["ID_USUARIO"]),
    )
    candidates = cursor.fetchall()
    for other in candidates:
        lost, found = (new_item, other) if new_type == "PERDIDO" else (other, new_item)
        if not lost or not found:
            continue
        score, reasons, breakdown = calculate_match(lost, found)
        if score < MATCH_SUGGESTION_THRESHOLD:
            continue
        cursor.execute(
            "SELECT ID_USUARIO, TIPO_USUARIO FROM usuario WHERE ID_USUARIO IN (?, ?)",
            (lost["ID_USUARIO"], found["ID_USUARIO"]),
        )
        account_types = {row["ID_USUARIO"]: row["TIPO_USUARIO"] for row in cursor.fetchall()}
        if account_types.get(lost["ID_USUARIO"]) != "USUARIO" or account_types.get(found["ID_USUARIO"]) != "EMPRESA":
            continue
        chat_enabled = 1 if score >= MATCH_CHAT_THRESHOLD else 0
        match_status = "CONTATO_LIBERADO" if chat_enabled else "SUGESTAO"
        cursor.execute(
            "INSERT OR IGNORE INTO correspondencia "
            "(ID_ITEM_PERDIDO, ID_ITEM_ACHADO, ID_USUARIO, ID_EMPRESA, PONTUACAO, MOTIVOS, CALCULO, STATUS, CHAT_LIBERADO) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (lost["ID_ITEM"], found["ID_ITEM"], lost["ID_USUARIO"], found["ID_USUARIO"], score,
             json.dumps(reasons, ensure_ascii=False), json.dumps(breakdown, ensure_ascii=False), match_status, chat_enabled),
        )
        if cursor.rowcount == 0:
            continue
        match_id = cursor.lastrowid
        if chat_enabled:
            cursor.execute("INSERT OR IGNORE INTO conversa (ID_MATCH) VALUES (?)", (match_id,))
            title = "Possível correspondência encontrada"
            body = f"O ItemFY encontrou {score}% de compatibilidade entre ‘{lost['NOME']}’ e um item encontrado. O chat está liberado."
        else:
            title = "Nova sugestão de correspondência"
            body = f"Encontramos uma possível relação ({score}%) entre ‘{lost['NOME']}’ e um item encontrado."
        create_notification(cursor, int(lost["ID_USUARIO"]), "match", title, body, url_for("matches"))
        create_notification(cursor, int(found["ID_USUARIO"]), "match", title, body, url_for("matches"))


def save_image(file_storage, destination: Path) -> str | None:
    if not file_storage or not file_storage.filename:
        return None
    safe_name = secure_filename(file_storage.filename)
    extension = Path(safe_name).suffix.lower()
    allowed = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".webp": "webp"}
    if extension not in allowed:
        raise ValueError("Use uma imagem JPG, PNG ou WebP.")
    raw = file_storage.stream.read(MAX_IMAGE_BYTES + 1)
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("A imagem deve ter no máximo 4 MB.")
    valid = (
        (allowed[extension] == "jpeg" and raw.startswith(b"\xff\xd8\xff"))
        or (allowed[extension] == "png" and raw.startswith(b"\x89PNG\r\n\x1a\n"))
        or (allowed[extension] == "webp" and len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP")
    )
    if not valid:
        raise ValueError("O arquivo enviado não parece ser uma imagem válida.")
    filename = f"{uuid.uuid4().hex}{extension}"
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / filename
    target.write_bytes(raw)
    if destination.resolve() == ITEM_DIR.resolve():
        return f"private_items/{filename}"
    return f"uploads/{destination.name}/{filename}"


def remove_upload(relative_path: str | None) -> None:
    if not relative_path:
        return
    try:
        if relative_path.startswith("private_chat/"):
            candidate = (CHAT_DIR / relative_path.split("/", 1)[1]).resolve()
            allowed_root = CHAT_DIR.resolve()
        elif relative_path.startswith("private_items/"):
            candidate = (ITEM_DIR / relative_path.split("/", 1)[1]).resolve()
            allowed_root = ITEM_DIR.resolve()
        else:
            candidate = (ROOT / "static" / relative_path).resolve()
            allowed_root = UPLOAD_DIR.resolve()
        if candidate.is_relative_to(allowed_root) and candidate.is_file():
            candidate.unlink()
    except (OSError, ValueError):
        logger.warning("Não foi possível remover upload antigo: %s", relative_path)


def _code_cipher() -> Fernet:
    key = hashlib.sha256(app.config["SECRET_KEY"].encode("utf-8")).digest()
    import base64
    return Fernet(base64.urlsafe_b64encode(key))


def protect_pin(pin: str) -> tuple[str, str]:
    digest = hmac.new(app.config["SECRET_KEY"].encode("utf-8"), pin.encode("ascii"), hashlib.sha256).hexdigest()
    encrypted = _code_cipher().encrypt(pin.encode("ascii")).decode("ascii")
    return digest, encrypted


def verify_pin(pin: str, digest: str | None) -> bool:
    if not digest or not re.fullmatch(r"\d{4}", pin or ""):
        return False
    supplied = hmac.new(app.config["SECRET_KEY"].encode("utf-8"), pin.encode("ascii"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(supplied, digest)


def reveal_pin(encrypted: str | None) -> str | None:
    if not encrypted:
        return None
    try:
        return _code_cipher().decrypt(encrypted.encode("ascii")).decode("ascii")
    except (InvalidToken, ValueError):
        return None


def validate_cpf(value: str) -> bool:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) != 11 or digits == digits[0] * 11:
        return False
    for length in (9, 10):
        total = sum(int(digits[i]) * (length + 1 - i) for i in range(length))
        check = (total * 10) % 11
        if check == 10:
            check = 0
        if check != int(digits[length]):
            return False
    return True


def validate_cnpj(value: str) -> bool:
    digits = re.sub(r"\D", "", value or "")
    if len(digits) != 14 or digits == digits[0] * 14:
        return False
    weights = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    first_sum = sum(int(digits[i]) * weights[i] for i in range(12))
    first = 0 if first_sum % 11 < 2 else 11 - first_sum % 11
    weights2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    second_sum = sum(int(digits[i]) * weights2[i] for i in range(13))
    second = 0 if second_sum % 11 < 2 else 11 - second_sum % 11
    return digits[-2:] == f"{first}{second}"


def validate_strong_password(password: str, confirmation: str) -> bool:
    return (
        len(password) >= 12
        and len(password.encode("utf-8")) <= 72
        and any(c.isupper() for c in password)
        and any(c.islower() for c in password)
        and any(c.isdigit() for c in password)
        and any(not c.isalnum() for c in password)
        and secrets.compare_digest(password, confirmation)
    )


def geocode_lookup(query: str, reverse: tuple[float, float] | None = None) -> list[dict[str, object]] | dict[str, object] | None:
    """Consulta Nominatim sob demanda, com cache e limite global de uma chamada/segundo."""
    global _NOMINATIM_LAST_REQUEST
    if reverse:
        lat, lon = reverse
        cache_key = f"reverse:{lat:.5f}:{lon:.5f}"
        endpoint = f"{NOMINATIM_BASE_URL.rstrip('/')}/reverse?" + urllib.parse.urlencode(
            {"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18}
        )
    else:
        text_query = clean(query)
        if len(text_query) < 5 or len(text_query) > 180:
            return []
        cache_key = "search:" + normalize_text(text_query)
        endpoint = f"{NOMINATIM_BASE_URL.rstrip('/')}/search?" + urllib.parse.urlencode(
            {"format": "jsonv2", "q": text_query, "limit": 5, "countrycodes": "br", "addressdetails": 1}
        )
    with database() as (_, cursor):
        cursor.execute("SELECT RESULTADO FROM geocode_cache WHERE CACHE_KEY = ?", (cache_key,))
        cached = cursor.fetchone()
    if cached:
        try:
            return json.loads(cached["RESULTADO"])
        except (TypeError, json.JSONDecodeError):
            pass
    with _NOMINATIM_LOCK:
        wait = 1.05 - (monotonic_time.monotonic() - _NOMINATIM_LAST_REQUEST)
        if wait > 0:
            monotonic_time.sleep(wait)
        request_obj = urllib.request.Request(
            endpoint,
            headers={"User-Agent": NOMINATIM_USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.6"},
        )
        _NOMINATIM_LAST_REQUEST = monotonic_time.monotonic()
        try:
            with urllib.request.urlopen(request_obj, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            logger.warning("Falha de geocodificação: %s", exc)
            return None
    result: object
    if reverse:
        result = {
            "lat": float(payload.get("lat", lat)), "lon": float(payload.get("lon", lon)),
            "display_name": clean(payload.get("display_name")),
        }
    else:
        result = [
            {"lat": float(item["lat"]), "lon": float(item["lon"]), "display_name": clean(item.get("display_name"))}
            for item in payload if item.get("lat") and item.get("lon")
        ]
    with database() as (_, cursor):
        cursor.execute("INSERT INTO geocode_cache (CACHE_KEY, RESULTADO) VALUES (?, ?) ON CONFLICT(CACHE_KEY) DO UPDATE SET RESULTADO=excluded.RESULTADO, DATA_CRIACAO=CURRENT_TIMESTAMP",
                       (cache_key, json.dumps(result, ensure_ascii=False)))
        cursor.execute("DELETE FROM geocode_cache WHERE DATA_CRIACAO < datetime('now', '-90 days')")
    return result


def estimate_delivery_quote(lat1: float, lon1: float, lat2: float, lon2: float, now: datetime | None = None) -> dict[str, object]:
    """Transparent local estimate; uses straight-line distance + 25% road allowance, not live routing."""
    for value, low, high in ((lat1, -90, 90), (lat2, -90, 90), (lon1, -180, 180), (lon2, -180, 180)):
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError("Coordenadas inválidas.")
    radius = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    straight_km = radius * 2 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1 - a)))
    road_km = max(0.8, straight_km * 1.25)
    local_now = now or datetime.now(LOCAL_TZ)
    weekday = local_now.weekday()
    hour = local_now.hour
    peak = 1.18 if weekday < 6 and (7 <= hour < 9 or 17 <= hour < 20) else 1.0
    day = 1.00 if weekday < 4 else (1.05 if weekday == 4 else (1.12 if weekday == 5 else 1.15))
    with database() as (_, cursor):
        cursor.execute("SELECT COUNT(*) AS N FROM entregador e WHERE e.STATUS_VERIFICACAO = 'APROVADO' AND e.EXPEDIENTE_ATIVO = 1 AND NOT EXISTS (SELECT 1 FROM devolucao d WHERE d.ID_ENTREGADOR = e.ID_ENTREGADOR AND d.STATUS IN ('ACEITA','COLETADO','EM_ROTA'))")
        online = int(cursor.fetchone()["N"] or 0)
    availability = 1.30 if online == 0 else (1.22 if online == 1 else (1.12 if online <= 3 else (1.05 if online <= 6 else 1.0)))
    try:
        base = max(0.0, float(os.getenv("ITEMFY_DELIVERY_BASE", "5.00")))
        per_km = max(0.0, float(os.getenv("ITEMFY_DELIVERY_PER_KM", "1.85")))
        courier_percent = min(0.95, max(0.50, float(os.getenv("ITEMFY_COURIER_SHARE", "0.88"))))
    except ValueError:
        base, per_km, courier_percent = 5.00, 1.85, 0.88
    subtotal = base + road_km * per_km
    total = math.ceil(max(8.00, subtotal * peak * day * availability) * 2) / 2
    courier_share = round(total * courier_percent, 2)
    operation_fee = round(total - courier_share, 2)
    return {
        "distancia_km": round(road_km, 1),
        "distancia_linha_reta_km": round(straight_km, 1),
        "tarifa_base": base,
        "valor_km": per_km,
        "subtotal": round(subtotal, 2),
        "multiplicador_pico": peak,
        "multiplicador_dia": day,
        "multiplicador_disponibilidade": availability,
        "entregadores_online": online,
        "valor_total": total,
        "valor_entregador": courier_share,
        "taxa_operacao": operation_fee,
        "percentual_entregador": round(courier_percent * 100, 1),
        "observacao": "Estimativa por coordenadas com margem de 25% para trajeto viário. Não é rota ou tarifa em tempo real.",
    }


def create_devolution_event(cursor: sqlite3.Cursor, devolution_id: int, user_id: int | None, event: str, description: str) -> None:
    cursor.execute("INSERT INTO devolucao_evento (ID_DEVOLUCAO, ID_USUARIO, EVENTO, DESCRICAO) VALUES (?, ?, ?, ?)",
                   (devolution_id, user_id, event, description))


def match_for_participant(cursor: sqlite3.Cursor, match_id: int, user_id: int):
    cursor.execute("SELECT * FROM correspondencia WHERE ID_MATCH = ? AND (ID_USUARIO = ? OR ID_EMPRESA = ?)",
                   (match_id, user_id, user_id))
    row = cursor.fetchone()
    if not row:
        abort(404)
    return row


def get_courier_for_user(cursor: sqlite3.Cursor, user_id: int):
    cursor.execute("SELECT * FROM entregador WHERE ID_USUARIO = ?", (user_id,))
    return cursor.fetchone()


@app.get("/")
def index():
    return render_template("index.html", page_title="ItemFY — O que foi perdido merece uma segunda chance.")


@app.get("/termos")
def terms_of_service():
    return render_template("termos.html", page_title="Termos de Serviço — ItemFY")


@app.get("/privacidade")
def privacy_policy():
    return render_template("privacidade.html", page_title="Política de Privacidade — ItemFY")


@app.get("/laboratorio")
def interface_lab():
    # Local-only entry point for exercising the three real role interfaces.
    if request.remote_addr not in {"127.0.0.1", "::1"}:
        abort(404)
    return render_template("laboratorio.html", page_title="Laboratório de interfaces — ItemFY")


@app.get("/login")
def login():
    if logged_in():
        with database() as (_, cursor):
            cursor.execute("SELECT 1 FROM entregador WHERE ID_USUARIO = ?", (int(session["usuario_id"]),))
            is_courier = bool(cursor.fetchone())
        return redirect(url_for("courier_portal" if is_courier else "dashboard"))
    return render_template("login.html", show_error=request.args.get("erro") == "1", created=request.args.get("cadastro") == "1")


@app.post("/autenticar")
def authenticate():
    email = clean(request.form.get("email")).lower()[:190]
    password = request.form.get("senha", "")
    if not email or not password or len(password.encode("utf-8", errors="ignore")) > 72:
        return redirect(url_for("login", erro=1))

    account_throttle_key = login_throttle_key(email, request.remote_addr)
    source_throttle_key = login_ip_throttle_key(request.remote_addr)
    now = utc_now_naive()

    def operation():
        with database() as (_, cursor):
            # Limite por conta/origem e um segundo limite por origem para impedir
            # password spraying com vários e-mails diferentes no mesmo cliente.
            if login_key_is_blocked(cursor, account_throttle_key, now) or login_key_is_blocked(cursor, source_throttle_key, now):
                return redirect(url_for("login", erro=1))

            cursor.execute("SELECT * FROM usuario WHERE EMAIL = ? LIMIT 1", (email,))
            user = cursor.fetchone()
            valid = False
            if user:
                stored = str(user.get("SENHA") or "")
                if stored.startswith(("$2a$", "$2b$", "$2y$")):
                    try:
                        valid = bcrypt.checkpw(password.encode("utf-8"), stored.replace("$2y$", "$2b$", 1).encode("utf-8"))
                    except (ValueError, TypeError):
                        valid = False
                elif stored and secrets.compare_digest(stored, password):
                    new_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8").replace("$2b$", "$2y$", 1)
                    cursor.execute("UPDATE usuario SET SENHA = ? WHERE ID_USUARIO = ?", (new_hash, user["ID_USUARIO"]))
                    valid = True
                else:
                    # Hash de custo fixo em contas legadas com senha incompatível.
                    bcrypt.checkpw(password.encode("utf-8"), _DUMMY_PASSWORD_HASH)
            else:
                bcrypt.checkpw(password.encode("utf-8"), _DUMMY_PASSWORD_HASH)

            if not valid:
                _, account_blocked = register_login_failure(cursor, account_throttle_key, now, threshold=5)
                _, source_blocked = register_login_failure(cursor, source_throttle_key, now, threshold=30)
                logger.info("Falha de autenticação; bloqueio de conta=%s origem=%s", account_blocked, source_blocked)
                return redirect(url_for("login", erro=1))

            cursor.execute("DELETE FROM auth_throttle WHERE KEY_HASH = ?", (account_throttle_key,))
            session.clear()
            session.permanent = True
            session["csrf_token"] = secrets.token_urlsafe(32)
            session["usuario_id"] = int(user["ID_USUARIO"])
            session["usuario_tipo"] = user["TIPO_USUARIO"]
            session["sessao_versao"] = int(user.get("SESSAO_VERSAO") or 1)
            cursor.execute("SELECT 1 FROM entregador WHERE ID_USUARIO = ?", (user["ID_USUARIO"],))
            return redirect(url_for("courier_portal" if cursor.fetchone() else "dashboard"))

    return safe_database_operation(operation)

@app.get("/registro")
def register_choice():
    if logged_in():
        return redirect(url_for("dashboard"))
    return render_template("registro.html")


@app.get("/cadastro/<tipo>")
def register_form(tipo: str):
    if logged_in():
        return redirect(url_for("dashboard"))
    tipo = tipo.lower()
    if tipo not in {"usuario", "empresa"}:
        return redirect(url_for("register_choice"))
    company = tipo == "empresa"
    return render_template("cadastrar_usuario.html", tipo_banco="EMPRESA" if company else "USUARIO", company=company,
                           titulo="Cadastro de empresa" if company else "Cadastro pessoal")


@app.post("/salvar-usuario")
def save_user():
    tipo = clean(request.form.get("tipo_usuario")).upper()
    nome = clean(request.form.get("nome"))
    document_raw = clean(request.form.get("cpf_cnpj"))
    document = re.sub(r"\D", "", document_raw)
    phone = clean(request.form.get("telefone"))
    email = clean(request.form.get("email")).lower()
    address = clean(request.form.get("endereco"))
    password = request.form.get("senha", "")
    confirmation = request.form.get("confirmar_senha", "")
    target = url_for("register_form", tipo="empresa" if tipo == "EMPRESA" else "usuario")
    if tipo not in {"USUARIO", "EMPRESA"}:
        flash("Tipo de conta inválido.", "error")
        return redirect(url_for("register_choice"))
    if request.form.get("aceite_termos") != "on":
        flash("Para criar sua conta, é necessário aceitar os Termos de Serviço e a Política de Privacidade.", "error")
        return redirect(target)
    terms_accepted_at = datetime.now(LOCAL_TZ).isoformat(timespec="seconds")
    email_consent = 1 if request.form.get("consentimento_email") == "on" else 0
    email_consent_at = terms_accepted_at if email_consent else None
    if not all([nome, document, phone, email, address, password]):
        flash("Preencha os campos obrigatórios.", "error")
        return redirect(target)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        flash("Informe um e-mail válido.", "error")
        return redirect(target)
    if not re.fullmatch(r"[0-9+() .-]{10,20}", phone):
        flash("Informe um telefone válido com DDD.", "error")
        return redirect(target)
    if len(nome) > 150 or len(document) > 14 or len(phone) > 20 or len(email) > 190 or len(address) > 190:
        flash("Um ou mais campos ultrapassaram o limite permitido.", "error")
        return redirect(target)
    if tipo == "USUARIO":
        if not validate_cpf(document):
            flash("Confira o CPF informado.", "error")
            return redirect(target)
        company_data = None
    else:
        cnpj = document
        legal_name = clean(request.form.get("razao_social"))
        trade_name = clean(request.form.get("nome_fantasia")) or nome
        responsible = clean(request.form.get("responsavel_nome"))
        responsible_cpf = re.sub(r"\D", "", clean(request.form.get("responsavel_cpf")))
        activity = clean(request.form.get("atividade"))
        business_email = clean(request.form.get("email_comercial")).lower()
        business_phone = clean(request.form.get("telefone_comercial"))
        cep = re.sub(r"\D", "", clean(request.form.get("cep")))
        city = clean(request.form.get("cidade"))
        state = clean(request.form.get("uf")).upper()
        site = clean(request.form.get("site"))
        if not validate_cnpj(cnpj):
            flash("Confira o CNPJ informado.", "error")
            return redirect(target)
        if not all([legal_name, responsible, activity, business_email, business_phone, city, state]):
            flash("Preencha os dados da empresa e do responsável.", "error")
            return redirect(target)
        if not validate_cpf(responsible_cpf):
            flash("Confira o CPF do responsável legal.", "error")
            return redirect(target)
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", business_email) or not re.fullmatch(r"[A-Z]{2}", state):
            flash("Confira o e-mail comercial e a UF.", "error")
            return redirect(target)
        if cep and len(cep) != 8:
            flash("O CEP deve conter 8 números.", "error")
            return redirect(target)
        if site and not re.fullmatch(r"https?://[^\s]+", site, re.I):
            flash("O site da empresa deve começar com http:// ou https://.", "error")
            return redirect(target)
        if len(legal_name) > 180 or len(trade_name) > 150 or len(responsible) > 150 or len(activity) > 100 or len(city) > 100 or len(site) > 200:
            flash("Revise o tamanho dos campos da empresa.", "error")
            return redirect(target)
        company_data = (legal_name, trade_name, responsible, responsible_cpf[-4:], activity, business_email, business_phone, cep, city, state, site)
        nome = trade_name
    if not validate_strong_password(password, confirmation):
        flash("Use uma senha com pelo menos 12 caracteres, maiúscula, minúscula, número, símbolo e confirmação idêntica.", "error")
        return redirect(target)
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8").replace("$2b$", "$2y$", 1)
    try:
        with database() as (_, cursor):
            cursor.execute("SELECT ID_USUARIO FROM usuario WHERE EMAIL = ? OR CPF_CNPJ = ? LIMIT 1", (email, document))
            if cursor.fetchone():
                flash("Já existe uma conta com esse e-mail ou documento.", "error")
                return redirect(target)
            cursor.execute(
                "INSERT INTO usuario (NOME, NOME_EXIBICAO, TIPO_USUARIO, CPF_CNPJ, AVALIACAO, ENDERECO, EMAIL, SENHA, TELEFONE, ACEITE_TERMOS_EM, VERSAO_TERMOS, CONSENTIMENTO_EMAIL, CONSENTIMENTO_EMAIL_EM) VALUES (?, ?, ?, ?, 'Nova', ?, ?, ?, ?, ?, ?, ?, ?)",
                (nome, nome, tipo, document, address, email, password_hash, phone, terms_accepted_at, TERMS_VERSION, email_consent, email_consent_at),
            )
            new_uid = int(cursor.lastrowid)
            if company_data:
                cursor.execute(
                    "INSERT INTO perfil_empresa (ID_USUARIO, RAZAO_SOCIAL, NOME_FANTASIA, RESPONSAVEL_NOME, RESPONSAVEL_CPF_FINAL, ATIVIDADE, EMAIL_COMERCIAL, TELEFONE_COMERCIAL, CEP, CIDADE, UF, SITE) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (new_uid, *company_data),
                )
        return redirect(url_for("login", cadastro=1))
    except sqlite3.IntegrityError:
        flash("Já existe uma conta com esse e-mail ou documento.", "error")
        return redirect(target)
    except sqlite3.Error:
        logger.exception("Erro ao cadastrar usuário")
        flash("Não foi possível concluir o cadastro.", "error")
        return redirect(target)


@app.get("/cadastro-entregador")
def courier_registration():
    if logged_in():
        user = current_user()
        if not user or user["TIPO_USUARIO"] != "USUARIO":
            return redirect(url_for("dashboard"))
        with database() as (_, cursor):
            existing = get_courier_for_user(cursor, int(user["ID_USUARIO"]))
        if existing:
            return redirect(url_for("courier_portal"))
        return render_template("cadastrar_entregador.html", existing_account=True)
    return render_template("cadastrar_entregador.html", existing_account=False)


@app.post("/cadastro-entregador")
def save_courier_registration():
    uid = int(session["usuario_id"]) if logged_in() else None
    birth_raw = clean(request.form.get("data_nascimento"))
    category = clean(request.form.get("cnh_categoria")).upper()
    cnh_expiry_raw = clean(request.form.get("cnh_validade"))
    cnh_number = re.sub(r"\D", "", clean(request.form.get("cnh_numero")))
    brand = clean(request.form.get("moto_marca"))
    model = clean(request.form.get("moto_modelo"))
    color = clean(request.form.get("moto_cor"))
    year_raw = clean(request.form.get("moto_ano"))
    plate = clean(request.form.get("placa")).upper().replace("-", "")
    emergency_name = clean(request.form.get("contato_emergencia_nome"))
    emergency_phone = clean(request.form.get("contato_emergencia_telefone"))
    declarations_ok = all(request.form.get(name) == "on" for name in ("cnh_valida", "veiculo_regular", "termo_entregador"))
    terms_accepted = request.form.get("aceite_termos") == "on"
    terms_accepted_at = datetime.now(LOCAL_TZ).isoformat(timespec="seconds")
    email_consent = 1 if request.form.get("consentimento_email") == "on" else 0
    email_consent_at = terms_accepted_at if email_consent else None
    try:
        birth = date.fromisoformat(birth_raw)
        cnh_expiry = date.fromisoformat(cnh_expiry_raw)
        moto_year = int(year_raw)
    except (ValueError, TypeError):
        flash("Confira a data de nascimento, validade da CNH e ano da motocicleta.", "error")
        return redirect(url_for("courier_registration"))
    today = datetime.now(LOCAL_TZ).date()
    age = today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
    if age < 18:
        flash("O cadastro de entregador é restrito a maiores de 18 anos.", "error")
        return redirect(url_for("courier_registration"))
    if cnh_expiry <= today or category not in {"A", "AB"} or len(cnh_number) != 11:
        flash("A CNH precisa ser válida, da categoria A ou AB, e ter número com 11 dígitos.", "error")
        return redirect(url_for("courier_registration"))
    if not all([brand, model, color, emergency_name, emergency_phone]) or not re.fullmatch(r"[A-Z]{3}[0-9][A-Z0-9][0-9]{2}|[A-Z]{3}[0-9]{4}", plate) or not (2000 <= moto_year <= today.year + 1):
        flash("Confira os dados da motocicleta e o contato de emergência.", "error")
        return redirect(url_for("courier_registration"))
    if not terms_accepted:
        flash("Para continuar, é necessário aceitar os Termos de Serviço e a Política de Privacidade.", "error")
        return redirect(url_for("courier_registration"))
    if not declarations_ok:
        flash("Leia e confirme as declarações de habilitação, veículo e responsabilidade.", "error")
        return redirect(url_for("courier_registration"))
    if len(brand) > 60 or len(model) > 80 or len(color) > 40 or len(emergency_name) > 120 or not re.fullmatch(r"[0-9+() .-]{10,20}", emergency_phone):
        flash("Revise os dados da motocicleta e o telefone de emergência.", "error")
        return redirect(url_for("courier_registration"))

    new_user = False
    photo_path = None
    old_photo = None
    try:
        with database() as (_, cursor):
            if uid:
                cursor.execute("SELECT * FROM usuario WHERE ID_USUARIO = ?", (uid,))
                user = cursor.fetchone()
                if not user or user["TIPO_USUARIO"] != "USUARIO":
                    flash("O perfil de entregador exige uma conta pessoal.", "error")
                    return redirect(url_for("dashboard"))
                if get_courier_for_user(cursor, uid):
                    flash("Esta conta já possui um cadastro de entregador.", "info")
                    return redirect(url_for("courier_portal"))
                cpf_digits = re.sub(r"\D", "", str(user["CPF_CNPJ"]))
                if not validate_cpf(cpf_digits):
                    flash("Atualize o CPF da conta antes de solicitar cadastro de entregador.", "error")
                    return redirect(url_for("settings"))
                old_photo = user.get("FOTO_PERFIL")
                # Uma caixa opcional desmarcada não deve revogar uma preferência
                # previamente registrada neste formulário de cadastro secundário.
                cursor.execute(
                    """UPDATE usuario
                       SET ACEITE_TERMOS_EM = ?,
                           VERSAO_TERMOS = ?,
                           CONSENTIMENTO_EMAIL = CASE WHEN ? = 1 THEN 1 ELSE CONSENTIMENTO_EMAIL END,
                           CONSENTIMENTO_EMAIL_EM = CASE WHEN ? = 1 THEN ? ELSE CONSENTIMENTO_EMAIL_EM END
                       WHERE ID_USUARIO = ?""",
                    (terms_accepted_at, TERMS_VERSION, email_consent, email_consent, email_consent_at, uid),
                )
                # Só grava a imagem depois que todas as validações que podem
                # encerrar o fluxo sem cadastro foram concluídas.
                photo_path = save_image(request.files.get("foto_perfil"), PROFILE_DIR)
                if photo_path:
                    cursor.execute("UPDATE usuario SET FOTO_PERFIL = ? WHERE ID_USUARIO = ?", (photo_path, uid))
            else:
                name = clean(request.form.get("nome"))
                document = re.sub(r"\D", "", clean(request.form.get("cpf_cnpj")))
                phone = clean(request.form.get("telefone"))
                email = clean(request.form.get("email")).lower()
                address = clean(request.form.get("endereco"))
                password = request.form.get("senha", "")
                confirmation = request.form.get("confirmar_senha", "")
                if not all([name, document, phone, email, address]) or not validate_cpf(document):
                    flash("Preencha os dados pessoais e informe um CPF válido.", "error")
                    return redirect(url_for("courier_registration"))
                if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not re.fullmatch(r"[0-9+() .-]{10,20}", phone):
                    flash("Confira o e-mail e o telefone com DDD.", "error")
                    return redirect(url_for("courier_registration"))
                if not validate_strong_password(password, confirmation):
                    flash("Use uma senha com pelo menos 12 caracteres, maiúscula, minúscula, número, símbolo e confirmação idêntica.", "error")
                    return redirect(url_for("courier_registration"))
                cursor.execute("SELECT ID_USUARIO FROM usuario WHERE EMAIL = ? OR CPF_CNPJ = ?", (email, document))
                if cursor.fetchone():
                    flash("Já existe uma conta com esse e-mail ou documento.", "error")
                    return redirect(url_for("courier_registration"))
                photo_path = save_image(request.files.get("foto_perfil"), PROFILE_DIR)
                password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8").replace("$2b$", "$2y$", 1)
                cursor.execute("INSERT INTO usuario (NOME, NOME_EXIBICAO, TIPO_USUARIO, CPF_CNPJ, AVALIACAO, ENDERECO, EMAIL, SENHA, TELEFONE, FOTO_PERFIL, ACEITE_TERMOS_EM, VERSAO_TERMOS, CONSENTIMENTO_EMAIL, CONSENTIMENTO_EMAIL_EM) VALUES (?, ?, 'USUARIO', ?, 'Nova', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                               (name, name, document, address, email, password_hash, phone, photo_path, terms_accepted_at, TERMS_VERSION, email_consent, email_consent_at))
                uid = int(cursor.lastrowid)
                new_user = True
            cursor.execute(
                "INSERT INTO entregador (ID_USUARIO, DATA_NASCIMENTO, CNH_CATEGORIA, CNH_DECLARADA_VALIDA, VEICULO, PLACA, STATUS_VERIFICACAO, MOTO_MARCA, MOTO_MODELO, MOTO_COR, MOTO_ANO, CNH_VALIDADE, CNH_FINAL, CONTATO_EMERGENCIA_NOME, CONTATO_EMERGENCIA_TELEFONE, TERMO_ACEITO_EM) VALUES (?, ?, ?, 1, ?, ?, 'PENDENTE', ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
                (uid, birth.isoformat(), category, f"{brand} {model}", plate, brand, model, color, moto_year, cnh_expiry.isoformat(), cnh_number[-4:], emergency_name, emergency_phone),
            )
        if photo_path and old_photo and old_photo != photo_path:
            remove_upload(old_photo)
        if new_user:
            flash("Conta criada. O cadastro de entregador aguarda a conferência documental antes de receber pedidos.", "success")
            return redirect(url_for("login"))
        flash("Cadastro enviado. A central de entregador será liberada após a conferência documental.", "success")
        return redirect(url_for("courier_portal"))
    except ValueError as exc:
        if photo_path:
            remove_upload(photo_path)
        flash(str(exc), "error")
        return redirect(url_for("courier_registration"))
    except sqlite3.IntegrityError:
        if photo_path:
            remove_upload(photo_path)
        flash("Não foi possível criar a conta: documento, e-mail ou placa já cadastrado.", "error")
        return redirect(url_for("courier_registration"))
    except sqlite3.Error:
        if photo_path:
            remove_upload(photo_path)
        logger.exception("Erro no cadastro de entregador")
        flash("Não foi possível concluir o cadastro.", "error")
        return redirect(url_for("courier_registration"))


@app.get("/painel")
def dashboard():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    user_id = int(session["usuario_id"])
    with database() as (_, cursor):
        if get_courier_for_user(cursor, user_id):
            return redirect(url_for("courier_portal"))
    def operation():
        with database() as (_, cursor):
            cursor.execute("SELECT * FROM usuario WHERE ID_USUARIO = ?", (user_id,))
            user = cursor.fetchone()
            if not user:
                session.clear()
                return redirect(url_for("login"))
            cursor.execute("SELECT * FROM item WHERE ID_USUARIO = ? ORDER BY ID_ITEM DESC LIMIT 8", (user_id,))
            items = cursor.fetchall()
            cursor.execute("SELECT COUNT(*) AS total FROM item WHERE ID_USUARIO = ?", (user_id,))
            item_count = cursor.fetchone()["total"]
            cursor.execute("SELECT COUNT(*) AS total FROM correspondencia WHERE (ID_USUARIO = ? OR ID_EMPRESA = ?)", (user_id, user_id))
            match_count = cursor.fetchone()["total"]
            cursor.execute("SELECT COUNT(*) AS total FROM conversa c JOIN correspondencia m ON m.ID_MATCH = c.ID_MATCH WHERE (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?)", (user_id, user_id))
            conversation_count = cursor.fetchone()["total"]
        return render_template("inicio.html", user=user, items=items, item_count=item_count,
                               match_count=match_count, conversation_count=conversation_count,
                               is_company=user["TIPO_USUARIO"] == "EMPRESA")
    return safe_database_operation(operation)


@app.get("/cadastrar-item")
def new_item():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    is_company = session.get("usuario_tipo") == "EMPRESA"
    return render_template("cadastrar_item.html", is_company=is_company, categories=ITEM_CATEGORIES,
                           title="Registrar item encontrado" if is_company else "Registrar item perdido")


@app.post("/salvar-item")
def save_item():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    user_id = int(session["usuario_id"])
    name = clean(request.form.get("nome"))
    category = clean(request.form.get("categoria"))
    brand = clean(request.form.get("marca"))
    color = clean(request.form.get("cor"))
    happened = clean(request.form.get("data_ocorrencia"))
    place = clean(request.form.get("local_ocorrencia"))
    description = clean(request.form.get("descricao"))
    public_details = clean(request.form.get("detalhes_publicos"))
    private_details = clean(request.form.get("detalhes_privados"))
    if not name or category not in ITEM_CATEGORIES or not description or not place or not happened:
        flash("Preencha nome, escolha uma categoria válida, descrição, local e data.", "error")
        return redirect(url_for("new_item"))
    if len(name) > 100 or len(description) > 1200 or len(public_details) > 1000 or len(private_details) > 1000:
        flash("Revise os campos: alguns ultrapassaram o limite permitido.", "error")
        return redirect(url_for("new_item"))
    try:
        date.fromisoformat(happened)
    except ValueError:
        flash("Informe uma data válida.", "error")
        return redirect(url_for("new_item"))
    try:
        photo_path = save_image(request.files.get("foto"), ITEM_DIR)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("new_item"))

    def operation():
        with database() as (_, cursor):
            cursor.execute("SELECT TIPO_USUARIO FROM usuario WHERE ID_USUARIO = ?", (user_id,))
            account = cursor.fetchone()
            if not account:
                session.clear()
                return redirect(url_for("login"))
            item_type = "ACHADO" if account["TIPO_USUARIO"] == "EMPRESA" else "PERDIDO"
            cursor.execute(
                "INSERT INTO item (ID_USUARIO, NOME, TIPO, DESCRICAO, CATEGORIA, MARCA, COR, DATA_OCORRENCIA, "
                "LOCAL_OCORRENCIA, DETALHES_PUBLICOS, DETALHES_PRIVADOS, FOTO, STATUS, DATA_CRIACAO) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ATIVO', CURRENT_TIMESTAMP)",
                (user_id, name, item_type, description, category, brand, color, happened, place,
                 public_details, private_details, photo_path),
            )
            new_id = int(cursor.lastrowid)
            maybe_create_matches(cursor, new_id)
        flash("Registro criado. O ItemFY está verificando possíveis correspondências.", "success")
        return redirect(url_for("dashboard"))
    return safe_database_operation(operation)


@app.get("/correspondencias")
def matches():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    def operation():
        with database() as (_, cursor):
            cursor.execute(
                "SELECT m.*, l.NOME AS NOME_PERDIDO, l.CATEGORIA AS CATEGORIA_PERDIDA, l.LOCAL_OCORRENCIA AS LOCAL_PERDIDO, "
                "f.NOME AS NOME_ACHADO, f.CATEGORIA AS CATEGORIA_ACHADA, f.LOCAL_OCORRENCIA AS LOCAL_ACHADO, "
                "u.NOME_EXIBICAO AS NOME_EMPRESA, p.NOME_EXIBICAO AS NOME_PESSOA "
                "FROM correspondencia m JOIN item l ON l.ID_ITEM = m.ID_ITEM_PERDIDO "
                "JOIN item f ON f.ID_ITEM = m.ID_ITEM_ACHADO JOIN usuario u ON u.ID_USUARIO = m.ID_EMPRESA "
                "JOIN usuario p ON p.ID_USUARIO = m.ID_USUARIO WHERE m.ID_USUARIO = ? OR m.ID_EMPRESA = ? "
                "ORDER BY m.PONTUACAO DESC, m.DATA_CRIACAO DESC", (uid, uid)
            )
            rows = cursor.fetchall()
        for row in rows:
            row["MOTIVOS_LISTA"] = json.loads(row.get("MOTIVOS") or "[]")
            row["CALCULO_LISTA"] = json.loads(row.get("CALCULO") or "[]")
            row["CONTRAPARTE"] = row["NOME_EMPRESA"] if int(row["ID_EMPRESA"]) != uid else row["NOME_PESSOA"]
        return render_template("matches.html", matches=rows)
    return safe_database_operation(operation)


@app.post("/conversa/<int:conversation_id>/confirmar-acordo")
def confirm_agreement(conversation_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        cursor.execute("SELECT c.ID_MATCH, m.* FROM conversa c JOIN correspondencia m ON m.ID_MATCH = c.ID_MATCH WHERE c.ID_CONVERSA = ? AND (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?)", (conversation_id, uid, uid))
        match = cursor.fetchone()
        if not match or not match["CHAT_LIBERADO"]:
            abort(404)
        if match["STATUS"] == "RESOLVIDO":
            abort(409)
        if int(match["ID_USUARIO"]) == uid:
            if match["CONFIRMACAO_USUARIO"]:
                flash("Sua confirmação já está registrada. Falta a outra parte.", "info")
                return redirect(url_for("chat", conversation_id=conversation_id))
            cursor.execute("UPDATE correspondencia SET CONFIRMACAO_USUARIO = 1 WHERE ID_MATCH = ?", (match["ID_MATCH"],))
            other_id = int(match["ID_EMPRESA"])
        else:
            if match["CONFIRMACAO_EMPRESA"]:
                flash("Sua confirmação já está registrada. Falta a outra parte.", "info")
                return redirect(url_for("chat", conversation_id=conversation_id))
            cursor.execute("UPDATE correspondencia SET CONFIRMACAO_EMPRESA = 1 WHERE ID_MATCH = ?", (match["ID_MATCH"],))
            other_id = int(match["ID_USUARIO"])
        cursor.execute("SELECT CONFIRMACAO_USUARIO, CONFIRMACAO_EMPRESA FROM correspondencia WHERE ID_MATCH = ?", (match["ID_MATCH"],))
        flags = cursor.fetchone()
        both = bool(flags["CONFIRMACAO_USUARIO"] and flags["CONFIRMACAO_EMPRESA"])
        if both:
            cursor.execute("UPDATE correspondencia SET STATUS = 'ACORDO_CONFIRMADO', ACORDO_EM = COALESCE(ACORDO_EM, CURRENT_TIMESTAMP) WHERE ID_MATCH = ?", (match["ID_MATCH"],))
            create_notification(cursor, other_id, "system", "Acordo confirmado", "As duas partes confirmaram. Escolham como o item será devolvido.", url_for("devolution_options", match_id=match["ID_MATCH"]))
        else:
            create_notification(cursor, other_id, "system", "Confirmação de devolução", "A outra parte confirmou que está tudo certo. Confirme para escolher retirada ou entrega.", url_for("chat", conversation_id=conversation_id))
    if both:
        flash("As duas partes confirmaram. Escolha retirada ou entrega.", "success")
        return redirect(url_for("devolution_options", match_id=match["ID_MATCH"]))
    flash("Sua confirmação foi registrada. Falta a outra parte confirmar.", "success")
    return redirect(url_for("chat", conversation_id=conversation_id))


_GEOCODE_RATE_LOCK = threading.Lock()
_GEOCODE_LAST_BY_USER: dict[int, float] = {}

def geocode_rate_allow(user_id: int, interval_seconds: float = 2.0) -> bool:
    now = monotonic_time.monotonic()
    with _GEOCODE_RATE_LOCK:
        previous = _GEOCODE_LAST_BY_USER.get(user_id, 0.0)
        if now - previous < interval_seconds:
            return False
        _GEOCODE_LAST_BY_USER[user_id] = now
        if len(_GEOCODE_LAST_BY_USER) > 1000:
            cutoff = now - 3600
            for key, value in list(_GEOCODE_LAST_BY_USER.items()):
                if value < cutoff:
                    _GEOCODE_LAST_BY_USER.pop(key, None)
        return True


@app.get("/api/geocode")
def api_geocode():
    login_redirect = require_login()
    if login_redirect:
        return jsonify({"error": "login"}), 401
    if not geocode_rate_allow(int(session["usuario_id"])):
        return jsonify({"error": "Aguarde antes de fazer outra busca de endereço."}), 429
    query = clean(request.args.get("q"))
    result = geocode_lookup(query + (", Recife, PE, Brasil" if "brasil" not in query.lower() else ""))
    if result is None:
        return jsonify({"error": "Não foi possível consultar o endereço agora. Você pode marcar o ponto diretamente no mapa."}), 503
    return jsonify({"results": result})


@app.get("/api/reverse-geocode")
def api_reverse_geocode():
    login_redirect = require_login()
    if login_redirect:
        return jsonify({"error": "login"}), 401
    if not geocode_rate_allow(int(session["usuario_id"])):
        return jsonify({"error": "Aguarde antes de fazer outra busca de endereço."}), 429
    try:
        lat = float(request.args.get("lat", ""))
        lon = float(request.args.get("lon", ""))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
    except ValueError:
        return jsonify({"error": "Ponto inválido."}), 400
    result = geocode_lookup("", (lat, lon))
    if result is None:
        return jsonify({"display_name": "Ponto marcado no mapa", "lat": lat, "lon": lon})
    return jsonify(result)


@app.get("/correspondencia/<int:match_id>/devolucao")
def devolution_options(match_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        match = match_for_participant(cursor, match_id, uid)
        if uid != int(match["ID_USUARIO"]):
            abort(403)
        if not (match["CONFIRMACAO_USUARIO"] and match["CONFIRMACAO_EMPRESA"]):
            abort(403)
        cursor.execute("SELECT d.*, e.VEICULO AS ENTREGADOR_VEICULO, e.MOTO_MARCA, e.MOTO_MODELO, e.MOTO_COR, e.PLACA AS ENTREGADOR_PLACA, u.NOME_EXIBICAO AS ENTREGADOR_NOME, u.FOTO_PERFIL AS ENTREGADOR_FOTO FROM devolucao d LEFT JOIN entregador e ON e.ID_ENTREGADOR = d.ID_ENTREGADOR LEFT JOIN usuario u ON u.ID_USUARIO = e.ID_USUARIO WHERE d.ID_MATCH = ?", (match_id,))
        devolution = cursor.fetchone()
        cursor.execute("SELECT u.ID_USUARIO, u.NOME_EXIBICAO, u.ENDERECO, i.NOME AS ITEM_NOME, i.LOCAL_OCORRENCIA FROM usuario u JOIN correspondencia m ON m.ID_USUARIO = u.ID_USUARIO JOIN item i ON i.ID_ITEM = m.ID_ITEM_PERDIDO WHERE m.ID_MATCH = ?", (match_id,))
        owner = cursor.fetchone()
        cursor.execute("SELECT u.ID_USUARIO, u.NOME_EXIBICAO, u.ENDERECO FROM usuario u JOIN correspondencia m ON m.ID_EMPRESA = u.ID_USUARIO WHERE m.ID_MATCH = ?", (match_id,))
        company = cursor.fetchone()
        cursor.execute("SELECT COUNT(*) AS N FROM entregador e WHERE e.STATUS_VERIFICACAO = 'APROVADO' AND e.EXPEDIENTE_ATIVO = 1 AND NOT EXISTS (SELECT 1 FROM devolucao d WHERE d.ID_ENTREGADOR = e.ID_ENTREGADOR AND d.STATUS IN ('ACEITA','COLETADO','EM_ROTA'))")
        couriers_online = int(cursor.fetchone()["N"])
    if devolution:
        return redirect(url_for("devolution_detail", devolution_id=devolution["ID_DEVOLUCAO"]))
    return render_template("devolucao_escolha.html", match=match, owner=owner, company=company,
                           item_name=owner["ITEM_NOME"], couriers_online=couriers_online)


@app.get("/correspondencia/<int:match_id>/cotacao-entrega")
def delivery_quote_api(match_id: int):
    login_redirect = require_login()
    if login_redirect:
        return jsonify({"error": "login"}), 401
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        match = match_for_participant(cursor, match_id, uid)
        if uid != int(match["ID_USUARIO"]):
            abort(403)
        if not (match["CONFIRMACAO_USUARIO"] and match["CONFIRMACAO_EMPRESA"]):
            abort(403)
        cursor.execute("SELECT 1 FROM devolucao WHERE ID_MATCH = ?", (match_id,))
        if cursor.fetchone():
            return jsonify({"error": "A devolução já foi iniciada."}), 409
    try:
        lat_pickup = float(request.args.get("lat_coleta", ""))
        lon_pickup = float(request.args.get("lon_coleta", ""))
        lat_dest = float(request.args.get("lat_destino", ""))
        lon_dest = float(request.args.get("lon_destino", ""))
        quote = estimate_delivery_quote(lat_pickup, lon_pickup, lat_dest, lon_dest)
    except (ValueError, TypeError):
        return jsonify({"error": "Informe coordenadas válidas para coleta e destino."}), 400
    return jsonify({"quote": quote})


@app.post("/correspondencia/<int:match_id>/devolucao")
def create_devolution(match_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    mode = clean(request.form.get("modo")).upper()
    if mode not in {"RETIRADA", "ENTREGA"}:
        flash("Escolha retirada ou entrega.", "error")
        return redirect(url_for("devolution_options", match_id=match_id))
    with database() as (_, cursor):
        match = match_for_participant(cursor, match_id, uid)
        if uid != int(match["ID_USUARIO"]):
            abort(403)
        if not (match["CONFIRMACAO_USUARIO"] and match["CONFIRMACAO_EMPRESA"]):
            abort(403)
        cursor.execute("SELECT ID_DEVOLUCAO FROM devolucao WHERE ID_MATCH = ?", (match_id,))
        if cursor.fetchone():
            flash("A devolução desse item já foi iniciada.", "info")
            return redirect(url_for("devolution_options", match_id=match_id))
    if mode == "RETIRADA":
        day = clean(request.form.get("data_retirada"))
        clock = clean(request.form.get("hora_retirada"))
        location = clean(request.form.get("local_coleta"))
        pickup_reference = clean(request.form.get("referencia_coleta"))
        try:
            scheduled = datetime.combine(date.fromisoformat(day), time.fromisoformat(clock)).replace(tzinfo=LOCAL_TZ)
            lat_pickup = float(request.form.get("lat_retirada", ""))
            lon_pickup = float(request.form.get("lon_retirada", ""))
            if not math.isfinite(lat_pickup) or not math.isfinite(lon_pickup) or not (-90 <= lat_pickup <= 90) or not (-180 <= lon_pickup <= 180):
                raise ValueError
        except (ValueError, TypeError):
            flash("Confirme o endereço da retirada no mapa e informe dia e horário.", "error")
            return redirect(url_for("devolution_options", match_id=match_id))
        if scheduled <= datetime.now(LOCAL_TZ) or scheduled > datetime.now(LOCAL_TZ) + timedelta(days=30) or not location or len(location) > 240 or len(pickup_reference) > 180:
            flash("Escolha um horário futuro, em até 30 dias, e informe o local da retirada.", "error")
            return redirect(url_for("devolution_options", match_id=match_id))
        pickup_pin = f"{secrets.randbelow(10000):04d}"
        digest, encrypted = protect_pin(pickup_pin)
        status = "AGENDADA"
        try:
            with database() as (_, cursor):
                cursor.execute("INSERT INTO devolucao (ID_MATCH, ID_SOLICITANTE, MODO, STATUS, DATA_RETIRADA, HORA_RETIRADA, LOCAL_COLETA, REFERENCIA_COLETA, LAT_COLETA, LON_COLETA, CODIGO_RETIRADA_HASH, CODIGO_RETIRADA_CIFRADO) VALUES (?, ?, 'RETIRADA', 'AGENDADA', ?, ?, ?, ?, ?, ?, ?, ?)",
                               (match_id, uid, day, clock, location, pickup_reference, lat_pickup, lon_pickup, digest, encrypted))
                devolution_id = int(cursor.lastrowid)
                create_devolution_event(cursor, devolution_id, uid, "AGENDAMENTO_SOLICITADO", f"Retirada solicitada para {day} às {clock}.")
                create_notification(cursor, int(match["ID_EMPRESA"]), "system", "Retirada agendada", f"A pessoa escolheu retirada em {day}, às {clock}. Aguarde no endereço combinado.", url_for("devolution_detail", devolution_id=devolution_id))
                create_notification(cursor, int(match["ID_USUARIO"]), "system", "Código de retirada", "Seu código de confirmação está disponível na devolução.", url_for("devolution_detail", devolution_id=devolution_id))
        except sqlite3.IntegrityError:
            flash("A devolução acabou de ser iniciada em outra sessão. Atualize a página.", "info")
            return redirect(url_for("devolution_options", match_id=match_id))
        flash("Retirada agendada. A empresa foi avisada.", "success")
        return redirect(url_for("devolution_detail", devolution_id=devolution_id))

    if request.form.get("confirmar_estimativa") != "1":
        flash("Calcule e confirme a estimativa antes de procurar um entregador.", "error")
        return redirect(url_for("devolution_options", match_id=match_id))
    pickup_address = clean(request.form.get("local_coleta"))
    destination_address = clean(request.form.get("local_destino"))
    pickup_reference = clean(request.form.get("referencia_coleta"))
    destination_reference = clean(request.form.get("referencia_destino"))
    try:
        lat_pickup = float(request.form.get("lat_coleta", ""))
        lon_pickup = float(request.form.get("lon_coleta", ""))
        lat_dest = float(request.form.get("lat_destino", ""))
        lon_dest = float(request.form.get("lon_destino", ""))
        quote = estimate_delivery_quote(lat_pickup, lon_pickup, lat_dest, lon_dest)
    except (ValueError, TypeError):
        flash("Informe as coordenadas de coleta e destino para calcular a estimativa.", "error")
        return redirect(url_for("devolution_options", match_id=match_id))
    if (not pickup_address or not destination_address or len(pickup_address) > 240 or len(destination_address) > 240
            or len(pickup_reference) > 180 or len(destination_reference) > 180):
        flash("Informe os endereços completos de coleta e destino.", "error")
        return redirect(url_for("devolution_options", match_id=match_id))
    payment_method = clean(request.form.get("pagamento_metodo")).upper()
    if payment_method not in {"PIX", "DINHEIRO"}:
        flash("Escolha uma forma de pagamento.", "error")
        return redirect(url_for("devolution_options", match_id=match_id))
    try:
        accepted_total = float(request.form.get("valor_estimado", ""))
    except (TypeError, ValueError):
        accepted_total = -1
    if accepted_total < 0 or abs(accepted_total - float(quote["valor_total"])) > 0.50:
        flash("A estimativa mudou desde a prévia. Confira e confirme o novo valor antes de continuar.", "error")
        return redirect(url_for("devolution_options", match_id=match_id))
    pickup_pin = f"{secrets.randbelow(10000):04d}"
    delivery_pin = f"{secrets.randbelow(10000):04d}"
    collect_hash, collect_enc = protect_pin(pickup_pin)
    deliver_hash, deliver_enc = protect_pin(delivery_pin)
    try:
        with database() as (_, cursor):
            cursor.execute("INSERT INTO devolucao (ID_MATCH, ID_SOLICITANTE, MODO, STATUS, LOCAL_COLETA, REFERENCIA_COLETA, LAT_COLETA, LON_COLETA, LOCAL_DESTINO, REFERENCIA_DESTINO, LAT_DESTINO, LON_DESTINO, DISTANCIA_KM, VALOR_TOTAL, VALOR_ENTREGADOR, TAXA_OPERACAO, DETALHE_PRECO, PAGAMENTO_METODO, PAGAMENTO_STATUS, CODIGO_COLETA_HASH, CODIGO_COLETA_CIFRADO, CODIGO_ENTREGA_HASH, CODIGO_ENTREGA_CIFRADO) VALUES (?, ?, 'ENTREGA', 'PROCURANDO', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'A_COMBINAR', ?, ?, ?, ?)",
                           (match_id, uid, pickup_address, pickup_reference, lat_pickup, lon_pickup, destination_address, destination_reference, lat_dest, lon_dest,
                            quote["distancia_km"], quote["valor_total"], quote["valor_entregador"], quote["taxa_operacao"],
                            json.dumps(quote, ensure_ascii=False), payment_method, collect_hash, collect_enc, deliver_hash, deliver_enc))
            devolution_id = int(cursor.lastrowid)
            create_devolution_event(cursor, devolution_id, uid, "PROCURANDO_ENTREGADOR", "Pedido de entrega criado e disponível para entregadores aprovados em expediente.")
            for recipient in {int(match["ID_USUARIO"]), int(match["ID_EMPRESA"])}:
                create_notification(cursor, recipient, "system", "Entrega solicitada", f"A procura por entregador foi iniciada. Estimativa: R$ {quote['valor_total']:.2f}.", url_for("devolution_detail", devolution_id=devolution_id))
            cursor.execute("SELECT ID_USUARIO FROM entregador WHERE STATUS_VERIFICACAO = 'APROVADO' AND EXPEDIENTE_ATIVO = 1")
            for row in cursor.fetchall():
                create_notification(cursor, int(row["ID_USUARIO"]), "system", "Nova entrega disponível", "Um pedido de coleta e entrega está aguardando aceite.", url_for("courier_jobs"))
    except sqlite3.IntegrityError:
        flash("A devolução acabou de ser iniciada em outra sessão. Atualize a página.", "info")
        return redirect(url_for("devolution_options", match_id=match_id))
    flash(f"Procura iniciada. Estimativa total: R$ {quote['valor_total']:.2f}.", "success")
    return redirect(url_for("devolution_detail", devolution_id=devolution_id))


@app.get("/devolucao/<int:devolution_id>/status")
def devolution_status_api(devolution_id: int):
    if not logged_in():
        return jsonify({"error": "login"}), 401
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        cursor.execute(
            "SELECT d.ID_DEVOLUCAO, d.MODO, d.STATUS, d.ID_ENTREGADOR, d.ATUALIZADO_EM, "
            "COALESCE(NULLIF(d.ENTREGADOR_MOTO_MARCA,''), e.MOTO_MARCA) AS MOTO_MARCA, "
            "COALESCE(NULLIF(d.ENTREGADOR_MOTO_MODELO,''), e.MOTO_MODELO) AS MOTO_MODELO, "
            "COALESCE(NULLIF(d.ENTREGADOR_MOTO_COR,''), e.MOTO_COR) AS MOTO_COR, "
            "COALESCE(NULLIF(d.ENTREGADOR_PLACA,''), e.PLACA) AS PLACA, "
            "COALESCE(NULLIF(d.ENTREGADOR_NOME,''), u.NOME_EXIBICAO) AS NOME_ENTREGADOR, "
            "COALESCE(NULLIF(d.ENTREGADOR_FOTO,''), u.FOTO_PERFIL) AS FOTO_ENTREGADOR, "
            "COALESCE(NULLIF(d.ENTREGADOR_TELEFONE,''), u.TELEFONE) AS TELEFONE_ENTREGADOR "
            "FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH "
            "LEFT JOIN entregador e ON e.ID_ENTREGADOR = d.ID_ENTREGADOR "
            "LEFT JOIN usuario u ON u.ID_USUARIO = e.ID_USUARIO "
            "WHERE d.ID_DEVOLUCAO = ? AND (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?)",
            (devolution_id, uid, uid),
        )
        row = cursor.fetchone()
    if not row:
        abort(404)
    photo = row.get("FOTO_ENTREGADOR")
    return jsonify({
        "status": row["STATUS"],
        "mode": row["MODO"],
        "has_driver": bool(row["ID_ENTREGADOR"]),
        "updated_at": row["ATUALIZADO_EM"],
        "driver": ({
            "name": row["NOME_ENTREGADOR"] or "Entregador",
            "photo": url_for("static", filename=photo) if photo else "",
            "phone": row["TELEFONE_ENTREGADOR"] or "",
            "brand": row["MOTO_MARCA"] or "",
            "model": row["MOTO_MODELO"] or "",
            "color": row["MOTO_COR"] or "",
            "plate": row["PLACA"] or "",
        } if row["ID_ENTREGADOR"] else None),
    })


@app.get("/devolucao/<int:devolution_id>")
def devolution_detail(devolution_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        cursor.execute("SELECT d.*, m.ID_USUARIO, m.ID_EMPRESA, m.PONTUACAO, l.NOME AS ITEM_NOME, eu.NOME_EXIBICAO AS NOME_USUARIO, eb.NOME_EXIBICAO AS NOME_EMPRESA, COALESCE(NULLIF(d.ENTREGADOR_NOME,''), ec.NOME_EXIBICAO) AS NOME_ENTREGADOR, COALESCE(NULLIF(d.ENTREGADOR_TELEFONE,''), ec.TELEFONE) AS TELEFONE_ENTREGADOR, COALESCE(NULLIF(d.ENTREGADOR_FOTO,''), ec.FOTO_PERFIL) AS FOTO_ENTREGADOR, COALESCE(NULLIF(d.ENTREGADOR_MOTO_MARCA,''), er.MOTO_MARCA) AS ENTREGADOR_MARCA, COALESCE(NULLIF(d.ENTREGADOR_MOTO_MODELO,''), er.MOTO_MODELO) AS ENTREGADOR_MODELO, COALESCE(NULLIF(d.ENTREGADOR_MOTO_COR,''), er.MOTO_COR) AS ENTREGADOR_COR, COALESCE(NULLIF(d.ENTREGADOR_PLACA,''), er.PLACA) AS ENTREGADOR_PLACA, er.VEICULO AS ENTREGADOR_VEICULO FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH JOIN item l ON l.ID_ITEM = m.ID_ITEM_PERDIDO JOIN usuario eu ON eu.ID_USUARIO = m.ID_USUARIO JOIN usuario eb ON eb.ID_USUARIO = m.ID_EMPRESA LEFT JOIN entregador er ON er.ID_ENTREGADOR = d.ID_ENTREGADOR LEFT JOIN usuario ec ON ec.ID_USUARIO = er.ID_USUARIO WHERE d.ID_DEVOLUCAO = ? AND (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?)", (devolution_id, uid, uid))
        devol = cursor.fetchone()
        if not devol:
            abort(404)
        cursor.execute("SELECT * FROM devolucao_evento WHERE ID_DEVOLUCAO = ? ORDER BY ID_EVENTO", (devolution_id,))
        events = cursor.fetchall()
        pickup_pin = reveal_pin(devol["CODIGO_RETIRADA_CIFRADO"]) if uid == int(devol["ID_USUARIO"]) else None
        collect_pin = reveal_pin(devol["CODIGO_COLETA_CIFRADO"]) if uid == int(devol["ID_EMPRESA"]) else None
        delivery_pin = reveal_pin(devol["CODIGO_ENTREGA_CIFRADO"]) if uid == int(devol["ID_USUARIO"]) else None
    quote = json.loads(devol["DETALHE_PRECO"] or "{}") if devol["DETALHE_PRECO"] else {}
    payment_label = {"PIX": "PIX combinado diretamente", "DINHEIRO": "Dinheiro"}.get(devol.get("PAGAMENTO_METODO"), "A combinar")
    return render_template("devolucao_detalhe.html", devol=devol, events=events, quote=quote, payment_label=payment_label,
                           pickup_pin=pickup_pin, collect_pin=collect_pin, delivery_pin=delivery_pin,
                           is_owner=uid == int(devol["ID_USUARIO"]), is_company=uid == int(devol["ID_EMPRESA"]))


@app.post("/devolucao/<int:devolution_id>/concluir-retirada")
def finish_pickup(devolution_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    pin = clean(request.form.get("codigo"))
    with database() as (_, cursor):
        cursor.execute("SELECT d.*, m.ID_USUARIO, m.ID_EMPRESA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH WHERE d.ID_DEVOLUCAO = ? AND m.ID_EMPRESA = ?", (devolution_id, uid))
        row = cursor.fetchone()
        if not row or row["MODO"] != "RETIRADA" or row["STATUS"] != "AGENDADA":
            abort(404)
        pin_valid, pin_locked = verify_pin_with_throttle(cursor, row, pin, "RETIRADA")
        if not pin_valid:
            flash("Código temporariamente bloqueado. Aguarde 15 minutos." if pin_locked else "Código de retirada inválido.", "error")
            return redirect(url_for("devolution_detail", devolution_id=devolution_id))
        cursor.execute("UPDATE devolucao SET STATUS = 'CONCLUIDA', ATUALIZADO_EM = CURRENT_TIMESTAMP WHERE ID_DEVOLUCAO = ?", (devolution_id,))
        cursor.execute("UPDATE correspondencia SET STATUS = 'RESOLVIDO' WHERE ID_MATCH = ?", (row["ID_MATCH"],))
        cursor.execute("UPDATE item SET STATUS = 'RESOLVIDO' WHERE ID_ITEM IN (SELECT ID_ITEM_PERDIDO FROM correspondencia WHERE ID_MATCH = ? UNION SELECT ID_ITEM_ACHADO FROM correspondencia WHERE ID_MATCH = ?)", (row["ID_MATCH"], row["ID_MATCH"]))
        create_devolution_event(cursor, devolution_id, uid, "RETIRADA_CONCLUIDA", "Retirada validada pelo código de 4 dígitos.")
        create_notification(cursor, int(row["ID_USUARIO"]), "system", "Item devolvido", "A retirada foi concluída e o registro foi encerrado.", url_for("devolution_detail", devolution_id=devolution_id))
    flash("Retirada confirmada. O atendimento foi encerrado.", "success")
    return redirect(url_for("devolution_detail", devolution_id=devolution_id))


@app.get("/notificacoes")
def notifications():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    def operation():
        with database() as (_, cursor):
            cursor.execute("SELECT * FROM notificacao WHERE ID_USUARIO = ? ORDER BY DATA_CRIACAO DESC LIMIT 100", (uid,))
            rows = cursor.fetchall()
        return render_template("notificacoes.html", notifications=rows)
    return safe_database_operation(operation)


@app.post("/notificacoes/ler-todas")
def mark_all_notifications():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    with database() as (_, cursor):
        cursor.execute("UPDATE notificacao SET LIDA = 1 WHERE ID_USUARIO = ?", (int(session["usuario_id"]),))
    flash("Notificações marcadas como lidas.", "success")
    return redirect(url_for("notifications"))


@app.post("/notificacoes/<int:notification_id>/ler")
def mark_notification(notification_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    with database() as (_, cursor):
        cursor.execute("UPDATE notificacao SET LIDA = 1 WHERE ID_NOTIFICACAO = ? AND ID_USUARIO = ?", (notification_id, int(session["usuario_id"])))
        cursor.execute("SELECT LINK FROM notificacao WHERE ID_NOTIFICACAO = ? AND ID_USUARIO = ?", (notification_id, int(session["usuario_id"])))
        row = cursor.fetchone()
    return redirect(row["LINK"] if row and str(row["LINK"]).startswith("/") else url_for("notifications"))


@app.get("/conversas")
def conversations():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    def operation():
        with database() as (_, cursor):
            cursor.execute(
                "SELECT c.ID_CONVERSA, c.ULTIMA_MENSAGEM_EM, m.PONTUACAO, m.ID_USUARIO, m.ID_EMPRESA, "
                "l.NOME AS NOME_PERDIDO, f.NOME AS NOME_ACHADO, "
                "CASE WHEN m.ID_USUARIO = ? THEN ue.NOME_EXIBICAO ELSE up.NOME_EXIBICAO END AS CONTRAPARTE, "
                "(SELECT TEXTO FROM mensagem x WHERE x.ID_CONVERSA = c.ID_CONVERSA ORDER BY x.ID_MENSAGEM DESC LIMIT 1) AS ULTIMA_MENSAGEM "
                "FROM conversa c JOIN correspondencia m ON m.ID_MATCH = c.ID_MATCH "
                "JOIN item l ON l.ID_ITEM = m.ID_ITEM_PERDIDO JOIN item f ON f.ID_ITEM = m.ID_ITEM_ACHADO "
                "JOIN usuario ue ON ue.ID_USUARIO = m.ID_EMPRESA JOIN usuario up ON up.ID_USUARIO = m.ID_USUARIO "
                "WHERE m.ID_USUARIO = ? OR m.ID_EMPRESA = ? ORDER BY COALESCE(c.ULTIMA_MENSAGEM_EM, c.DATA_CRIACAO) DESC",
                (uid, uid, uid),
            )
            rows = cursor.fetchall()
        return render_template("conversas.html", conversations=rows)
    return safe_database_operation(operation)


def get_authorized_conversation(conversation_id: int, uid: int):
    with database() as (_, cursor):
        cursor.execute(
            "SELECT c.*, m.ID_USUARIO, m.ID_EMPRESA, m.PONTUACAO, m.CHAT_LIBERADO, m.CONFIRMACAO_USUARIO, m.CONFIRMACAO_EMPRESA, m.STATUS AS STATUS_MATCH, "
            "l.NOME AS NOME_PERDIDO, f.NOME AS NOME_ACHADO, "
            "CASE WHEN m.ID_USUARIO = ? THEN ue.NOME_EXIBICAO ELSE up.NOME_EXIBICAO END AS CONTRAPARTE, "
            "CASE WHEN m.ID_USUARIO = ? THEN ue.TELEFONE ELSE up.TELEFONE END AS TELEFONE_CONTRAPARTE, "
            "CASE WHEN m.ID_USUARIO = ? THEN ue.COMPARTILHAR_CONTATO ELSE up.COMPARTILHAR_CONTATO END AS CONTATO_LIBERADO "
            "FROM conversa c JOIN correspondencia m ON m.ID_MATCH = c.ID_MATCH "
            "JOIN item l ON l.ID_ITEM = m.ID_ITEM_PERDIDO JOIN item f ON f.ID_ITEM = m.ID_ITEM_ACHADO "
            "JOIN usuario ue ON ue.ID_USUARIO = m.ID_EMPRESA JOIN usuario up ON up.ID_USUARIO = m.ID_USUARIO "
            "WHERE c.ID_CONVERSA = ? AND (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?)",
            (uid, uid, uid, conversation_id, uid, uid),
        )
        conversation = cursor.fetchone()
        if not conversation or not conversation["CHAT_LIBERADO"]:
            abort(404)
        cursor.execute(
            "SELECT x.*, u.NOME_EXIBICAO, u.FOTO_PERFIL, u.ID_USUARIO AS USER_ID "
            "FROM mensagem x JOIN usuario u ON u.ID_USUARIO = x.ID_REMETENTE "
            "WHERE x.ID_CONVERSA = ? ORDER BY x.ID_MENSAGEM ASC LIMIT 500",
            (conversation_id,),
        )
        messages = cursor.fetchall()
        cursor.execute("UPDATE mensagem SET LIDA = 1 WHERE ID_CONVERSA = ? AND ID_REMETENTE <> ?", (conversation_id, uid))
    return conversation, messages


@app.get("/conversa/<int:conversation_id>")
def chat(conversation_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    try:
        conversation, messages = get_authorized_conversation(conversation_id, int(session["usuario_id"]))
        return render_template("chat.html", conversation=conversation, messages=messages)
    except (DatabaseUnavailable, sqlite3.Error):
        logger.exception("Falha ao abrir conversa")
        return render_template("database_error.html"), 503


@app.post("/conversa/<int:conversation_id>/enviar")
def send_message(conversation_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    message = clean(request.form.get("texto"))
    attachment = request.files.get("anexo")
    relative_path = attachment_name = attachment_mime = None
    attachment_size = None
    if attachment and attachment.filename:
        original = secure_filename(attachment.filename)[:120] or "anexo"
        extension = Path(original).suffix.lower()
        allowed = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp", ".pdf": "application/pdf"}
        if extension not in allowed:
            flash("Anexe somente JPG, PNG, WebP ou PDF.", "error")
            return redirect(url_for("chat", conversation_id=conversation_id))
        data = attachment.stream.read(MAX_CHAT_ATTACHMENT_BYTES + 1)
        attachment.stream.seek(0)
        if len(data) > MAX_CHAT_ATTACHMENT_BYTES:
            flash("O anexo ultrapassa 8 MB.", "error")
            return redirect(url_for("chat", conversation_id=conversation_id))
        mime = allowed[extension]
        valid_signature = ((mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff")) or
                           (mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n")) or
                           (mime == "image/webp" and len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP") or
                           (mime == "application/pdf" and data.startswith(b"%PDF-")))
        if not valid_signature:
            flash("O arquivo não corresponde ao formato informado.", "error")
            return redirect(url_for("chat", conversation_id=conversation_id))
        stored = f"{uuid.uuid4().hex}{extension}"
        CHAT_DIR.mkdir(parents=True, exist_ok=True)
        target = CHAT_DIR / stored
        target.write_bytes(data)
        relative_path = f"private_chat/{stored}"
        attachment_name, attachment_mime, attachment_size = original, mime, len(data)
    if (not message and not relative_path) or len(message) > 2000:
        if relative_path:
            remove_upload(relative_path)
        flash("Escreva uma mensagem ou escolha um anexo. O texto pode ter até 2.000 caracteres.", "error")
        return redirect(url_for("chat", conversation_id=conversation_id))
    try:
        with database() as (_, cursor):
            cursor.execute(
                "SELECT c.ID_CONVERSA, m.ID_USUARIO, m.ID_EMPRESA, m.CHAT_LIBERADO, m.STATUS AS MATCH_STATUS, "
                "CASE WHEN m.ID_USUARIO = ? THEN m.ID_EMPRESA ELSE m.ID_USUARIO END AS DESTINATARIO, "
                "l.NOME AS ITEM_NOME FROM conversa c JOIN correspondencia m ON m.ID_MATCH = c.ID_MATCH "
                "JOIN item l ON l.ID_ITEM = m.ID_ITEM_PERDIDO WHERE c.ID_CONVERSA = ? "
                "AND (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?)", (uid, conversation_id, uid, uid)
            )
            thread = cursor.fetchone()
            if not thread or not thread["CHAT_LIBERADO"]:
                abort(404)
            if thread["MATCH_STATUS"] == "RESOLVIDO":
                abort(409)
            cursor.execute("INSERT INTO mensagem (ID_CONVERSA, ID_REMETENTE, TEXTO, ANEXO_CAMINHO, ANEXO_NOME, ANEXO_MIME, ANEXO_TAMANHO) VALUES (?, ?, ?, ?, ?, ?, ?)",
                           (conversation_id, uid, message, relative_path, attachment_name, attachment_mime, attachment_size))
            cursor.execute("UPDATE conversa SET ULTIMA_MENSAGEM_EM = CURRENT_TIMESTAMP WHERE ID_CONVERSA = ?", (conversation_id,))
            cursor.execute("SELECT NOME_EXIBICAO FROM usuario WHERE ID_USUARIO = ?", (uid,))
            sender = cursor.fetchone()
            note = f"{sender['NOME_EXIBICAO']} enviou uma mensagem sobre {thread['ITEM_NOME']}."
            if attachment_name:
                note = f"{sender['NOME_EXIBICAO']} enviou um anexo sobre {thread['ITEM_NOME']}."
            create_notification(cursor, int(thread["DESTINATARIO"]), "message", "Nova mensagem no ItemFY", note,
                                url_for("chat", conversation_id=conversation_id))
    except Exception:
        if relative_path:
            remove_upload(relative_path)
        raise
    return redirect(url_for("chat", conversation_id=conversation_id))


@app.get("/conversa/<int:conversation_id>/anexo/<int:message_id>")
def message_attachment(conversation_id: int, message_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        cursor.execute("SELECT x.ANEXO_CAMINHO, x.ANEXO_NOME, x.ANEXO_MIME FROM mensagem x JOIN conversa c ON c.ID_CONVERSA = x.ID_CONVERSA JOIN correspondencia m ON m.ID_MATCH = c.ID_MATCH WHERE x.ID_MENSAGEM = ? AND x.ID_CONVERSA = ? AND (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?)",
                       (message_id, conversation_id, uid, uid))
        row = cursor.fetchone()
    if not row or not row["ANEXO_CAMINHO"]:
        abort(404)
    stored_path = str(row["ANEXO_CAMINHO"] or "")
    if not stored_path.startswith("private_chat/") or len(stored_path.split("/")) != 2:
        abort(404)
    path = (CHAT_DIR / stored_path.split("/", 1)[1]).resolve()
    if CHAT_DIR.resolve() not in path.parents or not path.is_file():
        abort(404)
    return send_file(path, mimetype=row["ANEXO_MIME"], as_attachment=True, download_name=row["ANEXO_NOME"], max_age=0)


@app.get("/configuracoes")
def settings():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])

    def operation():
        with database() as (_, cursor):
            cursor.execute("SELECT * FROM usuario WHERE ID_USUARIO = ?", (uid,))
            user = cursor.fetchone()
        return render_template("configuracoes.html", user=user)

    return safe_database_operation(operation)


@app.post("/configuracoes/salvar")
def save_all_settings():
    """Save profile, appearance, notification and privacy preferences together."""
    login_redirect = require_login()
    if login_redirect:
        return login_redirect

    uid = int(session["usuario_id"])
    display_name = clean(request.form.get("nome_exibicao"))
    if not display_name or len(display_name) > 60:
        flash("O nome de exibição precisa ter entre 1 e 60 caracteres.", "error")
        return redirect(url_for("settings"))

    theme = "dark" if request.form.get("tema") == "dark" else "light"
    values = (
        display_name,
        theme,
        1 if request.form.get("notif_match") == "on" else 0,
        1 if request.form.get("notif_mensagem") == "on" else 0,
        1 if request.form.get("notif_sistema") == "on" else 0,
        1 if request.form.get("compartilhar_contato") == "on" else 0,
    )

    try:
        photo_path = save_image(request.files.get("foto_perfil"), PROFILE_DIR)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("settings"))

    old_photo = None
    try:
        with database() as (_, cursor):
            cursor.execute("SELECT FOTO_PERFIL FROM usuario WHERE ID_USUARIO = ?", (uid,))
            row = cursor.fetchone()
            old_photo = row.get("FOTO_PERFIL") if row else None
            if photo_path:
                cursor.execute(
                    "UPDATE usuario SET NOME_EXIBICAO = ?, TEMA = ?, NOTIF_MATCH = ?, NOTIF_MENSAGEM = ?, "
                    "NOTIF_SISTEMA = ?, COMPARTILHAR_CONTATO = ?, FOTO_PERFIL = ? WHERE ID_USUARIO = ?",
                    (*values, photo_path, uid),
                )
            else:
                cursor.execute(
                    "UPDATE usuario SET NOME_EXIBICAO = ?, TEMA = ?, NOTIF_MATCH = ?, NOTIF_MENSAGEM = ?, "
                    "NOTIF_SISTEMA = ?, COMPARTILHAR_CONTATO = ? WHERE ID_USUARIO = ?",
                    (*values, uid),
                )
    except (DatabaseUnavailable, sqlite3.Error):
        if photo_path:
            remove_upload(photo_path)
        raise

    if photo_path and old_photo and old_photo != photo_path:
        remove_upload(old_photo)
    flash("Alterações salvas.", "success")
    return redirect(url_for("settings"))


@app.get("/configuracoes/seguranca")
def security_settings():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    return render_template("seguranca.html")


@app.post("/configuracoes/senha")
def change_password():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect

    current = request.form.get("senha_atual", "")
    new = request.form.get("senha_nova", "")
    confirm = request.form.get("senha_confirmar", "")
    password_ok = validate_strong_password(new, confirm) and new != current
    if not password_ok:
        flash("A nova senha não atende aos requisitos ou a confirmação não coincide.", "error")
        return redirect(url_for("security_settings"))

    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        cursor.execute("SELECT SENHA FROM usuario WHERE ID_USUARIO = ?", (uid,))
        row = cursor.fetchone()
        stored = str(row["SENHA"] or "") if row else ""
        valid = False
        if stored.startswith(("$2a$", "$2b$", "$2y$")):
            try:
                valid = bcrypt.checkpw(current.encode("utf-8"), stored.replace("$2y$", "$2b$", 1).encode("utf-8"))
            except (ValueError, TypeError):
                valid = False
        else:
            valid = bool(stored and secrets.compare_digest(stored, current))
        if not valid:
            flash("A senha atual não confere.", "error")
            return redirect(url_for("security_settings"))
        new_hash = bcrypt.hashpw(new.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8").replace("$2b$", "$2y$", 1)
        cursor.execute("UPDATE usuario SET SENHA = ?, SESSAO_VERSAO = SESSAO_VERSAO + 1 WHERE ID_USUARIO = ?", (new_hash, uid))

    session.clear()
    flash("Senha alterada. Entre novamente com a nova senha.", "success")
    return redirect(url_for("login"))


@app.get("/media/item/<path:filename>")
def item_photo(filename: str):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    if Path(filename).name != filename or filename in {".", ".."}:
        abort(404)
    relative = f"private_items/{filename}"
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        cursor.execute(
            "SELECT 1 FROM item i WHERE i.FOTO = ? AND (i.ID_USUARIO = ? OR EXISTS ("
            "SELECT 1 FROM correspondencia m WHERE (m.ID_ITEM_PERDIDO = i.ID_ITEM OR m.ID_ITEM_ACHADO = i.ID_ITEM) "
            "AND (m.ID_USUARIO = ? OR m.ID_EMPRESA = ?))) LIMIT 1",
            (relative, uid, uid, uid),
        )
        authorized = cursor.fetchone()
    path = (ITEM_DIR / filename).resolve()
    if not authorized or ITEM_DIR.resolve() not in path.parents or not path.is_file():
        abort(404)
    return send_file(path, mimetype={".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(path.suffix.lower(), "application/octet-stream"), max_age=0)


@app.get("/item/<int:item_id>")
def item_detail(item_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        cursor.execute("SELECT * FROM item WHERE ID_ITEM = ? AND ID_USUARIO = ?", (item_id, uid))
        item = cursor.fetchone()
    if not item:
        abort(404)
    return render_template("item_detalhe.html", item=item)


@app.post("/item/<int:item_id>/status")
def update_item_status(item_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    status = clean(request.form.get("status"))
    if status not in {"ATIVO", "RESOLVIDO", "ARQUIVADO"}:
        abort(400)
    with database() as (_, cursor):
        cursor.execute("UPDATE item SET STATUS = ? WHERE ID_ITEM = ? AND ID_USUARIO = ?", (status, item_id, int(session["usuario_id"])))
        if cursor.rowcount == 0:
            abort(404)
    flash("Status do registro atualizado.", "success")
    return redirect(url_for("item_detail", item_id=item_id))


@app.post("/sair")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/entregador")
def courier_portal():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        profile = get_courier_for_user(cursor, uid)
        if not profile:
            return redirect(url_for("courier_registration"))
        cursor.execute("SELECT d.ID_DEVOLUCAO, d.DISTANCIA_KM, d.VALOR_ENTREGADOR, d.DATA_CRIACAO, i.NOME AS ITEM_NOME, i.CATEGORIA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH JOIN item i ON i.ID_ITEM = m.ID_ITEM_PERDIDO WHERE d.MODO = 'ENTREGA' AND d.STATUS = 'PROCURANDO' AND d.ID_ENTREGADOR IS NULL ORDER BY d.DATA_CRIACAO ASC LIMIT 40")
        offers = cursor.fetchall() if profile["STATUS_VERIFICACAO"] == "APROVADO" else []
        cursor.execute("SELECT d.*, i.NOME AS ITEM_NOME FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH JOIN item i ON i.ID_ITEM = m.ID_ITEM_PERDIDO WHERE d.ID_ENTREGADOR = ? AND d.MODO = 'ENTREGA' AND d.STATUS IN ('ACEITA','COLETADO','EM_ROTA') ORDER BY d.DATA_CRIACAO DESC LIMIT 5", (profile["ID_ENTREGADOR"],))
        current = cursor.fetchall()
    return render_template("entregador_painel.html", profile=profile, offers=offers, current=current)


@app.post("/entregador/expediente")
def courier_shift():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    lat = lon = None
    try:
        if clean(request.form.get("latitude")) and clean(request.form.get("longitude")):
            lat, lon = float(request.form["latitude"]), float(request.form["longitude"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
    except ValueError:
        flash("A localização informada é inválida.", "error")
        return redirect(url_for("courier_portal"))
    with database() as (_, cursor):
        profile = get_courier_for_user(cursor, uid)
        if not profile or profile["STATUS_VERIFICACAO"] != "APROVADO":
            flash("Seu cadastro precisa ser verificado antes de iniciar o expediente.", "error")
            return redirect(url_for("courier_portal"))
        start = not bool(profile["EXPEDIENTE_ATIVO"])
        cursor.execute("UPDATE entregador SET EXPEDIENTE_ATIVO = ?, LATITUDE = ?, LONGITUDE = ?, ULTIMO_SINAL = CURRENT_TIMESTAMP WHERE ID_ENTREGADOR = ?",
                       (1 if start else 0, lat if start else None, lon if start else None, profile["ID_ENTREGADOR"]))
        if start:
            create_notification(cursor, uid, "system", "Expediente iniciado", "Você está disponível para receber ofertas de entrega.", url_for("courier_jobs"))
    flash("Expediente iniciado. As novas ofertas aparecerão na central." if start else "Expediente encerrado.", "success")
    return redirect(url_for("courier_jobs" if start else "courier_portal"))


@app.get("/entregador/pedidos")
def courier_jobs():
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        profile = get_courier_for_user(cursor, uid)
        if not profile:
            return redirect(url_for("courier_registration"))
        cursor.execute("SELECT d.ID_DEVOLUCAO, d.DISTANCIA_KM, d.VALOR_ENTREGADOR, d.DATA_CRIACAO, i.NOME AS ITEM_NOME, i.CATEGORIA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH JOIN item i ON i.ID_ITEM = m.ID_ITEM_PERDIDO WHERE d.MODO = 'ENTREGA' AND d.STATUS = 'PROCURANDO' AND d.ID_ENTREGADOR IS NULL ORDER BY d.DATA_CRIACAO ASC LIMIT 40")
        offers = cursor.fetchall()
        cursor.execute("SELECT d.*, i.NOME AS ITEM_NOME, u.NOME_EXIBICAO AS NOME_EMPRESA, u.TELEFONE AS TELEFONE_EMPRESA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH JOIN item i ON i.ID_ITEM = m.ID_ITEM_PERDIDO JOIN usuario u ON u.ID_USUARIO = m.ID_EMPRESA WHERE d.ID_ENTREGADOR = ? AND d.STATUS IN ('ACEITA','COLETADO','EM_ROTA') ORDER BY d.DATA_CRIACAO DESC", (profile["ID_ENTREGADOR"],))
        current = cursor.fetchall()
    can_accept = profile["STATUS_VERIFICACAO"] == "APROVADO" and bool(profile["EXPEDIENTE_ATIVO"]) and not current
    return render_template("entregador_pedidos.html", profile=profile, offers=offers if can_accept else [], current=current, can_accept=can_accept)


@app.get("/entregador/api/pedidos")
def courier_jobs_api():
    login_redirect = require_login()
    if login_redirect:
        return jsonify({"error": "login"}), 401
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        profile = get_courier_for_user(cursor, uid)
        if not profile or profile["STATUS_VERIFICACAO"] != "APROVADO" or not profile["EXPEDIENTE_ATIVO"]:
            return jsonify({"offers": [], "active": False})
        cursor.execute("SELECT 1 FROM devolucao WHERE ID_ENTREGADOR = ? AND STATUS IN ('ACEITA','COLETADO','EM_ROTA') LIMIT 1", (profile["ID_ENTREGADOR"],))
        if cursor.fetchone():
            return jsonify({"offers": [], "active": False, "busy": True})
        cursor.execute("SELECT d.ID_DEVOLUCAO, d.DISTANCIA_KM, d.VALOR_ENTREGADOR, d.DATA_CRIACAO, i.NOME AS ITEM_NOME, i.CATEGORIA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH JOIN item i ON i.ID_ITEM = m.ID_ITEM_PERDIDO WHERE d.MODO = 'ENTREGA' AND d.STATUS = 'PROCURANDO' AND d.ID_ENTREGADOR IS NULL ORDER BY d.DATA_CRIACAO ASC LIMIT 40")
        offers = [dict(row) for row in cursor.fetchall()]
    return jsonify({"offers": offers, "active": True})


@app.post("/entregador/entrega/<int:devolution_id>/aceitar")
def courier_accept_job(devolution_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        profile = get_courier_for_user(cursor, uid)
        if not profile or profile["STATUS_VERIFICACAO"] != "APROVADO" or not profile["EXPEDIENTE_ATIVO"]:
            abort(403)
        cursor.execute("SELECT 1 FROM devolucao WHERE ID_ENTREGADOR = ? AND STATUS IN ('ACEITA','COLETADO','EM_ROTA') LIMIT 1", (profile["ID_ENTREGADOR"],))
        if cursor.fetchone():
            flash("Conclua sua entrega atual antes de aceitar outra oferta.", "error")
            return redirect(url_for("courier_jobs"))
        cursor.execute("SELECT u.NOME_EXIBICAO, u.TELEFONE, u.FOTO_PERFIL, e.MOTO_MARCA, e.MOTO_MODELO, e.MOTO_COR, e.PLACA FROM entregador e JOIN usuario u ON u.ID_USUARIO = e.ID_USUARIO WHERE e.ID_ENTREGADOR = ?", (profile["ID_ENTREGADOR"],))
        driver_snapshot = cursor.fetchone()
        if not driver_snapshot:
            abort(403)
        try:
            cursor.execute("UPDATE devolucao SET ID_ENTREGADOR = ?, STATUS = 'ACEITA', ATUALIZADO_EM = CURRENT_TIMESTAMP, ENTREGADOR_ACEITO_EM = CURRENT_TIMESTAMP, ENTREGADOR_NOME = ?, ENTREGADOR_TELEFONE = ?, ENTREGADOR_FOTO = ?, ENTREGADOR_MOTO_MARCA = ?, ENTREGADOR_MOTO_MODELO = ?, ENTREGADOR_MOTO_COR = ?, ENTREGADOR_PLACA = ? WHERE ID_DEVOLUCAO = ? AND MODO = 'ENTREGA' AND STATUS = 'PROCURANDO' AND ID_ENTREGADOR IS NULL",
                           (profile["ID_ENTREGADOR"], driver_snapshot["NOME_EXIBICAO"], driver_snapshot["TELEFONE"], driver_snapshot["FOTO_PERFIL"] or "", driver_snapshot["MOTO_MARCA"] or "", driver_snapshot["MOTO_MODELO"] or "", driver_snapshot["MOTO_COR"] or "", driver_snapshot["PLACA"] or "", devolution_id))
        except sqlite3.IntegrityError:
            flash("Você já tem uma entrega ativa. Conclua-a antes de aceitar outra.", "error")
            return redirect(url_for("courier_jobs"))
        if cursor.rowcount != 1:
            flash("Esse pedido acabou de ser aceito por outro entregador ou não está mais disponível.", "error")
            return redirect(url_for("courier_jobs"))
        cursor.execute("SELECT m.ID_USUARIO, m.ID_EMPRESA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH WHERE d.ID_DEVOLUCAO = ?", (devolution_id,))
        parties = cursor.fetchone()
        create_devolution_event(cursor, devolution_id, uid, "ENTREGADOR_ACEITOU", "Um entregador aceitou o pedido.")
        for party_id in {int(parties["ID_USUARIO"]), int(parties["ID_EMPRESA"])}:
            create_notification(cursor, party_id, "system", "Entregador encontrado", "Um entregador aceitou o transporte do item.", url_for("devolution_detail", devolution_id=devolution_id))
    flash("Pedido aceito. Confira o endereço de coleta e o código com a empresa.", "success")
    return redirect(url_for("courier_jobs"))


def courier_owned_devolution(cursor: sqlite3.Cursor, devolution_id: int, uid: int):
    profile = get_courier_for_user(cursor, uid)
    if not profile or profile["STATUS_VERIFICACAO"] != "APROVADO":
        abort(403)
    cursor.execute("SELECT * FROM devolucao WHERE ID_DEVOLUCAO = ? AND ID_ENTREGADOR = ? AND MODO = 'ENTREGA'", (devolution_id, profile["ID_ENTREGADOR"]))
    row = cursor.fetchone()
    if not row:
        abort(404)
    return row


@app.post("/entregador/entrega/<int:devolution_id>/coletar")
def courier_collect_job(devolution_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    pin = clean(request.form.get("codigo"))
    with database() as (_, cursor):
        row = courier_owned_devolution(cursor, devolution_id, uid)
        if row["STATUS"] != "ACEITA":
            flash("A coleta ainda não está disponível.", "error")
            return redirect(url_for("courier_jobs"))
        pin_valid, pin_locked = verify_pin_with_throttle(cursor, row, pin, "COLETA")
        if not pin_valid:
            flash("Código temporariamente bloqueado. Aguarde 15 minutos." if pin_locked else "Código de coleta inválido.", "error")
            return redirect(url_for("courier_jobs"))
        cursor.execute("UPDATE devolucao SET STATUS = 'COLETADO', ATUALIZADO_EM = CURRENT_TIMESTAMP WHERE ID_DEVOLUCAO = ?", (devolution_id,))
        create_devolution_event(cursor, devolution_id, uid, "ITEM_COLETADO", "A coleta foi confirmada pelo código de quatro dígitos.")
        cursor.execute("SELECT m.ID_USUARIO, m.ID_EMPRESA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH WHERE d.ID_DEVOLUCAO = ?", (devolution_id,))
        parties = cursor.fetchone()
        for party_id in {int(parties["ID_USUARIO"]), int(parties["ID_EMPRESA"])}:
            create_notification(cursor, party_id, "system", "Item coletado", "O entregador confirmou a coleta do item.", url_for("devolution_detail", devolution_id=devolution_id))
    flash("Coleta confirmada.", "success")
    return redirect(url_for("courier_jobs"))


@app.post("/entregador/entrega/<int:devolution_id>/iniciar-rota")
def courier_start_route(devolution_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    with database() as (_, cursor):
        row = courier_owned_devolution(cursor, devolution_id, uid)
        if row["STATUS"] != "COLETADO":
            abort(400)
        cursor.execute("UPDATE devolucao SET STATUS = 'EM_ROTA', ATUALIZADO_EM = CURRENT_TIMESTAMP WHERE ID_DEVOLUCAO = ?", (devolution_id,))
        create_devolution_event(cursor, devolution_id, uid, "EM_ROTA", "O entregador iniciou o trajeto até o destinatário.")
        cursor.execute("SELECT m.ID_USUARIO, m.ID_EMPRESA FROM devolucao d JOIN correspondencia m ON m.ID_MATCH = d.ID_MATCH WHERE d.ID_DEVOLUCAO = ?", (devolution_id,))
        parties = cursor.fetchone()
        for party_id in {int(parties["ID_USUARIO"]), int(parties["ID_EMPRESA"])}:
            create_notification(cursor, party_id, "system", "Entrega em rota", "O entregador iniciou o trajeto até o destino.", url_for("devolution_detail", devolution_id=devolution_id))
    flash("Entrega em andamento.", "success")
    return redirect(url_for("courier_jobs"))


@app.post("/entregador/entrega/<int:devolution_id>/concluir")
def courier_finish_job(devolution_id: int):
    login_redirect = require_login()
    if login_redirect:
        return login_redirect
    uid = int(session["usuario_id"])
    pin = clean(request.form.get("codigo"))
    with database() as (_, cursor):
        row = courier_owned_devolution(cursor, devolution_id, uid)
        if row["STATUS"] != "EM_ROTA":
            flash("A entrega ainda não está na etapa final.", "error")
            return redirect(url_for("courier_jobs"))
        pin_valid, pin_locked = verify_pin_with_throttle(cursor, row, pin, "ENTREGA")
        if not pin_valid:
            flash("Código temporariamente bloqueado. Aguarde 15 minutos." if pin_locked else "Código de entrega inválido.", "error")
            return redirect(url_for("courier_jobs"))
        cursor.execute("UPDATE devolucao SET STATUS = 'ENTREGUE', ATUALIZADO_EM = CURRENT_TIMESTAMP WHERE ID_DEVOLUCAO = ?", (devolution_id,))
        cursor.execute("UPDATE correspondencia SET STATUS = 'RESOLVIDO' WHERE ID_MATCH = ?", (row["ID_MATCH"],))
        cursor.execute("UPDATE item SET STATUS = 'RESOLVIDO' WHERE ID_ITEM IN (SELECT ID_ITEM_PERDIDO FROM correspondencia WHERE ID_MATCH = ? UNION SELECT ID_ITEM_ACHADO FROM correspondencia WHERE ID_MATCH = ?)", (row["ID_MATCH"], row["ID_MATCH"]))
        create_devolution_event(cursor, devolution_id, uid, "ENTREGA_CONCLUIDA", "O destinatário confirmou a entrega com o código de quatro dígitos.")
        cursor.execute("SELECT ID_USUARIO, ID_EMPRESA FROM correspondencia WHERE ID_MATCH = ?", (row["ID_MATCH"],))
        parties = cursor.fetchone()
        for party_id in {int(parties["ID_USUARIO"]), int(parties["ID_EMPRESA"])}:
            create_notification(cursor, party_id, "system", "Item devolvido", "A entrega foi confirmada. O atendimento foi encerrado.", url_for("devolution_detail", devolution_id=devolution_id))
    flash("Entrega concluída e atendimento encerrado.", "success")
    return redirect(url_for("courier_jobs"))


@app.get("/health")
def health():
    try:
        with database() as (_, cursor):
            cursor.execute("SELECT 1 AS ok")
            cursor.fetchone()
        return {"status": "ok", "database": "connected", "database_engine": "SQLite"}
    except (DatabaseUnavailable, sqlite3.Error):
        return {"status": "degraded", "database": "unavailable"}, 503


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, message=getattr(error, "description", "Solicitação inválida.")), 400


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="Você não tem permissão para acessar este conteúdo."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="A página solicitada não foi encontrada."), 404


@app.errorhandler(413)
def too_large(_error):
    return render_template("error.html", code=413, message="O arquivo enviado é maior que o limite permitido."), 413


@app.errorhandler(500)
def internal_error(_error):
    logger.error("Erro interno não tratado", exc_info=True)
    return render_template("error.html", code=500, message="Ocorreu um erro interno. Consulte itemfy.log."), 500


if __name__ == "__main__":
    initialize_database()
    port = int(os.getenv("ITEMFY_PORT", "8000"))
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False, threaded=True)
