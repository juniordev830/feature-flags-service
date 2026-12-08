# Identidade do histórico de auditoria

- Respostas de `GET /api/flags/audit` incluem `journalId`, um UUID estável
  durante a vida da instância, inclusive sem eventos e após retenção.
- Uma nova instância tem outro UUID e números de evento próprios. Clientes
  associam o cursor à instância e voltam a `after=0` se o UUID mudar.
- Os campos antigos, os parâmetros, a exigência de autenticação e a política
  de retenção não mudam. Não há armazenamento ou recuperação de histórico
  entre processos.
