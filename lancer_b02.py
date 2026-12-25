"""PC 2 • rejoindre une démo NourIA déjà lancée sur le PC 1."""

import argparse
import json
import re
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from http.client import HTTPConnection, HTTPException

HOST, PORT = "127.0.0.1", 8765
URL = f"http://{HOST}:{PORT}/?kiosk=B02"


def target(value):
    user, _, host = value.partition("@")
    if not (
        re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}", user)
        and len(host) <= 253
        and all(
            re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", part)
            for part in host.split(".")
        )
    ):
        raise argparse.ArgumentTypeError(
            "Indiquer utilisateur@nom-du-pc ou utilisateur@IPv4."
        )
    return value


def ready():
    # Utiliser exclusivement le tunnel local, sans proxy HTTP ni redirection.
    connection = HTTPConnection(HOST, PORT, timeout=1)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        if response.status != 200:
            return False
        data = json.loads(response.read(4096))
        return (
            isinstance(data, dict)
            and data.get("status") == "ok"
            and data.get("mode") == "simulation"
            and data.get("dataset") == "aero-demo-v1"
        )
    except (OSError, HTTPException, ValueError):
        return False
    finally:
        connection.close()


def run(process):
    deadline = time.monotonic() + 90
    while process.poll() is None:
        if ready():
            if process.poll() is not None:
                break
            print(
                f"B02 prête • {URL} • Laisser ce terminal ouvert. Arrêt par Ctrl+C.",
                flush=True,
            )
            try:
                if not webbrowser.open(URL):
                    print("Ouvrir cette adresse dans le navigateur du PC 2.")
            except (OSError, webbrowser.Error):
                print("Ouvrir cette adresse dans le navigateur du PC 2.")
            process.wait()
            break
        if time.monotonic() >= deadline:
            print(
                "Démo introuvable après 90 s. Vérifier le lancement de NourIA sur le PC 1."
            )
            return 1
        time.sleep(0.5)
    print(
        "Tunnel interrompu. Vérifier la connexion SSH et le transfert de port autorisé."
    )
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pc1", type=target, metavar="utilisateur@PC1")
    args = parser.parse_args(argv)
    ssh = shutil.which("ssh")
    if not ssh:
        print("Le client OpenSSH est introuvable sur le PC 2.")
        return 1
    try:
        with socket.socket() as check:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                check.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            check.bind((HOST, PORT))
    except OSError:
        print(
            f"Port {PORT} indisponible sur le PC 2. Vérifier qu’aucune seconde démo ne tourne."
        )
        return 1
    print(
        "Connexion au PC 1. Vérifier son empreinte SSH avant de confirmer.", flush=True
    )
    command = [
        ssh,
        "-F",
        "none",
        "-N",
        "-T",
        "-a",
        "-x",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ConnectTimeout=10",
        "-o",
        "ServerAliveInterval=15",
        "-o",
        "ServerAliveCountMax=2",
        "-L",
        f"{HOST}:{PORT}:{HOST}:{PORT}",
        args.pc1,
    ]
    try:
        process = subprocess.Popen(command)
    except OSError:
        print("Impossible de démarrer OpenSSH.")
        return 1
    try:
        return run(process)
    except KeyboardInterrupt:
        print("Arrêt de B02. Fermer l’onglet du navigateur.")
        return 0
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    sys.exit(main())
