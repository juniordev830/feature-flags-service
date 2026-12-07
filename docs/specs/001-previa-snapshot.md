# 001: prévia de promoção de feature flags

O administrador precisa ver o que mudaria antes de importar um snapshot
entre ambientes. Esta prévia é somente leitura e não bloqueia alterações
feitas depois da resposta.

## Aceitação

- `POST /api/flags/snapshot/preview` exige o token administrativo e usa
  exatamente a validação do endpoint de importação.
- Para cada nome do snapshot, informa se seria criado, alterado ou mantido,
  com configurações anterior e proposta, em ordem por nome.
- Inclui `summary` com as contagens de criações, alterações e itens
  inalterados, inclusive zeros, sem alterar a lista detalhada.
- Nunca consulta sujeitos, inclui flags omitidas na proposta, altera o
  catálogo ou registra um evento de mutação. Mantém a API anterior.
- Testes verificam o contrato REST e o funcionamento pelo servidor HTTP
  local, com token exclusivo de teste.
