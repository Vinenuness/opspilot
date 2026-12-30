import logging
import socket
from pathlib import Path

import paramiko
import yaml

from app.config import PLAYBOOK_DIR, settings

logger = logging.getLogger(__name__)
ALLOWED_RISKS = {"Baixo", "Médio", "Alto"}
MAX_OUTPUT_CHARS = 100_000


class PlaybookError(Exception):
    pass


def load_playbooks() -> dict[str, dict]:
    catalog = {}
    for path in sorted(PLAYBOOK_DIR.glob("*.yml")):
        with path.open(encoding="utf-8") as file:
            data = yaml.safe_load(file)
        if not isinstance(data, dict) or not isinstance(data.get("steps"), list):
            raise PlaybookError("Definição inválida de playbook: " + path.name)
        required = {"id", "title", "description", "risk", "automatic", "estimated_minutes"}
        if not required.issubset(data) or data["risk"] not in ALLOWED_RISKS:
            raise PlaybookError("Metadados inválidos no playbook: " + path.name)
        if not all(isinstance(step, dict) and isinstance(step.get("command"), str) for step in data["steps"]):
            raise PlaybookError("Comando inválido no playbook: " + path.name)
        if data["id"] in catalog:
            raise PlaybookError("Identificador de playbook duplicado: " + data["id"])
        catalog[data["id"]] = data
    return catalog


def execute_playbook(playbook_id: str) -> str:
    playbooks = load_playbooks()
    playbook = playbooks.get(playbook_id)
    if not playbook:
        raise PlaybookError("Playbook não encontrado: " + playbook_id)
    if not settings.ssh_password:
        raise PlaybookError("SSH_PASSWORD não configurada.")
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    # A identidade é limitada ao endpoint de laboratório; produção deve validar a chave do host.
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    output_parts = []
    try:
        client.connect(
            hostname=settings.ssh_host,
            port=settings.ssh_port,
            username=settings.ssh_username,
            password=settings.ssh_password,
            timeout=settings.ssh_timeout_seconds,
            banner_timeout=settings.ssh_timeout_seconds,
            auth_timeout=settings.ssh_timeout_seconds,
            look_for_keys=False,
            allow_agent=False,
        )
        for step in playbook["steps"]:
            command = step["command"]
            output_parts.append("$ " + command)
            _stdin, stdout, stderr = client.exec_command(command, timeout=settings.ssh_timeout_seconds)
            try:
                stdout.channel.settimeout(settings.ssh_timeout_seconds)
                out = stdout.read(MAX_OUTPUT_CHARS + 1).decode("utf-8", errors="replace")
                err = stderr.read(MAX_OUTPUT_CHARS + 1).decode("utf-8", errors="replace")
                exit_code = stdout.channel.recv_exit_status()
            except socket.timeout as exc:
                raise PlaybookError("Tempo limite excedido ao executar comando remoto.") from exc
            if len(out) > MAX_OUTPUT_CHARS or len(err) > MAX_OUTPUT_CHARS:
                raise PlaybookError("Saída do comando ultrapassou o limite permitido.")
            if out:
                output_parts.append(out.rstrip())
            if err:
                output_parts.append("[stderr] " + err.rstrip())
            if exit_code:
                raise PlaybookError(
                    "Comando remoto falhou (código " + str(exit_code) + ").\n" + "\n".join(output_parts)
                )
    except (paramiko.SSHException, OSError, socket.timeout) as exc:
        logger.exception("Falha na conexão ou execução SSH do playbook %s", playbook_id)
        raise PlaybookError("Falha na conexão SSH: " + str(exc)) from exc
    finally:
        client.close()
    return "\n".join(output_parts)[:MAX_OUTPUT_CHARS]
