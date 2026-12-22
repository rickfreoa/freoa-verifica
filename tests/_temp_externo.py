"""Temporarios de sondas fora do checkout, com ACL herdada no Windows."""

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
from uuid import uuid4


def criar_temporario(*, prefix="fv-teste-", dir=None):
    # TEMP/TMP podem ter sido redirecionados pelo pytest externo para o checkout.
    raiz = Path(dir) if dir is not None else (
        Path(os.environ["LOCALAPPDATA"]) / "Temp" if os.name == "nt" else Path("/tmp"))
    pasta = raiz / (prefix + uuid4().hex[:16])
    # 0700 no Python recente/Windows cria ACL privada que o token restrito nao le.
    pasta.mkdir(mode=0o777 if os.name == "nt" else 0o700)
    return str(pasta.resolve())


@contextmanager
def temporario_externo():
    pasta = Path(criar_temporario())
    try:
        yield pasta.resolve()
    finally:
        shutil.rmtree(pasta)
