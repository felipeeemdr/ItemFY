from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def configured_database_path() -> Path:
    env_file = ROOT / ".env"
    configured = "instance/itemfy.sqlite3"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("ITEMFY_DATABASE_PATH="):
                configured = line.split("=", 1)[1].strip().strip('"').strip("'")
                break
    path = Path(configured).expanduser()
    return path if path.is_absolute() else ROOT / path

DB_PATH = configured_database_path()


def connect() -> sqlite3.Connection:
    if not DB_PATH.is_file():
        raise SystemExit(f"Banco ainda não existe: {DB_PATH}\nExecute INICIAR_ITEMFY.bat primeiro.")
    connection = sqlite3.connect(DB_PATH, timeout=20)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def list_couriers() -> None:
    with connect() as db:
        rows = db.execute(
            "SELECT e.ID_ENTREGADOR, u.NOME, u.EMAIL, e.STATUS_VERIFICACAO, "
            "e.DATA_NASCIMENTO, e.CNH_CATEGORIA, e.CNH_VALIDADE, e.MOTO_MARCA, "
            "e.MOTO_MODELO, e.MOTO_ANO, e.MOTO_COR, e.PLACA "
            "FROM entregador e JOIN usuario u ON u.ID_USUARIO=e.ID_USUARIO "
            "ORDER BY e.DATA_CADASTRO DESC"
        ).fetchall()
    if not rows:
        print("Nenhum cadastro de entregador.")
        return
    for row in rows:
        print(
            f"#{row['ID_ENTREGADOR']} | {row['NOME']} | {row['EMAIL']} | {row['STATUS_VERIFICACAO']}\n"
            f"   Nascimento: {row['DATA_NASCIMENTO']} | CNH {row['CNH_CATEGORIA']} até {row['CNH_VALIDADE']}\n"
            f"   Moto: {row['MOTO_MARCA']} {row['MOTO_MODELO']} {row['MOTO_ANO']} · {row['MOTO_COR']} · placa {row['PLACA']}"
        )


def set_status(courier_id: int, status: str) -> None:
    with connect() as db:
        row = db.execute("SELECT ID_ENTREGADOR FROM entregador WHERE ID_ENTREGADOR=?", (courier_id,)).fetchone()
        if not row:
            raise SystemExit(f"Entregador #{courier_id} não encontrado.")
        db.execute(
            "UPDATE entregador SET STATUS_VERIFICACAO=?, EXPEDIENTE_ATIVO=0, "
            "LATITUDE=NULL, LONGITUDE=NULL, ULTIMO_SINAL=NULL WHERE ID_ENTREGADOR=?",
            (status, courier_id),
        )
    print(f"Cadastro #{courier_id}: {status}. Expediente mantido desligado.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Gestão local dos cadastros de entregadores do ItemFY.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("listar", help="Lista os cadastros sem exibir números completos de documentos.")
    approve = commands.add_parser("aprovar", help="Aprova após conferência humana dos documentos.")
    approve.add_argument("id", type=int)
    reject = commands.add_parser("reprovar", help="Reprova um cadastro após conferência.")
    reject.add_argument("id", type=int)
    args = parser.parse_args()
    if args.command == "listar":
        list_couriers()
    elif args.command == "aprovar":
        set_status(args.id, "APROVADO")
    elif args.command == "reprovar":
        set_status(args.id, "REPROVADO")


if __name__ == "__main__":
    main()
