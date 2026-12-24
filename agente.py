"""Angelozi: agente de infraestrutura com LLM local (Ollama) e acesso a uma VPS por SSH.

Este arquivo é só o motor. O comportamento fica nos outros:
  instrucoes.md     quem o agente é e como deve agir
  ferramentas.toml  o que ele pode executar
  .env              endereço do servidor e modelo (não vai para o GitHub)
"""
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import requests
from dotenv import load_dotenv

PASTA = Path(__file__).resolve().parent
MAX_RODADAS = 5       # impede que o agente peça ferramentas para sempre
MAX_CARACTERES = 3000  # impede que um resultado gigante lote o contexto


def configuracao(nome):
    valor = os.getenv(nome, "").strip()
    if not valor:
        sys.exit(f"Falta preencher {nome} no arquivo .env (veja o .env.example).")
    return valor


load_dotenv(PASTA / ".env")
VPS = f"{configuracao('VPS_USUARIO')}@{configuracao('VPS_IP')}"
PORTA = configuracao("VPS_PORTA")
CHAVE = str(Path(configuracao("VPS_CHAVE")).expanduser())
OLLAMA = configuracao("OLLAMA_URL").rstrip("/") + "/api/chat"
MODELO = configuracao("MODELO")

INSTRUCOES = (PASTA / "instrucoes.md").read_text(encoding="utf-8")
FERRAMENTAS = tomllib.loads((PASTA / "ferramentas.toml").read_text(encoding="utf-8"))

# O modelo recebe só nome e descrição. O comando fica com o Python.
CARDAPIO = [
    {
        "type": "function",
        "function": {
            "name": nome,
            "description": f["descricao"],
            "parameters": {"type": "object", "properties": {}},
        },
    }
    for nome, f in FERRAMENTAS.items()
]


def rodar_na_vps(comando):
    try:
        r = subprocess.run(
            ["ssh", "-p", PORTA, "-i", CHAVE,
             "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", VPS, comando],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL, timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as erro:
        return f"ERRO ao acessar o servidor: {type(erro).__name__}"
    saida = r.stdout.strip()
    if r.returncode != 0:
        saida = f"ERRO (código {r.returncode}): {r.stderr.strip()}\n{saida}".strip()
    if len(saida) > MAX_CARACTERES:
        saida = "(início cortado)\n" + saida[-MAX_CARACTERES:]
    return saida or "Comando concluído, sem nenhuma mensagem."


def usar_ferramenta(nome):
    ferramenta = FERRAMENTAS.get(nome)
    if ferramenta is None:
        return f"ERRO: a ferramenta '{nome}' não existe."

    print(f"   [IA pediu]     {nome}")
    # Sem o campo "confirmar", o padrão é perguntar.
    if ferramenta.get("confirmar", True):
        print(f"   [Vai rodar]    {ferramenta['comando']}")
        if input("   Confirma? (s/n): ").strip().lower() != "s":
            print("   [Cancelado]")
            return "O usuário NÃO autorizou. Nada foi executado."

    print(f"   [Python rodou] {ferramenta['comando']}")
    resultado = rodar_na_vps(ferramenta["comando"])
    print("   [VPS devolveu]")
    for linha in resultado.splitlines():
        print(f"      {linha}")
    return resultado


def chamar_modelo(mensagens):
    r = requests.post(
        OLLAMA,
        json={"model": MODELO, "messages": mensagens, "tools": CARDAPIO,
              "think": False, "stream": False, "keep_alive": "30m"},
        timeout=300,
    )
    r.raise_for_status()
    return r.json()["message"]


def responder(mensagens):
    """O loop do agente: pede ferramenta, lê o resultado e repete até ter a resposta."""
    for _ in range(MAX_RODADAS):
        resposta = chamar_modelo(mensagens)
        mensagens.append(resposta)
        pedidos = resposta.get("tool_calls") or []
        if not pedidos:
            return resposta["content"]
        for pedido in pedidos:
            nome = pedido["function"]["name"]
            mensagens.append(
                {"role": "tool", "tool_name": nome, "content": usar_ferramenta(nome)}
            )
    return "Parei: usei ferramentas demais sem chegar a uma resposta."


def main():
    mensagens = [{"role": "system", "content": INSTRUCOES}]
    print(f"Angelozi pronto ({MODELO}). Ferramentas: {', '.join(FERRAMENTAS)}")
    print("Digite 'sair' para encerrar.")
    while True:
        try:
            pergunta = input("\nVocê: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pergunta.lower() == "sair":
            break
        if not pergunta:
            continue
        mensagens.append({"role": "user", "content": pergunta})
        try:
            print("Angelozi:", responder(mensagens))
        except requests.RequestException as erro:
            print(f"Não consegui falar com o Ollama. Ele está aberto? ({erro})")


if __name__ == "__main__":
    main()
