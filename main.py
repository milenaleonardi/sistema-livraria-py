import os
import sqlite3
import csv
import shutil
from pathlib import Path
from datetime import datetime
import sys

# --- Configurações de diretórios ---
BASE_DIR = os.getcwd()
DATA_DIR = os.path.join(BASE_DIR, "data")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
EXPORTS_DIR = os.path.join(BASE_DIR, "exports")
DB_PATH = os.path.join(DATA_DIR, "livraria.db")
BACKUP_KEEP = 5

def init_dirs():
    for d in (DATA_DIR, BACKUP_DIR, EXPORTS_DIR):
        os.makedirs(d, exist_ok=True)


def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS livros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            titulo TEXT NOT NULL,
            autor TEXT NOT NULL,
            ano_publicacao INTEGER,
            preco REAL
        )
        """
    )
    conn.commit()
    conn.close()


def make_backup():
    if not os.path.exists(DB_PATH):
        init_db()
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    backup_name = f"backup_livraria_{ts}.db"
    backup_path = os.path.join(BACKUP_DIR, backup_name)
    shutil.copy2(DB_PATH, backup_path)
    cleanup_backups()
    print(f"Backup criado em: {backup_path}")


def cleanup_backups():
    backups = sorted(Path(BACKUP_DIR).glob("backup_livraria_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in backups[BACKUP_KEEP:]:
        try:
            old.unlink()
        except Exception:
            pass


def validate_year(v):
    try:
        y = int(v)
        if 0 <= y <= 9999:
            return y
    except Exception:
        pass
    return None


def validate_price(v):
    try:
        p = float(v)
        if p >= 0:
            return p
    except Exception:
        pass
    return None


def add_book():
    titulo = input("Título: ").strip()
    autor = input("Autor: ").strip()
    ano_raw = input("Ano de publicação (ex: 2023): ").strip()
    preco_raw = input("Preço (ex: 29.90): ").strip()

    ano = validate_year(ano_raw)
    preco = validate_price(preco_raw)

    if not titulo or not autor or ano is None or preco is None:
        print("Entrada inválida. Operação cancelada.")
        return

    make_backup()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT INTO livros (titulo, autor, ano_publicacao, preco) VALUES (?, ?, ?, ?)",
                (titulo, autor, ano, preco))
    conn.commit()
    conn.close()
    print("Livro adicionado com sucesso.")


def list_books():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, titulo, autor, ano_publicacao, preco FROM livros ORDER BY id")
    rows = cur.fetchall()
    conn.close()

    if not rows:
        print("Nenhum livro cadastrado.")
        return []

    print(f"{'ID':>3}  {'Título':40}  {'Autor':25}  {'Ano':>4}  {'Preço':>8}")
    print("-" * 90)
    for r in rows:
        print(f"{r[0]:>3}  {r[1]:40.40}  {r[2]:25.25}  {str(r[3]) if r[3] is not None else '':>4}  {r[4]:8.2f}")
    return rows


def update_price():
    book_id = input("ID do livro a atualizar: ").strip()
    novo_preco_raw = input("Novo preço: ").strip()

    try:
        bid = int(book_id)
    except Exception:
        print("ID inválido.")
        return

    novo_preco = validate_price(novo_preco_raw)
    if novo_preco is None:
        print("Preço inválido.")
        return

    make_backup()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE livros SET preco = ? WHERE id = ?", (novo_preco, bid))
    if cur.rowcount == 0:
        print("Livro não encontrado.")
    else:
        print("Preço atualizado com sucesso.")
    conn.commit()
    conn.close()


def remove_book():
    book_id = input("ID do livro a remover: ").strip()
    try:
        bid = int(book_id)
    except Exception:
        print("ID inválido.")
        return

    confirm = input("Confirma remoção? (s/N): ").strip().lower()
    if confirm != 's':
        print("Operação cancelada.")
        return

    make_backup()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM livros WHERE id = ?", (bid,))
    if cur.rowcount == 0:
        print("Livro não encontrado.")
    else:
        print("Livro removido com sucesso.")
    conn.commit()
    conn.close()


def search_by_author():
    author_q = input("Nome (ou parte) do autor: ").strip()
    if not author_q:
        print("Pesquisa vazia.")
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    like = f"%{author_q}%"
    cur.execute("SELECT id, titulo, autor, ano_publicacao, preco FROM livros WHERE autor LIKE ? ORDER BY id", (like,))
    rows = cur.fetchall()
    conn.close()

    if not rows:
        print("Nenhum livro encontrado para esse autor.")
        return

    for r in rows:
        print(f"{r[0]} - {r[1]} ({r[3]}) - R$ {r[4]:.2f} - {r[2]}")

# --- CSV ---

def export_to_csv():
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    target_path = os.path.join(EXPORTS_DIR, f"livros_exportados_{ts}.csv")
    rows = list_books()
    if not rows:
        return
    with open(target_path, "w", newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["id", "titulo", "autor", "ano_publicacao", "preco"])
        for r in rows:
            writer.writerow(r)
    print(f"Exportado para: {target_path}")


def import_from_csv():
    csv_path = input("Caminho do CSV para importar: ").strip()
    if not os.path.exists(csv_path):
        print(f"Arquivo não encontrado: {csv_path}")
        return

    inserted = 0
    with open(csv_path, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        required = ["titulo", "autor", "ano_publicacao", "preco"]
        for field in required:
            if field not in reader.fieldnames:
                print(f"CSV inválido: falta a coluna '{field}'")
                return

        make_backup()
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        for row in reader:
            titulo = row.get("titulo", "").strip()
            autor = row.get("autor", "").strip()
            ano = validate_year(row.get("ano_publicacao", ""))
            preco = validate_price(row.get("preco", ""))
            if not titulo or not autor or ano is None or preco is None:
                continue
            cur.execute("INSERT INTO livros (titulo, autor, ano_publicacao, preco) VALUES (?, ?, ?, ?)",
                        (titulo, autor, ano, preco))
            inserted += 1
        conn.commit()
        conn.close()
    print(f"Importação concluída. {inserted} registros inseridos.")

# --- Relatório HTML ---

def generate_html_report():
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    target_path = os.path.join(EXPORTS_DIR, f"relatorio_livraria_{ts}.html")

    rows = list_books()
    if not rows:
        return

    html = [
        "<html>",
        "<head><meta charset='utf-8'><title>Relatório Livraria</title></head>",
        "<body>",
        "<h1>Relatório da Livraria</h1>",
        "<table border='1' cellpadding='5' cellspacing='0'>",
        "<tr><th>ID</th><th>Título</th><th>Autor</th><th>Ano</th><th>Preço</th></tr>",
    ]
    for r in rows:
        html.append(f"<tr><td>{r[0]}</td><td>{r[1]}</td><td>{r[2]}</td><td>{r[3]}</td><td>{r[4]:.2f}</td></tr>")
    html.extend(["</table>", "</body>", "</html>"])

    with open(target_path, "w", encoding='utf-8') as f:
        f.write("\n".join(html))

    print(f"Relatório HTML gerado em: {target_path}")


def print_menu():
    print("""
1. Adicionar novo livro
2. Exibir todos os livros
3. Atualizar preço de um livro
4. Remover um livro
5. Buscar livros por autor
6. Exportar dados para CSV
7. Importar dados de CSV
8. Fazer backup do banco de dados
9. Gerar relatório HTML
0. Sair
""")


def main():
    init_dirs()
    init_db()

    while True:
        print_menu()
        choice = input("Escolha uma opção: ").strip()

        if choice == "1":
            add_book()
        elif choice == "2":
            list_books()
        elif choice == "3":
            update_price()
        elif choice == "4":
            remove_book()
        elif choice == "5":
            search_by_author()
        elif choice == "6":
            export_to_csv()
        elif choice == "7":
            import_from_csv()
        elif choice == "8":
            make_backup()
        elif choice == "9":
            generate_html_report()
        elif choice == "0":
            print("Saindo...")
            break
        else:
            print("Opção inválida. Tente novamente.")


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\nEncerrado pelo usuário.")
        sys.exit(0)