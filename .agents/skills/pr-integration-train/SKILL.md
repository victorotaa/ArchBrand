---
name: pr-integration-train
description: Organizar PRs concorrentes, revisar mudanças de escopo, conferir bases e arquivos compartilhados e validar o manifesto antes da integração.
---

# Integração de PRs • 2.0

Use na abertura de uma frente paralela, na mudança de direção e antes da integração. Somente leitura do repositório. O programa gera um parecer local e nunca faz merge ou deploy. Aplicar as instruções do projeto e respeitar as permissões do responsável.

## Inventário

Leia AGENTS.md, a fila de tarefas, o último handoff e as decisões vigentes. Verifique a branch principal main e seu SHA atual. Para cada PR, registre objetivo vigente, dono, caminhos permitidos e teste que demonstra o resultado. Quando a decisão mudar, suspenda os PRs que perderam o objetivo. Compare os patches antes de propor absorção ou encerramento.

Na pasta desta skill rode com Python 3.9+ e sem pacotes externos.

```bash
python3 scripts/test_classificar_fila.py
python3 scripts/classificar-fila.py prs.json --out fila.json
python3 scripts/classificar-fila.py prs.json --plan manifesto.json --out revisao.json
```

Consulte o GitHub com leitura autenticada. Substitua owner e name conforme policy.json. Percorra todos os cursores dos PRs e, para cada PR com mais de 100 caminhos, pagine files em repository.pullRequest(number: …). Concatene os nodes preservando o totalCount original e o pageInfo final de cada conexão. Confira contagens e atualize as bases e heads ao final.

```graphql
query($owner:String!, $name:String!, $after:String) {
  repository(owner:$owner, name:$name) {
    nameWithOwner
    pullRequests(first:100, states:[OPEN], after:$after) {
      totalCount pageInfo { hasNextPage endCursor }
      nodes {
        number title state isDraft isCrossRepository mergeable
        baseRefName baseRefOid headRefName headRefOid changedFiles
        files(first:100) { totalCount pageInfo { hasNextPage endCursor } nodes { path } }
      }
    }
  }
}
```

Use a resposta completa com data.repository. Uma lista solta só serve para inventário. UNKNOWN, fork ou origem incerta exigem revisão. O script não comprova a autenticidade do arquivo, a autoridade de quem aprovou ou a validade dos testes. Verifique pessoalmente cada referência. Não use relatório antigo após erro.

## Divisão do trabalho

O orquestrador fixa a base, os critérios de aceite e o responsável por arquivo compartilhado. Cada executor recebe um objetivo verificável, um conjunto de arquivos e um teste negativo. Reconciliar diários uma vez. Registrar decisões de bloqueio locais em blocked, caminhos de escritor único em exclusive e diários em journals. Todos são específicos do repositório. Em projetos recém-instalados, revisar restrições antes da primeira seleção.

Copiar o JSON de templates/MANIFESTO-TREM-TEMPLATE.md. Preencher repository, snapshot, total, main, head, requires e resolutions. Autorizar apenas o SHA revisado com evidence apontando para a decisão. Base antes do dependente. Máximo de 12 PRs por lote. O status INVENTORY_ONLY não avalia a seleção. BLOCKED ou erro de entrada retorna 2. REVIEW_REQUIRED exige revisão independente.

## Verificação

Em branch isolada, comparar os testes da base limpa e do conjunto. Executar as verificações locais e da CI, testar regressões cruzadas, acessibilidade e interface quando aplicável. Registrar testes ausentes, riscos, versão de retorno e evidência por SHA. Mudou base, escopo, política, título ou head, refazer o inventário. Não editar branches alheias.

Antes de publicar, verificar autorização, cota, gatilhos e rollback. Depois, comparar árvore integrada, versão efetivamente servida e comportamento real. Reportar desenvolvimento, integração, publicação e operação separadamente. Nunca encerrar PR absorvido sem prova e permissão.
