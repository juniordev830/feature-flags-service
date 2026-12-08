# Exportação e importação de snapshot vazio

A exportação de um catálogo recém-iniciado gera `{"version":1,"flags":{}}`.
O mesmo documento deve ser aceito pelas três operações administrativas de
snapshot, sem aplicar alterações.

- A validação responde com zero itens e a prévia com zero mudanças.
- A importação faz um merge vazio: HTTP 200, zero itens, configurações
  existentes intocadas e nenhum evento de auditoria novo.
- `flags` ausente ou nulo não equivale a um objeto vazio. Versão, token e
  limite de 500 entradas continuam sendo validados como antes.
