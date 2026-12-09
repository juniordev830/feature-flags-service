# Confirmar importação após a prévia

- Uma prévia válida inclui `X-Snapshot-Revision`, revisão opaca do estado
  administrativo em memória. O corpo da prévia não muda.
- Reenvie o mesmo snapshot ao importador com esse cabeçalho. Se a revisão
  já não coincidir, retorna HTTP 412 sem mudar flags nem escrever na auditoria.
- Operações administrativas que registram mutação avançam a revisão; leituras,
  validações, prévias e importações vazias não. A revisão protege o estado,
  não vincula o corpo da requisição e não sobrevive ao reinício.
- Sem o cabeçalho, a importação mantém o comportamento anterior.
