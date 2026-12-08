"""Carrega dados FICTÍCIOS no sistema, passando pelo mesmo importador da tela.

Uso (na pasta aplus-performance):
    python scripts/carregar_exemplo.py            # carrega no banco
    python scripts/carregar_exemplo.py --csv      # também salva os CSVs em exemplo/ para ver o layout

Cria também usuários de demonstração (senha Demo@2026) — não use em produção.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from app.demo import SENHA_DEMO, carregar, criar_usuarios_demo, gerar  # noqa: E402,F401


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", action="store_true", help="salva os CSVs gerados em exemplo/")
    args = ap.parse_args()
    criados = carregar(RAIZ / "exemplo" if args.csv else None)
    print(f"\nUsuários de demonstração (senha {SENHA_DEMO}):")
    for login, perfil, codigo in criados:
        print(f"  {login:<16} {perfil:<20} {codigo}")


if __name__ == "__main__":
    main()
