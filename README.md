# Angelozi

Agente de IA de infraestrutura que roda com um modelo **local** (Ollama) e consulta uma VPS por SSH, em português.

```text
Você: quanto de memória livre tem o servidor?
   [IA pediu]     ver_memoria
   [Python rodou] free -h
   [VPS devolveu] ...
Angelozi: O servidor tem 1.4 GiB de memória disponível.
```

## Como funciona

A IA não acessa o servidor. Ela só escolhe uma ferramenta; quem confere e executa é o programa.

```text
Você → LLM escolhe a ferramenta → Python confere na lista → SSH na VPS
                 ↑                                              ↓
                 └────────── o resultado volta ao contexto ─────┘
```

O loop foi escrito sem framework de agentes, para deixar visível cada etapa.

| Arquivo | Papel |
|---|---|
| `instrucoes.md` | Quem o agente é, sua função e suas regras |
| `ferramentas.toml` | O que ele pode executar |
| `.env` | Endereço do servidor e modelo (fora do Git) |
| `agente.py` | O motor: conversa, loop e SSH |

## Segurança

- **Lista fechada:** o modelo escolhe entre ferramentas prontas e nunca escreve comandos.
- **Confirmação humana:** ferramentas com `confirmar = true` só rodam depois do "s". Sem o campo, o padrão é perguntar.
- **Menor privilégio:** use na VPS um usuário próprio para o agente, sem administrador.
- **Chave SSH:** o programa não usa nem guarda senhas.
- **Limites:** número máximo de rodadas e de texto por resultado.
- **Transparência:** o comando e a saída real aparecem na tela, para conferir com a resposta da IA.

## Como rodar

Requisitos: Python 3.11+, [Ollama](https://ollama.com) e acesso SSH por chave a um servidor Linux.

```bash
ollama pull qwen3:1.7b
pip install -r requirements.txt
```

Copie `.env.example` para `.env`, preencha e rode:

```bash
python agente.py
```

Conecte-se uma vez ao servidor pelo terminal antes, para confirmar a identidade dele.

## Limitações

- Um modelo pequeno pode escolher a ferramenta errada ou interpretar mal um resultado.
- A conversa não fica salva: ao fechar, o histórico some.

## Próximos passos

- [ ] Atualizar um projeto no servidor, com confirmação
- [ ] Memória persistente
- [ ] Testes automáticos das respostas
