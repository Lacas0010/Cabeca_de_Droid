"""Define ou troca o PIN pelo terminal da máquina (VM, Docker ou PIN esquecido)."""

import getpass
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import database


def main() -> int:
    pin = getpass.getpass("Novo PIN (4 a 6 dígitos): ").strip()
    if not (pin.isdigit() and 4 <= len(pin) <= 6):
        print("O PIN precisa ter de 4 a 6 dígitos numéricos.")
        return 1
    if getpass.getpass("Repita o PIN: ").strip() != pin:
        print("Os PINs não conferem.")
        return 1
    if not database.set_security_pin(pin):
        print("Falha ao gravar o PIN.")
        return 1
    print("PIN gravado. Reinicie o app para aplicar.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
