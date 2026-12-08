"""Exemplo de rotina Python que envia uma base para o sistema pela API.

Serve de modelo para o job diário (hierarquia, market share etc.) ou para um nó HTTP do n8n.

    set APLUS_URL=https://aplus.suaempresa.com.br
    set APLUS_API_TOKEN=<o mesmo token configurado no servidor>
    python scripts/enviar_base.py hierarquia hierarquia.xlsx
    python scripts/enviar_base.py producao producao_2026_11.csv --modo substituir_meses

No n8n: nó HTTP Request → POST {APLUS_URL}/api/importar/<base>?modo=<modo>,
header Authorization: Bearer <token>, Body = Form-Data com o campo "arquivo" (binário),
ou Body = JSON com a lista de registros.
"""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.request
import uuid
from pathlib import Path


def enviar(url: str, token: str, base: str, arquivo: Path, modo: str | None) -> dict:
    limite = uuid.uuid4().hex
    tipo = mimetypes.guess_type(arquivo.name)[0] or "application/octet-stream"
    corpo = (
        f"--{limite}\r\nContent-Disposition: form-data; name=\"arquivo\"; filename=\"{arquivo.name}\"\r\n"
        f"Content-Type: {tipo}\r\n\r\n"
    ).encode() + arquivo.read_bytes() + f"\r\n--{limite}--\r\n".encode()
    destino = f"{url.rstrip('/')}/api/importar/{base}" + (f"?modo={modo}" if modo else "")
    req = urllib.request.Request(destino, data=corpo, method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={limite}"})
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return json.loads(e.read() or b"{}") | {"http": e.code}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("arquivo", type=Path)
    ap.add_argument("--modo", default=None)
    args = ap.parse_args()
    url = os.getenv("APLUS_URL", "http://localhost:8000")
    token = os.getenv("APLUS_API_TOKEN")
    if not token:
        sys.exit("Defina APLUS_API_TOKEN.")
    r = enviar(url, token, args.base, args.arquivo, args.modo)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0 if r.get("ok") else 1)


if __name__ == "__main__":
    main()
