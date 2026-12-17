# Perfil de release

- Branch-alvo: `main`.
- Cadência padrão: uma janela a cada **2 horas**, salvo instrução posterior do responsável. Fuso de referência: `America/Sao_Paulo`.
- Use a âncora de horário, corte, verificações, coordenador, ambiente, mecanismo de deploy e rollback já definidos no projeto. Se não estiverem confirmados, prepare o lote, mas não invente configuração nem ative agendamento.
- Sem candidato validado e autorizado, pule a janela. Merge direto na branch-alvo que aciona produção precisa cumprir o gate de publicação antes do merge.
- Publicação oficial via GitHub Pages a partir de main; trate o merge como ato de publicação.

Exemplo: um PR aprova uma arte; outro revoga só o texto de fundo. Preserve a arte e substitua apenas o texto se essa revisão estiver aprovada. Não aceite o PR novo inteiro por ordem cronológica.
