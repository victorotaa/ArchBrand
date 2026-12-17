# Manifesto de integração — <data e janela BRT>

Responsável · objetivo público · fora de escopo · congelamento T−105 · decisão T−20  
Main SHA · inventário e total conferido · cota disponível · reserva para retorno · gatilhos automáticos · SHA de retorno

| Ordem | PR e head SHA | Base e dependências | Autoridade e evidência | Conflitos e responsável | Teste e contagem |
|---|---|---|---|---|---|
| 1 | preencher | preencher | pendente | preencher | pendente |

## Arquivo manifesto.json

Substituir os exemplos por valores do inventário. Usar true apenas com autorização registrada acima. Requires lista números de PRs que precisam vir antes no mesmo lote.

```json
{
  "repository": "<owner/repo>",
  "snapshot": "<snapshot de fila.json>",
  "total": 0,
  "main": "<SHA completo de main>",
  "prs": [
    {"number": 1, "head": "<SHA completo>", "authorized": false, "evidence": "", "requires": []}
  ],
  "resolutions": {"caminho/compartilhado": "<ordem, responsável e teste de reconciliação>"}
}
```

## Decisão

- Inventário revalidado, bases e heads iguais, dependências revistas, drafts e exclusões
- Checkpoints, contagens antes/depois, runtime do projeto, baseline, regressões, testes pulados, build, e2e, acessibilidade e QA
- Go/no-go, justificativa, candidato SHA e árvore, árvore integrada, SHA publicado, horário e marcador observado
- Cota antes/depois, smoke, retorno, PRs absorvidos com evidência, adiados e próximos responsáveis
- Estado separado de desenvolvimento, integração, publicação e validação operacional
