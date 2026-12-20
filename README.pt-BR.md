# Agent Receipts

**[English](README.md)**

## Seu agente disse que terminou. Mostra o recibo.

Agentes de código resumem com otimismo. Editam três arquivos, rodam um teste, esquecem o quarto arquivo e relatam sucesso. De fora, um passe real e um passe inventado parecem iguais.

O Agent Receipts transforma conclusão em evidência:

- Um comando de verificação precisa passar **depois da última edição**.
- O recibo fica preso a uma impressão digital da árvore de trabalho atual.
- Editar qualquer coisa depois do passe deixa o recibo velho.
- Apagar teste ou reduzir asserções bloqueia a conclusão.
- Os recibos formam uma cadeia local de hashes, então edição silenciosa do histórico é detectável.
- Hooks de parada podem mandar Claude Code, Codex, Cursor, Antigravity ou Copilot voltar ao trabalho com um motivo preciso.

Zero dependências de execução. Local primeiro. Sem conta, sem telemetria e sem modelo no meio.

<p align="center">
  <img src="assets/demo.gif" alt="Agente diz que terminou, Agent Receipts bloqueia, verificação roda e conclusão é verificada" width="900" />
</p>

## Começo rápido

No projeto que você quer proteger:

```bash
pipx install git+https://github.com/ericknas85/agent-receipts.git
agent-receipts init
agent-receipts verify
agent-receipts check
```

Demonstração isolada, sem tocar no seu projeto:

```bash
agent-receipts demo
```

## Como funciona

O `init` detecta comandos comuns de verificação e cria `.agent-receipts.json`. O `verify` roda cada comando capturando recibo com comando, código de saída, duração, arquivos alterados, impressão da árvore, hash da saída e hash do recibo anterior.

O `check` bloqueia quando não há recibo, o último recibo falhou, houve edição depois do passe, o recibo venceu, teste foi apagado, asserções foram reduzidas ou a cadeia de hashes foi adulterada.

Capture qualquer prova, não só teste:

```bash
agent-receipts run --label "testes" -- python -m unittest discover -s tests -v
agent-receipts run --label "auditoria de catálogo" -- python scripts/auditar_catalogo.py --somente-leitura
agent-receipts run --label "build" -- npm run build
```

## Limites honestos

Recibo prova que um comando rodou contra uma árvore identificada e retornou um código de saída. Não prova que o comando era bom. Um comando que só faz `exit 0` passa e não prova nada. Coloque teste, build ou conferência real de negócio na configuração.

A cadeia é evidente contra adulteração, não impossível de apagar. Quem tem acesso local pode apagar o livro inteiro. Para evidência mais forte, publique o relatório ou o hash.

## Skill para agentes

```bash
npx skills add ericknas85/agent-receipts --skill agent-receipts
```

## Licença

MIT. Feito por [Erick Nascimento](https://ericknascimento.com), São Paulo, Brasil.
